from datetime import timedelta
from unittest import skipUnless
from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase, Client
from django.urls import reverse
from django.utils import timezone
from django.core.cache import cache
from .models import Beneficiary, MobileSession

@skipUnless(settings.CAREGRID_INTEGRATED_ADMIN, "Local portal integration only")
class ExistingAdminIntegrationTests(TestCase):
    def setUp(self):
        cache.clear()
        users = get_user_model().objects
        self.admin = users.create_superuser("real-admin", "admin@example.test", "local-admin-pass-123")
        self.ben = users.create_user("demo@example.test", "demo@example.test", "test-beneficiary-pass-123")
        self.profile = Beneficiary.objects.create(user=self.ben, full_name="Test Beneficiary", ngo_name="Test NGO",
            ngo_reference="NGO-TEST", account_status="active", card_status="active", digital_id="CG-TEST-001",
            issued_at=timezone.localdate(), expires_at=timezone.localdate()+timedelta(days=365))

    def test_existing_admin_login_and_registry(self):
        self.assertRedirects(self.client.post(reverse("web_login"), {"username":"real-admin","password":"local-admin-pass-123"}), reverse("user_management"))
        self.assertContains(self.client.get(reverse("user_management")), "demo@example.test")
        self.assertContains(self.client.get(reverse("admin_beneficiaries")), "CG-TEST-001")

    def test_public_demo_and_beneficiary_not_admin(self):
        self.client.post(reverse("web_login"), {"username":"admin@caregrid.org","password":"Admin@123"})
        self.assertRedirects(self.client.get(reverse("user_management")), reverse("web_login"))
        self.client.force_login(self.ben)
        self.assertEqual(self.client.get(reverse("admin_beneficiaries")).status_code,403)
        self.assertEqual(self.client.post(reverse("mobile_beneficiary_access",args=[self.profile.pk]),{"action":"block_account"}).status_code,403)

    def test_admin_status_changes_shared_mobile_record(self):
        self.client.force_login(self.admin)
        url=reverse("mobile_beneficiary_access",args=[self.profile.pk])
        MobileSession.objects.create(user=self.ben,token_hash="a"*64,expires_at=timezone.now()+timedelta(hours=1))
        self.client.post(url,{"action":"block_account"})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.account_status,"blocked")
        self.assertFalse(MobileSession.objects.filter(user=self.ben).exists())
        self.client.post(url,{"action":"reactivate_account"})
        self.client.post(url,{"action":"block_card"})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.account_status,"active")
        self.assertEqual(self.profile.card_status,"blocked")
        self.client.post(url,{"action":"reactivate_card"})
        self.profile.refresh_from_db()
        self.assertEqual(self.profile.card_status,"active")

    def test_csrf_and_post_required(self):
        client=Client(enforce_csrf_checks=True)
        client.force_login(self.admin)
        url=reverse("mobile_beneficiary_access",args=[self.profile.pk])
        self.assertEqual(client.get(url).status_code,405)
        self.assertEqual(client.post(url,{"action":"block_account"}).status_code,403)
