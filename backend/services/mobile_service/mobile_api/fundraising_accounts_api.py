"""Session-authenticated NGO Page management and social activity."""
import os
from urllib.parse import urlsplit
from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.http import HttpResponseRedirect
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_GET
from django.views.decorators.debug import sensitive_variables
from rest_framework.authentication import SessionAuthentication
from rest_framework.permissions import IsAuthenticated
from rest_framework.exceptions import APIException, ValidationError, MethodNotAllowed
from rest_framework.response import Response
from .workflow_api import WorkflowAPI
from .workflow_common import context
from .fundraising_workspace import exact
from services.finance_service.apps.live_workflows import social_accounts as accounts, social
from services.finance_service.apps.live_workflows.fundraising import require_officer
from services.finance_service.apps.live_workflows.models import SocialAccount, FundraisingAgentRun, SocialCampaignEvaluation, VerifiedFundingNeed
from financial_intelligence.engine import current_month, source_current
from ai_services.fundraising_service import social_connector as meta


def connection_transport(request, *, oauth=False):
    if oauth:
        configured = accounts.readiness().get("redirect_uri", "")
        return request.is_secure() and bool(configured) and urlsplit(configured).netloc.lower() == request.get_host().lower()
    return request.is_secure() or (settings.DEBUG and request.get_host().split(":")[0] in ("127.0.0.1", "localhost"))


class SocialAccountAPI(WorkflowAPI):
    authentication_classes = [SessionAuthentication]
    permission_classes = [IsAuthenticated]

    @transaction.atomic
    def get(self, request, action=None):
        if action:
            raise MethodNotAllowed("GET")
        ctx = self._context(request)
        ngo = require_officer(ctx)
        account = accounts.public_account(SocialAccount.objects.filter(ngo=ngo).first())
        if not account:
            try:
                page = meta.pages().get(str(ngo.pk))
                if page and not SocialAccount.objects.filter(page_id=page).exists():
                    account = {"page_id": page, "name": "Legacy environment-configured Facebook Page",
                               "status": "legacy", "connected": False, "permissions": [], "messenger_subscribed": False}
            except meta.SocialConfigError:
                pass
        # A historic/stale run remains in the audit/history API, never in the
        # default approval queue. Recheck the same financial source used at dispatch.
        month = current_month()
        latest = VerifiedFundingNeed.objects.filter(ngo=ngo, month=month).order_by("-verified_at", "-pk").first()
        runs = []
        review_blocker = ""
        if latest:
            candidates = FundraisingAgentRun.objects.filter(stage="awaiting_review", gap__need=latest,
                gap__budget__ngo=ngo, gap__budget__month=month, gap__shortfall__gt=0,
                gap__verified_amount=latest.amount, gap__budget__approved_at=F("gap__budget_approved_at"),
                gap__budget__amount=F("gap__authorized_amount")).select_related("gap").order_by("-pk")
            if candidates.exists():
                try:
                    if source_current(ngo, latest):
                        runs = list(candidates[:50])
                    else:
                        review_blocker = "Financial evidence changed; waiting for reconciliation."
                except ValidationError:
                    review_blocker = "Financial reconciliation needs attention before approval."
        reviewed = {}
        for run_id, mode in social.scoped(ngo).filter(run_id__in=[r.pk for r in runs]).values_list("run_id", "mode"):
            reviewed.setdefault(run_id, set()).add(mode)
        ready = [{"id": row.pk, "amount": str(row.gap.shortfall),
                  "reviewed_modes": sorted(reviewed.get(row.pk, set())),
                  "languages": [lang for lang in ("en", "ur") if lang in row.manifest.get("languages", {})]}
                 for row in runs]
        snapshots = SocialCampaignEvaluation.objects.filter(run__gap__need__ngo=ngo,
            run__gap__budget__ngo=ngo).order_by("-pk")[:20]
        configuration = accounts.readiness()
        configuration["automation_mode"] = social.automation_mode(ngo.pk)
        selected = os.getenv("CAREGRID_LIVE_NGO_ID", "")
        if selected and str(ngo.pk) != selected:
            for key in ("publishing", "engagement", "insights", "messenger_poll"):
                configuration[key] = False
        configuration["manual"] = configuration["manual"] and connection_transport(request)
        configuration["oauth"] = configuration["oauth"] and connection_transport(request, oauth=True)
        response = Response({"provider": "facebook", "configuration": configuration, "account": account,
            "flows": accounts.pending(ctx, ngo), "ready_runs": ready, "review_blocker": review_blocker,
            "publications": social.list_publications(ctx)[:30], "exchanges": social.list_exchanges(ctx)[:30],
            "evaluations": [{"run_id": row.run_id, "mode": row.mode, "created_at": row.created_at,
                             "observations": row.observations} for row in snapshots]})
        response["Cache-Control"] = "no-store"
        return response

    @sensitive_variables()
    def post(self, request, action=None):
        ctx = self._context(request)
        try:
            if action == "oauth/start":
                if not connection_transport(request, oauth=True):
                    raise ValidationError("Use the registered HTTPS CareGrid portal to connect via Facebook.")
                exact(request, ())
                return Response(accounts.start(ctx))
            if action in ("oauth/confirm", "manual/confirm"):
                if action == "oauth/confirm":
                    if not connection_transport(request, oauth=True):
                        raise ValidationError("Use the registered HTTPS CareGrid portal.")
                elif not connection_transport(request) or not accounts.readiness()["manual"]:
                    raise ValidationError("Use the configured HTTPS or loopback development portal.")
                return Response(accounts.confirm(ctx, **exact(request, ("flow_id", "page_id"))))
            if action == "manual":
                if not connection_transport(request):
                    raise ValidationError("Use HTTPS or the loopback development portal.")
                return Response(accounts.manual(ctx, **exact(request, ("page_token",))))
            if action == "disconnect":
                exact(request, ())
                return Response(accounts.disconnect(ctx))
            if action == "messenger/subscribe":
                exact(request, ())
                return Response(accounts.subscribe(ctx))
            raise MethodNotAllowed("POST")
        except meta.SocialConfigError as exc:
            raise ValidationError(str(exc)) from None
        except meta.SocialRemoteError:
            raise ValidationError("Meta did not confirm the connection. Verify the app and Page permissions.") from None


@never_cache
@require_GET
@sensitive_variables()
def oauth_callback(request):
    """A same-session, single-use OAuth callback; final selection is a CSRF POST."""
    outcome = "failed"
    try:
        if not request.user.is_authenticated or not connection_transport(request, oauth=True):
            raise ValidationError("Sign in again.")
        ctx = context(request.user)
        if not settings.CAREGRID_INTEGRATED_ADMIN or settings.CAREGRID_SHARED_CORE or ctx.role != "ngo":
            raise ValidationError("NGO administrator required.")
        if request.session.get("cg_membership_version", 0) != ctx.ngo.membership_access_version:
            raise ValidationError("Membership changed.")
        accounts.callback(ctx, request.GET.get("state"), request.GET.get("code"))
        outcome = "choose"
    except (APIException, meta.SocialConfigError, meta.SocialRemoteError, ValueError, TypeError):
        pass
    response = HttpResponseRedirect("/fundraising/?social_connection=" + outcome + "#cg-social-connections")
    response["Referrer-Policy"] = "no-referrer"
    return response
