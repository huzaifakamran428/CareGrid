"""Capture uncapped demand at authoritative quote time and wake the bounded scanner."""
from decimal import Decimal, ROUND_HALF_UP
from django.conf import settings
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api.eligibility import today
from mobile_api.models import Beneficiary, EligibilityReview
from services.lab_service.apps.live_workflows.models import Booking
from services.pharmacy_service.apps.live_workflows.models import Prescription
from services.finance_service.apps.live_workflows.models import PersonalSubsidyRate, SocialDonationEvidence
from fundraising_supervisor.models import AgentTenantConfig, AgentDecisionLog
from .models import QuoteDemand, ReceiptReconciliation

ZERO = Decimal("0.00")
CENT = Decimal("0.01")


def portal_enabled():
    return (getattr(settings, "CAREGRID_PORTAL_POSTGRES", False)
            and getattr(settings, "CAREGRID_INTEGRATED_ADMIN", False)
            and not getattr(settings, "CAREGRID_SHARED_CORE", True))


def tag_quote(obj, plan, price, kind):
    if not portal_enabled() or kind not in ("lab", "medicine"):
        return
    nominal = (Decimal(str(price)) * plan[kind+"_percent"] / 100).quantize(CENT, rounding=ROUND_HALF_UP)
    requested = min(nominal, plan["balance"]) if plan["eligible"] and plan["rate_id"] else ZERO
    obj._fi_quote = dict(ngo_id=obj.ngo_id, beneficiary_id=obj.beneficiary_id, month=plan["month"],
                         price=Decimal(str(price)), requested=requested, reserved=obj.subsidy,
                         rate_id=plan["rate_id"], rate_percent=plan[kind+"_percent"])


def wake(ngo_id, code):
    if not ngo_id or not portal_enabled():
        return
    now = timezone.now()
    for pk in AgentTenantConfig.objects.filter(ngo_id=ngo_id, enabled=True, next_scan_at__gt=now).values_list("pk", flat=True):
        if AgentTenantConfig.objects.filter(pk=pk, enabled=True, next_scan_at__gt=now).update(next_scan_at=now):
            AgentDecisionLog.objects.create(config_id=pk, code="financial_source_changed", details={"source": code})


@receiver(post_save, sender=Booking, dispatch_uid="fi_booking")
@receiver(post_save, sender=Prescription, dispatch_uid="fi_prescription")
def save_source(sender, instance, raw=False, using="default", **kwargs):
    if raw or using != "default" or not portal_enabled():
        return
    data = getattr(instance, "_fi_quote", None)
    if data is not None:
        # A quote must be persisted in the same transaction as its source.
        field = "booking" if sender is Booking else "prescription"
        row, created = QuoteDemand.objects.get_or_create(**{field+"_id": instance.pk}, defaults=data)
        if not created and any(getattr(row, key) != value for key, value in data.items()):
            raise ValidationError("Recorded quote evidence cannot be replaced.")
        del instance._fi_quote
    if instance.funding_month == today().replace(day=1):
        wake(instance.ngo_id, sender.__name__)


@receiver(post_delete, sender=Booking, dispatch_uid="fi_booking_deleted")
@receiver(post_delete, sender=Prescription, dispatch_uid="fi_prescription_deleted")
def delete_source(sender, instance, using="default", **kwargs):
    if using == "default" and instance.funding_month == today().replace(day=1):
        wake(instance.ngo_id, sender.__name__)


@receiver(post_save, sender=PersonalSubsidyRate, dispatch_uid="fi_rate")
@receiver(post_save, sender=EligibilityReview, dispatch_uid="fi_eligibility")
@receiver(post_save, sender=ReceiptReconciliation, dispatch_uid="fi_receipt")
def wake_direct(sender, instance, raw=False, using="default", **kwargs):
    if not raw and using == "default":
        wake(instance.ngo_id, sender.__name__)


@receiver(post_save, sender=Beneficiary, dispatch_uid="fi_beneficiary")
def wake_beneficiary(sender, instance, raw=False, using="default", **kwargs):
    if not raw and using == "default" and instance.ngo_reference and portal_enabled():
        from mobile_api.models import RegistrationApplication
        from django.core.exceptions import ValidationError as DjangoValidationError
        try:
            ngo = RegistrationApplication.objects.filter(pk=instance.ngo_reference).values_list("pk", flat=True).first()
        except (DjangoValidationError, ValueError):
            return
        wake(ngo, "Beneficiary")


@receiver(post_save, sender=SocialDonationEvidence, dispatch_uid="fi_social_receipt")
def wake_social(sender, instance, raw=False, using="default", **kwargs):
    if not raw and using == "default" and portal_enabled():
        wake(instance.publication.run.gap.need.ngo_id, "SocialDonationEvidence")
