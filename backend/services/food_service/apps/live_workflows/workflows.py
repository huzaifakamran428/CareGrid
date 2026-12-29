from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api.workflow_common import *
from mobile_api.eligibility import cases, require_eligible, today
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
from .locations import pickup_coordinates

def listings(ctx):
    require(ctx,'restaurant','ngo','admin')
    qs=FoodListing.objects.select_related('restaurant')
    if ctx.role=='admin': return qs
    qs=qs.filter(ngo=ctx.ngo)
    return qs.filter(restaurant=ctx.user) if ctx.role=='restaurant' else qs

def load(ctx):
    if ctx.role=='beneficiary':
        assignments=FoodAllocation.objects.filter(listing__ngo=ctx.ngo,beneficiary=ctx.user).select_related('listing').order_by('-created_at')[:100]
        return page('My food assistance',[],[record(a,a.listing.title,{'Quantity':f'{a.quantity} {a.listing.unit}','Status':a.listing.status,'NGO':ctx.ngo.full_name,'Assigned':a.created_at}) for a in assignments],'Your NGO manages food allocations. Contact the NGO for pickup arrangements.')
    forms=[]
    if ctx.role=='restaurant':
        fields=[field('title','Food description'),field('quantity','Quantity','number'),field('unit','Unit (e.g. portions)'),field('pickup_address','Pickup address'),field('expires_at','Collection deadline (ISO date/time, UTC)','datetime')]
        forms=[form('create','List surplus food',fields)]
    rows=[]
    eligible=None
    for obj in listings(ctx).order_by('-created_at')[:100]:
        active=obj.expires_at>timezone.now()
        actions=[]
        if ctx.role=='restaurant' and obj.status=='available':
            actions=[form('cancel','Cancel listing'),form('edit','Update listing',[field('quantity','Quantity','number'),field('expires_at','Deadline (UTC)','datetime')])]
        if ctx.role=='ngo' and ctx.can_manage and obj.status=='available' and active:
            actions=[form('request','Request collection',[field('note','Pickup note',required=False)])]
        if ctx.role=='restaurant' and obj.status=='requested':
            actions=[form('approve','Approve collection'),form('reject','Reject request')] if active else [form('reject','Reject expired request')]
        if ctx.role=='ngo' and ctx.can_manage and obj.status=='approved' and active: actions=[form('collect','Confirm pickup')]
        if ctx.role=='ngo' and ctx.can_manage and obj.status=='collected':
            actions=[form('deliver','Confirm distribution')]
            if active:
                if eligible is None:
                    people = Beneficiary.objects.filter(ngo_reference=str(ctx.ngo.pk)).order_by("pk")
                    eligible = [c.person for c in cases(ctx.ngo, people).values() if c.eligible]
                actions.insert(0,form('allocate','Assign portions to beneficiary',[field('beneficiary','Beneficiary','select',options=choice_options(eligible,lambda b:b.full_name)),field('quantity','Quantity','number')]))
        rows.append(record(obj,obj.title,{'Quantity':f'{obj.quantity} {obj.unit}','Pickup':obj.pickup_address,'Deadline (UTC)':obj.expires_at,'Restaurant':obj.restaurant.get_full_name() or obj.restaurant.get_username(),'Assigned quantity':obj.allocations.aggregate(total=Sum('quantity'))['total'] or 0,'Status':('expired' if obj.status=='available' and not active else obj.status)},actions))
    return page('Food redistribution',forms,rows,'List surplus food and coordinate collection within your NGO.')

