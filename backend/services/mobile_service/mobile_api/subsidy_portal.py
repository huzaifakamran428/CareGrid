"""CAR-211: tenant-scoped assignment of versioned medicine and laboratory subsidies."""
from datetime import datetime, time, timedelta
from decimal import Decimal

from django import forms
from django.conf import settings
from django.contrib import messages
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import OuterRef, Q, Subquery
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from rest_framework.exceptions import PermissionDenied, ValidationError

from services.finance_service.apps.live_workflows.models import PersonalSubsidyRate, MonthlySubsidyBudget
from services.finance_service.apps.live_workflows.rate_periods import current_rate
from .eligibility import LOCAL, cases, today, require_eligible
from .models import Beneficiary, NgoAdministrator, NgoActivity
from .welfare import authorize_budget, lock_scope, usage
from .workflow_common import audit, context, notice, require

PRESETS = (0, 25, 40, 50, 75, 100)


class AssignmentForm(forms.Form):
    medicine_percentage = forms.DecimalField(min_value=0, max_value=100, max_digits=5, decimal_places=2)
    lab_percentage = forms.DecimalField(min_value=0, max_value=100, max_digits=5, decimal_places=2)
    monthly_limit = forms.DecimalField(min_value=0, max_digits=10, decimal_places=2)
    effective_from = forms.DateField(required=False)
    valid_through = forms.DateField(required=False)
    reason = forms.CharField(max_length=500)
    version = forms.IntegerField(min_value=0)


class OversightForm(forms.Form):
    status = forms.ChoiceField(choices=[*PersonalSubsidyRate.Status.choices, ("ended", "End")])
    version = forms.IntegerField(min_value=1)
    reason = forms.CharField(max_length=500)


class BudgetForm(forms.Form):
    amount = forms.DecimalField(min_value=0, max_digits=12, decimal_places=2)


def subsidy_context(request, *, admin=False):
    ctx = context(request.user)
    require(ctx, "ngo", write=admin)
    if request.session.get("cg_membership_version", 0) != ctx.ngo.membership_access_version:
        raise PermissionDenied("Sign in again.")
    return ctx


def assigned_rates(ngo, people):
    """Return the latest started rate including expired periods, in one query."""
    now = timezone.now()
    latest = PersonalSubsidyRate.objects.filter(
        ngo=ngo, beneficiary_id=OuterRef("beneficiary_id"), effective_from__lte=now,
    ).order_by("-effective_from", "-pk").values("pk")[:1]
    rows = PersonalSubsidyRate.objects.filter(
        ngo=ngo, beneficiary__in=people, pk=Subquery(latest),
    ).select_related("recorded_by")
    return {row.beneficiary_id: row for row in rows}


def card_subsidy(ngo, person, rate, case):
    """Nominal assignment and effective rates are distinct; no guaranteed payment."""
    expired = bool(rate and rate.effective_until and rate.effective_until <= timezone.now())
    active = bool(ngo.full_access and case.eligible and rate and not expired and rate.status == "active")
    status = ("unassigned" if rate is None else "expired" if expired else
              "suspended" if rate.status == "suspended" else "active" if active else "inactive")
    reason = ""
    if status == "expired":
        reason = "The assigned subsidy has expired. Ask the registered NGO account to extend the rate validity."
    elif status == "suspended":
        reason = "Coverage is suspended. The NGO administrator can reinstate it."
    elif status == "inactive":
        if not ngo.full_access:
            reason = "The NGO does not have active service access."
        elif case.status != "Confirmed":
            reason = f"Eligibility: {case.status}. Contact the NGO administrator if a new review is needed."
        elif not case.card_active:
            reason = "The Digital ID is inactive or expired. Eligibility is still confirmed."
    return {
        "assigned": rate is not None,
        "inactive_reason": reason,
        "eligibility_status": case.status,
        "eligibility_valid_through": case.latest.valid_through if case.latest else None,
        "active": active,
        "status": status,
        "medicine_percentage": rate.percent_for("medicine") if rate else None,
        "lab_percentage": rate.percent_for("lab") if rate else None,
        "medicine_percent": rate.percent_for("medicine") if active else Decimal("0"),
        "lab_percent": rate.percent_for("lab") if active else Decimal("0"),
        "monthly_limit": person.monthly_limit,
        "effective_from": rate.effective_from if rate else None,
        "effective_until": rate.effective_until if rate else None,
        "valid_through": (rate.effective_until.astimezone(LOCAL).date() - timedelta(days=1)
                          if rate and rate.effective_until and rate.effective_until.astimezone(LOCAL).time() == time.min
                          else rate.effective_until.astimezone(LOCAL).date() if rate and rate.effective_until else None),
    }


