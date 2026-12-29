"""A6/A7 authenticated APIs; raw donor questions are never persisted."""
from rest_framework.exceptions import MethodNotAllowed, ValidationError
from rest_framework.response import Response
from .workflow_api import WorkflowAPI
from services.finance_service.apps.live_workflows.donors import approve_faqs, faq_preview, donor_campaigns, ask
from services.finance_service.apps.live_workflows.analytics import record_manual_baseline, snapshot, analytics_summary, future_recommendations


def fields(request, allowed):
    if set(request.data) != set(allowed):
        raise ValidationError("Unexpected or missing request fields.")
    return {k: request.data[k] for k in allowed}


class CampaignFAQAPI(WorkflowAPI):
    def get(self, request, approval_id):
        return Response(faq_preview(self._context(request), approval_id))

    def post(self, request, approval_id):
        ctx = self._context(request)
        approve_faqs(ctx, approval_id=approval_id, **fields(request, ["expected_digest", "confirmed"]))
        return Response(faq_preview(ctx, approval_id))


class DonorCampaignsAPI(WorkflowAPI):
    def get(self, request):
        return Response({"campaigns": donor_campaigns(self._context(request))})

    def post(self, request):
        raise MethodNotAllowed("POST")


class DonorAssistantAPI(WorkflowAPI):
    def post(self, request, approval_id):
        return Response(ask(self._context(request), approval_id=approval_id,
                            **fields(request, ["question", "language", "request_key"])))

    def get(self, request, approval_id):
        raise MethodNotAllowed("GET")


class CampaignBaselineAPI(WorkflowAPI):
    def post(self, request, campaign_id):
        ctx = self._context(request)
        baseline = record_manual_baseline(ctx, campaign_id=campaign_id,
            **fields(request, ["duration_ms", "evidence_reference", "confirmed"]))
        return Response({"id": baseline.pk, "duration_ms": baseline.duration_ms,
                         "human_attested": True})

    def get(self, request, campaign_id):
        raise MethodNotAllowed("GET")


class CampaignAnalyticsAPI(WorkflowAPI):
    def get(self, request, campaign_id):
        return Response(analytics_summary(self._context(request), campaign_id))

    def post(self, request, campaign_id):
        ctx = self._context(request)
        item = snapshot(ctx, campaign_id=campaign_id, **fields(request, ["request_key"]))
        return Response({"id": item.pk, "observations": item.observations})


class FundraisingRecommendationsAPI(WorkflowAPI):
    def get(self, request):
        return Response({"recommendations": future_recommendations(self._context(request))})

    def post(self, request):
        raise MethodNotAllowed("POST")
