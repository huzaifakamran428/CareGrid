"""Admin-only portal actions. The NGO session, not form data, supplies the tenant."""
from datetime import datetime, time

from django.contrib import messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from services.food_service.apps.live_workflows.distribution import commit_plan, day_totals, preview
from .eligibility import LOCAL, cases, review, today, version
from .models import Beneficiary, FoodNeed, NgoActivity, NgoAdministrator, RegistrationApplication
from .registration import ngo_for_user
from .workflow_common import Context


def case_token(case):
    return version([case.fingerprint, case.latest.pk if case.latest else None, case.issues])


def section_context(ngo, section):
    data = {"local_day": today()}
    if section == "eligibility":
        records = Beneficiary.objects.filter(ngo_reference=str(ngo.pk)).order_by("full_name", "pk")
        reviews = cases(ngo, records)
        needs = {n.beneficiary_id: n for n in FoodNeed.objects.filter(ngo=ngo, day=today())}
        assigned = day_totals(ngo)
        for case in reviews.values():
            case.token = case_token(case)
            case.request = needs.get(case.person.pk)
            case.assigned = assigned.get(case.person.user_id, 0)
            case.remaining = max(0, case.request.portions - case.assigned) if case.request else 0
            if case.request:
                case.ready = case.request.ready_at.astimezone(LOCAL).strftime("%H:%M")
        data["reviews"] = reviews.values()
    if section == "planner":
        try:
            data["proposal"] = preview(ngo)
        except ValidationError as exc:
            data["planner_error"] = " ".join(exc.messages)
    return data


def save_need(ngo, actor, case, data):
    if case.person.ngo_reference != str(ngo.pk) or not NgoAdministrator.objects.filter(ngo=ngo, user=actor).exists():
        raise PermissionDenied
    if not case.eligible:
        raise ValidationError("Confirm eligibility and activate the Digital ID first.")
    try:
        qty = int(str(data.get("portions", "")))
        ready = time.fromisoformat(data.get("ready", ""))
        if not 1 <= qty <= 100 or ready.tzinfo is not None:
            raise ValueError
    except (ValueError, TypeError):
        raise ValidationError("Enter 1 to 100 portions and a local pickup time.")
    if qty < day_totals(ngo).get(case.person.user_id, 0):
        raise ValidationError("Today's request cannot be below the amount already assigned.")
    FoodNeed.objects.update_or_create(ngo=ngo, beneficiary=case.person, day=today(), defaults={
        "portions": qty, "recorded_by": actor, "ready_at": datetime.combine(today(), ready, LOCAL)})
    NgoActivity.objects.create(ngo=ngo, actor=actor, action="food_need_saved",
                               beneficiary_reference=str(case.person.pk))


@never_cache
@require_POST
def submit(request):
    org = ngo_for_user(request.user)
    if not org:
        raise PermissionDenied
    action = request.POST.get("action")
    target = "planner" if action == "commit" else "eligibility"
    try:
        with transaction.atomic():
            ngo = RegistrationApplication.objects.select_for_update().get(pk=org.pk)
            if (not ngo.full_access or request.session.get("cg_membership_version", 0) != ngo.membership_access_version
                    or not NgoAdministrator.objects.filter(user=request.user, ngo=ngo).exists()):
                raise PermissionDenied
            if action == "commit":
                qty = commit_plan(Context(request.user, "ngo", ngo, True), request.POST.get("token"))
                message = f"Assigned {qty} portions. Beneficiaries have been notified."
            else:
                pk = request.POST.get("person", "")
                if not pk.isascii() or not pk.isdigit() or len(pk) > 18:
                    raise ValidationError("Choose a beneficiary.")
                person = get_object_or_404(Beneficiary.objects.select_for_update(),
                    ngo_reference=str(ngo.pk), pk=int(pk))
                case = cases(ngo, [person])[person.pk]
                if request.POST.get("token") != case_token(case):
                    raise ValidationError("This record changed. Check the evidence again.")
                if action == "review":
                    review(ngo, request.user, case, request.POST)
                    message = "Review saved. The beneficiary has been notified."
                elif action == "need":
                    save_need(ngo, request.user, case, request.POST)
                    message = "Today's request is saved. Open Food allocation to preview the plan."
                else:
                    raise ValidationError("Unknown request.")
        messages.success(request, message)
    except ValidationError as exc:
        messages.error(request, " ".join(exc.messages))
    return redirect(reverse("registration_account") + "?section=" + target)


def aid_summary(ctx, params):
    """Return scoped flags and references, never application files or review notes."""
    from .workflow_common import require, get, integer
    require(ctx, "ngo", write=True)
    if params.get("preview") == "1":
        result = preview(ctx.ngo)
        return {"token": result["token"], "assigned": result["assigned"],
                "unmet_total": result["unmet_total"],
                "unmet": [{"person": p.pk, "portions": q, "reason": reason}
                          for p, q, reason in result["unmet"]]}
    person = get(Beneficiary.objects.filter(ngo_reference=str(ctx.ngo.pk)), integer(params, "person", maximum=2**63-1))
    case = cases(ctx.ngo, [person])[person.pk]
    need = FoodNeed.objects.filter(ngo=ctx.ngo, beneficiary=person, day=today()).first()
    assigned = day_totals(ctx.ngo).get(person.user_id, 0)
    total = need.portions if need else 0
    return {"eligible": case.eligible, "status": case.status, "card_active": case.card_active,
            "review_required": case.status != "Confirmed",
            "source": case.latest.policy if case.latest else None,
            "valid_through": case.latest.valid_through if case.latest else None,
            "day": today(), "total": total, "assigned": assigned, "remaining": max(0, total-assigned),
            "ready": need.ready_at.astimezone(LOCAL).isoformat() if need else None}


@transaction.atomic
def aid_change(ctx, data):
    from rest_framework.exceptions import ValidationError as Invalid
    from .workflow_common import get, integer, require
    from .welfare import lock_scope
    from .subsidy_portal import assign, manage_status
    require(ctx, "ngo")
    action = data.get("action")
    try:
        if action in ("assign_rate", "status"):
            operation = assign if action == "assign_rate" else manage_status
            row = operation(ctx, integer(data, "person", maximum=2**63-1), data)
            return {"version": row.pk, "effective_from": row.effective_from, "effective_until": row.effective_until}
        require(ctx, "ngo", write=True)
        ngo = lock_scope(ctx)
        if action == "commit":
            return {"assigned": commit_plan(ctx, data.get("token"))}
        if action != "need":
            raise Invalid("Unknown action.")
        person = get(Beneficiary.objects.filter(ngo_reference=str(ngo.pk)),
                     integer(data, "person", maximum=2**63-1), lock=True)
        save_need(ngo, ctx.user, cases(ngo, [person])[person.pk], data)
        return aid_summary(ctx, data)
    except ValidationError as exc:
        raise Invalid(exc.messages) from exc
