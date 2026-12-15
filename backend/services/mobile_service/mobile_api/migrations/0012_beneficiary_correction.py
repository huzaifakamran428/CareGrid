from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("mobile_api","0011_beneficiary_photo"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name="BeneficiaryCorrection",fields=[
        ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
        ("reason",models.CharField(max_length=300)),
        ("changed_fields",models.CharField(max_length=100)),
        ("created_at",models.DateTimeField(auto_now_add=True)),
        ("beneficiary",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="corrections",to="mobile_api.beneficiary")),
        ("actor",models.ForeignKey(null=True,on_delete=django.db.models.deletion.SET_NULL,to=settings.AUTH_USER_MODEL)),
    ])]
