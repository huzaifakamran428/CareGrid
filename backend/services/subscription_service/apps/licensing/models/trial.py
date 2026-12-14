import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class Trial(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subscription = models.OneToOneField('subscription_licensing.NGOSubscription', on_delete=models.PROTECT)
    trial_start_date = models.DateField()
    trial_end_date = models.DateField()
    beneficiary_limit = models.PositiveIntegerField(default=5)

    class Meta:
        db_table = 'trials'
        constraints = [
            models.CheckConstraint(condition=Q(trial_end_date__gt=F("trial_start_date")), name='ck_trial_dates'),
            models.CheckConstraint(condition=Q(beneficiary_limit=5), name='ck_trial_limit'),
        ]
