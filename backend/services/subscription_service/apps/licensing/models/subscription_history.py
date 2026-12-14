import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class SubscriptionHistory(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    subscription = models.ForeignKey('subscription_licensing.NGOSubscription', on_delete=models.PROTECT)
    action = models.TextField()
    previous_status = models.CharField(max_length=40)
    new_status = models.CharField(max_length=40)
    changed_by_reference_id = models.UUIDField(null=True, blank=True)
    changed_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'subscription_histories'
