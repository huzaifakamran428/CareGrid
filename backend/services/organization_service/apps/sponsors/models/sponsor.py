import uuid
from django.db import models
from django.db.models import Q

class Sponsor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    full_name = models.TextField()
    organization_name = models.TextField(null=True, blank=True)
    email = models.EmailField(max_length=254)
    phone = models.CharField(max_length=32)
    sponsor_type = models.CharField(max_length=40, choices=[(x, x.title()) for x in ('individual', 'organization')])
    status = models.CharField(max_length=40, default='pending', choices=[(x, x.title()) for x in ('pending', 'approved', 'rejected', 'disabled')])

    class Meta:
        db_table = 'sponsors'
        constraints = [
            models.CheckConstraint(condition=Q(sponsor_type__in=['individual', 'organization']), name='ck_sponsor_type'),
            models.CheckConstraint(condition=Q(status__in=['pending', 'approved', 'rejected', 'disabled']), name='ck_sponsor_status'),
        ]
