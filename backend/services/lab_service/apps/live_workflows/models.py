import uuid
from django.conf import settings
from django.db import models

def user(related_name='+'):
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name)

def tenant():
    return models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')

class LabTest(models.Model):
    lab = user()
    ngo = tenant()
    name = models.CharField(max_length=160)
    instructions = models.CharField(max_length=500, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    starts_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(default=1)
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Booking(models.Model):
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name='bookings')
    beneficiary = user()
    ngo = tenant()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, default='requested')
    report = models.BinaryField(null=True, editable=False)
    report_type = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
