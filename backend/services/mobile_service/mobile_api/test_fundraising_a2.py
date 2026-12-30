"""Synthetic PostgreSQL tests for campaign drafting."""

from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4

from django.test import TestCase, tag

from rest_framework.exceptions import (
    NotFound,
    ValidationError,
)

from mobile_api import test_fundraising_a1 as fixtures
from mobile_api.welfare import authorize_budget

from ai_services.fundraising_service.contracts import mock_draft

from services.finance_service.apps.live_workflows.fundraising import (
    analyze_gap,
)

from services.finance_service.apps.live_workflows.models import (
    FundraisingCampaign,
)

from services.finance_service.apps.live_workflows.campaigns import (
    create_campaign,
    campaign_summary,
)


CLIENT = (
    "services.finance_service.apps.live_workflows"
    ".campaigns.request_draft"
)


@tag("postgresql")
class FundraisingCampaignTests(TestCase):

    def setUp(self):

        fixtures.FundraisingFoundationTests.setUp(self)

        authorize_budget(
            self.ctx,
            self.month,
            Decimal("20000"),
        )

        self.gap = analyze_gap(
            self.ctx,
            self.need().pk,
        )

    make_ngo = fixtures.FundraisingFoundationTests.make_ngo
    need = fixtures.FundraisingFoundationTests.need

    def create(self, **changes):

        values = {
            "gap_id": self.gap.pk,
            "request_key": uuid4(),
        }

        values.update(changes)

        return create_campaign(self.ctx, **values)

    @patch(CLIENT, side_effect=mock_draft)
    def test_bilingual_draft(self, provider):

        campaign = self.create()

        self.assertEqual(campaign.target_amount, Decimal("10000"))

        self.assertEqual(campaign.status, "draft")

        result = campaign_summary(self.ctx, campaign.pk)

        self.assertFalse(result["publication_authorized"])

        self.assertTrue(result["human_review_required"])

        self.assertEqual(result["facts"]["shortfall"], "10000.00")

        self.assertTrue(result["content"]["script_en"])
        self.assertTrue(result["content"]["script_ur"])
        self.assertTrue(result["content"]["caption_en"])
        self.assertTrue(result["content"]["caption_ur"])

        print("PASS: Bilingual review-only campaign generated")

    @patch(CLIENT, side_effect=mock_draft)
    def test_idempotent_request(self, provider):

        key = uuid4()

        first = self.create(request_key=key)
        second = self.create(request_key=key)

        self.assertEqual(first.pk, second.pk)
        self.assertEqual(provider.call_count, 1)

        print("PASS: Duplicate campaign generation prevented")

    @patch(CLIENT, side_effect=mock_draft)
    def test_foreign_tenant(self, provider):

        campaign = self.create()

        with self.assertRaises(NotFound):

            campaign_summary(
                self.foreign,
                campaign.pk,
            )

        print("PASS: Campaign tenant isolation verified")

    @patch(CLIENT, side_effect=mock_draft)
    def test_stale_gap(self, provider):

        authorize_budget(
            self.ctx,
            self.month,
            Decimal("29000"),
        )

        with self.assertRaises(ValidationError):
            self.create()

        provider.assert_not_called()

        print("PASS: Outdated funding gap rejected")

    def test_invalid_content(self):

        invalid = mock_draft()

        invalid["content"]["caption_en"] = (
            "Donate 99999 through https://invalid.example"
        )

        with patch(CLIENT, return_value=invalid):

            with self.assertRaises(ValidationError):
                self.create()

        self.assertEqual(FundraisingCampaign.objects.count(), 0)

        print("PASS: Invented amounts and links rejected")

    def test_provider_failure(self):

        with patch(
            CLIENT,
            side_effect=ValidationError("Provider unavailable"),
        ):

            with self.assertRaises(ValidationError):
                self.create()

        self.assertEqual(FundraisingCampaign.objects.count(), 0)

        print("PASS: Provider failure does not save a campaign")

    def test_gap_changes_during_generation(self):

        def changed():

            authorize_budget(
                self.ctx,
                self.month,
                Decimal("30000"),
            )

            return mock_draft()

        with patch(CLIENT, side_effect=changed):

            with self.assertRaises(ValidationError):
                self.create()

        self.assertEqual(FundraisingCampaign.objects.count(), 0)

        print("PASS: Funding gap rechecked before campaign save")
