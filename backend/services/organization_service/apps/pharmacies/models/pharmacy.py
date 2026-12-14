import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class Pharmacy(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.OneToOneField('organization_ngos.ServiceProvider', on_delete=models.PROTECT)
    business_name = models.TextField()
    license_number = models.TextField()

    class Meta:
        db_table = 'pharmacies'
