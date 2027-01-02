from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api.workflow_common import *
from mobile_api.eligibility import LOCAL, cases, require_eligible, today
from mobile_api.models import FoodNeed
from .distribution import day_totals, UNITS, lot_for_listing
from .models import (
    FoodListing,
    CollectionRequest,
    FoodAllocation,
    FoodStockEvent,
    FoodCollectionLot,
)
from django.core.exceptions import ValidationError as ModelValidationError
from django.db.models import Sum
from .listing_lifecycle import EDITABLE_STATES, change, publish
from .invitations import recipient_for
from .assignment_history import own_records
from .manual_allocation import assign as assign_lot
from .stock import (
    STOCK_ACTIONS,
    stock_snapshot,
    execute_stock_action,
)

def listings(ctx):
    require(ctx,'restaurant','ngo','admin')
    qs=FoodListing.objects.select_related('restaurant')
    if ctx.role=='admin': return qs
    qs=qs.filter(ngo=ctx.ngo)
    return qs.filter(restaurant=ctx.user) if ctx.role=='restaurant' else qs

def listing_fields(obj=None, *, quantity_only=False):
    fields = [
        field('title', 'Food name'),
        field('food_type', 'Food type', required=obj is None or bool(obj.food_type)),
        field('description', 'Description', required=obj is None or bool(obj.description)),
        field('quantity', 'Portions', 'number'),
        field('unit', 'Unit (e.g. portions)'),
        field('pickup_address', 'Pickup address'),
        field('pickup_latitude', 'Pickup latitude (optional)', 'number', required=False),
        field('pickup_longitude', 'Pickup longitude (optional)', 'number', required=False),
        field('pickup_from', 'Pickup starts (PKT; optional)', 'datetime', required=False),
        field('expires_at', 'Collection deadline (PKT)', 'datetime'),
    ]
    if not obj:
        next(item for item in fields if item['name'] == 'unit')['value'] = 'portions'
    if obj:
        for item in fields:
            value = getattr(obj, item['name'])
            item['value'] = value.isoformat() if hasattr(value, 'isoformat') else str(value if value is not None else '')
            if quantity_only and item['name'] != 'quantity':
                item['kind'] = 'hidden'
        fields.append({'name': 'version', 'kind': 'hidden', 'value': str(obj.version), 'required': True})
    return fields


def booking_details(obj):
    """Expose decisions only inside the existing listing/tenant scope."""
    details = {}
    for req in obj.collection_requests.select_related('ngo').order_by('-created_at', '-pk'):
        pickup = (req.proposed_pickup_at or obj.pickup_from)
        when = pickup.astimezone(LOCAL).strftime('%d %b %Y %H:%M PKT') if pickup else 'Arrange with NGO'
        direction = "Outgoing restaurant invitation" if req.direction == "invitation" else "Incoming NGO request"
        details[f"{direction} #{req.pk}"] = (
            f'{req.ngo.full_name} | {req.requested_quantity} requested | {when} | '
            f'{req.status.title()} | {req.approved_quantity} approved'
            + (f' | Reason: {req.close_reason}' if req.close_reason else '')
        )
    return details


