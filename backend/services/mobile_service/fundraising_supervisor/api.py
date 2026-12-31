"""Officer-scoped API for future UI integration; no frontend changes needed."""
from collections.abc import Mapping
from django.db import transaction
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response

from mobile_api.workflow_api import WorkflowAPI
from services.finance_service.apps.live_workflows.fundraising import require_officer
from .models import AgentTenantConfig, AgentDecisionLog, AgentTask
from .supervisor import require_portal, enable, disable


def status(ngo_id):
    config = AgentTenantConfig.objects.filter(ngo_id=ngo_id).first()
    if not config:
        return {"enabled": False, "scan_interval": 300, "last_outcome": "", "tasks": [], "events": []}
    tasks = AgentTask.objects.filter(config=config).order_by("-pk")[:20]
    events = AgentDecisionLog.objects.filter(config=config).order_by("-created_at", "-pk")[:30]
    return {
        "enabled": config.enabled, "scan_interval": config.scan_interval,
        "last_scan_at": config.last_scan_at, "next_scan_at": config.next_scan_at, "last_outcome": config.last_outcome,
        "tasks": [{"id": t.pk, "month": t.month, "state": t.state, "outcome": t.outcome,
                   "attempts": t.attempts, "run_id": t.run_id, "updated_at": t.updated_at} for t in tasks],
        "events": [{"code": e.code, "task_id": e.task_id, "created_at": e.created_at} for e in events],
    }


class SupervisorStatusAPI(WorkflowAPI):
    @transaction.atomic
    def get(self, request):
        require_portal()
        ngo = require_officer(self._context(request))
        response = Response(status(ngo.pk))
        response["Cache-Control"] = "private, no-store"
        return response

    @transaction.atomic
    def post(self, request):
        require_portal()
        ctx = self._context(request)
        ngo = require_officer(ctx)
        if not isinstance(request.data, Mapping) or set(request.data) - {"enabled", "scan_interval"}:
            raise ValidationError("Only enabled and scan_interval can be configured.")
        active = request.data.get("enabled")
        interval = request.data.get("scan_interval", 300)
        if type(active) is not bool or type(interval) is not int or not 60 <= interval <= 86400:
            raise ValidationError("Provide enabled (boolean) and scan_interval (60–86400 seconds).")
        if active:
            enable(ngo.pk, ctx.user.pk, interval)
        elif AgentTenantConfig.objects.filter(ngo=ngo).exists():
            disable(ngo.pk)
        response = Response(status(ngo.pk))
        response["Cache-Control"] = "private, no-store"
        return response
