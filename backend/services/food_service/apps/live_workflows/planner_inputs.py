"""Build tenant-scoped food allocation inputs from actual collection lots."""

from dataclasses import dataclass
from datetime import datetime, time, timedelta
from collections import Counter

from django.core.exceptions import ValidationError
from django.db import connection
from django.db.models import Q, Sum
from django.db.models.functions import Lower, Trim
from django.utils import timezone

from mobile_api.eligibility import LOCAL, cases, today
from mobile_api.models import Beneficiary, FoodNeed

from .models import (
    FoodListing,
    FoodAllocation,
    FoodCollectionLot,
    FoodHandover,
)


UNITS = ("portion", "portions")

MAX_LOTS = 60
MAX_DEMANDS = 150


@dataclass
class PlannerInputs:
    day: object
    lots: dict
    needs: dict
    people: dict
    batches: list
    demands: list
    revisions: list
    excluded_beneficiaries: list
    excluded_stock: dict


def assigned_today(ngo, day=None):
    """Calculate existing assignments for the relevant local day."""

    day = day or today()

    start = datetime.combine(
        day,
        time.min,
        LOCAL,
    )

    end = start + timedelta(days=1)

    assignments = FoodAllocation.objects.filter(
        listing__ngo=ngo
    ).annotate(
        unit_name=Lower(Trim("listing__unit"))
    ).filter(
        unit_name__in=UNITS
    ).filter(
        Q(
            food_need__ngo=ngo,
            food_need__day=day,
        )
        |
        Q(
            food_need__isnull=True,
            created_at__gte=start,
            created_at__lt=end,
        )
    )

    return dict(
        assignments.values("beneficiary_id")
        .annotate(total=Sum("quantity"))
        .values_list("beneficiary_id", "total")
    )


