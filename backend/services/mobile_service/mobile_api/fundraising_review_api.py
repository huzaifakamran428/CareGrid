"""A4/A5 endpoints reuse CareGrid's authenticated portal context."""
from rest_framework.exceptions import MethodNotAllowed, ValidationError
from rest_framework.response import Response
from .workflow_api import WorkflowAPI
from services.finance_service.apps.live_workflows.reviews import review, review_summary, manual_export
from services.finance_service.apps.live_workflows.publications import schedule, job_summary


class CampaignReviewAPI(WorkflowAPI):
    def get(self, request, asset_id):
        return Response(review_summary(self._context(request), asset_id))

    def post(self, request, asset_id):
        ctx = self._context(request)
        if not {"expected_digest", "decision"} <= set(request.data) <= {"expected_digest", "decision", "reason"}:
            raise ValidationError("Supply expected_digest, decision and optional reason.")
        review(ctx, asset_id=asset_id, expected_digest=request.data["expected_digest"],
               decision=request.data["decision"], reason=request.data.get("reason", ""))
        return Response(review_summary(ctx, asset_id))


class ApprovedExportAPI(WorkflowAPI):
    def get(self, request, approval_id):
        return Response(manual_export(self._context(request), approval_id))

    def post(self, request, approval_id):
        raise MethodNotAllowed("POST")


class SchedulePublicationAPI(WorkflowAPI):
    def post(self, request, approval_id):
        ctx = self._context(request)
        fields = {"expected_digest", "platform", "scheduled_for", "request_key"}
        if set(request.data) != fields:
            raise ValidationError("Supply exactly expected_digest, platform, scheduled_for, request_key.")
        job = schedule(ctx, approval_id=approval_id, **{k: request.data[k] for k in fields})
        return Response(job_summary(ctx, job.pk))

    def get(self, request, approval_id):
        raise MethodNotAllowed("GET")


class PublicationStatusAPI(WorkflowAPI):
    def get(self, request, job_id):
        return Response(job_summary(self._context(request), job_id))

    def post(self, request, job_id):
        raise MethodNotAllowed("POST")
