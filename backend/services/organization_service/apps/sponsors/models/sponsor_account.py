import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class SponsorAccount(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    sponsor = models.ForeignKey('organization_sponsors.Sponsor', on_delete=models.PROTECT)
    ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT)
    user_reference_id = models.UUIDField(db_index=True)
    account_number = models.TextField(unique=True)
    account_status = models.CharField(max_length=40, default='pending')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'sponsor_accounts'
        constraints = [
            models.UniqueConstraint(fields=['sponsor', 'ngo'], name='uq_sponsor_ngo'),
            models.CheckConstraint(condition=Q(account_status__in=['pending','active','disabled']), name='ck_sponsor_account_status'),
        ]
