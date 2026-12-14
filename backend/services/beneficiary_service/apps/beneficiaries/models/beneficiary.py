import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class Beneficiary(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_reference_id = models.UUIDField(null=True, blank=True, unique=True)
    ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT, null=True, blank=True)
    full_name = models.TextField()
    cnic = models.CharField(max_length=13, null=True, blank=True, db_index=True)
    date_of_birth = models.DateField(null=True, blank=True)
    gender = models.TextField(null=True, blank=True)
    phone = models.CharField(max_length=32, null=True, blank=True)
    address = models.TextField()
    picture_reference = models.TextField(null=True, blank=True)
    account_status = models.CharField(max_length=40, default='pending')
    cnic_verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'beneficiaries'
        constraints = [
            models.CheckConstraint(condition=Q(account_status__in=['pending','active','blocked']), name='ck_ben_status'),
            models.CheckConstraint(condition=Q(cnic__isnull=True)|Q(cnic__regex=r'^[0-9]{13}$'), name='ck_ben_cnic'),
            models.CheckConstraint(condition=Q(cnic_verified_at__isnull=True)|Q(cnic__isnull=False), name='ck_ben_verified'),
            models.CheckConstraint(condition=~Q(account_status='active')|Q(ngo__isnull=False), name='ck_ben_active_ngo'),
            models.UniqueConstraint(fields=['cnic'], name='uq_ben_verified_cnic', condition=Q(cnic_verified_at__isnull=False)),
        ]
        indexes = [
            models.Index(fields=['ngo', 'full_name'], name='idx_ben_ngo_name'),
            models.Index(fields=['ngo', 'cnic'], name='idx_ben_ngo_cnic'),
        ]
