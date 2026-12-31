"""CAR-310 phase 1B/2: scheduled scoped discovery and private video review drafts."""
from datetime import timedelta
import os
from pathlib import Path
import shutil
from uuid import UUID, uuid4, uuid5, NAMESPACE_URL

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied, NotFound

from mobile_api.workflow_common import audit, context
from ai_services.fundraising_service.agent_graph import run_graph
from ai_services.fundraising_service.video import render_bundle, sha256, digest, MAX_BYTES
from .fundraising import require_officer, analyze_gap, funding_summary, parse_month
from .campaigns import create_campaign
from .assets import create_assets
from .reviews import current_asset
from .models import FundraisingAgentRun, MonthlySubsidyBudget, VerifiedFundingNeed, FundraisingCampaign
from . import creative_execution
from ai_services.fundraising_service.omni import CreativeDeferred

LEASE = timedelta(minutes=30)
TERMINAL = {"awaiting_review", "stale"}


def private_root():
    configured = os.getenv("CAREGRID_AGENT_MEDIA_ROOT", "")
    if not configured or not Path(configured).is_absolute():
        raise ValidationError("Set an absolute, private CAREGRID_AGENT_MEDIA_ROOT.")
    root = Path(configured).resolve()
    # Reject static/media roots and their ancestors as a precaution. Never mount this directory publicly.
    for key in ("STATIC_ROOT", "MEDIA_ROOT", "BASE_DIR"):
        raw = getattr(settings, key, None)
        if raw:
            public = Path(raw).resolve()
            if root == public or public in root.parents or root in public.parents:
                raise ValidationError("Agent video root must be outside web and project directories.")
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    return root


def officer_context(actor_id, ngo_id):
    if not settings.CAREGRID_INTEGRATED_ADMIN or settings.CAREGRID_SHARED_CORE:
        raise PermissionDenied("Consolidated portal mode required.")
    user = get_user_model().objects.filter(pk=actor_id, is_active=True).first()
    if user is None:
        raise PermissionDenied("Configured officer is not active.")
    ctx = context(user)
    if ctx.role != "ngo" or str(ctx.ngo.pk) != str(ngo_id):
        raise PermissionDenied("Configured officer does not manage this NGO.")
    return ctx


@transaction.atomic
def discover(actor_id, ngo_id, month):
    """Only this configured NGO and one verified month; no unverified pledges."""
    ctx = officer_context(actor_id, ngo_id)
    ngo = require_officer(ctx)
    month = parse_month(month)
    need = VerifiedFundingNeed.objects.filter(ngo=ngo, month=month).order_by("-verified_at", "-pk").first()
    if not need or not MonthlySubsidyBudget.objects.filter(ngo=ngo, month=month).exists():
        return None, "missing_verified_inputs"
    gap = analyze_gap(ctx, need.pk)
    if not funding_summary(ctx, gap.pk)["campaign_recommended"]:
        return None, "no_current_positive_gap"
    run = FundraisingAgentRun.objects.filter(gap=gap).first()
    if run:
        return run.pk, run.stage
    if FundraisingCampaign.objects.filter(gap=gap).exists():
        return None, "manual_campaign_exists"
    run = FundraisingAgentRun.objects.create(gap=gap, actor=ctx.user)
    audit(ctx, "fundraising.agent.discovered", run)
    return run.pk, run.stage


@transaction.atomic
def claim(actor_id, ngo_id, run_id, retry=False):
    ctx = officer_context(actor_id, ngo_id)
    ngo = require_officer(ctx)
    run = FundraisingAgentRun.objects.select_for_update().get(pk=run_id, gap__need__ngo=ngo, gap__budget__ngo=ngo)
    if run.actor_id != ctx.user.pk:
        raise PermissionDenied("Use the same authorized officer for this run.")
    if run.stage in TERMINAL:
        return None, run.stage
    if run.lease and run.lease_until and run.lease_until > timezone.now():
        return None, "busy"
    if run.attempts >= 3:
        return None, "attempt_limit"
    if run.attempts and not retry:
        return None, "retry_requires_operator"
    if not funding_summary(ctx, run.gap_id)["campaign_recommended"]:
        run.stage = "stale"
        run.save(update_fields=["stage", "updated_at"])
        return None, "stale"
    run.lease, run.lease_until = uuid4(), timezone.now() + LEASE
    run.attempts += 1
    run.last_error = ""
    run.save(update_fields=["lease", "lease_until", "attempts", "last_error", "updated_at"])
    return run.lease, run.stage


