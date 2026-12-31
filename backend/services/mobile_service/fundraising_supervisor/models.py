"""Persistent, tenant-bound scheduling only. Existing campaign models remain authoritative."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class AgentTenantConfig(models.Model):
    ngo = models.OneToOneField("mobile_api.RegistrationApplication", on_delete=models.PROTECT)
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    enabled = models.BooleanField(default=False)
    scan_interval = models.PositiveIntegerField(default=300)
    revision = models.PositiveIntegerField(default=1)
    next_scan_at = models.DateTimeField(default=timezone.now)
    last_scan_at = models.DateTimeField(null=True, blank=True)
    last_outcome = models.CharField(max_length=64, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [models.Index(fields=["enabled", "next_scan_at"], name="fs_config_due_idx")]
        constraints = [
            models.CheckConstraint(condition=models.Q(scan_interval__gte=60, scan_interval__lte=86400), name="fs_interval_valid"),
            models.CheckConstraint(condition=models.Q(revision__gte=1), name="fs_revision_valid"),
        ]


class AgentTask(models.Model):
    config = models.ForeignKey(AgentTenantConfig, on_delete=models.PROTECT, related_name="tasks")
    config_revision = models.PositiveIntegerField()
    month = models.DateField()
    state = models.CharField(max_length=12, default="queued")
    due_at = models.DateTimeField(default=timezone.now)
    attempts = models.PositiveSmallIntegerField(default=0)
    lease = models.UUIDField(null=True, blank=True)
    lease_until = models.DateTimeField(null=True, blank=True)
    outcome = models.CharField(max_length=64, blank=True)
    error_type = models.CharField(max_length=80, blank=True)
    run = models.ForeignKey("finance_live.FundraisingAgentRun", on_delete=models.PROTECT, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        indexes = [
            models.Index(fields=["state", "due_at"], name="fs_task_due_idx"),
            models.Index(fields=["state", "lease_until"], name="fs_task_lease_idx"),
        ]
        constraints = [
            models.UniqueConstraint(fields=["config"], condition=models.Q(state__in=["queued", "running"]), name="fs_one_active_task"),
            models.CheckConstraint(condition=models.Q(state__in=["queued", "running", "done", "failed", "cancelled"]), name="fs_task_state_valid"),
            models.CheckConstraint(condition=models.Q(attempts__lte=3), name="fs_task_attempt_cap"),
            models.CheckConstraint(condition=(
                models.Q(state="running", lease__isnull=False, lease_until__isnull=False)
                | (~models.Q(state="running") & models.Q(lease__isnull=True, lease_until__isnull=True))
            ), name="fs_task_lease_valid"),
        ]


class AgentDecisionLog(models.Model):
    config = models.ForeignKey(AgentTenantConfig, on_delete=models.PROTECT, related_name="decisions")
    task = models.ForeignKey(AgentTask, on_delete=models.PROTECT, null=True, blank=True, related_name="decisions")
    code = models.CharField(max_length=64)
    details = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        indexes = [models.Index(fields=["config", "-created_at"], name="fs_decision_recent_idx")]
