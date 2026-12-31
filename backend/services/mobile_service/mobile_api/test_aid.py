"""Synthetic review, allocation and subsidy regression cases for the portal."""
from datetime import timedelta
from itertools import product
from random import Random
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, SimpleTestCase, TransactionTestCase, override_settings, skipUnlessDBFeature
from django.utils import timezone
from rest_framework.test import APIClient

from services.food_service.apps.live_workflows.distribution import preview
from services.food_service.apps.live_workflows.models import CollectionRequest, FoodAllocation, FoodCollectionLot, FoodListing
from services.food_service.apps.live_workflows.optimizer import plan
from services.lab_service.apps.live_workflows.models import LabTest, Booking
from services.pharmacy_service.apps.live_workflows.models import Prescription
from .aid_portal import case_token
from .eligibility import cases, review, today
from .models import (Beneficiary, EligibilityReview, FoodNeed, NgoAdministrator,
                     RegistrationApplication as App, RegistrationDocument)


def evidence(person):
    app = App.objects.get(user=person.user)
    person.cnic = app.cnic = f"00000-{person.pk:07d}-1"
    person.save()
    app.save()
    for kind in ("identity", "utility_bills", "photo"):
        RegistrationDocument.objects.get_or_create(application=app, kind=kind, defaults={
            "filename": kind + ".jpg", "content_type": "image/jpeg", "content": b"synthetic"})


def decision():
    return dict(decision="confirmed", basis="interview", identity="yes", bills="yes", need="yes",
                policy="Training v1", message="Review completed", until=(today()+timedelta(days=7)).isoformat())


def collected_lot_fixture(listing, manager):
    """Model a confirmed pickup, not just a legacy collected listing."""
    now = timezone.now()
    request = CollectionRequest.objects.create(
        listing=listing, ngo=listing.ngo, requester=manager,
        requested_quantity=listing.quantity, approved_quantity=listing.quantity,
        collected_quantity=listing.quantity, status="collected",
        approved_at=now, collected_at=now,
    )
    return FoodCollectionLot.objects.create(
        collection_request=request, quantity=listing.quantity,
        expires_at=listing.expires_at, received_at=now,
    )


def subsidy_fixture(ngo, manager, person, *, percentage, budget):
    """Authorize a real shared budget and assign the current personal rate."""
    from services.finance_service.apps.live_workflows.models import PersonalSubsidyRate
    from .welfare import authorize_budget
    from .workflow_common import Context

    PersonalSubsidyRate.objects.create(
        ngo=ngo, beneficiary=person, percentage=percentage,
        effective_from=timezone.now()-timedelta(days=1),
        reason="Synthetic personal subsidy rate", recorded_by=manager,
    )
    authorize_budget(Context(manager, "ngo", ngo, True), today().replace(day=1), budget)


def confirm_fixture(ngo, manager, person):
    evidence(person)
    review(ngo, manager, cases(ngo, [person])[person.pk], decision())


class AllocationTests(SimpleTestCase):
    def test_deadlines_and_reach(self):
        self.assertEqual(plan([(1, 5, 4)], [(1, 5, 4, False)]), {})
        self.assertEqual(plan([(1, 2, 4)], [(1, 2, 1, False), (2, 2, 1, False)]),
                         {(1, 1): 1, (1, 2): 1})
        self.assertEqual(plan([(1, 1, 4)], [(1, 2, 1, True), (2, 2, 1, False)]), {(1, 2): 1})
        self.assertEqual(plan([(1, 1, 4), (2, 1, 3)], [(1, 1, 1, False)]), {(2, 1): 1})

    def test_against_exhaustive_search(self):
        rng = Random(2026)
        for _ in range(300):
            batches = [(i, rng.randint(1, 2), rng.randint(1, 4)) for i in range(2)]
            claims = [(i, rng.randint(1, 2), rng.randint(0, 3), rng.choice([True, False])) for i in range(3)]
            links = [(b, p) for b, _, end in batches for p, _, ready, _ in claims if ready < end]
            rank = {d: i for i, d in enumerate(sorted({b[2] for b in batches}))}

            def score(x):
                earned = [sum(x.get((b, p), 0) for b in range(2)) for p in range(3)]
                used = [sum(x.get((b, p), 0) for p in range(3)) for b in range(2)]
                if any(earned[i] > q for i, q, _, _ in claims) or any(used[i] > q for i, q, _ in batches):
                    return (-1, 0, 0)
                return (sum(used), sum(1 for i, _, _, prior in claims if not prior and earned[i]),
                        -sum(used[i] * rank[end] for i, _, end in batches))
            best = max(score(dict(zip(links, amounts))) for amounts in product(range(3), repeat=len(links)))
            result = plan(batches, claims)
            self.assertTrue(set(result).issubset(links))
            self.assertEqual(score(result), best)
            self.assertEqual(result, plan(batches[::-1], claims[::-1]))


