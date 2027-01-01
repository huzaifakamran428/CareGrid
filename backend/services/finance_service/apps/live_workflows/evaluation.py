"""Phase 5: measured cumulative snapshots; no donation inference or publishing."""
import hashlib
import os
import re
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid5, NAMESPACE_URL
from django.db import transaction
from django.core.cache import cache
from django.db.models import Count, Sum, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound, ValidationError, Throttled
from mobile_api.workflow_common import audit
from ai_services.fundraising_service import social_connector as meta
from ai_services.fundraising_service.evaluation_metrics import summarize, compare
from .fundraising import require_officer
from .agent import officer_context
from . import social_accounts as accounts
from .models import (FundraisingAgentRun, VideoSocialPublication, SocialViewerExchange,
                     SocialCampaignEvaluation, SocialDonationEvidence)


def runs(ngo):
    return FundraisingAgentRun.objects.filter(gap__need__ngo=ngo, gap__budget__ngo=ngo)


def run_for(ngo, pk):
    row = runs(ngo).filter(pk=pk).first()
    if not row:
        raise NotFound("Agent run not found.")
    return row


def validate_mode(mode):
    if mode not in ("sandbox", "live"):
        raise ValidationError("Select sandbox or live.")


def confirmed(qs):
    return qs.filter(mode="live", decision="approved", status="published").exclude(receipt_id="")


def observe(run, mode, ngo, *, remote=False):
    pubs = VideoSocialPublication.objects.filter(run=run, mode=mode)
    counts = list(pubs.values("status").annotate(count=Count("pk")))
    live = confirmed(pubs)
    if mode == "live":
        counts.append({"status": "confirmed", "count": live.count()})
    events = SocialViewerExchange.objects.filter(publication__in=live if mode == "live" else pubs.filter(status="simulated"))
    groups = []
    for group in events.values("status", "intent").annotate(
            count=Count("pk"), receipt_count=Count("pk", filter=~Q(receipt_id=""))):
        n = group.pop("receipt_count")
        if mode == "live" and group["status"] == "sent":
            if n:
                groups.append({"status": "confirmed_reply", "intent": group["intent"], "count": n})
            if n < group["count"]:
                groups.append({"status": "sent_without_receipt", "intent": group["intent"], "count": group["count"] - n})
        else:
            groups.append(group)
    evidence = SocialDonationEvidence.objects.filter(publication__in=live).aggregate(count=Count("pk"), total=Sum("amount"))
    views = []
    if mode == "live":
        for pub in live.order_by("pk"):
            value, state = None, "not_requested"
            if remote and accounts.live_enabled_for(ngo.pk) and os.getenv("CAREGRID_SOCIAL_INSIGHTS_LIVE") == "1":
                try:
                    value = accounts.connector(ngo.pk, pub.page_id).lifetime_video_views(pub.receipt_id)
                    state = "observed"
                except (meta.SocialConfigError, meta.SocialRemoteError):
                    state = "unavailable"
            views.append({"publication_id": pub.pk, "language": pub.language,
                          "lifetime_views": value, "state": state})
    report = summarize(counts, groups, mode, views, evidence["count"], evidence["total"])
    target = run.gap.shortfall
    report["original_verified_gap_pkr"] = format(target, ".2f")
    report["observed_channels"] = {g["channel"]: g["count"] for g in events.values("channel").annotate(count=Count("pk"))}
    if mode == "live":
        report["attribution_note"] += " Messenger interactions are Page-level assistance, not proof of campaign attribution."
    report["attested_receipts_percent_of_original_gap"] = (
        round(float(evidence["total"] / target * 100), 2)
        if mode == "live" and evidence["count"] and target > 0 else None)
    return report


def serialize(row):
    return {"id": row.pk, "mode": row.mode, "run_id": row.run_id,
            "created_at": row.created_at, "observations": row.observations}


def snapshot(ctx, run_id, mode, request_key, *, remote=False):
    validate_mode(mode)
    try:
        key = UUID(str(request_key))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("A UUID request key is required.") from None
    with transaction.atomic():
        ngo = require_officer(ctx)
        run = run_for(ngo, run_id)
        existing = SocialCampaignEvaluation.objects.filter(run=run, mode=mode, request_key=key).first()
        if existing:
            return serialize(existing)
    result = observe(run, mode, ngo, remote=remote)
    with transaction.atomic():
        ngo = require_officer(ctx)
        run = run_for(ngo, run_id)
        row, created = SocialCampaignEvaluation.objects.get_or_create(run=run, mode=mode, request_key=key,
            defaults={"recorded_by": ctx.user, "observations": result})
        if created:
            audit(ctx, "fundraising.social.evaluated", row)
    return serialize(row)


@transaction.atomic
def history(ctx, run_id, mode):
    ngo = require_officer(ctx)
    validate_mode(mode)
    run = run_for(ngo, run_id)
    snapshots = [serialize(row) for row in SocialCampaignEvaluation.objects.filter(run=run, mode=mode).order_by("-pk")[:10]]
    return {"current": observe(run, mode, ngo), "snapshots": snapshots,
            "latest_snapshot_change": compare(snapshots[0]["observations"], snapshots[1]["observations"])
            if len(snapshots) >= 2 else None}


