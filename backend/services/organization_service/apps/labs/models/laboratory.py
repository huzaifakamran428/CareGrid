import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class Laboratory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.OneToOneField('organization_ngos.ServiceProvider', on_delete=models.PROTECT)
    lab_name = models.TextField()
    license_number = models.TextField()
    lab_type = models.CharField(max_length=40)

    class Meta:
        db_table = 'laboratories'
