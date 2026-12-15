import uuid
from django.conf import settings
from django.db import models

def user(related_name='+'):
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name)

def tenant():
    return models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')

class Prescription(models.Model):
    beneficiary = user("prescriptions_sent")
    pharmacy = user("prescriptions_received")
    ngo = tenant()
    note = models.CharField(max_length=500, blank=True)
    document = models.BinaryField(editable=False)
    document_type = models.CharField(max_length=40)
    status = models.CharField(max_length=20, default='submitted')
    pharmacy_note = models.CharField(max_length=500, blank=True)
    quoted_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
