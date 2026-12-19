"""Read the signed-in beneficiary's overview without fetching medical file bytes."""
from django.db.models import F
from rest_framework.exceptions import PermissionDenied

from services.lab_service.apps.live_workflows.models import Booking
from services.notification_service.apps.live_workflows.models import Notice
from services.pharmacy_service.apps.live_workflows.models import Prescription
from .models import RegistrationApplication
from .workflow_common import context
from .welfare import allowance


def overview(beneficiary):
    user = beneficiary.user
    data = {'unread': Notice.objects.filter(recipient=user, read=False).count()}
    application = RegistrationApplication.objects.filter(user=user, role='beneficiary').first()
    if application:
        data['application'] = {
            'id': str(application.pk), 'status': application.status,
            'decision': application.decision_reason, 'submitted': application.created_at,
            'reviewed': application.reviewed_at,
            'documents': list(application.documents.order_by('kind').values('kind', 'filename')),
        }
    try:
        ctx = context(user)
    except PermissionDenied:
        # An older standalone SQLite account may have no active tenant.
        return data
    if ctx.role != 'beneficiary':
        return data
    from .eligibility import cases
    data['eligibility'] = cases(ctx.ngo, [beneficiary])[beneficiary.pk].summary()
    data['welfare'] = allowance(beneficiary, ctx.ngo)
    scope = dict(beneficiary=user, ngo=ctx.ngo)
    data['prescription'] = Prescription.objects.filter(**scope).exclude(
        status='cancelled').order_by('-created_at', '-pk').values(
            'id', 'status', 'created_at', 'quoted_amount', 'subsidy',
            pharmacy_name=F('pharmacy__registrationapplication__full_name')).first()
    data['report'] = Booking.objects.filter(**scope, status='completed').exclude(
        report_type='').order_by('-test__starts_at', '-pk').values(
            'id', name=F('test__name'), starts_at=F('test__starts_at'),
            lab_name=F('test__lab__registrationapplication__full_name')).first()
    return data
