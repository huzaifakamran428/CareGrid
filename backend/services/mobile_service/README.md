# CareGrid Sprint 2 mobile — shared-core integration

PostgreSQL mode now reads S2-03 core beneficiary, NGO and Digital ID records. Flutter API paths and UI are preserved. This is a development integration, not production certification. Central auth/registration API URL configurations are empty on the inspected database branch, so local OTP and an operator-verified UUID bridge are temporary. Shared mode deliberately disables legacy public signup, local approval and partner login until authoritative APIs exist.

## Setup

The database team owns core migrations. Do not run mobile migrations against the core database. Set CAREGRID_LOCAL_DEV=1 for development only; backend/.env is then loaded. Unset CAREGRID_SQLITE. Use the team's DB_HOST, DB_PORT, DB_USER, DB_PASSWORD, DB_MOBILE_NAME, DB_CORE_NAME, DJANGO_SECRET_KEY and DJANGO_ALLOWED_HOSTS. Add DB_CORE_READ_USER and DB_CORE_READ_PASSWORD for a dedicated role granted CONNECT, USAGE on public and SELECT on public.beneficiaries, public.ngos and public.digital_ids only. Ask the database owner to provision these grants; no writes or DDL. The connection also requests read-only transactions and a five-second statement timeout.

```sh
pip install -r requirements.txt
export CAREGRID_LOCAL_DEV=1
unset CAREGRID_SQLITE
python manage.py migrate --database=default
python manage.py makemigrations --check --dry-run
python manage.py runserver 127.0.0.1:8000
```

For fictional test accounts only: create a non-staff Django user with a password via a secure interactive prompt. An operator must independently verify account ownership and match the central beneficiaries.user_reference_id UUID (never infer identity from email or CNIC). Link the local user PK to that UUID:

```sh
python manage.py link_core_beneficiary LOCAL_USER_ID CORE_AUTH_UUID --verified-ownership
```

This development-only command is one-to-one and revokes old sessions when first linked. It never writes to core. Unlinked accounts are denied; legacy projections are not fallback data. Configure SMTP or use CAREGRID_CONSOLE_EMAIL=1 only for fictional local tests.

## Connectivity check and synthetic login

```sh
python manage.py check_core_connection
python manage.py check_core_connection --identity CORE_AUTH_UUID
python manage.py provision_core_login mobile-test@example.test CORE_AUTH_UUID --verified-ownership
```

Use a fictional existing core identity and console email only. The check verifies the actual database names, read-only connection and SELECT-only table privileges and executes the core schema query without displaying personal records. The provision command creates only a local test login and UUID link; no core rows are created. Existing verified local logins can use the link command above. Legacy beneficiary admin and provisioning commands are disabled in shared mode.

## QA

Test linked account OTP, authoritative profile/card status, card block/expiry, account blocking, session revocation, database outage, isolation and logout. Run these tests against a disposable database, never against real beneficiary records.

```sh
CAREGRID_LOCAL_DEV=1 CAREGRID_SQLITE=1 CAREGRID_CONSOLE_EMAIL=1 python manage.py test mobile_api -v 2
# Flutter
flutter analyze
flutter test
```

The shared-core API tests mock the core database boundary; run separate PostgreSQL and device integration tests before marking complete. Live card status refreshes every 15 seconds while the app is foregrounded. Central authentication, registration, partner accounts, secure photograph access and production security review remain pending. No real personal information should be submitted in this development build.

## Legacy SQLite demo (historical)

The following original instructions apply ONLY with CAREGRID_LOCAL_DEV=1 and CAREGRID_SQLITE=1, using fictional data. Prior PostgreSQL configuration below is superseded by the shared-core setup above.

# CareGrid Sprint 2 mobile integration (SP2-07–09)

