from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("finance_live", "0009_fundraising_donor_analytics"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(
            name="FundraisingAgentRun",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("stage", models.CharField(default="discovered", max_length=24)),
                ("manifest", models.JSONField(default=dict)),
                ("attempts", models.PositiveSmallIntegerField(default=0)),
                ("lease", models.UUIDField(blank=True, null=True)),
                ("lease_until", models.DateTimeField(blank=True, null=True)),
                ("last_error", models.CharField(blank=True, max_length=80)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                ("gap", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="agent_run", to="finance_live.fundinggap")),
                ("campaign", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="finance_live.fundraisingcampaign")),
                ("asset", models.ForeignKey(blank=True, null=True, on_delete=django.db.models.deletion.PROTECT, related_name="+", to="finance_live.campaignasset")),
                ("actor", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
            ],
        ),
        migrations.AddConstraint(model_name="fundraisingagentrun", constraint=models.CheckConstraint(condition=models.Q(stage__in=["discovered", "drafted", "assets_ready", "awaiting_review", "stale"]), name="fundraising_agent_stage_valid")),
        migrations.AddConstraint(model_name="fundraisingagentrun", constraint=models.CheckConstraint(condition=models.Q(attempts__lte=3), name="fundraising_agent_attempt_cap")),
    ]
