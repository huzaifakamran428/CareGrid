from django.db.models import Q
from django.utils import timezone

from .models import PersonalSubsidyRate


def current_rate(ngo, beneficiary, at=None):
    if beneficiary.ngo_reference != str(ngo.pk):
        return None

    at = at or timezone.now()

    return PersonalSubsidyRate.objects.filter(
        ngo=ngo,
        beneficiary=beneficiary,
        effective_from__lte=at,
    ).filter(
        Q(effective_until__isnull=True) |
        Q(effective_until__gt=at)
    ).order_by('-effective_from', '-pk').first()


def rate_summary(ngo, beneficiary, at=None):
    at = at or timezone.now()

    if beneficiary.ngo_reference != str(ngo.pk):
        return {'status': 'unassigned', 'percentage': None}

    rate = current_rate(ngo, beneficiary, at)

    if rate is None:
        prior_rate = PersonalSubsidyRate.objects.filter(
            ngo=ngo,
            beneficiary=beneficiary,
            effective_until__lte=at,
        ).exists()

        return {
            'status': 'expired' if prior_rate else 'unassigned',
            'percentage': None,
        }

    return {
        'status': rate.status,
        'percentage': rate.percentage,
        'medicine_percentage': rate.percent_for('medicine'),
        'lab_percentage': rate.percent_for('lab'),
        'effective_from': rate.effective_from,
        'effective_until': rate.effective_until,
    }
