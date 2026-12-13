import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class DigitalID(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    beneficiary = models.ForeignKey('beneficiary_beneficiaries.Beneficiary', on_delete=models.PROTECT)
    unique_code = models.TextField(unique=True)
    card_status = models.CharField(max_length=40, default='active')
    issued_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'digital_ids'
        constraints = [
            models.CheckConstraint(condition=Q(card_status__in=['active','blocked','expired','revoked']), name='ck_did_status'),
            models.CheckConstraint(condition=Q(expires_at__isnull=True)|Q(expires_at__gt=F("issued_at")), name='ck_did_dates'),
            models.CheckConstraint(condition=~Q(unique_code=''), name='ck_did_code'),
            models.UniqueConstraint(fields=['beneficiary'], name='uq_did_active', condition=Q(card_status='active')),
        ]