@transaction.atomic
def record_receipt(ctx, publication_id, *, reference, amount, received_at, confirmed_settled):
    ngo = require_officer(ctx)
    pub = confirmed(VideoSocialPublication.objects.filter(run__gap__need__ngo=ngo,
        run__gap__budget__ngo=ngo)).select_for_update().filter(pk=publication_id).first()
    if not pub:
        raise NotFound("Confirmed live publication not found.")
    if (confirmed_settled is not True or not isinstance(reference, str)
            or not re.fullmatch(r"[A-Za-z0-9._:-]{6,100}", reference)
            or not isinstance(amount, str) or not re.fullmatch(r"[0-9]{1,10}(?:\.[0-9]{1,2})?", amount)):
        raise ValidationError("Use an opaque finance record reference, exact PKR amount and explicit settlement confirmation.")
    value = Decimal(amount)
    try:
        day = date.fromisoformat(received_at)
    except (TypeError, ValueError):
        raise ValidationError("Invalid settlement date.") from None
    if value <= 0 or not pub.updated_at.date() <= day <= timezone.localdate():
        raise ValidationError("Invalid settlement amount or date.")
    token = hashlib.sha256(f"{ngo.pk}:{reference.casefold()}".encode()).hexdigest()
    from financial_intelligence.models import ReceiptReconciliation
    existing_allocation = ReceiptReconciliation.objects.filter(reference_digest=token).first()
    if existing_allocation and (existing_allocation.ngo_id != ngo.pk or existing_allocation.amount != value or existing_allocation.received_at != day):
        raise ValidationError("This reference conflicts with a reconciled settlement.")
    row, created = SocialDonationEvidence.objects.get_or_create(reference_digest=token,
        defaults={"publication": pub, "recorded_by": ctx.user, "amount": value, "received_at": day})
    if row.publication_id != pub.pk or row.amount != value or row.received_at != day:
        raise ValidationError("This finance reference is already registered with different evidence.")
    if created:
        audit(ctx, "fundraising.social.receipt_attested", row)
    return {"id": row.pk, "publication_id": pub.pk, "recorded_pkr": str(row.amount), "received_at": day,
            "verification": "officer_attested_external_settlement"}


def refresh_snapshot(ctx, run_id, mode, request_key):
    """Manual refresh may collect real insights; enforce a short remote cooldown."""
    validate_mode(mode)
    try:
        key = UUID(str(request_key))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("A UUID request key is required.") from None
    with transaction.atomic():
        ngo = require_officer(ctx)
        run = run_for(ngo, run_id)
        existing = SocialCampaignEvaluation.objects.filter(run=run, mode=mode, request_key=key).first()
        if existing:
            return serialize(existing)
        has_confirmed = confirmed(VideoSocialPublication.objects.filter(run=run)).exists()
    remote = (mode == "live" and has_confirmed and accounts.live_enabled_for(ngo.pk)
              and os.getenv("CAREGRID_SOCIAL_INSIGHTS_LIVE") == "1")
    if remote and not cache.add(f"caregrid:manual-insights:{ngo.pk}:{run.pk}", 1, timeout=60):
        raise Throttled(wait=60, detail="Live insights were recently requested; wait before refreshing again.")
    return snapshot(ctx, run_id, mode, key, remote=remote)


def worker_tick(actor_id, ngo_id, limit=5):
    ctx = officer_context(actor_id, ngo_id)
    with transaction.atomic():
        ngo = require_officer(ctx)
    now = timezone.now()
    day = timezone.localdate().isoformat()
    result = []
    # Sandbox remains daily. Live sampling starts only after publication is
    # confirmed; 15-minute UTC slots refresh insights during the first 7 days.
    # Older campaigns are sampled daily. Both lanes remain idempotent.
    sandbox_key = uuid5(NAMESPACE_URL, f"caregrid-social-evaluation-v1:{day}:sandbox")
    sandbox = runs(ngo).filter(social_publications__mode="sandbox").exclude(
        evaluations__in=SocialCampaignEvaluation.objects.filter(mode="sandbox", request_key=sandbox_key)).distinct()
    for pk in sandbox.order_by("pk").values_list("pk", flat=True)[:limit]:
        row = snapshot(ctx, pk, "sandbox", sandbox_key)
        result.append({"run_id": pk, "mode": "sandbox", "snapshot_id": row["id"]})
    if not accounts.live_enabled_for(ngo.pk):
        return result
    from datetime import timedelta
    confirmed_rows = confirmed(VideoSocialPublication.objects.filter(run__in=runs(ngo)))
    recent_ids = confirmed_rows.filter(updated_at__gte=now-timedelta(days=7)).values("run_id")
    live_ids = confirmed_rows.values("run_id")
    remote = os.getenv("CAREGRID_SOCIAL_INSIGHTS_LIVE") == "1"
    suffix = "remote" if remote else "local"
    groups = (
        (runs(ngo).filter(pk__in=recent_ids), str(int(now.timestamp())//900)),
        (runs(ngo).filter(pk__in=live_ids).exclude(pk__in=recent_ids), day),
    )
    remaining = limit
    for eligible, slot in groups:
        if remaining <= 0:
            break
        key = uuid5(NAMESPACE_URL, f"caregrid-social-evaluation-v2:live:{slot}:{suffix}")
        eligible = eligible.exclude(evaluations__in=SocialCampaignEvaluation.objects.filter(mode="live", request_key=key))
        for pk in eligible.order_by("pk").values_list("pk", flat=True)[:remaining]:
            row = snapshot(ctx, pk, "live", key, remote=remote)
            result.append({"run_id": pk, "mode": "live", "snapshot_id": row["id"]})
            remaining -= 1
    return result
