"""CAR-193 / S3-09: API-level acceptance and authorization regression."""
from datetime import timedelta

from django.utils import timezone
from django.test import override_settings

from . import test_restaurant_listings
from services.food_service.apps.live_workflows.models import FoodStockEvent
from services.food_service.apps.live_workflows.stock import stock_snapshot
from services.notification_service.apps.live_workflows.models import Notice


@override_settings(CAREGRID_SHARED_CORE=False, CAREGRID_INTEGRATED_ADMIN=True)
class RequestDecisionTests(test_restaurant_listings.RestaurantListingTests):
    def pending(self, listing, qty=20):
        self.post(self.manager, 'request', listing=listing, quantity=qty,
                  proposed_pickup_at=(timezone.now()+timedelta(hours=1)).isoformat())
        return listing.collection_requests.latest('pk')

    def test_approve_once_and_visible_to_both(self):
        listing = self.publish()
        req = self.pending(listing)
        self.assertIn('Fixture NGO', self.records(self.restaurant)[0]['details'][f'Incoming NGO request #{req.pk}'])
        for _ in range(2):
            self.post(self.restaurant, 'approve', listing=listing, request_id=req.pk, approved_quantity=20)
        self.assertEqual(stock_snapshot(listing)['available'], 10)
        self.assertEqual(req.stock_events.filter(kind=FoodStockEvent.Kind.RESERVED).count(), 1)
        for actor in (self.restaurant, self.manager):
            self.assertIn('Approved', self.records(actor)[0]['details'][f'Incoming NGO request #{req.pk}'])
            self.assertEqual(Notice.objects.filter(recipient=actor, text__contains='collection approved').count(), 1)
        self.client.force_authenticate(self.manager)
        rows = self.client.get('/api/mobile/v1/workflows/notifications/').data['records']
        self.assertTrue(any(x.get('link', '').endswith(f'#offer-{listing.pk}') for x in rows))

    def test_decline_reason_and_unauthorized(self):
        listing = self.publish()
        req = self.pending(listing)
        self.post(self.other, 'reject', listing=listing, request_id=req.pk, reason='No', expected=404)
        self.post(self.restaurant, 'reject', listing=listing, request_id=req.pk, reason='', expected=400)
        for _ in range(2):
            self.post(self.restaurant, 'reject', listing=listing, request_id=req.pk, reason='Kitchen closed')
        req.refresh_from_db()
        self.assertEqual((req.status, req.close_reason), ('rejected', 'Kitchen closed'))
        self.assertEqual(stock_snapshot(listing)['available'], 30)
        self.assertFalse(req.stock_events.exists())
        self.assertEqual(Notice.objects.filter(recipient=self.manager, text__contains='Kitchen closed').count(), 1)

    def test_insufficient_and_expired(self):
        listing = self.publish()
        a = self.pending(listing, 20)
        self.post(self.manager, 'request', listing=listing, quantity=21)
        b = listing.collection_requests.latest('pk')
        self.post(self.restaurant, 'approve', listing=listing, request_id=a.pk)
        self.post(self.restaurant, 'approve', listing=listing, request_id=b.pk, expected=400)
        self.assertEqual(stock_snapshot(listing)['reserved'], 20)
        listing.expires_at = timezone.now()-timedelta(minutes=1)
        listing.save(update_fields=['expires_at'])
        self.post(self.restaurant, 'approve', listing=listing, request_id=b.pk, expected=400)
        b.refresh_from_db()
        self.assertEqual(b.status, 'requested')
