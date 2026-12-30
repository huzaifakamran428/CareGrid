from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [
        ("finance_live", "0010_fundraising_agent_run"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]
    operations = [
        migrations.CreateModel(name="VideoSocialPublication", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("language", models.CharField(max_length=2)),
            ("mode", models.CharField(max_length=10)),
            ("page_id", models.CharField(max_length=80)),
            ("package", models.JSONField()),
            ("package_digest", models.CharField(max_length=64)),
            ("decision", models.CharField(max_length=12)),
            ("reason", models.CharField(blank=True, max_length=500)),
            ("scheduled_for", models.DateTimeField()),
            ("status", models.CharField(max_length=16)),
            ("receipt_id", models.CharField(blank=True, max_length=120)),
            ("last_error", models.CharField(blank=True, max_length=80)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("run", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="social_publications", to="finance_live.fundraisingagentrun")),
            ("approved_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
        ], options={"constraints": [
            models.UniqueConstraint(fields=("run", "language", "mode"), name="social_video_unique_review"),
            models.CheckConstraint(condition=models.Q(language__in=["en", "ur"], mode__in=["sandbox", "live"], decision__in=["approved", "rejected"]), name="social_video_review_values"),
            models.CheckConstraint(condition=models.Q(status__in=["rejected", "queued", "cancelled", "sending", "submitted", "published", "simulated", "blocked", "uncertain"]), name="social_video_status_values"),
            models.CheckConstraint(condition=models.Q(decision="approved") | models.Q(status="rejected"), name="social_video_rejected_closed"),
        ], "indexes": [models.Index(fields=["status", "scheduled_for"], name="social_video_due_idx")]}),
        migrations.CreateModel(name="SocialViewerExchange", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("channel", models.CharField(max_length=12)),
            ("event_digest", models.CharField(max_length=64, unique=True)),
            ("viewer_digest", models.CharField(max_length=64)),
            ("target_id", models.CharField(blank=True, max_length=180)),
            ("received_at", models.DateTimeField()),
            ("language", models.CharField(max_length=2)),
            ("intent", models.CharField(max_length=16)),
            ("reply", models.CharField(blank=True, max_length=1000)),
            ("status", models.CharField(max_length=16)),
            ("receipt_id", models.CharField(blank=True, max_length=180)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("publication", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="viewer_exchanges", to="finance_live.videosocialpublication")),
        ], options={"constraints": [
            models.CheckConstraint(condition=models.Q(channel__in=["comment", "messenger"], language__in=["en", "ur"]), name="social_exchange_channel_lang"),
            models.CheckConstraint(condition=models.Q(status__in=["queued", "sending", "sent", "simulated", "escalated", "opted_out", "blocked", "uncertain"]), name="social_exchange_status"),
        ], "indexes": [models.Index(fields=["status", "received_at"], name="social_exchange_due_idx"),
                       models.Index(fields=["viewer_digest", "created_at"], name="social_exchange_viewer_idx")]}),
    ]