def load(ctx, assignment_id=None):
    if assignment_id is not None and ctx.role != 'beneficiary':
        raise NotFound('Assignment not found.')
    if ctx.role=='beneficiary':
        return page('My food assistance', [], own_records(ctx, assignment_id),
                    'Your private assignments and pickup history. Refresh for the latest status.')
    forms=[]
    if ctx.role=='restaurant':
        forms=[form('create','List surplus food',listing_fields())]
    rows=[]
    eligible=None
    qs = listings(ctx)
    if ctx.role == 'ngo':
        qs = qs.exclude(status='cancelled')
    for obj in qs.order_by('-created_at')[:100]:
        active=obj.expires_at>timezone.now()
        actions=[]
        totals = stock_snapshot(obj)

        pending = obj.collection_requests.filter(
            status='requested',
            ngo_id=obj.ngo_id,
        ).select_related('requester')

        approved = obj.collection_requests.filter(
            status='approved',
            ngo_id=obj.ngo_id,
        ).select_related('requester')

        pending_options = choice_options(
            pending.filter(direction="request"),
            lambda r: f'#{r.pk} - {r.ngo.full_name}: {r.requested_quantity} requested' +
                (f' at {r.proposed_pickup_at.astimezone(LOCAL):%d %b %H:%M} PKT' if r.proposed_pickup_at else ''),
        )

        invitation_options = choice_options(
            pending.filter(direction="invitation"),
            lambda r: f'#{r.pk} - {r.requested_quantity} invited',
        )

        approved_options = choice_options(
            approved,
            lambda r: f'#{r.pk} - {r.approved_quantity} reserved',
        )

        if ctx.role == 'restaurant' and obj.status in EDITABLE_STATES and not obj.withdrawal_reason:
            version = {'name': 'version', 'kind': 'hidden', 'value': str(obj.version), 'required': True}
            if active:
                quantity_only = bool(pending_options or invitation_options or approved_options or totals['collected'])
                actions.append(form('edit', 'Update quantity' if quantity_only else 'Update listing',
                                    listing_fields(obj, quantity_only=quantity_only)))
                if obj.suspension_reason:
                    actions.append(form('resume', 'Resume listing', [version]))
                else:
                    actions.append(form('suspend', 'Suspend listing', [
                        field('reason', 'Suspension reason'), version,
                    ]))
            if active and not pending_options and not invitation_options and not approved_options:
                actions.append(form('cancel', 'Withdraw listing', [
                    field('reason', 'Withdrawal reason'), version,
                ]))

        if (
            ctx.role == 'ngo'
            and ctx.can_manage
            and totals['available'] > 0
        ):
            actions.append(form('request', 'Request collection', [
                field('quantity', 'Requested portions', 'number'),
                field('proposed_pickup_at', 'Proposed pickup (PKT)', 'datetime',
                      required=False),
                field('note', 'Pickup note', required=False),
            ]))

        if ctx.role == 'restaurant' and active and totals['available'] > 0:
            recipient = recipient_for(obj)
            if recipient and not obj.collection_requests.filter(direction='invitation', ngo=recipient.ngo).exists():
                actions.append(form('invite', 'Invite nearby NGO', [
                    field('ngo_id', 'Eligible NGO', 'select', options=[{
                        'value': str(recipient.ngo_id), 'label': recipient.ngo.full_name,
                    }]),
                    field('quantity', 'Invited portions', 'number'),
                    field('proposed_pickup_at', 'Pickup time (PKT)', 'datetime'),
                    field('note', 'Pickup note', required=False),
                ]))

        if ctx.role == 'ngo' and ctx.can_manage and invitation_options:
            if active and totals['available'] > 0:
                actions.append(form('accept_invitation', 'Accept invitation', [
                    field('request_id', 'Invitation', 'select', options=invitation_options),
                ]))
            actions.append(form('decline_invitation', 'Decline invitation', [
                field('request_id', 'Invitation', 'select', options=invitation_options),
                field('reason', 'Decline reason'),
            ]))

        if ctx.role == 'restaurant' and pending_options:
            if active and totals['available'] > 0:
                actions.append(form('approve', 'Approve collection', [
                    field('request_id', 'Request', 'select',
                          options=pending_options),
                    field('approved_quantity', 'Approved portions', 'number'),
                ]))

            actions.append(form('reject', 'Reject request', [
                field('request_id', 'Request', 'select',
                      options=pending_options),
                field('reason', 'Rejection reason'),
            ]))

        if ctx.role == 'ngo' and ctx.can_manage and approved_options and active and (not obj.pickup_from or timezone.now() >= obj.pickup_from):
            actions.append(form('collect', 'Confirm pickup', [
                field('request_id', 'Booking', 'select',
                      options=approved_options),
                field('collected_quantity', 'Actually collected', 'number'),
                field('reason', 'Reason for partial pickup', required=False),
            ]))

        booking_options = pending_options + invitation_options + (approved_options if active else [])

        if (
            ctx.role in ('ngo', 'restaurant')
            and ctx.can_manage
            and booking_options
        ):
            actions.append(form('cancel_request', 'Cancel booking', [
                field('request_id', 'Booking', 'select',
                      options=booking_options),
                field('reason', 'Cancellation reason'),
            ]))

        if (
            ctx.role in ('ngo', 'restaurant')
            and ctx.can_manage
            and approved_options
            and not active
        ):
            actions.append(form('missed', 'Close missed booking', [
                field('request_id', 'Booking', 'select',
                      options=approved_options),
                field('reason', 'Missed pickup reason'),
            ]))

        if ctx.role=='ngo' and ctx.can_manage:
            if obj.status=='collected' and obj.collection_requests.filter(status='collected').count()==1:
                actions.append(form('deliver','Confirm distribution'))
            lots = FoodCollectionLot.objects.filter(collection_request__listing=obj,
                collection_request__status='collected', closed_at__isnull=True, expires_at__gt=timezone.now())
            if active and lots.exists():
                if eligible is None:
                    people = Beneficiary.objects.filter(ngo_reference=str(ctx.ngo.pk)).order_by("pk")
                    eligible = [c.person for c in cases(ctx.ngo, people).values() if c.eligible]
                actions.insert(0,form('allocate','Assign collected portions',[
                    field('lot_id','Collection lot','select',options=choice_options(lots,lambda lot:f'#{lot.pk} - {lot.quantity} portions')),
                    field('beneficiary','Beneficiary','select',options=choice_options(eligible,lambda b:b.full_name)),
                    field('quantity','Quantity','number')]))
        rows.append(record(obj,obj.title,{'Quantity':f'{obj.quantity} {obj.unit}',
            'Food type':obj.food_type, 'Description':obj.description, 'Pickup starts (PKT)':obj.pickup_from.astimezone(LOCAL).strftime('%d %b %Y %H:%M') if obj.pickup_from else 'Immediately',
            'Withdrawal reason':obj.withdrawal_reason,
            'Suspension reason':obj.suspension_reason,
            'Offered portions':totals['offered'],
            'Pending requests':totals['pending'],
            'Reserved portions':totals['reserved'],
            'Missed pickups awaiting closure':len(approved_options) if not active else 0,
            'Collected portions':totals['collected'],
            'Available portions':totals['available'],'Pickup':obj.pickup_address,'Deadline (PKT)':obj.expires_at.astimezone(LOCAL).strftime('%d %b %Y %H:%M'),'Restaurant':obj.restaurant.get_full_name() or obj.restaurant.get_username(),'Assigned quantity':obj.allocations.aggregate(total=Sum('quantity'))['total'] or 0,
            **(booking_details(obj) if ctx.role in ('restaurant', 'ngo', 'admin') else {}),'Status':(
                'withdrawn' if obj.withdrawal_reason else
                'expired' if (obj.status in ('available','approved') or obj.suspension_reason) and not active and obj.status not in ('cancelled','distributed') else
                'suspended' if obj.suspension_reason and obj.status in EDITABLE_STATES and active else
                obj.status
            )},actions))
    return page('Food redistribution',forms,rows,'List surplus food and coordinate collection within your NGO.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'restaurant','ngo',write=True)
    if action=='create':
        return publish(ctx, data)
    else:
        if action == 'allocate' and ctx.role == 'ngo':
            ngo = Application.objects.select_for_update().get(pk=ctx.ngo.pk)
            if not ngo.full_access or ngo.membership_access_version != ctx.ngo.membership_access_version:
                raise ValidationError('Renew your NGO session.')
        obj=get(listings(ctx).select_related(None),pk,lock=True)
        active=obj.expires_at>timezone.now()
        if action in ('cancel', 'edit', 'suspend', 'resume'):
            return change(ctx, obj, action, data)
        elif action in STOCK_ACTIONS:
            return execute_stock_action(ctx, action, obj, data)
        elif action=='allocate' and ctx.role=='ngo':
            lot_id = data.get('lot_id')
            if not lot_id:
                lots = list(FoodCollectionLot.objects.filter(collection_request__listing=obj,
                    collection_request__status='collected').values_list('pk',flat=True)[:2])
                if len(lots) != 1:
                    raise ValidationError('Select the collection lot.')
                lot_id = lots[0]
            return assign_lot(ctx, obj.pk, lot_id, data.get('beneficiary'), integer(data,'quantity'))
        elif action=='deliver' and ctx.role=='ngo' and obj.status=='collected':
            requests = obj.collection_requests.filter(status='collected')
            if requests.count() != 1:
                raise ValidationError(
                    'Use individual lot distribution for multiple collections.'
                )
            req = requests.select_for_update().get()
            obj.status = req.status = 'distributed'
            req.save(update_fields=['status'])
            notice(obj.restaurant, f'{obj.title}: distributed')
        else: raise ValidationError('Invalid listing action or status.')
        obj.save()
    audit(ctx,'food.'+action,obj)
