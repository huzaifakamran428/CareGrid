import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="Beneficiary", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("ngo_reference", models.CharField(db_index=True, max_length=80)),
            ("ngo_name", models.CharField(max_length=200)),
            ("full_name", models.CharField(max_length=200)),
            ("cnic", models.CharField(blank=True, max_length=15)),
            ("address", models.CharField(blank=True, max_length=500)),
            ("phone", models.CharField(blank=True, max_length=32)),
            ("account_status", models.CharField(choices=[("active","Active"),("pending","Pending"),("blocked","Blocked")], default="pending", max_length=12)),
            ("digital_id", models.CharField(blank=True, max_length=80, null=True, unique=True)),
            ("card_status", models.CharField(choices=[("not_issued","Not issued"),("active","Active"),("blocked","Blocked"),("expired","Expired")], default="not_issued", max_length=12)),
            ("issued_at", models.DateField(blank=True, null=True)),
            ("expires_at", models.DateField(blank=True, null=True)),
            ("updated_at", models.DateTimeField(auto_now=True)),
            ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="EmailChallenge", fields=[
            ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
            ("code_hash", models.CharField(max_length=255)),
            ("expires_at", models.DateTimeField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("attempts", models.PositiveSmallIntegerField(default=0)),
            ("consumed", models.BooleanField(default=False)),
            ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="MobileSession", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("token_hash", models.CharField(max_length=64, unique=True)),
            ("expires_at", models.DateTimeField()),
            ("created_at", models.DateTimeField(auto_now_add=True)),
            ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, to=settings.AUTH_USER_MODEL)),
        ]),
    ]
