from django.conf import settings
from .models import Beneficiary, RegistrationApplication
from . import core

def mobile_role(user):
    if not user or not user.is_active or user.is_staff or user.is_superuser:
        return None
    if settings.CAREGRID_SHARED_CORE:
        return "beneficiary" if core.active_record(core.linked_snapshot(user)) else None
    if Beneficiary.objects.filter(user=user,account_status="active").exists():
        return "beneficiary"
    return RegistrationApplication.objects.filter(user=user,status="approved",role__in=["restaurant","sponsor"]).values_list("role",flat=True).first()
