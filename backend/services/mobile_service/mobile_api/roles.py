from .models import Beneficiary, RegistrationApplication

def mobile_role(user):
    if not user or not user.is_active or user.is_staff or user.is_superuser:
        return None
    if Beneficiary.objects.filter(user=user,account_status="active").exists():
        return "beneficiary"
    return RegistrationApplication.objects.filter(user=user,status="approved",role__in=["restaurant","sponsor"]).values_list("role",flat=True).first()
