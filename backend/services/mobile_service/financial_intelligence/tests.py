"""Synthetic regression cases for the final combined PostgreSQL test run."""
from datetime import timedelta
from decimal import Decimal
from types import SimpleNamespace
from unittest.mock import patch
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings, tag
from django.utils import timezone
from rest_framework.exceptions import ValidationError

from mobile_api import test_fundraising_a1 as fixture
from mobile_api.models import Beneficiary
from mobile_api.welfare import authorize_budget, record_quote, release_unused
from services.finance_service.apps.live_workflows.fundraising import analyze_gap, funding_summary
from services.finance_service.apps.live_workflows.models import Donation, PersonalSubsidyRate, VerifiedFundingNeed
from services.lab_service.apps.live_workflows.models import LabTest, Booking
from .engine import refresh, forecast, month_offset, serialize
from .models import QuoteDemand, FinancialSnapshot, ReceiptReconciliation
from .receipts import reconcile

D = Decimal


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False, CAREGRID_PORTAL_POSTGRES=True)
@tag("postgresql")
class FinancialIntelligenceTests(TestCase):
    make_ngo = fixture.FundraisingFoundationTests.make_ngo
    need = fixture.FundraisingFoundationTests.need
    setUp = fixture.FundraisingFoundationTests.setUp

    def test_eligible_unfunded_quotes_and_monthly_cap(self):
        from fundraising_supervisor import supervisor
        from fundraising_supervisor.models import AgentTenantConfig
        ngo = self.ctx.ngo
        config = supervisor.enable(ngo.pk, self.ctx.user.pk)
        foreign = supervisor.enable(self.foreign.ngo.pk, self.foreign.user.pk)
        authorize_budget(self.ctx, self.month, D("0.00"))
        later = timezone.now()+timedelta(minutes=30)
        AgentTenantConfig.objects.filter(pk__in=[config.pk, foreign.pk]).update(next_scan_at=later)
        user = get_user_model().objects.create_user(username="beneficiary_" + uuid4().hex)
        person = Beneficiary.objects.create(user=user, ngo_reference=str(ngo.pk), ngo_name="Synthetic",
            full_name="Synthetic beneficiary", monthly_limit=D("1000.00"))
        rate = PersonalSubsidyRate.objects.create(ngo=ngo, beneficiary=person, percentage=D("100.00"),
            effective_from=timezone.now()-timedelta(days=1), recorded_by=self.ctx.user, reason="Synthetic")
        test = LabTest.objects.create(lab=self.ctx.user, ngo=ngo, name="Synthetic lab", price=D("1000.00"),
                                      starts_at=timezone.now()+timedelta(days=1))
        plan = dict(month=self.month, eligible=True, rate_id=rate.pk, lab_percent=D("100"),
                    balance=D("1000.00"), funds=D("0.00"))
        for _ in range(2):
            booking = Booking(ngo=ngo, beneficiary=user, test=test, price=D("1000.00"))
            record_quote(booking, plan, booking.price, "lab")
            booking.save()
        self.assertEqual(QuoteDemand.objects.count(), 2)
        config.refresh_from_db()
        foreign.refresh_from_db()
        self.assertLessEqual(config.next_scan_at, timezone.now())
        self.assertEqual(foreign.next_scan_at, later)
        with patch("financial_intelligence.engine.cases", return_value={person.pk: SimpleNamespace(eligible=True)}):
            row = refresh(self.ctx)
            self.assertEqual(row.eligible_unfunded, D("1000.00"))
            self.assertEqual(row.shortfall, D("1000.00"))
            self.assertEqual(row.need.source_kind, "ledger_reconciled")
            self.assertIsNone(row.need.verified_by)
            self.assertEqual(refresh(self.ctx).pk, row.pk)
            self.assertEqual(VerifiedFundingNeed.objects.count(), 1)
            gap = analyze_gap(self.ctx, row.need_id)
            self.assertTrue(funding_summary(self.ctx, gap.pk)["campaign_recommended"])
            for booking in Booking.objects.filter(ngo=ngo):
                booking.status = "cancelled"
                release_unused(booking)
                booking.save()
            self.assertFalse(funding_summary(self.ctx, gap.pk)["current"])
            self.assertEqual(refresh(self.ctx).shortfall, D("0.00"))
        self.assertEqual(refresh(self.foreign).effective_need, D("0.00"))

    def test_no_pledges_as_cash_manual_floor_and_idempotency(self):
        authorize_budget(self.ctx, self.month, D("20000"))
        self.need()
        Donation.objects.create(sponsor=self.ctx.user, ngo=self.ctx.ngo, category="financial",
                                amount=D("10000"), status="acknowledged")
        row = refresh(self.ctx)
        self.assertEqual(row.shortfall, D("10000"))
        self.assertEqual(serialize(row)["available_budget"], "20000.00")
        self.assertEqual(serialize(row)["financial_status"], "funding_gap")
        self.assertEqual(row.need.source_kind, "officer_attested")
        self.assertEqual(refresh(self.ctx).pk, row.pk)
        self.assertEqual(FinancialSnapshot.objects.filter(ngo=self.ctx.ngo).count(), 1)

    def test_settlement_requires_confirmation_and_no_duplicate_credit(self):
        budget = authorize_budget(self.ctx, self.month, D("20000"))
        self.need()
        args = dict(reference="SYNTHETIC-001", amount="5000.00", received_at=str(self.month),
                    month=str(self.month), disposition="added_to_budget", expected_budget="20000.00",
                    expected_budget_version=budget.approved_at.isoformat(), confirmed_settled=True, confirmed_allocation=True)
        with self.assertRaises(ValidationError):
            reconcile(self.ctx, **dict(args, confirmed_settled=False))
        receipt = reconcile(self.ctx, **args)
        self.assertEqual(reconcile(self.ctx, **args).pk, receipt.pk)
        self.assertEqual(ReceiptReconciliation.objects.count(), 1)
        self.assertEqual(refresh(self.ctx).shortfall, D("5000.00"))
        with self.assertRaises(ValidationError):
            reconcile(self.ctx, **dict(args, amount="6000.00"))

    def test_forecast_is_advisory_and_not_created_from_unknown_months(self):
        self.assertEqual(forecast(self.ctx.ngo)["confidence"], "insufficient_history")
        self.need(month=month_offset(self.month,-1), amount="12000.00")
        self.need(month=month_offset(self.month,-2), amount="20000.00")
        result = forecast(self.ctx.ngo)
        self.assertEqual(result["estimated_need"], "15200.00")
        self.assertTrue(result["advisory_only"])
        self.assertEqual(VerifiedFundingNeed.objects.count(), 2)
