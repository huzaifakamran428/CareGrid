import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class TransactionLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    transaction_type = models.CharField(max_length=40)
    status = models.CharField(max_length=40)
    amount = models.DecimalField(max_digits=14, decimal_places=2)
    timestamp = models.DateTimeField(auto_now_add=True)
    payment_reference_id = models.UUIDField(null=True, blank=True)
    settlement_reference_id = models.UUIDField(null=True, blank=True)
    currency = models.CharField(max_length=3, default='PKR')

    class Meta:
        db_table = 'transaction_logs'
        constraints = [
            models.CheckConstraint(condition=Q(amount__gte=0), name='ck_tx_amount'),
            models.CheckConstraint(condition=Q(payment_reference_id__isnull=False,settlement_reference_id__isnull=True)|Q(payment_reference_id__isnull=True,settlement_reference_id__isnull=False), name='ck_tx_ref_xor'),
        ]
