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

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='food_listing_positive_quantity',
            ),
        ]


class CollectionRequest(models.Model):
    listing = models.ForeignKey(
        FoodListing,
        on_delete=models.PROTECT,
        related_name='collection_requests',
    )
    requested_quantity = models.PositiveIntegerField()
    approved_quantity = models.PositiveIntegerField(default=0)
    collected_quantity = models.PositiveIntegerField(default=0)
    request_key = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    requester = user_field()
    ngo = tenant_field()
    status = models.CharField(max_length=20, default='requested')
    note = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(requested_quantity__gt=0),
                name='food_request_positive_quantity',
            ),
            models.CheckConstraint(
                condition=models.Q(
                    approved_quantity__lte=models.F('requested_quantity'),
                    collected_quantity__lte=models.F('approved_quantity'),
                ),
                name='food_request_quantity_bounds',
            ),
            models.UniqueConstraint(
                fields=['listing', 'request_key'],
                name='food_request_unique_retry_key',
            ),
        ]


class FoodAllocation(models.Model):
    listing = models.ForeignKey(FoodListing, on_delete=models.PROTECT, related_name='allocations')
    beneficiary = user_field()
    quantity = models.PositiveIntegerField()
    assigned_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)



class FoodStockEvent(models.Model):
    class Kind(models.TextChoices):
        RESERVED = 'reserved', 'Reserved'
        COLLECTED = 'collected', 'Collected'
        RELEASED = 'released', 'Released'

    collection_request = models.ForeignKey(
        CollectionRequest,
        on_delete=models.PROTECT,
        related_name='stock_events',
    )
    actor = user_field()
    kind = models.CharField(max_length=16, choices=Kind.choices)
    quantity = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['created_at', 'pk']
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='food_stock_event_positive_quantity',
            ),
            models.UniqueConstraint(
                fields=['collection_request', 'kind'],
                name='food_stock_event_unique_transition',
            ),
        ]
