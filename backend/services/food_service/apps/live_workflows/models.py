from django.conf import settings
from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class FoodListing(models.Model):
    restaurant = user_field()
    ngo = tenant_field()
    title = models.CharField(max_length=160)
    food_type = models.CharField(max_length=60, blank=True)
    description = models.CharField(max_length=500, blank=True)
    pickup_from = models.DateTimeField(null=True, blank=True)
    submission_key = models.UUIDField(null=True, blank=True)
    submission_digest = models.CharField(max_length=64, blank=True)
    version = models.PositiveIntegerField(default=1)
    withdrawal_reason = models.CharField(max_length=500, blank=True)
    suspension_reason = models.CharField(max_length=500, blank=True)
    quantity = models.PositiveIntegerField()
    unit = models.CharField(max_length=30)
    pickup_address = models.CharField(max_length=300)

    pickup_latitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True,
    )

    pickup_longitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
        null=True,
        blank=True,
    )
    expires_at = models.DateTimeField()
    status = models.CharField(max_length=20, default='available')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=['restaurant', 'submission_key'],
                name='food_listing_unique_submission',
            ),
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='food_listing_positive_quantity',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        pickup_latitude__isnull=True,
                        pickup_longitude__isnull=True,
                    ) |
                    models.Q(
                        pickup_latitude__isnull=False,
                        pickup_longitude__isnull=False,
                        pickup_latitude__gte=-90,
                        pickup_latitude__lte=90,
                        pickup_longitude__gte=-180,
                        pickup_longitude__lte=180,
                    )
                ),
                name='food_pickup_valid_coordinates',
            ),
        ]


class CollectionRequest(models.Model):
    listing = models.ForeignKey(
        FoodListing,
        on_delete=models.PROTECT,
        related_name='collection_requests',
    )
    direction = models.CharField(max_length=12, default="request", choices=[("request", "NGO request"), ("invitation", "Restaurant invitation")])
    requested_quantity = models.PositiveIntegerField()
    approved_quantity = models.PositiveIntegerField(default=0)
    collected_quantity = models.PositiveIntegerField(default=0)
    request_key = models.UUIDField(null=True, blank=True)
    approved_at = models.DateTimeField(null=True, blank=True)
    collected_at = models.DateTimeField(null=True, blank=True)
    proposed_pickup_at = models.DateTimeField(null=True, blank=True)
    discrepancy_reason = models.CharField(max_length=500, blank=True)
    close_reason = models.CharField(max_length=500, blank=True)
    closed_at = models.DateTimeField(null=True, blank=True)
    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )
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
            models.UniqueConstraint(
                fields=["listing", "ngo"], condition=models.Q(direction="invitation"),
                name="food_unique_ngo_invitation",
            ),
        ]


class FoodAllocation(models.Model):
    collection_lot = models.ForeignKey(
        'FoodCollectionLot',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='allocations',
    )
    food_need = models.ForeignKey(
        'mobile_api.FoodNeed',
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='allocations',
    )
    listing = models.ForeignKey(FoodListing, on_delete=models.PROTECT, related_name='allocations')
    beneficiary = user_field()
    quantity = models.PositiveIntegerField()
    assigned_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)



    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='food_allocation_positive_quantity',
            ),
        ]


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



class FoodCollectionLot(models.Model):
    collection_request = models.OneToOneField(
        CollectionRequest,
        on_delete=models.PROTECT,
        related_name='collection_lot',
    )

    quantity = models.PositiveIntegerField()
    expires_at = models.DateTimeField()
    received_at = models.DateTimeField(null=True, blank=True)

    closed_unused_quantity = models.PositiveIntegerField(default=0)
    closed_at = models.DateTimeField(null=True, blank=True)

    legacy_imported = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='food_lot_positive_quantity',
            ),
            models.CheckConstraint(
                condition=models.Q(
                    closed_unused_quantity__lte=models.F('quantity')
                ),
                name='food_lot_closed_within_quantity',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(closed_unused_quantity=0) |
                    models.Q(closed_at__isnull=False)
                ),
                name='food_lot_closure_required',
            ),
        ]


class ShelterDestination(models.Model):
    ngo = tenant_field()
    name = models.CharField(max_length=200)
    address = models.CharField(max_length=300)
    active = models.BooleanField(default=True)

    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )

    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=(
                    models.Q(
                        approved_by__isnull=True,
                        approved_at__isnull=True,
                    ) |
                    models.Q(
                        approved_by__isnull=False,
                        approved_at__isnull=False,
                    )
                ),
                name='food_shelter_approval_pair',
            ),
        ]


class FoodHandover(models.Model):
    collection_lot = models.ForeignKey(
        FoodCollectionLot,
        on_delete=models.PROTECT,
        related_name='handovers',
    )

    allocation = models.ForeignKey(
        FoodAllocation,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='handovers',
    )

    shelter = models.ForeignKey(
        ShelterDestination,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='handovers',
    )

    officer = user_field()
    quantity = models.PositiveIntegerField()
    receipt_key = models.UUIDField(unique=True)
    delivered_at = models.DateTimeField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['delivered_at', 'pk']

        constraints = [
            models.CheckConstraint(
                condition=models.Q(quantity__gt=0),
                name='food_handover_positive_quantity',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        allocation__isnull=False,
                        shelter__isnull=True,
                    ) |
                    models.Q(
                        allocation__isnull=True,
                        shelter__isnull=False,
                    )
                ),
                name='food_handover_exactly_one_target',
            ),
        ]



class FoodServiceArea(models.Model):
    ngo = tenant_field()

    name = models.CharField(max_length=160)

    center_latitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    center_longitude = models.DecimalField(
        max_digits=10,
        decimal_places=7,
    )

    radius_km = models.DecimalField(
        max_digits=7,
        decimal_places=2,
    )

    active = models.BooleanField(default=True)
    created_by = user_field()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    center_latitude__gte=-90,
                    center_latitude__lte=90,
                    center_longitude__gte=-180,
                    center_longitude__lte=180,
                ),
                name='food_area_valid_coordinates',
            ),
            models.CheckConstraint(
                condition=models.Q(radius_km__gt=0),
                name='food_area_positive_radius',
            ),
        ]

        indexes = [
            models.Index(
                fields=['ngo', 'active'],
                name='food_area_ngo_active_idx',
            ),
        ]
