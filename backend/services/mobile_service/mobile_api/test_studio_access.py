from datetime import timedelta

from django.conf import settings
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from unittest import skipUnless

from .models import RegistrationApplication as App, NgoAdministrator

@skipUnless(settings.CAREGRID_INTEGRATED_ADMIN, 'Local portal only')
class StudioAccessTests(TestCase):
    route='/api/mobile/v1/campaign/'

    def setUp(self):
        def user(key):
            return get_user_model().objects.create_user(key+'@example.test')
        def tenant(key):
            app=App.objects.create(user=user(key),role='ngo',status='approved',full_name=key,
                membership_plan='annual',membership_started_on=timezone.localdate(),
                membership_expires_on=timezone.localdate()+timedelta(days=365))
            admin=user(key+'-admin')
            NgoAdministrator.objects.create(user=admin,ngo=app)
            return app,admin
        self.ngo,self.admin=tenant('first')
        self.other,self.second=tenant('second')
        self.pharmacy=user('pharmacy')
        App.objects.create(user=self.pharmacy,role='pharmacy',status='approved',requested_ngo=self.ngo)

    def post(self,action,revision):
        return self.client.post(self.route,{'action':action,'revision':revision},content_type='application/json')

    def test_private_screens(self):
        self.assertEqual(self.client.get('/studio/').status_code,302)
        self.assertNotContains(self.client.get('/'),'AI Studio')
        self.assertNotContains(self.client.get('/login/'),'AI Studio')
        self.assertContains(self.client.get('/login/?signup=1&role=sponsor'),'value="sponsor" selected')
        for user,allowed in [(self.admin,'/studio/'),(self.ngo.user,'/campaign/'),(self.pharmacy,'/prescription-reader/')]:
            self.client.force_login(user)
            for path in ['/studio/','/campaign/','/prescription-reader/']:
                self.assertEqual(self.client.get(path).status_code,200 if path==allowed else 403)
        self.assertEqual(self.post('approve',0).status_code,403)

    def test_review_is_tenant_bound(self):
        self.client.force_login(self.ngo.user)
        revision=self.post('submit',0).json()['revision']
        self.assertEqual(self.post('approve',revision).status_code,403)
        self.client.force_login(self.second)
        self.assertEqual(self.client.get(self.route).json()['stage'],'draft')
        self.assertEqual(self.post('approve',revision).status_code,409)
        self.client.force_login(self.admin)
        self.assertEqual(self.post('approve',revision).json()['stage'],'approved')
        self.assertEqual(self.post('return',revision).status_code,409)
        self.ngo.membership_restriction='suspended'
        self.ngo.save()
        self.assertEqual(self.client.get('/studio/').status_code,403)
