"""Deterministic, tenant-scoped reconciliation; LLMs never set financial amounts."""
from collections import defaultdict
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from hashlib import sha256
import json
from uuid import uuid4

from django.db import transaction
from django.db.models import Sum
from rest_framework.exceptions import ValidationError
from mobile_api.eligibility import cases, today
from mobile_api.models import Beneficiary
from mobile_api.workflow_common import audit
from services.lab_service.apps.live_workflows.models import Booking
from services.pharmacy_service.apps.live_workflows.models import Prescription
from services.finance_service.apps.live_workflows.models import (
    MonthlySubsidyBudget, VerifiedFundingNeed, SocialDonationEvidence,
)
from services.finance_service.apps.live_workflows.fundraising import require_officer, MAX_AMOUNT
from services.finance_service.apps.live_workflows.rate_periods import current_rate
from .capture import portal_enabled
from .models import QuoteDemand, FinancialSnapshot, ReceiptReconciliation

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def current_month():
    return today().replace(day=1)


def money(val):
    return val.quantize(CENT, rounding=ROUND_HALF_UP)


def month_offset(month, offset):
    year, index = divmod(month.year * 12 + month.month - 1 + offset, 12)
    return date(year, index + 1, 1)


def outstanding(requested, committed, allowance):
    return min(max(ZERO, requested), max(ZERO, allowance - committed))


def score(need, shortfall, people, blocked=False):
    """Bounded priority by proportional shortfall and affected beneficiaries."""
    if blocked or shortfall is None or shortfall <= ZERO or need <= ZERO:
        return 0
    return min(100, 1 + int(79 * shortfall / need) + min(20, people))


def ledger(ngo, month):
    """Actual commitments plus currently eligible, still-open unfunded quote demand."""
    commitments = defaultdict(lambda: ZERO)
    candidates = defaultdict(list)
    metrics = dict(active_quotes=0, legacy_quotes=0, excluded_stale_quotes=0, integrity_errors=0,
                   pending_unfunded_people=0, lab_unfunded_quotes=0, medicine_unfunded_quotes=0)
    sources = (
        (Booking, "booking", "price", "lab", ("requested", "approved", "completed"), ("requested", "approved")),
        (Prescription, "prescription", "quoted_amount", "medicine", ("reviewed", "dispensed"), ("reviewed",)),
    )
    for model, field, price_field, kind, active, pending in sources:
        fields = ["id", "beneficiary_id", "funding_month", "subsidy", "subsidy_rate_id",
                  "subsidy_rate_percent", "subsidy_released_at", "status", price_field]
        if field == "booking":
            fields.append("test__ngo_id")
        query = model.objects.filter(ngo=ngo, funding_month=month, status__in=active)
        captures = {getattr(c, field+"_id"): c for c in QuoteDemand.objects.filter(
            **{field+"_id__in": query.values("pk")})}
        for row in query.values(*fields).iterator(chunk_size=1000):
            metrics["active_quotes"] += 1
            uid, amount = row["beneficiary_id"], row["subsidy"]
            commitments[uid] += amount
            if (amount < ZERO or row["subsidy_released_at"] is not None
                    or (field == "booking" and row["test__ngo_id"] != ngo.pk)):
                metrics["integrity_errors"] += 1
            captured = captures.get(row["id"])
            if not captured:
                metrics["legacy_quotes"] += 1
                continue
            if (captured.ngo_id != ngo.pk or captured.beneficiary_id != uid or captured.month != month
                    or captured.price != row[price_field] or captured.reserved != amount
                    or captured.rate_id != row["subsidy_rate_id"]
                    or captured.rate_percent != row["subsidy_rate_percent"]):
                metrics["integrity_errors"] += 1
                continue
            extra = captured.requested - captured.reserved
            if extra > ZERO and row["status"] in pending:
                candidates[uid].append((kind, captured, extra))
    # Eligibility and allowances are current evidence, never inferred retrospectively.
    extra_total = ZERO
    if month == current_month() and candidates:
        people = list(Beneficiary.objects.filter(ngo_reference=str(ngo.pk), user_id__in=candidates))
        checks = cases(ngo, people)
        by_user = {p.user_id: p for p in people}
        for uid, entries in candidates.items():
            person = by_user.get(uid)
            rate = current_rate(ngo, person) if person and checks[person.pk].eligible else None
            eligible_amount = ZERO
            for kind, captured, extra in entries:
                if not rate or rate.status != "active" or rate.pk != captured.rate_id or rate.percent_for(kind) != captured.rate_percent:
                    metrics["excluded_stale_quotes"] += 1
                    continue
                eligible_amount += extra
                metrics[kind+"_unfunded_quotes"] += 1
            if person:
                capped = outstanding(eligible_amount, commitments[uid], person.monthly_limit)
                if capped:
                    extra_total += capped
                    metrics["pending_unfunded_people"] += 1
    committed = money(sum(commitments.values(), ZERO))
    return committed, money(extra_total), metrics


