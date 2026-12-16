"""API and role isolation tests. Use a disposable database, never real data."""
from django.test import TestCase, override_settings
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.core.files.uploadedfile import SimpleUploadedFile
from datetime import timedelta
from rest_framework.test import APIClient
from .models import RegistrationApplication as App, Beneficiary, NgoAdministrator, SupportComplaint
from services.food_service.apps.live_workflows.models import FoodListing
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
    def test_food_workflow(self):
        self.call(self.restaurant,'food','create',title='Bread',quantity=12,unit='portions',pickup_address='Test pickup',expires_at=self.future)
        r=FoodListing.objects.get()
        self.call(self.manager,'food','request',r.pk,note='Test')
        self.call(self.ben,'food','request',r.pk,expected=403)
        self.call(self.restaurant,'food','approve',r.pk)
        self.call(self.manager,'food','collect',r.pk)
        self.call(self.manager,'food','allocate',r.pk,beneficiary=str(Beneficiary.objects.get(user=self.ben).pk),quantity=3)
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

    def test_participant_registration_and_review(self):
        payload = dict(full_name='Fictional provider',email='new-provider@demo.test',phone='00000000000',address='Synthetic address',password='NewTestPassword!786',confirm_password='NewTestPassword!786')
        self.call(self.ngo.user,'participants','register_sponsor',expected=403,**payload)
        self.call(self.manager,'participants','register_sponsor',multipart=True,identity=SimpleUploadedFile('id.pdf',b'%PDF-1.4 synthetic'),**payload)
        app=App.objects.get(user__email=payload['email'])
        self.assertEqual(app.status,'pending')
        self.call(self.manager,'participants','approve',app.pk)
        app.refresh_from_db(); self.assertEqual(app.status,'approved')
        self.assertTrue(app.user.check_password(payload['password']))
    def test_owner_submits_providers_but_cannot_review_or_choose_another_ngo(self):
        owner = self.ngo.user
        actions = {f['action'] for f in self.call(owner, 'participants').data['forms']}
        self.assertEqual(actions, {'register_restaurant', 'register_lab', 'register_pharmacy'})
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
                        self.assertEqual(b"Add sponsor" in page.content, user == self.manager)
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
        for role in ("sponsor", "ngo", "beneficiary"):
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
