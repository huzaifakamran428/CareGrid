"""CAR-197 / S3-10: eligible invitation and one-time reservation."""
from datetime import timedelta
from uuid import uuid4

from django.utils import timezone
from django.test import TestCase, override_settings

from . import test_restaurant_listings
from services.food_service.apps.live_workflows.models import FoodServiceArea, FoodStockEvent
from services.food_service.apps.live_workflows.stock import stock_snapshot
from services.notification_service.apps.live_workflows.models import Notice


@override_settings(CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True)
class InvitationTests(TestCase):
    url = test_restaurant_listings.RestaurantListingTests.url
    restaurant_account = test_restaurant_listings.RestaurantListingTests.restaurant_account
    post = test_restaurant_listings.RestaurantListingTests.post
    publish = test_restaurant_listings.RestaurantListingTests.publish
    records = test_restaurant_listings.RestaurantListingTests.records
    def setUp(self):
        test_restaurant_listings.RestaurantListingTests.setUp(self)
        self.area = FoodServiceArea.objects.create(
            ngo=self.ngo, name='Service area', center_latitude=31.5,
            center_longitude=74.3, radius_km=5, created_by=self.manager)
        self.invite_values = {
            'ngo_id': str(self.ngo.pk), 'quantity': 10,
            'proposed_pickup_at': (timezone.now()+timedelta(hours=1)).isoformat(),
        }

    def test_invite_retry_and_acceptance(self):
        listing = self.publish()
        actions = self.records(self.restaurant)[0]['actions']
        self.assertTrue(any(x['action'] == 'invite' for x in actions))
        for _ in range(2):
            self.post(self.restaurant, 'invite', listing=listing, **self.invite_values)
        invite = listing.collection_requests.get(direction='invitation')
        self.assertEqual(invite.status, 'requested')
        self.assertEqual(stock_snapshot(listing)['available'], 30)
        self.assertEqual(Notice.objects.filter(recipient=self.manager, text__contains=f'Invitation #{invite.pk}').count(), 1)
        self.post(self.restaurant, 'approve', listing=listing, request_id=invite.pk, expected=400)
        for _ in range(2):
            self.post(self.manager, 'accept_invitation', listing=listing, request_id=invite.pk)
        self.assertEqual(stock_snapshot(listing)['available'], 20)
        self.assertEqual(invite.stock_events.filter(kind=FoodStockEvent.Kind.RESERVED).count(), 1)
        self.assertIn('Approved', self.records(self.restaurant)[0]['details'][f'Outgoing restaurant invitation #{invite.pk}'])

    def test_noneligible_expired_and_declined(self):
        listing = self.publish()
        self.post(self.restaurant, 'invite', listing=listing, **{**self.invite_values, 'ngo_id': str(uuid4())}, expected=400)
        self.post(self.other, 'invite', listing=listing, **self.invite_values, expected=404)
        self.area.active = False
        self.area.save()
        self.post(self.restaurant, 'invite', listing=listing, **self.invite_values, expected=400)
        self.area.active = True
        self.area.save()
        self.post(self.restaurant, 'invite', listing=listing, **self.invite_values)
        invite = listing.collection_requests.get(direction='invitation')
        self.post(self.manager, 'decline_invitation', listing=listing, request_id=invite.pk, reason='No vehicle')
        self.assertEqual(stock_snapshot(listing)['available'], 30)
        self.post(self.restaurant, 'invite', listing=listing, **self.invite_values, expected=400)
        expired = self.publish()
        expired.expires_at = timezone.now()-timedelta(seconds=1)
        expired.save(update_fields=['expires_at'])
        self.post(self.restaurant, 'invite', listing=expired, **self.invite_values, expected=400)
        self.assertFalse(expired.collection_requests.exists())
