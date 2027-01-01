"""Durable multi-tenant scheduler around the existing CAR-310 bounded graph."""
from dataclasses import dataclass
from datetime import timedelta
from uuid import uuid4

from django.conf import settings
from django.db import OperationalError, connection, transaction
from django.db.models import Q, OuterRef, Subquery, Case, When, Value, IntegerField
from django.db.models.functions import Coalesce
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError

from mobile_api.workflow_common import notice
from services.finance_service.apps.live_workflows import agent
from services.finance_service.apps.live_workflows.fundraising import require_officer
from services.finance_service.apps.live_workflows.models import FundraisingAgentRun
from ai_services.fundraising_service.omni import CreativeDeferred

from .models import AgentTenantConfig, AgentTask, AgentDecisionLog

MAX_ATTEMPTS = 3
LEASE = timedelta(minutes=40)
ACTIVE = ("queued", "running")
LOCAL_CHECKPOINTS = ("drafted", "assets_ready")


def require_portal():
    if (connection.vendor != "postgresql"
            or not getattr(settings, "CAREGRID_PORTAL_POSTGRES", False)
            or not getattr(settings, "CAREGRID_INTEGRATED_ADMIN", False)
            or getattr(settings, "CAREGRID_SHARED_CORE", True)):
        raise PermissionDenied("Integrated PostgreSQL portal required.")


def log(config, code, task=None, **details):
    # Only bounded operational labels, IDs and timestamps, never provider errors or input text.
    return AgentDecisionLog.objects.create(config=config, task=task, code=code, details=details)


def current_month():
    from mobile_api.eligibility import today
    return today().replace(day=1)


def invalidate_queued(config, reason):
    for task in AgentTask.objects.filter(config=config, state="queued").select_for_update():
        task.state, task.outcome = "cancelled", reason
        task.save(update_fields=["state", "outcome", "updated_at"])
        log(config, reason, task)


@transaction.atomic
def enable(ngo_id, actor_id, interval=300):
    require_portal()
    if not 60 <= interval <= 86400:
        raise ValidationError("Scan interval must be between 60 and 86400 seconds.")
    ctx = agent.officer_context(actor_id, ngo_id)
    ngo = require_officer(ctx)
    now = timezone.now()
    config = AgentTenantConfig.objects.select_for_update().filter(ngo=ngo).first()
    if config:
        changed = not config.enabled or config.actor_id != ctx.user.pk or config.scan_interval != interval
        if not changed:
            return config
        config.revision += 1
        invalidate_queued(config, "configuration_changed")
        config.actor, config.enabled, config.scan_interval = ctx.user, True, interval
        config.next_scan_at = now
        config.save()
    else:
        config = AgentTenantConfig.objects.create(ngo=ngo, actor=ctx.user, enabled=True,
                                                    scan_interval=interval, next_scan_at=now)
    log(config, "enabled", revision=config.revision, interval=interval)
    return config


@transaction.atomic
def disable(ngo_id):
    require_portal()
    config = AgentTenantConfig.objects.select_for_update().filter(ngo_id=ngo_id).first()
    if not config:
        raise ValidationError("NGO is not configured.")
    if config.enabled:
        config.enabled = False
        config.revision += 1
        invalidate_queued(config, "disabled")
        config.last_outcome = "disabled"
        config.save()
        log(config, "disabled", revision=config.revision)
    return config


def schedule_due(limit=100):
    """Coalesce financial events and periodic scans into at most one active task per NGO."""
    require_portal()
    now = timezone.now()
    # Exclude busy tenants for fairness: an old active job must not starve other tenants.
    busy_ids = AgentTask.objects.filter(state__in=ACTIVE).values("config_id")
    ids = list(AgentTenantConfig.objects.filter(enabled=True, next_scan_at__lte=now)
               .exclude(pk__in=busy_ids).order_by("next_scan_at", "pk").values_list("pk", flat=True)[:limit])
    count = 0
    from financial_intelligence.engine import refresh_config
    for pk in ids:
        # Refresh before locking configuration, preserving the NGO -> config lock order.
        initial = AgentTenantConfig.objects.filter(pk=pk, enabled=True, next_scan_at__lte=now).first()
        if not initial:
            continue
        try:
            refresh_config(initial)
        except (PermissionDenied, ValidationError):
            # Worker records bounded authorization/integrity outcomes.
            pass
        with transaction.atomic():
            config = (AgentTenantConfig.objects.select_for_update(skip_locked=True)
                      .filter(pk=pk, enabled=True, next_scan_at__lte=now).first())
            if not config or AgentTask.objects.filter(config=config, state__in=ACTIVE).exists():
                continue
            task = AgentTask.objects.create(config=config, config_revision=config.revision,
                                            month=current_month(), due_at=now)
            config.next_scan_at = now + timedelta(seconds=config.scan_interval)
            config.save(update_fields=["next_scan_at", "updated_at"])
            log(config, "scan_queued", task, month=str(task.month))
            count += 1
    return count


