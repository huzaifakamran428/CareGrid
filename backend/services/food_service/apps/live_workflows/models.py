import uuid
from django.conf import settings
from django.db import models

def user(related_name='+'):
    return models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name=related_name)

def tenant():
    return models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')

class FoodListing(models.Model):
    restaurant = user()
    ngo = tenant()
    title = models.CharField(max_length=160)
    quantity = models.PositiveIntegerField()
    unit = models.CharField(max_length=30)
    pickup_address = models.CharField(max_length=300)
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=20, default='available')
    created_at = models.DateTimeField(auto_now_add=True)

class CollectionRequest(models.Model):
    listing = models.OneToOneField(FoodListing, on_delete=models.PROTECT, related_name='collection')
    requester = user()
    ngo = tenant()
    status = models.CharField(max_length=20, default='requested')
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class FoodAllocation(models.Model):
    listing = models.ForeignKey(FoodListing, on_delete=models.PROTECT, related_name='allocations')
    beneficiary = user()
    quantity = models.PositiveIntegerField()
    assigned_by = user()
    created_at = models.DateTimeField(auto_now_add=True)
