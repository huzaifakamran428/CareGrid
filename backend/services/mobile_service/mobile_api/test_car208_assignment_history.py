"""CAR-208 / S3-18: private assignment notice, history and live receipt state."""
from datetime import datetime, time, timedelta
from uuid import uuid4

from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .test_aid import PortalFixture, confirm_fixture
from .eligibility import LOCAL, today
from .models import FoodNeed
from .workflow_common import Context
from services.food_service.apps.live_workflows.manual_allocation import assign
from services.food_service.apps.live_workflows.models import FoodHandover
from services.notification_service.apps.live_workflows.models import Notice


@override_settings(CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True)
class AssignmentHistoryTests(PortalFixture, TestCase):
    def setUp(self):
        super().setUp()
        self.ngo.address = 'NGO collection centre'
        self.ngo.save(update_fields=['address'])
        self.other = self.new_person('Second beneficiary')
        confirm_fixture(self.ngo, self.manager, self.person)
        FoodNeed.objects.create(ngo=self.ngo, beneficiary=self.person, day=today(),
                                portions=4, ready_at=datetime.combine(today(), time.min, LOCAL),
                                recorded_by=self.manager)
        self.assignment = assign(Context(self.manager, 'ngo', self.ngo, True),
                                 self.batch.pk, self.lot.pk, self.person.pk, 4)
        self.url = '/api/mobile/v1/workflows/food/'
        self.api = APIClient()

    def rows(self, person, query=''):
        self.api.force_authenticate(person.user)
        result = self.api.get(self.url + query)
        self.assertEqual(result.status_code, 200, result.data)
        return result.data['records']

    def test_private_notice_and_reference(self):
        row = self.rows(self.person, f'?assignment={self.assignment.pk}')[0]
        details = row['details']
        self.assertEqual(details['Reference'], f'FA-{self.assignment.pk}')
        self.assertEqual(details['Quantity'], '4 portions')
        self.assertEqual(details['Pickup point'], 'NGO collection centre')
        self.assertIn('PKT', details['Pickup by'])
        self.assertEqual(details['Cost'], 'Free food')
        self.assertEqual(details['Status'], 'Assigned')
        notice = Notice.objects.get(recipient=self.person.user, workflow_link__endswith=f"#assignment-{self.assignment.pk}")
        self.assertIn('4 portions', notice.text)
        self.assertTrue(notice.link.endswith(f'#assignment-{self.assignment.pk}'))
        self.api.force_authenticate(self.person.user)
        response = self.api.get('/api/mobile/v1/workflows/notifications/')
        self.assertEqual(sum(row.get('link') == notice.link for row in response.data['records']), 1)
        self.assertEqual(self.rows(self.other), [])
        denial = self.api.get(self.url + f'?assignment={self.assignment.pk}')
        self.assertEqual(denial.status_code, 404)
        self.assertFalse(Notice.objects.filter(recipient=self.other.user).exists())

    def receipt(self, qty):
        FoodHandover.objects.create(collection_lot=self.lot, allocation=self.assignment,
            officer=self.manager, quantity=qty, receipt_key=uuid4(), delivered_at=timezone.now())

    def test_partial_then_received(self):
        self.receipt(2)
        detail = self.rows(self.person)[0]['details']
        self.assertEqual(detail['Status'], 'Partially received')
        self.assertEqual(detail['Remaining'], '2 portions')
        self.receipt(2)
        self.assertEqual(self.rows(self.person)[0]['details']['Status'], 'Received')

    def test_closed_and_expired_not_current(self):
        self.lot.closed_at = timezone.now()
        self.lot.save(update_fields=['closed_at'])
        detail = self.rows(self.person)[0]['details']
        self.assertEqual(detail['Status'], 'Cancelled')
        self.assertEqual(detail['Remaining'], '0 portions')
        self.lot.closed_at = None
        self.lot.expires_at = timezone.now()-timedelta(seconds=1)
        self.lot.save(update_fields=['closed_at', 'expires_at'])
        detail = self.rows(self.person)[0]['details']
        self.assertEqual(detail['Status'], 'Expired')
        self.assertIn('History only', detail['Instructions'])
