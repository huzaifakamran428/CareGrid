from datetime import timedelta
from django.db import migrations, models

def enforce_trial_policy(apps, schema_editor):
    Application=apps.get_model("mobile_api","RegistrationApplication")
    Beneficiary=apps.get_model("mobile_api","Beneficiary")
    for ngo in Application.objects.filter(role="ngo",status="approved").iterator():
        fields=["beneficiary_slots_used"]
        ngo.beneficiary_slots_used=Beneficiary.objects.filter(ngo_reference=str(ngo.pk)).count()
        if ngo.membership_plan=="trial" and ngo.membership_started_on and ngo.membership_expires_on:
            cap=ngo.membership_started_on+timedelta(days=5)
            if ngo.membership_expires_on>cap:
                ngo.membership_expires_on=cap
                fields.append("membership_expires_on")
        ngo.save(update_fields=fields)

class Migration(migrations.Migration):
    dependencies=[("mobile_api","0005_membership_controls")]
    operations=[
        migrations.AddField(model_name="registrationapplication",name="beneficiary_slots_used",field=models.PositiveIntegerField(default=0)),
        migrations.RunPython(enforce_trial_policy,migrations.RunPython.noop),
    ]
