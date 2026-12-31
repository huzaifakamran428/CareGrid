import uuid
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("finance_live", "0014_financial_need_provenance")]
    operations = [
        migrations.CreateModel(
            name="CampaignCreativePlan",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("run", models.OneToOneField("finance_live.fundraisingagentrun", on_delete=models.PROTECT, related_name='creative_plan')),
                ("source_digest", models.CharField(max_length=64)),
                ("plan_digest", models.CharField(max_length=64)),
                ("plan", models.JSONField()),
                ("provider", models.CharField(max_length=12, choices=[('local', 'Local'), ('gemini', 'Gemini')])),
                ("model", models.CharField(max_length=80)),
                ("work_key", models.UUIDField(default=uuid.uuid4, unique=True, editable=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "constraints": [models.CheckConstraint(condition=models.Q(provider__in=['local', 'gemini']), name='creative_plan_provider')],
            },
        ),
        migrations.CreateModel(
            name="CampaignVideoJob",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("plan", models.OneToOneField("finance_live.campaigncreativeplan", on_delete=models.PROTECT, related_name='video_job')),
                ("status", models.CharField(max_length=16, default='submitting')),
                ("operation_id", models.CharField(max_length=220, blank=True, default='')),
                ("source_sha256", models.CharField(max_length=64, blank=True, default='')),
                ("source_size", models.PositiveBigIntegerField(default=0)),
                ("error_code", models.CharField(max_length=64, blank=True, default='')),
                ("requested_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "constraints": [models.CheckConstraint(condition=models.Q(status__in=['submitting', 'submitted', 'ready', 'failed', 'uncertain']), name='creative_job_status'), models.CheckConstraint(condition=~models.Q(status__in=['submitted', 'ready']) | ~models.Q(operation_id=''), name='creative_job_known_id'), models.CheckConstraint(condition=~models.Q(status='ready') | models.Q(source_size__gt=0) & ~models.Q(source_sha256=''), name='creative_job_ready_source'), models.UniqueConstraint(fields=['operation_id'], condition=~models.Q(operation_id=''), name='creative_job_unique_operation')],
            },
        ),
        migrations.CreateModel(
            name="CampaignVideoQuota",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("day", models.DateField(unique=True)),
                ("reserved", models.PositiveSmallIntegerField(default=0)),
            ],
            options={
                "constraints": [models.CheckConstraint(condition=models.Q(reserved__lte=20), name='creative_daily_quota_cap')],
            },
        ),
    ]
