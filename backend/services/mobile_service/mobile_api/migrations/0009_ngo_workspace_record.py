import django.db.models.deletion
from django.db import migrations, models

class Migration(migrations.Migration):
    dependencies=[("mobile_api","0008_ngo_administrator")]
    operations=[migrations.CreateModel(name="NgoWorkspaceRecord",fields=[
        ("id",models.BigAutoField(auto_created=True,primary_key=True,serialize=False,verbose_name="ID")),
        ("kind",models.CharField(choices=[(x,x) for x in ("providers","sponsors","food","notifications","funds")],max_length=20)),
        ("title",models.CharField(max_length=200)),
        ("details",models.CharField(blank=True,max_length=1000)),
        ("state",models.CharField(choices=[("open","Open"),("completed","Completed"),("archived","Archived")],default="open",max_length=16)),
        ("amount",models.DecimalField(blank=True,decimal_places=2,max_digits=12,null=True)),
        ("created_at",models.DateTimeField(auto_now_add=True)),
        ("updated_at",models.DateTimeField(auto_now=True)),
        ("ngo",models.ForeignKey(on_delete=django.db.models.deletion.CASCADE,related_name="workspace_records",to="mobile_api.registrationapplication")),
    ],options={"ordering":["-created_at","-pk"]})]
