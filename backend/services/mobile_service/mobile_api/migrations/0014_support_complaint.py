import uuid
from django.conf import settings
from django.db import migrations, models
import django.db.models.deletion

class Migration(migrations.Migration):
    dependencies = [('mobile_api', '0013_one_month_trial'), migrations.swappable_dependency(settings.AUTH_USER_MODEL)]
    operations = [migrations.CreateModel(name='SupportComplaint', fields=[
        ('reference', models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
        ('category', models.CharField(max_length=40)),
        ('subject', models.CharField(max_length=100)),
        ('description', models.TextField(max_length=1200)),
        ('service_reference', models.CharField(max_length=70, blank=True)),
        ('status', models.CharField(max_length=20, choices=[('submitted', 'Submitted'), ('in_progress', 'In progress'), ('resolved', 'Resolved')], default='submitted')),
        ('admin_response', models.TextField(blank=True, max_length=2000)),
        ('created_at', models.DateTimeField(auto_now_add=True)),
        ('user', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name='support_complaints', to=settings.AUTH_USER_MODEL)),
    ])]