class Runner:
    def __init__(self, actor_id, ngo_id, run_id, lease):
        self.actor_id, self.ngo_id, self.run_id, self.lease = actor_id, ngo_id, run_id, lease

    def locked(self, expected=None):
        ctx = officer_context(self.actor_id, self.ngo_id)
        ngo = require_officer(ctx)
        row = FundraisingAgentRun.objects.select_for_update().get(
            pk=self.run_id, gap__need__ngo=ngo, gap__budget__ngo=ngo, actor=ctx.user)
        if row.lease != self.lease or not row.lease_until or row.lease_until <= timezone.now():
            raise ValidationError("Agent lease expired.")
        if expected and row.stage != expected:
            raise ValidationError("Agent checkpoint changed.")
        if not funding_summary(ctx, row.gap_id)["campaign_recommended"]:
            raise ValidationError("Current funding gap changed.")
        return ctx, ngo, row

    def key(self, purpose):
        return uuid5(NAMESPACE_URL, f"caregrid-agent-v1:{self.run_id}:{purpose}")

    @transaction.atomic
    def snapshot(self, expected):
        ctx, _, row = self.locked(expected)
        return ctx, row

    @transaction.atomic
    def checkpoint(self, stage, next_stage, **fields):
        ctx, _, row = self.locked(stage)
        row.stage, row.lease_until = next_stage, timezone.now() + LEASE
        for field, value in fields.items():
            setattr(row, field, value)
        row.save(update_fields=["stage", "lease_until", "updated_at", *fields.keys()])
        audit(ctx, "fundraising.agent." + next_stage, row)
        return next_stage

    def draft(self):
        ctx, row = self.snapshot("discovered")
        # A2 revalidates scope and sources. The request_key makes persistence idempotent.
        campaign = create_campaign(ctx, gap_id=row.gap_id, request_key=self.key("draft"))
        return self.checkpoint("discovered", "drafted", campaign_id=campaign.pk)

    def assets(self):
        ctx, row = self.snapshot("drafted")
        asset = create_assets(ctx, campaign_id=row.campaign_id, request_key=self.key("asset"))
        return self.checkpoint("drafted", "assets_ready", asset_id=asset.pk)

    def video(self):
        with transaction.atomic():
            ctx, ngo, row = self.locked("assets_ready")
            asset = current_asset(ctx, ngo, row.asset_id)
            if asset.campaign_id != row.campaign_id:
                raise ValidationError("Asset does not match agent campaign.")
            campaign = asset.campaign
            source = digest({"asset": asset.content_digest, "content": campaign.content, "facts": campaign.facts})
            content, amount = dict(campaign.content), campaign.target_amount
            plan = creative_execution.ensure_plan(ctx, row, source)
        root = private_root()
        name = str(self.lease)
        path = root / name
        if plan.provider == "gemini":
            bundle = creative_execution.candidate(self, root, path, plan, amount)
        else:
            # Mock/local mode still exercises the financial creative plan, without paid requests.
            for lang in ("en", "ur"):
                content[f"headline_{lang}"] = plan.plan["languages"][lang]["headline"]
                content[f"script_{lang}"] = " ".join(plan.plan["languages"][lang]["narration"])
            bundle = render_bundle(path, content, amount)
        try:
            with transaction.atomic():
                ctx, ngo, row = self.locked("assets_ready")
                asset = current_asset(ctx, ngo, row.asset_id)
                if source != digest({"asset": asset.content_digest, "content": asset.campaign.content, "facts": asset.campaign.facts}):
                    raise ValidationError("Video source changed during rendering.")
                manifest = {**bundle, **creative_execution.manifest_fields(plan), "directory": name, "source_digest": source,
                            "asset_digest": asset.content_digest, "campaign_id": row.campaign_id}
                manifest["manifest_digest"] = digest(manifest)
                return self.checkpoint("assets_ready", "awaiting_review", manifest=manifest)
        except BaseException:
            # No committed checkpoint references this untrusted output.
            shutil.rmtree(path, ignore_errors=True)
            raise


