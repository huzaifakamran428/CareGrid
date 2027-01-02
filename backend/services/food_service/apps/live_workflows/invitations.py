"""Restaurant invitations reuse CollectionRequest and its transactional stock rules."""
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from mobile_api.eligibility import LOCAL
from mobile_api.models import NgoAdministrator, RegistrationApplication
from mobile_api.workflow_common import audit, integer, notice, text
from .locations import areas_for_listing
from .models import CollectionRequest
from .stock import stock_snapshot


def recipient_for(listing):
    """Only the approved partner NGO inside its configured service area is eligible."""
    if not areas_for_listing(listing):
        return None
    if not RegistrationApplication.objects.filter(
        user=listing.restaurant, user__is_active=True, role="restaurant",
        status="approved", requested_ngo=listing.ngo,
    ).exists():
        return None
    return NgoAdministrator.objects.filter(
        ngo=listing.ngo, user__is_active=True, ngo__user__is_active=True,
    ).select_related("ngo", "user").first()


def invite(ctx, listing, data):
    # The existing stock workflow holds the listing row lock in this transaction.
    recipient = recipient_for(listing)
    if not recipient or str(data.get("ngo_id")) != str(recipient.ngo_id):
        raise ValidationError("Choose an eligible nearby NGO linked to this restaurant.")
    quantity = integer(data, "quantity")
    pickup = serializers.DateTimeField(default_timezone=LOCAL).run_validation(
        data.get("proposed_pickup_at", serializers.empty))
    note = text(data, "note", 500, False)
    existing = listing.collection_requests.filter(direction="invitation", ngo=recipient.ngo).first()
    if existing:
        if (existing.status == "requested" and existing.requested_quantity == quantity
                and existing.proposed_pickup_at == pickup and existing.note == note):
            return existing
        raise ValidationError("An invitation already exists for this offer and NGO.")
    if listing.suspension_reason:
        raise ValidationError("This listing is suspended. No new invitations are allowed.")
    if pickup <= timezone.now() or pickup >= listing.expires_at or (
            listing.pickup_from and pickup < listing.pickup_from):
        raise ValidationError("Choose a future pickup within the listing window.")
    if quantity > stock_snapshot(listing)["available"]:
        raise ValidationError("Requested portions exceed available stock.")
    request = CollectionRequest.objects.create(
        listing=listing, direction="invitation", requester=recipient.user,
        ngo=recipient.ngo, requested_quantity=quantity, proposed_pickup_at=pickup, note=note,
    )
    notice(recipient.user,
           f"Invitation #{request.pk}: {listing.title}; {quantity} {listing.unit}; "
           f"{pickup.astimezone(LOCAL):%d %b %Y %H:%M} PKT; {listing.pickup_address}",
           workflow_link=f"/account/?section=food#offer-{listing.pk}")
    audit(ctx, "food.invite", request)
    return request
