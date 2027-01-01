# S3-01 (CAR-188) and S3-04 (CAR-192): restaurant listing lifecycle

Both stories extend the existing authenticated food workflow used by the live mobile services screen and same-origin portal.

## Publish

- POST `/api/mobile/v1/workflows/food/` with `action=create`, a fresh UUID `request_key`, food name (`title`), type, description, integer portions, unit, pickup address, optional paired latitude/longitude, optional pickup start and future deadline.
- Only an approved restaurant at an active NGO can publish. Date/time values are ISO 8601; Flutter converts a local selection to UTC.
- A successful response contains `ok` and `record_id`. Keep the same UUID and original values on retry. A duplicate returns the original ID without another audit record; a changed payload with the same key is rejected. The immutable digest remains valid even after later edits. Open a new form only for a genuinely new offer.
- Database constraint and restaurant row lock protect concurrent retries in PostgreSQL. A nullable key permits existing stored historical data to migrate without rewriting it. Older app builds must be rebuilt to send the new key and fields.

## Correct or withdraw

- Update requests supply `action=edit`, listing ID, current version and listing fields; the UI prepopulates details and carries the version.
- Quantity cannot be reduced below reserved plus already collected portions. While a pending or approved request or collection depends on the details, only quantity may change; pickup details and collection-lot meaning are retained.
- Stale versions and foreign restaurant access are rejected. Resolve pending and approved bookings before withdrawal. Withdrawal requires a reason, preserves audit and bookings, removes uncollected offer stock from discovery and creates an in-app notice for affected requesters/NGO administrators.
- A listing with collected portions retains its collected lots for redistribution, while withdrawal prevents any new reservation. A cancelled listing without collected portions is excluded from the NGO view and remains in the owner history.
- Nearby NGO maps, external push notifications and cross-NGO invitations are separate Sprint 3 stories; these changes do not claim to implement them.

## Run and verify

From the existing repository after pulling main, activate its virtual environment and use the existing environment settings. Apply the additive migration from `backend/services/mobile_service` with `python manage.py migrate`.

```sh
CAREGRID_LOCAL_DEV=1 CAREGRID_SQLITE=1 CAREGRID_INTEGRATED_ADMIN=1 CAREGRID_PORTAL_POSTGRES=0 CAREGRID_CONSOLE_EMAIL=1 python manage.py test mobile_api.test_restaurant_listings mobile_api.test_workflows mobile_api.test_aid mobile_api.test_ngo_browser --exclude-tag postgresql
```

Use disposable test data. Flutter device testing and PostgreSQL concurrent-submission execution are additional validation steps; the SQLite suite checks persisted records, API responses, notice/audit counts and authorization, not database lock contention on PostgreSQL.

## Verification (01 January 2027)

- Django system check passed; `makemigrations --check --dry-run` reported no changes.
- Five new `RestaurantListingTests` passed on disposable SQLite.
- Full mobile suite (`python manage.py test mobile_api --exclude-tag postgresql`): 144 tests, 139 passed, five skipped, zero failures.
- `node --check frontend/web/django_portal/static/js/live_workflows.js` passed.
- No Flutter SDK or PostgreSQL service was available for independent device/concurrency execution in the local validation environment.
