"""CAR-310 A7: observed internal metrics, manual baseline and actionable feedback."""
from django.db import transaction
from rest_framework.exceptions import ValidationError

from mobile_api.workflow_common import audit, get
from .campaigns import parse_key
from .fundraising import require_officer
from .models import (CampaignApproval, CampaignAsset, CampaignManualBaseline,
                     CampaignMetric, DonorExchange, FundraisingCampaign,
                     PublicationAttempt, PublicationJob)


def scoped_campaigns(ngo):
    return FundraisingCampaign.objects.filter(gap__need__ngo=ngo, gap__budget__ngo=ngo)


@transaction.atomic
def record_manual_baseline(ctx, *, campaign_id, duration_ms, evidence_reference, confirmed):
    ngo = require_officer(ctx)
    campaign = get(scoped_campaigns(ngo), campaign_id, lock=True)
    if (confirmed is not True or isinstance(duration_ms, bool) or not isinstance(duration_ms, int)
            or not 1 <= duration_ms <= 86400000 or not isinstance(evidence_reference, str)
            or not 1 <= len(evidence_reference.strip()) <= 200):
        raise ValidationError("Confirm a measured manual drafting duration and evidence reference.")
    evidence_reference = evidence_reference.strip()
    row = CampaignManualBaseline.objects.filter(campaign=campaign).first()
    if row:
        if row.duration_ms != duration_ms or row.evidence_reference != evidence_reference:
            raise ValidationError("Manual evaluation baseline is immutable.")
        return row
    row = CampaignManualBaseline.objects.create(campaign=campaign, duration_ms=duration_ms,
        evidence_reference=evidence_reference, recorded_by=ctx.user)
    audit(ctx, "fundraising.baseline.recorded", row)
    return row


def rate(n, d):
    return round(100 * n / d, 2) if d else None


def observe(campaign):
    assets = CampaignAsset.objects.filter(campaign=campaign)
    approvals = CampaignApproval.objects.filter(asset__campaign=campaign)
    jobs = PublicationJob.objects.filter(approval__asset__campaign=campaign, mode="sandbox")
    attempts = PublicationAttempt.objects.filter(job__in=jobs)
    exchanges = DonorExchange.objects.filter(approval__asset__campaign=campaign)
    reviewed, approved = approvals.count(), approvals.filter(decision="approved").count()
    rejected = approvals.filter(decision="rejected").count()
    simulated = jobs.filter(status="simulated").count()
    failed = jobs.filter(status="failed").count()
    blocked = jobs.filter(status="blocked").count()
    retry = attempts.filter(outcome="retry").count()
    answered = exchanges.filter(outcome="answered").count()
    escalated = exchanges.filter(outcome="escalated").count()
    total_exchanges = answered + escalated
    baseline = CampaignManualBaseline.objects.filter(campaign=campaign).first()
    generation_ms = campaign.generation_duration_ms
    manual_ms = baseline.duration_ms if baseline else None
    recommendations = []
    if rejected:
        recommendations.append("Review rejected versions and improve the next campaign before requesting approval.")
    if escalated:
        recommendations.append("Review unresolved donor categories and expand human-approved FAQ coverage before the next campaign.")
    if failed or blocked or retry:
        recommendations.append("Investigate sandbox failure/retry/authorization records before deploying a live connector.")
    if not recommendations:
        recommendations.append("Continue gathering reviewed campaign evidence; do not infer donation impact from missing data.")
    return {
        "asset_versions": assets.count(),
        "review": {"reviewed": reviewed, "approved": approved, "rejected": rejected,
                   "approval_rate_percent": rate(approved, reviewed)},
        "donor_assistant": {"answered": answered, "escalated": escalated,
                           "grounded_answer_rate_percent": rate(answered, total_exchanges)},
        "sandbox": {"scheduled_jobs": jobs.count(), "simulated": simulated,
                    "failed": failed, "blocked": blocked, "retry_attempts": retry,
                    "total_attempts": attempts.count(),
                    "successful_terminal_job_percent": rate(simulated, simulated + failed + blocked),
                    "duplicate_jobs": jobs.count() - jobs.values("approval_id", "platform").distinct().count()},
        "generation": {"provider": campaign.generation_provider,
                       "model": campaign.generation_model,
                       "observed_provider_call_ms": generation_ms,
                       "manual_draft_ms_human_attested": manual_ms,
                       "manual_minus_provider_call_ms": manual_ms - generation_ms if manual_ms is not None and generation_ms is not None else None,
                       "comparison_scope": "Draft generation only; not end-to-end media, review or real-world impact."},
        "live_external": {"impressions": None, "clicks": None, "confirmed_donations": None,
                          "donation_conversion_rate_percent": None, "factual_accuracy_percent": None,
                          "status": "unavailable_not_measured"},
        "recommendations": recommendations,
        "limitations": ["Sandbox results are not live publication or social engagement.",
                        "Grounded retrieval coverage is not independently measured factual accuracy.",
                        "Manual baseline is human-attested; mock provider timing is not AI model performance."],
    }


@transaction.atomic
def snapshot(ctx, *, campaign_id, request_key):
    ngo = require_officer(ctx)
    campaign = get(scoped_campaigns(ngo), campaign_id, lock=True)
    key = parse_key(request_key)
    existing = CampaignMetric.objects.filter(campaign=campaign, request_key=key).first()
    if existing:
        return existing
    row = CampaignMetric.objects.create(campaign=campaign, request_key=key,
        observations=observe(campaign), recorded_by=ctx.user)
    audit(ctx, "fundraising.metrics.snapshot", row)
    return row


@transaction.atomic
def analytics_summary(ctx, campaign_id):
    ngo = require_officer(ctx)
    campaign = get(scoped_campaigns(ngo), campaign_id)
    latest = CampaignMetric.objects.filter(campaign=campaign).first()
    return {"campaign_id": campaign.pk, "observations": observe(campaign),
            "latest_snapshot": {"id": latest.pk, "created_at": latest.created_at,
                                "observations": latest.observations} if latest else None}


@transaction.atomic
def future_recommendations(ctx):
    ngo = require_officer(ctx)
    rows = CampaignMetric.objects.filter(campaign__gap__need__ngo=ngo,
        campaign__gap__budget__ngo=ngo).order_by("-created_at", "-pk")
    result, seen_campaigns = [], set()
    for row in rows[:100]:
        if row.campaign_id in seen_campaigns:
            continue
        seen_campaigns.add(row.campaign_id)
        result.append({"campaign_id": row.campaign_id, "snapshot_id": row.pk,
                       "recommendations": row.observations["recommendations"]})
        if len(result) == 5:
            break
    return result
