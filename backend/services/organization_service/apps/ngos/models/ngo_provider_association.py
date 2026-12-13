import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class NGOProviderAssociation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT)
    provider = models.ForeignKey('organization_ngos.ServiceProvider', on_delete=models.PROTECT)
    association_status = models.CharField(max_length=40, default='pending')
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ngo_provider_associations'
        constraints = [
            models.UniqueConstraint(fields=['ngo', 'provider'], name='uq_ngo_provider'),
            models.CheckConstraint(condition=Q(association_status__in=['pending','active','disabled']), name='ck_ngo_provider_status'),
        ]
