import uuid
from django.db import models
from django.db.models import Q, F
from django.utils import timezone

class BeneficiaryApplication(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    beneficiary = models.ForeignKey('beneficiary_beneficiaries.Beneficiary', on_delete=models.PROTECT)
    reference_number = models.TextField(unique=True)
    employment_status = models.CharField(max_length=40)
    monthly_income = models.DecimalField(max_digits=14, decimal_places=2)
    household_size = models.PositiveIntegerField()
    assistance_reason = models.TextField()
    submission_date = models.DateField(default=timezone.localdate)
    application_status = models.CharField(max_length=40, default='pending')
    reviewed_by_reference_id = models.UUIDField(null=True, blank=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)
    rejection_reason = models.TextField(null=True, blank=True)

    class Meta:
        db_table = 'beneficiary_applications'
        constraints = [
            models.CheckConstraint(condition=Q(monthly_income__gte=0, household_size__gt=0), name='ck_bapp_income'),
            models.CheckConstraint(condition=Q(application_status__in=['pending','approved','rejected']), name='ck_bapp_status'),
            models.CheckConstraint(condition=~Q(application_status='rejected')|(Q(rejection_reason__isnull=False)&~Q(rejection_reason='')), name='ck_bapp_reason'),
            models.CheckConstraint(condition=Q(application_status='pending',reviewed_at__isnull=True,reviewed_by_reference_id__isnull=True)|Q(application_status__in=['approved','rejected'],reviewed_at__isnull=False,reviewed_by_reference_id__isnull=False), name='ck_bapp_review'),
        ]
