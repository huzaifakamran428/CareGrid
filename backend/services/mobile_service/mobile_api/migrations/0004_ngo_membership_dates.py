from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("mobile_api", "0003_core_identity_link")]
    operations = [
        migrations.AddField(model_name="registrationapplication", name="membership_started_on", field=models.DateField(blank=True, null=True)),
        migrations.AddField(model_name="registrationapplication", name="membership_expires_on", field=models.DateField(blank=True, null=True)),
    ]
