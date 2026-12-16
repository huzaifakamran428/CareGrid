"""NGO dashboard tasks. The session determines the NGO and the server checks access."""
from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Prefetch, Q
from django.http import HttpResponseForbidden
from django.shortcuts import redirect
from django.urls import reverse
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from rest_framework.exceptions import PermissionDenied, ValidationError

from services.organization_service.apps.ngos import portal_participants as partners
from .models import RegistrationDocument
from .workflow_common import context, require

# Section key, link text, icon, and live API module (where applicable).
SERVICE_TASKS = (
    ("providers", "Service providers", "hospital", None),
    ("sponsors", "Sponsors", "people", None),
    ("food", "Food collection requests", "truck", "food"),
    ("notifications", "Notifications", "bell", "notifications"),
    ("funds", "Funds & claims", "wallet2", "donations"),
)
INSIGHT_TASKS = (
    ("reports", "Reports", "file-earmark-bar-graph", None),
    ("feedback", "Service feedback", "chat-square-text", "feedback"),
    ("activity", "Activity history", "clock-history", "audit"),
    ("assistant", "CareGrid help", "chat-dots", "assistant"),
)
TASKS = SERVICE_TASKS + INSIGHT_TASKS
TITLES = {key: label for key, label, _, _ in TASKS}
LIVE = {key: module for key, _, _, module in TASKS if module}
LEGACY_MODULES = {module: key for key, module in LIVE.items()}
LEGACY_MODULES.update(participants="providers", sponsors="sponsors", providers="providers")
PARTNER_ROLES = {"providers": tuple(partners.PROVIDERS), "sponsors": ("sponsor",)}


def section_data(request, ngo, section, is_admin, form_role=None):
    data = {
        "service_tasks": SERVICE_TASKS,
        "insight_tasks": INSIGHT_TASKS,
        "task_title": TITLES.get(section),
        "live_module": LIVE.get(section),
    }
    if section in ("overview", "reports"):
        data["partner_counts"] = partners.partner_records(ngo, partners.ROLES).aggregate(
            providers=Count("pk", filter=Q(role__in=partners.PROVIDERS, status="approved")),
            sponsors=Count("pk", filter=Q(role="sponsor", status="approved")),
        )
    if section == "reports":
        from services.food_service.apps.live_workflows.models import CollectionRequest
        from services.finance_service.apps.live_workflows.models import Donation
        from services.notification_service.apps.live_workflows.models import Notice
        data["collections"] = CollectionRequest.objects.filter(listing__ngo=ngo).count()
        data["donations"] = Donation.objects.filter(ngo=ngo).count()
        data["notices"] = Notice.objects.filter(recipient=request.user).count()
    if section not in PARTNER_ROLES:
        return data
    roles = PARTNER_ROLES[section]
    role = form_role or request.GET.get("add")
    if role in roles:
        data.update(
            form_role=role, provider_types=partners.PROVIDERS,
            partner_fields=partners.registration_fields(role),
        )
    else:
        rows = partners.partner_records(ngo, roles)
        if section == "sponsors":
            labels = {"approved": "Registered", "pending": "Pending", "rejected": "Rejected"}
            counts = rows.aggregate(**{
                key: Count("pk", filter=Q(status=key)) for key in labels
            })
            selected = request.GET.get("status")
            if selected not in labels:
                selected = next((key for key in labels if counts[key]), "approved")
            data["sponsor_status"] = selected
            data["sponsor_tabs"] = [(key, label, counts[key]) for key, label in labels.items()]
            rows = rows.filter(status=selected)
            if is_admin:
                rows = rows.prefetch_related(Prefetch(
                    "documents", queryset=RegistrationDocument.objects.defer("content")
                ))
        data["partners"] = Paginator(rows, 20).get_page(request.GET.get("page"))
    return data


@never_cache
@require_POST
def register_partner(request):
    from .registration_portal import ngo_dashboard, signup_errors

    role = request.POST.get("role")
    if role not in partners.ROLES:
        return HttpResponseForbidden("Unknown partner type.")
    section = "sponsors" if role == "sponsor" else "providers"
    try:
        ctx = context(request.user)
        require(ctx, "ngo")
        if request.session.get("cg_membership_version", 0) != ctx.ngo.membership_access_version:
            return HttpResponseForbidden("Sign in again.")
        app = partners.perform(ctx, "register_" + role, None, request.POST, request.FILES)
    except PermissionDenied:
        return HttpResponseForbidden("Active NGO access required.")
    except ValidationError as exc:
        values = {k: request.POST.get(k, "") for k in ("full_name", "email", "phone", "address")}
        return ngo_dashboard(request, ctx.ngo, signup_errors(exc.detail), values, 400,
                             partner_role=role)
    if app.status == "approved":
        messages.success(request, "Sponsor registered. They can now sign in with email verification.")
    else:
        messages.success(request, "Application submitted. An NGO Admin can review it under Registration requests.")
    destination = reverse("registration_account") + "?section=" + section
    if role == "sponsor":
        destination += "&status=" + app.status
    return redirect(destination)
