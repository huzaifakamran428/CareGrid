from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies=[("mobile_api","0010_registration_requested_ngo"),migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations=[migrations.CreateModel(name="BeneficiaryPhoto",fields=[
        ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
        ("content",models.BinaryField(editable=False)),
        ("updated_at",models.DateTimeField(auto_now=True)),
        ("beneficiary",models.OneToOneField(on_delete=django.db.models.deletion.CASCADE,related_name="profile_photo",to="mobile_api.beneficiary")),
        ("updated_by",models.ForeignKey(null=True,on_delete=django.db.models.deletion.SET_NULL,to=settings.AUTH_USER_MODEL)),
    ])]
