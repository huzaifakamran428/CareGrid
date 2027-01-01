"""Run against Django's disposable test database with CAREGRID_BROWSER_TESTS=1."""
import os
import shutil
from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from unittest import skipUnless

from django.conf import settings
from django.test import override_settings
from django.core import mail
from django.db import connections
import re
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone

from .models import EmailChallenge, NgoAdministrator, RegistrationApplication


@skipUnless(os.getenv("CAREGRID_BROWSER_TESTS") == "1", "Browser tests run in portal CI")
class NgoDashboardBrowserTests(StaticLiveServerTestCase):
    @override_settings(CAREGRID_GOOGLE_CLIENT_ID="test-client-id",
        CAREGRID_GOOGLE_CLIENT_SECRET="test-client-secret",
        CAREGRID_PUBLIC_ORIGIN="https://care-grid.duckdns.org")
    def test_google_button_has_logo_and_does_not_submit_password_form(self):
        from playwright.sync_api import sync_playwright, expect
        from urllib.parse import parse_qs, urlsplit
        from unittest.mock import patch

        # Browser automation follows real form submissions and HTTP redirects.
        # Keep the provider destination local: Chromium may not intercept a
        # cross-origin redirect's second request via Playwright's routing.
        # The HTTPS backend test independently checks the real Google host.
        provider = self.live_server_url + "/login/"
        with patch("mobile_api.google_signin.AUTH_ENDPOINT", provider), sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
            page = browser.new_page(viewport={"width": 390, "height": 844})
            page.set_default_timeout(8000)
            page.route("https://**/*", lambda route: route.abort())
            page.goto(self.live_server_url + "/login/")
            google = page.get_by_role("button", name="Continue with Google", exact=True)
            expect(google).to_be_visible()
            expect(google.locator("img")).to_be_visible()
            self.assertGreater(google.locator("img").evaluate("(img) => img.naturalWidth"), 0)
            page.locator("#signupTab").click()
            expect(google).to_be_hidden()
            page.locator("#loginTab").click()
            expect(google).to_be_visible()
            expect(page.locator("#password")).to_have_value("")
            with page.expect_response(lambda response: response.url.endswith("/auth/google/start/")
                                      and response.request.method == "POST") as submitted:
                google.click()
            response = submitted.value
            self.assertEqual(response.status, 302, "Google form must POST successfully")
            redirect_url = response.headers["location"]
            self.assertTrue(redirect_url.startswith(provider + "?"), redirect_url)
            page.wait_for_url(provider + "?*", wait_until="commit")
            query = parse_qs(urlsplit(redirect_url).query)
            self.assertEqual(query["code_challenge_method"], ["S256"])
            self.assertEqual(query["redirect_uri"], ["https://care-grid.duckdns.org/auth/google/callback/"])
            self.assertIn("state", query)
            self.assertIn("nonce", query)
            browser.close()

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_dashboard_and_provider_signup(self):
        from playwright.sync_api import sync_playwright

        owner = get_user_model().objects.create_user("browser-owner@example.test")
        today = timezone.localdate()
        ngo = RegistrationApplication.objects.create(
            user=owner, role="ngo", status="approved", full_name="Fictional NGO",
            membership_plan="trial", membership_started_on=today,
            membership_expires_on=today + timedelta(days=30),
        )
        manager = get_user_model().objects.create_user("browser-manager@example.test")
        NgoAdministrator.objects.create(ngo=ngo, user=manager)
        cookie = settings.SESSION_COOKIE_NAME
        self.client.force_login(manager)
        admin_session = self.client.cookies[cookie].value
        self.client = self.client_class()
        self.client.force_login(owner)
        session = self.client.cookies[cookie].value
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
            context = browser.new_context(viewport={"width": 1280, "height": 800})
            context.add_cookies([{"name": cookie, "value": session, "url": self.live_server_url}])
            page = context.new_page()
            page.set_default_timeout(8000)
            # Use just the portal's own assets, independent of public CDNs.
            page.route("https://**/*", lambda route: route.abort())
            errors = []
            page.on("pageerror", lambda error: errors.append(str(error)))
            page.goto(self.live_server_url + "/account/")
            nav = page.locator("#live-ngo-nav")

            def select(section):
                nav.locator(f'a[href$="?section={section}"]').click()
                page.wait_for_url("**/account/?section=" + section)
                self.assertEqual(page.locator("aside").count(), 1)
                self.assertEqual(nav.locator('[aria-current="page"]').count(), 1)
                self.assertEqual(page.locator("#live-nav").count(), 0)

            for section in ("food", "notifications", "funds", "feedback", "activity", "assistant"):
                select(section)
                page.wait_for_function("""() => {
                    const list = document.querySelector('#live-list');
                    return list && list.children.length && !list.innerText.includes('Loading records');
                }""")
                self.assertTrue(page.locator("#live-error").is_hidden())
            select("reports")
            select("providers")
            page.get_by_text("Add service provider", exact=True).first.click()
            page.locator('.cg-partner-type a[href$="add=pharmacy"]').click()
            for field, value in {
                "full_name": "Browser Pharmacy", "email": "pharmacy@browser.test",
                "phone": "00000000000", "address": "Fictional street",
                "password": "SamplePartner!590", "confirm_password": "SamplePartner!590",
            }.items():
                page.locator("#partner-" + field).fill(value)
            for key in ("identity", "license"):
                page.locator("#partner-" + key).set_input_files(
                    {"name": key+".pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 synthetic"}
                )
            page.get_by_role("button", name="Submit for review").click()
            page.locator(".cg-partners").get_by_text("Pending", exact=True).wait_for()
            self.assertIn("Browser Pharmacy", page.locator(".cg-partners").inner_text())
            page.set_viewport_size({"width": 390, "height": 844})
            page.locator("#live-ngo-toggle").click()
            select("sponsors")
            self.assertNotIn("Browser Pharmacy", page.locator("main").inner_text())
            def add_sponsor(name, button):
                page.get_by_role("link", name="Add sponsor", exact=True).click()
                for field, value in {
                    "full_name": name + " Sponsor", "email": name.lower() + "@sponsors.test",
                    "phone": "00000000000", "address": "Synthetic street",
                    "password": "ExamplePartner!590", "confirm_password": "ExamplePartner!590",
                }.items():
                    page.locator("#partner-" + field).fill(value)
                page.locator("#partner-identity").set_input_files(
                    {"name": "sample.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 test"}
                )
                page.get_by_role("button", name=button, exact=True).click()
                page.locator(".cg-partners").get_by_text(name + " Sponsor", exact=False).wait_for()

            add_sponsor("Owner", "Submit for review")
            self.assertIn("Pending", page.locator(".cg-partners").inner_text())
            self.assertEqual(page.get_by_role("link", name="Review", exact=True).count(), 0)
            page.set_viewport_size({"width": 1280, "height": 800})
            context.add_cookies([{"name": cookie, "value": admin_session, "url": self.live_server_url}])
            page.goto(self.live_server_url + "/account/?section=applications")
            page.locator("article").filter(has_text="Owner Sponsor").get_by_role("button", name="Approve").click()
            page.locator(".cg-partners").get_by_text("Approved", exact=True).wait_for()
            add_sponsor("Direct", "Register sponsor")
            self.assertIn("Owner Sponsor", page.locator(".cg-partners").inner_text())
            self.assertIn("Registered (2)", page.locator(".cg-partner-type").inner_text())
            select("applications")
            self.assertNotIn("Direct Sponsor", page.locator("main").inner_text())
            self.assertNotIn("Owner Sponsor", page.locator("main").inner_text())

            context.clear_cookies()
            page.goto(self.live_server_url + "/login/")
            page.locator("#signupTab").click()
            page.locator("#role").select_option("sponsor")
            page.locator("#ngo_reference").select_option(str(ngo.pk))
            for key, val in {
                "full_name": "Public Sponsor", "email": "public@sponsors.test",
                "phone": "00000000000", "address": "Synthetic street",
                "newPassword": "SamplePublic!987", "confirmPassword": "SamplePublic!987",
            }.items():
                page.locator("#" + key).fill(val)
            page.locator("#doc_identity").set_input_files(
                {"name": "sample.pdf", "mimeType": "application/pdf", "buffer": b"%PDF-1.4 test"}
            )
            page.locator("#sendSignupCode").click()
            page.locator("#emailProofStatus").get_by_text("Code sent", exact=False).wait_for()
            code = re.search(r"\b[0-9]{6}\b", mail.outbox[-1].body).group()
            page.locator("#signupCode").fill(code)
            page.locator("#verifySignupCode").click()
            page.locator("#emailProofStatus").get_by_text("Email verified", exact=False).wait_for()
            page.get_by_role("button", name="Register sponsor", exact=True).click()
            page.locator("#gatewayFeedback").get_by_text("Sponsor registered.", exact=False).wait_for()
            context.add_cookies([{"name": cookie, "value": session, "url": self.live_server_url}])
            page.goto(self.live_server_url + "/account/?section=sponsors")
            self.assertIn("Registered (3)", page.locator(".cg-partner-type").inner_text())
            self.assertIn("Public Sponsor", page.locator(".cg-partners").inner_text())
            self.assertEqual(errors, [])
            browser.close()

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
                       CAREGRID_GOOGLE_CLIENT_ID="browser-test-client", CAREGRID_GOOGLE_CLIENT_SECRET="browser-test-secret")
    def test_security_workspace_first_verify_then_preferences(self):
        from playwright.sync_api import sync_playwright, expect
        password="Synthetic-browser-password-942!"
        owner=get_user_model().objects.create_user("browser-security@sample.test",
            email="browser-security@sample.test",password=password)
        today=timezone.localdate()
        RegistrationApplication.objects.create(user=owner,role="ngo",status="approved",
            full_name="Browser Security NGO",membership_plan="annual",
            membership_started_on=today,membership_expires_on=today+timedelta(days=30))
        self.client.force_login(owner)
        cookie=settings.SESSION_COOKIE_NAME
        with sync_playwright() as pw:
            browser=pw.chromium.launch(executable_path=shutil.which("google-chrome"))
            context=browser.new_context(viewport={"width":1280,"height":800})
            context.add_cookies([{"name":cookie,"value":self.client.cookies[cookie].value,"url":self.live_server_url}])
            page=context.new_page()
            page.set_default_timeout(8000)
            page.route("https://**/*",lambda route:route.abort())
            page.goto(self.live_server_url+"/account/")
            page.locator("#live-ngo-nav").get_by_role("link",name="Security",exact=True).click()
            page.wait_for_url("**/account/security/")
            expect(page.locator("#live-ngo-nav [aria-current=page]")).to_have_text("Security")
            expect(page.get_by_role("heading",name="Confirm your identity")).to_be_visible()
            expect(page.get_by_role("heading",name="Registered email")).to_have_count(0)
            page.get_by_label("Current password").fill(password)
            page.get_by_role("button",name="Verify my identity").click()
            expect(page.get_by_label("Verification code")).to_be_visible()
            expect(page.get_by_role("button",name="Resend code")).to_be_disabled()
            count=len(mail.outbox)
            page.reload()
            expect(page.get_by_label("Verification code")).to_be_visible()
            self.assertEqual(len(mail.outbox),count)
            # Playwright's sync API runs an event loop on this thread. Move
            # the test-only DB clock adjustment to a separate synchronous
            # connection instead of disabling Django's async-safety guard.
            def age_cooldown():
                try:
                    EmailChallenge.objects.filter(user_id=owner.pk,purpose="security").update(
                        created_at=timezone.now()-timedelta(seconds=58))
                finally:
                    connections.close_all()
            with ThreadPoolExecutor(max_workers=1) as executor:
                executor.submit(age_cooldown).result()
            page.reload()
            expect(page.get_by_role("button",name="Resend code")).to_be_enabled(timeout=8000)
            page.get_by_role("button",name="Resend code").click()
            expect(page.get_by_text("A new verification code was sent.",exact=False)).to_be_visible()
            self.assertEqual(len(mail.outbox),count+1)
            code=re.search(r"\b[0-9]{6}\b",mail.outbox[-1].body).group()
            page.get_by_label("Verification code").fill(code)
            page.get_by_role("button",name="Unlock preferences").click()
            expect(page.get_by_role("heading",name="Identity verified")).to_be_visible()
            expect(page.get_by_role("heading",name="Registered email")).to_be_visible()
            expect(page.get_by_role("button",name="Link Google account")).to_be_visible()
            page.set_viewport_size({"width":390,"height":844})
            expect(page.get_by_role("heading",name="Identity verified")).to_be_visible()
            self.assertTrue(page.evaluate("document.documentElement.scrollWidth <= window.innerWidth"))
            page.get_by_role("button",name="Lock settings").click()
            expect(page.get_by_role("heading",name="Confirm your identity")).to_be_visible()
            expect(page.get_by_role("heading",name="Registered email")).to_have_count(0)
            browser.close()

    def test_confirm_request_and_allocate(self):
        from playwright.sync_api import sync_playwright
        from .models import Beneficiary
        from .test_aid import collected_lot_fixture, evidence
        from services.food_service.apps.live_workflows.models import FoodAllocation, FoodListing

        users = get_user_model().objects
        day = timezone.localdate()
        ngo = RegistrationApplication.objects.create(user=users.create_user("owner"), role="ngo",
            status="approved", full_name="Sample NGO", membership_plan="annual",
            membership_started_on=day, membership_expires_on=day+timedelta(days=30))
        manager = users.create_user("reviewer")
        NgoAdministrator.objects.create(ngo=ngo, user=manager)
        applicant = users.create_user("applicant")
        RegistrationApplication.objects.create(user=applicant, role="beneficiary", status="approved",
                                                requested_ngo=ngo, full_name="Demo applicant")
        person = Beneficiary.objects.create(user=applicant, ngo_reference=str(ngo.pk),
            full_name="Demo applicant", account_status="active", digital_id="DEMO-1",
            card_status="active", issued_at=day, expires_at=day+timedelta(days=30))
        evidence(person)
        listing = FoodListing.objects.create(ngo=ngo, restaurant=users.create_user("kitchen"),
            title="Meal packs", quantity=5, unit="portions", status="collected",
            expires_at=timezone.now()+timedelta(days=1))
        lot = collected_lot_fixture(listing, manager)
        self.client.force_login(manager)
        cookie = settings.SESSION_COOKIE_NAME
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
            page = browser.new_page(viewport={"width": 1280, "height": 900})
            page.set_default_timeout(8000)
            page.context.add_cookies([{"name": cookie, "value": self.client.cookies[cookie].value,
                                       "url": self.live_server_url}])
            page.route("https://**/*", lambda route: route.abort())
            page.goto(self.live_server_url+"/account/")
            page.locator('#live-ngo-nav a[href$="section=eligibility"]').click()
            page.locator("details summary").first.click()
            page.locator('input[name="policy"]').fill("Demo policy")
            page.locator('input[name="message"]').fill("Evidence checked.")
            for key in ("identity", "bills", "need"):
                page.locator(f'input[name="{key}"]').check()
            page.locator('select[name="basis"]').select_option("interview")
            page.locator('input[name="until"]').fill((day+timedelta(days=7)).isoformat())
            page.get_by_role("button", name="Confirm eligibility").click()
            page.get_by_text("Confirmed", exact=True).wait_for()
            page.locator("details summary").first.click()
            page.locator('input[name="portions"]').fill("3")
            page.locator('input[name="ready"]').fill("00:01")
            page.get_by_role("button", name="Save daily request").click()
            page.get_by_text("3 requested today").wait_for()
            page.locator('#live-ngo-nav a[href$="section=planner"]').click()
            page.get_by_role("button", name="Confirm 3 portions").click()
            page.get_by_text("Assigned 3 portions.", exact=False).wait_for()
            browser.close()
        allocation = FoodAllocation.objects.get()
        self.assertEqual((allocation.collection_lot_id, allocation.quantity), (lot.pk, 3))

    def test_nearby_alert_opens_the_correct_offer(self):
        from time import perf_counter
        from uuid import uuid4
        from playwright.sync_api import sync_playwright, expect
        from rest_framework.test import APIClient
        from services.food_service.apps.live_workflows.models import FoodServiceArea

        users = get_user_model().objects
        day = timezone.localdate()
        ngo = RegistrationApplication.objects.create(
            user=users.create_user("owner"), role="ngo", status="approved", full_name="Care kitchen",
            membership_plan="annual", membership_started_on=day, membership_expires_on=day+timedelta(days=60))
        manager = users.create_user("coordinator")
        NgoAdministrator.objects.create(ngo=ngo, user=manager)
        restaurant = users.create_user("kitchen")
        RegistrationApplication.objects.create(
            user=restaurant, role="restaurant", status="approved", requested_ngo=ngo, full_name="Local kitchen")
        FoodServiceArea.objects.create(ngo=ngo, name="Local", created_by=manager,
            center_latitude=31, center_longitude=74, radius_km=2)
        self.client.force_login(manager)
        client = APIClient()
        client.force_authenticate(restaurant)
        with sync_playwright() as pw:
            browser = pw.chromium.launch(executable_path=shutil.which("google-chrome"))
            page = browser.new_page(viewport={"width": 390, "height": 844}, timezone_id="America/New_York")
            cookie = settings.SESSION_COOKIE_NAME
            page.context.add_cookies([{"name": cookie, "value": self.client.cookies[cookie].value,
                                       "url": self.live_server_url}])
            page.route("https://**/*", lambda route: route.abort())
            with page.expect_response("**/workflows/notifications/"):
                page.goto(self.live_server_url + "/account/")
            start = perf_counter()

            def publish(title):
                try:
                    return client.post("/api/mobile/v1/workflows/food/", {
                        "action": "create", "title": title, "food_type": "Meal", "description": "Fresh",
                        "quantity": 12, "unit": "portions", "pickup_address": "Kitchen",
                        "pickup_latitude": "31", "pickup_longitude": "74", "request_key": str(uuid4()),
                        "expires_at": (timezone.now()+timedelta(hours=3)).isoformat(),
                    }, format="json")
                finally:
                    connections.close_all()

            with ThreadPoolExecutor(max_workers=1) as executor:
                response = executor.submit(publish, "Rice bowls").result(timeout=10)
                second = executor.submit(publish, "Fruit boxes").result(timeout=10)
            self.assertEqual(second.status_code, 200)
            self.assertEqual(response.status_code, 200)
            links = page.get_by_role("link", name="View pickup window")
            expect(links).to_have_count(2, timeout=30000)
            link = page.locator('a[href$="#offer-' + response.json()["record_id"] + '"]')
            expect(link).to_be_visible(timeout=30000)
            elapsed = perf_counter() - start
            self.assertLess(elapsed, 30)
            print(f"Publish to visible browser alert in {elapsed:.3f}s at 390px", flush=True)
            link.click()
            card = page.locator("#offer-" + response.json()["record_id"])
            expect(card).to_contain_text("Rice bowls")
            expect(card).to_contain_text("Deadline (PKT)")
            expect(links).to_have_count(0)
            browser.close()
