import uuid
from django.conf import settings
from django.db import models

class Beneficiary(models.Model):
    class AccountStatus(models.TextChoices):
        ACTIVE = "active", "Active"
        PENDING = "pending", "Pending"
        BLOCKED = "blocked", "Blocked"
    class CardStatus(models.TextChoices):
        NOT_ISSUED = "not_issued", "Not issued"
        ACTIVE = "active", "Active"
        BLOCKED = "blocked", "Blocked"
        EXPIRED = "expired", "Expired"
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    ngo_reference = models.CharField(max_length=80, db_index=True)
    ngo_name = models.CharField(max_length=200)
    full_name = models.CharField(max_length=200)
    cnic = models.CharField(max_length=15, blank=True)
    address = models.CharField(max_length=500, blank=True)
    phone = models.CharField(max_length=32, blank=True)
    account_status = models.CharField(max_length=12, choices=AccountStatus.choices, default=AccountStatus.PENDING)
    digital_id = models.CharField(max_length=80, unique=True, null=True, blank=True)
    card_status = models.CharField(max_length=12, choices=CardStatus.choices, default=CardStatus.NOT_ISSUED)
    issued_at = models.DateField(null=True, blank=True)
    expires_at = models.DateField(null=True, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return str(self.pk)

class EmailChallenge(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    code_hash = models.CharField(max_length=255)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    consumed = models.BooleanField(default=False)

class MobileSession(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    token_hash = models.CharField(max_length=64, unique=True)
    expires_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)
