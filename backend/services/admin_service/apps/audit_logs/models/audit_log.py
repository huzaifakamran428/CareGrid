import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class AuditLog(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    actor_reference_id = models.UUIDField(null=True, blank=True)
    ngo_reference_id = models.UUIDField(null=True, blank=True)
    action = models.TextField()
    affected_entity = models.TextField()
    affected_record = models.TextField()
    change_details = models.JSONField(default=dict)
    outcome = models.TextField()
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    timestamp = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'audit_logs'
        indexes = [
            models.Index(fields=['ngo_reference_id', 'timestamp'], name='idx_audit_log_ngo_time'),
        ]
