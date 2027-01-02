"""Transactional food reservation and pickup operations."""

from uuid import UUID

from mobile_api.eligibility import LOCAL
from rest_framework import serializers
from django.db import connection
from django.utils import timezone

from rest_framework.exceptions import ValidationError

from mobile_api.workflow_common import (
    require,
    integer,
    text,
    audit,
    notice,
)

from .models import (
    CollectionRequest,
    FoodCollectionLot,
    FoodStockEvent,
)


CLOSED_LISTINGS = {
    "cancelled",
    "distributed",
    "expired",
}


STOCK_ACTIONS = {
    "request",
    "approve",
    "reject",
    "collect",
    "cancel_request",
    "missed",
    "invite",
    "accept_invitation",
    "decline_invitation",
}


def stock_snapshot(listing):
    requests = list(
        listing.collection_requests.values(
            "status",
            "requested_quantity",
            "approved_quantity",
            "collected_quantity",
        )
    )

    pending = sum(
        row["requested_quantity"]
        for row in requests
        if row["status"] == "requested"
    )

    reserved = sum(
        row["approved_quantity"] - row["collected_quantity"]
        for row in requests
        if row["status"] == "approved"
    )

    collected = sum(
        row["collected_quantity"]
        for row in requests
    )

    # Preserve compatibility with older directly collected listings.
    if not requests and listing.status in ("collected", "distributed"):
        collected = listing.quantity

    remaining = listing.quantity - reserved - collected

    if remaining < 0:
        raise ValidationError("Inconsistent listing stock.")

    expired = listing.expires_at <= timezone.now()

    available = (
        0
        if expired or listing.withdrawal_reason or listing.suspension_reason or listing.status in CLOSED_LISTINGS
        else remaining
    )

    return {
        "offered": listing.quantity,
        "pending": pending,
        "reserved": reserved,
        "collected": collected,
        "available": available,
        "expired": expired,
    }


def sync_listing_status(listing):
    if listing.withdrawal_reason or listing.status in CLOSED_LISTINGS:
        return

    totals = stock_snapshot(listing)

    # Keep the underlying stock state independent of the temporary pause.
    if totals["expired"]:
        listing.status = "expired"
    elif totals["offered"] > totals["reserved"] + totals["collected"]:
        listing.status = "available"
    elif totals["reserved"] > 0:
        listing.status = "approved"
    elif totals["collected"] > 0:
        listing.status = "collected"
    else:
        listing.status = "available"

    listing.save(update_fields=["status"])


def request_for_action(listing, data, statuses, *, direction=None):
    qs = listing.collection_requests.select_for_update().filter(
        ngo_id=listing.ngo_id
    )

    if direction:
        qs = qs.filter(direction=direction)

    request_id = data.get("request_id")

    if request_id not in (None, ""):
        try:
            return qs.get(pk=request_id)
        except (CollectionRequest.DoesNotExist, ValueError, TypeError):
            raise ValidationError("Collection request not found.")

    matches = list(qs.filter(status__in=statuses)[:2])

    if len(matches) != 1:
        raise ValidationError("Select a specific collection request.")

    return matches[0]


def retry_key(data):
    value = data.get("request_key")

    if value in (None, ""):
        return None

    try:
        return UUID(str(value))
    except (ValueError, TypeError, AttributeError):
        raise ValidationError("Invalid request key.")


def quantity_from(data, name, default):
    if data.get(name) in (None, ""):
        return default

    return integer(data, name)


def event(request, actor, kind, quantity):
    if quantity > 0:
        return FoodStockEvent.objects.create(
            collection_request=request,
            actor=actor,
            kind=kind,
            quantity=quantity,
        )


def notify_participants(listing, request, message):
    notice(listing.restaurant, message, workflow_link=f"/workflows/?module=food#offer-{listing.pk}")

    if request.requester_id != listing.restaurant_id:
        notice(request.requester, message, workflow_link=f"/account/?section=food#offer-{listing.pk}")


