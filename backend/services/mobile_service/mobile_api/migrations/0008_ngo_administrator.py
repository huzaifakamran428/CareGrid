import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[("mobile_api","0007_membership_expiry_change"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[
        migrations.CreateModel(name="NgoAdministrator",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("ngo",models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,related_name="ngo_administrator",to="mobile_api.registrationapplication")),
            ("user",models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,related_name="caregrid_ngo_administrator",to=settings.AUTH_USER_MODEL)),
            ("created_by",models.ForeignKey(null=True,on_delete=django.db.models.deletion.SET_NULL,related_name="created_ngo_administrators",to=settings.AUTH_USER_MODEL)),
        ]),
        migrations.CreateModel(name="NgoActivity",fields=[
            ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
            ("action",models.CharField(max_length=40)),
            ("beneficiary_reference",models.CharField(blank=True,max_length=80)),
            ("created_at",models.DateTimeField(auto_now_add=True)),
            ("ngo",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="ngo_activities",to="mobile_api.registrationapplication")),
            ("actor",models.ForeignKey(null=True,on_delete=django.db.models.deletion.SET_NULL,to=settings.AUTH_USER_MODEL)),
        ],options={"ordering":["-created_at","-pk"]}),
    ]