@dataclass(frozen=True)
class Claim:
    task_id: int
    config_id: int
    revision: int
    actor_id: object
    ngo_id: object
    month: object
    lease: object


def release_task(task, state, outcome, error=""):
    task.state, task.outcome, task.error_type = state, outcome, error
    task.lease = task.lease_until = None
    task.save(update_fields=["state", "outcome", "error_type", "lease", "lease_until", "updated_at", "run"])


def claim_next():
    """No DB transaction is held while an external/local media tool runs."""
    require_portal()
    now = timezone.now()
    due = Q(state="queued", due_at__lte=now) | Q(state="running", lease_until__lte=now)
    from financial_intelligence.models import FinancialSnapshot
    latest = FinancialSnapshot.objects.filter(ngo_id=OuterRef("config__ngo_id"), month=OuterRef("month")).order_by("-pk")
    age_cutoff = now-timedelta(minutes=15)
    candidates = list(AgentTask.objects.filter(due).annotate(
        urgency=Case(When(due_at__lte=age_cutoff, then=Value(0)),
            default=Coalesce(Subquery(latest.values("priority")[:1]), Value(0), output_field=IntegerField()), output_field=IntegerField()),
        aged=Case(When(due_at__lte=age_cutoff, then=Value(1)), default=Value(0), output_field=IntegerField()),
    ).order_by("-aged", "-urgency", "due_at", "pk").values_list("pk", "config_id")[:100])
    for task_id, config_id in candidates:
        with transaction.atomic():
            # Every code path that locks both records locks config first.
            config = AgentTenantConfig.objects.select_for_update(skip_locked=True).filter(pk=config_id).first()
            if not config:
                continue
            task = AgentTask.objects.select_for_update(skip_locked=True).filter(due, pk=task_id).first()
            if not task:
                continue
            if not config.enabled or config.revision != task.config_revision or task.month != current_month():
                release_task(task, "cancelled", "obsolete_task")
                if config.enabled:
                    config.next_scan_at = now
                    config.save(update_fields=["next_scan_at", "updated_at"])
                log(config, "obsolete_task", task)
                continue
            if task.attempts >= MAX_ATTEMPTS:
                release_task(task, "failed", "task_attempt_limit")
                config.last_scan_at, config.last_outcome = now, "task_attempt_limit"
                config.save(update_fields=["last_scan_at", "last_outcome", "updated_at"])
                log(config, "task_attempt_limit", task)
                continue
            recovered = task.state == "running"
            task.state = "running"
            task.lease, task.lease_until = uuid4(), now + LEASE
            task.attempts += 1
            task.save(update_fields=["state", "lease", "lease_until", "attempts", "updated_at"])
            log(config, "lease_recovered" if recovered else "scan_claimed", task, attempt=task.attempts)
            return Claim(task.pk, config.pk, config.revision, config.actor_id, config.ngo_id, task.month, task.lease)
    return None


def is_authorized_claim(claim):
    return (AgentTenantConfig.objects.filter(pk=claim.config_id, enabled=True,
                revision=claim.revision, actor_id=claim.actor_id, ngo_id=claim.ngo_id).exists()
            and AgentTask.objects.filter(pk=claim.task_id, config_id=claim.config_id,
                state="running", lease=claim.lease, lease_until__gt=timezone.now()).exists())


class SupervisedRunner(agent.Runner):
    """Reuse the existing tool contract and re-check pause/lease at each graph boundary."""
    def __init__(self, claim, run_id, token):
        super().__init__(claim.actor_id, claim.ngo_id, run_id, token)
        self.supervisor_claim = claim

    def locked(self, expected=None):
        if not is_authorized_claim(self.supervisor_claim):
            raise PermissionDenied("Supervisor lease or policy changed.")
        return super().locked(expected)


