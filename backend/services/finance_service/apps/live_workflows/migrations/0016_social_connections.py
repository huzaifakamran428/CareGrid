import uuid
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("finance_live", "0015_campaign_creative_video"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.AddField(model_name="fundraisingagentrun", name="review_notified_at", field=models.DateTimeField(null=True, blank=True)),
        migrations.AddField(model_name="videosocialpublication", name="last_comment_poll_at", field=models.DateTimeField(null=True, blank=True)),
        migrations.CreateModel(name="SocialAccount", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("ngo", models.OneToOneField("mobile_api.registrationapplication", on_delete=models.PROTECT, related_name="+")),
            ("page_id", models.CharField(max_length=40, unique=True)),
            ("display_name", models.CharField(max_length=200)),
            ("token_ciphertext", models.TextField(blank=True, default="")),
            ("scopes", models.JSONField(default=list)),
            ("expires_at", models.DateTimeField(null=True, blank=True)),
            ("active", models.BooleanField(default=False)),
            ("revision", models.PositiveIntegerField(default=1)),
            ("messenger_subscribed", models.BooleanField(default=False)),
            ("connected_by", models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("updated_at", models.DateTimeField(auto_now=True)),
        ]),
        migrations.CreateModel(name="SocialOAuthFlow", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("ngo", models.ForeignKey("mobile_api.registrationapplication", on_delete=models.CASCADE, related_name="+")),
            ("actor", models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")),
            ("membership_version", models.PositiveIntegerField()),
            ("state_digest", models.CharField(max_length=64, unique=True)),
            ("candidates_ciphertext", models.TextField(blank=True, default="")),
            ("status", models.CharField(max_length=16, default="pending")),
            ("expires_at", models.DateTimeField(db_index=True)),
            ("created_at", models.DateTimeField(auto_now_add=True)),
        ]),
        migrations.CreateModel(name="SocialConnectionAttempt", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("ngo", models.ForeignKey("mobile_api.registrationapplication", on_delete=models.CASCADE, related_name="+")),
            ("created_at", models.DateTimeField(auto_now_add=True, db_index=True)),
        ]),
    ]
