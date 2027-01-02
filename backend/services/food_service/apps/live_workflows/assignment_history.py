"""Private beneficiary pickup history derived from allocations and handovers."""
from django.db.models import Prefetch
from django.utils import timezone
from rest_framework.exceptions import NotFound

from mobile_api.eligibility import LOCAL
from mobile_api.workflow_common import record
from .models import FoodAllocation, FoodHandover


def pickup_window(allocation):
    lot = allocation.collection_lot
    listing = allocation.listing
    deadline = min(listing.expires_at, lot.expires_at) if lot else listing.expires_at
    start = max(allocation.created_at, allocation.food_need.ready_at) if allocation.food_need_id else None
    return start, deadline


def local_time(value):
    return value.astimezone(LOCAL).strftime('%d %b %Y %H:%M PKT') if value else 'Contact your NGO'


def assignment_message(allocation, ngo):
    start, deadline = pickup_window(allocation)
    return (
        f"Food assignment #{allocation.pk}: {allocation.quantity} {allocation.listing.unit}; "
        f"pickup: {ngo.address or ngo.full_name}; "
        f"from {local_time(start)}; until {local_time(deadline)}."
    )


def own_records(ctx, assignment_id=None):
    now = timezone.now()
    allocations = FoodAllocation.objects.filter(
        listing__ngo=ctx.ngo, beneficiary=ctx.user,
    ).select_related('listing', 'collection_lot', 'collection_lot__collection_request', 'food_need').prefetch_related(
        Prefetch('handovers', queryset=FoodHandover.objects.order_by('delivered_at', 'pk')),
    ).order_by('-created_at', '-pk')
    if assignment_id is not None:
        if not assignment_id.isascii() or not assignment_id.isdecimal() or len(assignment_id) > 18:
            raise NotFound('Assignment not found.')
        allocations = allocations.filter(pk=int(assignment_id))
        if not allocations.exists():
            raise NotFound('Assignment not found.')
    rows = []
    for allocation in allocations[:100]:
        listing = allocation.listing
        lot = allocation.collection_lot
        handovers = [h for h in allocation.handovers.all() if h.collection_lot_id == allocation.collection_lot_id]
        received = sum(h.quantity for h in handovers)
        start, deadline = pickup_window(allocation)
        if received >= allocation.quantity:
            status = 'Received'
        elif deadline <= now:
            status = 'Expired'
        elif (lot and lot.closed_at) or listing.status == 'cancelled':
            status = 'Cancelled'
        elif received:
            status = 'Partially received'
        else:
            status = 'Assigned'
        current = status in ('Assigned', 'Partially received')
        details = {
            'Reference': f'FA-{allocation.pk}',
            'Quantity': f'{allocation.quantity} {listing.unit}',
            'Received': f'{received} {listing.unit}',
            'Remaining': f'{max(0, allocation.quantity - received) if current else 0} {listing.unit}',
            'Status': status,
            'NGO': ctx.ngo.full_name,
            'Assigned': local_time(allocation.created_at),
            'Pickup point': ctx.ngo.address or 'Contact your NGO',
            'Pickup from': local_time(start),
            'Pickup by': local_time(deadline),
            'Instructions': 'Bring your Digital ID and assignment reference to your NGO.' if current else 'History only; no current pickup.',
            'Cost': 'Free food',
        }
        if handovers:
            details['Handover history'] = '; '.join(f'{h.quantity} {listing.unit} on {local_time(h.delivered_at)}' for h in handovers)
        row = record(allocation, listing.title, details)
        row['anchor'] = f'assignment-{allocation.pk}'
        rows.append(row)
    return rows
