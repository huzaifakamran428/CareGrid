"""Synthetic, end-to-end verification of account security without live email or OAuth."""
import re
import secrets
from datetime import timedelta
from unittest.mock import patch
from urllib.parse import urlsplit, parse_qs

import pyotp
from django.contrib.auth import get_user_model
from django.contrib.auth.hashers import make_password
from django.core import mail
from django.core.cache import cache
from django.test import TestCase, override_settings, Client
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from .account_security import (SecurityError, digest, decrypt, encrypt, issue_challenge,
    issue_email_proof, profile, record_email, verify_challenge)
from .models import AccountSecurity, EmailChallenge, EmailOwnershipChallenge, MobileSession, RegistrationApplication, Beneficiary, NgoAdministrator
from .authentication import token_hash


def email_proof_fixture(email):
    """Fixture for existing registration tests. Dedicated tests exercise actual delivery/proof."""
    token = secrets.token_urlsafe(32)
    row = EmailOwnershipChallenge.objects.create(email=email.lower(),code_hash=make_password("123456"),
        proof_hash=digest(token,"email-proof"),expires_at=timezone.now()+timedelta(minutes=10))
    return f"{row.pk}.{token}"


@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
    CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True,
    CAREGRID_PUBLIC_ORIGIN="https://care-grid.duckdns.org",
    CAREGRID_GOOGLE_CLIENT_ID="test-client-id",CAREGRID_GOOGLE_CLIENT_SECRET="test-client-secret")
