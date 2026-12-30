from django.conf import settings
"""HTTP integration checks for CAR-310 frontend entry points."""
from decimal import Decimal
from unittest.mock import patch
from uuid import uuid4
from django.test import TestCase, override_settings, tag
from rest_framework.test import APIClient
from ai_services.fundraising_service.contracts import mock_draft
from mobile_api import test_fundraising_a1 as fixture
from mobile_api.welfare import authorize_budget


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False)
@tag("postgresql")
class FundraisingFrontendTests(TestCase):
    make_ngo = fixture.FundraisingFoundationTests.make_ngo
    need = fixture.FundraisingFoundationTests.need
    base = "/api/mobile/v1/fundraising/"

    def setUp(self):
        fixture.FundraisingFoundationTests.setUp(self)
        authorize_budget(self.ctx, self.month, Decimal("20000"))
        self.client = APIClient(enforce_csrf_checks=True)

    def sign_in(self, ctx):
        self.client.force_login(ctx.user)
        session = self.client.session
        session["cg_membership_version"] = ctx.ngo.membership_access_version
        session.save()
        page = self.client.get("/fundraising/")
        self.assertEqual(page.status_code, 200)
        return self.client.cookies[settings.CSRF_COOKIE_NAME].value

    def test_a1_a2_http_and_tenant_isolation(self):
        csrf = self.sign_in(self.ctx)
        self.assertContains(self.client.get("/fundraising/"), "fundraising-root")
        data = {"month": self.month.isoformat(), "amount": "30000.00",
                "evidence_reference": "Synthetic evidence", "request_key": str(uuid4()), "confirmed": True}
        self.assertEqual(self.client.post(self.base + "needs/", data, format="json").status_code, 403)
        def post(path, body):
            return self.client.post(self.base + path, body, format="json", HTTP_X_CSRFTOKEN=csrf)
        result = post("needs/", data)
        self.assertEqual(result.status_code, 200, result.data)
        need = result.data["id"]
        result = post(f"needs/{need}/gap/", {})
        self.assertEqual(result.status_code, 200, result.data)
        self.assertEqual(result.data["shortfall"], "10000.00")
        gap = result.data["gap_id"]
        with patch("services.finance_service.apps.live_workflows.campaigns.request_draft", side_effect=mock_draft):
            result = post(f"gaps/{gap}/campaigns/", {"request_key": str(uuid4())})
        self.assertEqual(result.status_code, 200, result.data)
        campaign = result.data["id"]
        self.assertEqual(result.data["status"], "draft")
        self.assertEqual(self.client.get(self.base + f"campaigns/{campaign}/").status_code, 200)
        rows = self.client.get(self.base + "workspace/").data
        self.assertIn(campaign, [r["id"] for r in rows["campaigns"]])
        self.sign_in(self.foreign)
        self.assertEqual(self.client.get(self.base + f"campaigns/{campaign}/").status_code, 404)
        self.assertNotIn(campaign, [r["id"] for r in self.client.get(self.base + "workspace/").data["campaigns"]])

    def test_anonymous_denied(self):
        self.assertEqual(self.client.get("/fundraising/").status_code, 302)
        self.assertIn(self.client.get(self.base + "workspace/").status_code, (401, 403))
