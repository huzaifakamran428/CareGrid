"""CAR-310 A5: durable, retryable SANDBOX-only publishing jobs.

The sandbox has no external side effects. Simulation and the attempt log commit
atomically. Live adapters require a separate reviewed integration.
"""
from datetime import datetime, timedelta, timezone as dt_timezone
from django.db import transaction
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import APIException, ValidationError

from mobile_api.workflow_common import audit, context, get
from .campaigns import parse_key
from .fundraising import require_officer
from .models import PublicationAttempt, PublicationJob
from .reviews import approved_asset, scoped_reviews

DUE_STATES = ("scheduled", "retry")


def schedule_date(value):
    try:
        date = value if isinstance(value, datetime) else parse_datetime(value) if isinstance(value, str) else None
    except (TypeError, ValueError):
        date = None
    if date is None or timezone.is_naive(date):
        raise ValidationError("Use an ISO-8601 timestamp with a timezone offset.")
    return date.astimezone(dt_timezone.utc)


def scoped_jobs(ngo):
    return PublicationJob.objects.filter(
        approval__asset__campaign__gap__need__ngo=ngo,
        approval__asset__campaign__gap__budget__ngo=ngo)


@transaction.atomic
def schedule(ctx, *, approval_id, expected_digest, platform, scheduled_for, request_key):
    ngo = require_officer(ctx)
    key = parse_key(request_key)
    if not isinstance(platform, str) or platform not in PublicationJob.Platform.values:
        raise ValidationError("Unsupported social platform.")
    when = schedule_date(scheduled_for)
    approval = get(scoped_reviews(ngo), approval_id)
    asset = approved_asset(ctx, ngo, approval)
    if expected_digest != asset.content_digest:
        raise ValidationError("Scheduled content must match the exact approved digest.")
    existing = PublicationJob.objects.filter(approval=approval, request_key=key).first()
    if existing:
        if (existing.platform == platform and existing.scheduled_for == when
                and existing.content_digest == expected_digest):
            return existing
        raise ValidationError("Request key already used with different scheduling data.")
    if when <= timezone.now():
        raise ValidationError("Choose a future schedule time.")
    if PublicationJob.objects.filter(approval=approval, platform=platform).exists():
        raise ValidationError("A publication job already exists for this asset and platform.")
    item = PublicationJob.objects.create(approval=approval, content_digest=asset.content_digest,
        platform=platform, scheduled_for=when, next_attempt_at=when, request_key=key,
        scheduled_by=ctx.user, mode="sandbox")
    audit(ctx, "fundraising.publication.scheduled_sandbox", item)
    return item


def sandbox_publish(job, asset):
    """Deterministic synthetic receipt; never contacts a social platform."""
    if job.mode != "sandbox" or job.content_digest != asset.content_digest:
        raise ValueError("Invalid sandbox request.")
    return f"sandbox:{job.platform}:{job.pk}:{job.request_key}"


@transaction.atomic
def dispatch(job_id):
    # Acquire NGO scope before job row, matching scheduling/review lock order.
    stub = PublicationJob.objects.select_related("scheduled_by", "approval__asset__campaign__gap__need__ngo").filter(pk=job_id).first()
    if not stub:
        return None
    ngo = None
    try:
        ctx = context(stub.scheduled_by)
        ngo = require_officer(ctx)
    except APIException:
        pass
    job = PublicationJob.objects.select_for_update().get(pk=stub.pk)
    now = timezone.now()
    if job.status not in DUE_STATES or job.next_attempt_at > now:
        return job.status
    try:
        if ngo is None or ngo.pk != stub.approval.asset.campaign.gap.need.ngo_id:
            raise ValidationError("Scheduling officer no longer authorized.")
        if job.mode != "sandbox":
            raise ValidationError("Only sandbox jobs are supported.")
        asset = approved_asset(ctx, ngo, job.approval)
        if job.content_digest != asset.content_digest:
            raise ValidationError("Scheduled content was superseded.")
    except APIException:
        job.status, job.last_error, job.finished_at = "blocked", "approval_or_authorization_invalid", now
        job.save(update_fields=["status", "last_error", "finished_at"])
        return job.status
    if job.attempts >= job.max_attempts:
        job.status, job.last_error, job.finished_at = "failed", "retry_limit", now
        job.save(update_fields=["status", "last_error", "finished_at"])
        return job.status
    job.attempts += 1
    try:
        receipt = sandbox_publish(job, asset)
        if not isinstance(receipt, str) or not receipt.startswith("sandbox:") or len(receipt) > 100:
            raise ValueError("Invalid synthetic receipt.")
    except TimeoutError:
        job.last_error = "sandbox_transient_failure"
        if job.attempts < job.max_attempts:
            job.status = "retry"
            job.next_attempt_at = now + timedelta(seconds=30 * 2 ** (job.attempts - 1))
        else:
            job.status, job.finished_at = "failed", now
    except (ValueError, OSError):
        job.status, job.last_error, job.finished_at = "failed", "sandbox_provider_failure", now
    else:
        job.status, job.receipt_id, job.last_error, job.finished_at = "simulated", receipt, "", now
    PublicationAttempt.objects.create(job=job, number=job.attempts,
        outcome=job.status, detail=job.last_error, receipt_id=job.receipt_id)
    job.save(update_fields=["attempts", "status", "next_attempt_at", "receipt_id", "last_error", "finished_at"])
    return job.status


def run_due(limit=50):
    if not isinstance(limit, int) or not 1 <= limit <= 200:
        raise ValueError("Limit must be between 1 and 200.")
    ids = list(PublicationJob.objects.filter(status__in=DUE_STATES,
        next_attempt_at__lte=timezone.now()).order_by("next_attempt_at", "pk").values_list("pk", flat=True)[:limit])
    return [(pk, dispatch(pk)) for pk in ids]


@transaction.atomic
def job_summary(ctx, job_id):
    ngo = require_officer(ctx)
    job = get(scoped_jobs(ngo), job_id)
    return {"id": job.pk, "approval_id": job.approval_id, "platform": job.platform,
            "mode": job.mode, "status": job.status, "scheduled_for": job.scheduled_for,
            "next_attempt_at": job.next_attempt_at, "content_digest": job.content_digest,
            "attempts": job.attempts, "max_attempts": job.max_attempts,
            "last_error": job.last_error, "receipt_id": job.receipt_id,
            "live_publication": False,
            "attempt_log": list(job.attempt_log.values("number", "outcome", "detail", "receipt_id", "created_at"))}
