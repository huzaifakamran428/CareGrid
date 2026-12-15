from django.test import TestCase
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

class Sprint2Tests(TestCase):
    databases={'default','identity','audit'}
    def setUp(self):
        self.client=APIClient()
        self.admin=get_user_model().objects.db_manager('identity').create_user(username='membership',password='Test-only-password-123',role='membership_admin')
    def login(self, username, password='Test-only-password-123'):
        self.client.credentials()
        r=self.client.post('/api/login/',{'username':username,'password':password},format='json'); self.assertEqual(r.status_code,200,r.data)
        self.client.credentials(HTTP_AUTHORIZATION='Bearer '+r.data['token'])
    def onboard(self, name):
        self.login('membership')
        r=self.client.post('/api/ngos/',dict(name=name,registration_number=name,email='test@example.com',phone='123',address='Test',username=name,password='Test-only-password-123'),format='json'); self.assertEqual(r.status_code,201,r.data)
        pk=r.data['id']; self.assertEqual(self.client.post(f'/api/ngos/{pk}/state/activate/').status_code,200); return pk
    def test_login_logout(self):
        self.assertEqual(self.client.get('/api/dashboard/').status_code,401)
        self.login('membership'); self.assertEqual(self.client.get('/api/dashboard/').status_code,403)
        self.assertEqual(self.client.post('/api/logout/').status_code,204)
        self.assertEqual(self.client.get('/api/dashboard/').status_code,401)
    def test_quota_and_tenant(self):
        self.onboard('ngo-a'); self.onboard('ngo-b'); self.login('ngo-a')
        for i in range(5):
            r=self.client.post('/api/beneficiaries/',{'full_name':f'Person {i}','address':'Test'},format='json'); self.assertEqual(r.status_code,201,r.data)
        pk=r.data['id']; self.assertEqual(self.client.post('/api/beneficiaries/',{'full_name':'Six','address':'Test'},format='json').status_code,400)
        self.login('ngo-b'); self.assertEqual(self.client.get(f'/api/beneficiaries/{pk}/').status_code,404)

    def test_five_day_trial_and_independent_tokens(self):
        from datetime import timedelta
        from services.subscription_service.apps.licensing.models import NGOSubscription
        pk=self.onboard("session-ngo")
        sub=NGOSubscription.objects.get(ngo_id=pk)
        from services.organization_service.apps.ngos.domain import plus_months
        self.assertEqual(sub.expiry_date,plus_months(sub.start_date,1))
        self.assertEqual(sub.plan.duration,30)
        a,b=APIClient(),APIClient()
        for client in (a,b):
            r=client.post("/api/login/",{"username":"session-ngo","password":"Test-only-password-123"},format="json")
            self.assertEqual(r.status_code,200)
            client.credentials(HTTP_AUTHORIZATION="Bearer "+r.data["token"])
        self.assertEqual(a.post("/api/logout/").status_code,204)
        self.assertEqual(a.get("/api/dashboard/").status_code,401)
        self.assertEqual(b.get("/api/dashboard/").status_code,200)
        from unittest.mock import patch
        with patch("services.organization_service.apps.ngos.api.sprint2.timezone.localdate",return_value=sub.start_date+timedelta(days=5)):
            self.assertEqual(b.get("/api/beneficiaries/").status_code,200)
            self.assertEqual(b.post("/api/beneficiaries/",{"full_name":"Locked","address":"Test"},format="json").status_code,403)
            self.assertEqual(b.get("/api/profile/").status_code,403)
