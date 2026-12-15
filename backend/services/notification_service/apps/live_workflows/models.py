import uuid
from django.conf import settings
from django.db import models

def user(related_name='+'):
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name)

def tenant():
    return models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')

class Notice(models.Model):
    recipient = user()
    text = models.CharField(max_length=300)
    read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
