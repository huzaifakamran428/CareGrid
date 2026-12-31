"""Record explicit officer-confirmed bank/finance settlements, never donation pledges."""
from datetime import date
import hashlib
import re
from django.db import transaction
from django.utils.dateparse import parse_datetime
from rest_framework.exceptions import ValidationError
from mobile_api.eligibility import today
from mobile_api.welfare import authorize_budget
from mobile_api.workflow_common import audit
from services.finance_service.apps.live_workflows.fundraising import require_officer, parse_amount, parse_month
from services.finance_service.apps.live_workflows.models import MonthlySubsidyBudget, SocialDonationEvidence
from .models import ReceiptReconciliation


@transaction.atomic
def reconcile(ctx, *, reference, amount, received_at, month, disposition,
              expected_budget, expected_budget_version, confirmed_settled, confirmed_allocation):
    ngo = require_officer(ctx)
    if (confirmed_settled is not True or confirmed_allocation is not True or
            not isinstance(reference, str) or not re.fullmatch(r"[A-Za-z0-9._:-]{6,100}", reference)):
        raise ValidationError("Provide an opaque finance reference and explicit settlement/allocation confirmation.")
    value, month = parse_amount(amount), parse_month(month)
    expected = parse_amount(expected_budget)
    try:
        day = date.fromisoformat(received_at)
        version = parse_datetime(expected_budget_version)
    except (ValueError, TypeError):
        raise ValidationError("Invalid receipt date or budget version.") from None
    if (value <= 0 or day > today() or month < day.replace(day=1)
            or disposition not in ("already_budgeted", "added_to_budget")
            or version is None or version.tzinfo is None):
        raise ValidationError("Invalid receipt, allocation month, or budget version.")
    digest = hashlib.sha256(f"{ngo.pk}:{reference.casefold()}".encode()).hexdigest()
    existing = ReceiptReconciliation.objects.filter(reference_digest=digest, ngo=ngo).first()
    if existing:
        if (existing.amount, existing.month, existing.received_at, existing.disposition,
                existing.before_amount, existing.before_version) != (value, month, day, disposition, expected, version):
            raise ValidationError("Finance reference was already reconciled with different evidence.")
        return existing
    social = SocialDonationEvidence.objects.filter(reference_digest=digest).first()
    if social and (social.publication.run.gap.need.ngo_id != ngo.pk
                   or social.publication.run.gap.budget.ngo_id != ngo.pk
                   or social.amount != value or social.received_at != day):
        raise ValidationError("Settlement conflicts with existing campaign evidence.")
    budget = MonthlySubsidyBudget.objects.select_for_update().filter(ngo=ngo, month=month).first()
    if not budget or budget.amount != expected or budget.approved_at != version:
        raise ValidationError("Refresh the explicitly authorized budget; it changed or is missing.")
    before, before_version = budget.amount, budget.approved_at
    if disposition == "added_to_budget":
        budget = authorize_budget(ctx, month, parse_amount(before + value))
    elif value > before:
        raise ValidationError("Receipt exceeds the existing budget; cannot attest that it was already included.")
    row = ReceiptReconciliation.objects.create(
        ngo=ngo, budget=budget, recorded_by=ctx.user, reference_digest=digest, month=month,
        amount=value, received_at=day, disposition=disposition, before_amount=before,
        before_version=before_version, after_amount=budget.amount)
    audit(ctx, "fundraising.receipt.reconciled", row)
    return row
