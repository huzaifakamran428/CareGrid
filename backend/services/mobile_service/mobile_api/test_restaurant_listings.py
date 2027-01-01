"""S3-01 / S3-04: real API, permissions, persistence and stock evidence."""
from datetime import timedelta
from uuid import uuid4

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from mobile_api.models import RegistrationApplication, NgoAdministrator
from services.admin_service.apps.live_workflows.models import WorkflowAudit
from services.food_service.apps.live_workflows.models import FoodListing, CollectionRequest
from services.food_service.apps.live_workflows.stock import stock_snapshot
from services.notification_service.apps.live_workflows.models import Notice


@override_settings(CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True)
class RestaurantListingTests(TestCase):
    url = '/api/mobile/v1/workflows/food/'

    def setUp(self):
        users = get_user_model()
        today = timezone.localdate()
        self.ngo = RegistrationApplication.objects.create(
            user=users.objects.create_user('ngo'), role='ngo', status='approved',
            full_name='Fixture NGO', membership_started_on=today,
            membership_expires_on=today+timedelta(days=100), membership_plan='annual')
        self.manager = users.objects.create_user('manager')
        NgoAdministrator.objects.create(user=self.manager, ngo=self.ngo)
        self.restaurant = self.restaurant_account('kitchen')
        self.other = self.restaurant_account('other')
        self.unapproved = self.restaurant_account('pending', status='pending')
        self.client = APIClient()
        self.values = dict(title='Bread rolls', food_type='Bakery', description='Fresh surplus rolls',
                           quantity=30, unit='portions', pickup_address='Fixture collection point',
                           pickup_latitude='31.5000000', pickup_longitude='74.3000000',
                           expires_at=(timezone.now()+timedelta(hours=4)).isoformat())

    def restaurant_account(self, username, status='approved'):
        user = get_user_model().objects.create_user(username)
        RegistrationApplication.objects.create(
            user=user, role='restaurant', status=status, requested_ngo=self.ngo, full_name=username)
        return user

    def post(self, user, action, *, expected=200, listing=None, **payload):
        self.client.force_authenticate(user)
        data = dict(action=action, **payload)
        if listing is not None:
            data['record_id'] = str(listing.pk)
        response = self.client.post(self.url, data, format='json')
        self.assertEqual(response.status_code, expected, response.data)
        return response.data

    def publish(self):
        data = self.post(self.restaurant, 'create', request_key=str(uuid4()), **self.values)
        return FoodListing.objects.get(pk=data['record_id'])

    def records(self, user):
        self.client.force_authenticate(user)
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        return response.data['records']

    def test_publish_and_retry(self):
        key = str(uuid4())
        a = self.post(self.restaurant, 'create', request_key=key, **self.values)
        b = self.post(self.restaurant, 'create', request_key=key, **self.values)
        self.assertEqual(a['record_id'], b['record_id'])
        self.assertEqual(FoodListing.objects.count(), 1)
        self.assertEqual(WorkflowAudit.objects.filter(action='food.create').count(), 1)
        self.assertEqual(self.records(self.restaurant)[0]['id'], a['record_id'])
        self.assertEqual(self.records(self.manager)[0]['details']['Available portions'], '30')
        self.post(self.restaurant, 'create', expected=400, request_key=key,
                  **{**self.values, 'quantity': 31})
        self.assertEqual(FoodListing.objects.count(), 1)

    def test_uncommitted_edit_and_original_retry(self):
        key = str(uuid4())
        result = self.post(self.restaurant, 'create', request_key=key, **self.values)
        listing = FoodListing.objects.get(pk=result['record_id'])
        self.post(self.restaurant, 'edit', listing=listing, version=1,
                  **{**self.values, 'title': 'Fresh bakery rolls', 'quantity': 35})
        listing.refresh_from_db()
        self.assertEqual((listing.title, listing.quantity, listing.version), ('Fresh bakery rolls', 35, 2))
        replay = self.post(self.restaurant, 'create', request_key=key, **self.values)
        self.assertEqual(replay['record_id'], str(listing.pk))
        listing.refresh_from_db()
        self.assertEqual(listing.title, 'Fresh bakery rolls')
        self.assertEqual(FoodListing.objects.count(), 1)

    def test_invalid_and_unapproved(self):
        for changes in ({'quantity': 0}, {'pickup_address': ''}, {'food_type': ''},
                        {'description': ''}, {'expires_at': timezone.now().isoformat()},
                        {'pickup_from': self.values['expires_at']}, {'pickup_longitude': ''}):
            with self.subTest(changes=changes):
                self.post(self.restaurant, 'create', expected=400, request_key=str(uuid4()),
                          **{**self.values, **changes})
        self.post(self.unapproved, 'create', expected=403, request_key=str(uuid4()), **self.values)
        self.assertFalse(FoodListing.objects.exists())

    def test_edit_reservation_floor_and_withdrawal(self):
        listing = self.publish()
        self.post(self.manager, 'request', listing=listing, quantity=20)
        request = CollectionRequest.objects.get(listing=listing)
        self.post(self.restaurant, 'approve', listing=listing, request_id=request.pk, approved_quantity=20)
        self.post(self.restaurant, 'edit', listing=listing, version=1,
                  **{**self.values, 'quantity': 25})
        listing.refresh_from_db()
        self.assertEqual(stock_snapshot(listing)['reserved'], 20)
        self.assertEqual(stock_snapshot(listing)['available'], 5)
        edit = next(action for action in self.records(self.restaurant)[0]['actions']
                    if action['action'] == 'edit')
        self.assertEqual({f['name'] for f in edit['fields'] if f['kind'] != 'hidden'}, {'quantity'})
        self.assertEqual(next(f['value'] for f in edit['fields'] if f['name'] == 'version'), '2')
        self.post(self.restaurant, 'edit', expected=400, listing=listing, version=2,
                  **{**self.values, 'quantity': 19})
        self.post(self.restaurant, 'edit', expected=400, listing=listing, version=2,
                  **{**self.values, 'pickup_address': 'Different pickup'})
        self.post(self.restaurant, 'edit', expected=400, listing=listing, version=1, **self.values)
        self.post(self.other, 'edit', expected=404, listing=listing, version=2, **self.values)
        self.post(self.restaurant, 'cancel', expected=400, listing=listing, version=2, reason='Withdraw')
        self.post(self.restaurant, 'cancel_request', listing=listing, request_id=request.pk, reason='Resolved')
        self.post(self.restaurant, 'cancel', listing=listing, version=2, reason='No longer available')
        self.post(self.restaurant, 'cancel', listing=listing, version=2, reason='No longer available')
        listing.refresh_from_db()
        request.refresh_from_db()
        self.assertEqual(listing.status, 'cancelled')
        self.assertEqual(request.status, 'cancelled')
        self.assertEqual(stock_snapshot(listing)['available'], 0)
        self.assertEqual(self.records(self.restaurant)[0]['details']['Status'], 'withdrawn')
        self.assertEqual(self.records(self.manager), [])
        self.assertEqual(WorkflowAudit.objects.filter(action='food.cancel').count(), 1)
        self.assertEqual(Notice.objects.filter(recipient=self.manager, text__contains='listing withdrawn').count(), 1)

    def test_withdrawal_preserves_collected_lot(self):
        listing = self.publish()
        self.post(self.manager, 'request', listing=listing, quantity=20)
        request = CollectionRequest.objects.get(listing=listing)
        self.post(self.restaurant, 'approve', listing=listing, request_id=request.pk)
        self.post(self.manager, 'collect', listing=listing, request_id=request.pk)
        self.post(self.restaurant, 'cancel', listing=listing, version=1, reason='Remaining food unavailable')
        listing.refresh_from_db()
        request.refresh_from_db()
        self.assertEqual(listing.status, 'collected')
        self.assertEqual(request.collection_lot.quantity, 20)
        self.assertEqual(stock_snapshot(listing)['available'], 0)
        self.assertEqual(self.records(self.manager)[0]['details']['Status'], 'withdrawn')