def inputs(ngo, month):
    committed, unfunded, metrics = ledger(ngo, month)
    needs = VerifiedFundingNeed.objects.filter(ngo=ngo, month=month)
    manual = needs.filter(source_kind="officer_attested").order_by("-verified_at", "-pk").first()
    latest = needs.order_by("-verified_at", "-pk").first()
    budget = MonthlySubsidyBudget.objects.filter(ngo=ngo, month=month).first()
    effective = money(max(committed + unfunded, manual.amount if manual else ZERO))
    # A manual aggregate may already cover the ledger; taking max avoids double-count.
    receipts = ReceiptReconciliation.objects.filter(ngo=ngo, month=month)
    extra_receipts = receipts.filter(disposition="added_to_budget").aggregate(total=Sum("amount"))["total"] or ZERO
    social = SocialDonationEvidence.objects.filter(publication__run__gap__need__ngo=ngo,
        publication__run__gap__budget__ngo=ngo, received_at__year=month.year, received_at__month=month.month)
    metrics.update(
        allocations_recorded=receipts.count(),
        allocations_added_pkr=str(extra_receipts),
        external_social_receipts=social.count(),
        social_receipts_unreconciled=social.exclude(reference_digest__in=ReceiptReconciliation.objects.filter(
            ngo=ngo).values("reference_digest")).count(),
        manual_floor_applied=bool(manual and manual.amount > committed + unfunded),
        coverage="captured_quotes_plus_legacy_commitments",
        month_has_budget=bool(budget),
    )
    blocked = bool(metrics["integrity_errors"] or (budget and committed > budget.amount))
    if max(committed, unfunded, effective) > MAX_AMOUNT:
        raise ValidationError("Financial evidence exceeds the supported ledger amount; administrator reconciliation required.")
    shortfall = max(ZERO, effective-budget.amount) if budget else None
    priority = score(effective, shortfall, metrics["pending_unfunded_people"], blocked)
    return dict(month=month, committed=committed, eligible_unfunded=unfunded,
                manual_need=manual.amount if manual else None, effective_need=effective,
                authorized_budget=budget.amount if budget else None, shortfall=shortfall,
                blocked=blocked, priority=priority, metrics=metrics), latest, budget


def source_current(ngo, need):
    """Read-only last-mile gate for draft, review and publication checks."""
    if not portal_enabled():
        return need.source_kind != "ledger_reconciled"
    if need.month != current_month():
        return need.source_kind == "officer_attested"
    values, _, _ = inputs(ngo, need.month)
    return not values["blocked"] and values["effective_need"] == need.amount


