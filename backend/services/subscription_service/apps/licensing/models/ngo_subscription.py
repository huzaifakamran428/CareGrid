import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class NGOSubscription(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT)
    plan = models.ForeignKey('subscription_licensing.SubscriptionPlan', on_delete=models.PROTECT)
    start_date = models.DateField()
    expiry_date = models.DateField()
    subscription_status = models.CharField(max_length=40, default='pending')
    purchased_price = models.DecimalField(max_digits=14, decimal_places=2, null=True, blank=True)
    currency = models.CharField(max_length=3, default='PKR')

    class Meta:
        db_table = 'ngo_subscriptions'
        constraints = [
            models.CheckConstraint(condition=Q(expiry_date__gt=F("start_date")), name='ck_sub_dates'),
            models.CheckConstraint(condition=Q(purchased_price__isnull=True)|Q(purchased_price__gte=0), name='ck_sub_price'),
            models.CheckConstraint(condition=Q(subscription_status__in=['pending','active','expired','disabled']), name='ck_sub_status'),
            models.UniqueConstraint(fields=['ngo'], name='uq_ngo_active_sub', condition=Q(subscription_status='active')),
        ]