def attach_card_subsidies(ngo, people):
    people = list(people)
    rates = assigned_rates(ngo, people)
    reviews = cases(ngo, people)
    for person in people:
        person.subsidy = card_subsidy(ngo, person, rates.get(person.pk), reviews[person.pk])
        person.subsidy_rate = rates.get(person.pk) if person.subsidy["status"] != "expired" else None
    return people


def section_context(request, ngo):
    people = Beneficiary.objects.filter(ngo_reference=str(ngo.pk)).select_related("user").order_by("full_name", "pk")
    query = request.GET.get("q", "").strip()[:150]
    if query:
        people = people.filter(Q(full_name__icontains=query) | Q(digital_id__icontains=query) | Q(user__email__icontains=query))
    page = Paginator(people, 15).get_page(request.GET.get("page"))
    page.object_list = attach_card_subsidies(ngo, page.object_list)
    history = PersonalSubsidyRate.objects.filter(
        ngo=ngo, beneficiary__in=page.object_list,
    ).select_related("recorded_by", "closed_by").order_by("-effective_from")
    by_person = {}
    for rate in history:
        by_person.setdefault(rate.beneficiary_id, []).append(rate)
    for person in page.object_list:
        person.rate_history = by_person.get(person.pk, [])
    month = today().replace(day=1)
    budget = MonthlySubsidyBudget.objects.filter(ngo=ngo, month=month).first()
    committed = usage(ngo, month)
    return {
        "subsidy_people": page, "subsidy_presets": PRESETS, "subsidy_query": query,
        "subsidy_month": month, "subsidy_budget": budget.amount if budget else Decimal("0"),
        "subsidy_committed": committed,
        "subsidy_available": max(Decimal("0"), (budget.amount if budget else Decimal("0")) - committed),
    }


@transaction.atomic
def assign(ctx, person_id, data):
    # Deliberately narrow: the registered NGO account assigns rates. Other
    # NGO write permissions remain administrator-only; do not elevate Context.
    require(ctx, "ngo")
    ngo = lock_scope(ctx)
    if ngo.user_id != ctx.user.pk or NgoAdministrator.objects.filter(ngo=ngo, user=ctx.user).exists():
        raise PermissionDenied("Registered NGO account required.")
    if any(k in data for k in ("automated", "ai", "source", "effective_until", "recorded_by")):
        raise PermissionDenied("Only manual rate changes are supported.")
    if "status" in data:
        raise PermissionDenied("Only the designated NGO administrator controls subsidy status.")
    person = get_object_or_404(Beneficiary.objects.select_for_update(), ngo_reference=str(ngo.pk), pk=person_id)
    require_eligible(person, ngo)
    form = AssignmentForm(data)
    if not form.is_valid():
        raise ValidationError("; ".join(f"{key}: {error}" for key, errors in form.errors.items() for error in errors))
    values = form.cleaned_data
    now = timezone.now()
    previous = current_rate(ngo, person, now)
    if values["version"] != (previous.pk if previous else 0):
        raise ValidationError("The assignment has changed. Reload and try again.")
    if PersonalSubsidyRate.objects.filter(ngo=ngo, beneficiary=person, effective_from__gt=now).exists():
        raise ValidationError("A future assignment already exists. Review that schedule before making changes.")
    start = values["effective_from"] or today()
    if start < today() or start.year >= 9999:
        raise ValidationError("Choose today or a future start.")
    begins = now if start == today() else datetime.combine(start, time.min, LOCAL)
    if start > today() and values["monthly_limit"] != person.monthly_limit:
        raise ValidationError("Keep the current monthly limit when scheduling a future rate.")
    valid_through = values["valid_through"]
    if valid_through and (valid_through < start or valid_through.year >= 9999):
        raise ValidationError("Choose a validity date on or after the start.")
    until = datetime.combine(valid_through + timedelta(days=1), time.min, LOCAL) if valid_through else None
    committed = usage(ngo, today().replace(day=1), beneficiary=person.user)
    if values["monthly_limit"] < committed:
        raise ValidationError("The monthly limit cannot be below already committed subsidy.")
    if previous and (not previous.effective_until or previous.effective_until > begins):
        if previous.effective_from >= begins:
            raise ValidationError("Please retry the assignment.")
        previous.effective_until = begins
        previous.closed_by = ctx.user
        previous.closed_at = now
        previous.save(update_fields=["effective_until", "closed_by", "closed_at"])
    row = PersonalSubsidyRate.objects.create(
        ngo=ngo, beneficiary=person, percentage=values["medicine_percentage"],
        medicine_percentage=values["medicine_percentage"], lab_percentage=values["lab_percentage"],
        effective_from=begins, effective_until=until,
        status=previous.status if previous else PersonalSubsidyRate.Status.ACTIVE,
        reason=values["reason"], recorded_by=ctx.user,
    )
    person.monthly_limit = values["monthly_limit"]
    person.save(update_fields=["monthly_limit", "updated_at"])
    audit(ctx, "subsidy.rate.assign", row)
    NgoActivity.objects.create(ngo=ngo, actor=ctx.user, action="subsidy_rate_assigned",
                               beneficiary_reference=str(person.pk))
    notice(person.user, "Your NGO updated your medicine and laboratory subsidy. Open your Digital ID for current coverage.")
    return row


