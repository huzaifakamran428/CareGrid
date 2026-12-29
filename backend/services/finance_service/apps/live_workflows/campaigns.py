"""Create review-only campaigns using current verified funding gaps."""

from uuid import UUID
from time import perf_counter_ns

from django.db import transaction

from rest_framework.exceptions import ValidationError

from mobile_api.workflow_common import audit

from ai_services.fundraising_service.contracts import validate_draft

from .models import FundingGap, FundraisingCampaign
from .fundraising import require_officer, funding_summary
from .campaign_client import request_draft


def parse_key(value):

    try:
        return UUID(str(value))

    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Invalid campaign request key.")


@transaction.atomic
def prepare(ctx, gap_id, key):

    ngo = require_officer(ctx)

    summary = funding_summary(ctx, gap_id)

    if not summary["campaign_recommended"]:
        raise ValidationError(
            "A current positive funding shortfall is required."
        )

    existing = FundraisingCampaign.objects.filter(
        gap_id=gap_id,
        gap__need__ngo=ngo,
        request_key=key,
    ).first()

    return existing


@transaction.atomic
def save_draft(ctx, gap_id, key, generated, generation_duration_ms=None):

    ngo = require_officer(ctx)

    facts = funding_summary(ctx, gap_id)

    if not facts["campaign_recommended"]:
        raise ValidationError(
            "Funding gap changed during generation. "
            "Refresh the analysis."
        )

    gap = FundingGap.objects.get(
        pk=gap_id,
        need__ngo=ngo,
        budget__ngo=ngo,
    )

    existing = FundraisingCampaign.objects.filter(
        gap=gap,
        request_key=key,
    ).first()

    if existing:
        return existing

    try:
        generated = validate_draft(generated)

    except (ValueError, TypeError, KeyError):
        raise ValidationError(
            "Generated campaign failed content validation."
        )

    campaign = FundraisingCampaign.objects.create(
        gap=gap,
        target_amount=gap.shortfall,
        strategy=generated["strategy"],
        content=generated["content"],
        facts={
            "currency": "PKR",
            "month": facts["month"],
            "verified_requirement": facts["verified_requirement"],
            "authorized_budget": facts["authorized_budget"],
            "shortfall": facts["shortfall"],
        },
        generation_provider=generated["provider"],
        generation_model=generated["model"],
        generation_duration_ms=generation_duration_ms,
        status="draft",
        request_key=key,
        created_by=ctx.user,
    )

    audit(ctx, "fundraising.campaign.generated", campaign)

    return campaign


def create_campaign(ctx, *, gap_id, request_key):

    key = parse_key(request_key)

    existing = prepare(ctx, gap_id, key)

    if existing:
        return existing

    # Network generation occurs outside the write transaction.
    start_ns = perf_counter_ns()
    generated = request_draft()
    generation_duration_ms = (perf_counter_ns() - start_ns) // 1000000

    # Recheck the funding gap immediately before saving.
    return save_draft(ctx, gap_id, key, generated, generation_duration_ms)


@transaction.atomic
def campaign_summary(ctx, campaign_id):

    ngo = require_officer(ctx)

    from mobile_api.workflow_common import get

    campaign = get(
        FundraisingCampaign.objects.filter(
            gap__need__ngo=ngo,
            gap__budget__ngo=ngo,
        ),
        campaign_id,
    )

    return {
        "id": campaign.pk,
        "gap_id": campaign.gap_id,
        "strategy": campaign.strategy,
        "content": campaign.content,
        "facts": campaign.facts,
        "target_amount": str(campaign.target_amount),
        "provider": campaign.generation_provider,
        "model": campaign.generation_model,
        "generation_duration_ms": campaign.generation_duration_ms,
        "status": campaign.status,
        "publication_authorized": False,
        "human_review_required": True,
    }
