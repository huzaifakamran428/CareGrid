import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class ActivityLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_reference_id = models.UUIDField(null=True, blank=True)
    ngo_reference_id = models.UUIDField(null=True, blank=True)
    action = models.TextField()
    entity_type = models.CharField(max_length=40)
    entity_reference = models.TextField()
    description = models.TextField()
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'activity_logs'
        indexes = [
            models.Index(fields=['ngo_reference_id', 'timestamp'], name='idx_activity_log_ngo_time'),
        ]
