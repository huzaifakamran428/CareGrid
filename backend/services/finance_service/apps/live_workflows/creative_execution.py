"""Orchestrate safe planning, one-shot Gemini submission, recovery and private rendering."""
from datetime import timedelta
from pathlib import Path
from uuid import UUID

from django.conf import settings
from django.db import transaction, IntegrityError
from django.utils import timezone
from rest_framework.exceptions import ValidationError, NotFound

from mobile_api.eligibility import today
from mobile_api.workflow_common import audit
from financial_intelligence.models import FinancialSnapshot
from ai_services.fundraising_service import creative_plan, omni, professional_video
from ai_services.fundraising_service.video import digest, sha256, check_tools
from .models import CampaignCreativePlan, CampaignVideoJob, CampaignVideoQuota, FundraisingAgentRun
from .fundraising import require_officer
from .reviews import current_asset


def checked(plan, source):
    try:
        return creative_plan.validate_plan(plan.plan, source, plan.plan_digest, plan.provider, plan.model)
    except (ValueError, KeyError, TypeError, ArithmeticError):
        raise ValidationError("Creative plan failed integrity validation.") from None


def ensure_plan(ctx, row, source):
    """Called inside Runner.locked after the current asset and funding checks."""
    existing = CampaignCreativePlan.objects.filter(run=row).first()
    if existing:
        if existing.source_digest != source:
            raise ValidationError("Creative source changed.")
        checked(existing, source)
        return existing
    provider, model = omni.config()
    gap = row.gap
    snapshot = FinancialSnapshot.objects.filter(ngo=gap.need.ngo, month=gap.need.month).order_by("-pk").first()
    # Do not search past a newer blocked or differently reconciled observation.
    matching = (snapshot and not snapshot.blocked and snapshot.need_id == gap.need_id
                and snapshot.effective_need == gap.verified_amount
                and snapshot.authorized_budget == gap.authorized_amount and snapshot.shortfall == gap.shortfall)
    summary = {"metrics": snapshot.metrics, "eligible_unfunded": snapshot.eligible_unfunded,
               "priority": snapshot.priority} if matching else None
    plan = creative_plan.make_plan(verified=gap.verified_amount, shortfall=gap.shortfall, snapshot=summary,
        source=source, provider=provider, model=model)
    record = CampaignCreativePlan.objects.create(run=row, source_digest=source, plan=plan,
        plan_digest=digest(plan), provider=provider, model=model)
    audit(ctx, "fundraising.creative.planned", record)
    return record


def media_path(root, plan):
    root = Path(root)
    root_folder = root / "creative-sources"
    work = root_folder / str(UUID(str(plan.work_key)))
    # Never use provider filenames, remote URLs or a path from a model response.
    for folder in (root_folder, work):
        if folder.is_symlink():
            raise ValidationError("Unsafe private source directory.")
        folder.mkdir(mode=0o700, exist_ok=True)
    if not work.resolve().is_relative_to(root.resolve()) or (work / "source.mp4").is_symlink():
        raise ValidationError("Unsafe private source path.")
    return work / "source.mp4"


def check_current_asset(ctx, row, plan):
    asset = current_asset(ctx, ctx.ngo, row.asset_id)
    if asset.campaign_id != row.campaign_id:
        raise ValidationError("Asset does not match agent campaign.")
    source = digest({"asset": asset.content_digest, "content": asset.campaign.content, "facts": asset.campaign.facts})
    checked(plan, source)


@transaction.atomic
def reserve_submission(runner, plan, limit):
    ctx, _, row = runner.locked("assets_ready")
    if row.pk != plan.run_id or plan.provider != "gemini":
        raise ValidationError("Invalid creative job scope.")
    check_current_asset(ctx, row, plan)
    job = CampaignVideoJob.objects.select_for_update().filter(plan=plan).first()
    if job:
        if job.status == "submitting":
            # A former worker reserved the charge, but never persisted the response ID.
            # Do not make another POST, even if the previous provider call actually failed.
            job.status, job.error_code = "uncertain", "submission_outcome_unknown"
            job.save(update_fields=["status", "error_code", "updated_at"])
        return job, False
    quota, _ = CampaignVideoQuota.objects.get_or_create(day=today())
    quota = CampaignVideoQuota.objects.select_for_update().get(pk=quota.pk)
    if quota.reserved >= limit:
        raise omni.CreativeDeferred("video_daily_quota_reached")
    quota.reserved += 1
    quota.save(update_fields=["reserved"])
    job = CampaignVideoJob.objects.create(plan=plan)
    audit(ctx, "fundraising.video.submission_reserved", job)
    return job, True


