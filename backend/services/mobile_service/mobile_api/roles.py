from django.conf import settings
from django.core.exceptions import ValidationError
from .models import Beneficiary, RegistrationApplication
from . import core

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
