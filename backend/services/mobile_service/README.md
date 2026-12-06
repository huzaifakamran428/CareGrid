# CareGrid Sprint 2 mobile integration (SP2-07–09)

This is a **temporary standalone Django REST integration service**, not the final shared authentication/NGO database. On the branch used for this change the shared auth and beneficiary Python files were empty; this service avoids editing SP2-01–06 and SP2-10–12. Only use fictional beneficiary data until the team has integrated and reviewed the shared source of truth.


## Branch integration
The service code is on `feature/backend`, its migration package on `feature/database`, and the Flutter client on `feature/mobile`, per the CareGrid branching strategy. Combine all three in `develop` after review before running the complete setup below; the individual branches are intentionally partial. The temporary `feature/mobile-sprint2` branch is superseded.

## Local setup (macOS)
From this directory:
```sh
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
export CAREGRID_LOCAL_DEV=1 CAREGRID_SQLITE=1 CAREGRID_CONSOLE_EMAIL=1
export DJANGO_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(48))')"
python manage.py migrate
python manage.py provision_beneficiary demo@example.test --name "Demo Beneficiary" --ngo-reference NGO-DEMO --ngo-name "Demo NGO"
python manage.py createsuperuser
python manage.py runserver 127.0.0.1:8000
```
The provision command prompts for a password (no fixed password committed). Console email prints the one-time code to the developer terminal, not in API responses. In the local Django admin at /admin/, a superuser can issue a fictional digital ID by setting a unique ID, issue date and active status, and can block or reactivate it. No public beneficiary registration or write endpoint is provided. Do not expose this admin to real beneficiaries or NGO operators.

For PostgreSQL, create a dedicated development database and set POSTGRES_DB, POSTGRES_USER, POSTGRES_PASSWORD, POSTGRES_HOST and POSTGRES_PORT; unset CAREGRID_SQLITE. For actual email delivery unset CAREGRID_CONSOLE_EMAIL and configure EMAIL_HOST, EMAIL_PORT, EMAIL_HOST_USER, EMAIL_HOST_PASSWORD, EMAIL_USE_TLS and DEFAULT_FROM_EMAIL with a verified sender. Never commit credentials. For deployment, unset CAREGRID_LOCAL_DEV, set DJANGO_ALLOWED_HOSTS and configure trusted HTTPS, a shared production rate-limit cache, database backups, log redaction and a production WSGI server. This service has not been production security reviewed.

## Flutter
From frontend/mobile_app, after generating missing native runners if necessary:
```sh
flutter create --platforms=ios,android .
flutter pub get
flutter run --dart-define=CAREGRID_API_URL=http://127.0.0.1:8000/api/mobile/v1 --dart-define=CAREGRID_ALLOW_LOCAL_HTTP=true
```
Use 10.0.2.2 on Android emulator and your Mac LAN address on physical devices (bind Django to 0.0.0.0 and add the address to DJANGO_ALLOWED_HOSTS). Native debug networking may require local HTTP exceptions; configure debug builds only, or use HTTPS. Android release needs INTERNET permission. Set iOS keychain entitlements as required by flutter_secure_storage. No cleartext exceptions in production. Do not use web/GitHub Pages for this native secure-storage flow. The prior prototype remains available with `--dart-define=CAREGRID_DEMO=true` for synthetic demonstrations only; never enable that flag in a real deployment. Real mode uses the existing brand theme and card widget with separate API-backed Home / Digital ID / Profile tabs. Restaurant/sponsor and other beneficiary screens remain prototypes and are not offered in real mode this sprint.

## API contract
Base: /api/mobile/v1/. JSON; Authorization: Bearer <token> for protected routes.
- POST auth/login/ {email,password}: returns challenge_id and expires_in.
- POST auth/verify/ {challenge_id,code}: returns token, expires_in and role.
- POST auth/logout/ {}: revokes the bearer token.
- GET beneficiary/me/: profile, NGO reference, role and account status; self only.
- GET beneficiary/me/status/: current account status.
- GET beneficiary/me/digital-id/: name, CNIC, address, ID, status, issuance, expiry and update time.
- No ID supplied by the client; the beneficiary is determined by the authenticated session.

The service uses hashed Django passwords, one-use five-minute email codes with five attempts, throttles, SHA-256 hashed random bearer sessions with 12-hour expiry, secure storage on mobile, and backend authorization on each request. Logout clears local storage even offline, but server-side revocation requires connectivity. Polling every 15 seconds while foregrounded and refresh on resume/pull-to-refresh fetch current data; connection failure hides the last card rather than showing stale eligibility. Digital ID is a live display, not a signed or independently verifiable credential. No photo endpoint in this adapter yet.

## Team integration boundary
Anas and Umair own central account, tenant, profile and NGO Digital ID mutations. Replace this service's temporary Beneficiary/read adapter and session issuer with their authoritative models/services and tenant rules before merging for production. Ensure all blocked-account paths revoke sessions and NGO changes update the same record; no cross-database duplication of real beneficiary PII. The local superuser admin is a testing fixture, **not** integrated NGO portal synchronization.

## QA
```sh
python manage.py test mobile_api
python manage.py makemigrations --check --dry-run
# from frontend/mobile_app:
flutter analyze
flutter test
```
Test OTP, blocked/expired card, cross-account isolation, staff rejection, session logout, network loss, polling, restart, and simulator/physical device. Backend tests and mocked Flutter API tests are included; actual device and shared NGO portal tests are pending.
