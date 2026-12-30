"""CAR-310 A3 tests using synthetic PostgreSQL fixtures."""
import json
import os
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4
from xml.etree import ElementTree

from django.test import TestCase, tag
from rest_framework.exceptions import NotFound, ValidationError

from mobile_api import test_fundraising_a1 as fixtures
from mobile_api.welfare import authorize_budget
from ai_services.fundraising_service.contracts import mock_draft
from ai_services.fundraising_service.media import generate_assets
from services.finance_service.apps.live_workflows.fundraising import analyze_gap
from services.finance_service.apps.live_workflows.campaigns import create_campaign
from services.finance_service.apps.live_workflows.assets import create_assets, asset_summary
from services.finance_service.apps.live_workflows.models import CampaignAsset, FundraisingCampaign


CLIENT = "services.finance_service.apps.live_workflows.campaigns.request_draft"


@tag("postgresql")
class FundraisingAssetTests(TestCase):
    make_ngo = fixtures.FundraisingFoundationTests.make_ngo
    need = fixtures.FundraisingFoundationTests.need

    def setUp(self):
        fixtures.FundraisingFoundationTests.setUp(self)
        authorize_budget(self.ctx, self.month, Decimal("20000"))
        gap = analyze_gap(self.ctx, self.need().pk)
        with patch(CLIENT, side_effect=mock_draft):
            self.campaign = create_campaign(self.ctx, gap_id=gap.pk, request_key=uuid4())
        env = patch.dict(os.environ, {"CAREGRID_VERIFIED_DONATION_URLS": "{}"})
        env.start()
        self.addCleanup(env.stop)

    def create(self, key=None):
        return create_assets(self.ctx, campaign_id=self.campaign.pk, request_key=key or uuid4())

    def test_bilingual_media_and_verified_amount(self):
        item = self.create()
        self.assertEqual(item.payload["shortfall"], "10000.00")
        self.assertEqual(item.payload["currency"], "PKR")
        self.assertFalse(item.payload["publication_authorized"])
        self.assertIsNone(item.payload["donation_destination"])
        for lang in ("en", "ur"):
            poster = item.payload["posters"][lang]
            self.assertIn("PKR 10,000.00", poster)
            self.assertNotIn("Synthetic NGO", poster)
            self.assertTrue(ElementTree.fromstring(poster).tag.endswith("svg"))
        self.assertIn("تصدیق", item.payload["captions"]["ur"])

    def test_retry_and_new_version(self):
        key = uuid4()
        first = self.create(key)
        self.assertEqual(first.pk, self.create(key).pk)
        second = self.create()
        self.assertEqual(second.version, 2)
        self.assertNotEqual(first.content_digest, second.content_digest)
        self.assertEqual(CampaignAsset.objects.count(), 2)

    def test_cross_tenant(self):
        item = self.create()
        with self.assertRaises(NotFound):
            create_assets(self.foreign, campaign_id=self.campaign.pk, request_key=uuid4())
        with self.assertRaises(NotFound):
            asset_summary(self.foreign, item.pk)

    def test_changed_gap(self):
        item = self.create()
        authorize_budget(self.ctx, self.month, Decimal("25000"))
        with self.assertRaises(ValidationError):
            self.create()
        self.assertFalse(asset_summary(self.ctx, item.pk)["current"])

    def test_tampered_amount_rejected(self):
        FundraisingCampaign.objects.filter(pk=self.campaign.pk).update(target_amount=Decimal("99999"))
        with self.assertRaises(ValidationError):
            self.create()
        self.assertFalse(CampaignAsset.objects.exists())

    def test_approved_source_link_only(self):
        with patch.dict(os.environ, {"CAREGRID_VERIFIED_DONATION_URLS": json.dumps({
            str(self.ctx.ngo.pk): "https://example.org/donate"})}):
            item = self.create()
            self.assertEqual(item.payload["donation_destination"], "https://example.org/donate")
        with patch.dict(os.environ, {"CAREGRID_VERIFIED_DONATION_URLS": json.dumps({
            str(self.ctx.ngo.pk): "http://example.org/donate"})}):
            with self.assertRaises(ValidationError):
                self.create()

    def test_immutable_and_tamper_detection(self):
        item = self.create()
        with self.assertRaises(ValueError):
            item.save()
        CampaignAsset.objects.filter(pk=item.pk).update(payload={})
        with self.assertRaises(ValidationError):
            asset_summary(self.ctx, item.pk)

    def test_renderer_rejects_invalid_amount(self):
        for amount in (Decimal("0"), Decimal("-1"), Decimal("NaN"), Decimal("1.234")):
            with self.subTest(amount=amount), self.assertRaises(ValueError):
                generate_assets(amount, "PKR")

    def test_media_api(self):
        from django.test import override_settings
        from rest_framework.test import APIRequestFactory, force_authenticate
        from mobile_api.fundraising_assets_api import CampaignAssetsAPI, CampaignAssetAPI

        factory = APIRequestFactory()
        with override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False):
            request = factory.post("/fundraising/assets/", {"request_key": str(uuid4())}, format="json")
            request.session = {"cg_membership_version": self.ctx.ngo.membership_access_version}
            force_authenticate(request, user=self.ctx.user)
            result = CampaignAssetsAPI.as_view()(request, campaign_id=self.campaign.pk)
            self.assertEqual(result.status_code, 200, result.data)
            item_id = result.data["id"]
            request = factory.get("/fundraising/assets/")
            request.session = {"cg_membership_version": self.foreign.ngo.membership_access_version}
            force_authenticate(request, user=self.foreign.user)
            result = CampaignAssetAPI.as_view()(request, asset_id=item_id)
            self.assertEqual(result.status_code, 404, result.data)
