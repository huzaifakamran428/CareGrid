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

    def test_alert_timing_scope_and_fallback(self):
        from time import perf_counter
        from unittest.mock import patch
        import httpx
        from services.food_service.apps.live_workflows.models import FoodServiceArea
        from services.notification_service.apps.live_workflows import delivery

        area = FoodServiceArea.objects.create(ngo=self.ngo, name="Local", center_latitude=31.5,
            center_longitude=74.3, radius_km=5, created_by=self.manager)
        self.values["pickup_latitude"] = "33"
        self.publish()
        self.assertFalse(Notice.objects.exists())
        self.values["pickup_latitude"] = "31.5"
        start = perf_counter()
        item = self.publish()
        notice = Notice.objects.get(recipient=self.manager, listing=item)
        elapsed = perf_counter() - start
        self.assertLess(elapsed, 30)
        for value in ("kitchen", "Bread rolls", "30 portions", "PKT"):
            self.assertIn(value, notice.text)
        self.assertTrue(notice.link.endswith(f"#offer-{item.pk}"))
        delivery.enqueue(item)
        with patch.dict("os.environ", CAREGRID_PUSH_URL="https://gateway.invalid", CAREGRID_PUSH_TOKEN="fixture"), \
                patch.object(httpx, "post", side_effect=[httpx.ReadTimeout("timeout"),
                    httpx.Response(202, request=httpx.Request("POST", "https://gateway.invalid"))]) as post:
            with self.assertLogs(delivery.logger, level="WARNING"):
                self.assertTrue(delivery.deliver_one())
            notice.refresh_from_db()
            self.assertEqual(notice.push_attempts, 1)
            self.assertFalse(delivery.deliver_one())
            Notice.objects.update(push_due=timezone.now())
            self.assertTrue(delivery.deliver_one())
            self.assertFalse(delivery.deliver_one())
            self.assertEqual(post.call_args_list[0].kwargs["headers"]["Idempotency-Key"],
                             post.call_args_list[1].kwargs["headers"]["Idempotency-Key"])
        self.assertEqual(Notice.objects.count(), 1)
        notice.refresh_from_db()
        self.assertIsNotNone(notice.pushed_at)
        print(f"Inbox visible in test transaction {elapsed:.4f}s. Mock timeout, retry accepted, one notice.")
        area.active = False
        area.save()
        self.publish()
        self.assertEqual(Notice.objects.count(), 1)

    def test_deadline_history_and_missed_retry(self):
        from mobile_api.eligibility import LOCAL
        from unittest.mock import patch
        deadline = (timezone.now()+timedelta(hours=2)).astimezone(LOCAL).replace(microsecond=0)
        self.values["expires_at"] = deadline.replace(tzinfo=None).isoformat()
        self.post(self.restaurant, "create", expected=400, request_key=str(uuid4()),
                  pickup_from=self.values["expires_at"], **self.values)
        obj = self.publish()
        self.assertEqual(obj.expires_at, deadline)
        for qty in [3, 5]:
            self.post(self.manager, "request", listing=obj, quantity=qty)
        first, second = obj.collection_requests.order_by("pk")
        self.post(self.restaurant, "approve", listing=obj, request_id=first.pk, approved_quantity=3)
        with patch.object(timezone, "now", return_value=deadline):
            self.post(self.restaurant, "approve", listing=obj, request_id=second.pk, expected=400)
            self.post(self.manager, "collect", listing=obj, request_id=first.pk, expected=400)
            self.post(self.manager, "request", listing=obj, quantity=1, expected=400)
            row = self.records(self.restaurant)[0]
            self.assertEqual(row["details"]["Missed pickups awaiting closure"], "1")
            self.assertEqual(row["details"]["Status"], "expired")
            before = Notice.objects.count()
            for _ in range(2):
                self.post(self.manager, "missed", listing=obj, request_id=first.pk, reason="No arrival")
            first.refresh_from_db()
            self.assertEqual((first.closed_at, first.closed_by, first.close_reason), (deadline, self.manager, "No arrival"))
            self.assertEqual(first.stock_events.filter(kind="released").count(), 1)
            self.assertEqual(Notice.objects.count(), before + 2)
            self.assertEqual(stock_snapshot(obj)["available"], 0)

    def test_cancel_preserves_previous_collection(self):
        listing = self.publish()
        for qty in (6, 9):
            self.post(self.manager, "request", listing=listing, quantity=qty)
            booking = listing.collection_requests.get(requested_quantity=qty)
            self.post(self.restaurant, "approve", listing=listing, request_id=booking.pk)
            if qty == 6:
                self.post(self.manager, "collect", listing=listing, request_id=booking.pk,
                          collected_quantity=4, reason="Two damaged")
        before = Notice.objects.count()
        for _ in range(2):
            self.post(self.manager, "cancel_request", listing=listing, request_id=booking.pk,
                      reason="Transport unavailable")
        booking.refresh_from_db()
        self.assertEqual(booking.closed_by, self.manager)
        self.assertIsNotNone(booking.closed_at)
        self.assertEqual(booking.close_reason, "Transport unavailable")
        self.assertEqual(booking.stock_events.get(kind="released").quantity, 9)
        self.assertEqual(Notice.objects.count(), before + 2)
        totals = stock_snapshot(listing)
        self.assertEqual((totals["collected"], totals["available"]), (4, 26))
        self.client.force_authenticate(self.restaurant)
        self.assertEqual(self.client.get("/api/mobile/v1/workflows/aid/", {"person": 1}).status_code, 403)

    def test_suspend_resume_preserves_confirmed_pickups_and_version(self):
        from services.food_service.apps.live_workflows.models import FoodServiceArea

        FoodServiceArea.objects.create(ngo=self.ngo, name="Local", center_latitude=31.5,
            center_longitude=74.3, radius_km=5, created_by=self.manager)
        listing = self.publish()
        self.post(self.manager, 'request', listing=listing, quantity=8)
        approved = listing.collection_requests.get()
        self.post(self.restaurant, 'approve', listing=listing, request_id=approved.pk)
        key = str(uuid4())
        self.post(self.manager, 'request', listing=listing, quantity=4, request_key=key)
        pending = listing.collection_requests.get(request_key=key)

        self.post(self.other, 'suspend', listing=listing, version=1, reason='Closed', expected=404)
        self.post(self.manager, 'suspend', listing=listing, version=1, reason='Closed', expected=403)
        self.post(self.restaurant, 'suspend', listing=listing, version=1, reason='', expected=400)
        self.post(self.restaurant, 'suspend', listing=listing, version=1, reason='Kitchen temporarily closed')
        listing.refresh_from_db()
        self.assertEqual((listing.version, listing.suspension_reason), (2, 'Kitchen temporarily closed'))
        self.assertEqual((stock_snapshot(listing)['reserved'], stock_snapshot(listing)['available']), (8, 0))
        row = self.records(self.restaurant)[0]
        self.assertEqual(row['details']['Status'], 'suspended')
        self.assertIn('resume', {a['action'] for a in row['actions']})
        self.assertNotIn('suspend', {a['action'] for a in row['actions']})
        self.assertNotIn('approve', {a['action'] for a in row['actions']})
        self.assertNotIn('request', {a['action'] for a in self.records(self.manager)[0]['actions']})

        # Stale retries and cross-role actions cannot change the state.
        self.post(self.restaurant, 'suspend', listing=listing, version=1, reason='Retry', expected=400)
        self.post(self.other, 'resume', listing=listing, version=2, expected=404)
        self.post(self.manager, 'resume', listing=listing, version=2, expected=403)
        self.post(self.restaurant, 'resume', listing=listing, version=1, expected=400)
        self.post(self.manager, 'request', listing=listing, quantity=1, expected=400)
        self.post(self.restaurant, 'approve', listing=listing, request_id=pending.pk, expected=400)
        self.post(self.restaurant, 'invite', listing=listing, ngo_id=self.ngo.pk, quantity=1,
                  proposed_pickup_at=(timezone.now()+timedelta(minutes=30)).isoformat(), expected=400)

        # An exact request retry returns the original request rather than adding stock.
        self.post(self.manager, 'request', listing=listing, quantity=4, request_key=key)
        self.assertEqual(listing.collection_requests.count(), 2)
        # Existing commitments can still be completed, but released stock stays paused.
        self.post(self.manager, 'collect', listing=listing, request_id=approved.pk)
        listing.refresh_from_db()
        approved.refresh_from_db()
        self.assertEqual(approved.collection_lot.quantity, 8)
        self.assertEqual(stock_snapshot(listing)['available'], 0)
        self.assertEqual(self.records(self.restaurant)[0]['details']['Status'], 'suspended')
        self.post(self.restaurant, 'resume', listing=listing, version=2)
        listing.refresh_from_db()
        self.assertEqual((listing.version, listing.suspension_reason), (3, ''))
        self.assertEqual(stock_snapshot(listing)['available'], 22)
        self.post(self.restaurant, 'approve', listing=listing, request_id=pending.pk)
        self.assertEqual(stock_snapshot(listing)['reserved'], 4)
        for action in ('suspend', 'resume'):
            self.assertEqual(WorkflowAudit.objects.filter(action='food.'+action).count(), 1)
        self.assertEqual(Notice.objects.filter(recipient=self.manager, text__contains='listing suspended').count(), 1)

    def test_suspended_invitation_and_expiry_are_enforced(self):
        from services.food_service.apps.live_workflows.models import FoodServiceArea
        from unittest.mock import patch

        FoodServiceArea.objects.create(ngo=self.ngo, name="Local", center_latitude=31.5,
            center_longitude=74.3, radius_km=5, created_by=self.manager)
        listing = self.publish()
        self.post(self.restaurant, 'invite', listing=listing, ngo_id=self.ngo.pk, quantity=5,
                  proposed_pickup_at=(timezone.now()+timedelta(minutes=30)).isoformat())
        invitation = listing.collection_requests.get()
        self.post(self.restaurant, 'suspend', listing=listing, version=1, reason='Temporarily paused')
        self.post(self.manager, 'accept_invitation', listing=listing, request_id=invitation.pk, expected=400)
        self.post(self.manager, 'decline_invitation', listing=listing, request_id=invitation.pk, reason='Unavailable')
        listing.refresh_from_db()
        self.assertEqual(stock_snapshot(listing)['available'], 0)
        with patch.object(timezone, 'now', return_value=listing.expires_at):
            self.post(self.restaurant, 'resume', listing=listing, version=2, expected=400)
            row = self.records(self.restaurant)[0]
            self.assertEqual(row['details']['Status'], 'expired')
            self.assertNotIn('resume', {a['action'] for a in row['actions']})

    def test_withdraw_suspended_offer_without_bookings(self):
        listing = self.publish()
        self.post(self.restaurant, 'suspend', listing=listing, version=1, reason='Paused')
        self.post(self.restaurant, 'cancel', listing=listing, version=2, reason='No food left')
        listing.refresh_from_db()
        self.assertEqual(listing.suspension_reason, '')
        self.assertEqual(self.records(self.restaurant)[0]['details']['Status'], 'withdrawn')
        self.post(self.restaurant, 'resume', listing=listing, version=3, expected=400)
