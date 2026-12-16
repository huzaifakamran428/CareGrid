"""Run against Django's disposable test database with CAREGRID_BROWSER_TESTS=1."""
import os
import shutil
from datetime import timedelta
from unittest import skipUnless

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.staticfiles.testing import StaticLiveServerTestCase
from django.utils import timezone

from .models import RegistrationApplication


@skipUnless(os.getenv("CAREGRID_BROWSER_TESTS") == "1", "Browser tests run in portal CI")
class NgoDashboardBrowserTests(StaticLiveServerTestCase):
    def test_dashboard_and_provider_signup(self):
        from playwright.sync_api import sync_playwright

        owner = get_user_model().objects.create_user("browser-owner@example.test")
        today = timezone.localdate()
        RegistrationApplication.objects.create(
            user=owner, role="ngo", status="approved", full_name="Fictional NGO",
            membership_plan="trial", membership_started_on=today,
            membership_expires_on=today + timedelta(days=30),
        )
        self.client.force_login(owner)
        cookie = settings.SESSION_COOKIE_NAME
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
            self.assertEqual(errors, [])
            browser.close()
