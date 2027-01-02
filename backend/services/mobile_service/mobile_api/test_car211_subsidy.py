"""Synthetic CAR-211 regression coverage; no live beneficiaries or credentials."""
from datetime import timedelta
from decimal import Decimal as D

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from services.finance_service.apps.live_workflows.models import PersonalSubsidyRate
from services.finance_service.apps.live_workflows.rate_periods import current_rate
from services.notification_service.apps.live_workflows.models import Notice
from services.lab_service.apps.live_workflows.models import Booking, LabTest
from services.pharmacy_service.apps.live_workflows.models import Prescription
from .eligibility import today
from .models import Beneficiary, NgoAdministrator, RegistrationApplication as App
from .test_aid import confirm_fixture, subsidy_fixture
from .welfare import allowance, discount, record_quote, confirm_quote, usage
from rest_framework.exceptions import ValidationError


class SubsidyStoryTests(TestCase):
    def setUp(self):
        self.users = get_user_model().objects
        self.client = APIClient()
        self.ngo, self.manager = self.organization("First")
        self.other, self.other_manager = self.organization("Other")
        self.person = self.beneficiary("A", self.ngo, self.manager)
        self.second = self.beneficiary("B", self.ngo, self.manager)
        self.foreign = self.beneficiary("C", self.other, self.other_manager)
        self.client.force_login(self.ngo.user)

    def organization(self, label):
        owner = self.users.create_user(label+"-owner@example.test")
        manager = self.users.create_user(label+"-admin@example.test")
        ngo = App.objects.create(user=owner, role="ngo", status="approved", full_name=label+" NGO",
                                 membership_plan="annual", membership_started_on=today(),
                                 membership_expires_on=today()+timedelta(days=60))
        NgoAdministrator.objects.create(ngo=ngo, user=manager)
        return ngo, manager

    def beneficiary(self, label, ngo, manager):
        user = self.users.create_user(label+"-beneficiary@example.test")
        App.objects.create(user=user, role="beneficiary", requested_ngo=ngo, status="approved")
        person = Beneficiary.objects.create(user=user, ngo_reference=str(ngo.pk), ngo_name=ngo.full_name,
                                            full_name=label+" beneficiary", account_status="active",
                                            digital_id="CAR211-"+label, card_status="active",
                                            issued_at=today(), expires_at=today()+timedelta(days=30))
        confirm_fixture(ngo, manager, person)
        return person

    def assign(self, person, version=0, **data):
        return self.client.post(reverse("live_assign_subsidy", args=[person.pk]), {
            "medicine_percentage": "40", "lab_percentage": "75", "monthly_limit": "1500",
            "reason": "Private assessment", "version": version, **data})

    def authorize_budget(self, amount="10000"):
        self.client.force_login(self.manager)
        self.assertEqual(self.client.post(reverse("live_subsidy_budget"), {"amount": amount}).status_code, 302)
        self.client.force_login(self.ngo.user)

    def oversight(self, person, version, status):
        return self.client.post(reverse("live_subsidy_oversight", args=[person.pk]), {
            "version": version, "status": status, "reason": "Private oversight",
        })

    def card(self, person):
        self.client.force_authenticate(person.user)
        response = self.client.get("/api/mobile/v1/beneficiary/me/digital-id/")
        self.assertEqual(response.status_code, 200)
        self.client.force_authenticate(None)
        return response.json()

    def test_independent_rates_card_refresh_and_history(self):
        page = self.client.get("/account/?section=subsidies")
        self.assertContains(page, "Medicine preset")
        self.assertContains(page, "Laboratory preset")
        self.assertContains(page, self.person.full_name)
        self.assertNotContains(page, self.foreign.full_name)
        self.authorize_budget()
        self.assertEqual(self.assign(self.person).status_code, 302)
        self.assign(self.second, medicine_percentage="50", lab_percentage="25")
        first = current_rate(self.ngo, self.person)
        self.assertEqual(first.percent_for("medicine"), D("40"))
        self.assertEqual(first.percent_for("lab"), D("75"))
        self.assertTrue(Notice.objects.filter(recipient=self.person.user).exists())
        a = self.card(self.person)
        b = self.card(self.second)
        self.assertEqual(a["ngo_name"], self.ngo.full_name)
        self.assertEqual(a["subsidy"]["status"], "active")
        self.assertEqual(D(str(a["subsidy"]["medicine_percent"])), 40)
        self.assertEqual(D(str(a["subsidy"]["lab_percent"])), 75)
        self.assertEqual(D(str(b["subsidy"]["medicine_percent"])), 50)
        self.assertNotIn("Private assessment", str(a))
        self.assertNotIn(self.second.digital_id, str(a))
        self.client.force_login(self.ngo.user)
        self.assign(self.person, first.pk, medicine_percentage="60", lab_percentage="25")
        first.refresh_from_db()
        self.assertIsNotNone(first.closed_at)
        self.assertEqual(first.closed_by, self.ngo.user)
        self.assertEqual(first.percent_for("medicine"), 40)
        updated = self.card(self.person)
        self.assertEqual(updated["digital_id"], a["digital_id"])
        self.assertEqual(D(str(updated["subsidy"]["medicine_percent"])), 60)
        self.assertEqual(D(str(self.card(self.second)["subsidy"]["medicine_percent"])), 50)

    def test_quote_category_and_old_rate_compatibility(self):
        self.authorize_budget()
        self.assign(self.person)
        self.person.refresh_from_db()
        plan = allowance(self.person, self.ngo)
        self.assertEqual(discount(plan, 1000, "medicine"), D("400"))
        self.assertEqual(discount(plan, 1000, "lab"), D("750"))
        self.assertEqual(discount(plan, 0, "food"), D("0"))
        lab = Booking()
        rx = Prescription()
        record_quote(lab, plan, 1000, "lab")
        record_quote(rx, plan, 1000, "medicine")
        self.assertEqual(lab.subsidy_rate_percent, 75)
        self.assertEqual(rx.subsidy_rate_percent, 40)
        rate = current_rate(self.ngo, self.person)
        self.assign(self.person, rate.pk, medicine_percentage="10", lab_percentage="10")
        with self.assertRaises(ValidationError):
            confirm_quote(lab, self.person, self.ngo, "lab", 1000)
        subsidy_fixture(self.ngo, self.manager, self.second, percentage=50, budget=10000)
        legacy = current_rate(self.ngo, self.second)
        self.assertEqual(legacy.percent_for("lab"), 50)
        self.assertEqual(legacy.percent_for("medicine"), 50)

    def test_real_lab_and_pharmacy_reservations_and_release(self):
        from services.lab_service.apps.live_workflows.workflows import perform as lab_action
        from services.pharmacy_service.apps.live_workflows.workflows import perform as med_action
        from .workflow_common import Context

        self.authorize_budget()
        self.assign(self.person, monthly_limit="1000")
        lab = self.users.create_user("lab@example.test")
        pharmacy = self.users.create_user("pharmacy@example.test")
        for user, role in ((lab, "lab"), (pharmacy, "pharmacy")):
            App.objects.create(user=user, role=role, requested_ngo=self.ngo, status="approved")
        ben_ctx = Context(self.person.user, "beneficiary", self.ngo, True)
        pharmacy_ctx = Context(pharmacy, "pharmacy", self.ngo, True)
        slot = LabTest.objects.create(lab=lab, ngo=self.ngo, name="Synthetic test",
            price=1000, starts_at=timezone.now()+timedelta(hours=1), capacity=2)
        lab_action(ben_ctx, "book", slot.pk, {"expected_due":"250"}, {})
        booking = Booking.objects.get(beneficiary=self.person.user)
        self.assertEqual(booking.subsidy, 750)
        rx = Prescription.objects.create(beneficiary=self.person.user, ngo=self.ngo, pharmacy=pharmacy,
                                         document=b"synthetic", document_type="text/plain")
        med_action(pharmacy_ctx, "review", rx.pk, {"quoted_amount":"1000", "pharmacy_note":"Reviewed"}, {})
        rx.refresh_from_db()
        self.assertEqual(rx.subsidy_rate_percent, 40)
        self.assertEqual(rx.subsidy, 250)
        self.assertEqual(rx.subsidy_cap_reason, "allowance")
        month = today().replace(day=1)
        self.assertEqual(usage(self.ngo, month), 1000)
        self.client.force_login(self.ngo.user)
        rate = current_rate(self.ngo, self.person)
        self.assign(self.person, rate.pk, monthly_limit="999")
        self.assertEqual(current_rate(self.ngo, self.person).pk, rate.pk)
        for _ in range(2):
            lab_action(ben_ctx, "cancel", booking.pk, {}, {})
        self.assertEqual(usage(self.ngo, month), 250)

    def test_zero_unassigned_suspended_expired_and_validity(self):
        self.assertEqual(self.card(self.person)["subsidy"]["status"], "unassigned")
        self.client.force_login(self.ngo.user)
        self.assign(self.person, medicine_percentage="0", lab_percentage="0",
                    valid_through=str(today()+timedelta(days=1)))
        row = current_rate(self.ngo, self.person)
        card = self.card(self.person)["subsidy"]
        self.assertEqual(card["status"], "active")
        self.assertEqual(D(str(card["medicine_percent"])), 0)
        self.assertEqual(card["valid_through"], str(today()+timedelta(days=1)))
        self.client.force_login(self.manager)
        self.assertEqual(self.oversight(self.person, row.pk, "suspended").status_code, 302)
        self.assertEqual(self.card(self.person)["subsidy"]["status"], "suspended")
        PersonalSubsidyRate.objects.create(ngo=self.ngo, beneficiary=self.second, percentage=50,
            effective_from=timezone.now()-timedelta(days=3), effective_until=timezone.now()-timedelta(days=1),
            reason="Private", recorded_by=self.manager)
        self.assertEqual(self.card(self.second)["subsidy"]["status"], "expired")
        self.assertEqual(discount(allowance(self.foreign, self.other), 0, "food"), 0)

    def test_validation_permissions_and_stale_assignment(self):
        for bad in ({"medicine_percentage":"101"}, {"lab_percentage":"-1"},
                    {"medicine_percentage":"NaN"}, {"monthly_limit":"-10"},
                    {"valid_through":str(today()-timedelta(days=1))}):
            self.assign(self.person, **bad)
            self.assertFalse(PersonalSubsidyRate.objects.exists())
        self.assertEqual(self.assign(self.foreign).status_code, 404)
        self.assign(self.person)
        self.assign(self.person, medicine_percentage="90")
        self.assertEqual(PersonalSubsidyRate.objects.count(), 1)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get("/account/?section=subsidies"), "Subsidy oversight")
        self.assertEqual(self.assign(self.person).status_code, 403)
        self.client.force_login(self.person.user)
        self.assertEqual(self.assign(self.person).status_code, 403)
        self.client.force_login(self.ngo.user)
        session = self.client.session
        session["cg_membership_version"] = 999
        session.save()
        self.assertEqual(self.assign(self.person).status_code, 403)

    def test_assignment_and_oversight_are_distinct_roles(self):
        self.assertContains(self.client.get("/account/"), "Assign subsidies")
        staff_page = self.client.get("/account/?section=subsidies")
        self.assertContains(staff_page, "Save assignment")
        self.assertNotContains(staff_page, "Save authorized budget")
        self.assertEqual(self.client.post(reverse("live_subsidy_budget"), {"amount":"10000"}).status_code, 403)
        self.assertEqual(self.oversight(self.person, 1, "suspended").status_code, 403)
        self.assign(self.person, valid_through=str(today()+timedelta(days=12)))
        first = current_rate(self.ngo, self.person)
        self.assertEqual(first.recorded_by, self.ngo.user)
        self.assertEqual(self.assign(self.person, first.pk, status="active").status_code, 403)
        self.client.force_login(self.manager)
        admin_page = self.client.get("/account/?section=subsidies")
        self.assertContains(admin_page, "Subsidy oversight")
        self.assertContains(admin_page, "Suspend coverage")
        self.assertContains(admin_page, "Save authorized budget")
        self.assertContains(admin_page, self.person.full_name)
        self.assertContains(admin_page, self.second.full_name)
        self.assertNotContains(admin_page, self.foreign.full_name)
        self.assertNotContains(admin_page, "Save assignment")
        self.assertEqual(self.assign(self.second).status_code, 403)
        self.assertEqual(self.oversight(self.foreign, first.pk, "suspended").status_code, 404)
        self.assertEqual(self.oversight(self.person, first.pk, "suspended").status_code, 302)
        suspended = current_rate(self.ngo, self.person)
        initial_end = first.effective_until
        self.assertEqual(suspended.effective_until, initial_end)
        self.assertEqual(suspended.status, "suspended")
        self.assertEqual(suspended.percent_for("medicine"), 40)
        self.assertEqual(suspended.percent_for("lab"), 75)
        self.assertEqual(suspended.recorded_by, self.manager)
        self.assertEqual(discount(allowance(Beneficiary.objects.get(pk=self.person.pk), self.ngo), 1000, "lab"), 0)
        self.oversight(self.person, first.pk, "active")  # stale form cannot reinstate
        self.assertEqual(current_rate(self.ngo, self.person).pk, suspended.pk)
        self.client.force_login(self.ngo.user)
        self.assign(self.person, suspended.pk, medicine_percentage="50", lab_percentage="60",
                    valid_through=str(today()+timedelta(days=12)))
        updated = current_rate(self.ngo, self.person)
        self.assertEqual(updated.status, "suspended")
        self.assertEqual(updated.percent_for("medicine"), 50)
        self.assertEqual(self.oversight(self.person, updated.pk, "active").status_code, 403)
        self.client.force_login(self.manager)
        self.assertEqual(self.oversight(self.person, updated.pk, "active").status_code, 302)
        reinstated = current_rate(self.ngo, self.person)
        self.assertEqual(reinstated.status, "active")
        self.assertEqual(reinstated.percent_for("medicine"), 50)
        self.assertEqual(reinstated.percent_for("lab"), 60)
        self.assertEqual(self.card(self.person)["subsidy"]["status"], "active")

    def test_compact_card_stays_tenant_scoped(self):
        self.assign(self.person)
        page = self.client.get("/account/?section=digital-ids")
        self.assertContains(page, 'class="cg-id-surface"')
        self.assertContains(page, "CareGrid · DIGITAL ID")
        self.assertContains(page, self.person.digital_id)
        self.assertContains(page, "40%")
        self.assertContains(page, "75%")
        self.assertNotContains(page, self.foreign.digital_id)
        self.assertNotContains(page, "Private assessment")

    def test_separate_membership_admin_pages_and_access(self):
        member = self.users.create_user("membership@example.test", is_staff=True)
        member.groups.add(Group.objects.get_or_create(name="CareGrid Membership Admin")[0])
        directory = reverse("ngo_administrators")
        detail = reverse("ngo_administrator_detail", args=[self.ngo.pk])
        self.assertEqual(self.client.get(directory).status_code, 403)
        self.assertEqual(self.client.get(detail).status_code, 403)
        self.client.force_login(member)
        self.assertContains(self.client.get(directory), "First NGO")
        self.assertContains(self.client.get(detail), "Save credentials")
        dashboard = self.client.get(reverse("registration_reviews"))
        self.assertContains(dashboard, f'href="{directory}"')
        self.assertNotContains(dashboard, "{% url")
        NgoAdministrator.objects.filter(ngo=self.other).delete()
        other_detail = reverse("ngo_administrator_detail", args=[self.other.pk])
        self.assertContains(self.client.get(other_detail), "Create administrator")
        self.assertRedirects(self.client.post(reverse("live_create_ngo_admin", args=[self.other.pk]), {
            "email":"new-admin@example.test", "password":"Strong-Example-69!",
            "confirm_password":"Strong-Example-69!"}), other_detail)
        link = NgoAdministrator.objects.get(ngo=self.other)
        self.assertFalse(link.user.is_staff)
        self.assertRedirects(self.client.post(reverse("live_manage_ngo_admin", args=[self.other.pk]),
                                              {"action":"remove"}), other_detail)
        link.user.refresh_from_db()
        self.assertFalse(link.user.is_active)

    def test_private_review_flags_and_daily_replacement(self):
        from .models import FoodNeed, EligibilityReview
        from services.food_service.apps.live_workflows.models import FoodListing, FoodAllocation
        url = "/api/mobile/v1/workflows/aid/"
        self.client.force_authenticate(self.manager)
        params = {"person": self.person.pk}
        summary = self.client.get(url, params).json()
        self.assertTrue(summary["eligible"])
        self.assertTrue(summary["source"])
        self.assertNotIn("documents", summary)
        food = FoodListing.objects.create(restaurant=self.users.create_user("kitchen"), ngo=self.ngo,
            title="Rice", quantity=4, unit="portions", expires_at=timezone.now()+timedelta(hours=1))
        FoodAllocation.objects.create(listing=food, beneficiary=self.person.user, quantity=2, assigned_by=self.manager)
        data = dict(params, action="need", ready="12:00")
        for qty, remaining in [(5, 3), (6, 4)]:
            result = self.client.post(url, dict(data, portions=qty), format="json")
            self.assertEqual(result.json()["remaining"], remaining)
            self.assertIn("12:00:00+05:00", result.json()["ready"])
        self.assertEqual(self.client.post(url, dict(data, portions=1)).status_code, 400)
        self.assertEqual(self.client.post(url, dict(data, portions=8, ready="25:10")).status_code, 400)
        self.client.force_authenticate(self.other_manager)
        self.assertEqual(self.client.get(url, params).status_code, 404)
        self.assertEqual(self.client.post(url, dict(data, portions=8)).status_code, 404)
        self.assertEqual(FoodNeed.objects.get().portions, 6)
        self.client.force_authenticate(self.person.user)
        self.assertEqual(self.client.get(url, params).status_code, 403)
        self.client.force_authenticate(self.manager)
        self.person.card_status = "blocked"
        self.person.save()
        self.assertFalse(self.client.get(url, params).json()["eligible"])
        self.person.card_status = "active"
        self.person.save()
        EligibilityReview.objects.filter(beneficiary=self.person).update(valid_through=today()-timedelta(days=1))
        self.assertTrue(self.client.get(url, params).json()["review_required"])
        self.assertEqual(self.client.post(url, dict(data, portions=8)).status_code, 400)
        self.client.force_authenticate(self.ngo.user)
        rate = dict(params, action="assign_rate", version=0, medicine_percentage=50,
                    lab_percentage=50, monthly_limit=100, reason="Private")
        self.assertEqual(self.client.post(url, rate).status_code, 400)
        self.assertFalse(PersonalSubsidyRate.objects.exists())

    def test_scheduled_terms_and_private_end(self):
        self.assertEqual(self.assign(self.person, automated=True).status_code, 403)
        self.assign(self.person)
        first = current_rate(self.ngo, self.person)
        start = today() + timedelta(days=2)
        self.assign(self.person, first.pk, medicine_percentage=60, effective_from=start)
        self.assign(self.person, first.pk, medicine_percentage=80, effective_from=start)
        self.assertEqual(current_rate(self.ngo, self.person).percentage, 40)
        self.assertEqual(current_rate(self.ngo, self.person, timezone.now()+timedelta(days=3)).percentage, 60)
        self.assertEqual(PersonalSubsidyRate.objects.count(), 2)
        self.assign(self.second, medicine_percentage=50)
        second = current_rate(self.ngo, self.second)
        self.client.force_login(self.manager)
        self.oversight(self.second, second.pk, "ended")
        self.assertIsNone(current_rate(self.ngo, self.second))
        second.refresh_from_db()
        self.assertEqual(second.end_reason, "Private oversight")
        self.assertNotIn(second.end_reason, str(self.card(self.second)))
