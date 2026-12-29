"""Tenant scoped reconciliation; no personal identity or eligibility evidence."""
from django.db.models import Sum
from django.utils import timezone
from mobile_api.workflow_common import require
from .models import FoodCollectionLot, FoodAllocation

def report(ctx, *, restaurant_id=None, date_from=None, date_to=None, status=None):
    require(ctx,"ngo","restaurant","admin")
    if ctx.role=="ngo": require(ctx,"ngo",write=True)
    qs=FoodCollectionLot.objects.select_related("collection_request__listing")
    if ctx.role!="admin":
        qs=qs.filter(collection_request__ngo=ctx.ngo,collection_request__listing__ngo=ctx.ngo)
    if ctx.role=="restaurant": qs=qs.filter(collection_request__listing__restaurant=ctx.user)
    if restaurant_id is not None: qs=qs.filter(collection_request__listing__restaurant_id=restaurant_id)
    if date_from is not None: qs=qs.filter(collection_request__listing__created_at__date__gte=date_from)
    if date_to is not None: qs=qs.filter(collection_request__listing__created_at__date__lte=date_to)
    if status is not None: qs=qs.filter(collection_request__status=status)
    rows=[]
    for lot in qs.order_by("pk"):
        req=lot.collection_request; listing=req.listing
        issues=[]
        allocations=list(lot.allocations.all())
        assigned=sum(a.quantity for a in allocations)
        delivered=0
        for a in allocations:
            qty=lot.handovers.filter(allocation=a).aggregate(n=Sum("quantity"))["n"] or 0
            delivered+=qty
            if qty>a.quantity or a.listing_id!=listing.pk: issues.append("allocation mismatch")
        shelter=lot.handovers.filter(shelter__isnull=False).aggregate(n=Sum("quantity"))["n"] or 0
        if lot.handovers.filter(allocation__isnull=False).exclude(allocation__collection_lot=lot).exists(): issues.append("foreign allocation handover")
        if FoodAllocation.objects.filter(listing=listing,collection_lot__isnull=True).exists(): issues.append("unlinked historical assignment")
        open_assigned=assigned-delivered
        remaining=lot.quantity-assigned-shelter-lot.closed_unused_quantity
        if min(open_assigned,remaining)<0 or req.collected_quantity!=lot.quantity: issues.append("quantity mismatch")
        if lot.closed_at and remaining: issues.append("closed lot has unreconciled remainder")
        if min(lot.expires_at,listing.expires_at)<=timezone.now() and remaining>0: issues.append("expired stock requires closure")
        rows.append(dict(lot_id=lot.pk,listing_id=listing.pk,request_id=req.pk,ngo_id=str(req.ngo_id),
            restaurant_id=listing.restaurant_id,status=req.status,unit=listing.unit,collected=lot.quantity,
            delivered=delivered+shelter,assigned_undelivered=open_assigned,available=remaining,
            closed_unused=lot.closed_unused_quantity,consistent=not issues,issues=issues))
    keys=("collected","delivered","assigned_undelivered","available","closed_unused")
    totals={}
    for row in rows:
        unit=row["unit"].strip().lower()
        unit="portions" if unit in ("portion","portions") else unit
        group=totals.setdefault(unit,{key:0 for key in keys})
        for key in keys: group[key]+=row[key]
    return dict(rows=rows,totals_by_unit=totals,mismatches=sum(not r["consistent"] for r in rows))