@transaction.atomic
def defer_creative(run_id, lease):
    # A known pending operation, quota or configuration wait is not a failed attempt.
    row = FundraisingAgentRun.objects.select_for_update().filter(pk=run_id, lease=lease, stage="assets_ready").first()
    if row and row.attempts:
        row.attempts -= 1
        row.save(update_fields=["attempts", "updated_at"])


@transaction.atomic
def release(run_id, lease, error=""):
    row = FundraisingAgentRun.objects.select_for_update().filter(pk=run_id, lease=lease).first()
    if row:
        row.lease = row.lease_until = None
        row.last_error = error
        row.save(update_fields=["lease", "lease_until", "last_error", "updated_at"])


def tick(actor_id, ngo_id, month, *, retry=False):
    run_id, result = discover(actor_id, ngo_id, month)
    if run_id is None:
        return {"run_id": None, "stage": result}
    token, stage = claim(actor_id, ngo_id, run_id, retry)
    if token is None:
        return {"run_id": run_id, "stage": stage}
    error = ""
    try:
        state = run_graph(Runner(actor_id, ngo_id, run_id, token), stage)
        return {"run_id": run_id, "stage": state["stage"]}
    except CreativeDeferred as exc:
        defer_creative(run_id, token)
        return {"run_id": run_id, "stage": exc.code}
    except Exception as exc:
        # Do not expose provider responses, private filenames or content in logs.
        error = type(exc).__name__[:80]
        return {"run_id": run_id, "stage": "failed", "error_type": error}
    finally:
        release(run_id, token, error)


@transaction.atomic
def list_runs(ctx):
    ngo = require_officer(ctx)
    rows = FundraisingAgentRun.objects.filter(gap__need__ngo=ngo, gap__budget__ngo=ngo).order_by("-pk")[:50]
    return [{"id": row.pk, "gap_id": row.gap_id, "campaign_id": row.campaign_id,
             "asset_id": row.asset_id, "stage": row.stage, "attempts": row.attempts,
             "last_error": row.last_error, "manifest_digest": row.manifest.get("manifest_digest"),
             "publication_authorized": False} for row in rows]


@transaction.atomic
def review_file(ctx, run_id, lang, extension):
    ngo = require_officer(ctx)
    row = FundraisingAgentRun.objects.filter(pk=run_id, gap__need__ngo=ngo, gap__budget__ngo=ngo,
                                              stage="awaiting_review").first()
    if not row or lang not in ("en", "ur") or extension not in ("mp4", "srt", "png"):
        raise NotFound("Video draft not found.")
    asset = current_asset(ctx, ngo, row.asset_id)
    manifest = dict(row.manifest)
    expected = manifest.pop("manifest_digest", "")
    source = digest({"asset": asset.content_digest, "content": asset.campaign.content, "facts": asset.campaign.facts})
    if (expected != digest(manifest) or manifest.get("source_digest") != source
            or manifest.get("asset_digest") != asset.content_digest or asset.campaign_id != row.campaign_id
            or manifest.get("publication_authorized") is not False):
        raise ValidationError("Video draft failed integrity or currentness check.")
    creative_execution.verify_manifest(row, manifest, source)
    try:
        name = str(UUID(manifest["directory"]))
        filename = f"{lang}.{extension}"
        info = manifest["languages"][lang]["files"][filename]
        root = private_root()
        path = root / name / filename
        if path.is_symlink() or path.parent.is_symlink() or path.resolve().parent != root / name:
            raise ValueError()
        if not path.is_file() or not 0 < path.stat().st_size <= MAX_BYTES or path.stat().st_size != info["size"] or sha256(path) != info["sha256"]:
            raise ValueError()
        return path.open("rb"), filename
    except (KeyError, TypeError, ValueError, OSError):
        raise NotFound("Video file is missing or failed integrity check.") from None
