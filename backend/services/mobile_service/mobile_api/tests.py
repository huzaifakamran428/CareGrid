from unittest.mock import patch
from datetime import timedelta
from django.contrib.auth import get_user_model
from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APITestCase
from .models import Beneficiary, EmailChallenge, MobileSession

@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class MobileTests(APITestCase):
    root = "/api/mobile/v1/"
    def setUp(self):
        from django.core.cache import cache
        cache.clear()
        self.user = get_user_model().objects.create_user(username="test@example.com",
            email="test@example.com", password="long-test-pass-42!")
        self.profile = Beneficiary.objects.create(user=self.user, full_name="Fictional Test",
            ngo_reference="NGO-TEST", ngo_name="Test NGO", account_status="active")

    def challenge(self):
        with patch("mobile_api.views.secrets.randbelow", return_value=123456):
            r = self.client.post(self.root+"auth/login/", {"email":"TEST@example.com","password":"long-test-pass-42!"})
        self.assertEqual(r.status_code, 200)
        self.assertIn("123456", mail.outbox[-1].body)
        self.assertEqual(mail.outbox[-1].to, [self.user.email])
        self.assertIn("Hello Fictional Test,", mail.outbox[-1].body)
        self.assertIn("Hello Fictional Test,", mail.outbox[-1].alternatives[0].content)
        self.assertIn("123456", mail.outbox[-1].alternatives[0].content)
        self.assertNotIn("123456", str(r.data))
        return r.data["challenge_id"]

    def sign_in(self):
        challenge = self.challenge()
        r = self.client.post(self.root+"auth/verify/", {"challenge_id":challenge,"code":"123456"})
        self.assertEqual(r.status_code, 200)
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["token"])
        self.assertNotEqual(MobileSession.objects.get().token_hash, r.data["token"])
        return challenge

    def test_unauthenticated_and_wrong_password(self):
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").status_code,401)
        self.assertEqual(self.client.post(self.root+"auth/login/",{"email":"test@example.com","password":"wrong"}).status_code,401)

    @patch("mobile_api.email_delivery.EmailMultiAlternatives.send", return_value=0)
    def test_email_delivery_failure_invalidates_mobile_code(self, send):
        response = self.client.post(self.root+"auth/login/", {
            "email": self.user.email, "password": "long-test-pass-42!"
        })
        self.assertEqual(response.status_code, 503)
        self.assertTrue(EmailChallenge.objects.get(user=self.user).consumed)
        self.assertNotIn("challenge_id", response.data)

    def test_otp_one_use_and_live_card(self):
        challenge = self.sign_in()
        self.assertEqual(self.client.post(self.root+"auth/verify/",{"challenge_id":challenge,"code":"123456"}).status_code,401)
        self.assertEqual(self.client.get(self.root+"beneficiary/me/digital-id/").data["status"],"not_issued")
        self.profile.digital_id="CG-TEST-01"
        self.profile.issued_at=timezone.localdate()
        self.profile.card_status="active"
        self.profile.save()
        self.assertEqual(self.client.get(self.root+"beneficiary/me/digital-id/").data["status"],"active")
        self.profile.card_status="blocked"
        self.profile.save()
        self.assertEqual(self.client.get(self.root+"beneficiary/me/digital-id/").data["status"],"blocked")
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").data["full_name"],"Fictional Test")
        self.assertEqual(self.client.get(self.root+"beneficiary/me/status/").data["account_status"],"active")

    def test_otp_attempts_and_expiry(self):
        challenge=self.challenge()
        for _ in range(5):
            self.assertEqual(self.client.post(self.root+"auth/verify/",{"challenge_id":challenge,"code":"000000"}).status_code,401)
        self.assertEqual(self.client.post(self.root+"auth/verify/",{"challenge_id":challenge,"code":"123456"}).status_code,401)
        EmailChallenge.objects.filter(pk=challenge).update(created_at=timezone.now()-timedelta(minutes=2))
        challenge=self.challenge()
        EmailChallenge.objects.filter(pk=challenge).update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.client.post(self.root+"auth/verify/",{"challenge_id":challenge,"code":"123456"}).status_code,401)

    def test_blocked_session(self):
        self.sign_in()
        self.profile.account_status="blocked"
        self.profile.save()
        self.assertEqual(self.client.get(self.root+"beneficiary/me/status/").status_code,401)
        self.assertFalse(MobileSession.objects.exists())

    def test_logout(self):
        self.sign_in()
        self.assertEqual(self.client.post(self.root+"auth/logout/").status_code,204)
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").status_code,401)

    def test_staff_cannot_enter_mobile(self):
        self.user.is_staff=True
        self.user.save()
        self.assertEqual(self.client.post(self.root+"auth/login/",{"email":"test@example.com","password":"long-test-pass-42!"}).status_code,401)

    def test_other_beneficiary_not_exposed(self):
        other=get_user_model().objects.create_user(username="other@example.com",email="other@example.com",password="another-long-pass")
        Beneficiary.objects.create(user=other,full_name="Other",ngo_reference="OTHER",ngo_name="Other NGO",account_status="active")
        self.sign_in()
        self.assertEqual(self.client.get(self.root+"beneficiary/me/?user_id="+str(other.pk)).data["full_name"],"Fictional Test")
        self.assertEqual(self.client.patch(self.root+"beneficiary/me/",{"account_status":"blocked"}).status_code,405)

    def test_sensitive_responses_not_cached(self):
        self.sign_in()
        response=self.client.get(self.root+"beneficiary/me/")
        self.assertIn("no-store", response["Cache-Control"])

    def test_expired_session(self):
        self.sign_in()
        MobileSession.objects.update(expires_at=timezone.now()-timedelta(seconds=1))
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").status_code,401)