class PortalFixture:
    def setUp(self):
        self.client = APIClient()
        self.users = get_user_model().objects
        self.ngo = App.objects.create(user=self.users.create_user("ngo"), full_name="Demo",
            role="ngo", status="approved", membership_plan="annual", membership_started_on=today(),
            membership_expires_on=today()+timedelta(days=100))
        self.manager = self.users.create_user("manager")
        NgoAdministrator.objects.create(ngo=self.ngo, user=self.manager)
        self.client.force_login(self.manager)
        self.person = self.new_person("Alex")
        self.batch = FoodListing.objects.create(restaurant=self.users.create_user("restaurant"),
            ngo=self.ngo, title="Meals", status="collected", unit="portions", quantity=4,
            expires_at=timezone.now()+timedelta(days=1))
        self.lot = collected_lot_fixture(self.batch, self.manager)
        self.collection = self.lot.collection_request

    def new_person(self, name):
        u = self.users.create_user(name)
        App.objects.create(user=u, requested_ngo=self.ngo, role="beneficiary", status="approved")
        p = Beneficiary.objects.create(user=u, ngo_reference=str(self.ngo.pk), full_name=name,
            account_status="active", card_status="active", digital_id=name, issued_at=today()-timedelta(days=1),
            expires_at=today()+timedelta(days=30), lab_percent=50, monthly_limit=100, medicine_percent=50)
        evidence(p)
        return p

    def case(self):
        return cases(self.ngo, [self.person])[self.person.pk]

    def post(self, **kwargs):
        data = dict(action="review", person=self.person.pk, token=case_token(self.case()), **decision())
        data.update(kwargs)
        return self.client.post("/ngo/aid/", data)



