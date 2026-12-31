from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion
import django.utils.timezone


class Migration(migrations.Migration):
    initial = True
    dependencies = [
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
        ("mobile_api", "0016_eligibility_and_food_need"),
        ("finance_live", "0013_separate_medicine_lab_rates"),
    ]
    operations = [
        migrations.CreateModel(
            name="AgentTenantConfig",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("enabled", models.BooleanField(default=False)),
                ("scan_interval", models.PositiveIntegerField(default=300)),
                ("revision", models.PositiveIntegerField(default=1)),
                ("next_scan_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("last_scan_at", models.DateTimeField(blank=True, null=True)),
                ("last_outcome", models.CharField(blank=True, max_length=64)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, to=settings.AUTH_USER_MODEL)),
                ("ngo", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, to="mobile_api.registrationapplication")),
            ],
            options={
                "indexes": [models.Index(fields=["enabled", "next_scan_at"], name="fs_config_due_idx")],
                "constraints": [
                    models.CheckConstraint(condition=models.Q(scan_interval__gte=60, scan_interval__lte=86400), name="fs_interval_valid"),
                    models.CheckConstraint(condition=models.Q(revision__gte=1), name="fs_revision_valid"),
                ],
            },
        ),
        migrations.CreateModel(
            name="AgentTask",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("config_revision", models.PositiveIntegerField()),
                ("month", models.DateField()),
                ("state", models.CharField(default="queued", max_length=12)),
                ("due_at", models.DateTimeField(default=django.utils.timezone.now)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("lease", models.UUIDField(blank=True, null=True)),
                ("lease_until", models.DateTimeField(blank=True, null=True)),
                ("outcome", models.CharField(blank=True, max_length=64)),
                ("error_type", models.CharField(blank=True, max_length=80)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("config", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="tasks", to="fundraising_supervisor.agenttenantconfig")),
                ("run", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, to="finance_live.fundraisingagentrun")),
            ],
            options={
                "indexes": [
                    models.Index(fields=["state", "due_at"], name="fs_task_due_idx"),
                    models.Index(fields=["state", "lease_until"], name="fs_task_lease_idx"),
                ],
                "constraints": [
                    models.UniqueConstraint(fields=["config"], condition=models.Q(state__in=["queued", "running"]), name="fs_one_active_task"),
                    models.CheckConstraint(condition=models.Q(state__in=["queued", "running", "done", "failed", "cancelled"]), name="fs_task_state_valid"),
                    models.CheckConstraint(condition=models.Q(attempts__lte=3), name="fs_task_attempt_cap"),
                    models.CheckConstraint(condition=(
                        models.Q(state="running", lease__isnull=False, lease_until__isnull=False)
                        | (~models.Q(state="running") & models.Q(lease__isnull=True, lease_until__isnull=True))
                    ), name="fs_task_lease_valid"),
                ],
            },
        ),
        migrations.CreateModel(
            name="AgentDecisionLog",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("code", models.CharField(max_length=64)),
                ("details", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("config", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="decisions", to="fundraising_supervisor.agenttenantconfig")),
                ("task", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="decisions", to="fundraising_supervisor.agenttask")),
            ],
            options={"indexes": [models.Index(fields=["config", "-created_at"], name="fs_decision_recent_idx")]},
        ),
    ]
