import uuid
from django.conf import settings
from django.db import models

def user(related_name='+'):
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name)

def tenant():
    return models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')

class Donation(models.Model):
    sponsor = user()
    ngo = tenant()
    category = models.CharField(max_length=60)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, default='pledged')
    receipt = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)
