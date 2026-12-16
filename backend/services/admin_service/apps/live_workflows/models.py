from django.db import models

from mobile_api.workflow_fields import user_field


class WorkflowAudit(models.Model):
    actor = user_field()
    ngo = models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, null=True)
    action = models.CharField(max_length=80)
    record = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