@transaction.atomic
def refresh(ctx, month=None, *, expected_config=None, expected_claim=None):
    ngo = require_officer(ctx)
    month = month or current_month()
    if month != current_month():
        raise ValidationError("Autonomous reconciliation operates on the current welfare month.")
    if expected_config is not None:
        from fundraising_supervisor.models import AgentTenantConfig
        from fundraising_supervisor.supervisor import is_authorized_claim
        config = AgentTenantConfig.objects.select_for_update().filter(
            pk=expected_config.pk, ngo=ngo, actor=ctx.user, enabled=True, revision=expected_config.revision).first()
        if not config or (expected_claim is not None and not is_authorized_claim(expected_claim)):
            return None
    values, latest, budget = inputs(ngo, month)
    if not values["blocked"] and (latest or values["effective_need"] > ZERO):
        if latest is None or latest.amount != values["effective_need"]:
            evidence = sha256(json.dumps(values, sort_keys=True, default=str).encode()).hexdigest()
            latest = VerifiedFundingNeed.objects.create(
                ngo=ngo, month=month, amount=values["effective_need"], source_kind="ledger_reconciled",
                verified_by=None, request_key=uuid4(), evidence_reference="ledger:"+evidence)
            audit(ctx, "fundraising.need.ledger_reconciled", latest)
    payload = dict(values, need_id=latest.pk if latest else None,
                   budget_version=budget.approved_at if budget else None)
    fingerprint = sha256(json.dumps(payload, sort_keys=True, default=str).encode()).hexdigest()
    prior = FinancialSnapshot.objects.filter(ngo=ngo, month=month).order_by("-pk").first()
    if prior and prior.fingerprint == fingerprint:
        return prior
    return FinancialSnapshot.objects.create(ngo=ngo, need=latest, fingerprint=fingerprint, **values)


def refresh_config(config, claim=None):
    from services.finance_service.apps.live_workflows.agent import officer_context
    return refresh(officer_context(config.actor_id, config.ngo_id),
                   expected_config=config, expected_claim=claim)


def forecast(ngo, month=None):
    """Conservative weighted forecast from up to three observed, closed months."""
    month = month or current_month()
    result = {"month": str(month_offset(month, 1)), "advisory_only": True,
              "estimated_need": None, "authorized_budget": None, "estimated_gap": None,
              "confidence": "insufficient_history", "observations": []}
    weighted, weights = ZERO, 0
    for lag in (1, 2, 3):
        closed = month_offset(month, -lag)
        row = FinancialSnapshot.objects.filter(ngo=ngo, month=closed).order_by("-pk").first()
        manual = VerifiedFundingNeed.objects.filter(ngo=ngo, month=closed, source_kind="officer_attested").order_by("-verified_at", "-pk").first()
        committed, _, metrics = ledger(ngo, closed)
        if (row and row.blocked) or metrics["integrity_errors"] or not (row or manual or metrics["active_quotes"]):
            continue
        # Historical snapshots are observations, not retroactive approvals.
        amount = max(committed, row.effective_need if row else ZERO, manual.amount if manual else ZERO)
        weight = 4-lag
        weighted += amount * weight
        weights += weight
        result["observations"].append({"month": str(closed), "observed_need": str(amount)})
    budget = MonthlySubsidyBudget.objects.filter(ngo=ngo, month=month_offset(month, 1)).first()
    if budget:
        result["authorized_budget"] = str(budget.amount)
    if len(result["observations"]) >= 2:
        estimate = money(weighted / weights)
        result.update(estimated_need=str(estimate), confidence="limited" if len(result["observations"]) == 2 else "moderate")
        if budget:
            result["estimated_gap"] = str(max(ZERO, estimate - budget.amount))
    return result


def serialize(row):
    if not row:
        return None
    values = {k: getattr(row, k) for k in ("id", "month", "need_id", "committed", "eligible_unfunded", "manual_need",
        "effective_need", "authorized_budget", "shortfall", "priority", "blocked", "metrics", "created_at")}
    budget = row.authorized_budget
    available = max(ZERO, budget - row.committed) if budget is not None else None
    status = ("reconciliation_blocked" if row.blocked else "budget_required" if budget is None
              else "funding_gap" if row.shortfall is not None and row.shortfall > ZERO
              else "covered")
    values.update(available_budget=available, financial_status=status)
    return {k: str(v) if isinstance(v, Decimal) else v for k, v in values.items()}
