"""Opt-in, time-limited password-only sign-in for specific synthetic accounts."""
import os
import time

from django.conf import settings
from django.contrib.auth import get_user_model

from .models import RegistrationApplication as App, Beneficiary, NgoAdministrator

KEY = "CAREGRID_DEMO_WINDOW"
NAMES = ("ngo1", "ngoadmin", "ahmad", "pharmacy1")


def _eligible(user, ngo):
    if not user.is_active or user.is_staff or user.is_superuser or not user.has_usable_password():
        return False
    if not ngo.full_access or not ngo.user.is_active or ngo.user.username != "ngo1":
        return False
    if user.username == "ngo1":
        return user.pk == ngo.user_id
    if user.username == "ngoadmin":
        return NgoAdministrator.objects.filter(ngo=ngo, user=user).exists()
    role = {"ahmad": "beneficiary", "pharmacy1": "pharmacy"}.get(user.username)
    if not role or not App.objects.filter(user=user, requested_ngo=ngo, role=role, status="approved").exists():
        return False
    return role != "beneficiary" or Beneficiary.objects.filter(
        user=user, ngo_reference=str(ngo.pk), account_status="active",
        full_name="Ahmad", digital_id__startswith="TEST-").exists()


def _demo_ngos():
    return App.objects.select_related("user").filter(
        user__username="ngo1", role="ngo", full_name="CareGrid Demo NGO",
        membership_plan="annual", address="Fictional test address")


def window():
    """Run manually in the owner shell. Only existing eligible accounts are included."""
    ngo = _demo_ngos().get()
    ids = []
    for name in NAMES:
        user = get_user_model().objects.filter(username=name).first()
        enabled = bool(user and _eligible(user, ngo))
        print(name, "included" if enabled else "skipped")
        ids.append(str(user.pk) if enabled else "-")
    if ids.count("-") == len(ids):
        raise ValueError("No eligible demo accounts")
    print(KEY + "=" + ":".join([str(int(time.time()) + 48*3600), str(ngo.pk)] + ids))


def seconds_left(user):
    if (not user or user.username not in NAMES or settings.CAREGRID_SHARED_CORE
            or not settings.CAREGRID_PORTAL_POSTGRES or not settings.CAREGRID_INTEGRATED_ADMIN):
        return 0
    parts = os.environ.get(KEY, "").strip().split(":")
    if len(parts) != 6 or parts[2 + NAMES.index(user.username)] != str(user.pk):
        return 0
    try:
        remaining = int(parts[0]) - int(time.time())
    except ValueError:
        return 0
    if not 0 < remaining <= 48*3600:
        return 0
    ngo = _demo_ngos().first()
    if ngo and str(ngo.pk) == parts[1] and _eligible(user, ngo):
        return min(remaining, 43200)
    return 0
