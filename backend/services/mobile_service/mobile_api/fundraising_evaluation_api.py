from rest_framework.response import Response
from .workflow_api import WorkflowAPI
from .fundraising_workspace import exact
from services.finance_service.apps.live_workflows import evaluation


class SocialEvaluationAPI(WorkflowAPI):
    def get(self, request, run_id):
        return Response(evaluation.history(self._context(request), run_id, request.query_params.get("mode")))

    def post(self, request, run_id):
        inputs = exact(request, ("mode", "request_key"))
        return Response(evaluation.refresh_snapshot(self._context(request), run_id, **inputs))


class SocialDonationEvidenceAPI(WorkflowAPI):
    def post(self, request, publication_id):
        inputs = exact(request, ("reference", "amount", "received_at", "confirmed_settled"))
        return Response(evaluation.record_receipt(self._context(request), publication_id, **inputs))
