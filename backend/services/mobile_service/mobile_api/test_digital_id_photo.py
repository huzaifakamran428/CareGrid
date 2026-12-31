"""Regression coverage of authenticated, tenant-private mobile ID portraits."""
from datetime import timedelta
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from PIL import Image
from rest_framework.test import APIClient

from .authentication import token_hash
from .eligibility import today
from .models import Beneficiary, BeneficiaryPhoto, MobileSession, RegistrationApplication, RegistrationDocument


@override_settings(CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True)
class MobileDigitalIDPhotoTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.users = get_user_model().objects
        self.url = reverse("mobile_digital_id_photo")
        self.ngo = self.organization("local")
        self.other = self.organization("other")
        self.ben, self.app, self.token = self.beneficiary(self.ngo, "first", "red")
        self.other_ben, _, self.other_token = self.beneficiary(self.other, "second", "green")

    @staticmethod
    def picture(color):
        out = BytesIO()
        Image.new("RGB", (420, 560), color).save(out, format="PNG")
        return out.getvalue()

    def organization(self, name):
        return RegistrationApplication.objects.create(
            user=self.users.create_user(name + "-ngo"), role="ngo",
            status="approved", full_name=name,
            membership_plan="annual", membership_started_on=today(),
            membership_expires_on=today() + timedelta(days=30),
        )

    def session(self, user, token):
        return MobileSession.objects.create(
            user=user, token_hash=token_hash(token),
            expires_at=timezone.now() + timedelta(hours=1),
        )

    def beneficiary(self, ngo, name, color):
        user = self.users.create_user(name + "-beneficiary")
        app = RegistrationApplication.objects.create(
            user=user, role="beneficiary", requested_ngo=ngo, status="approved",
        )
        person = Beneficiary.objects.create(
            user=user, ngo_reference=str(ngo.pk), ngo_name=ngo.full_name,
            full_name=name, account_status="active", card_status="active",
            digital_id="TEST-" + name, issued_at=today(),
            expires_at=today() + timedelta(days=30),
        )
        RegistrationDocument.objects.create(
            application=app, kind="photo", filename="original.png",
            content_type="image/png", content=self.picture(color),
        )
        token = "synthetic-token-" + name
        self.session(user, token)
        return person, app, token

    def photo(self, token, **query):
        return self.client.get(self.url, query, HTTP_AUTHORIZATION="Bearer " + token,
                               HTTP_ACCEPT="image/jpeg, application/json")

    def assert_photograph(self, response, color):
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "image/jpeg")
        self.assertIn("no-store", response["Cache-Control"])
        self.assertIn("private", response["Cache-Control"])
        self.assertEqual(response["X-Content-Type-Options"], "nosniff")
        with Image.open(BytesIO(response.content)) as photo:
            self.assertEqual(photo.format, "JPEG")
            self.assertLessEqual(photo.width, 192)
            self.assertLessEqual(photo.height, 256)
            self.assertFalse(photo.getexif())
            pixel = photo.getpixel((0, 0))
            self.assertEqual(max(range(3), key=lambda i: pixel[i]), color)

    def test_registered_photo_and_tenant_isolation(self):
        self.assert_photograph(self.photo(self.token), 0)
        # No supplied beneficiary ID can choose someone else's photograph.
        self.assert_photograph(self.photo(self.token, beneficiary_id=self.other_ben.pk), 0)
        self.assert_photograph(self.photo(self.other_token, beneficiary_id=self.ben.pk), 1)
        self.assertEqual(self.client.get(self.url).status_code, 401)
        self.assertEqual(self.photo("invalid-token").status_code, 401)
        self.client.force_login(self.ngo.user)
        self.assertEqual(self.client.get(self.url).status_code, 401)

    def test_ngo_replacement_is_visible_and_original_unchanged(self):
        initial = bytes(self.app.documents.get(kind="photo").content)
        self.client.force_login(self.ngo.user)
        reply = self.client.post(reverse("live_ngo_beneficiary_photo", args=[self.ben.pk]),
            {"photo": SimpleUploadedFile("new.png", self.picture("blue"), content_type="image/png")})
        self.assertEqual(reply.status_code, 302)
        self.assertTrue(BeneficiaryPhoto.objects.filter(beneficiary=self.ben).exists())
        self.assert_photograph(self.photo(self.token), 2)
        self.assertEqual(bytes(self.app.documents.get(kind="photo").content), initial)
        self.ben.refresh_from_db()
        self.assertEqual(self.ben.digital_id, "TEST-first")
        self.assertEqual(self.ben.card_status, "active")

    def test_missing_and_invalid_photo_are_not_a_session_failure(self):
        self.app.documents.filter(kind="photo").update(content=b"not an image")
        self.assertEqual(self.photo(self.token).status_code, 404)
        self.app.documents.all().delete()
        response = self.photo(self.token)
        self.assertEqual(response.status_code, 404)
        self.assertIn("no-store", response["Cache-Control"])
        self.assertTrue(MobileSession.objects.filter(token_hash=token_hash(self.token)).exists())

    def test_inactive_card_restricted_account_and_expired_session(self):
        for state, expiration in [("blocked", today()+timedelta(days=1)),
                                  ("active", today()-timedelta(days=1)),
                                  ("not_issued", today()+timedelta(days=1))]:
            Beneficiary.objects.filter(pk=self.ben.pk).update(card_status=state, expires_at=expiration)
            self.assertEqual(self.photo(self.token).status_code, 404)
        Beneficiary.objects.filter(pk=self.ben.pk).update(account_status="blocked")
        self.assertEqual(self.photo(self.token).status_code, 401)
        MobileSession.objects.filter(token_hash=token_hash(self.other_token)).update(
            expires_at=timezone.now()-timedelta(minutes=1))
        self.assertEqual(self.photo(self.other_token).status_code, 401)

    def test_non_beneficiary_token_cannot_retrieve_photo(self):
        sponsor = self.users.create_user("sponsor")
        RegistrationApplication.objects.create(
            user=sponsor, role="sponsor", requested_ngo=self.ngo, status="approved")
        self.session(sponsor, "synthetic-sponsor-token")
        self.assertEqual(self.photo("synthetic-sponsor-token").status_code, 403)
