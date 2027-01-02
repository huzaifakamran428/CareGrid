"""Authorized manual allocation for one concrete collection lot."""
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api.models import Beneficiary, FoodNeed, RegistrationApplication, NgoAdministrator
from mobile_api.eligibility import require_eligible, today, LOCAL
from mobile_api.workflow_common import require, audit, notice
from .models import FoodAllocation, FoodCollectionLot, FoodListing, FoodHandover
from .planner_inputs import assigned_today, UNITS
from .assignment_history import assignment_message

@transaction.atomic
def assign(ctx, listing_id, lot_id, person_id, quantity):
    require(ctx,"ngo",write=True)
    ngo=RegistrationApplication.objects.select_for_update().get(pk=ctx.ngo.pk)
    if not ngo.full_access or ngo.membership_access_version != ctx.ngo.membership_access_version or not NgoAdministrator.objects.filter(ngo=ngo,user=ctx.user).exists():
        raise ValidationError("Active NGO administrator required.")
    try:
        listing=FoodListing.objects.select_for_update().get(pk=listing_id,ngo=ngo)
        lot=FoodCollectionLot.objects.select_for_update(of=("self",)).select_related("collection_request").get(pk=lot_id,collection_request__listing=listing,collection_request__ngo=ngo,collection_request__status="collected")
        need=FoodNeed.objects.select_for_update().get(ngo=ngo,day=today(),beneficiary_id=person_id)
        person=Beneficiary.objects.select_for_update().get(pk=person_id,ngo_reference=str(ngo.pk))
    except (FoodListing.DoesNotExist,FoodCollectionLot.DoesNotExist,FoodNeed.DoesNotExist,Beneficiary.DoesNotExist,ValueError,TypeError):
        raise ValidationError("Choose a valid lot and daily need.")
    require_eligible(person,ngo)
    deadline=min(listing.expires_at,lot.expires_at)
    if (listing.status in ("cancelled","distributed","expired") or lot.closed_at or deadline<=timezone.now()
        or need.ready_at>=deadline or timezone.localdate(need.ready_at,timezone=LOCAL)!=today() or listing.unit.strip().lower() not in UNITS
        or lot.quantity!=lot.collection_request.collected_quantity or not (lot.received_at or lot.legacy_imported)):
        raise ValidationError("Lot or pickup no longer eligible.")
    if FoodAllocation.objects.filter(listing=listing,collection_lot__isnull=True).exists():
        raise ValidationError("Reconcile historical assignments first.")
    used=lot.allocations.aggregate(n=Sum("quantity"))["n"] or 0
    shelter=lot.handovers.filter(shelter__isnull=False).aggregate(n=Sum("quantity"))["n"] or 0
    remaining=lot.quantity-used-shelter-lot.closed_unused_quantity
    demand=need.portions-assigned_today(ngo).get(person.user_id,0)
    if type(quantity) is not int or not 0<quantity<=min(remaining,demand):
        raise ValidationError("Quantity exceeds available stock or outstanding need.")
    allocation=FoodAllocation.objects.create(listing=listing,collection_lot=lot,food_need=need,beneficiary=person.user,quantity=quantity,assigned_by=ctx.user)
    audit(ctx,"food.allocate",allocation)
    notice(person.user, assignment_message(allocation, ngo),
           workflow_link=f"/workflows/?module=food#assignment-{allocation.pk}")
    return allocation
