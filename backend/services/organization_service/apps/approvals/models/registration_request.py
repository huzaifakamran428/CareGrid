import uuid
from django.db import models
from django.db.models import Q

class RegistrationRequest(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    requesting_ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT, null=True, blank=True, related_name='submitted_requests')
    applicant_type = models.CharField(max_length=40, choices=[(x, x.title()) for x in ('ngo', 'service_provider', 'sponsor')])
    status = models.CharField(max_length=40, default='pending', choices=[(x, x.title()) for x in ('pending', 'approved', 'rejected')])
    submitted_at = models.DateTimeField(auto_now_add=True)
    reviewed_by_reference_id = models.UUIDField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(null=True, blank=True)
    applicant_ngo = models.ForeignKey('organization_ngos.NGO', on_delete=models.PROTECT, null=True, blank=True, related_name='registration_requests')
    service_provider = models.ForeignKey('organization_ngos.ServiceProvider', on_delete=models.PROTECT, null=True, blank=True, related_name='registration_requests')
    sponsor = models.ForeignKey('organization_sponsors.Sponsor', on_delete=models.PROTECT, null=True, blank=True, related_name='registration_requests')

    class Meta:
        db_table = 'registration_requests'
        constraints = [
            models.CheckConstraint(condition=(Q(applicant_type='ngo', applicant_ngo__isnull=False, service_provider__isnull=True, sponsor__isnull=True) | Q(applicant_type='service_provider', applicant_ngo__isnull=True, service_provider__isnull=False, sponsor__isnull=True) | Q(applicant_type='sponsor', applicant_ngo__isnull=True, service_provider__isnull=True, sponsor__isnull=False)), name='ck_reg_applicant_xor'),
            models.CheckConstraint(condition=Q(applicant_type="ngo", requesting_ngo__isnull=True) | Q(applicant_type__in=["service_provider","sponsor"], requesting_ngo__isnull=False), name="ck_reg_selected_ngo"),
            models.CheckConstraint(condition=Q(status__in=['pending', 'approved', 'rejected']), name='ck_reg_status'),
            models.CheckConstraint(condition=~Q(status='rejected') | (Q(rejection_reason__isnull=False) & ~Q(rejection_reason='')), name='ck_reg_rejection_reason'),
            models.CheckConstraint(condition=Q(status='pending', reviewed_by_reference_id__isnull=True, reviewed_at__isnull=True) | Q(status__in=['approved', 'rejected'], reviewed_by_reference_id__isnull=False, reviewed_at__isnull=False), name='ck_reg_review_metadata'),
        ]
        indexes = [models.Index(fields=['status', 'submitted_at'], name='idx_reg_status_submitted')]
