from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class Prescription(models.Model):
    subsidy = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    funding_month = models.DateField(null=True, blank=True)
    subsidy_rate = models.ForeignKey("finance_live.PersonalSubsidyRate", on_delete=models.PROTECT,
                                    null=True, blank=True, related_name="+")
    subsidy_rate_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    subsidy_cap_reason = models.CharField(max_length=80, blank=True)
    subsidy_released_at = models.DateTimeField(null=True, blank=True)
    beneficiary = user_field("prescriptions_sent")
    pharmacy = user_field("prescriptions_received")
    ngo = tenant_field()
    note = models.CharField(max_length=500, blank=True)
    document = models.BinaryField(editable=False)
    document_type = models.CharField(max_length=40)
    status = models.CharField(max_length=20, default='submitted')
    scan_text = models.TextField(blank=True)
    pharmacy_note = models.CharField(max_length=500, blank=True)
    quoted_amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
