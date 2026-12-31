"""Shared PKR subsidy accounting; original booking/prescription rows remain the ledger."""
from decimal import Decimal, ROUND_HALF_UP
from django.db import transaction
from django.db.models import Sum
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from mobile_api.eligibility import LOCAL, cases
from mobile_api.models import RegistrationApplication, NgoAdministrator
from mobile_api.workflow_common import require, audit
from services.lab_service.apps.live_workflows.models import Booking
from services.pharmacy_service.apps.live_workflows.models import Prescription
from services.finance_service.apps.live_workflows.models import MonthlySubsidyBudget
from services.finance_service.apps.live_workflows.rate_periods import current_rate

ZERO=Decimal("0.00")
CENT=Decimal("0.01")

def lock_scope(ctx):
    ngo=RegistrationApplication.objects.select_for_update().get(pk=ctx.ngo.pk)
    if not ngo.full_access or ngo.membership_access_version!=ctx.ngo.membership_access_version:
        raise ValidationError("Renew NGO service access.")
    return ngo

def usage(ngo,month,*,beneficiary=None,exclude_booking=None,exclude_prescription=None):
    scope=dict(ngo=ngo,funding_month=month)
    if beneficiary is not None: scope["beneficiary"]=beneficiary
    labs=Booking.objects.filter(**scope,status__in=["requested","approved","completed"])
    meds=Prescription.objects.filter(**scope,status__in=["reviewed","dispensed"])
    if exclude_booking is not None: labs=labs.exclude(pk=exclude_booking)
    if exclude_prescription is not None: meds=meds.exclude(pk=exclude_prescription)
    return sum((q.aggregate(total=Sum("subsidy"))["total"] or ZERO for q in (labs,meds)),ZERO)

def allowance(beneficiary,ngo,*,exclude_booking=None,exclude_prescription=None,month=None):
    if beneficiary.ngo_reference!=str(ngo.pk):
        raise ValidationError("Beneficiary belongs to another NGO.")
    month=month or timezone.localdate(timezone=LOCAL).replace(day=1)
    exclude=dict(exclude_booking=exclude_booking,exclude_prescription=exclude_prescription)
    used=usage(ngo,month,beneficiary=beneficiary.user,**exclude)
    total_used=usage(ngo,month,**exclude)
    budget=MonthlySubsidyBudget.objects.filter(ngo=ngo,month=month).first()
    funds=max(ZERO,(budget.amount if budget else ZERO)-total_used)
    rate=current_rate(ngo,beneficiary)
    eligible=cases(ngo,[beneficiary])[beneficiary.pk].eligible
    active=rate and rate.status=="active" and eligible
    lab_percent=rate.percent_for("lab") if active else ZERO
    medicine_percent=rate.percent_for("medicine") if active else ZERO
    return dict(month=month,limit=beneficiary.monthly_limit,used=used,
                balance=max(ZERO,beneficiary.monthly_limit-used),
                funds=funds,lab_percent=lab_percent,medicine_percent=medicine_percent,
                rate_id=rate.pk if rate else None,rate_percent=medicine_percent,eligible=eligible)

def quote(plan,price,kind):
    price=Decimal(str(price))
    if not price.is_finite() or price<ZERO: raise ValidationError("Invalid charge.")
    if kind=="food":
        if price!=ZERO: raise ValidationError("Donated food must cost zero.")
        return dict(subsidy=ZERO,due=ZERO,reason="free_donation")
    if kind not in ("lab","medicine"): raise ValidationError("Unsupported charge category.")
    nominal=(price*plan[kind+"_percent"]/100).quantize(CENT,rounding=ROUND_HALF_UP)
    value=min(nominal,plan["balance"],plan["funds"])
    reason="rate"
    if value<nominal: reason="allowance" if plan["balance"]<=plan["funds"] else "funds"
    if not plan["eligible"]: reason="eligibility"
    elif plan["rate_id"] is None: reason="unassigned_rate"
    return dict(subsidy=value,due=price-value,reason=reason)

def discount(plan,price,kind):
    return quote(plan,price,kind)["subsidy"]

def record_quote(obj,plan,price,kind):
    detail=quote(plan,price,kind)
    obj.subsidy=detail["subsidy"]
    obj.funding_month=plan["month"]
    obj.subsidy_rate_id=plan["rate_id"]
    obj.subsidy_rate_percent=plan[kind+"_percent"]
    obj.subsidy_cap_reason=detail["reason"]
    from financial_intelligence.capture import tag_quote
    tag_quote(obj, plan, price, kind)

def confirm_quote(obj,person,ngo,kind,price):
    # Preserve old bookings' historical amounts; no fabricated rate version.
    if obj.subsidy_rate_percent is None: return
    exclude=dict(exclude_booking=obj.pk) if kind=="lab" else dict(exclude_prescription=obj.pk)
    plan=allowance(person,ngo,month=obj.funding_month,**exclude)
    if (plan["rate_id"]!=obj.subsidy_rate_id or plan[kind+"_percent"]!=obj.subsidy_rate_percent
            or discount(plan,price,kind)!=obj.subsidy):
        raise ValidationError("Subsidy quote changed. Cancel and obtain a fresh quote.")

def release_unused(obj):
    if obj.subsidy_released_at is None:
        obj.subsidy_released_at=timezone.now()
    # The immutable amount is retained; cancelled/rejected rows are
    # excluded from both used allowance and authorized fund usage.

@transaction.atomic
def authorize_budget(ctx,month,amount):
    require(ctx,"ngo",write=True)
    ngo=lock_scope(ctx)
    if not NgoAdministrator.objects.filter(ngo=ngo,user=ctx.user).exists():
        raise ValidationError("NGO administrator required.")
    amount=Decimal(str(amount))
    if not amount.is_finite() or amount<ZERO or amount!=amount.quantize(CENT) or month.day!=1:
        raise ValidationError("Enter a valid month and PKR amount.")
    if amount<usage(ngo,month):
        raise ValidationError("Budget cannot be below committed usage.")
    row,_=MonthlySubsidyBudget.objects.update_or_create(ngo=ngo,month=month,
        defaults=dict(amount=amount,approved_by=ctx.user))
    audit(ctx,"subsidy.budget.authorize",row)
    return row
