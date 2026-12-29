import uuid
from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class LabTest(models.Model):
    lab = user_field()
    ngo = tenant_field()
    name = models.CharField(max_length=160)
    category = models.CharField(max_length=32, default='Other')
    turnaround = models.CharField(max_length=80, blank=True)
    instructions = models.CharField(max_length=500, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2)
    starts_at = models.DateTimeField()
    capacity = models.PositiveIntegerField(default=1)
    enabled = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

class Booking(models.Model):
    request_key = models.UUIDField(null=True, blank=True, unique=True)
    subsidy = models.DecimalField(max_digits=10, decimal_places=2, default=0)
    funding_month = models.DateField(null=True, blank=True)
    subsidy_rate = models.ForeignKey("finance_live.PersonalSubsidyRate", on_delete=models.PROTECT,
                                    null=True, blank=True, related_name="+")
    subsidy_rate_percent = models.DecimalField(max_digits=5, decimal_places=2, null=True, blank=True)
    subsidy_cap_reason = models.CharField(max_length=80, blank=True)
    subsidy_released_at = models.DateTimeField(null=True, blank=True)
    test = models.ForeignKey(LabTest, on_delete=models.PROTECT, related_name='bookings')
    beneficiary = user_field()
    ngo = tenant_field()
    price = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=20, default='requested')
    report = models.BinaryField(null=True, editable=False)
    report_type = models.CharField(max_length=40, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
