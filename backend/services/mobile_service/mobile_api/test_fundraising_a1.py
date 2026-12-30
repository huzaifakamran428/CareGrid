"""CAR-310 A1 verification with synthetic NGO records."""

from datetime import timedelta
from decimal import Decimal
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.db import connection
from django.test import TestCase, tag

from rest_framework.exceptions import (
    NotFound,
    PermissionDenied,
    ValidationError,
)

from mobile_api.eligibility import today
from mobile_api.models import (
    RegistrationApplication,
    NgoAdministrator,
)
from mobile_api.workflow_common import Context
from mobile_api.welfare import authorize_budget

from services.finance_service.apps.live_workflows.models import (
    Donation,
    VerifiedFundingNeed,
    FundingGap,
)

from services.finance_service.apps.live_workflows.fundraising import (
    record_verified_need,
    analyze_gap,
    funding_summary,
)


@tag("postgresql")
class FundraisingFoundationTests(TestCase):

    def setUp(self):

        self.assertEqual(connection.vendor, "postgresql")

        self.month = today().replace(day=1)

        self.ctx = self.make_ngo("first")
        self.foreign = self.make_ngo("second")

    def make_ngo(self, label):

        user = get_user_model().objects.create_user(
            username=label + "_" + uuid4().hex[:12],
        )

        ngo = RegistrationApplication.objects.create(
            user=user,
            role="ngo",
            full_name="Synthetic NGO " + label,
            phone="03000000000",
            address="Synthetic fixture",
            status="approved",
            membership_plan="annual",
            membership_started_on=today(),
            membership_expires_on=today() + timedelta(days=90),
        )

        NgoAdministrator.objects.create(
            ngo=ngo,
            user=user,
            created_by=user,
        )

        return Context(user, "ngo", ngo, True)

    def need(self, **changes):

        values = {
            "month": self.month,
            "amount": "30000.00",
            "evidence_reference": "SYNTHETIC-FINANCE-001",
            "request_key": uuid4(),
            "confirmed": True,
        }

        values.update(changes)

        return record_verified_need(self.ctx, **values)

    def test_verified_funding_gap(self):

        authorize_budget(self.ctx, self.month, Decimal("20000"))

        need = self.need()

        gap = analyze_gap(self.ctx, need.pk)

        self.assertEqual(gap.shortfall, Decimal("10000.00"))

        result = funding_summary(self.ctx, gap.pk)

        self.assertTrue(result["campaign_recommended"])
        self.assertTrue(result["current"])
        self.assertEqual(result["shortfall"], "10000.00")

        print("PASS: Verified PKR 10,000 funding gap")

    def test_requires_human_verification(self):

        with self.assertRaises(ValidationError):
            self.need(confirmed=False)

        self.assertEqual(VerifiedFundingNeed.objects.count(), 0)

        print("PASS: Unverified requirement rejected")

    def test_invalid_amounts(self):

        for amount in ["-1", "NaN", "Infinity", "12.345", "10000000000"]:
            with self.subTest(amount=amount):
                with self.assertRaises(ValidationError):
                    self.need(amount=amount)

        print("PASS: Invalid PKR amounts rejected")

    def test_duplicate_request(self):

        key = uuid4()

        first = self.need(request_key=key)
        second = self.need(request_key=key)

        self.assertEqual(first.pk, second.pk)

        with self.assertRaises(ValidationError):
            self.need(request_key=key, amount="25000")

        self.assertEqual(VerifiedFundingNeed.objects.count(), 1)

        print("PASS: Duplicate request protection")

    def test_budget_required(self):

        need = self.need()

        with self.assertRaises(ValidationError):
            analyze_gap(self.ctx, need.pk)

        print("PASS: Missing authorized budget rejected")

    def test_no_funding_shortage(self):

        authorize_budget(self.ctx, self.month, Decimal("40000"))

        gap = analyze_gap(self.ctx, self.need().pk)

        self.assertEqual(gap.shortfall, Decimal("0.00"))

        self.assertFalse(
            funding_summary(self.ctx, gap.pk)["campaign_recommended"]
        )

        print("PASS: No unnecessary fundraising recommended")

    def test_tenant_isolation(self):

        authorize_budget(self.ctx, self.month, Decimal("20000"))

        gap = analyze_gap(self.ctx, self.need().pk)

        with self.assertRaises(NotFound):
            analyze_gap(self.foreign, gap.need_id)

        with self.assertRaises(NotFound):
            funding_summary(self.foreign, gap.pk)

        print("PASS: Cross-NGO records denied")

    def test_unauthorized_officer(self):

        NgoAdministrator.objects.filter(
            ngo=self.ctx.ngo,
            user=self.ctx.user,
        ).delete()

        with self.assertRaises(PermissionDenied):
            self.need()

        print("PASS: Unauthorized administrator rejected")

    def test_historical_budget_versions(self):

        authorize_budget(self.ctx, self.month, Decimal("20000"))

        need = self.need()

        first = analyze_gap(self.ctx, need.pk)

        repeated = analyze_gap(self.ctx, need.pk)

        self.assertEqual(first.pk, repeated.pk)

        authorize_budget(self.ctx, self.month, Decimal("25000"))

        second = analyze_gap(self.ctx, need.pk)

        self.assertNotEqual(first.pk, second.pk)
        self.assertEqual(second.shortfall, Decimal("5000.00"))

        first.refresh_from_db()

        self.assertEqual(first.shortfall, Decimal("10000.00"))
        self.assertFalse(
            funding_summary(self.ctx, first.pk)["current"]
        )

        print("PASS: Historical funding gap preserved")

    def test_new_requirement_invalidates_old_gap(self):

        authorize_budget(self.ctx, self.month, Decimal("20000"))

        first = self.need()

        gap = analyze_gap(self.ctx, first.pk)

        second = self.need(amount="35000")

        with self.assertRaises(ValidationError):
            analyze_gap(self.ctx, first.pk)

        self.assertFalse(
            funding_summary(self.ctx, gap.pk)["campaign_recommended"]
        )

        updated = analyze_gap(self.ctx, second.pk)

        self.assertEqual(updated.shortfall, Decimal("15000.00"))

        print("PASS: Latest verified requirement used")

    def test_donation_pledge_not_counted_as_funding(self):

        authorize_budget(self.ctx, self.month, Decimal("20000"))

        sponsor = get_user_model().objects.create_user(
            username="sponsor_" + uuid4().hex[:12],
        )

        Donation.objects.create(
            sponsor=sponsor,
            ngo=self.ctx.ngo,
            category="financial",
            amount=Decimal("10000"),
            status="pledged",
        )

        gap = analyze_gap(self.ctx, self.need().pk)

        self.assertEqual(gap.shortfall, Decimal("10000.00"))

        print("PASS: Unverified donation pledges excluded")
