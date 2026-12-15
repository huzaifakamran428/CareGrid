from calendar import monthrange
from datetime import timedelta
from django.db import migrations

def extend_trials(apps,schema_editor):
    App=apps.get_model("mobile_api","RegistrationApplication")
    Change=apps.get_model("mobile_api","MembershipExpiryChange")
    db=schema_editor.connection.alias
    for app in App.objects.using(db).filter(role="ngo",status="approved",membership_plan="trial",membership_started_on__isnull=False).iterator():
        start=app.membership_started_on
        if app.membership_expires_on!=start+timedelta(days=5) or Change.objects.using(db).filter(application_id=app.pk).exists():
            continue
        year,month=divmod(start.year*12+start.month,12)
        end=start.replace(year=year,month=month+1,day=min(start.day,monthrange(year,month+1)[1]))
        App.objects.using(db).filter(pk=app.pk).update(membership_expires_on=end)
        Change.objects.using(db).create(application_id=app.pk,old_expiry=app.membership_expires_on,new_expiry=end,reason="One-month trial policy; full access still ends after day five.")

class Migration(migrations.Migration):
    dependencies=[("mobile_api","0012_beneficiary_correction")]
    operations=[migrations.RunPython(extend_trials,migrations.RunPython.noop)]
