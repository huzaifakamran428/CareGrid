"""Officer-only private video review preview. No approval or publishing endpoint."""
from django.http import FileResponse
from rest_framework.exceptions import MethodNotAllowed
from rest_framework.response import Response
from rest_framework.negotiation import DefaultContentNegotiation
from .workflow_api import WorkflowAPI
from services.finance_service.apps.live_workflows.agent import list_runs, review_file
from services.finance_service.apps.live_workflows.creative_execution import creative_status


class AgentRunsAPI(WorkflowAPI):
    def get(self, request):
        response = Response({"runs": list_runs(self._context(request))})
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request):
        raise MethodNotAllowed("POST")


class AgentCreativeAPI(WorkflowAPI):
    def get(self, request, run_id):
        response = Response(creative_status(self._context(request), run_id))
        response["Cache-Control"] = "private, no-store"
        return response

    def post(self, request, **kwargs):
        raise MethodNotAllowed("POST")


class PrivateFileNegotiation(DefaultContentNegotiation):
    # FileResponse returns its own MIME type; errors use the normal JSON renderer.
    def select_renderer(self, request, renderers, format_suffix=None):
        return renderers[0], renderers[0].media_type


class AgentVideoAPI(WorkflowAPI):
    content_negotiation_class = PrivateFileNegotiation
    def get(self, request, run_id, lang, extension):
        stream, filename = review_file(self._context(request), run_id, lang, extension)
        mime = {"mp4": "video/mp4", "srt": "text/plain; charset=utf-8", "png": "image/png"}[extension]
        response = FileResponse(stream, content_type=mime, as_attachment=extension == "srt", filename=filename)
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    def post(self, request, **kwargs):
        raise MethodNotAllowed("POST")
