"""Shared monthly allowance for the integrated portal, in PKR."""
from decimal import Decimal, ROUND_HALF_UP

from django.db.models import Sum
from django.utils import timezone

from services.lab_service.apps.live_workflows.models import Booking
from services.pharmacy_service.apps.live_workflows.models import Prescription


def allowance(beneficiary, ngo, *, exclude_booking=None):
    """Call after locking the beneficiary for mutations. Released requests cost zero."""
    month = timezone.localdate().replace(day=1)
    scope = dict(beneficiary=beneficiary.user, ngo=ngo, funding_month=month)
    labs = Booking.objects.filter(**scope, status__in=['requested', 'approved', 'completed'])
    if exclude_booking is not None:
        labs = labs.exclude(pk=exclude_booking)
    meds = Prescription.objects.filter(**scope, status__in=['reviewed', 'dispensed'])
    used = sum(q.aggregate(total=Sum('subsidy'))['total'] or Decimal('0.00') for q in (labs, meds))
    return {
        'month': month,
        'limit': beneficiary.monthly_limit, 'used': used,
        'lab_percent': beneficiary.lab_percent,
        'medicine_percent': beneficiary.medicine_percent,
        'balance': max(Decimal('0.00'), beneficiary.monthly_limit - used),
    }


def discount(plan, price, kind):
    reduction = (price * plan[kind + '_percent'] / 100).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return min(reduction, plan['balance'])
