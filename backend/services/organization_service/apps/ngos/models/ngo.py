import uuid
from django.db import models
from django.db.models import Q

class NGO(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        ACTIVE = 'active', 'Active'
        REJECTED = 'rejected', 'Rejected'
        DISABLED = 'disabled', 'Disabled'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.TextField()
    registration_number = models.TextField(unique=True)
    email = models.EmailField(max_length=254)
    phone = models.CharField(max_length=32)
    address = models.TextField()
    status = models.CharField(max_length=40, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'ngos'
        constraints = [
            models.CheckConstraint(condition=Q(status__in=['pending', 'active', 'rejected', 'disabled']), name='ck_ngo_status'),
            models.CheckConstraint(condition=~Q(registration_number=''), name='ck_ngo_registration_nonempty'),
        ]
        indexes = [models.Index(fields=['status', 'name'], name='idx_ngo_status_name')]

    def __str__(self):
        return self.name