class AccountSecurityTests(TestCase):
    api = "/api/mobile/v1/auth/"
    password = "Synthetic-auth-password-42!"
    def setUp(self):
        cache.clear()
        self.users = get_user_model().objects
        now = timezone.localdate()
        self.owner = self.users.create_user("owner@sample.test",email="owner@sample.test",password=self.password)
        self.ngo = RegistrationApplication.objects.create(user=self.owner,role="ngo",status="approved",
            full_name="Synthetic NGO",membership_plan="annual",membership_started_on=now,
            membership_expires_on=now+timedelta(days=100))
        self.user = self.users.create_user("test@sample.test",email="test@sample.test",password=self.password)
        RegistrationApplication.objects.create(user=self.user,role="beneficiary",status="approved",requested_ngo=self.ngo)
        Beneficiary.objects.create(user=self.user,ngo_reference=str(self.ngo.pk),ngo_name="Synthetic NGO",
                                   full_name="Synthetic beneficiary",account_status="active")
        self.client = APIClient()

    def signup_payload(self,email):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return {"role":"sponsor","full_name":"Synthetic sponsor","email":email,
                "phone":"03000000000","address":"Synthetic street","password":self.password,
                "ngo_reference":str(self.ngo.pk),"identity":SimpleUploadedFile("id.pdf",b"%PDF-1.4 test")}

    def code(self):
        return re.search(r"\b[0-9]{6}\b",mail.outbox[-1].body).group()

    @override_settings(ALLOWED_HOSTS=["care-grid.duckdns.org"], CSRF_TRUSTED_ORIGINS=[])
    def test_https_security_forms_require_csrf_but_allow_same_origin_referer(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        host = "care-grid.duckdns.org"
        url = reverse("security_preferences")
        base = {"secure":True, "HTTP_HOST":host}
        referer = dict(base, HTTP_REFERER="https://"+host+url)
        response = client.get(url, **base)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response["Referrer-Policy"],"same-origin")
        self.assertContains(response,'<meta name="referrer" content="same-origin">')
        self.assertContains(response,'href="/account/security/" aria-current="page"')
        self.assertContains(response,"Confirm your identity")
        self.assertNotContains(response,"<h2>Registered email</h2>")
        self.assertNotContains(response,"Set up Google Authenticator")
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"',response.content.decode()).group(1)
        data = {"action":"reauth","password":self.password,"csrfmiddlewaretoken":token}
        # Safari/HTTPS fallback: no Origin, but a same-origin Referer is expected.
        denied = client.post(url,data,**base)
        self.assertContains(denied,"Refresh your secure session",status_code=403)
        self.assertEqual(denied["Referrer-Policy"],"same-origin")
        self.assertContains(client.post(url,data,**dict(base,HTTP_ORIGIN="https://other.example")),"Refresh your secure session",status_code=403)
        self.assertEqual(client.post(url,{"action":"reauth","password":self.password},**referer).status_code,403)
        self.assertFalse(EmailChallenge.objects.filter(user=self.owner,purpose="security").exists())
        verified_password = client.post(url,data,follow=True,**referer)
        self.assertContains(verified_password,"Enter your current verification code")
        self.assertNotContains(verified_password,"<h2>Registered email</h2>")
        self.assertContains(verified_password,"Start verification again")
        result = client.post(url,{"action":"verify","code":self.code(),"csrfmiddlewaretoken":token},follow=True,**referer)
        self.assertContains(result,"Identity verified")
        self.assertContains(result,"<h2>Registered email</h2>")
        self.assertContains(result,"Link Google account")
        self.assertLess(result.content.index(b'id="unlock"'),result.content.index(b'<h2>Registered email</h2>'))
        result = client.post(url,{"action":"restart","csrfmiddlewaretoken":token},follow=True,**referer)
        self.assertContains(result,"Confirm your identity")
        self.assertNotContains(result,"Link Google account")
        self.assertNotIn("cg_security_grant",client.session)

    @override_settings(ALLOWED_HOSTS=["care-grid.duckdns.org"], CSRF_TRUSTED_ORIGINS=[])
    def test_https_reset_form_keeps_private_referrer_and_csrf(self):
        client = Client(enforce_csrf_checks=True)
        host = "care-grid.duckdns.org"
        url = reverse("security_reset_request")
        base = {"secure":True, "HTTP_HOST":host}
        response = client.get(url,**base)
        self.assertEqual(response["Referrer-Policy"],"same-origin")
        token = re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"',response.content.decode()).group(1)
        data = {"email":self.user.email,"csrfmiddlewaretoken":token}
        with patch("mobile_api.password_recovery.send_reset") as send:
            self.assertEqual(client.post(url,data,**base).status_code,403)
            send.assert_not_called()
            self.assertContains(client.post(url,data,**dict(base,HTTP_REFERER="https://"+host+url)),"reset link has been requested")
            send.assert_called_once_with(self.user.email)

    def test_security_sidebar_available_for_ngo_owner_and_admin(self):
        admin = self.users.create_user("ngo-admin@sample.test",email="ngo-admin@sample.test",password=self.password)
        NgoAdministrator.objects.create(ngo=self.ngo,user=admin)
        for user,label in ((self.owner,"Assign subsidies"),(admin,"Subsidy oversight")):
            self.client.force_login(user)
            dash=self.client.get(reverse("registration_account"))
            self.assertContains(dash,'href="/account/security/"')
            security=self.client.get(reverse("security_preferences"))
            self.assertContains(security,'id="live-ngo-sidebar"')
            self.assertContains(security,'href="/account/security/" aria-current="page"')
            self.assertContains(security,label)
            self.assertNotContains(security,"<h2>Registered email</h2>")
            self.client.logout()

    def test_security_immediately_after_web_login_and_duplicate_submissions(self):
        url = reverse("security_preferences")
        login_url = reverse("web_login")
        with patch("mobile_api.account_security.secrets.randbelow", side_effect=[123456, 654321]):
            self.assertEqual(self.client.post(login_url, {"username": self.owner.email,
                "password": self.password}).status_code, 200)
            login_code = self.code()
            self.assertRedirects(self.client.post(login_url, {"action": "verify", "code": login_code}),
                                 reverse("registration_account"))
            login = EmailChallenge.objects.get(user=self.owner, purpose="login")
            self.assertTrue(login.consumed)
            self.assertGreater(login.created_at, timezone.now()-timedelta(seconds=60))
            reauth = {"action": "reauth", "password": self.password}
            first = self.client.post(url, reauth)
            self.assertRedirects(first, url, fetch_redirect_response=False)
            step_two = self.client.get(url)
            self.assertContains(step_two, "Step 2 of 2")
            self.assertContains(step_two, "Resend code")
            self.assertContains(step_two, "Available in")
            self.assertContains(step_two, "disabled")
            self.assertNotContains(step_two, "Current password")
            self.assertEqual(len(mail.outbox), 2)
            self.assertIn("security settings verification code", mail.outbox[-1].subject)
            self.assertIn("Security Preferences page", mail.outbox[-1].body)
            security_code = self.code()
            pending = self.client.session["cg_security_challenge"]["id"]
            self.assertContains(self.client.get(url), "Step 2 of 2")
            self.assertContains(self.client.post(url, reauth, follow=True), "Step 2 of 2")
            self.assertContains(self.client.post(url, {"action":"resend"}, follow=True),
                                "verification request was made recently")
            self.assertEqual(self.client.session["cg_security_challenge"]["id"], pending)
            self.assertEqual(len(mail.outbox), 2)
            self.assertContains(self.client.post(url, {"action":"verify", "code":login_code}, follow=True),
                                "Invalid or expired verification code")
            self.assertFalse(EmailChallenge.objects.get(pk=pending).consumed)
            self.assertContains(self.client.post(url, {"action":"verify", "code":security_code}, follow=True),
                                "Identity verified")
            self.assertTrue(EmailChallenge.objects.get(pk=pending).consumed)
            self.assertNotIn("cg_security_password", self.client.session)
            self.assertNotIn("cg_security_challenge", self.client.session)
            self.assertContains(self.client.get(url), "Identity verified")

    def test_resend_rotates_security_code_and_expiry_preserves_password_step(self):
        self.client.force_login(self.owner)
        url = reverse("security_preferences")
        with patch("mobile_api.account_security.secrets.randbelow", side_effect=[123456, 654321, 112233]):
            self.assertContains(self.client.post(url, {"action":"reauth", "password":self.password}, follow=True),
                                "Step 2 of 2")
            old = self.client.session["cg_security_challenge"]["id"]
            old_code = self.code()
            EmailChallenge.objects.filter(pk=old).update(created_at=timezone.now()-timedelta(seconds=61))
            self.assertContains(self.client.post(url, {"action":"resend"}, follow=True), "Use the latest email")
            self.assertTrue(EmailChallenge.objects.get(pk=old).consumed)
            new = self.client.session["cg_security_challenge"]["id"]
            self.assertNotEqual(old, new)
            self.assertContains(self.client.post(url, {"action":"verify", "code":old_code}, follow=True),
                                "Invalid or expired verification code")
            EmailChallenge.objects.filter(pk=new).update(created_at=timezone.now()-timedelta(minutes=6),
                                                        expires_at=timezone.now()-timedelta(seconds=1))
            expired = self.client.get(url)
            self.assertContains(expired, "Step 2 of 2")
            self.assertNotContains(expired, 'id="current-code"')
            self.assertContains(expired, "Resend code")
            self.assertContains(self.client.post(url, {"action":"resend"}, follow=True), "Use the latest email")
            self.assertContains(self.client.post(url, {"action":"verify", "code":self.code()}, follow=True),
                                "Identity verified")

    def test_attempt_limit_preserves_password_proof_but_never_unlocks(self):
        self.client.force_login(self.owner)
        url = reverse("security_preferences")
        self.client.post(url, {"action":"reauth","password":self.password},follow=True)
        pending = self.client.session["cg_security_challenge"]["id"]
        real_code = self.code()
        EmailChallenge.objects.filter(pk=pending).update(attempts=4)
        response = self.client.post(url, {"action":"verify","code":"incorrect"},follow=True)
        self.assertContains(response, "Step 2 of 2")
        self.assertNotContains(response, 'id="current-code"')
        self.assertContains(response, "Available in")
        self.assertTrue(EmailChallenge.objects.get(pk=pending).consumed)
        self.assertContains(self.client.post(url, {"action":"verify","code":real_code},follow=True),
                            "This verification request expired or was used")
        self.assertNotIn("cg_security_grant", self.client.session)

    def test_security_proof_is_session_local_and_expires(self):
        self.client.force_login(self.owner)
        url = reverse("security_preferences")
        self.client.post(url, {"action":"reauth", "password":self.password}, follow=True)
        code = self.code()
        other = Client()
        other.force_login(self.owner)
        self.assertContains(other.post(url, {"action":"resend"}, follow=True), "Confirm your password again")
        self.assertContains(other.post(url, {"action":"verify", "code":code}, follow=True), "Step 1 of 2")
        self.assertNotIn("cg_security_grant", other.session)
        self.assertEqual(len(mail.outbox),1)
        session = self.client.session
        proof = session["cg_security_password"]
        proof["until"] = timezone.now().timestamp()-1
        session["cg_security_password"] = proof
        session.save()
        self.assertContains(self.client.post(url, {"action":"verify", "code":code}, follow=True), "Step 1 of 2")
        self.assertNotIn("cg_security_grant", self.client.session)
        self.assertNotIn("cg_security_password", self.client.session)

    def test_resend_without_session_challenge_and_delivery_failure(self):
        self.client.force_login(self.owner)
        url = reverse("security_preferences")
        # Simulate a server-side mail failure. Password stays confirmed, but
        # the undelivered code cannot be used and rate limiting remains active.
        with patch("mobile_api.email_delivery.EmailMultiAlternatives.send", side_effect=OSError):
            fail = self.client.post(url, {"action":"reauth", "password":self.password}, follow=True)
        self.assertContains(fail, "Email delivery unavailable")
        self.assertContains(fail, "Step 2 of 2")
        self.assertNotContains(fail, 'id="current-code"')
        self.assertTrue(EmailChallenge.objects.get(user=self.owner,purpose="security").consumed)
        count = EmailChallenge.objects.filter(user=self.owner,purpose="security").count()
        self.assertContains(self.client.post(url, {"action":"resend"}, follow=True), "Available in")
        self.assertEqual(EmailChallenge.objects.filter(user=self.owner,purpose="security").count(), count)
        EmailChallenge.objects.filter(user=self.owner,purpose="security").update(created_at=timezone.now()-timedelta(seconds=61))
        self.assertContains(self.client.post(url, {"action":"resend"}, follow=True), 'id="current-code"')
        self.assertContains(self.client.post(url, {"action":"verify", "code":self.code()}, follow=True), "Identity verified")

    def test_each_challenge_purpose_keeps_its_rate_limit_and_invalidates_only_itself(self):
        login = issue_challenge(self.owner)
        login_code = self.code()
        security = issue_challenge(self.owner,purpose="security")
        security_code = self.code()
        for purpose in ("login","security"):
            with self.assertRaises(SecurityError) as context:
                issue_challenge(self.owner,purpose=purpose)
            self.assertEqual(context.exception.status,429)
        login.refresh_from_db()
        security.refresh_from_db()
        self.assertFalse(login.consumed)
        self.assertFalse(security.consumed)
        self.assertIsNone(verify_challenge(login.pk,login_code,purpose="security",expected_user=self.owner))
        self.assertIsNone(verify_challenge(security.pk,security_code,purpose="login"))
        self.assertIsNotNone(verify_challenge(login.pk,login_code))
        self.assertIsNotNone(verify_challenge(security.pk,security_code,purpose="security",expected_user=self.owner))
        self.assertIsNone(verify_challenge(security.pk,security_code,purpose="security",expected_user=self.owner))

    def test_immediate_authenticator_security_uses_fresh_code_not_email(self):
        security = record_email(self.owner)
        secret = pyotp.random_base32()
        security.totp_ciphertext = encrypt(secret)
        security.save(update_fields=["totp_ciphertext"])
        login_url, url = reverse("web_login"), reverse("security_preferences")
        self.client.post(login_url, {"username":self.owner.email,"password":self.password})
        counter = int(timezone.now().timestamp())//30
        login_code = pyotp.TOTP(secret).generate_otp(counter)
        self.assertRedirects(self.client.post(login_url, {"action":"verify","code":login_code}),
                             reverse("registration_account"))
        result = self.client.post(url, {"action":"reauth","password":self.password},follow=True)
        self.assertContains(result, "Use a fresh Authenticator code")
        self.assertNotContains(result, "Resend code")
        self.assertEqual(len(mail.outbox),0)
        self.assertContains(self.client.post(url, {"action":"verify","code":login_code},follow=True),
                           "Invalid or expired verification code")
        fresh = pyotp.TOTP(secret).generate_otp(counter+1)
        self.assertContains(self.client.post(url, {"action":"verify","code":fresh},follow=True),
                            "Identity verified")

    def test_public_signup_requires_exact_one_use_email_proof(self):
        email = "new@sample.test"
        response = self.client.post(self.api+"signup/",self.signup_payload(email),format="multipart")
        self.assertEqual(response.status_code,400)
        self.assertFalse(self.users.filter(email=email).exists())
        issued = self.client.post(self.api+"email/request/",{"email":email}).json()
        self.assertFalse(self.users.filter(email=email).exists())
        wrong = self.client.post(self.api+"email/verify/",{"challenge_id":issued["challenge_id"],"code":"invalid"})
        self.assertEqual(wrong.status_code,400)
        proof = self.client.post(self.api+"email/verify/",{"challenge_id":issued["challenge_id"],"code":self.code()}).json()["email_proof"]
        wrong_email = self.signup_payload("other@sample.test")
        wrong_email["email_proof"]=proof
        self.assertEqual(self.client.post(self.api+"signup/",wrong_email,format="multipart").status_code,400)
        payload = self.signup_payload(email);payload["email_proof"]=proof
        self.assertEqual(self.client.post(self.api+"signup/",payload,format="multipart").status_code,201)
        self.assertTrue(profile(self.users.get(email=email)).verified_at)
        self.assertTrue(EmailOwnershipChallenge.objects.get(pk=issued["challenge_id"]).consumed)
        self.assertEqual(self.client.post(self.api+"email/verify/",{"challenge_id":issued["challenge_id"],"code":self.code()}).status_code,400)

    def test_email_proof_attempt_limit_and_delivery_failure(self):
        issue = self.client.post(self.api+"email/request/",{"email":"new@sample.test"}).json()
        for _ in range(5):
            self.assertEqual(self.client.post(self.api+"email/verify/",{"challenge_id":issue["challenge_id"],"code":"incorrect"}).status_code,400)
        self.assertEqual(self.client.post(self.api+"email/verify/",{"challenge_id":issue["challenge_id"],"code":self.code()}).status_code,400)
        with patch("mobile_api.account_security.send_verification_code",side_effect=OSError):
            r=self.client.post(self.api+"email/request/",{"email":"bad@sample.test"})
        self.assertEqual(r.status_code,503)
        self.assertTrue(EmailOwnershipChallenge.objects.get(email="bad@sample.test").consumed)

    def security_session(self, user):
        self.client.force_login(user)
        if user == self.user:
            session = self.client.session
            session["cg_mobile_security_only"] = True
            session.save()

    def unlock(self, user=None):
        user=user or self.user
        self.security_session(user)
        EmailChallenge.objects.filter(user=user).update(created_at=timezone.now()-timedelta(minutes=2))
        result=self.client.post(reverse("security_preferences"),{"action":"reauth","password":self.password},follow=True)
        self.assertContains(result,"Enter your current verification code")
        self.assertContains(self.client.post(reverse("security_preferences"),{"action":"verify","code":self.code()},follow=True),"Security settings unlocked")

    def enable_totp(self):
        self.unlock()
        self.assertContains(self.client.post(reverse("security_preferences"),{"action":"setup_totp"}),"data:image/png;base64,")
        cipher=self.client.session["cg_totp_pending"]
        secret=decrypt(cipher)
        self.assertNotEqual(cipher,secret)
        counter=int(timezone.now().timestamp())//30
        response=self.client.post(reverse("security_preferences"),{"action":"confirm_totp","code":pyotp.TOTP(secret).generate_otp(counter)})
        self.assertContains(response,"Save your recovery codes")
        security=AccountSecurity.objects.get(user=self.user)
        self.assertTrue(security.totp_ciphertext)
        self.assertNotIn(secret,security.totp_ciphertext)
        code=re.search(r'<code class="key">([0-9A-F]{16})</code>',response.content.decode()).group(1)
        self.assertNotIn(code,security.recovery_digests)
        self.assertEqual(len(security.recovery_digests),8)
        self.assertNotContains(self.client.get(reverse("security_preferences")),code)
        return secret,code,counter

    def test_totp_enrollment_login_replay_recovery_and_no_email_downgrade(self):
        secret,recovery,counter=self.enable_totp()
        self.client.logout()
        EmailChallenge.objects.update(created_at=timezone.now()-timedelta(minutes=2))
        count=len(mail.outbox)
        challenge=self.client.post(self.api+"login/",{"email":self.user.email,"password":self.password}).json()
        self.assertEqual(challenge["method"],"totp")
        self.assertEqual(len(mail.outbox),count)
        reused=pyotp.TOTP(secret).generate_otp(counter)
        self.assertEqual(self.client.post(self.api+"verify/",{"challenge_id":challenge["challenge_id"],"code":reused}).status_code,401)
        fresh=pyotp.TOTP(secret).generate_otp(counter+1)
        # The next 30s slot is accepted; the counter cannot be replayed.
        self.assertEqual(self.client.post(self.api+"verify/",{"challenge_id":challenge["challenge_id"],"code":fresh}).status_code,200)
        EmailChallenge.objects.update(created_at=timezone.now()-timedelta(minutes=2))
        challenge=self.client.post(self.api+"login/",{"email":self.user.email,"password":self.password}).json()
        self.assertEqual(self.client.post(self.api+"verify/",{"challenge_id":challenge["challenge_id"],"code":fresh}).status_code,401)
        self.assertEqual(self.client.post(self.api+"verify/",{"challenge_id":challenge["challenge_id"],"code":recovery}).status_code,200)
        EmailChallenge.objects.update(created_at=timezone.now()-timedelta(minutes=2))
        challenge=self.client.post(self.api+"login/",{"email":self.user.email,"password":self.password}).json()
        self.assertEqual(self.client.post(self.api+"verify/",{"challenge_id":challenge["challenge_id"],"code":recovery}).status_code,401)
        self.assertEqual(len(profile(self.user).recovery_digests),7)

    def test_email_change_requires_old_factor_and_new_mailbox(self):
        self.security_session(self.user)
        self.assertContains(self.client.post(reverse("security_preferences"),{"action":"request_email","email":"new@sample.test"}),"Confirm your password",status_code=400)
        self.unlock()
        self.assertContains(self.client.post(reverse("security_preferences"),{"action":"request_email","email":"new@sample.test"}),"current address is unchanged")
        self.user.refresh_from_db();self.assertEqual(self.user.email,"test@sample.test")
        self.assertContains(self.client.post(reverse("security_preferences"),{"action":"confirm_email","code":self.code()}),"New email verified")
        self.user.refresh_from_db();self.assertEqual(self.user.email,"new@sample.test")
        self.assertEqual(profile(self.user).verified_email,"new@sample.test")
        self.assertEqual(profile(self.user).version,1)

    def test_password_reset_link_single_use_revokes_mobile_preserves_totp(self):
        secret,_,_=self.enable_totp()
        self.client.logout()
        MobileSession.objects.create(user=self.user,token_hash=token_hash("test-reset-session"),expires_at=timezone.now()+timedelta(hours=1))
        count=len(mail.outbox)
        self.assertEqual(self.client.post(self.api+"password/reset/",{"email":"missing@sample.test"}).status_code,200)
        self.assertEqual(len(mail.outbox),count)
        r=self.client.post(self.api+"password/reset/",{"email":self.user.email})
        self.assertEqual(r.status_code,200)
        url=re.search(r"https://care-grid.duckdns.org/password/reset/\S+",mail.outbox[-1].body).group()
        path=urlsplit(url).path
        response=self.client.get(path)
        self.assertEqual(response.status_code,302)
        clean=response["Location"]
        self.assertContains(self.client.get(clean),"Choose your new password")
        new="Changed-Synthetic-passphrase-864!"
        self.assertRedirects(self.client.post(clean,{"new_password1":new,"new_password2":new}),reverse("security_reset_complete"))
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(new))
        self.assertFalse(MobileSession.objects.filter(user=self.user).exists())
        self.assertEqual(decrypt(profile(self.user).totp_ciphertext),secret)
        self.assertContains(self.client.get(path),"invalid, expired, or already used")
        self.assertFalse(self.client.session.get("_auth_user_id"))

    def test_google_link_is_explicit_and_web_login_skips_recent_otp(self):
        self.unlock(self.owner)
        response=self.client.post(reverse("google_start"),{"mode":"link"})
        self.assertEqual(response.status_code,302)
        query=parse_qs(urlsplit(response["Location"]).query)
        self.assertEqual(query["code_challenge_method"],["S256"])
        self.assertIn("nonce",query)
        flow=self.client.session["cg_google_flow"]
        with patch("mobile_api.google_signin.exchange",return_value=("google-subject",self.owner.email)):
            self.assertRedirects(self.client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"}),reverse("security_preferences"))
        self.assertEqual(profile(self.owner).google_sub,"google-subject")
        self.client.logout()
        issue_challenge(self.owner)
        self.client.post(reverse("google_start"),{"mode":"login"})
        flow=self.client.session["cg_google_flow"]
        with patch("mobile_api.google_signin.exchange",return_value=("unlinked-subject",self.owner.email)):
            self.assertRedirects(self.client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"}),reverse("web_login"))
        self.assertFalse(self.client.session.get("_auth_user_id"))
        self.client.post(reverse("google_start"),{"mode":"login"})
        flow=self.client.session["cg_google_flow"]
        before=EmailChallenge.objects.filter(user=self.owner).count()
        outbox=len(mail.outbox)
        with patch("mobile_api.google_signin.exchange",return_value=("google-subject",self.owner.email)) as exchange:
            response=self.client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"})
            self.assertRedirects(response,reverse("registration_account"),fetch_redirect_response=False)
            self.assertEqual(response["Referrer-Policy"],"no-referrer")
            self.client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"})
            exchange.assert_called_once()
        self.assertEqual(self.client.session["_auth_user_id"],str(self.owner.pk))
        self.assertEqual(EmailChallenge.objects.filter(user=self.owner).count(),before)
        self.assertEqual(len(mail.outbox),outbox)
        self.assertNotIn("cg_registration_challenge",self.client.session)
        self.assertNotIn("cg_security_grant",self.client.session)
        self.assertContains(self.client.get(reverse("security_preferences")),"Confirm your identity")

    def test_google_web_totp_account_does_not_skip_sensitive_verification(self):
        security=record_email(self.owner)
        security.google_sub="totp-google-subject"
        security.totp_ciphertext=encrypt(pyotp.random_base32())
        security.save(update_fields=["google_sub","totp_ciphertext"])
        self.client.post(reverse("google_start"),{"mode":"login"})
        flow=self.client.session["cg_google_flow"]
        with patch("mobile_api.google_signin.exchange",return_value=("totp-google-subject",self.owner.email)):
            self.assertRedirects(self.client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"}),reverse("registration_account"),fetch_redirect_response=False)
        self.assertFalse(EmailChallenge.objects.filter(user=self.owner).exists())
        self.assertContains(self.client.get(reverse("security_preferences")),"Confirm your identity")
        self.assertNotContains(self.client.get(reverse("security_preferences")),"Link Google account")
        self.client.logout()
        result=self.client.post(reverse("web_login"),{"action":"login","username":self.owner.email,"password":self.password})
        self.assertContains(result,"Authenticator")
        self.assertFalse(self.client.session.get("_auth_user_id"))
        self.assertTrue(EmailChallenge.objects.filter(user=self.owner,method="totp").exists())

    def test_google_web_rejects_unavailable_or_changed_account(self):
        security=record_email(self.user)
        security.google_sub="linked-subject"
        security.save(update_fields=["google_sub"])
        for subject,email,active,blocked in [
            ("different-subject",self.user.email,True,False),
            ("linked-subject","other@example.test",True,False),
            ("linked-subject",self.user.email,False,False),
            ("linked-subject",self.user.email,True,True),
        ]:
            with self.subTest(subject=subject,email=email,active=active,blocked=blocked):
                self.users.filter(pk=self.user.pk).update(is_active=active)
                Beneficiary.objects.filter(user=self.user).update(account_status="blocked" if blocked else "active")
                self.client.post(reverse("google_start"),{"mode":"login"})
                flow=self.client.session["cg_google_flow"]
                with patch("mobile_api.google_signin.exchange",return_value=(subject,email)):
                    self.assertRedirects(self.client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"}),reverse("web_login"))
                self.assertFalse(self.client.session.get("_auth_user_id"))
        self.assertFalse(EmailChallenge.objects.filter(user=self.user).exists())

    @override_settings(ALLOWED_HOSTS=["care-grid.duckdns.org"], CSRF_TRUSTED_ORIGINS=[])
    def test_google_https_independent_form_and_csrf_remain_strict(self):
        security=record_email(self.owner)
        security.google_sub="https-subject"
        security.save(update_fields=["google_sub"])
        client=Client(enforce_csrf_checks=True)
        host="care-grid.duckdns.org"
        base={"secure":True,"HTTP_HOST":host}
        login_url=reverse("web_login")
        referer=dict(base,HTTP_REFERER="https://"+host+login_url)
        page=client.get(login_url,**base)
        self.assertEqual(page["Referrer-Policy"],"same-origin")
        self.assertContains(page,'id="googleLogin"')
        self.assertContains(page,"img/google-g-logo.png")
        token=re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"',page.content.decode()).group(1)
        start=reverse("google_start")
        self.assertContains(client.post(start,{"mode":"login"},**referer),"Refresh your secure session",status_code=403)
        data={"mode":"login","csrfmiddlewaretoken":token}
        self.assertEqual(client.post(start,data,**dict(base,HTTP_ORIGIN="https://other.example")).status_code,403)
        self.assertNotIn("cg_google_flow",client.session)
        response=client.post(start,data,**referer)
        self.assertEqual(urlsplit(response["Location"]).hostname,"accounts.google.com")
        flow=client.session["cg_google_flow"]
        with patch("mobile_api.google_signin.exchange",return_value=("https-subject",self.owner.email)):
            response=client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"},**base)
        self.assertEqual(response.status_code,302)
        self.assertEqual(response["Location"],reverse("registration_account"))
        self.assertEqual(response["Referrer-Policy"],"no-referrer")
        self.assertEqual(client.session["_auth_user_id"],str(self.owner.pk))
        secure_url=reverse("security_preferences")
        page=client.get(secure_url,**base)
        self.assertEqual(page["Referrer-Policy"],"same-origin")
        secure_referer=dict(base,HTTP_REFERER="https://"+host+secure_url)
        self.assertContains(client.post(secure_url,{"action":"reauth","password":self.password,"csrfmiddlewaretoken":token},**secure_referer),"Refresh your secure session",status_code=403)
        fresh_token=re.search(r'name="csrfmiddlewaretoken" value="([^"]+)"',page.content.decode()).group(1)
        self.assertEqual(client.post(secure_url,{"action":"reauth","password":self.password,"csrfmiddlewaretoken":fresh_token},**secure_referer).status_code,302)
        self.assertTrue(EmailChallenge.objects.filter(user=self.owner,purpose="security").exists())
        client.logout()
        self.assertContains(client.post(login_url,{},**referer),"Reload sign-in page",status_code=403)

    def test_mobile_only_roles_denied_web_password_google_and_existing_sessions(self):
        from .roles import MOBILE_ONLY_MESSAGE
        roles = {"beneficiary": self.user}
        for role in ("restaurant","sponsor"):
            user = self.users.create_user(role+"@example.test",email=role+"@example.test",password=self.password)
            RegistrationApplication.objects.create(user=user,role=role,status="approved",requested_ngo=self.ngo)
            roles[role] = user
        for role,user in roles.items():
            with self.subTest(role=role):
                browser = Client()
                cache.clear()
                response = browser.post(reverse("web_login"),{"username":user.email,"password":self.password})
                self.assertContains(response,MOBILE_ONLY_MESSAGE,status_code=403)
                self.assertNotIn("_auth_user_id",browser.session)
                self.assertFalse(EmailChallenge.objects.filter(user=user).exists())
                security = record_email(user)
                security.google_sub = "linked-"+role
                security.save(update_fields=["google_sub"])
                browser.post(reverse("google_start"),{"mode":"login"})
                flow=browser.session["cg_google_flow"]
                with patch("mobile_api.google_signin.exchange",return_value=(security.google_sub,user.email)):
                    result=browser.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"},follow=True)
                    self.assertContains(result,MOBILE_ONLY_MESSAGE)
                self.assertNotIn("_auth_user_id",browser.session)
                self.assertFalse(EmailChallenge.objects.filter(user=user).exists())
                for path in ("/account/","/workflows/","/login/"):
                    browser.force_login(user)
                    self.assertContains(browser.get(path,follow=True),MOBILE_ONLY_MESSAGE)
                    self.assertNotIn("_auth_user_id",browser.session)
                browser.force_login(user)
                self.assertEqual(browser.get(self.api.replace("auth/","workflows/")).status_code,403)
                self.assertNotIn("_auth_user_id",browser.session)
                # Native mobile sign-in and its role-specific token are unaffected.
                api=APIClient()
                login=api.post(self.api+"login/",{"email":user.email,"password":self.password})
                self.assertEqual(login.status_code,200)
                verified=api.post(self.api+"verify/",{"challenge_id":login.json()["challenge_id"],"code":self.code()})
                self.assertEqual(verified.status_code,200)
                self.assertEqual(verified.json()["role"],role)

    def test_mobile_account_security_only_session_cannot_be_used_for_portal(self):
        url=reverse("mobile_security_login")
        preferences=reverse("security_preferences")
        self.assertRedirects(self.client.get(preferences),url)
        self.assertContains(self.client.get(url),"Mobile account security")
        self.assertContains(self.client.post(url,{"username":self.user.email,"password":self.password}),"Verify your email")
        code=self.code()
        # Correct OTP cannot be used at the regular web gateway.
        self.assertEqual(self.client.post(reverse("web_login"),{"action":"verify","code":code}).status_code,401)
        self.assertFalse(self.client.session.get("_auth_user_id"))
        self.assertRedirects(self.client.post(url,{"action":"verify","code":code}),preferences)
        self.assertTrue(self.client.session["cg_mobile_security_only"])
        self.assertContains(self.client.get(preferences),"Mobile account security only")
        self.assertNotContains(self.client.get(preferences),"Return to workspace")
        self.assertContains(self.client.post(preferences,{"action":"reauth","password":self.password},follow=True),"Enter your current verification code")
        self.assertContains(self.client.post(preferences,{"action":"verify","code":self.code()},follow=True),"Identity verified")
        with patch("mobile_api.google_signin.exchange",return_value=("mobile-linked-subject",self.user.email)):
            self.client.post(reverse("google_start"),{"mode":"link"})
            flow=self.client.session["cg_google_flow"]
            self.assertRedirects(self.client.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"}),preferences)
        self.assertEqual(profile(self.user).google_sub,"mobile-linked-subject")
        self.assertEqual(self.client.get("/api/mobile/v1/workflows/").status_code,403)
        self.assertNotIn("_auth_user_id",self.client.session)
        self.assertRedirects(self.client.get("/workflows/"),reverse("web_login"))

    def test_google_wrong_state_never_exchanges_token(self):
        self.client.post(reverse("google_start"),{"mode":"login"})
        flow=self.client.session["cg_google_flow"]
        with patch("mobile_api.google_signin.exchange") as exchange:
            self.assertRedirects(self.client.get(reverse("google_callback"),{"state":"wrong","code":"mock-code"}),reverse("web_login"))
            exchange.assert_not_called()
        self.assertEqual(self.client.session["cg_google_flow"],flow)

    def test_mobile_google_handoff_requires_private_poll_proof_and_second_factor(self):
        security=record_email(self.user)
        security.google_sub="mobile-google-subject"
        security.save(update_fields=["google_sub"])
        start=self.client.post(self.api+"google/mobile/start/",{}).json()
        self.assertIn("/auth/google/mobile/",start["url"])
        self.assertNotIn(start["poll_secret"],start["url"])
        poll=self.api+"google/mobile/poll/"
        payload={"id":start["id"],"poll_secret":start["poll_secret"]}
        self.assertEqual(self.client.post(poll,{"id":start["id"],"poll_secret":"other"}).status_code,401)
        self.assertEqual(self.client.post(poll,payload).json()["status"],"pending")
        browser=Client()
        path=urlsplit(start["url"]).path
        self.assertContains(browser.get(path),"mobile sign-in")
        self.assertEqual(browser.post(path).status_code,302)
        flow=browser.session["cg_google_flow"]
        with patch("mobile_api.google_signin.exchange",return_value=("mobile-google-subject",self.user.email)):
            self.assertContains(browser.get(reverse("google_callback"),{"state":flow["state"],"code":"mock-code"}),"Return to the CareGrid app")
        reply=self.client.post(poll,payload).json()
        self.assertEqual(reply["status"],"ready")
        self.assertNotIn("token",reply)
        self.assertEqual(self.client.post(poll,payload).status_code,401)
        self.assertEqual(self.client.post(self.api+"verify/",{"challenge_id":reply["challenge_id"],"code":"000000"}).status_code,401)
        self.assertEqual(self.client.post(self.api+"verify/",{"challenge_id":reply["challenge_id"],"code":self.code()}).status_code,200)

    @override_settings(CAREGRID_GOOGLE_CLIENT_ID="",CAREGRID_GOOGLE_CLIENT_SECRET="")
    def test_google_disabled_without_real_credentials(self):
        self.assertEqual(self.client.get(self.api+"google/availability/").json(),{"enabled":False})
        self.assertEqual(self.client.post(self.api+"google/mobile/start/",{}).status_code,503)
        self.assertNotContains(self.client.get(reverse("web_login")),"Continue with Google")
