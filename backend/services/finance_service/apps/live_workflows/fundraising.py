"""Tenant-scoped funding analysis with human-verified inputs."""

from datetime import date
from decimal import Decimal, InvalidOperation
from uuid import UUID

from django.contrib.auth import get_user_model
from django.db import transaction

from rest_framework.exceptions import (
    PermissionDenied,
    ValidationError,
)

from mobile_api.models import NgoAdministrator
from mobile_api.workflow_common import require, audit, get
from mobile_api.welfare import lock_scope

from .models import (
    MonthlySubsidyBudget,
    VerifiedFundingNeed,
    FundingGap,
)


ZERO = Decimal("0.00")
CENT = Decimal("0.01")
MAX_AMOUNT = Decimal("9999999999.99")


def parse_amount(value):

    try:
        amount = Decimal(str(value))

        if (
            not amount.is_finite()
            or amount < ZERO
            or amount > MAX_AMOUNT
            or amount != amount.quantize(CENT)
        ):
            raise ValueError()

        return amount.quantize(CENT)

    except (InvalidOperation, ValueError, TypeError):
        raise ValidationError(
            "Enter a valid non-negative PKR amount."
        )


def parse_month(value):

    try:
        month = date.fromisoformat(str(value))

        if month.day != 1:
            raise ValueError()

        return month

    except (ValueError, TypeError):
        raise ValidationError(
            "Use the first day of the month in YYYY-MM-DD format."
        )


def require_officer(ctx):

    require(ctx, "ngo", write=True)

    if ctx.ngo is None:
        raise PermissionDenied("NGO access required.")

    ngo = lock_scope(ctx)

    if not get_user_model().objects.filter(
        pk=ctx.user.pk,
        is_active=True,
    ).exists():
        raise PermissionDenied("Active user required.")

    if not NgoAdministrator.objects.filter(
        ngo=ngo,
        user=ctx.user,
    ).exists():
        raise PermissionDenied(
            "An authorized NGO administrator is required."
        )

    return ngo


@transaction.atomic
def record_verified_need(
    ctx,
    *,
    month,
    amount,
    evidence_reference,
    request_key,
    confirmed=False,
):

    ngo = require_officer(ctx)

    if confirmed is not True:
        raise ValidationError(
            "The administrator must verify the financial evidence."
        )

    month = parse_month(month)
    amount = parse_amount(amount)

    if not isinstance(evidence_reference, str):
        raise ValidationError("Evidence reference required.")

    reference = evidence_reference.strip()

    if not reference or len(reference) > 200:
        raise ValidationError(
            "Provide a valid financial evidence reference."
        )

    try:
        key = UUID(str(request_key))

    except (ValueError, TypeError, AttributeError):
        raise ValidationError("A valid request key is required.")

    existing = VerifiedFundingNeed.objects.filter(
        ngo=ngo,
        request_key=key,
    ).first()

    if existing:

        if (
            existing.source_kind != "officer_attested"
            or existing.month != month
            or existing.amount != amount
            or existing.evidence_reference != reference
        ):
            raise ValidationError(
                "Request key already used with different data."
            )

        return existing

    need = VerifiedFundingNeed.objects.create(
        ngo=ngo,
        month=month,
        amount=amount,
        evidence_reference=reference,
        verified_by=ctx.user,
        request_key=key,
    )

    audit(ctx, "fundraising.need.verified", need)

    return need


@transaction.atomic
def analyze_gap(ctx, need_id):

    ngo = require_officer(ctx)

    need = get(
        VerifiedFundingNeed.objects.filter(ngo=ngo),
        need_id,
        lock=True,
    )

    latest = VerifiedFundingNeed.objects.filter(
        ngo=ngo,
        month=need.month,
    ).order_by("-verified_at", "-pk").first()

    if latest.pk != need.pk:
        raise ValidationError(
            "A newer financial requirement has been verified."
        )

    budget = MonthlySubsidyBudget.objects.select_for_update().filter(
        ngo=ngo,
        month=need.month,
    ).first()

    if budget is None:
        raise ValidationError(
            "An explicitly authorized monthly budget is required."
        )

    shortfall = max(
        ZERO,
        need.amount - budget.amount,
    )

    gap, created = FundingGap.objects.get_or_create(
        need=need,
        budget=budget,
        budget_approved_at=budget.approved_at,
        defaults={
            "verified_amount": need.amount,
            "authorized_amount": budget.amount,
            "shortfall": shortfall,
            "calculated_by": ctx.user,
        },
    )

    if (
        gap.verified_amount != need.amount
        or gap.authorized_amount != budget.amount
        or gap.shortfall != shortfall
    ):
        raise ValidationError(
            "Funding source changed inconsistently. Reconciliation required."
        )

    if created:
        audit(ctx, "fundraising.gap.analyzed", gap)

    return gap


@transaction.atomic
def funding_summary(ctx, gap_id):

    ngo = require_officer(ctx)

    gap = get(
        FundingGap.objects.filter(
            need__ngo=ngo,
            budget__ngo=ngo,
        ).select_related("need", "budget"),
        gap_id,
    )

    need = gap.need

    latest = VerifiedFundingNeed.objects.filter(
        ngo=ngo,
        month=need.month,
    ).order_by("-verified_at", "-pk").first()

    current = (
        latest.pk == need.pk
        and gap.budget.approved_at == gap.budget_approved_at
        and gap.budget.amount == gap.authorized_amount
        and need.amount == gap.verified_amount
    )

    from financial_intelligence.engine import source_current
    current = current and source_current(ngo, need)

    return {
        "gap_id": gap.pk,
        "ngo_id": str(ngo.pk),
        "month": need.month.isoformat(),
        "currency": "PKR",
        "verified_requirement": str(gap.verified_amount),
        "authorized_budget": str(gap.authorized_amount),
        "shortfall": str(gap.shortfall),
        "verification": ("reconciled_verified_ledger" if need.source_kind == "ledger_reconciled" else "ngo_administrator_attestation"),
        "current": current,
        "campaign_recommended": current and gap.shortfall > ZERO,
        "rationale": (
            "Verified monthly financial requirement compared "
            "with the authorized monthly subsidy budget."
        ),
    }
