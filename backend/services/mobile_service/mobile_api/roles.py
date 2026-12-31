from django.conf import settings
from django.core.exceptions import ValidationError
from .models import Beneficiary, RegistrationApplication
from . import core

MOBILE_ONLY_ROLES = ("beneficiary", "restaurant", "sponsor")
MOBILE_ONLY_MESSAGE = ("Beneficiaries, restaurants and sponsors cannot sign in to the web portal. "
                       "Please use the CareGrid mobile app.")

def mobile_only_role(user):
    """Identify the account channel even for pending, blocked or expired accounts."""
    if not user or not user.is_authenticated:
        return None
    from .registration import ngo_for_user, membership_admin
    if user.is_superuser or membership_admin(user) or ngo_for_user(user):
        return None
    role = RegistrationApplication.objects.filter(user=user, role__in=MOBILE_ONLY_ROLES).values_list("role", flat=True).first()
    if role:
        return role
    if Beneficiary.objects.filter(user=user).exists():
        return "beneficiary"
    return None


def mobile_security_allowed(user):
    """Only a currently eligible mobile account can enter the security-only flow."""
    return bool(mobile_only_role(user) and mobile_role(user))


def mobile_role(user):
    if not user or not user.is_active or user.is_staff or user.is_superuser:
        return None
    if settings.CAREGRID_SHARED_CORE:
        return "beneficiary" if core.active_record(core.linked_snapshot(user)) else None
    beneficiary=Beneficiary.objects.filter(user=user,account_status="active").first()
    if beneficiary:
        if settings.CAREGRID_PORTAL_POSTGRES:
            try:
                ngo=RegistrationApplication.objects.filter(pk=beneficiary.ngo_reference,role="ngo",status="approved").first()
            except (ValidationError,ValueError):
                return None
            if not ngo or not ngo.full_access:
                return None
        return "beneficiary"
    app = RegistrationApplication.objects.filter(user=user,status="approved",role__in=["restaurant","sponsor"]).select_related("requested_ngo").first()
    if settings.CAREGRID_PORTAL_POSTGRES and not (app and app.requested_ngo and app.requested_ngo.full_access):
        return None
    return app.role if app else None

def studio_identity(user):
    """Do not trust a role, tenant or permission supplied by the client."""
    if not settings.CAREGRID_INTEGRATED_ADMIN or settings.CAREGRID_SHARED_CORE or not user or not user.is_active or user.is_staff or user.is_superuser:
        return None, None
    from .registration import ngo_for_user
    ngo = ngo_for_user(user)
    if ngo and ngo.full_access:
        return ('ngo' if ngo.user_id == user.pk else 'ngo-admin'), ngo
    app = RegistrationApplication.objects.filter(user=user,status='approved',role='pharmacy').select_related('requested_ngo').first()
    if app and app.requested_ngo and app.requested_ngo.full_access:
        return 'pharmacy', app.requested_ngo
    return None, None