def execute_stock_action(ctx, action, listing, data):
    """The caller must hold the listing lock inside an atomic transaction."""

    if not connection.in_atomic_block:
        raise RuntimeError("Stock changes require an atomic transaction.")

    if action not in STOCK_ACTIONS:
        raise ValidationError("Unknown stock operation.")

    if listing.ngo_id != ctx.ngo.pk:
        raise ValidationError("Listing belongs to another NGO.")

    now = timezone.now()

    if action == "request":
        require(ctx, "ngo", write=True)

        key = retry_key(data)

        existing = None

        if key is not None:
            existing = listing.collection_requests.filter(
                request_key=key, direction="request"
            ).first()

            if existing:
                if existing.requester_id != ctx.user.pk:
                    raise ValidationError("Request key already used.")

                quantity = quantity_from(
                    data,
                    "quantity",
                    existing.requested_quantity,
                )

                pickup = data.get("proposed_pickup_at")

                if (
                    quantity != existing.requested_quantity
                    or text(data, "note", 500, False) != existing.note
                ):
                    raise ValidationError("Retry payload does not match.")

                if pickup not in (None, ""):

                    parsed = serializers.DateTimeField(default_timezone=LOCAL).run_validation(pickup)

                    if parsed != existing.proposed_pickup_at:
                        raise ValidationError("Retry pickup time differs.")
                elif existing.proposed_pickup_at is not None:
                    raise ValidationError("Retry pickup time differs.")

                return existing

        totals = stock_snapshot(listing)

        quantity = quantity_from(
            data,
            "quantity",
            totals["available"],
        )

        note = text(data, "note", 500, False)

        pickup_at = None

        if data.get("proposed_pickup_at") not in (None, ""):
            pickup_at = serializers.DateTimeField(default_timezone=LOCAL).run_validation(data["proposed_pickup_at"])
            if pickup_at <= now:
                raise ValidationError("Choose a future pickup time.")

            if listing.pickup_from and pickup_at < listing.pickup_from:
                raise ValidationError("Pickup must not precede the collection window.")
            if pickup_at >= listing.expires_at:
                raise ValidationError("Pickup must precede the deadline.")

        # Compatibility for older clients without an explicit retry key.
        if key is None:
            existing = listing.collection_requests.filter(
                requester=ctx.user,
                direction="request",
                status="requested",
                requested_quantity=quantity,
                note=note,
                proposed_pickup_at=pickup_at,
            ).first()

            if existing:
                return existing

        if listing.suspension_reason:
            raise ValidationError("This listing is suspended. No new requests are allowed.")

        if quantity <= 0 or quantity > totals["available"]:
            raise ValidationError("Requested quantity exceeds available stock.")

        request = CollectionRequest.objects.create(
            listing=listing,
            requester=ctx.user,
            ngo=ctx.ngo,
            requested_quantity=quantity,
            request_key=key,
            proposed_pickup_at=pickup_at,
            note=note,
        )

        notice(listing.restaurant, f"Collection requested: {listing.title}",
               workflow_link=f"/workflows/?module=food#offer-{listing.pk}")
        audit(ctx, "food.request", request)

        return request

    if action == "invite":
        require(ctx, "restaurant", write=True)
        from .invitations import invite
        return invite(ctx, listing, data)

    if action in ("approve", "reject", "accept_invitation", "decline_invitation"):
        invitation = action in ("accept_invitation", "decline_invitation")
        approving = action in ("approve", "accept_invitation")
        require(ctx, "ngo" if invitation else "restaurant", write=True)

        if not invitation and listing.restaurant_id != ctx.user.pk:
            raise ValidationError("Restaurant does not own the listing.")

        request = request_for_action(
            listing,
            data,
            ("requested",), direction="invitation" if invitation else "request",
        )
        if invitation and request.requester_id != ctx.user.pk:
            raise ValidationError("Invitation belongs to another recipient.")

        target = "approved" if approving else "rejected"

        if request.status == target:
            if approving:
                quantity = quantity_from(
                    data, "approved_quantity", request.approved_quantity
                )
                if quantity != request.approved_quantity:
                    raise ValidationError("Approval retry quantity differs.")
            if not approving and text(data, "reason", 500) != request.close_reason:
                raise ValidationError("Rejection retry reason differs.")
            return request

        if request.status != "requested":
            raise ValidationError("Request is no longer pending.")

        if approving:
            if listing.suspension_reason:
                raise ValidationError("This listing is suspended. No new approvals are allowed.")
            if request.proposed_pickup_at and request.proposed_pickup_at <= now:
                raise ValidationError("Proposed pickup time has passed.")
            totals = stock_snapshot(listing)

            quantity = quantity_from(
                data,
                "approved_quantity",
                request.requested_quantity,
            )

            if quantity > request.requested_quantity:
                raise ValidationError("Approval exceeds requested quantity.")

            if quantity > totals["available"]:
                raise ValidationError("Insufficient available stock.")

            request.status = "approved"
            request.approved_quantity = quantity
            request.approved_at = now

            request.save(
                update_fields=[
                    "status",
                    "approved_quantity",
                    "approved_at",
                ]
            )

            event(
                request,
                ctx.user,
                FoodStockEvent.Kind.RESERVED,
                quantity,
            )

        else:
            request.status = "rejected"
            request.close_reason = text(data, "reason", 500)
            request.closed_by = ctx.user
            request.closed_at = now

            request.save(
                update_fields=[
                    "status",
                    "close_reason",
                    "closed_by",
                    "closed_at",
                ]
            )

        sync_listing_status(listing)

        notify_participants(
            listing,
            request,
            (f"{listing.title}: collection {request.status}; booking #{request.pk}. "
             + (f"{request.approved_quantity} {listing.unit} reserved." if approving
                else f"Reason: {request.close_reason}")),
        )

        audit(ctx, "food." + action, request)

        return request

    if action == "collect":
        require(ctx, "ngo", write=True)

        request = request_for_action(
            listing,
            data,
            ("approved",),
        )

        if request.status != "approved":
            raise ValidationError("Booking is not awaiting collection.")

        if (
            listing.expires_at <= now
            or (listing.pickup_from and now < listing.pickup_from)
            or listing.status in CLOSED_LISTINGS
        ):
            raise ValidationError("Collection is no longer available.")

        actual = quantity_from(
            data,
            "collected_quantity",
            request.approved_quantity,
        )

        if actual > request.approved_quantity:
            raise ValidationError("Pickup exceeds approved quantity.")

        released = request.approved_quantity - actual

        reason = text(
            data,
            "reason",
            500,
            required=(released > 0),
        )

        request.status = "collected"
        request.collected_quantity = actual
        request.collected_at = now
        request.discrepancy_reason = reason

        request.save(
            update_fields=[
                "status",
                "collected_quantity",
                "collected_at",
                "discrepancy_reason",
            ]
        )

        event(
            request,
            ctx.user,
            FoodStockEvent.Kind.COLLECTED,
            actual,
        )

        event(
            request,
            ctx.user,
            FoodStockEvent.Kind.RELEASED,
            released,
        )

        FoodCollectionLot.objects.create(
            collection_request=request,
            quantity=actual,
            expires_at=listing.expires_at,
            received_at=now,
        )

        sync_listing_status(listing)

        notify_participants(
            listing,
            request,
            f"{listing.title}: {actual} collected, {released} released.",
        )

        audit(ctx, "food.collect", request)

        return request

    if action in ("cancel_request", "missed"):
        require(ctx, "ngo", "restaurant", write=True)

        request = request_for_action(
            listing,
            data,
            ("requested", "approved"),
        )

        target = "missed" if action == "missed" else "cancelled"

        if request.status == target:
            return request

        if request.status not in ("requested", "approved"):
            raise ValidationError("Booking has already been closed.")

        if action == "cancel_request" and request.status == "approved" and now >= listing.expires_at:
            raise ValidationError("The deadline passed. Close this booking as missed.")

        if action == "missed":
            if request.status != "approved":
                raise ValidationError("Only approved bookings can be missed.")

            if now < listing.expires_at:
                raise ValidationError("Collection deadline has not passed.")

        released = (
            request.approved_quantity - request.collected_quantity
            if request.status == "approved"
            else 0
        )

        request.status = target
        request.close_reason = text(data, "reason", 500)
        request.closed_at = now
        request.closed_by = ctx.user

        request.save(
            update_fields=[
                "status",
                "close_reason",
                "closed_at",
                "closed_by",
            ]
        )

        event(
            request,
            ctx.user,
            FoodStockEvent.Kind.RELEASED,
            released,
        )

        sync_listing_status(listing)

        notify_participants(
            listing,
            request,
            f"{listing.title}: {target}; {released} released.",
        )

        audit(ctx, "food." + action, request)

        return request

    raise ValidationError("Invalid stock action.")
