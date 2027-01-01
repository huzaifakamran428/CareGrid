"""A1/A2 HTTP bridge and tenant-scoped workspace discovery."""
from django.conf import settings
from django.db import transaction
from django.shortcuts import render, redirect
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from rest_framework.exceptions import APIException, MethodNotAllowed, PermissionDenied, ValidationError
from rest_framework.response import Response
from .workflow_api import WorkflowAPI
from .workflow_common import context
from services.finance_service.apps.live_workflows.fundraising import (
    require_officer, record_verified_need, analyze_gap, funding_summary, parse_month, parse_amount,
)
from services.finance_service.apps.live_workflows.campaigns import create_campaign, campaign_summary
from services.finance_service.apps.live_workflows.models import (
    MonthlySubsidyBudget, VerifiedFundingNeed, FundingGap, FundraisingCampaign,
    CampaignAsset, CampaignApproval, PublicationJob,
)


def exact(request, keys):
    if set(request.data) != set(keys):
        raise ValidationError("Unexpected or missing request fields.")
    return {key: request.data[key] for key in keys}


class PostOnlyAPI(WorkflowAPI):
    def get(self, request, **kwargs):
        raise MethodNotAllowed("GET")


class AuthorizedBudgetAPI(PostOnlyAPI):
    @transaction.atomic
    def post(self, request):
        from .welfare import authorize_budget
        ctx = self._context(request)
        ngo = require_officer(ctx)
        data = exact(request, ("month", "amount", "confirmed"))
        if data["confirmed"] is not True:
            raise ValidationError("Explicit authorization is required.")
        month, amount = parse_month(data["month"]), parse_amount(data["amount"])
        row = MonthlySubsidyBudget.objects.select_for_update().filter(ngo=ngo, month=month).first()
        if row is None or row.amount != amount:
            row = authorize_budget(ctx, month, amount)
        return Response({"id": row.pk, "month": row.month.isoformat(), "amount": str(row.amount)})


class VerifiedNeedAPI(PostOnlyAPI):
    def post(self, request):
        row = record_verified_need(self._context(request), **exact(request, (
            "month", "amount", "evidence_reference", "request_key", "confirmed")))
        return Response({"id": row.pk, "amount": str(row.amount), "month": row.month.isoformat()})


class FundingGapAPI(PostOnlyAPI):
    def post(self, request, need_id):
        exact(request, ())
        ctx = self._context(request)
        row = analyze_gap(ctx, need_id)
        return Response(funding_summary(ctx, row.pk))


class FundingGapDetailAPI(WorkflowAPI):
    def get(self, request, gap_id):
        return Response(funding_summary(self._context(request), gap_id))


class CampaignCreateAPI(PostOnlyAPI):
    def post(self, request, gap_id):
        ctx = self._context(request)
        row = create_campaign(ctx, gap_id=gap_id, **exact(request, ("request_key",)))
        return Response(campaign_summary(ctx, row.pk))


class CampaignDetailAPI(WorkflowAPI):
    def get(self, request, campaign_id):
        return Response(campaign_summary(self._context(request), campaign_id))


class FundraisingWorkspaceAPI(WorkflowAPI):
    @transaction.atomic
    def get(self, request):
        ctx = self._context(request)
        ngo = require_officer(ctx)

        def recent(qs, *fields):
            return list(qs.order_by("-pk").values("id", *fields)[:100])

        gaps = FundingGap.objects.filter(need__ngo=ngo, budget__ngo=ngo)
        campaigns = FundraisingCampaign.objects.filter(gap__in=gaps)
        assets = CampaignAsset.objects.filter(campaign__in=campaigns)
        approvals = CampaignApproval.objects.filter(asset__in=assets)
        return Response({
            "budgets": list(MonthlySubsidyBudget.objects.filter(ngo=ngo).order_by("-month").values("month", "amount")[:100]),
            "needs": recent(VerifiedFundingNeed.objects.filter(ngo=ngo), "month", "amount", "source_kind", "verified_at"),
            "gaps": recent(gaps, "need_id", "shortfall"),
            "campaigns": recent(campaigns, "gap_id", "target_amount", "status"),
            "assets": recent(assets, "campaign_id", "version"),
            "approvals": recent(approvals, "asset_id", "decision"),
            "jobs": recent(PublicationJob.objects.filter(approval__in=approvals), "approval_id", "platform", "status"),
        })


@never_cache
@ensure_csrf_cookie
def fundraising_page(request):
    if not request.user.is_authenticated:
        return redirect("web_login")
    try:
        if not settings.CAREGRID_INTEGRATED_ADMIN or settings.CAREGRID_SHARED_CORE:
            raise PermissionDenied("Consolidated portal mode is required.")
        ctx = context(request.user)
        if ctx.role == "ngo":
            if request.session.get("cg_membership_version", 0) != ctx.ngo.membership_access_version or not ctx.can_manage:
                raise PermissionDenied("Current NGO administrator access required.")
        elif ctx.role != "sponsor":
            raise PermissionDenied("Fundraising access is not permitted.")
    except APIException:
        return render(request, "ngo/fundraising_workspace.html", {"denied": True, "mobile_backend_connected": True}, status=403)
    # Reuse the existing NGO Studio design for both the menu and OAuth return URL.
    if ctx.role == "ngo":
        return render(request, "ngo/agent.html", {"fundraising_role": ctx.role, "mobile_backend_connected": True})
    return render(request, "ngo/fundraising_workspace.html", {"fundraising_role": ctx.role, "mobile_backend_connected": True})
