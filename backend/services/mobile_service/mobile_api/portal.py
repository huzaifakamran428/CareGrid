"""Local-only adapter for CareGrid's existing System Admin workspace."""
from django.contrib import messages
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.cache import cache
from django.db import transaction
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST, require_http_methods

from modules.admin_module import views as demo_views
from .models import Beneficiary, EmailChallenge, MobileSession

def is_system_admin(user):
    return user.is_authenticated and user.is_active and user.is_staff and user.is_superuser

def mark_workspace(request):
    request.session["cg_user"] = {
        "role": "admin",
        "email": request.user.email,
        "name": request.user.get_full_name() or request.user.get_username(),
    }

class AdminWorkspaceMiddleware:
    """Never authorize a real mobile record from the demo role session."""
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        prefix = request.path_info.strip("/").split("/")[0]
        if prefix in {"admin-portal", "features", "preview-files"}:
            if not request.user.is_authenticated:
                return redirect("web_login")
            return HttpResponseForbidden("Legacy System Admin workspace retired. Use your NGO Admin or Membership Admin account.")
        return self.get_response(request)

def landing(request):
    if request.user.is_authenticated:
        return home(request)
    from django.urls import reverse
    login_url = reverse("web_login")
    return render(request, "home.html", {
        "login_url": login_url, "signup_url": login_url + "?signup=1",
    })


def home(request):
    return redirect("live_workflows" if is_system_admin(request.user) else "web_login")

@never_cache
@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.method == "GET" and is_system_admin(request.user):
        return redirect("user_management")
    if request.method == "POST":
        identifier = request.POST.get("username", "").strip()[:254]
        password = request.POST.get("password", "")[:256]
        key = "cg-local-admin-login:" + request.META.get("REMOTE_ADDR", "unknown")
        attempts = cache.get(key, 0)
        if attempts >= 10:
            messages.error(request, "Too many sign-in attempts. Try again in one minute.")
        else:
            cache.set(key, attempts + 1, 60)
            users = get_user_model().objects
            # Support the existing local Django superuser username or unique email.
            matches = list(users.filter(email__iexact=identifier, is_superuser=True)[:2]) if "@" in identifier else []
            username = matches[0].get_username() if len(matches) == 1 else identifier
            user = authenticate(request, username=username, password=password)
            if user is not None and is_system_admin(user):
                login(request, user)
                mark_workspace(request)
                cache.delete(key)
                return redirect("user_management")
            messages.error(request, "Invalid System Admin credentials.")
    return render(request, "auth/web_login.html", {"mobile_admin_login": True, "demo_accounts": []})

@require_POST
def sign_out(request):
    logout(request)
    return redirect("web_login")

@never_cache
def dashboard(request, active_tab="users"):
    if not is_system_admin(request.user):
        return HttpResponseForbidden("System administrator access required.")
    users, audit_logs = demo_views._get_session_users(request)
    today = timezone.localdate()
    records = list(Beneficiary.objects.select_related("user").order_by("full_name", "pk"))
    for p in records:
        p.display_card_status = p.card_status
        if not p.digital_id or not p.issued_at:
            p.display_card_status = "not_issued"
        elif p.card_status == "active" and p.expires_at and p.expires_at < today:
            p.display_card_status = "expired"
    return render(request, "admin/user_management.html", {
        "active_tab": active_tab, "users_list": users, "audit_logs": audit_logs,
        "beneficiaries": demo_views.BENEFICIARY_REGISTRY, "food_batches": demo_views.FOOD_BATCHES,
        "mobile_backend_connected": True, "mobile_records": records,
    })

@never_cache
@require_POST
def update_mobile_access(request, pk):
    if not is_system_admin(request.user):
        return HttpResponseForbidden("System administrator access required.")
    action = request.POST.get("action")
    with transaction.atomic():
        p = get_object_or_404(Beneficiary.objects.select_for_update().select_related("user"), pk=pk)
        # Do not turn staff accounts into mobile users, or override a pending NGO decision.
        if p.user.is_staff or p.user.is_superuser or not p.user.is_active:
            return HttpResponseForbidden("This account cannot be managed as a mobile beneficiary.")
        if action == "block_account" and p.account_status == "active":
            p.account_status = "blocked"
            p.save(update_fields=["account_status", "updated_at"])
            MobileSession.objects.filter(user=p.user).delete()
            EmailChallenge.objects.filter(user=p.user, consumed=False).update(consumed=True)
        elif action == "reactivate_account" and p.account_status == "blocked":
            p.account_status = "active"
            p.save(update_fields=["account_status", "updated_at"])
        elif action == "block_card" and p.digital_id and p.issued_at and p.card_status == "active":
            p.card_status = "blocked"
            p.save(update_fields=["card_status", "updated_at"])
        elif (action == "reactivate_card" and p.digital_id and p.issued_at and
              p.card_status == "blocked" and (not p.expires_at or p.expires_at >= timezone.localdate())):
            p.card_status = "active"
            p.save(update_fields=["card_status", "updated_at"])
        else:
            messages.error(request, "This action is not permitted for the current record status.")
            return redirect("admin_beneficiaries" if action in {"block_card","reactivate_card"} else "user_management")
    messages.success(request, "Mobile beneficiary status updated.")
    return redirect("admin_beneficiaries" if action in {"block_card","reactivate_card"} else "user_management")

admin_patterns = [
    path("dashboard/", dashboard, {"active_tab":"dashboard"}, name="admin_dashboard"),
    path("users/", dashboard, {"active_tab":"users"}, name="user_management"),
    path("beneficiaries/", dashboard, {"active_tab":"beneficiaries"}, name="admin_beneficiaries"),
    path("food-logs/", dashboard, {"active_tab":"food"}, name="admin_food_logs"),
    path("users/<int:user_id>/toggle/", demo_views.toggle_user_status, name="toggle_user_status"),
    path("users/authorize/", demo_views.authorize_new_user, name="authorize_new_user"),
    path("mobile-beneficiaries/<int:pk>/access/", update_mobile_access, name="mobile_beneficiary_access"),
]
