from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class FoodListing(models.Model):
    restaurant = user_field()
    ngo = tenant_field()
    title = models.CharField(max_length=160)
    quantity = models.PositiveIntegerField()
    unit = models.CharField(max_length=30)
    pickup_address = models.CharField(max_length=300)
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=20, default='available')
    created_at = models.DateTimeField(auto_now_add=True)

class CollectionRequest(models.Model):
    listing = models.OneToOneField(FoodListing, on_delete=models.PROTECT, related_name='collection')
    requester = user_field()
    ngo = tenant_field()
    status = models.CharField(max_length=20, default='requested')
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

class FoodAllocation(models.Model):
    listing = models.ForeignKey(FoodListing, on_delete=models.PROTECT, related_name='allocations')
    beneficiary = user_field()
    quantity = models.PositiveIntegerField()
    assigned_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)
