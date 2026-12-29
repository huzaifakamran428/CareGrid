import uuid

from django.conf import settings
from django.db import models

from mobile_api.workflow_fields import tenant_field, user_field


class Donation(models.Model):
    sponsor = user_field()
    ngo = tenant_field()
    category = models.CharField(max_length=60)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    note = models.CharField(max_length=500, blank=True)
    status = models.CharField(max_length=20, default='pledged')
    receipt = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)



class PersonalSubsidyRate(models.Model):

    class Status(models.TextChoices):
        ACTIVE = 'active', 'Active'
        SUSPENDED = 'suspended', 'Suspended'

    ngo = tenant_field()

    beneficiary = models.ForeignKey(
        'mobile_api.Beneficiary',
        on_delete=models.PROTECT,
        related_name='personal_subsidy_rates',
    )

    percentage = models.DecimalField(
        max_digits=5,
        decimal_places=2,
    )

    status = models.CharField(
        max_length=16,
        choices=Status.choices,
        default=Status.ACTIVE,
    )

    effective_from = models.DateTimeField()

    effective_until = models.DateTimeField(
        null=True,
        blank=True,
    )

    reason = models.CharField(max_length=500)

    recorded_by = user_field()

    closed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        null=True,
        blank=True,
        related_name='+',
    )

    closed_at = models.DateTimeField(
        null=True,
        blank=True,
    )

    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-effective_from', '-pk']

        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    percentage__gte=0,
                    percentage__lte=100,
                ),
                name='finance_personal_rate_range',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(effective_until__isnull=True) |
                    models.Q(effective_until__gt=models.F('effective_from'))
                ),
                name='finance_rate_valid_period',
            ),
            models.CheckConstraint(
                condition=models.Q(
                    status__in=['active', 'suspended']
                ),
                name='finance_rate_valid_status',
            ),
            models.CheckConstraint(
                condition=(
                    models.Q(
                        closed_by__isnull=True,
                        closed_at__isnull=True,
                    ) |
                    models.Q(
                        closed_by__isnull=False,
                        closed_at__isnull=False,
                        effective_until__isnull=False,
                    )
                ),
                name='finance_rate_closure_pair',
            ),
            models.UniqueConstraint(
                fields=['ngo', 'beneficiary', 'effective_from'],
                name='finance_rate_unique_start',
            ),
            models.UniqueConstraint(
                fields=['ngo', 'beneficiary'],
                condition=models.Q(effective_until__isnull=True),
                name='finance_rate_single_open_period',
            ),
        ]

        indexes = [
            models.Index(
                fields=['ngo', 'beneficiary', 'effective_from'],
                name='finance_rate_lookup_idx',
            ),
        ]


class MonthlySubsidyBudget(models.Model):
    """Explicitly authorized funds; donation pledges never become verified cash."""
    ngo = tenant_field()
    month = models.DateField()
    amount = models.DecimalField(max_digits=12,decimal_places=2)
    approved_by = user_field()
    approved_at = models.DateTimeField(auto_now=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=["ngo","month"],name="finance_ngo_month_budget_unique"),
            models.CheckConstraint(condition=models.Q(amount__gte=0),name="finance_budget_nonnegative"),
        ]
