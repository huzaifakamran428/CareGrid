"""API and role isolation tests. Use a disposable database, never real data."""
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from datetime import timedelta
from uuid import uuid4
from rest_framework.test import APIClient
from .models import RegistrationApplication as App, Beneficiary, NgoAdministrator, SupportComplaint
from services.food_service.apps.live_workflows.models import FoodCollectionLot, FoodListing
from services.lab_service.apps.live_workflows.models import LabTest, Booking
from services.pharmacy_service.apps.live_workflows.models import Prescription
from services.finance_service.apps.live_workflows.models import Donation
from services.feedback_service.apps.live_workflows.models import ServiceRating
from services.notification_service.apps.live_workflows.models import Notice
from services.admin_service.apps.live_workflows.models import WorkflowAudit

@override_settings(CAREGRID_SHARED_CORE=False,CAREGRID_INTEGRATED_ADMIN=True)
class WorkflowTests(TestCase):
    def setUp(self):
        self.U=get_user_model(); self.client=APIClient()
        self.ngo=self.make_ngo('ngo')
        self.other=self.make_ngo('other-ngo')
        self.manager=self.U.objects.create_user('manager')
        NgoAdministrator.objects.create(user=self.manager,ngo=self.ngo)
        self.restaurant=self.make_user('restaurant',self.ngo)
        self.sponsor=self.make_user('sponsor',self.ngo)
        self.lab=self.make_user('lab',self.ngo)
        self.pharmacy=self.make_user('pharmacy',self.ngo)
        self.ben=self.make_user('beneficiary',self.ngo)
        self.outside=self.make_user('beneficiary',self.other,suffix='2')
        self.admin=self.U.objects.create_superuser('admin','admin@example.test','Testing123!xyz')
        self.future=(timezone.now()+timedelta(days=3)).isoformat()
    def make_ngo(self,name):
        return App.objects.create(user=self.U.objects.create_user(name),role='ngo',status='approved',full_name=name,membership_started_on=timezone.localdate(),membership_expires_on=timezone.localdate()+timedelta(days=100),membership_plan='annual')
    def make_user(self,role,ngo,suffix=''):
        user=self.U.objects.create_user(role+suffix)
        App.objects.create(user=user,role=role,requested_ngo=ngo,status='approved',full_name=role+suffix)
        if role=='beneficiary': Beneficiary.objects.create(user=user,ngo_reference=str(ngo.pk),ngo_name=ngo.full_name,full_name=role+suffix,account_status='active',digital_id='TEST-'+role+suffix,card_status='active',issued_at=timezone.localdate(),expires_at=timezone.localdate()+timedelta(days=100))
        return user
    def call(self,user,module,action=None,pk=None,expected=200,multipart=False,**data):
        self.client.force_authenticate(user)
        url='/api/mobile/v1/workflows/'+module+'/'
        if action:
            payload={'action':action,**data}
            if pk is not None: payload['record_id']=str(pk)
            res=self.client.post(url,payload,format='multipart' if multipart else 'json')
        else: res=self.client.get(url)
        self.assertEqual(res.status_code,expected,getattr(res,'data',None))
        return res
    def confirm_welfare(self):
        from .test_aid import confirm_fixture
        confirm_fixture(self.ngo, self.manager, Beneficiary.objects.get(user=self.ben))

    def test_food_workflow(self):
        self.confirm_welfare()
        self.call(self.restaurant,'food','create',title='Bread',food_type='Bakery',description='Fresh bread',quantity=12,unit='portions',pickup_address='Test pickup',expires_at=self.future,request_key=str(uuid4()))
        r=FoodListing.objects.get()
        self.call(self.manager,'food','request',r.pk,note='Test')
        self.call(self.ben,'food','request',r.pk,expected=403)
        self.call(self.restaurant,'food','approve',r.pk)
        self.call(self.manager,'food','collect',r.pk)
        from datetime import datetime, time
        from .eligibility import LOCAL, today
        from .models import FoodNeed
        person = Beneficiary.objects.get(user=self.ben)
        FoodNeed.objects.create(ngo=self.ngo, beneficiary=person, day=today(),
            portions=3, ready_at=datetime.combine(today(), time.min, LOCAL), recorded_by=self.manager)
        lot = FoodCollectionLot.objects.get(collection_request__listing=r)
        self.call(self.manager,'food','allocate',r.pk,lot_id=lot.pk,beneficiary=str(person.pk),quantity=3)
        self.assertEqual(len(self.call(self.ben,'food').data['records']),1)
        self.assertEqual(len(self.call(self.outside,'food').data['records']),0)
        self.call(self.manager,'food','deliver',r.pk)
        r.refresh_from_db();self.assertEqual(r.status,'distributed')
        self.assertEqual(WorkflowAudit.objects.count(),6)
        self.assertTrue(Notice.objects.filter(recipient=self.restaurant).exists())
    def test_lab_and_pharmacy(self):
        self.call(self.lab,'lab','create_test',name='Test panel',price='250.00',starts_at=self.future,capacity=1)
        t=LabTest.objects.get()
        self.call(self.outside,'lab','book',t.pk,expected=404)
        self.call(self.ben,'lab','book',t.pk)
        self.call(self.ben,'lab','book',t.pk,expected=400)
        b=Booking.objects.get()
        self.call(self.lab,'lab','approve',b.pk)
        self.call(self.lab,'lab','complete',b.pk,multipart=True,report=SimpleUploadedFile('test.pdf',b'%PDF-1.4 synthetic'))
        self.client.force_authenticate(self.outside)
        self.assertEqual(self.client.get(f'/api/mobile/v1/workflows/lab/{b.pk}/download/').status_code,404)
        self.client.force_authenticate(self.ben)
        self.assertEqual(self.client.get(f'/api/mobile/v1/workflows/lab/{b.pk}/download/').status_code,200)
        provider=App.objects.get(user=self.pharmacy)
        self.call(self.ben,'pharmacy','submit',multipart=True,pharmacy=str(provider.pk),document=SimpleUploadedFile('rx.pdf',b'%PDF-1.4 synthetic'))
        p=Prescription.objects.get()
        self.call(self.pharmacy,'pharmacy','review',p.pk,quoted_amount='120.50',pharmacy_note='Manually reviewed')
        self.call(self.pharmacy,'pharmacy','dispense',p.pk,pharmacy_note='Dispensed')
        self.call(self.ben,'feedback','rate',provider=str(provider.pk),rating=5,comment='Test')
        self.assertEqual(ServiceRating.objects.count(),1)
    def test_donations_support_and_help(self):
        self.call(self.sponsor,'donations','pledge',category='Food',amount='25.00')
        p=Donation.objects.get()
        self.call(self.manager,'donations','acknowledge',p.pk)
        p.refresh_from_db(); self.assertEqual(p.status,'acknowledged')
        c=SupportComplaint.objects.create(user=self.ben,subject='Test complaint',category='Other',description='A fictional complaint')
        self.call(self.admin,'complaints','respond',c.pk,status='resolved',admin_response='Resolved')
        c.refresh_from_db();self.assertEqual(c.status,'resolved')
        self.call(self.ben,'assistant','ask',question='How does booking work?')
        self.call(self.ben,'notifications')
    def test_role_and_ngo_scope(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/mobile/v1/workflows/').status_code,401)
        self.call(self.ngo.user,'food','create',expected=403)
        self.call(self.restaurant,'lab',expected=403)
        self.ngo.membership_restriction='suspended';self.ngo.save()
        self.call(self.restaurant,'food',expected=403)
    def test_web_same_origin(self):
        self.client.force_authenticate(None)
        self.client.force_login(self.manager)
        r=self.client.get('/workflows/')
        self.assertRedirects(r, '/account/?section=overview')
        self.assertRedirects(self.client.get('/workflows/?module=food'), '/account/?section=food')
        self.assertEqual(self.client.get('/api/mobile/v1/workflows/food/').status_code,200)

    def sponsor_data(self, name):
        return dict(role="sponsor", full_name="Sponsor "+name, email=name+"@demo.test",
                    phone="00000000000", address="Synthetic address",
                    password="NewTestPassword!786", confirm_password="NewTestPassword!786",
                    identity=SimpleUploadedFile("id.pdf", b"%PDF-1.4 synthetic"))

    def test_sponsor_self_registration_web_and_mobile(self):
        from django.core.cache import cache
        cache.clear()
        for channel in ("web", "mobile"):
            data = self.sponsor_data(channel)
            from .test_account_security import email_proof_fixture
            data.update(ngo_reference=str(self.ngo.pk), action="signup", email_proof=email_proof_fixture(data["email"]))
            if channel == "web":
                result = self.client.post("/login/", data, format="multipart", HTTP_X_CAREGRID_SIGNUP="1")
                self.assertIn("Sponsor registered", result.json()["message"])
            else:
                result = self.client.post("/api/mobile/v1/auth/signup/", data, format="multipart")
            self.assertEqual(result.status_code, 201)
            self.assertEqual(result.json()["status"], "approved")
            app = App.objects.get(pk=result.json()["reference"])
            self.assertEqual((app.requested_ngo, app.status, app.reviewed_by), (self.ngo, "approved", None))
            self.assertEqual(app.documents.count(), 1)
            self.assertTrue(app.user.check_password(data["password"]))
        self.client.force_login(self.manager)
        directory = self.client.get("/account/?section=sponsors")
        requests = self.client.get("/account/?section=applications")
        for name in ("Sponsor web", "Sponsor mobile"):
            self.assertContains(directory, name)
            self.assertNotContains(requests, name)
        self.assertEqual(self.client.get("/account/").context["partner_counts"]["sponsors"], 3)

    def test_admin_sponsor_is_registered_once_in_own_ngo(self):
        for channel in ("form", "api"):
            data = self.sponsor_data(channel)
            data["ngo_reference"] = str(self.other.pk)
            if channel == "form":
                self.client.force_login(self.manager)
                result = self.client.post("/ngo/partners/register/", data, format="multipart")
                self.assertRedirects(result, "/account/?section=sponsors&status=approved")
            else:
                self.call(self.manager, "participants", "register_sponsor", multipart=True, **data)
            app = App.objects.get(user__email=data["email"])
            self.assertEqual((app.requested_ngo, app.status, app.reviewed_by), (self.ngo, "approved", self.manager))
            self.assertTrue(app.reviewed_at)
            self.assertEqual(app.documents.count(), 1)
            self.assertNotContains(self.client.get("/account/?section=applications"), str(app.pk))
            self.assertContains(self.client.get("/account/?section=sponsors"), data["email"])
            self.call(self.manager, "participants", "approve", app.pk, expected=400)
        self.assertEqual(self.client.get("/account/?section=reports").context["partner_counts"]["sponsors"], 3)

    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_owner_sponsor_needs_assigned_admin_before_mobile_services(self):
        from django.core import mail
        from django.core.cache import cache
        import re
        cache.clear()
        self.client.force_login(self.ngo.user)
        self.assertContains(self.client.get("/account/?section=sponsors&add=sponsor"), "Submit for review")
        data = self.sponsor_data("owner")
        data.update(ngo_reference=str(self.other.pk), status="approved", self_registration="1")
        response = self.client.post("/ngo/partners/register/", data, format="multipart")
        self.assertRedirects(response, "/account/?section=sponsors&status=pending")
        app = App.objects.get(user__email=data["email"])
        self.assertEqual((app.requested_ngo, app.status, app.reviewed_by), (self.ngo, "pending", None))
        self.assertContains(self.client.get(response.url), "Sponsor owner")
        self.assertNotContains(self.client.get("/account/?section=sponsors&status=approved"), "Sponsor owner")
        self.assertEqual(self.client.get("/account/").context["partner_counts"]["sponsors"], 1)
        mobile = APIClient()
        root = "/api/mobile/v1/"
        credentials = {"email": data["email"], "password": data["password"]}
        self.assertEqual(mobile.post(root+"auth/login/", credentials).status_code, 401)
        decision = f"/applications/{app.pk}/decision/"
        self.assertEqual(self.client.post(decision, {"decision":"approve"}).status_code, 403)
        other_admin = self.U.objects.create_user("foreign-manager")
        NgoAdministrator.objects.create(user=other_admin, ngo=self.other)
        self.client.force_login(other_admin)
        self.assertNotContains(self.client.get("/account/?section=sponsors&status=pending"), "Sponsor owner")
        self.assertNotContains(self.client.get("/account/?section=applications"), str(app.pk))
        self.assertEqual(self.client.post(decision, {"decision":"approve"}).status_code, 403)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get("/account/?section=applications"), str(app.pk))
        result = self.client.post(decision, {"decision":"approve"})
        self.assertRedirects(result, "/account/?section=sponsors&status=approved")
        self.assertNotContains(self.client.get("/account/?section=applications"), str(app.pk))
        for user in (self.manager, self.ngo.user):
            self.client.force_login(user)
            self.assertContains(self.client.get("/account/?section=sponsors"), "Sponsor owner")
            self.assertEqual(self.client.get("/account/").context["partner_counts"]["sponsors"], 2)
        challenge = mobile.post(root+"auth/login/", credentials)
        self.assertEqual(challenge.status_code, 200)
        code = re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()
        verified = mobile.post(root+"auth/verify/", {"challenge_id":challenge.data["challenge_id"], "code":code})
        self.assertEqual(verified.data["role"], "sponsor")
        mobile.credentials(HTTP_AUTHORIZATION="Bearer "+verified.data["token"])
        self.assertEqual(mobile.get(root+"beneficiary/me/").data["role"], "sponsor")
        self.assertEqual({entry["id"] for entry in mobile.get(root+"workflows/").data["modules"]},
                         {"donations", "assistant", "notifications"})
        self.assertEqual(mobile.get(root+"workflows/oversight/").status_code, 403)

    def test_rejected_sponsor_stays_out_of_registered_directory(self):
        data = self.sponsor_data("rejected")
        self.call(self.ngo.user, "participants", "register_sponsor", multipart=True, **data)
        app = App.objects.get(user__email=data["email"])
        self.assertEqual(app.status, "pending")
        self.call(self.ngo.user, "participants", "approve", app.pk, expected=403)
        self.call(self.manager, "participants", "reject", app.pk, reason="Incomplete")
        self.client.force_authenticate(None)
        self.client.force_login(self.ngo.user)
        self.assertContains(self.client.get("/account/?section=sponsors&status=rejected"), "Incomplete")
        self.assertNotContains(self.client.get("/account/?section=sponsors&status=approved"), data["email"])
        self.assertEqual(self.client.get("/account/").context["partner_counts"]["sponsors"], 1)
        from .roles import mobile_role
        self.assertIsNone(mobile_role(app.user))

    def test_existing_sponsor_requests_and_notes_stay_visible_in_their_ngo(self):
        from .models import NgoWorkspaceRecord
        self.client.force_login(self.manager)
        NgoWorkspaceRecord.objects.create(ngo=self.ngo, kind="sponsors", title="Legacy note")
        NgoWorkspaceRecord.objects.create(ngo=self.other, kind="sponsors", title="Unrelated note")
        app = App.objects.get(user=self.sponsor)
        app.status = "pending"
        app.save(update_fields=["status"])
        page = self.client.get("/account/?section=sponsors")
        self.assertContains(page, "Registered (0)")
        self.assertContains(page, "Pending (1)")
        self.assertContains(page, "#request-" + str(app.pk))
        self.assertContains(page, "Internal sponsor notes (1)")
        self.assertContains(page, "Legacy note")
        self.assertNotContains(page, "Unrelated note")
        self.assertContains(self.client.get("/account/?section=applications"), str(app.pk))
        self.assertEqual(self.client.get("/account/").context["partner_counts"]["sponsors"], 0)
        self.assertEqual(App.objects.filter(requested_ngo=self.ngo, role="sponsor").count(), 1)

    def test_sponsor_must_provide_documents_and_use_an_eligible_ngo(self):
        from django.core.cache import cache
        cache.clear()
        data = self.sponsor_data("invalid")
        data.pop("identity")
        self.client.force_login(self.manager)
        response = self.client.post("/ngo/partners/register/", data, format="multipart")
        self.assertContains(response, "Register sponsor", status_code=400)
        self.assertFalse(self.U.objects.filter(email=data["email"]).exists())
        self.ngo.membership_restriction = "suspended"
        self.ngo.save()
        self.assertEqual(self.client.post("/ngo/partners/register/", data).status_code, 403)
        self.client.logout()
        data = self.sponsor_data("inactive")
        data["ngo_reference"] = str(self.ngo.pk)
        self.assertEqual(self.client.post("/api/mobile/v1/auth/signup/", data, format="multipart").status_code, 400)
        self.assertFalse(self.U.objects.filter(email=data["email"]).exists())

    def test_owner_submits_providers_but_cannot_review_or_choose_another_ngo(self):
        owner = self.ngo.user
        actions = {f['action'] for f in self.call(owner, 'participants').data['forms']}
        self.assertEqual(actions, {'register_sponsor', 'register_restaurant', 'register_lab', 'register_pharmacy'})
        for role in ('restaurant', 'lab', 'pharmacy'):
            with self.subTest(role=role):
                email = f'new-{role}@example.test'
                data = dict(full_name='Test partner', email=email, phone='00000000000',
                            address='Fictional street', password='TestParticipant!083',
                            confirm_password='TestParticipant!083', ngo_reference=str(self.other.pk))
                self.call(owner, 'participants', 'register_'+role, expected=400, **data)
                self.assertFalse(self.U.objects.filter(email=email).exists())
                for key in ('identity', 'registration' if role == 'restaurant' else 'license'):
                    data[key] = SimpleUploadedFile(key+'.pdf', b'%PDF-1.4 synthetic')
                self.call(owner, 'participants', 'register_'+role, multipart=True, **data)
                app = App.objects.get(user__email=email)
                self.assertEqual((app.role, app.requested_ngo, app.status), (role, self.ngo, 'pending'))
                self.assertEqual(app.documents.count(), 2)
                self.assertTrue(WorkflowAudit.objects.filter(
                    ngo=self.ngo, actor=owner, action='participant.register', record=str(app.pk)
                ).exists())
                self.call(owner, 'participants', 'approve', app.pk, expected=403)
                self.call(owner, 'participants', 'reject', app.pk, expected=403, reason='Test')
                self.call(self.manager, 'participants', 'approve', app.pk)
                app.refresh_from_db()
                self.assertEqual(app.status, 'approved')

    def test_csrf_required(self):
        client=APIClient(enforce_csrf_checks=True)
        client.force_login(self.manager)
        self.assertEqual(client.post('/api/mobile/v1/workflows/food/',{'action':'request','record_id':'1'},format='json').status_code,403)
    def test_annual_renewal(self):
        old=self.ngo.membership_expires_on
        self.call(self.manager,'licenses','renew',self.ngo.pk,expected=403,reason='Synthetic test')
        self.call(self.admin,'licenses','renew',self.ngo.pk,reason='Synthetic test')
        self.ngo.refresh_from_db()
        self.assertGreater(self.ngo.membership_expires_on,old)
        event = WorkflowAudit.objects.get(action='ngo.annual_renewal')
        self.assertEqual(event.ngo_id, self.ngo.pk)
        self.assertEqual(event.actor_id, self.admin.pk)
        self.assertEqual(self.call(self.manager, 'audit').data['records'][0]['id'], str(event.pk))
        self.assertEqual(self.call(self.other.user, 'audit').data['records'], [])

    @override_settings(CAREGRID_PORTAL_POSTGRES=True)
    def test_real_bearer_and_suspended_tenant(self):
        from .authentication import token_hash
        from .models import MobileSession
        token='synthetic-test-token'
        MobileSession.objects.create(user=self.ben,token_hash=token_hash(token),expires_at=timezone.now()+timedelta(hours=1))
        client=APIClient()
        client.credentials(HTTP_AUTHORIZATION='Bearer '+token)
        self.assertEqual(client.get('/api/mobile/v1/workflows/').status_code,200)
        self.ngo.membership_restriction='suspended';self.ngo.save()
        self.assertEqual(client.get('/api/mobile/v1/workflows/').status_code,401)

    def test_ngo_section_links_and_partner_isolation(self):
        self.make_user("pharmacy", self.other, suffix="-external")
        App.objects.filter(user__username="pharmacy-external").update(full_name="Outside Pharmacy")
        App.objects.filter(user=self.pharmacy).update(full_name="My Pharmacy")
        App.objects.filter(user=self.sponsor).update(full_name="My Sponsor")
        tasks = {"providers": None, "sponsors": None, "food": "food", "notifications": "notifications",
                 "funds": "donations", "reports": None, "activity": "audit",
                 "feedback": "feedback", "assistant": "assistant"}
        for user in (self.ngo.user, self.manager):
            self.client.force_login(user)
            for section, module in tasks.items():
                with self.subTest(user=user.username, section=section):
                    page = self.client.get("/account/", {"section": section})
                    self.assertContains(page, 'id="live-ngo-nav"', count=1)
                    self.assertContains(page, f'href="/account/?section={section}" aria-current="page"', count=1)
                    self.assertNotContains(page, 'id="live-nav"')
                    self.assertNotContains(page, 'href="/workflows/')
                    self.assertNotContains(page, 'Outside Pharmacy')
                    if module:
                        self.assertContains(page, f'data-live-module="{module}"', count=1)
                    else:
                        self.assertNotContains(page, 'id="live-panel"')
                    if section == "providers":
                        self.assertContains(page, "My Pharmacy")
                        self.assertNotContains(page, "My Sponsor")
                        self.assertContains(page, "Add service provider")
                    if section == "sponsors":
                        self.assertContains(page, "My Sponsor")
                        self.assertNotContains(page, "My Pharmacy")
                        self.assertContains(page, "Add sponsor")
                    if section == "reports":
                        self.assertEqual(page.context["partner_counts"], {"providers": 3, "sponsors": 1})
        for module, section in (("participants","providers"), ("donations","funds"), ("audit","activity")):
            self.assertRedirects(self.client.get("/workflows/", {"module":module}), "/account/?section="+section)

    def test_ngo_provider_form_and_review(self):
        self.client.force_login(self.ngo.user)
        url = "/ngo/partners/register/"
        for role in ("restaurant","lab","pharmacy"):
            form = self.client.get("/account/", {"section":"providers", "add":role})
            self.assertContains(form, 'enctype="multipart/form-data"', count=1)
            self.assertContains(form, 'name="role" value="'+role+'"')
            self.assertContains(form, 'name="identity"')
            self.assertContains(form, 'name="registration"' if role=="restaurant" else 'name="license"')
        payload = dict(role="pharmacy", full_name="New Partner", email="local@pharmacy.test",
                       phone="03000000000", address="Fictional address", password="TestPartner123!xyz",
                       confirm_password="TestPartner123!xyz", ngo_reference=str(self.other.pk))
        for role in ("ngo", "beneficiary"):
            self.assertEqual(self.client.post(url, {**payload, "role": role}).status_code, 403)
        bad = self.client.post(url, payload)
        self.assertContains(bad, "New Partner", status_code=400)
        self.assertNotContains(bad, payload["password"], status_code=400)
        self.assertContains(bad, 'name="license"', status_code=400)
        self.assertFalse(self.U.objects.filter(email=payload["email"]).exists())
        for key in ("identity","license"):
            payload[key] = SimpleUploadedFile(key+".pdf", b"%PDF-1.4 synthetic")
        self.assertRedirects(self.client.post(url, payload, format="multipart"), "/account/?section=providers")
        app = App.objects.get(user__email=payload["email"])
        self.assertEqual(app.requested_ngo_id, self.ngo.pk)
        self.assertEqual(app.status, "pending")
        self.assertEqual(self.client.get("/account/?section=applications").status_code,403)
        self.client.force_login(self.manager)
        self.assertContains(self.client.get("/account/?section=providers"), "#request-"+str(app.pk))
        self.assertContains(self.client.get("/account/?section=applications"), 'id="request-'+str(app.pk)+'"')
        self.assertEqual(self.client.post(f"/applications/{app.pk}/decision/", {"decision":"approve"}).status_code,302)
        self.assertContains(self.client.get("/account/?section=providers"), "New Partner")
        self.assertEqual(self.client.get("/account/").context["partner_counts"]["providers"], 4)

    def test_partner_access_requires_current_membership(self):
        self.client.force_login(self.ngo.user)
        target = "/ngo/partners/register/"
        self.ngo.membership_access_version += 1
        self.ngo.save()
        self.assertEqual(self.client.post(target, {"role":"lab"}).status_code, 403)
        self.ngo.membership_access_version = 0
        self.ngo.membership_restriction = "suspended"
        self.ngo.save()
        self.assertEqual(self.client.post(target, {"role":"lab"}).status_code, 403)
        self.client.force_login(self.restaurant)
        self.assertEqual(self.client.post(target, {"role":"restaurant"}).status_code, 403)

    def test_dashboard_and_rescheduling_use_current_person_and_prices(self):
        from .models import RegistrationDocument
        root = '/api/mobile/v1/beneficiary/me/'
        def overview(user):
            self.client.force_authenticate(user)
            return self.client.get(root).json()['dashboard']
        beneficiary = Beneficiary.objects.get(user=self.ben)
        beneficiary.monthly_limit = 900
        beneficiary.save()
        from .test_aid import subsidy_fixture
        subsidy_fixture(self.ngo, self.manager, beneficiary, percentage=80, budget=900)
        RegistrationDocument.objects.create(application=App.objects.get(user=self.ben),
            kind='photo', filename='photo.jpg', content_type='image/jpeg', content=b'no raw file in profile')
        Notice.objects.create(recipient=self.ben, text='New slot')
        own = overview(self.ben)
        self.assertEqual(own['application']['documents'], [{'kind':'photo','filename':'photo.jpg'}])
        self.assertEqual(own['unread'], 1)
        self.confirm_welfare()
        self.assertEqual(overview(self.outside)['unread'], 0)
        self.assertEqual(overview(self.outside)['application']['documents'], [])
        for day in (1,2):
            self.call(self.lab,'lab','create_test',name='CBC',price='1000.00',category='Blood Tests',
                      starts_at=(timezone.now()+timedelta(days=day)).isoformat(),capacity=1)
        one,two = LabTest.objects.order_by('starts_at')
        offer = self.call(self.ben,'lab').json()['records'][0]['slot']
        self.assertEqual(offer['due'], 200)
        self.assertEqual(offer['category'], 'Blood Tests')
        self.call(self.ben,'lab','book',one.pk,expected_due='1',expected=400)
        self.call(self.ben,'lab','book',one.pk,expected_due='200')
        self.assertEqual(overview(self.ben)['welfare']['balance'], 100)
        booking = Booking.objects.get()
        self.call(self.lab,'lab','approve',booking.pk)
        history = self.call(self.ben,'lab').json()['records'][-1]['booking']
        self.assertEqual(history['alternatives'][0]['due'], 200)
        self.call(self.outside,'lab','reschedule',booking.pk,slot_id=two.pk,expected=404)
        self.call(self.ben,'lab','reschedule',booking.pk,slot_id=two.pk,expected_due=200)
        booking.refresh_from_db()
        self.assertEqual((booking.test,booking.status), (one,'cancelled'))
        self.assertIsNotNone(booking.subsidy_released_at)
        replacement = Booking.objects.get(test=two, status='requested')
        self.assertEqual(replacement.subsidy, booking.subsidy)
        self.assertEqual(Booking.objects.count(), 2)
        self.assertEqual(overview(self.ben)['welfare']['balance'], 100)
        self.call(self.ben,'lab','cancel',replacement.pk)
        self.assertEqual(overview(self.ben)['welfare']['balance'], 900)
        self.call(self.ben,'lab','book',one.pk)
        pk = Booking.objects.latest('pk').pk
        self.call(self.lab,'lab','approve',pk)
        self.call(self.lab,'lab','complete',pk,multipart=True,report=SimpleUploadedFile('test.pdf',b'%PDF-1.4 file'))
        self.assertEqual(overview(self.ben)['report']['id'],pk)
        self.assertIsNone(overview(self.outside)['report'])

    def test_prescription_changes_and_shared_allowance(self):
        from unittest.mock import patch
        from mobile_api.welfare import allowance
        self.confirm_welfare()
        person = Beneficiary.objects.get(user=self.ben)
        person.monthly_limit = 100
        person.save()
        from .test_aid import subsidy_fixture
        subsidy_fixture(self.ngo, self.manager, person, percentage=80, budget=100)
        self.call(self.lab,'lab','create_test',name='Test',price=100,starts_at=self.future,capacity=1)
        self.call(self.ben,'lab','book',LabTest.objects.get().pk)
        pharmacy = str(App.objects.get(user=self.pharmacy).pk)
        def doc():
            return SimpleUploadedFile('test.pdf', b'%PDF-1.4 synthetic')
        with patch('services.pharmacy_service.apps.live_workflows.workflows.scan_document', return_value='synthetic scan'):
            self.call(self.ben,'pharmacy','submit',multipart=True,pharmacy=pharmacy,document=doc())
            rx = Prescription.objects.get()
            self.call(self.outside,'pharmacy','delete',rx.pk,expected=404)
            self.call(self.ben,'pharmacy','update',rx.pk,multipart=True,document=doc(),note='Replacement')
            rx.refresh_from_db()
            self.assertEqual((rx.note,rx.scan_text), ('Replacement','synthetic scan'))
            self.call(self.ben,'pharmacy','delete',rx.pk)
            self.assertFalse(Prescription.objects.exists())
            self.call(self.ben,'pharmacy','submit',multipart=True,pharmacy=pharmacy,document=doc())
        rx = Prescription.objects.get()
        self.call(self.pharmacy,'pharmacy','review',rx.pk,quoted_amount=100,pharmacy_note='Reviewed')
        rx.refresh_from_db()
        self.assertEqual(rx.subsidy, 20)
        self.assertEqual(allowance(person,self.ngo)['balance'], 0)
        self.call(self.ben,'pharmacy','delete',rx.pk,expected=400)
        self.call(self.ben,'pharmacy','update',rx.pk,multipart=True,document=doc(),expected=400)
        self.call(self.ben,'assistant','ask',question='Where are my medical reports?')
        self.assertIn('Medical Reports', self.call(self.ben,'assistant').json()['records'][0]['details']['Answer'])
        self.assertEqual(self.call(self.outside,'assistant').json()['records'], [])

    def test_platform_help_distinguishes_booking_from_changes_and_reports(self):
        from services.feedback_service.apps.live_workflows.assistant import answer_for
        for question, instruction in (
            ('How do I reschedule a lab booking?', 'Reschedule'),
            ('How can I cancel my lab test appointment?', 'Cancel'),
            ('Book a laboratory test', 'View & Book'),
            ('My lab report', 'Medical Reports'),
            ('How do I replace a prescription?', 'Update prescription'),
            ('Where are notifications?', 'bell'),
            ('How do I update my phone?', 'Profile'),
            ('How does booking work?', 'View & Book'),
            ('How do I upload my prescription?', 'Upload Prescription'),
        ):
            with self.subTest(question=question):
                self.assertIn(instruction, answer_for(question))