@transaction.atomic
def perform(ctx,action,pk,data,files):
    require(ctx,'restaurant','ngo',write=True)
    if action=='create':
        require(ctx,'restaurant',write=True)
        obj=FoodListing.objects.create(restaurant=ctx.user,ngo=ctx.ngo,title=text(data,'title',160),quantity=integer(data,'quantity'),unit=text(data,'unit',30),pickup_address=text(data,'pickup_address',300),expires_at=future(data,'expires_at'), **pickup_coordinates(data))
    else:
        if action == 'allocate' and ctx.role == 'ngo':
            ngo = Application.objects.select_for_update().get(pk=ctx.ngo.pk)
            if not ngo.full_access or ngo.membership_access_version != ctx.ngo.membership_access_version:
                raise ValidationError('Renew your NGO session.')
        obj=get(listings(ctx).select_related(None),pk,lock=True)
        active=obj.expires_at>timezone.now()
        if action in ('cancel','edit') and ctx.role=='restaurant' and obj.status=='available':
            if action=='cancel': obj.status='cancelled'
            else:
                obj.quantity = integer(data, 'quantity')
                obj.expires_at = future(data, 'expires_at')

                if (
                    'pickup_latitude' in data or
                    'pickup_longitude' in data
                ):
                    coordinates = pickup_coordinates(data)

                    obj.pickup_latitude = coordinates['pickup_latitude']
                    obj.pickup_longitude = coordinates['pickup_longitude']
        elif action=='request' and ctx.role=='ngo' and obj.status=='available' and active:
            CollectionRequest.objects.create(
                listing=obj,
                requester=ctx.user,
                ngo=ctx.ngo,
                requested_quantity=obj.quantity,
                note=text(data,'note',500,False),
            )
            obj.status='requested'; notice(obj.restaurant,f'Collection requested: {obj.title}')
        elif action in ('approve','reject') and ctx.role=='restaurant' and obj.status=='requested' and (action=='reject' or active):
            req = obj.collection_requests.select_for_update().get()
            obj.status = req.status = 'approved' if action == 'approve' else 'rejected'
            if action == 'approve':
                req.approved_quantity = req.requested_quantity
                req.approved_at = timezone.now()
                FoodStockEvent.objects.create(
                    collection_request=req,
                    actor=ctx.user,
                    kind=FoodStockEvent.Kind.RESERVED,
                    quantity=req.approved_quantity,
                )
            req.save(update_fields=['status', 'approved_quantity', 'approved_at'])
            notice(req.requester, f'{obj.title}: collection {obj.status}')
        elif action=='collect' and ctx.role=='ngo' and obj.status=='approved' and active:
            req = obj.collection_requests.select_for_update().get()
            obj.status = req.status = 'collected'
            req.collected_quantity = req.approved_quantity
            req.collected_at = timezone.now()
            req.save(update_fields=['status', 'collected_quantity', 'collected_at'])
            FoodStockEvent.objects.create(
                collection_request=req,
                actor=ctx.user,
                kind=FoodStockEvent.Kind.COLLECTED,
                quantity=req.collected_quantity,
            )
            FoodCollectionLot.objects.create(
                collection_request=req,
                quantity=req.collected_quantity,
                expires_at=obj.expires_at,
                received_at=req.collected_at,
            )
            notice(obj.restaurant, f'{obj.title}: collected')
        elif action=='allocate' and ctx.role=='ngo' and obj.status=='collected' and active:
            p=get(Beneficiary.objects.filter(ngo_reference=str(ctx.ngo.pk),account_status='active',card_status='active',issued_at__isnull=False,expires_at__gte=timezone.localdate(),user__is_active=True).exclude(digital_id__isnull=True).exclude(digital_id=''),data.get('beneficiary'),lock=True)
            require_eligible(p, ctx.ngo)
            qty=integer(data,'quantity')
            need = None
            if obj.unit.strip().lower() in UNITS:
                need = FoodNeed.objects.filter(ngo=ctx.ngo, day=today(), beneficiary=p).first()
                if need and (qty + day_totals(ctx.ngo).get(p.user_id, 0) > need.portions
                             or need.ready_at >= obj.expires_at):
                    raise ValidationError('Check the remaining daily request and pickup deadline.')
            if qty+(obj.allocations.aggregate(total=Sum('quantity'))['total'] or 0)>obj.quantity:
                raise ValidationError('Requested allocation exceeds available quantity.')
            try:
                lot = lot_for_listing(obj)
            except ModelValidationError as exc:
                raise ValidationError(exc.messages)

            allocation = FoodAllocation.objects.create(
                listing=obj,
                collection_lot=lot,
                food_need=need,
                beneficiary=p.user,
                quantity=qty,
                assigned_by=ctx.user,
            )
            audit(ctx,'food.allocate',allocation);notice(p.user,'Your NGO assigned food assistance: '+obj.title)
            return
        elif action=='deliver' and ctx.role=='ngo' and obj.status=='collected':
            req = obj.collection_requests.select_for_update().get()
            obj.status = req.status = 'distributed'
            req.save(update_fields=['status'])
            notice(obj.restaurant, f'{obj.title}: distributed')
        else: raise ValidationError('Invalid listing action or status.')
        obj.save()
    audit(ctx,'food.'+action,obj)
