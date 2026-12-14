from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from . import core
from .models import Beneficiary, CoreIdentityLink, MobileSession
from .authentication import token_hash

@override_settings(CAREGRID_SHARED_CORE=True, CAREGRID_INTEGRATED_ADMIN=False)
class SharedCoreTests(APITestCase):
    root = "/api/mobile/v1/"
    def setUp(self):
        cache.clear()
        self.user = get_user_model().objects.create_user(username="linked@example.test", email="linked@example.test", password="long-test-password-42!")
        self.identity = uuid4()
        CoreIdentityLink.objects.create(user=self.user, identity_uuid=self.identity)
        self.record = dict(id=uuid4(), full_name="Core beneficiary", cnic="1234567890123", phone="", address="Test address",
                           account_status="active", ngo_reference=uuid4(), ngo_name="Core NGO", ngo_status="active",
                           digital_id="CORE-TEST", card_status="active", issued_at=timezone.now(),
                           expires_at=timezone.now()+timedelta(days=2), updated_at=timezone.now())
        self.session = MobileSession.objects.create(user=self.user, token_hash=token_hash("test-token"), expires_at=timezone.now()+timedelta(hours=1))
        self.client.credentials(HTTP_AUTHORIZATION="Bearer test-token")
        reader = patch("mobile_api.core.read_snapshot", return_value=self.record)
        self.read = reader.start()
        self.addCleanup(reader.stop)

    def test_core_profile_and_card_refresh(self):
        response = self.client.get(self.root+"beneficiary/me/?user_id=999")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["full_name"], "Core beneficiary")
        self.read.assert_called_with(self.identity)
        self.assertEqual(self.client.get(self.root+"beneficiary/me/digital-id/").data["status"], "active")
        self.record["card_status"] = "blocked"
        self.assertEqual(self.client.get(self.root+"beneficiary/me/digital-id/").data["status"], "blocked")
        self.record["card_status"] = "active"
        self.record["expires_at"] = timezone.now()-timedelta(seconds=1)
        self.assertEqual(self.client.get(self.root+"beneficiary/me/digital-id/").data["status"], "expired")

    def test_blocked_core_revokes_session(self):
        self.record["account_status"] = "blocked"
        self.assertEqual(self.client.get(self.root+"beneficiary/me/status/").status_code, 401)
        self.assertFalse(MobileSession.objects.filter(pk=self.session.pk).exists())

    def test_disabled_ngo_denies_access(self):
        self.record["ngo_status"] = "disabled"
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").status_code, 401)

    def test_unlinked_local_profile_not_accepted(self):
        CoreIdentityLink.objects.all().delete()
        Beneficiary.objects.create(user=self.user, ngo_reference="demo", ngo_name="demo", full_name="Demo", account_status="active")
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").status_code, 401)
        self.read.assert_not_called()

    def test_core_unavailable_does_not_use_legacy_data(self):
        self.read.side_effect = core.CoreUnavailable()
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").status_code, 503)

    def test_public_signup_does_not_write_local_projection(self):
        self.client.credentials()
        self.assertEqual(self.client.post(self.root+"auth/signup/", {}, format="multipart").status_code, 503)