This is a **temporary standalone Django REST integration service**, not the final shared authentication/NGO database. On the branch used for this change the shared auth and beneficiary Python files were empty; this service avoids editing SP2-01–06 and SP2-10–12. Only use fictional beneficiary data until the team has integrated and reviewed the shared source of truth.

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
The provision command prompts for a password (no fixed password committed). Console email prints the one-time code to the developer terminal, not in API responses. The existing CareGrid System Admin screen is now served at /admin/ (redirects to /login/ or /admin-portal/users/). Sign in with the actual Django superuser username or email and its password; public demo admin credentials are not accepted. Use Account & Role Control to suspend/reactivate mobile accounts and Beneficiary Registry to inspect or block/reactivate already-issued cards. To issue a fictional local test card, run python manage.py issue_test_digital_id demo@example.test --digital-id CG-TEST-001. The original separate Django admin is not required in integrated local mode. Public application submission is now available in integrated local mode; applicants are not authorized for mobile services until administrator approval. Do not expose this admin to real beneficiaries or NGO operators.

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
Anas and Umair own central account, tenant, profile and NGO Digital ID mutations. Replace this service's temporary Beneficiary/read adapter and session issuer with their authoritative models/services and tenant rules before merging for production. Ensure all blocked-account paths revoke sessions and NGO changes update the same record; no cross-database duplication of real beneficiary PII. The existing CareGrid System Admin UI now uses the same local mobile records. It is a local test adapter, **not** integrated NGO portal synchronization. The public GitHub Pages site remains static and cannot host the Django service.

## QA
```sh
python manage.py test mobile_api
python manage.py makemigrations --check --dry-run
# from frontend/mobile_app:
flutter analyze
flutter test
```
Test OTP, blocked/expired card, cross-account isolation, staff rejection, session logout, network loss, polling, restart, and simulator/physical device. Backend tests and mocked Flutter API tests are included; actual device and shared NGO portal tests are pending.

## Existing CareGrid Admin portal
After pulling this update, run `python manage.py migrate` again with the existing local environment and database. This creates the existing portal's demo membership tables. Restart the server and open http://127.0.0.1:8000/admin/. The same existing superuser works with the branded CareGrid login. Other admin sections remain synthetic previews. Mobile beneficiaries can be suspended/reactivated, and issued test cards blocked/reactivated. Account suspension revokes bearer sessions and unconsumed OTPs. Existing demo frontend credentials do not authorize this local integrated workspace. Set CAREGRID_INTEGRATED_ADMIN=0 to disable the integration and restore the generic Django admin route in local development. Never deploy the local demo workspace or its synthetic role fixtures publicly. Existing real NGO issuance and audit integration remain pending.


## Shared registration and approval (local development)

Use the unified web gateway at /login/ for all account types. Public applicants select beneficiary, restaurant, sponsor, NGO, pharmacy or lab. System Admin uses an existing Django superuser; Membership Admin can be provisioned with `python manage.py provision_membership_admin staff@example.test`. Staff accounts cannot be self-created. Non-admin web applicants verify an email OTP and see their own application status, including pending or rejected; the System Admin uses the established local superuser login.

The mobile Sign Up tab sends multipart files to POST /api/mobile/v1/auth/signup/. It supports the three mobile roles. The web gateway supports all six public applicant roles. Required role-specific documents are enforced server-side; only PDF/JPEG/PNG with supported headers, max 5 MB per file. Original file names are discarded; bytes are stored in the private database, not public media URLs. Reviewers can download files from /applications/ only when authenticated as a System Admin. Approval records reviewer and date; rejection requires a reason. Beneficiary approval creates the mobile record and requires an NGO assignment, without issuing a Digital ID. Approved restaurant and sponsor accounts use real OTP login and a live profile/status view, not the unrelated service demos. Other approved web roles see account status until their backend modules are integrated.

Before public deployment: replace the temporary database/NGO assignment with team-owned shared models and verified NGO FK, add email verification at application intake before review, malware scanning and deep file validation, encryption at rest, retention/deletion rules, production rate limiting/body limits, staff MFA and security review. Do not submit real CNICs, health or financial data to this local prototype. No public deployment is enabled by these changes.

Run `python manage.py migrate`, then `python manage.py test mobile_api -v 2` and `flutter test`.
