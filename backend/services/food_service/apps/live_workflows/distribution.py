"""Read-only food allocation planning using actual collected lots."""

from django.core.exceptions import ValidationError, PermissionDenied
from django.db import transaction
from mobile_api.models import RegistrationApplication, NgoAdministrator
from django.utils import timezone

from mobile_api.eligibility import version
from mobile_api.workflow_common import audit, notice

from .models import (
    FoodAllocation,
    FoodCollectionLot,
)

from .optimizer import plan
from .assignment_history import assignment_message

from .planner_inputs import (
    UNITS,
    assigned_today,
    build_inputs,
)


INPUT_VERSION = "collection-lot-inputs-v1"
SOLVER_VERSION = "min-cost-max-flow-v1"


def lot_for_listing(listing):
    """Compatibility helper for the existing manual allocation workflow."""

    lots = list(
        FoodCollectionLot.objects.filter(
            collection_request__listing=listing
        ).order_by("pk")[:2]
    )

    if len(lots) > 1:
        raise ValidationError(
            "Select a specific collection lot before allocating."
        )

    return lots[0] if lots else None


def day_totals(ngo):
    return assigned_today(ngo)


def preview(ngo, *, lock=False):
    inputs = build_inputs(
        ngo,
        lock=lock,
    )

    batches = inputs.batches
    demands = inputs.demands

    matches = plan(
        batches,
        demands,
    )

    # Keep the existing portal row format.
    # Also retain the precise collection lot for later confirmation.

    rows = []
    lot_rows = []

    for (lot_id, person_id), quantity in sorted(
        matches.items()
    ):
        lot = inputs.lots[lot_id]
        person = inputs.people[person_id]

        rows.append(
            (
                lot.collection_request.listing,
                person,
                quantity,
            )
        )

        lot_rows.append(
            (
                lot,
                person,
                quantity,
            )
        )

    assigned = sum(matches.values())

    reached = {
        person_id
        for _, person_id in matches
    }

    newly_served = sum(
        person_id in reached and not served
        for person_id, _, _, served in demands
    )

    stock_total = sum(
        batch[1]
        for batch in batches
    )

    requested = sum(
        demand[1]
        for demand in demands
    )

    unmet = []

    for person_id, amount, ready_at, _ in demands:

        assigned_to_person = sum(
            quantity
            for (_, recipient), quantity in matches.items()
            if recipient == person_id
        )

        remaining = amount - assigned_to_person

        if remaining <= 0:
            continue

        if not batches:
            reason = "No available collected portions"

        elif not any(
            ready_at < deadline
            for _, _, deadline in batches
        ):
            reason = "Pickup does not precede any lot deadline"

        else:
            reason = "Insufficient compatible portions"

        unmet.append(
            (
                inputs.people[person_id],
                remaining,
                reason,
            )
        )

    token = version([
        INPUT_VERSION,
        SOLVER_VERSION,
        ngo.pk,
        inputs.day,
        batches,
        demands,
        inputs.revisions,
        sorted(matches.items()),
    ])

    return {
        "rows": rows,
        "lot_rows": lot_rows,
        "assigned": assigned,
        "reached": len(reached),
        "newly_served": newly_served,
        "stock": stock_total,
        "open_requests": len(demands),
        "remaining": stock_total - assigned,
        "requested": requested,
        "unmet": unmet,
        "unmet_total": requested - assigned,
        "excluded": len(inputs.excluded_beneficiaries),
        "excluded_stock": inputs.excluded_stock,
        "input_version": INPUT_VERSION,
        "solver_version": SOLVER_VERSION,
        "token": token,
    }


@transaction.atomic
def commit_plan(ctx, token):
    """Preserve the existing confirmation workflow with actual lot references.

    Full stale-token, authorization, manual allocation and concurrency
    hardening will be implemented under U07 and U09.

    The existing caller must hold the NGO lock in its transaction.
    """

    from mobile_api.eligibility import today
    from mobile_api.models import FoodNeed

    if ctx.role != "ngo" or not ctx.can_manage or not ctx.user.is_active:
        raise PermissionDenied("NGO planner permission required.")
    ngo = RegistrationApplication.objects.select_for_update().get(pk=ctx.ngo.pk)
    if (not ngo.full_access or ngo.membership_access_version != ctx.ngo.membership_access_version
            or not NgoAdministrator.objects.filter(ngo=ngo, user=ctx.user).exists()):
        raise PermissionDenied("Active NGO administrator required.")
    result = preview(ngo, lock=True)

    if (
        not result["lot_rows"]
        or result["token"] != token
    ):
        raise ValidationError(
            "The plan changed or was already saved. "
            "Review the new preview."
        )

    for lot, person, quantity in result["lot_rows"]:
        if quantity <= 0:
            raise ValidationError("Invalid plan quantity.")

        listing = lot.collection_request.listing

        deadline = min(
            lot.expires_at,
            listing.expires_at,
        )

        if deadline <= timezone.now():
            raise ValidationError(
                "A collection lot expired. "
                "Review the updated plan."
            )

        need = FoodNeed.objects.get(
            ngo=ctx.ngo,
            beneficiary=person,
            day=today(),
        )

        if need.ready_at >= deadline:
            raise ValidationError(
                "Pickup no longer precedes the deadline."
            )

        allocation = FoodAllocation.objects.create(
            listing=listing,
            collection_lot=lot,
            food_need=need,
            beneficiary_id=person.user_id,
            assigned_by=ctx.user,
            quantity=quantity,
        )

        audit(
            ctx,
            "food.plan.allocate",
            allocation,
        )

        notice(
            person.user,
            assignment_message(allocation, ngo),
            workflow_link=f"/workflows/?module=food#assignment-{allocation.pk}",
        )

    return result["assigned"]
