import uuid
from django.db import models
from django.db.models import Q

class NGOMembership(models.Model):
    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        DISABLED = 'disabled', 'Disabled'
        PENDING = 'pending', 'Pending'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT, related_name='memberships')
    user_reference_id = models.UUIDField()
    designation = models.TextField()
    status = models.CharField(max_length=40, choices=Status.choices, default=Status.PENDING)
    joined_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ngo_memberships'
        constraints = [
            models.UniqueConstraint(fields=['ngo', 'user_reference_id'], name='uq_ngo_membership_user'),
            models.CheckConstraint(condition=Q(status__in=['active', 'disabled', 'pending']), name='ck_ngo_membership_status'),
        ]
        indexes = [models.Index(fields=['user_reference_id', 'status'], name='idx_ngo_member_user_status')]
