"""Publish, manage and withdraw listings without rewriting collection history."""
from datetime import timezone as dt_zone

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from mobile_api.eligibility import LOCAL
from mobile_api.workflow_common import audit, integer, notice, require, text
from .listing_rules import quantity_error, submission_digest, withdrawal_error
from .locations import pickup_coordinates
from .models import FoodListing
from .stock import retry_key, stock_snapshot, sync_listing_status


EDITABLE_STATES = ('available', 'approved', 'collected')
DETAIL_FIELDS = ('title', 'food_type', 'description', 'unit', 'pickup_address',
                 'pickup_from', 'expires_at', 'pickup_latitude', 'pickup_longitude')


def listing_values(data, existing=None):
    """Normalize first so a retry compares the same values even after an edit."""
    datetime_field = serializers.DateTimeField(default_timezone=LOCAL)
    return {
        'title': text(data, 'title', 160),
        'food_type': text(data, 'food_type', 60, required=not (existing and not existing.food_type)),
        'description': text(data, 'description', 500, required=not (existing and not existing.description)),
        'quantity': integer(data, 'quantity'),
        'unit': text(data, 'unit', 30),
        'pickup_address': text(data, 'pickup_address', 300),
        'pickup_from': (datetime_field.run_validation(data['pickup_from'])
                        if data.get('pickup_from') else None),
        'expires_at': datetime_field.run_validation(data.get('expires_at', serializers.empty)),
        **pickup_coordinates(data),
    }


def validate_window(values):
    if values['expires_at'] <= timezone.now():
        raise ValidationError('Collection deadline must be in the future.')
    if values['pickup_from'] and values['pickup_from'] >= values['expires_at']:
        raise ValidationError('Pickup start must precede the deadline.')


def publish(ctx, data):
    require(ctx, 'restaurant', write=True)
    key = retry_key(data)
    if key is None:
        raise ValidationError('A submission key is required. Refresh or update the app.')
    values = listing_values(data)
    digest = submission_digest({k: v.astimezone(dt_zone.utc) if k in ("pickup_from", "expires_at") and v else v
                                for k, v in values.items()})

    # Serialize submissions by the restaurant; unique constraint is a second guard.
    get_user_model().objects.select_for_update().get(pk=ctx.user.pk)
    existing = FoodListing.objects.filter(restaurant=ctx.user, submission_key=key).first()
    if existing is not None:
        if existing.ngo_id != ctx.ngo.pk or existing.submission_digest != digest:
            raise ValidationError('Submission key already used with different details.')
        return existing

    validate_window(values)
    obj = FoodListing.objects.create(restaurant=ctx.user, ngo=ctx.ngo,
                                     submission_key=key, submission_digest=digest, **values)
    from services.notification_service.apps.live_workflows.delivery import enqueue
    enqueue(obj)
    audit(ctx, 'food.create', obj)
    return obj


def notify_affected(obj, message):
    """One notice per affected requester's account, not one per booking."""
    from mobile_api.models import NgoAdministrator
    recipients = set(obj.collection_requests.values_list('requester_id', flat=True))
    recipients.update(NgoAdministrator.objects.filter(ngo_id=obj.ngo_id)
                      .values_list('user_id', flat=True))
    for recipient in get_user_model().objects.filter(pk__in=recipients, is_active=True):
        notice(recipient, message)


def change(ctx, obj, action, data):
    """Caller holds listing lock in transaction.atomic; lock serializes stock actions."""
    require(ctx, 'restaurant', write=True)
    if action == 'cancel' and (obj.status == 'cancelled' or obj.withdrawal_reason):
        return obj
    if obj.status not in EDITABLE_STATES or obj.withdrawal_reason:
        raise ValidationError('This listing is closed.')
    if integer(data, 'version', maximum=2147483647) != obj.version:
        raise ValidationError('Listing changed. Refresh before trying again.')

    if action in ('suspend', 'resume'):
        if obj.expires_at <= timezone.now():
            raise ValidationError('Expired listings cannot be suspended or resumed.')
        if action == 'suspend':
            if obj.suspension_reason:
                raise ValidationError('This listing is already suspended.')
            obj.suspension_reason = text(data, 'reason', 500)
            message = (f'{obj.title}: listing suspended. Approved pickups remain valid; '
                       f'new requests and approvals are paused. Reason: {obj.suspension_reason}')
        else:
            if not obj.suspension_reason:
                raise ValidationError('This listing is not suspended.')
            obj.suspension_reason = ''
            message = f'{obj.title}: listing resumed; remaining stock is available for collection.'
        obj.version += 1
        obj.save(update_fields=['suspension_reason', 'version'])
        notify_affected(obj, message)
        audit(ctx, 'food.' + action, obj)
        return obj

    totals = stock_snapshot(obj)
    open_bookings = obj.collection_requests.filter(status__in=('requested', 'approved')).exists()
    if action == 'cancel':
        error = withdrawal_error(open_bookings)
        if error:
            raise ValidationError(error)
        obj.withdrawal_reason = text(data, 'reason', 500)
        obj.suspension_reason = ''
        # Keep already-collected lots available for distribution. The withdrawal
        # reason closes remaining offer stock; historical collected lots stay valid.
        obj.status = 'collected' if totals['collected'] else 'cancelled'
        message = f'{obj.title}: listing withdrawn. {obj.withdrawal_reason}'
    elif action == 'edit':
        if obj.expires_at <= timezone.now():
            raise ValidationError('Expired listings cannot be edited.')
        values = listing_values(data, existing=obj)
        validate_window(values)
        error = quantity_error(values['quantity'], totals['reserved'], totals['collected'])
        if error:
            raise ValidationError(error)
        # Pickup/food details are part of the commitment. Never rewrite a booking
        # or a collection lot's meaning; only adjust the uncommitted balance.
        if open_bookings or totals['collected']:
            if any(values[name] != getattr(obj, name) for name in DETAIL_FIELDS):
                raise ValidationError('Only quantity may change while bookings or collections depend on these details.')
        for name, value in values.items():
            setattr(obj, name, value)
        message = f'{obj.title}: listing updated; offered quantity {obj.quantity} {obj.unit}.'
    else:
        raise ValidationError('Invalid listing management action.')

    obj.version += 1
    obj.save()
    if action == 'edit':
        sync_listing_status(obj)
    notify_affected(obj, message)
    audit(ctx, 'food.' + action, obj)
    return obj