def build_inputs(ngo, *, lock=False, now=None):
    """Build planner inputs without modifying any business records."""

    if lock and not connection.in_atomic_block:
        raise RuntimeError(
            "Locked planner input requires an atomic transaction."
        )

    now = now or timezone.now()

    day = timezone.localdate(
        now,
        timezone=LOCAL,
    )

    excluded_stock = Counter()

    # The listing and request must both belong to the same NGO.

    lots = FoodCollectionLot.objects.filter(
        collection_request__ngo=ngo,
        collection_request__listing__ngo=ngo,
        collection_request__status="collected",
    ).exclude(
        collection_request__listing__status__in=[
            "cancelled",
            "distributed",
        ]
    ).select_related(
        "collection_request",
        "collection_request__listing",
    ).order_by("pk")

    if lock:
        listing_ids = lots.values(
            "collection_request__listing_id"
        )

        list(
            FoodListing.objects.filter(
                ngo=ngo,
                pk__in=listing_ids,
            )
            .order_by("pk")
            .select_for_update()
        )

        lots = lots.select_for_update(of=("self",))

    lots = list(lots)

    lot_ids = [lot.pk for lot in lots]

    listing_ids = {
        lot.collection_request.listing_id
        for lot in lots
    }

    # Existing allocation quantities are counted only once.

    assigned_by_lot = dict(
        FoodAllocation.objects.filter(
            collection_lot_id__in=lot_ids
        )
        .values("collection_lot_id")
        .annotate(total=Sum("quantity"))
        .values_list("collection_lot_id", "total")
    )

    # Direct shelter deliveries also consume the available lot.
    # Beneficiary handovers are already represented by allocations.

    shelter_by_lot = dict(
        FoodHandover.objects.filter(
            collection_lot_id__in=lot_ids,
            shelter__isnull=False,
            allocation__isnull=True,
        )
        .values("collection_lot_id")
        .annotate(total=Sum("quantity"))
        .values_list("collection_lot_id", "total")
    )

    # Unlinked historical assignments cannot safely be allocated
    # to a particular lot. Do not guess or double-book that stock.

    unlinked_listings = set(
        FoodAllocation.objects.filter(
            listing_id__in=listing_ids,
            collection_lot__isnull=True,
        ).values_list(
            "listing_id",
            flat=True,
        )
    )

    valid_lots = {}
    batches = []

    for lot in lots:

        request = lot.collection_request
        listing = request.listing

        if listing.unit.strip().lower() not in UNITS:
            excluded_stock["unsupported_unit"] += 1
            continue

        if lot.closed_at is not None:
            excluded_stock["closed_lot"] += 1
            continue

        deadline = min(
            lot.expires_at,
            listing.expires_at,
        )

        if deadline <= now:
            excluded_stock["expired_lot"] += 1
            continue

        if listing.pk in unlinked_listings:
            raise ValidationError(
                "Historical assignments require lot reconciliation "
                "before planning this stock."
            )

        if lot.quantity != request.collected_quantity:
            raise ValidationError(
                "Collection lot quantity does not match actual pickup."
            )

        if not lot.received_at and not lot.legacy_imported:
            excluded_stock["unconfirmed_receipt"] += 1
            continue

        assigned = assigned_by_lot.get(
            lot.pk,
            0,
        )

        shelter_delivered = shelter_by_lot.get(
            lot.pk,
            0,
        )

        remaining = (
            lot.quantity
            - assigned
            - shelter_delivered
            - lot.closed_unused_quantity
        )

        if remaining < 0:
            raise ValidationError(
                "Inconsistent lot balance. Reconcile the stock first."
            )

        if remaining == 0:
            excluded_stock["exhausted_lot"] += 1
            continue

        valid_lots[lot.pk] = lot

        batches.append(
            (
                lot.pk,
                remaining,
                deadline,
            )
        )

    # Only today's needs for beneficiaries of this NGO.

    needs_qs = FoodNeed.objects.filter(
        ngo=ngo,
        day=day,
        beneficiary__ngo_reference=str(ngo.pk),
    ).order_by(
        "beneficiary_id",
        "pk",
    )

    if lock:
        needs_qs = needs_qs.select_for_update(
            of=("self",)
        )

    needs = list(needs_qs)

    people_qs = Beneficiary.objects.filter(
        ngo_reference=str(ngo.pk),
        pk__in=[
            need.beneficiary_id
            for need in needs
        ],
    ).order_by("pk")

    if lock:
        people_qs = people_qs.select_for_update()

    checks = cases(ngo, people_qs)

    previous_assignments = assigned_today(
        ngo,
        day,
    )

    valid_needs = {}
    valid_people = {}

    demands = []
    revisions = []
    excluded_beneficiaries = []

    for need in needs:

        case = checks.get(
            need.beneficiary_id
        )

        if not case or not case.eligible:
            excluded_beneficiaries.append(
                need.beneficiary_id
            )
            continue

        if not 1 <= need.portions <= 100:
            excluded_beneficiaries.append(
                need.beneficiary_id
            )
            continue

        if timezone.localdate(
            need.ready_at,
            timezone=LOCAL,
        ) != day:
            excluded_beneficiaries.append(
                need.beneficiary_id
            )
            continue

        assigned = previous_assignments.get(
            case.person.user_id,
            0,
        )

        remaining = need.portions - assigned

        if remaining <= 0:
            continue

        valid_needs[case.person.pk] = need
        valid_people[case.person.pk] = case.person

        demands.append(
            (
                case.person.pk,
                remaining,
                need.ready_at,
                bool(assigned),
            )
        )

        revisions.append(
            (
                need.pk,
                need.updated_at,
                case.latest.pk,
                case.fingerprint,
                case.latest.valid_through,
            )
        )

    if (
        len(batches) > MAX_LOTS
        or len(demands) > MAX_DEMANDS
    ):
        raise ValidationError(
            f"Manual allocation required: "
            f"{len(batches)} eligible lots and "
            f"{len(demands)} outstanding needs. "
            f"Automatic planning supports at most "
            f"{MAX_LOTS} lots and {MAX_DEMANDS} needs. "
            f"No records were silently omitted."
        )

    return PlannerInputs(
        day=day,
        lots=valid_lots,
        needs=valid_needs,
        people=valid_people,
        batches=batches,
        demands=demands,
        revisions=revisions,
        excluded_beneficiaries=excluded_beneficiaries,
        excluded_stock=dict(excluded_stock),
    )
