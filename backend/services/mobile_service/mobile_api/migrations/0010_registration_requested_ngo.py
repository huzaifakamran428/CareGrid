from django.db import migrations, models
import django.db.models.deletion
import uuid

def recover_existing_links(apps, schema_editor):
    Application = apps.get_model("mobile_api", "RegistrationApplication")
    Beneficiary = apps.get_model("mobile_api", "Beneficiary")
    for beneficiary in Beneficiary.objects.exclude(ngo_reference="").iterator():
        try:
            ngo_id = uuid.UUID(str(beneficiary.ngo_reference))
        except (ValueError, TypeError):
            continue
        if Application.objects.filter(pk=ngo_id, role="ngo").exists():
            Application.objects.filter(user_id=beneficiary.user_id, role="beneficiary", requested_ngo__isnull=True).update(requested_ngo_id=ngo_id)

class Migration(migrations.Migration):
    dependencies = [("mobile_api", "0009_ngo_workspace_record")]
    operations = [
        migrations.AddField(model_name="registrationapplication", name="requested_ngo", field=models.ForeignKey(blank=True,null=True,on_delete=django.db.models.deletion.PROTECT,related_name="participant_applications",to="mobile_api.registrationapplication")),
        migrations.RunPython(recover_existing_links, migrations.RunPython.noop),
    ]
