from unittest import skipUnless
from unittest.mock import patch
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from django.urls import reverse
from rest_framework.test import APITestCase
from .test_account_security import email_proof_fixture
from .models import RegistrationApplication as Application, RegistrationDocument as Document, Beneficiary, EmailChallenge

@skipUnless(settings.CAREGRID_INTEGRATED_ADMIN,"Local registration integration")
@override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
class RegistrationTests(APITestCase):
    root="/api/mobile/v1/"
    def setUp(self):
        cache.clear()
        self.admin=get_user_model().objects.create_superuser("reviewer","reviewer@example.test","Local-reviewer-password-42!")
    def payload(self,role="beneficiary"):
        data={"role":role,"full_name":"Fictional Applicant","email":"applicant@example.test","password":"A-unique-local-passphrase-49!","phone":"03000000000","address":"Fictional address","cnic":"12345-1234567-1",
              "identity":SimpleUploadedFile("identity.pdf",b"%PDF-1.4 synthetic identity")}
        if role=="beneficiary":
            data.update(utility_bills=SimpleUploadedFile("bills.pdf",b"%PDF-1.4 synthetic bills"),
                        photo=SimpleUploadedFile("photo.png",b"\x89PNG\r\n\x1a\nsynthetic photo"))
        elif role in ("ngo","restaurant"):
            data["registration"]=SimpleUploadedFile("registration.pdf",b"%PDF-1.4 synthetic registration")
        elif role in ("pharmacy","lab"):
            data["license"]=SimpleUploadedFile("license.pdf",b"%PDF-1.4 synthetic license")
        return data
    def tenant(self, label="Selected"):
        from datetime import timedelta
        from django.utils import timezone
        from .models import NgoAdministrator
        owner=get_user_model().objects.create_user(label+"-owner@example.test")
        admin=get_user_model().objects.create_user(label+"-admin@example.test")
        ngo=Application.objects.create(user=owner,role="ngo",full_name=label+" NGO",phone="03000000000",address="Test",status="approved",membership_started_on=timezone.localdate(),membership_expires_on=timezone.localdate()+timedelta(days=5),membership_plan="annual")
        NgoAdministrator.objects.create(ngo=ngo,user=admin)
        return ngo,admin
    def apply(self,role="beneficiary"):
        data=self.payload(role)
        if role!="ngo":
            self.selected,self.ngo_admin=self.tenant()
            data["ngo_reference"]=str(self.selected.pk)
        data["email_proof"]=email_proof_fixture(data["email"])
        response=self.client.post(self.root+"auth/signup/",data,format="multipart")
        self.assertEqual(response.status_code,201,response.data)
        app=Application.objects.get(pk=response.data["reference"])
        self.assertEqual(app.status,"pending")
        self.assertTrue(app.user.check_password("A-unique-local-passphrase-49!"))
        self.assertFalse(app.user.is_staff)
        return app
    def test_real_upload_pending_and_approval(self):
        app=self.apply()
        self.assertEqual(app.documents.count(),3)
        self.assertTrue(bytes(app.documents.get(kind="identity").content).startswith(b"%PDF"))
        self.assertFalse(Beneficiary.objects.filter(user=app.user).exists())
        credentials={"email":app.user.email,"password":"A-unique-local-passphrase-49!"}
        self.assertEqual(self.client.post(self.root+"auth/login/",credentials).status_code,401)
        self.client.force_login(self.ngo_admin)
        self.assertContains(self.client.get(reverse("registration_account"),{"section":"applications"}),str(app.pk))
        other,foreign_admin=self.tenant("Foreign")
        self.client.force_login(foreign_admin)
        self.assertNotContains(self.client.get(reverse("registration_account"),{"section":"applications"}),str(app.pk))
        self.assertEqual(self.client.get(reverse("registration_document",args=[app.documents.first().pk])).status_code,403)
        self.assertEqual(self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"}).status_code,403)
        self.client.force_login(self.ngo_admin)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        app.refresh_from_db()
        self.assertEqual(app.status,"approved")
        self.assertEqual(Beneficiary.objects.get(user=app.user).account_status,"active")
        self.client.logout()
        response=self.client.post(self.root+"auth/login/",credentials)
        self.assertEqual(response.status_code,200)
        self.assertEqual(len(mail.outbox),1)
    def test_rejection_and_private_documents(self):
        app=self.apply()
        doc=app.documents.first()
        url=reverse("registration_document",args=[doc.pk])
        self.assertEqual(self.client.get(url).status_code,403)
        self.client.force_login(app.user)
        self.assertEqual(self.client.get(url).status_code,403)
        self.assertEqual(self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"}).status_code,403)
        self.client.force_login(self.ngo_admin)
        self.assertEqual(self.client.get(url)["Content-Disposition"],'attachment; filename="'+doc.filename+'"')
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"reject","reason":"Documents incomplete"})
        app.refresh_from_db()
        self.assertEqual(app.status,"rejected")
        self.assertFalse(Beneficiary.objects.filter(user=app.user).exists())
    def test_no_staff_signup_or_fake_document(self):
        data=self.payload("admin")
        self.assertEqual(self.client.post(self.root+"auth/signup/",data,format="multipart").status_code,400)
        data=self.payload()
        data["identity"]=SimpleUploadedFile("fake.pdf",b"not a supported format")
        self.assertEqual(self.client.post(self.root+"auth/signup/",data,format="multipart").status_code,400)
        self.assertFalse(Application.objects.exists())
    def test_approved_partner_has_no_beneficiary_permissions(self):
        import re
        app=self.apply("restaurant")
        self.client.force_login(self.ngo_admin)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        self.client.logout()
        response=self.client.post(self.root+"auth/login/",{"email":app.user.email,"password":"A-unique-local-passphrase-49!"})
        self.assertEqual(response.status_code,200)
        code=re.search(r"\b\d{6}\b",mail.outbox[-1].body).group()
        response=self.client.post(self.root+"auth/verify/",{"challenge_id":response.data["challenge_id"],"code":code})
        self.assertEqual(response.status_code,200)
        self.assertEqual(response.data["role"],"restaurant")
        self.client.credentials(HTTP_AUTHORIZATION="Bearer "+response.data["token"])
        self.assertEqual(self.client.get(self.root+"beneficiary/me/").data["role"],"restaurant")
        self.assertEqual(self.client.get(self.root+"beneficiary/me/digital-id/").status_code,403)
    def test_pending_web_account_otp_and_status(self):
        import re
        app=self.apply("ngo")
        response=self.client.post(reverse("web_login"),{"username":app.user.email,"password":"A-unique-local-passphrase-49!","action":"login"})
        self.assertContains(response,"Verify your email")
        self.assertContains(response,"Verification code sent to your registered email")
        self.assertEqual(mail.outbox[-1].to, [app.user.email])
        self.assertIn("Hello Fictional Applicant,", mail.outbox[-1].body)
        self.assertIn("Hello Fictional Applicant,", mail.outbox[-1].alternatives[0].content)
        code=re.search(r"\b\d{6}\b",mail.outbox[-1].body).group()
        self.assertRedirects(self.client.post(reverse("web_login"),{"action":"verify","code":code}),reverse("registration_account"))
        self.assertContains(self.client.get(reverse("registration_account")),"Pending")
        self.assertEqual(self.client.get(reverse("registration_reviews")).status_code,403)

    @patch("mobile_api.email_delivery.EmailMultiAlternatives.send", side_effect=OSError("SMTP unavailable"))
    def test_email_delivery_failure_invalidates_web_code(self, send):
        app = self.apply("ngo")
        response = self.client.post(reverse("web_login"), {
            "username": app.user.email, "password": "A-unique-local-passphrase-49!", "action": "login"
        })
        self.assertContains(response, "Email delivery unavailable", status_code=503)
        self.assertTrue(EmailChallenge.objects.get(user=app.user).consumed)
        self.assertNotIn("cg_registration_challenge", self.client.session)

    def test_ngo_review_is_membership_only_and_starts_trial(self):
        from django.contrib.auth.models import Group
        from django.utils import timezone
        from .registration import add_months
        member=get_user_model().objects.create_user("membership@example.test",password="Test-membership-password-49!",is_staff=True)
        member.groups.add(Group.objects.create(name="CareGrid Membership Admin"))
        app=self.apply("ngo")
        doc=app.documents.first()
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("registration_reviews")).status_code,403)
        self.assertEqual(self.client.get(reverse("registration_document",args=[doc.pk])).status_code,403)
        self.assertEqual(self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"}).status_code,403)
        self.client.force_login(member)
        self.assertContains(self.client.get(reverse("registration_reviews")),str(app.pk))
        self.assertEqual(self.client.get(reverse("registration_document",args=[doc.pk])).status_code,200)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        app.refresh_from_db()
        self.assertEqual(app.status,"approved")
        self.assertEqual(app.membership_started_on,timezone.localdate())
        from .registration import add_months
        self.assertEqual(app.membership_expires_on,add_months(timezone.localdate(),1))
        self.assertTrue(app.membership_active)
        self.assertEqual(app.reviewed_by,member)

    def test_membership_cannot_review_beneficiary(self):
        from django.contrib.auth.models import Group
        member=get_user_model().objects.create_user("membership@example.test",password="Test-membership-password-49!",is_staff=True)
        member.groups.add(Group.objects.create(name="CareGrid Membership Admin"))
        app=self.apply()
        self.client.force_login(member)
        self.assertNotContains(self.client.get(reverse("registration_reviews")),str(app.pk))
        self.assertEqual(self.client.get(reverse("registration_document",args=[app.documents.first().pk])).status_code,403)
        self.assertEqual(self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"reject","reason":"test"}).status_code,403)

    def test_signup_validation_preserves_fields_without_echoing_password(self):
        data=self.payload("ngo")
        data.update(action="signup",confirm_password="different")
        response=self.client.post(reverse("web_login"),data,format="multipart")
        self.assertContains(response,"Passwords do not match.")
        self.assertContains(response,'value="Fictional Applicant"')
        self.assertContains(response,'value="ngo" selected')
        self.assertNotContains(response,data["password"])
        self.assertFalse(Application.objects.exists())

    def test_web_ajax_ngo_signup_success_and_duplicate(self):
        data=self.payload("ngo")
        data.update(action="signup",confirm_password=data["password"])
        data["email_proof"]=email_proof_fixture(data["email"])
        response=self.client.post(reverse("web_login"),data,format="multipart",HTTP_X_CAREGRID_SIGNUP="1",HTTP_ACCEPT="application/json")
        self.assertEqual(response.status_code,201,response.content)
        app=Application.objects.get(pk=response.json()["reference"])
        self.assertEqual(app.role,"ngo")
        self.assertEqual(app.status,"pending")
        self.assertEqual(app.documents.count(),2)
        data=self.payload("ngo")
        data.update(action="signup",confirm_password=data["password"])
        response=self.client.post(reverse("web_login"),data,format="multipart",HTTP_X_CAREGRID_SIGNUP="1")
        self.assertEqual(response.status_code,400)
        self.assertIn("email: Account unavailable. Sign in or contact support.",response.json()["errors"])
        self.assertEqual(Application.objects.count(),1)

    def test_web_ajax_signup_mismatch_and_wrong_file(self):
        data=self.payload("ngo")
        data.update(action="signup",confirm_password="different")
        response=self.client.post(reverse("web_login"),data,format="multipart",HTTP_X_CAREGRID_SIGNUP="1")
        self.assertEqual(response.status_code,400)
        self.assertEqual(response.json()["errors"],["Passwords do not match."])
        data=self.payload("ngo")
        data.update(action="signup",confirm_password=data["password"],identity=SimpleUploadedFile("bad.pdf",b"not a PDF"))
        response=self.client.post(reverse("web_login"),data,format="multipart",HTTP_X_CAREGRID_SIGNUP="1")
        self.assertEqual(response.status_code,400)
        self.assertIn("identity: Only PDF, JPEG and PNG files are accepted.",response.json()["errors"])
        self.assertFalse(Application.objects.exists())

    def test_web_ajax_signed_in_and_password_controls(self):
        response=self.client.get(reverse("web_login"))
        for target in ("password","newPassword","confirmPassword"):
            self.assertContains(response,'data-password-target="'+target+'"')
        self.assertContains(response,'id="signupSubmit"')
        self.assertContains(response,"s.getAttribute('action')")
        self.client.force_login(self.admin)
        response=self.client.post(reverse("web_login"),{"action":"signup"},HTTP_X_CAREGRID_SIGNUP="1")
        self.assertEqual(response.status_code,409)
        self.assertFalse(Application.objects.exists())

    def test_membership_lifecycle_permissions_and_login(self):
        from django.contrib.auth.models import Group
        from django.utils import timezone
        from .registration import add_months
        member=get_user_model().objects.create_user("membership@example.test",password="Test-membership-password-49!",is_staff=True)
        member.groups.add(Group.objects.create(name="CareGrid Membership Admin"))
        app=self.apply("ngo")
        self.client.force_login(member)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        app.refresh_from_db()
        expiry=app.membership_expires_on
        url=reverse("live_membership_action",args=[app.pk])
        self.assertContains(self.client.get(reverse("registration_reviews")),"License registry")
        self.client.post(url,{"action":"suspend"})
        app.refresh_from_db()
        self.assertEqual(app.membership_restriction,"suspended")
        self.assertFalse(app.membership_active)
        self.client.logout()
        credentials={"action":"login","username":app.user.email,"password":"A-unique-local-passphrase-49!"}
        self.assertEqual(self.client.post(reverse("web_login"),credentials).status_code,403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(url,{"action":"reactivate"}).status_code,403)
        self.client.force_login(member)
        self.client.post(url,{"action":"block"})
        app.refresh_from_db()
        self.assertEqual(app.membership_restriction,"blocked")
        self.client.post(url,{"action":"reactivate"})
        app.refresh_from_db()
        self.assertTrue(app.membership_active)
        self.assertEqual(app.membership_expires_on,expiry)
        self.client.post(url,{"action":"renew"})
        app.refresh_from_db()
        self.assertEqual(app.membership_plan,"annual")
        self.assertEqual(app.membership_expires_on,add_months(max(timezone.localdate(),expiry),12))

    def test_membership_admin_can_register_directly(self):
        from django.contrib.auth.models import Group
        member=get_user_model().objects.create_user("membership@example.test",password="Test-membership-password-49!",is_staff=True)
        member.groups.add(Group.objects.create(name="CareGrid Membership Admin"))
        self.client.force_login(member)
        data=self.payload("ngo")
        data["confirm_password"]=data["password"]
        self.assertRedirects(self.client.post(reverse("live_membership_register"),data,format="multipart"),reverse("registration_reviews"))
        app=Application.objects.get(role="ngo")
        self.assertTrue(app.membership_active)
        self.assertEqual(app.reviewed_by,member)
        self.assertEqual(app.documents.count(),2)

    def test_trial_quota_and_ngo_isolation(self):
        from datetime import timedelta
        from django.utils import timezone
        ngo=self.apply("ngo")
        ngo.status="approved"
        ngo.membership_started_on=timezone.localdate()
        ngo.membership_expires_on=timezone.localdate()+timedelta(days=5)
        ngo.save()
        self.client.force_login(ngo.user)
        url=reverse("live_ngo_register_beneficiary")
        self.assertContains(self.client.get(reverse("registration_account")),"5 beneficiary registrations")
        for i in range(5):
            data=self.payload()
            data["email"]="beneficiary%d@example.test"%i
            data["cnic"]="12345-%07d-1"%i
            data["confirm_password"]=data["password"]
            self.assertRedirects(self.client.post(url,data,format="multipart"),reverse("registration_account"))
        ngo.refresh_from_db()
        self.assertEqual(ngo.beneficiary_slots_used,5)
        self.assertEqual(Beneficiary.objects.filter(ngo_reference=str(ngo.pk)).count(),5)
        data=self.payload()
        data["email"]="sixth@example.test"
        data["confirm_password"]=data["password"]
        response=self.client.post(url,data,format="multipart")
        self.assertContains(response,"Trial limit reached",status_code=400)
        self.assertFalse(get_user_model().objects.filter(email="sixth@example.test").exists())
        self.assertEqual(self.client.get(reverse("preview_library")).status_code,403)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(url,{}).status_code,403)
        ngo.membership_plan="annual"
        ngo.save(update_fields=["membership_plan"])
        self.client.force_login(ngo.user)
        data=self.payload()
        data["email"]="sixth@example.test"
        data["confirm_password"]=data["password"]
        self.assertRedirects(self.client.post(url,data,format="multipart"),reverse("registration_account"))
        ngo.refresh_from_db()
        self.assertEqual(ngo.beneficiary_slots_used,6)
        ngo.membership_expires_on=timezone.localdate()
        ngo.save(update_fields=["membership_expires_on"])
        self.assertEqual(self.client.post(url,{}).status_code,403)

    def test_ngo_admin_approval_enforces_trial_quota(self):
        app=self.apply()
        ngo=self.selected
        ngo.membership_plan="trial"
        ngo.beneficiary_slots_used=5
        ngo.save(update_fields=["membership_plan","beneficiary_slots_used"])
        self.client.force_login(self.ngo_admin)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        app.refresh_from_db()
        self.assertEqual(app.status,"pending")
        self.assertFalse(Beneficiary.objects.filter(user=app.user).exists())

    def test_signup_requires_ngo_and_normalizes_cnic(self):
        data=self.payload()
        self.assertEqual(self.client.post(self.root+"auth/signup/",data,format="multipart").status_code,400)
        ngo,admin=self.tenant()
        data=self.payload()
        data.update(ngo_reference=str(ngo.pk),cnic="1234512345671")
        data["email_proof"]=email_proof_fixture(data["email"])
        response=self.client.post(self.root+"auth/signup/",data,format="multipart")
        self.assertEqual(response.status_code,201,response.data)
        app=Application.objects.get(pk=response.data["reference"])
        self.assertEqual(app.requested_ngo,ngo)
        self.assertEqual(app.cnic,"12345-1234567-1")
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse("registration_reviews")).status_code,403)
        self.assertEqual(self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"}).status_code,403)

    def test_manual_expiry_validated_and_audited(self):
        from datetime import timedelta
        from django.contrib.auth.models import Group
        from django.utils import timezone
        from .models import MembershipExpiryChange
        member=get_user_model().objects.create_user("expiry-admin@example.test",password="Test-membership-password-49!",is_staff=True)
        member.groups.add(Group.objects.get_or_create(name="CareGrid Membership Admin")[0])
        app=self.apply("ngo")
        self.client.force_login(member)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        app.refresh_from_db()
        start=app.membership_started_on
        url=reverse("live_membership_action",args=[app.pk])
        def edit(day,reason="Correction"):
            return self.client.post(url,{"action":"edit_expiry","expires_on":day,"reason":reason})
        self.assertEqual(edit((start+timedelta(days=32)).isoformat()).status_code,302)
        app.refresh_from_db()
        self.assertEqual(app.membership_expires_on,__import__('mobile_api.registration',fromlist=['add_months']).add_months(start,1))
        self.assertFalse(MembershipExpiryChange.objects.exists())
        edit((start+timedelta(days=2)).isoformat())
        app.refresh_from_db()
        self.assertEqual(app.membership_expires_on,start+timedelta(days=2))
        event=MembershipExpiryChange.objects.get()
        self.assertEqual(event.changed_by,member)
        self.assertEqual(event.old_expiry,__import__('mobile_api.registration',fromlist=['add_months']).add_months(start,1))
        self.assertEqual(event.new_expiry,start+timedelta(days=2))
        self.assertEqual(event.reason,"Correction")
        edit("not-a-date")
        edit(start.isoformat(),"")
        edit((start-timedelta(days=1)).isoformat())
        self.assertEqual(MembershipExpiryChange.objects.count(),1)
        self.client.force_login(self.admin)
        self.assertEqual(edit(start.isoformat()).status_code,403)
        self.client.force_login(app.user)
        self.assertEqual(edit(start.isoformat()).status_code,403)
        self.client.force_login(member)
        self.client.post(url,{"action":"renew"})
        edit((start+timedelta(days=30)).isoformat())
        app.refresh_from_db()
        self.assertEqual(app.membership_plan,"annual")
        self.assertEqual(app.membership_expires_on,start+timedelta(days=30))
        self.client.post(url,{"action":"suspend"})
        edit(start.isoformat())
        app.refresh_from_db()
        self.assertEqual(app.membership_restriction,"suspended")
        self.assertEqual(app.membership_expires_on,start)
        self.assertFalse(app.membership_active)
        self.assertEqual(app.membership_days_left,0)
        self.assertEqual(MembershipExpiryChange.objects.count(),3)

    def test_ngo_workspace_sections_and_live_registry(self):
        from datetime import timedelta
        from django.utils import timezone
        ngo=self.apply("ngo")
        ngo.status="approved"
        ngo.membership_started_on=timezone.localdate()
        ngo.membership_expires_on=timezone.localdate()+timedelta(days=5)
        ngo.save()
        self.client.force_login(ngo.user)
        url=reverse("registration_account")
        response=self.client.get(url)
        self.assertContains(response,"NGO Welfare &amp; Subsidy Pool Console")
        self.assertContains(response,"live-ngo-nav")
        self.assertContains(response,"5 beneficiary registrations")
        self.assertNotContains(response,'id="ben-name"')
        self.assertContains(self.client.get(url,{"section":"register"}),'id="ben-name"')
        self.assertContains(self.client.get(url,{"section":"beneficiaries"}),"Your beneficiaries")
        self.assertContains(self.client.get(url,{"section":"license"}),"Membership details")
        self.assertNotContains(self.client.get(url,{"section":"ai"}),'id="ben-name"')
        self.assertEqual(self.client.get(reverse("preview_library")).status_code,403)

    def test_separate_ngo_admin_provisioning_and_tenant_isolation(self):
        from datetime import timedelta
        from django.contrib.auth.models import Group
        from django.utils import timezone
        from .models import NgoAdministrator, NgoActivity
        member=get_user_model().objects.create_user("tenant-member@example.test",password="Test-membership-password-49!",is_staff=True)
        member.groups.add(Group.objects.get_or_create(name="CareGrid Membership Admin")[0])
        ngo=self.apply("ngo")
        ngo.status="approved"
        ngo.membership_started_on=timezone.localdate()
        ngo.membership_expires_on=timezone.localdate()+timedelta(days=5)
        ngo.membership_plan="annual"
        ngo.save()
        other_user=get_user_model().objects.create_user("other-ngo@example.test")
        other=Application.objects.create(user=other_user,role="ngo",full_name="Other NGO",phone="03000000000",address="Test",status="approved",membership_started_on=timezone.localdate(),membership_expires_on=timezone.localdate()+timedelta(days=5),membership_plan="annual")
        create=reverse("live_create_ngo_admin",args=[ngo.pk])
        data={"email":"tenant-admin@example.test","password":"Tenant-admin-password-49!","confirm_password":"Tenant-admin-password-49!"}
        self.client.force_login(self.admin)
        self.assertEqual(self.client.post(create,data).status_code,403)
        self.client.force_login(member)
        self.client.post(create,data)
        link=NgoAdministrator.objects.get(ngo=ngo)
        self.assertFalse(link.user.is_staff)
        self.assertFalse(link.user.is_superuser)
        self.assertTrue(link.user.check_password(data["password"]))
        self.client.logout()
        import re
        response=self.client.post(reverse("web_login"),{"action":"login","username":data["email"],"password":data["password"]})
        self.assertContains(response,"Verify your email")
        code=re.search(r"\b\d{6}\b",mail.outbox[-1].body).group()
        self.assertRedirects(self.client.post(reverse("web_login"),{"action":"verify","code":code}),reverse("registration_account"))
        self.assertEqual(self.client.get(reverse("user_management")).status_code,403)
        self.assertEqual(self.client.get(reverse("registration_reviews")).status_code,302)
        own_user=get_user_model().objects.create_user("own-ben@example.test")
        own=Beneficiary.objects.create(user=own_user,full_name="Own beneficiary",ngo_name=ngo.full_name,ngo_reference=str(ngo.pk),account_status="active")
        foreign_user=get_user_model().objects.create_user("foreign-ben@example.test")
        foreign=Beneficiary.objects.create(user=foreign_user,full_name="Foreign beneficiary",ngo_name=other.full_name,ngo_reference=str(other.pk),account_status="active")
        response=self.client.get(reverse("registration_account"),{"section":"operations"})
        self.assertContains(response,"Own beneficiary")
        self.assertNotContains(response,"Foreign beneficiary")
        self.assertEqual(self.client.post(reverse("live_ngo_beneficiary_action",args=[foreign.pk]),{"action":"block_account"}).status_code,404)
        foreign.refresh_from_db()
        self.assertEqual(foreign.account_status,"active")
        self.client.post(reverse("live_ngo_beneficiary_action",args=[own.pk]),{"action":"issue_card"})
        own.refresh_from_db()
        self.assertTrue(own.digital_id)
        self.client.post(reverse("live_ngo_beneficiary_action",args=[own.pk]),{"action":"block_account"})
        own.refresh_from_db()
        self.assertEqual(own.account_status,"blocked")
        self.assertTrue(NgoActivity.objects.filter(ngo=ngo,action="block_account").exists())
        self.assertEqual(self.client.post(reverse("live_membership_action",args=[ngo.pk]),{"action":"renew"}).status_code,403)
        ngo.membership_plan="trial"
        ngo.membership_started_on=timezone.localdate()-timedelta(days=5)
        ngo.save(update_fields=["membership_plan","membership_started_on"])
        self.assertEqual(self.client.get(reverse("registration_account"),{"section":"operations"}).status_code,403)
        self.assertEqual(self.client.post(reverse("live_ngo_beneficiary_action",args=[own.pk]),{"action":"reactivate_account"}).status_code,403)

    def test_manage_admin_credentials_and_removal(self):
        from datetime import timedelta
        from django.contrib.auth.models import Group
        from django.utils import timezone
        from .models import NgoAdministrator
        member=get_user_model().objects.create_user("manage-member@example.test",is_staff=True)
        member.groups.add(Group.objects.get_or_create(name="CareGrid Membership Admin")[0])
        ngo=self.apply("ngo")
        ngo.status="approved"
        ngo.membership_started_on=timezone.localdate()
        ngo.membership_expires_on=timezone.localdate()+timedelta(days=5)
        ngo.save()
        self.client.force_login(member)
        self.client.post(reverse("live_create_ngo_admin",args=[ngo.pk]),{"email":"old-admin@example.test","password":"Original-admin-49!","confirm_password":"Original-admin-49!"})
        link=NgoAdministrator.objects.get(ngo=ngo)
        user=link.user
        url=reverse("live_manage_ngo_admin",args=[ngo.pk])
        self.client.post(url,{"action":"credentials","email":"new-admin@example.test","password":"Replacement-admin-49!","confirm_password":"Replacement-admin-49!"})
        user.refresh_from_db()
        self.assertEqual(user.email,"new-admin@example.test")
        self.assertTrue(user.check_password("Replacement-admin-49!"))
        self.client.force_login(user)
        self.assertEqual(self.client.post(url,{"action":"remove"}).status_code,403)
        self.client.force_login(member)
        self.client.post(url,{"action":"remove"})
        user.refresh_from_db()
        self.assertFalse(user.is_active)
        self.assertFalse(user.has_usable_password())
        self.assertFalse(NgoAdministrator.objects.filter(ngo=ngo).exists())
        self.assertTrue(Application.objects.filter(pk=ngo.pk).exists())

    def test_annual_workspace_records_tenant_scope(self):
        from datetime import timedelta
        from django.utils import timezone
        from .models import NgoAdministrator, NgoWorkspaceRecord
        ngo=self.apply("ngo")
        ngo.status="approved"
        ngo.membership_plan="annual"
        ngo.membership_started_on=timezone.localdate()
        ngo.membership_expires_on=timezone.localdate()+timedelta(days=5)
        ngo.save()
        user=get_user_model().objects.create_user("workspace-admin@example.test")
        NgoAdministrator.objects.create(ngo=ngo,user=user)
        other_user=get_user_model().objects.create_user("workspace-other@example.test")
        other=Application.objects.create(user=other_user,role="ngo",full_name="Other NGO",status="approved")
        foreign=NgoWorkspaceRecord.objects.create(ngo=other,kind="providers",title="Foreign provider")
        self.client.force_login(user)
        url=reverse("live_ngo_workspace_action")
        self.client.post(url,{"kind":"providers","action":"create","title":"Own provider"})
        own=NgoWorkspaceRecord.objects.get(ngo=ngo)
        response=self.client.get(reverse("registration_account"),{"section":"providers"})
        self.assertContains(response,"Own provider")
        self.assertNotContains(response,"Foreign provider")
        self.assertEqual(self.client.post(url,{"kind":"providers","action":"archive","record_id":foreign.pk}).status_code,404)
        self.client.post(url,{"kind":"providers","action":"complete","record_id":own.pk})
        own.refresh_from_db()
        self.assertEqual(own.state,"completed")
        ngo.membership_plan="trial"
        ngo.membership_started_on=timezone.localdate()-timedelta(days=5)
        ngo.save(update_fields=["membership_plan","membership_started_on"])
        self.assertEqual(self.client.post(url,{"kind":"providers","action":"archive","record_id":own.pk}).status_code,403)
        self.assertEqual(self.client.get(reverse("registration_account"),{"section":"assistant"}).status_code,403)

    def test_distinct_owner_and_admin_dashboards(self):
        from datetime import timedelta
        from django.utils import timezone
        from .models import NgoAdministrator, NgoWorkspaceRecord
        ngo=self.apply("ngo")
        ngo.status="approved"
        ngo.membership_plan="annual"
        ngo.membership_started_on=timezone.localdate()
        ngo.membership_expires_on=timezone.localdate()+timedelta(days=30)
        ngo.save()
        admin_user=get_user_model().objects.create_user("dashboard-admin@example.test")
        NgoAdministrator.objects.create(ngo=ngo,user=admin_user)
        other_user=get_user_model().objects.create_user("dashboard-other@example.test")
        other=Application.objects.create(user=other_user,role="ngo",full_name="Other NGO",status="approved")
        own=NgoWorkspaceRecord.objects.create(ngo=ngo,kind="providers",title="Owned provider")
        NgoWorkspaceRecord.objects.create(ngo=other,kind="providers",title="Foreign provider")
        ben_user=get_user_model().objects.create_user("dashboard-ben@example.test")
        ben=Beneficiary.objects.create(user=ben_user,full_name="Owned beneficiary",ngo_name=ngo.full_name,ngo_reference=str(ngo.pk),account_status="active")
        url=reverse("registration_account")
        action=reverse("live_ngo_workspace_action")
        self.client.force_login(ngo.user)
        response=self.client.get(url)
        self.assertTemplateUsed(response,"ngo/owner_dashboard.html")
        self.assertContains(response,"NGO Workspace")
        self.assertNotContains(response,"NGO Owner")
        self.assertContains(response,"Ask CareGrid")
        self.assertContains(response,"Organization workspace")
        self.assertNotContains(response,"Manage NGO operations")
        response=self.client.get(url,{"section":"providers"})
        self.assertContains(response,"Owned provider")
        self.assertNotContains(response,"Foreign provider")
        self.assertNotContains(response,"Add record")
        self.assertContains(self.client.get(url,{"section":"digital-ids"}),"Owned beneficiary")
        ben.digital_id="CG-TEST-CARD"
        ben.issued_at=timezone.localdate()
        ben.expires_at=timezone.localdate()+timedelta(days=30)
        ben.card_status="active"
        ben.save()
        response=self.client.get(url,{"section":"digital-ids"})
        self.assertContains(response,'data-card-dialog="cg-id-'+str(ben.pk)+'"')
        self.assertContains(response,ngo.full_name)
        self.assertContains(response,"CG-TEST-CARD")
        self.assertNotContains(response,'value="block_card"')
        self.assertContains(response,"Ask CareGrid")
        self.assertNotContains(self.client.get(url,{"section":"digital-ids","q":"nonmatching"}),"CG-TEST-CARD")
        ben.digital_id=None
        ben.card_status="not_issued"
        ben.issued_at=None
        ben.expires_at=None
        ben.save()
        self.assertEqual(self.client.get(url,{"section":"operations"}).status_code,403)
        self.assertEqual(self.client.post(action,{"kind":"providers","action":"archive","record_id":own.pk}).status_code,403)
        self.assertEqual(self.client.post(reverse("live_ngo_beneficiary_action",args=[ben.pk]),{"action":"issue_card"}).status_code,403)
        self.client.force_login(admin_user)
        response=self.client.get(url)
        self.assertTemplateUsed(response,"ngo/admin_dashboard.html")
        self.assertContains(response,"NGO Admin Workspace")
        self.assertContains(response,"Manage NGO operations")
        self.assertContains(self.client.get(url,{"section":"providers"}),"Add record")
        self.assertContains(self.client.get(url,{"section":"digital-ids"}),"Issue Digital ID")
        self.assertContains(self.client.get(url,{"section":"license"}),"Membership details")
        ngo.membership_plan="trial"
        ngo.membership_started_on=timezone.localdate()-timedelta(days=5)
        ngo.save(update_fields=["membership_plan","membership_started_on"])
        for account in (ngo.user,admin_user):
            self.client.force_login(account)
            self.assertEqual(self.client.get(url,{"section":"providers"}).status_code,403)
            self.assertEqual(self.client.get(url,{"section":"assistant"}).status_code,403)
            self.assertContains(self.client.get(url,{"section":"license"}),"Full access has ended.")

    def test_tenant_photo_view_and_replacement(self):
        from io import BytesIO
        from PIL import Image
        from .models import BeneficiaryPhoto, NgoActivity
        def picture(color):
            stream=BytesIO()
            Image.new("RGB",(40,60),color).save(stream,format="PNG")
            return stream.getvalue()
        app=self.apply()
        original=picture("red")
        app.documents.filter(kind="photo").update(content=original)
        self.client.force_login(self.ngo_admin)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        beneficiary=Beneficiary.objects.get(user=app.user)
        photo_url=reverse("live_ngo_beneficiary_photo",args=[beneficiary.pk])
        self.client.post(reverse("live_ngo_beneficiary_action",args=[beneficiary.pk]),{"action":"issue_card"})
        beneficiary.refresh_from_db()
        card_id=beneficiary.digital_id
        self.assertTrue(card_id)
        self.client.force_login(self.selected.user)
        response=self.client.get(photo_url)
        self.assertEqual(response.status_code,200)
        self.assertEqual(response["Content-Type"],"image/jpeg")
        self.assertIn("no-store",response["Cache-Control"])
        page=self.client.get(reverse("registration_account"),{"section":"digital-ids"})
        self.assertContains(page,"Edit Details")
        self.assertContains(page,"Replace photograph (optional)")
        self.assertNotContains(page,"Change Photograph")
        self.client.post(photo_url,{"photo":SimpleUploadedFile("replacement.png",picture("blue"))},format="multipart")
        saved=BeneficiaryPhoto.objects.get(beneficiary=beneficiary)
        self.assertEqual(saved.updated_by,self.selected.user)
        self.assertEqual(bytes(app.documents.get(kind="photo").content),original)
        beneficiary.refresh_from_db()
        self.assertEqual(beneficiary.digital_id,card_id)
        self.assertEqual(beneficiary.card_status,"active")
        self.assertEqual(self.client.get(photo_url).content,bytes(saved.content))
        self.assertTrue(NgoActivity.objects.filter(ngo=self.selected,action="beneficiary_photo_updated").exists())
        self.client.force_login(self.ngo_admin)
        self.client.post(photo_url,{"photo":SimpleUploadedFile("invalid.png",b"not an image")},format="multipart")
        self.assertEqual(bytes(BeneficiaryPhoto.objects.get(pk=saved.pk).content),bytes(saved.content))
        other,other_admin=self.tenant("PhotoForeign")
        self.client.force_login(other_admin)
        self.assertEqual(self.client.get(photo_url).status_code,404)
        self.assertEqual(self.client.post(photo_url,{"photo":SimpleUploadedFile("x.png",picture("green"))},format="multipart").status_code,404)
        self.client.force_login(self.ngo_admin)
        self.client.post(photo_url,{"photo":SimpleUploadedFile("admin.png",picture("green"))},format="multipart")
        saved.refresh_from_db()
        self.assertEqual(saved.updated_by,self.ngo_admin)
        from datetime import timedelta
        from django.utils import timezone
        self.selected.membership_plan="trial"
        self.selected.membership_started_on=timezone.localdate()-timedelta(days=5)
        self.selected.save(update_fields=["membership_plan","membership_started_on"])
        self.assertEqual(self.client.get(photo_url).status_code,403)
        self.client.logout()
        self.assertEqual(self.client.get(photo_url).status_code,403)

    def test_beneficiary_corrections_and_issuer_prefix(self):
        from io import BytesIO
        from PIL import Image
        from .registration import ngo_card_prefix
        from .models import BeneficiaryCorrection, BeneficiaryPhoto
        self.assertEqual(ngo_card_prefix("Al Khidmat"),"AK")
        self.assertEqual(ngo_card_prefix("Al-Khidmat Care"),"AK")
        self.assertEqual(ngo_card_prefix("Alkhidmat Foundation Pakistan"),"AK")
        self.assertEqual(ngo_card_prefix("Edhi Foundation"),"ED")
        app=self.apply()
        self.selected.full_name="Al Khidmat"
        self.selected.save(update_fields=["full_name"])
        self.client.force_login(self.ngo_admin)
        self.client.post(reverse("registration_review",args=[app.pk]),{"decision":"approve"})
        beneficiary=Beneficiary.objects.get(user=app.user)
        self.client.post(reverse("live_ngo_beneficiary_action",args=[beneficiary.pk]),{"action":"issue_card"})
        beneficiary.refresh_from_db()
        card=beneficiary.digital_id
        self.assertTrue(card.startswith("AK-"))
        url=reverse("live_ngo_beneficiary_edit",args=[beneficiary.pk])
        data={"full_name":"Corrected Applicant","cnic":"5432112345671","address":"Corrected address","reason":"Verified test correction"}
        self.client.force_login(self.selected.user)
        self.assertContains(self.client.get(reverse("registration_account"),{"section":"beneficiaries"}),"Edit Details")
        stream=BytesIO()
        Image.new("RGB",(40,60),"blue").save(stream,format="PNG")
        response=self.client.post(url,{**data,"photo":SimpleUploadedFile("photo.png",stream.getvalue())},format="multipart")
        self.assertEqual(response.status_code,302)
        beneficiary.refresh_from_db()
        self.assertEqual(beneficiary.full_name,data["full_name"])
        self.assertEqual(beneficiary.cnic,"54321-1234567-1")
        self.assertEqual(beneficiary.address,data["address"])
        self.assertEqual(beneficiary.digital_id,card)
        self.assertTrue(BeneficiaryPhoto.objects.filter(beneficiary=beneficiary).exists())
        self.assertEqual(BeneficiaryCorrection.objects.get(beneficiary=beneficiary).reason,data["reason"])
        app.refresh_from_db()
        self.assertNotEqual(app.full_name,beneficiary.full_name)
        self.client.force_login(self.ngo_admin)
        self.assertContains(self.client.get(reverse("registration_account"),{"section":"digital-ids"}),data["full_name"])
        self.client.post(url,{**data,"cnic":"123"},format="multipart")
        beneficiary.refresh_from_db()
        self.assertEqual(beneficiary.cnic,"54321-1234567-1")
        other,foreign=self.tenant("CorrectionForeign")
        self.client.force_login(foreign)
        self.assertEqual(self.client.post(url,data,format="multipart").status_code,404)
        self.client.force_login(self.ngo_admin)
        self.client.post(url,{**data,"full_name":"Admin correction"},format="multipart")
        beneficiary.refresh_from_db()
        self.assertEqual(beneficiary.full_name,"Admin correction")
        from datetime import timedelta
        from django.utils import timezone
        self.selected.membership_plan="trial"
        self.selected.membership_started_on=timezone.localdate()-timedelta(days=5)
        self.selected.save(update_fields=["membership_plan","membership_started_on"])
        self.assertEqual(self.client.post(url,data,format="multipart").status_code,403)

    def test_officer_shortcut_survives_verification(self):
        import re
        _, officer = self.tenant("Pickup")
        officer.email = officer.username
        officer.set_password("Fixture-passphrase-49!")
        officer.save()
        account = reverse("registration_account")
        login = reverse("web_login")
        self.assertRedirects(self.client.get(account + "?section=eligibility"), login)
        self.client.post(login, {"username": officer.email, "password": "Fixture-passphrase-49!"})
        code = re.search(r"\b\d{6}\b", mail.outbox[-1].body).group()
        self.assertRedirects(self.client.post(login, {"action": "verify", "code": code}),
                             account + "?section=eligibility")
        self.assertNotIn("cg_officer_section", self.client.session)
        self.client.logout()
        self.client.get(account, {"section": "https://example.invalid/"})
        self.assertNotIn("cg_officer_section", self.client.session)

    def test_independent_browser_sessions(self):
        from django.test import Client
        a,admin_a=self.tenant("SessionA")
        b,admin_b=self.tenant("SessionB")
        first,second=Client(),Client()
        first.force_login(admin_a)
        second.force_login(admin_b)
        url=reverse("registration_account")
        self.assertContains(first.get(url),a.full_name)
        self.assertNotContains(first.get(url),b.full_name)
        self.assertContains(second.get(url),b.full_name)
        self.assertNotEqual(first.cookies[settings.SESSION_COOKIE_NAME].value,second.cookies[settings.SESSION_COOKIE_NAME].value)
        first.post(reverse("web_logout"))
        self.assertRedirects(first.get(url),reverse("web_login"))
        self.assertContains(second.get(url),b.full_name)

    def test_month_trial_access_boundary(self):
        from datetime import timedelta
        from django.utils import timezone
        from .registration import add_months
        ngo,admin=self.tenant("TrialBoundary")
        today=timezone.localdate()
        ngo.membership_plan="trial"
        ngo.membership_started_on=today-timedelta(days=4)
        ngo.membership_expires_on=add_months(ngo.membership_started_on,1)
        ngo.save()
        self.client.force_login(admin)
        url=reverse("registration_account")
        locked=("register","applications","operations","digital-ids","providers","sponsors","food","notifications","funds","reports","assistant")
        for section in locked:
            self.assertEqual(self.client.get(url,{"section":section}).status_code,200,section)
        ngo.membership_started_on=today-timedelta(days=5)
        ngo.save(update_fields=["membership_started_on"])
        for section in locked:
            self.assertEqual(self.client.get(url,{"section":section}).status_code,403,section)
        for section in ("overview","beneficiaries","license"):
            self.assertEqual(self.client.get(url,{"section":section}).status_code,200,section)
        self.assertEqual(self.client.post(reverse("live_ngo_register_beneficiary"),{}).status_code,403)
        self.assertEqual(self.client.post(reverse("live_ngo_workspace_action"),{"kind":"providers","action":"create","title":"Locked"}).status_code,403)
        self.assertNotContains(self.client.get(url),"Ask CareGrid")
        self.assertNotContains(self.client.get(url,{"section":"beneficiaries"}),"Edit Details")
