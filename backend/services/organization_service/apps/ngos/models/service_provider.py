import uuid
from django.db import models
from django.db.models import Q

class ServiceProvider(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    provider_type = models.CharField(max_length=40, choices=[(x, x.title()) for x in ('restaurant', 'pharmacy', 'laboratory')])
    name = models.TextField()
    contact_person = models.TextField()
    email = models.EmailField(max_length=254)
    phone = models.CharField(max_length=32)
    address = models.TextField()
    registration_status = models.CharField(max_length=40, default='pending', choices=[(x, x.title()) for x in ('pending', 'approved', 'rejected', 'disabled')])

    class Meta:
        db_table = 'service_providers'
        constraints = [
            models.CheckConstraint(condition=Q(provider_type__in=['restaurant', 'pharmacy', 'laboratory']), name='ck_provider_type'),
            models.CheckConstraint(condition=Q(registration_status__in=['pending', 'approved', 'rejected', 'disabled']), name='ck_provider_reg_status'),
        ]
