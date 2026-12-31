from collections.abc import Mapping
from django.db import transaction
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from mobile_api.workflow_api import WorkflowAPI
from services.finance_service.apps.live_workflows.fundraising import require_officer
from services.finance_service.apps.live_workflows.models import MonthlySubsidyBudget
from fundraising_supervisor.supervisor import require_portal
from .engine import current_month, forecast, serialize
from .models import FinancialSnapshot, ReceiptReconciliation
from .receipts import reconcile


def private_response(data):
    response = Response(data)
    response["Cache-Control"] = "private, no-store"
    return response


class IntelligenceAPI(WorkflowAPI):
    @transaction.atomic
    def get(self, request):
        require_portal()
        ngo = require_officer(self._context(request))
        month = current_month()
        row = FinancialSnapshot.objects.filter(ngo=ngo, month=month).order_by("-pk").first()
        budget = MonthlySubsidyBudget.objects.filter(ngo=ngo, month=month).first()
        receipts = ReceiptReconciliation.objects.filter(ngo=ngo).order_by("-pk")[:20]
        return private_response({"month": month, "latest": serialize(row), "forecast": forecast(ngo, month),
            "budget": {"amount": str(budget.amount), "version": budget.approved_at} if budget else None,
            "receipts": [{"id": r.pk, "amount": str(r.amount), "month": r.month, "received_at": r.received_at,
                "disposition": r.disposition, "before_amount": str(r.before_amount), "after_amount": str(r.after_amount)} for r in receipts]})


class ReceiptAPI(WorkflowAPI):
    def post(self, request):
        require_portal()
        allowed = {"reference", "amount", "received_at", "month", "disposition", "expected_budget",
                   "expected_budget_version", "confirmed_settled", "confirmed_allocation"}
        data = request.data
        if not isinstance(data, Mapping) or set(data) != allowed:
            raise ValidationError("Provide all receipt reconciliation fields and no tenant identifier.")
        row = reconcile(self._context(request), **{k: data[k] for k in allowed})
        return private_response({"id": row.pk, "amount": str(row.amount), "month": row.month,
                                 "disposition": row.disposition, "after_amount": str(row.after_amount)})
