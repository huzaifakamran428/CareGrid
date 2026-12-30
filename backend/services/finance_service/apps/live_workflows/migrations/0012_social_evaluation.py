from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("finance_live", "0011_social_video_engagement")]
    operations = [
        migrations.CreateModel(name="SocialCampaignEvaluation", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("mode", models.CharField(max_length=10)),
            ("request_key", models.UUIDField()),
            ("observations", models.JSONField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
            ("run", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="evaluations", to="finance_live.fundraisingagentrun")),
        ], options={"constraints": [
            models.UniqueConstraint(fields=("run", "mode", "request_key"), name="social_eval_unique_request"),
            models.CheckConstraint(condition=models.Q(mode__in=["sandbox", "live"]), name="social_eval_mode_valid"),
        ]}),
        migrations.CreateModel(name="SocialDonationEvidence", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("reference_digest", models.CharField(max_length=64, unique=True)),
            ("amount", models.DecimalField(decimal_places=2, max_digits=12)),
            ("received_at", models.DateField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("recorded_by", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="+", to=settings.AUTH_USER_MODEL)),
            ("publication", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="donation_evidence", to="finance_live.videosocialpublication")),
        ], options={"constraints": [models.CheckConstraint(condition=models.Q(amount__gt=0), name="social_donation_positive")]}),
    ]
