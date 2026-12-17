from django.contrib import admin
from django.conf import settings
from .models import Beneficiary, MobileSession, EmailChallenge

@admin.register(Beneficiary)
class BeneficiaryAdmin(admin.ModelAdmin):
    list_display = ("id", "full_name", "ngo_name", "account_status", "card_status", "monthly_limit", "lab_percent", "medicine_percent")
    search_fields = ("full_name", "user__email", "digital_id")
    list_filter = ("account_status", "card_status")
    readonly_fields = ("updated_at",)

    def has_module_permission(self, request):
        return not settings.CAREGRID_SHARED_CORE and request.user.is_superuser

    def has_view_permission(self, request, obj=None):
        return not settings.CAREGRID_SHARED_CORE and request.user.is_superuser

    def has_add_permission(self, request):
        return not settings.CAREGRID_SHARED_CORE and request.user.is_superuser

    def has_change_permission(self, request, obj=None):
        return not settings.CAREGRID_SHARED_CORE and request.user.is_superuser

    def has_delete_permission(self, request, obj=None):
        return not settings.CAREGRID_SHARED_CORE and request.user.is_superuser

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        if obj.account_status != "active":
            MobileSession.objects.filter(user=obj.user).delete()
            EmailChallenge.objects.filter(user=obj.user, consumed=False).update(consumed=True)

from .models import SupportComplaint

@admin.register(SupportComplaint)
class SupportComplaintAdmin(admin.ModelAdmin):
    list_display = ('reference', 'category', 'status', 'created_at')
    list_filter = ('status', 'category')
    readonly_fields = ('reference', 'user', 'category', 'subject', 'description', 'service_reference', 'created_at')
    def has_add_permission(self, request):
        return False
    def has_delete_permission(self, request, obj=None):
        return False
    def has_view_permission(self, request, obj=None):
        return request.user.is_superuser
    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser
    def has_module_permission(self, request):
        return request.user.is_superuser