@transaction.atomic
def record_submission(job_id, result):
    job = CampaignVideoJob.objects.select_for_update().get(pk=job_id)
    # The response is bound to the reserved job even when a worker loses its lease.
    if job.status not in ("submitting", "uncertain") or job.operation_id:
        raise ValidationError("Video submission state changed.")
    operation_id = omni.valid_id(result.get("id"))
    if CampaignVideoJob.objects.exclude(pk=job.pk).filter(operation_id=operation_id).exists():
        job.status, job.error_code = "uncertain", "duplicate_provider_interaction"
        job.save(update_fields=["status", "error_code", "updated_at"])
        return None
    job.operation_id, job.status, job.error_code = operation_id, "submitted", ""
    job.save(update_fields=["operation_id", "status", "error_code", "updated_at"])
    return job


def update_status(job, status, code):
    CampaignVideoJob.objects.filter(pk=job.pk, status=job.status).update(
        status=status, error_code=code[:64], updated_at=timezone.now())


@transaction.atomic
def confirm_source(runner, plan, job, info, temp_path, path):
    ctx, _, run = runner.locked("assets_ready")
    if run.pk != plan.run_id:
        raise ValidationError("Creative plan scope changed.")
    check_current_asset(ctx, run, plan)
    locked = CampaignVideoJob.objects.select_for_update().get(pk=job.pk, plan=plan)
    if locked.status != "submitted" or locked.operation_id != job.operation_id:
        raise ValidationError("Video job changed while validating media.")
    if temp_path.stat().st_size != info["size"] or sha256(temp_path) != info["sha256"]:
        raise ValidationError("Normalized media changed.")
    temp_path.replace(path)
    locked.status, locked.source_sha256, locked.source_size, locked.error_code = "ready", info["sha256"], info["size"], ""
    locked.save(update_fields=["status", "source_sha256", "source_size", "error_code", "updated_at"])
    audit(ctx, "fundraising.video.source_ready", locked)
    return locked