@never_cache
@require_POST
def assign_view(request, pk):
    if settings.CAREGRID_SHARED_CORE:
        return HttpResponseForbidden()
    try:
        ctx = subsidy_context(request)
        assign(ctx, pk, request.POST)
        messages.success(request, "Medicine and laboratory subsidy assignments saved.")
    except PermissionDenied:
        return HttpResponseForbidden("Registered NGO account access required.")
    except ValidationError as exc:
        messages.error(request, str(exc.detail))
    return redirect(reverse("registration_account") + "?section=subsidies")


@transaction.atomic
def manage_status(ctx, person_id, data):
    """Administrator oversight: version the status without changing financial terms."""
    require(ctx, "ngo", write=True)
    ngo = lock_scope(ctx)
    if not NgoAdministrator.objects.filter(ngo=ngo, user=ctx.user).exists():
        raise PermissionDenied("NGO administrator required.")
    person = get_object_or_404(Beneficiary.objects.select_for_update(), ngo_reference=str(ngo.pk), pk=person_id)
    if any(k in data for k in ("automated", "ai", "source", "percentage", "medicine_percentage", "lab_percentage")):
        raise PermissionDenied("Manual status updates only.")
    form = OversightForm(data)
    if not form.is_valid():
        raise ValidationError("Choose an oversight status and provide a reason.")
    values = form.cleaned_data
    now = timezone.now()
    previous = current_rate(ngo, person, now)
    if previous is None or previous.pk != values["version"]:
        raise ValidationError("No current assignment, or it has changed. Reload and try again.")
    if previous.status == values["status"]:
        raise ValidationError("The subsidy already has that status.")
    if values["status"] == "active":
        require_eligible(person, ngo)
    until = previous.effective_until
    previous.effective_until = now
    previous.closed_by = ctx.user
    previous.closed_at = now
    previous.save(update_fields=["effective_until", "closed_by", "closed_at"])
    if values["status"] == "ended":
        previous.end_reason = values["reason"]
        previous.save(update_fields=["end_reason"])
        NgoActivity.objects.create(ngo=ngo, actor=ctx.user, action="subsidy_ended",
                                   beneficiary_reference=str(person.pk))
        audit(ctx, "subsidy.rate.ended", previous)
        notice(person.user, "Your subsidy has ended. Check your Digital ID for coverage.")
        return previous
    row = PersonalSubsidyRate.objects.create(
        ngo=ngo, beneficiary=person, percentage=previous.percentage,
        medicine_percentage=previous.medicine_percentage, lab_percentage=previous.lab_percentage,
        effective_from=now, effective_until=until, status=values["status"],
        reason=values["reason"], recorded_by=ctx.user,
    )
    audit(ctx, "subsidy.rate." + values["status"], row)
    NgoActivity.objects.create(ngo=ngo, actor=ctx.user, action="subsidy_" + values["status"],
                               beneficiary_reference=str(person.pk))
    notice(person.user, "Your NGO administrator updated your subsidy status. Open your Digital ID for current coverage.")
    return row


@never_cache
@require_POST
def oversight_view(request, pk):
    if settings.CAREGRID_SHARED_CORE:
        return HttpResponseForbidden()
    try:
        ctx = subsidy_context(request, admin=True)
        manage_status(ctx, pk, request.POST)
        messages.success(request, "Subsidy oversight status saved.")
    except PermissionDenied:
        return HttpResponseForbidden("NGO administrator access required.")
    except ValidationError as exc:
        messages.error(request, str(exc.detail))
    return redirect(reverse("registration_account") + "?section=subsidies")


@never_cache
@require_POST
def budget_view(request):
    if settings.CAREGRID_SHARED_CORE:
        return HttpResponseForbidden()
    try:
        ctx = subsidy_context(request, admin=True)
        form = BudgetForm(request.POST)
        if not form.is_valid():
            raise ValidationError("Enter a valid non-negative PKR budget.")
        authorize_budget(ctx, today().replace(day=1), form.cleaned_data["amount"])
        messages.success(request, "Current-month subsidy budget authorized.")
    except PermissionDenied:
        return HttpResponseForbidden("NGO administrator access required.")
    except ValidationError as exc:
        messages.error(request, str(exc.detail))
    return redirect(reverse("registration_account") + "?section=subsidies")