def execute_scan(claim):
    if not is_authorized_claim(claim) or claim.month != current_month():
        return {"stage": "obsolete_task", "run_id": None, "cancelled": True}
    from financial_intelligence.engine import refresh_config
    config = AgentTenantConfig.objects.filter(pk=claim.config_id, revision=claim.revision, enabled=True).first()
    snapshot = refresh_config(config, claim) if config else None
    if snapshot is None:
        return {"stage": "obsolete_task", "run_id": None, "cancelled": True}
    if snapshot.blocked:
        return {"stage": "financial_reconciliation_blocked", "run_id": None}
    if snapshot.authorized_budget is None and snapshot.effective_need > 0:
        return {"stage": "missing_authorized_budget", "run_id": None}
    actor_id, ngo_id, month = claim.actor_id, claim.ngo_id, claim.month.isoformat()
    run_id, stage = agent.discover(actor_id, ngo_id, month)
    if run_id is None:
        return {"stage": stage, "run_id": None}
    run = FundraisingAgentRun.objects.get(pk=run_id, gap__need__ngo_id=ngo_id, gap__budget__ngo_id=ngo_id)
    if run.actor_id != actor_id:
        return {"stage": "actor_mismatch", "run_id": run_id}
    # Unknown remote draft call outcomes are deliberately not retried automatically.
    # The later stages are deterministic local media/asset generation and can resume.
    retry = run.stage in LOCAL_CHECKPOINTS
    if not is_authorized_claim(claim):
        return {"stage": "obsolete_task", "run_id": run_id, "cancelled": True}
    token, stage = agent.claim(actor_id, ngo_id, run_id, retry=retry)
    if token is None:
        return {"stage": stage, "run_id": run_id}
    error = ""
    try:
        result = agent.run_graph(SupervisedRunner(claim, run_id, token), stage)
        return {"stage": result["stage"], "run_id": run_id}
    except CreativeDeferred as exc:
        agent.defer_creative(run_id, token)
        return {"stage": exc.code, "run_id": run_id}
    except OperationalError:
        error = "OperationalError"
        raise
    except Exception as exc:
        error = type(exc).__name__[:80]
        return {"stage": "failed", "run_id": run_id, "error_type": error}
    finally:
        agent.release(run_id, token, error)


@transaction.atomic
def finish(claim, result, *, transient=False):
    config = AgentTenantConfig.objects.select_for_update().get(pk=claim.config_id)
    task = AgentTask.objects.select_for_update().filter(pk=claim.task_id, config=config,
                                                        state="running", lease=claim.lease).first()
    if not task:
        return False  # Another worker recovered the lease. Never overwrite its state.
    current = config.enabled and config.revision == claim.revision
    outcome = str(result.get("stage", "failed"))[:64]
    error = str(result.get("error_type", ""))[:80]
    run_id = result.get("run_id")
    if run_id is not None:
        task.run_id = FundraisingAgentRun.objects.filter(
            pk=run_id, gap__need__ngo_id=config.ngo_id, gap__budget__ngo_id=config.ngo_id
        ).values_list("pk", flat=True).first()
    if not current or result.get("cancelled"):
        release_task(task, "cancelled", "obsolete_task", error)
        log(config, "obsolete_task", task)
        return True
    if transient and task.attempts < MAX_ATTEMPTS:
        # Only confirmed DB connectivity errors get an outer retry; a remote write is never replayed here.
        task.due_at = timezone.now() + timedelta(seconds=30 * 2 ** (task.attempts - 1))
        task.save(update_fields=["due_at", "updated_at"])
        release_task(task, "queued", "database_retry", error)
        log(config, "database_retry", task, attempt=task.attempts)
        return True
    if outcome == "awaiting_review" and task.run_id and FundraisingAgentRun.objects.filter(
            pk=task.run_id, review_notified_at__isnull=True).update(review_notified_at=timezone.now()):
        # Existing notification infrastructure; the review remains in the existing frontend.
        notice(config.actor, "CareGrid fundraising agent prepared a new campaign video for your review.")
    state = "failed" if outcome in ("failed", "database_error", "authorization_blocked", "invalid_source") else "done"
    release_task(task, state, outcome, error)
    config.last_scan_at, config.last_outcome = timezone.now(), outcome
    config.save(update_fields=["last_scan_at", "last_outcome", "updated_at"])
    log(config, outcome, task, run_id=str(task.run_id) if task.run_id else None, error_type=error)
    return True


def process(claim):
    transient = False
    try:
        result = execute_scan(claim)
    except OperationalError:
        result = {"stage": "database_error", "error_type": "OperationalError"}
        transient = True
    except PermissionDenied:
        result = {"stage": "authorization_blocked", "error_type": "PermissionDenied"}
    except ValidationError:
        result = {"stage": "invalid_source", "error_type": "ValidationError"}
    except Exception as exc:
        result = {"stage": "failed", "error_type": type(exc).__name__}
    if not finish(claim, result, transient=transient):
        result = {"stage": "lease_lost"}
    return {"task_id": claim.task_id, "ngo_id": str(claim.ngo_id), **result}