@override_settings(CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True)
class ReviewTests(PortalFixture, TestCase):
    def test_confirmation_and_subsidy_survive_logout_and_new_sessions(self):
        from django.urls import reverse
        from .authentication import token_hash
        from .models import MobileSession

        self.post()
        subsidy_fixture(self.ngo, self.manager, self.person, percentage=40, budget=100)
        saved = EligibilityReview.objects.get()
        self.assertTrue(self.case().eligible)
        self.assertEqual(self.client.post(reverse("web_logout")).status_code, 302)
        self.client.force_login(self.manager)
        page = self.client.get("/account/?section=eligibility")
        self.assertContains(page, "Eligibility confirmed through")
        self.assertContains(page, "View confirmation")
        self.assertContains(page, "Review or renew eligibility")
        self.assertContains(page, 'value="' + saved.valid_through.isoformat() + '"')
        self.assertContains(self.client.get("/account/?section=subsidies"), "Confirmed")

        api = APIClient()
        def login(token):
            MobileSession.objects.create(user=self.person.user, token_hash=token_hash(token),
                                         expires_at=timezone.now()+timedelta(hours=1))
            api.credentials(HTTP_AUTHORIZATION="Bearer " + token)

        for token in ("first-synthetic-session", "second-synthetic-session"):
            login(token)
            profile = api.get("/api/mobile/v1/beneficiary/me/")
            self.assertEqual(profile.status_code, 200)
            self.assertEqual(profile.json()["dashboard"]["eligibility"]["status"], "Confirmed")
            card = api.get("/api/mobile/v1/beneficiary/me/digital-id/").json()
            self.assertEqual(card["status"], "active")
            self.assertEqual(card["subsidy"]["status"], "active")
            self.assertEqual(float(card["subsidy"]["medicine_percent"]), 40)
            self.assertEqual(card["subsidy"]["eligibility_valid_through"], saved.valid_through.isoformat())
            self.assertEqual(api.post("/api/mobile/v1/auth/logout/").status_code, 204)
            self.assertEqual(api.get("/api/mobile/v1/beneficiary/me/").status_code, 401)
        self.assertEqual(EligibilityReview.objects.get().pk, saved.pk)
        self.assertTrue(self.case().eligible)

    def test_repeat_photo_upload_does_not_invalidate_confirmation(self):
        from io import BytesIO
        from django.core.files.uploadedfile import SimpleUploadedFile
        from django.urls import reverse
        from PIL import Image
        from .models import BeneficiaryPhoto, BeneficiaryCorrection, NgoActivity

        def picture(color):
            out = BytesIO()
            Image.new("RGB", (420, 560), color).save(out, format="PNG")
            return out.getvalue()

        self.person.address = "Synthetic address"
        self.person.save()
        RegistrationDocument.objects.filter(application__user=self.person.user, kind="photo").update(
            content=picture("red"))
        photo_url = reverse("live_ngo_beneficiary_photo", args=[self.person.pk])
        edit_url = reverse("live_ngo_beneficiary_edit", args=[self.person.pk])
        def upload(url, color, **values):
            return self.client.post(url, dict(
                photo=SimpleUploadedFile("photo.png", picture(color), content_type="image/png"), **values))

        self.post()
        self.assertTrue(self.case().eligible)
        initial = self.case().fingerprint
        self.assertEqual(upload(photo_url, "red").status_code, 302)
        self.assertFalse(BeneficiaryPhoto.objects.exists())
        self.assertEqual(self.case().fingerprint, initial)
        self.assertTrue(self.case().eligible)

        self.assertEqual(upload(photo_url, "blue").status_code, 302)
        self.assertEqual(self.case().status, "Evidence needs review")
        saved = BeneficiaryPhoto.objects.get()
        self.post()
        self.assertTrue(self.case().eligible)
        approved = self.case().fingerprint
        self.assertEqual(upload(photo_url, "blue").status_code, 302)
        self.assertEqual(upload(edit_url, "blue", full_name=self.person.full_name,
                                cnic=self.person.cnic, address=self.person.address,
                                reason="Confirm current details").status_code, 302)
        self.assertEqual(BeneficiaryPhoto.objects.get().updated_at, saved.updated_at)
        self.assertEqual(self.case().fingerprint, approved)
        self.assertTrue(self.case().eligible)
        self.assertEqual(EligibilityReview.objects.count(), 2)
        self.assertEqual(NgoActivity.objects.filter(action="beneficiary_photo_updated").count(), 1)
        self.assertFalse(BeneficiaryCorrection.objects.exists())

    def test_subsidy_expiry_and_card_status_do_not_revoke_review(self):
        from services.finance_service.apps.live_workflows.models import PersonalSubsidyRate
        from .subsidy_portal import attach_card_subsidies

        self.post()
        subsidy_fixture(self.ngo, self.manager, self.person, percentage=40, budget=100)
        def coverage():
            return attach_card_subsidies(self.ngo, [self.person])[0].subsidy

        self.assertEqual(coverage()["status"], "active")
        self.person.card_status = "blocked"
        self.person.save()
        self.assertEqual(coverage()["status"], "inactive")
        self.assertEqual(coverage()["eligibility_status"], "Confirmed")
        self.assertIn("Eligibility is still confirmed", coverage()["inactive_reason"])
        self.person.card_status = "active"
        self.person.save()
        PersonalSubsidyRate.objects.update(effective_until=timezone.now()-timedelta(seconds=1))
        self.assertEqual(coverage()["status"], "expired")
        self.assertIn("subsidy has expired", coverage()["inactive_reason"])
        self.assertEqual(coverage()["eligibility_status"], "Confirmed")
        self.assertTrue(self.case().eligible)

    def test_human_checks_and_clarification(self):
        self.assertContains(self.client.get("/account/?section=eligibility"), "Download identity")
        self.post(basis="document")
        self.post(need="")
        self.post(until="2000-02-02")
        self.assertFalse(EligibilityReview.objects.exists())
        token = case_token(self.case())
        self.post()
        self.assertTrue(self.case().eligible)
        self.post(token=token, decision="clarify")
        self.assertEqual(EligibilityReview.objects.count(), 1)
        self.post(decision="clarify", message="Please verify the address.")
        self.assertFalse(self.case().eligible)
        self.client.force_authenticate(self.person.user)
        status = self.client.get("/api/mobile/v1/beneficiary/me/").json()["dashboard"]["eligibility"]
        self.assertEqual(status["message"], "Please verify the address.")
        self.assertNotIn("policy", status)

    def test_duplicate_missing_documents_and_changed_records(self):
        second = self.new_person("Second")
        second.cnic = self.person.cnic.replace("-", "")
        second.save()
        self.post()
        self.assertFalse(self.case().eligible)
        evidence(second)
        RegistrationDocument.objects.filter(application__user=self.person.user, kind="identity").delete()
        self.post()
        self.assertFalse(EligibilityReview.objects.exists())
        evidence(self.person)
        self.post()
        self.assertTrue(self.case().eligible)
        EligibilityReview.objects.update(valid_through=today()-timedelta(days=1))
        self.assertFalse(self.case().eligible)
        self.post()
        self.person.address = "Changed"
        self.person.save()
        self.assertFalse(self.case().eligible)

    def test_role_tenant_and_session_checks(self):
        outsider = self.new_person("Outside")
        outsider.ngo_reference = "other"
        outsider.save()
        self.assertEqual(self.post(person=outsider.pk).status_code, 404)
        self.client.force_login(self.ngo.user)
        self.assertEqual(self.post().status_code, 403)
        self.assertEqual(self.client.get("/account/?section=planner").status_code, 403)
        self.client.force_login(self.manager)
        self.ngo.membership_access_version += 1
        self.ngo.save()
        self.assertEqual(self.post().status_code, 403)
        self.assertFalse(EligibilityReview.objects.exists())

    def test_preview_commit_and_replay(self):
        self.post()
        self.post(action="need", portions=3, ready="00:01")
        self.assertEqual(FoodNeed.objects.count(), 1)
        self.assertContains(self.client.get("/account/?section=planner"), "Confirm 3 portions")
        t = preview(self.ngo)["token"]
        self.assertFalse(FoodAllocation.objects.exists())
        # A change in the actual collected stock makes the old preview stale.
        self.collection.collected_quantity = 2
        self.collection.save(update_fields=["collected_quantity"])
        self.lot.quantity = 2
        self.lot.save(update_fields=["quantity"])
        self.post(action="commit", token=t)
        self.assertFalse(FoodAllocation.objects.exists())
        fresh = preview(self.ngo)["token"]
        self.post(action="commit", token=fresh)
        self.post(action="commit", token=fresh)
        self.assertEqual(FoodAllocation.objects.get().quantity, 2)
        self.assertEqual(preview(self.ngo)["requested"], 1)

    def test_expired_or_incompatible_lots_and_blocked_id(self):
        self.post()
        self.post(action="need", portions=5, ready="00:01")
        self.assertEqual(preview(self.ngo)["assigned"], 4)
        t = preview(self.ngo)["token"]
        self.person.card_status = "blocked"
        self.person.save()
        self.post(action="commit", token=t)
        self.assertFalse(FoodAllocation.objects.exists())
        self.person.card_status = "active"
        self.person.save()
        for changes in [dict(unit="kg"), dict(status="cancelled"), dict(expires_at=timezone.now())]:
            FoodListing.objects.filter(pk=self.batch.pk).update(**changes)
            self.assertEqual(preview(self.ngo)["assigned"], 0)
            self.batch.save()
            self.assertEqual(preview(self.ngo)["assigned"], 4)

    def test_manual_allocation_and_plan_share_limits(self):
        url = "/api/mobile/v1/workflows/food/"
        payload = dict(action="allocate", record_id=self.batch.pk, lot_id=self.lot.pk, beneficiary=self.person.pk, quantity=2)
        self.assertEqual(self.client.post(url, payload).status_code, 400)
        self.post()
        self.post(action="need", portions=3, ready="00:01")
        self.assertEqual(self.client.post(url, payload).status_code, 200)
        self.assertEqual(self.client.post(url, payload).status_code, 400)
        self.assertEqual(preview(self.ngo)["assigned"], 1)

    def test_late_failure_rolls_back_entire_batch(self):
        self.post()
        self.post(action="need", portions=4, ready="00:01")
        self.person = self.new_person("Other")
        self.post()
        self.post(action="need", portions=1, ready="00:01")
        t = preview(self.ngo)["token"]
        with patch("services.food_service.apps.live_workflows.distribution.notice",
                   side_effect=[None, RuntimeError("simulated error")]):
            with self.assertRaises(RuntimeError):
                self.post(action="commit", token=t)
        self.assertFalse(FoodAllocation.objects.exists())

    def test_subsidies_require_confirmation_at_reservation_and_authorization(self):
        lab, pharmacy = [self.users.create_user(x) for x in ["lab", "pharmacy"]]
        for u in (lab, pharmacy):
            App.objects.create(user=u, role=u.username, requested_ngo=self.ngo, status="approved")
        slot = LabTest.objects.create(lab=lab, ngo=self.ngo, price=50, capacity=1, name="Test",
                                      starts_at=timezone.now()+timedelta(days=1))
        rx = Prescription.objects.create(beneficiary=self.person.user, pharmacy=pharmacy, ngo=self.ngo)
        api = APIClient()

        def send(user, module, action, pk, **data):
            api.force_authenticate(user)
            return api.post("/api/mobile/v1/workflows/"+module+"/", dict(action=action, record_id=pk, **data))
        subsidy_fixture(self.ngo, self.manager, self.person, percentage=50, budget=100)
        # Without eligibility confirmation, reject a discounted lab quote;
        # full-price service remains available but no subsidy is reserved.
        self.assertEqual(send(self.person.user, "lab", "book", slot.pk, expected_due=25).status_code, 400)
        self.assertFalse(Booking.objects.exists())
        self.assertEqual(send(pharmacy, "pharmacy", "review", rx.pk, quoted_amount=50,
                              pharmacy_note="checked").status_code, 200)
        rx.refresh_from_db()
        self.assertEqual(rx.subsidy, 0)
        self.assertEqual(send(self.person.user, "pharmacy", "cancel", rx.pk).status_code, 200)
        self.post()
        self.assertEqual(send(self.person.user, "lab", "book", slot.pk, expected_due=25).status_code, 200)
        self.assertEqual(Booking.objects.get().subsidy, 25)
        rx = Prescription.objects.create(beneficiary=self.person.user, pharmacy=pharmacy, ngo=self.ngo)
        self.assertEqual(send(pharmacy, "pharmacy", "review", rx.pk, quoted_amount=50,
                              pharmacy_note="checked").status_code, 200)
        rx.refresh_from_db()
        self.assertEqual(rx.subsidy, 25)
        self.post(decision="clarify")
        self.assertEqual(send(lab, "lab", "approve", Booking.objects.get().pk).status_code, 400)
        self.assertEqual(send(pharmacy, "pharmacy", "dispense", rx.pk, pharmacy_note="checked").status_code, 400)


@override_settings(CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True)
class ConcurrentPlanTests(PortalFixture, TransactionTestCase):
    @skipUnlessDBFeature("has_select_for_update")
    def test_two_sessions_confirm_same_preview(self):
        from concurrent.futures import ThreadPoolExecutor
        from threading import Barrier
        from django.db import connections
        self.post()
        self.post(action="need", portions=4, ready="00:01")
        token = preview(self.ngo)["token"]
        barrier = Barrier(2)

        def submit(_):
            try:
                client = APIClient()
                client.force_login(get_user_model().objects.get(pk=self.manager.pk))
                barrier.wait(timeout=10)
                return client.post("/ngo/aid/", dict(action="commit", token=token)).status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as executor:
            self.assertEqual(list(executor.map(submit, range(2))), [302, 302])
        self.assertEqual(FoodAllocation.objects.get().quantity, 4)
