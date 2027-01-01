"""Officer video review and sandbox viewer operations; signed Meta webhook."""
import hmac
import json
import os
from django.http import HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods
from rest_framework.exceptions import MethodNotAllowed, ValidationError
from rest_framework.response import Response
from .workflow_api import WorkflowAPI
from .fundraising_workspace import exact
from services.finance_service.apps.live_workflows import social
from ai_services.fundraising_service import social_connector as meta


class VideoSocialReviewAPI(WorkflowAPI):
    def get(self, request, run_id):
        params = request.query_params
        if not params:
            return Response(social.recommended_preview(self._context(request), run_id))
        return Response(social.preview(self._context(request), run_id, params.get("language"), params.get("mode"), params.get("scheduled_for")))

    def post(self, request, run_id):
        data = exact(request, ("language", "mode", "scheduled_for", "expected_digest", "decision", "confirmed", "reason"))
        return Response(social.publication_json(social.decide(self._context(request), run_id=run_id, **data)))


class VideoSocialListAPI(WorkflowAPI):
    def get(self, request):
        return Response({"publications": social.list_publications(self._context(request))})

    def post(self, request):
        raise MethodNotAllowed("POST")


class VideoSocialCancelAPI(WorkflowAPI):
    def get(self, request, publication_id):
        raise MethodNotAllowed("GET")

    def post(self, request, publication_id):
        exact(request, ())
        return Response(social.publication_json(social.cancel(self._context(request), publication_id)))


class VideoSocialExchangesAPI(WorkflowAPI):
    def get(self, request):
        return Response({"exchanges": social.list_exchanges(self._context(request))})

    def post(self, request):
        raise MethodNotAllowed("POST")


class VideoSocialSimulateAPI(WorkflowAPI):
    def get(self, request, publication_id):
        raise MethodNotAllowed("GET")

    def post(self, request, publication_id):
        data = exact(request, ("channel", "event_id", "viewer_id", "message"))
        return Response(social.simulate(self._context(request), publication_id, **data))


@csrf_exempt
@require_http_methods(["GET", "POST"])
def meta_webhook(request):
    # Live ingestion is opt-in. No auth cookies, user-controlled URLs or
    # unsigned messages are accepted; signature checked against raw bytes.
    if not meta.engagement_enabled():
        return HttpResponse(status=404)
    if request.method == "GET":
        token = os.getenv("CAREGRID_META_VERIFY_TOKEN", "")
        supplied = request.GET.get("hub.verify_token", "")
        challenge = request.GET.get("hub.challenge", "")
        if (len(token) < 16 or request.GET.get("hub.mode") != "subscribe"
                or not hmac.compare_digest(token.encode(), supplied.encode())
                or not challenge.isascii() or not challenge.isdigit() or len(challenge) > 128):
            return HttpResponse(status=403)
        return HttpResponse(challenge, content_type="text/plain")
    try:
        size = int(request.META.get("CONTENT_LENGTH", "0") or "0")
        if not 0 < size <= 262144:
            return HttpResponse(status=413)
        raw = request.body
        if len(raw) > 262144 or not meta.verify_signature(raw, request.headers.get("X-Hub-Signature-256", "")):
            return HttpResponse(status=403)
        payload = json.loads(raw)
    except (ValueError, TypeError, UnicodeError):
        return HttpResponse(status=400)
    try:
        social.ingest_messenger(payload)
    except meta.SocialConfigError:
        return HttpResponse(status=503)
    return HttpResponse("EVENT_RECEIVED", content_type="text/plain")
