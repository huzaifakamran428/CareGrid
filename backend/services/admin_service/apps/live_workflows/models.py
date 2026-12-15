import uuid
from django.conf import settings
from django.db import models

def user(related_name='+'):
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name)

def tenant():
    return models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')

class WorkflowAudit(models.Model):
    actor = user()
    ngo = models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, null=True)
    action = models.CharField(max_length=80)
    record = models.CharField(max_length=100)
    created_at = models.DateTimeField(auto_now_add=True)
