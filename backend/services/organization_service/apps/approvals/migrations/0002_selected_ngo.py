from django.db import migrations, models
from django.db.models import Q

def check_legacy(apps, schema_editor):
    Request=apps.get_model("organization_approvals","RegistrationRequest")
    invalid=Request.objects.exclude(Q(applicant_type="ngo",requesting_ngo__isnull=True)|Q(applicant_type__in=["service_provider","sponsor"],requesting_ngo__isnull=False))
    if invalid.exists():
        raise RuntimeError("Existing registration requests need verified NGO reconciliation before migration; no records were changed.")

class Migration(migrations.Migration):
    dependencies=[("organization_approvals","0001_initial")]
    operations=[
        migrations.RunPython(check_legacy,migrations.RunPython.noop),
        migrations.AddConstraint(model_name="registrationrequest",constraint=models.CheckConstraint(condition=Q(applicant_type="ngo",requesting_ngo__isnull=True)|Q(applicant_type__in=["service_provider","sponsor"],requesting_ngo__isnull=False),name="ck_reg_selected_ngo")),
    ]
