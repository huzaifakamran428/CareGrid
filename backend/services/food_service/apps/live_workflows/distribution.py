"""Build an NGO's preview from current stock and today's recorded pickup needs."""
from datetime import datetime, time, timedelta

from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.db.models.functions import Lower, Trim
from django.utils import timezone

from mobile_api.eligibility import LOCAL, cases, today, version
from mobile_api.models import Beneficiary, FoodNeed
from mobile_api.workflow_common import audit, notice

from .models import FoodAllocation, FoodListing, FoodCollectionLot
from .optimizer import plan

UNITS = ("portion", "portions")


def lot_for_listing(listing):
    lots = list(
        FoodCollectionLot.objects.filter(
            collection_request__listing=listing
        ).order_by('pk')[:2]
    )

    if len(lots) > 1:
        raise ValidationError(
            'Select a specific collection lot before allocating.'
        )

    return lots[0] if lots else None


def day_totals(ngo):
    start = datetime.combine(today(), time.min, LOCAL)
    return dict(FoodAllocation.objects.filter(
        listing__ngo=ngo, created_at__gte=start, created_at__lt=start + timedelta(days=1)
    ).annotate(unit_name=Lower(Trim("listing__unit"))).filter(unit_name__in=UNITS)
        .values("beneficiary_id").annotate(qty=Sum("quantity")).values_list("beneficiary_id", "qty"))


def preview(ngo, *, lock=False):
    now = timezone.now()
    stock = FoodListing.objects.filter(ngo=ngo, status="collected", expires_at__gt=now).annotate(
        unit_name=Lower(Trim("unit"))).filter(unit_name__in=UNITS).order_by("pk")
    needs = FoodNeed.objects.filter(ngo=ngo, day=today()).order_by("beneficiary_id")
    if lock:
        stock, needs = stock.select_for_update(), needs.select_for_update()
    listings = {s.pk: s for s in stock}
    used = dict(FoodAllocation.objects.filter(listing_id__in=listings.keys()).values("listing_id")
                .annotate(qty=Sum("quantity")).values_list("listing_id", "qty"))
    batches = [(s.pk, s.quantity - used.get(s.pk, 0), s.expires_at) for s in listings.values()
               if s.quantity > used.get(s.pk, 0)]
    needs = list(needs)
    people = Beneficiary.objects.filter(ngo_reference=str(ngo.pk),
        pk__in=[r.beneficiary_id for r in needs]).order_by("pk")
    checks = cases(ngo, people.select_for_update() if lock else people)
    totals = day_totals(ngo)
    demands, excluded, revisions = [], [], []
    for request in needs:
        case = checks.get(request.beneficiary_id)
        if not case or not case.eligible:
            excluded.append(request.beneficiary_id)
            continue
        prior = totals.get(case.person.user_id, 0)
        if request.portions > prior:
            demands.append((case.person.pk, request.portions - prior, request.ready_at, bool(prior)))
            revisions.append((case.latest.pk, request.updated_at))
    if len(demands) > 150 or len(batches) > 60:
        raise ValidationError("This demo supports 150 open requests and 60 available lots per plan. "
                              "No records were omitted. Use individual allocations.")
    matches = plan(batches, demands)
    rows = [(listings[b], checks[p].person, qty) for (b, p), qty in matches.items()]
    assigned = sum(matches.values())
    reached = {p for _, p in matches}
    stock_total = sum(x[1] for x in batches)
    requested = sum(x[1] for x in demands)
    unmet = []
    for p, amount, ready, _ in demands:
        left = amount - sum(q for (_, i), q in matches.items() if i == p)
        if left:
            reason = "Insufficient portions" if any(ready < end for _, _, end in batches) else "No matching deadline"
            unmet.append((checks[p].person, left, reason))
    return dict(rows=rows, assigned=assigned, reached=len(reached), stock=stock_total,
                open_requests=len(demands), remaining=stock_total - assigned, requested=requested,
                unmet=unmet, excluded=len(excluded),
                token=version([ngo.pk, today(), batches, demands, revisions, sorted(matches.items())]))


def commit_plan(ctx, token):
    """The caller holds the NGO lock inside the review transaction."""
    result = preview(ctx.ngo, lock=True)
    if not result["rows"] or result["token"] != token:
        raise ValidationError("The plan has changed or was already saved. Review the new preview.")
    for listing, person, qty in result["rows"]:
        if listing.expires_at <= timezone.now():
            raise ValidationError("A deadline passed. Review the updated plan.")
        need = FoodNeed.objects.get(
            ngo=ctx.ngo,
            beneficiary=person,
            day=today(),
        )

        allocation = FoodAllocation.objects.create(
            listing=listing,
            collection_lot=lot_for_listing(listing),
            food_need=need,
            beneficiary_id=person.user_id,
            assigned_by=ctx.user,
            quantity=qty,
        )
        audit(ctx, "food.plan.allocate", allocation)
        notice(person.user, f"Your NGO assigned {qty} portions of {listing.title}. Contact them for pickup.")
    return result["assigned"]
