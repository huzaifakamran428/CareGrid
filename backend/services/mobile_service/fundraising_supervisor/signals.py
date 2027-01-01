"""Wake enabled tenant scans after verified source-model saves.

These writes join the source transaction; rollback also rolls back the wake.
Bulk SQL updates do not emit signals; the periodic reconciliation is the backstop.
"""
from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone
from mobile_api.eligibility import today

from services.finance_service.apps.live_workflows.models import MonthlySubsidyBudget, VerifiedFundingNeed
from services.lab_service.apps.live_workflows.models import Booking
from services.pharmacy_service.apps.live_workflows.models import Prescription
from .models import AgentTenantConfig, AgentDecisionLog


@receiver(post_save, sender=MonthlySubsidyBudget, dispatch_uid="fs_budget_wake")
@receiver(post_save, sender=VerifiedFundingNeed, dispatch_uid="fs_need_wake")
@receiver(post_save, sender=Booking, dispatch_uid="fs_lab_quote_wake")
@receiver(post_save, sender=Prescription, dispatch_uid="fs_medicine_quote_wake")
def wake_verified_input(sender, instance, raw=False, using="default", **kwargs):
    if (raw or using != "default" or not getattr(settings, "CAREGRID_PORTAL_POSTGRES", False)
            or getattr(settings, "CAREGRID_SHARED_CORE", True)
            or not getattr(settings, "CAREGRID_INTEGRATED_ADMIN", False)):
        return
    month = getattr(instance, "month", getattr(instance, "funding_month", None))
    if not instance.ngo_id or month != today().replace(day=1):
        return
    now = timezone.now()
    # Conditional update coalesces bursts without postponing an already-due scan.
    ids = list(AgentTenantConfig.objects.filter(ngo_id=instance.ngo_id, enabled=True).values_list("pk", flat=True))
    for pk in ids:
        if AgentTenantConfig.objects.filter(pk=pk, enabled=True, next_scan_at__gt=now).update(next_scan_at=now):
            AgentDecisionLog.objects.create(config_id=pk, code="verified_input_changed", details={
                "source": sender.__name__, "month": str(month),
            })
