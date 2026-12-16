from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient
from .models import SupportComplaint

class SupportTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(username='support-a@test.test')
        self.other = get_user_model().objects.create_user(username='support-b@test.test')
        self.client = APIClient()
        self.url = '/api/mobile/v1/beneficiary/me/complaints/'

    @patch('mobile_api.support.mobile_role', return_value='beneficiary')
    def test_create_and_isolation(self, role):
        self.client.force_authenticate(self.user)
        result = self.client.post(self.url, {'category':'Other','subject':'Test complaint','description':'A sufficiently long complaint.', 'status':'resolved'}, format='json')
        self.assertEqual(result.status_code, 201)
        self.assertEqual(result.data['status'], 'submitted')
        self.assertEqual(SupportComplaint.objects.get().user, self.user)
        self.assertEqual(len(self.client.get(self.url).data['complaints']), 1)
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.get(self.url).data['complaints'], [])
        self.assertEqual(self.client.post(self.url, {'subject':'x'}, format='json').status_code, 400)

    def test_anonymous_denied(self):
        self.assertEqual(self.client.get(self.url).status_code, 401)