def ready_source(runner, root, plan):
    """Only one POST per run. Each later tick retrieves an existing interaction by GET."""
    if (getattr(settings, "CAREGRID_PRIVATE_PILOT", False)
            or not getattr(settings, "CAREGRID_PORTAL_POSTGRES", False)
            or not getattr(settings, "CAREGRID_INTEGRATED_ADMIN", False)
            or getattr(settings, "CAREGRID_SHARED_CORE", True)):
        raise omni.CreativeDeferred("video_configuration_required")
    key, limit = omni.require_live()
    # Check local tools before reserving a billable request.
    tools = check_tools()
    path = media_path(root, plan)
    job, created = reserve_submission(runner, plan, limit)
    if job.status in ("failed", "uncertain"):
        raise omni.CreativeDeferred("video_operator_required")
    if job.status == "ready":
        if not path.is_file() or path.stat().st_size != job.source_size or sha256(path) != job.source_sha256:
            raise omni.CreativeDeferred("video_source_missing_or_changed")
        return path, job, tools
    result = None
    if created:
        # Immediately recheck permission before the one billable operation.
        # If this fails before calling Google, the reservation is conservative and not replayed.
        runner.snapshot("assets_ready")
        try:
            result = omni.submit(key, plan.plan["prompt"])
            job = record_submission(job.pk, result)
            if job is None:
                raise omni.CreativeDeferred("video_operator_required")
        except omni.VideoProviderError as exc:
            update_status(job, "failed" if exc.terminal else "uncertain", exc.code)
            raise omni.CreativeDeferred("video_operator_required") from None
        except IntegrityError:
            update_status(job, "uncertain", "provider_interaction_conflict")
            raise omni.CreativeDeferred("video_operator_required") from None
    if job.status != "submitted":
        raise omni.CreativeDeferred("video_operator_required")
    runner.snapshot("assets_ready")
    if timezone.now() - job.requested_at > timedelta(hours=12):
        update_status(job, "failed", "provider_recovery_window_elapsed")
        raise omni.CreativeDeferred("video_operator_required")
    if result is None:
        try:
            result = omni.poll(key, job.operation_id)
        except omni.VideoProviderError as exc:
            if exc.terminal and exc.code == "provider_http_404":
                update_status(job, "failed", exc.code)
                raise omni.CreativeDeferred("video_operator_required") from None
            # Known ID makes polling safe. Never issue a fresh POST.
            update_status(job, "submitted", exc.code)
            raise omni.CreativeDeferred("video_generation_pending") from None
    try:
        raw = omni.extract_video(result)
    except omni.VideoProviderError as exc:
        update_status(job, "failed", exc.code)
        raise omni.CreativeDeferred("video_operator_required") from None
    # Result has no trusted file path. Normalize locally, stripping all remote audio.
    temp_path = path.with_name(str(UUID(str(runner.lease))) + ".mp4")
    try:
        info = professional_video.normalize_source(raw, temp_path, tools[0], tools[1])
        del raw, result
        job = confirm_source(runner, plan, job, info, temp_path, path)
    finally:
        temp_path.unlink(missing_ok=True)
    return path, job, tools


def candidate(runner, root, destination, plan, amount):
    """No fallback to a local preview if Google was explicitly selected."""
    checked(plan, plan.source_digest)
    footage, job, tools = ready_source(runner, root, plan)
    runner.snapshot("assets_ready")
    result = professional_video.render_bundle(destination, plan.plan, amount, footage, tools=tools)
    return {**result, "provider_source_sha256": job.source_sha256}


def manifest_fields(plan):
    return {"creative_plan_digest": plan.plan_digest, "video_provider": plan.provider,
            "video_model": plan.model}


def verify_manifest(row, manifest, source):
    """Legacy candidates remain unchanged; new ones bind the exact plan to the MP4 approval."""
    plan = CampaignCreativePlan.objects.filter(run=row).first()
    if not plan:
        if any(k in manifest for k in ("creative_plan_digest", "video_provider", "video_model")):
            raise ValidationError("Creative plan missing.")
        return
    if plan.source_digest != source or any(manifest.get(k) != v for k, v in manifest_fields(plan).items()):
        raise ValidationError("Video creative plan changed.")
    checked(plan, source)
    if plan.provider == "gemini":
        job = CampaignVideoJob.objects.filter(plan=plan, status="ready").first()
        if not job or manifest.get("provider_source_sha256") != job.source_sha256:
            raise ValidationError("Gemini source does not match the review manifest.")


@transaction.atomic
def creative_status(ctx, run_id):
    ngo = require_officer(ctx)
    run = FundraisingAgentRun.objects.filter(pk=run_id, gap__need__ngo=ngo, gap__budget__ngo=ngo).first()
    if not run:
        raise NotFound("Agent run not found.")
    plan = CampaignCreativePlan.objects.filter(run=run).first()
    if not plan:
        return {"run_id": run.pk, "stage": run.stage, "creative_plan": None, "video_job": None, "publication_authorized": False}
    checked(plan, plan.source_digest)
    try:
        check_current_asset(ctx, run, plan)
        current = True
    except ValidationError:
        current = False
    job = CampaignVideoJob.objects.filter(plan=plan).first()
    return {"run_id": run.pk, "stage": run.stage, "current": current, "creative_plan": plan.plan,
            "plan_digest": plan.plan_digest, "created_at": plan.created_at,
            "video_job": {"status": job.status, "error_code": job.error_code,
                          "requested_at": job.requested_at, "updated_at": job.updated_at} if job else None,
            "publication_authorized": False}
