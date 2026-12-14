import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class Restaurant(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider = models.OneToOneField('organization_ngos.ServiceProvider', on_delete=models.PROTECT)
    business_name = models.TextField()
    food_type = models.CharField(max_length=40)

    class Meta:
        db_table = 'restaurants'
