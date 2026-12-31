from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True
    dependencies = [migrations.swappable_dependency(settings.AUTH_USER_MODEL), ("mobile_api", "0016_eligibility_and_food_need"), ("finance_live", "0014_financial_need_provenance"), ("lab_live", "0003_sprint3_subsidy_funding"), ("pharmacy_live", "0003_sprint3_subsidy_funding")]
    operations = [
        migrations.CreateModel(
            name="QuoteDemand",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ngo", models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')),
                ("beneficiary", models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')),
                ("booking", models.OneToOneField('lab_live.Booking', on_delete=models.PROTECT, null=True, blank=True, related_name='+')),
                ("prescription", models.OneToOneField('pharmacy_live.Prescription', on_delete=models.PROTECT, null=True, blank=True, related_name='+')),
                ("rate", models.ForeignKey('finance_live.PersonalSubsidyRate', on_delete=models.PROTECT, null=True, blank=True, related_name='+')),
                ("month", models.DateField()),
                ("price", models.DecimalField(max_digits=12, decimal_places=2)),
                ("requested", models.DecimalField(max_digits=12, decimal_places=2)),
                ("reserved", models.DecimalField(max_digits=12, decimal_places=2)),
                ("rate_percent", models.DecimalField(max_digits=5, decimal_places=2)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "indexes": [models.Index(fields=['ngo', 'month'], name='fi_quote_scope_idx')],
                "constraints": [models.CheckConstraint(condition=models.Q(booking__isnull=False, prescription__isnull=True) | models.Q(booking__isnull=True, prescription__isnull=False), name='fi_quote_one_source'), models.CheckConstraint(condition=models.Q(reserved__gte=0, requested__gte=models.F('reserved'), price__gte=models.F('requested')), name='fi_quote_amounts'), models.CheckConstraint(condition=models.Q(month__day=1), name='fi_quote_month')],
            },
        ),
        migrations.CreateModel(
            name="FinancialSnapshot",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ngo", models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')),
                ("need", models.ForeignKey('finance_live.VerifiedFundingNeed', on_delete=models.PROTECT, null=True, blank=True, related_name='+')),
                ("month", models.DateField()),
                ("committed", models.DecimalField(max_digits=12, decimal_places=2)),
                ("eligible_unfunded", models.DecimalField(max_digits=12, decimal_places=2)),
                ("manual_need", models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)),
                ("effective_need", models.DecimalField(max_digits=12, decimal_places=2)),
                ("authorized_budget", models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)),
                ("shortfall", models.DecimalField(max_digits=12, decimal_places=2, null=True, blank=True)),
                ("priority", models.PositiveSmallIntegerField(default=0)),
                ("blocked", models.BooleanField(default=False)),
                ("fingerprint", models.CharField(max_length=64)),
                ("metrics", models.JSONField(default=dict)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "indexes": [models.Index(fields=['ngo', 'month', '-id'], name='fi_snapshot_scope_idx')],
                "constraints": [models.CheckConstraint(condition=models.Q(month__day=1, priority__lte=100), name='fi_snapshot_valid')],
            },
        ),
        migrations.CreateModel(
            name="ReceiptReconciliation",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("ngo", models.ForeignKey('mobile_api.RegistrationApplication', on_delete=models.PROTECT, related_name='+')),
                ("budget", models.ForeignKey('finance_live.MonthlySubsidyBudget', on_delete=models.PROTECT, related_name='+')),
                ("recorded_by", models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='+')),
                ("reference_digest", models.CharField(max_length=64, unique=True)),
                ("month", models.DateField()),
                ("amount", models.DecimalField(max_digits=12, decimal_places=2)),
                ("received_at", models.DateField()),
                ("disposition", models.CharField(max_length=20, choices=[('already_budgeted', 'Already budgeted'), ('added_to_budget', 'Added to budget')])),
                ("before_amount", models.DecimalField(max_digits=12, decimal_places=2)),
                ("after_amount", models.DecimalField(max_digits=12, decimal_places=2)),
                ("before_version", models.DateTimeField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
            ],
            options={
                "indexes": [models.Index(fields=['ngo', 'month'], name='fi_receipt_scope_idx')],
                "constraints": [models.CheckConstraint(condition=models.Q(amount__gt=0, month__day=1, before_amount__gte=0), name='fi_receipt_valid'), models.CheckConstraint(condition=models.Q(disposition='already_budgeted', after_amount=models.F('before_amount')) | models.Q(disposition='added_to_budget', after_amount=models.F('before_amount') + models.F('amount')), name='fi_receipt_disposition')],
            },
        ),
    ]
