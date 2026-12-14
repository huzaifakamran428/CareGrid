import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [("mobile_api", "0001_initial"), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [
        migrations.CreateModel(name="RegistrationApplication", fields=[
            ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
            ("role", models.CharField(max_length=16, choices=[(x,x.title()) for x in ("beneficiary","restaurant","sponsor","ngo","pharmacy","lab")])),
            ("full_name", models.CharField(max_length=200)), ("phone", models.CharField(max_length=32)),
            ("address", models.CharField(max_length=500)), ("cnic", models.CharField(max_length=15, blank=True)),
            ("status", models.CharField(max_length=12, choices=[(x,x.title()) for x in ("pending","approved","rejected")], default="pending", db_index=True)),
            ("decision_reason", models.CharField(max_length=500, blank=True)),
            ("reviewed_at", models.DateTimeField(null=True, blank=True)), ("created_at", models.DateTimeField(auto_now_add=True)),
            ("user", models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,to=settings.AUTH_USER_MODEL)),
            ("reviewed_by", models.ForeignKey(null=True,blank=True,on_delete=django.db.models.deletion.SET_NULL,related_name="reviewed_caregrid_applications",to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="RegistrationDocument", fields=[
            ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
            ("kind", models.CharField(max_length=32)), ("filename", models.CharField(max_length=200)),
            ("content_type", models.CharField(max_length=40)), ("content", models.BinaryField(editable=False)),
            ("application", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="documents",to="mobile_api.registrationapplication")),
        ]),
        migrations.AddConstraint(model_name="registrationdocument",constraint=models.UniqueConstraint(fields=("application","kind"),name="unique_registration_document_kind")),
    ]
