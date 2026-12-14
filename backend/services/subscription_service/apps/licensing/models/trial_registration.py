import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class TrialRegistration(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    trial = models.ForeignKey('subscription_licensing.Trial', on_delete=models.PROTECT)
    beneficiary = models.ForeignKey('beneficiary_beneficiaries.Beneficiary', on_delete=models.PROTECT)
    registered_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'trial_registrations'
        constraints = [
            models.UniqueConstraint(fields=['trial', 'beneficiary'], name='uq_trial_beneficiary'),
        ]
