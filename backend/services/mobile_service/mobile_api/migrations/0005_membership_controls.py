from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies = [("mobile_api", "0004_ngo_membership_dates")]
    operations = [
        migrations.AddField(model_name="registrationapplication", name="membership_plan", field=models.CharField(choices=[("trial","Trial"),("annual","Annual")], default="trial", max_length=12)),
        migrations.AddField(model_name="registrationapplication", name="membership_restriction", field=models.CharField(choices=[("active","Active"),("suspended","Suspended"),("blocked","Blocked")], default="active", max_length=12)),
        migrations.AddField(model_name="registrationapplication", name="membership_access_version", field=models.PositiveIntegerField(default=0)),
    ]
