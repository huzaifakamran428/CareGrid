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
        for case in reviews.values():
            case.token = case_token(case)
            case.request = needs.get(case.person.pk)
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
    if not case.eligible:
        raise ValidationError("Confirm eligibility and activate the Digital ID first.")
    try:
        qty = int(data.get("portions", ""))
        ready = time.fromisoformat(data.get("ready", ""))
        if not 1 <= qty <= 100 or ready.tzinfo is not None:
            raise ValueError
    except ValueError:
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
