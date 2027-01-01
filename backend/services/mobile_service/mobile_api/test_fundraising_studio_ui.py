"""Regression coverage for the canonical NGO fundraising workspace and authorized API bridge."""
from uuid import uuid4

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import connection
from django.test import Client, TestCase, override_settings, tag
from mobile_api.eligibility import today
from mobile_api.models import NgoAdministrator
from mobile_api import test_fundraising_a1 as fixtures

API = "/api/mobile/v1/fundraising/"


@override_settings(CAREGRID_INTEGRATED_ADMIN=True, CAREGRID_SHARED_CORE=False,
                   CAREGRID_PORTAL_POSTGRES=True)
@tag("postgresql")
class FundraisingStudioUITests(TestCase):
    make_ngo = fixtures.FundraisingFoundationTests.make_ngo

    def setUp(self):
        self.assertEqual(connection.vendor, "postgresql")
        self.ngo = self.make_ngo("studio")
        self.foreign = self.make_ngo("other_studio")
        self.month = today().replace(day=1).isoformat()

    def session_for(self, ctx):
        # The NGO owner and assigned NGO-admin are distinct identities.
        officer = get_user_model().objects.create_user(username="officer_" + uuid4().hex[:12])
        NgoAdministrator.objects.filter(ngo=ctx.ngo).update(user=officer)
        client = Client(enforce_csrf_checks=True, HTTP_HOST="127.0.0.1")
        client.force_login(officer)
        session = client.session
        session["cg_membership_version"] = ctx.ngo.membership_access_version
        session["cg_security_version"] = 0
        session.save()
        return client

    def test_existing_studio_route_and_oauth_return_share_live_workspace(self):
        client = self.session_for(self.ngo)
        for url in ("/studio/?agent=fundraising", "/fundraising/?tab=social",
                    "/fundraising/?social_connection=choose"):
            response = client.get(url)
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, "fundraising_agent_live.js")
            self.assertContains(response, "fundraising_workspace.css")
            self.assertContains(response, "cg-social-connections")
            self.assertContains(response, 'name="csrfmiddlewaretoken"')
            self.assertNotContains(response, "Fictional data only")
            self.assertNotContains(response, "appeal-en.mp4")
        self.assertTrue(client.cookies[settings.CSRF_COOKIE_NAME].value)

    def test_live_budget_need_and_gap_are_csrf_and_tenant_scoped(self):
        client = self.session_for(self.ngo)
        foreign = self.session_for(self.foreign)
        self.assertEqual(client.get("/studio/?agent=fundraising").status_code, 200)
        csrf = client.cookies[settings.CSRF_COOKIE_NAME].value
        data = {"month": self.month, "amount": "20000.00", "confirmed": True}
        response = client.post(API + "budgets/", data, content_type="application/json")
        self.assertEqual(response.status_code, 403)

        def post(path, body):
            response = client.post(API + path, body, content_type="application/json", HTTP_X_CSRFTOKEN=csrf)
            self.assertEqual(response.status_code, 200, response.content[:300])
            return response.json()

        post("budgets/", data)
        need = post("needs/", {"month": self.month, "amount": "30000.00",
                "confirmed": True, "evidence_reference": "STUDIO-SYNTHETIC-001", "request_key": str(uuid4())})
        gap = post(f"needs/{need['id']}/gap/", {})
        self.assertTrue(gap["current"])
        self.assertEqual(gap["shortfall"], "10000.00")

        workspace = client.get(API + "workspace/")
        self.assertEqual(workspace.status_code, 200)
        row = workspace.json()["needs"][0]
        self.assertEqual(row["id"], need["id"])
        self.assertEqual(row["source_kind"], "officer_attested")
        self.assertIn("verified_at", row)
        self.assertEqual(foreign.get(API + "workspace/").json()["needs"], [])
        self.assertEqual(foreign.get(API + f"gaps/{gap['gap_id']}/").status_code, 404)
        self.assertEqual(client.get(API + "intelligence/").status_code, 200)
        self.assertEqual(client.get(API + "supervisor/").status_code, 200)
        self.assertEqual(client.get(API + "agent/runs/").status_code, 200)
        self.assertEqual(client.get(API + "social/accounts/").status_code, 200)
