import uuid

from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class Donation(models.Model):
    sponsor = user_field()
    ngo = tenant_field()
    category = models.CharField(max_length=60)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, default='pledged')
    receipt = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
