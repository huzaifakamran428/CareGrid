# CareGrid — consolidated local development build

The integrated Django server hosts the actual web portal and JSON APIs; Flutter
uses those same APIs. Both use PostgreSQL `caregrid_mobile_db`. Domain code for
the new workflows lives in its existing service folders, not in the frontend.

**Important architecture choice:** this is the local PostgreSQL portal mode
that was already present in the previous archive, now extended with live
workflows. The separate authoritative core/auth/admin services remain in the
repository and are NOT synchronized with this portal. The canonical
`caregrid_core_db` is not written to or migrated by the instructions below.
Do not use these instructions with real people, medical records or money.
See IMPLEMENTATION_STATUS.md for the exact coverage and outstanding work.

## 1. One-time setup (Windows, VS Code PowerShell)

Use a current checkout. Back up
`caregrid_mobile_db` in pgAdmin before continuing. Existing PostgreSQL
databases and users do not need to be recreated. Stop the old Django server.

Open the **CareGrid** repository root in VS Code, then:

```powershell
cd backend/services/mobile_service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Configure the SAME terminal. Replace the database username if you previously
used another DB owner. PostgreSQL password is the password of that role
(not your pgAdmin unlock password). Prefer a dedicated local app role owning
the mobile schema; postgres is only convenient for an isolated FYP setup.

```powershell
$env:CAREGRID_LOCAL_DEV="1"
$env:CAREGRID_PORTAL_POSTGRES="1"
$env:CAREGRID_SQLITE="0"
$env:CAREGRID_INTEGRATED_ADMIN="1"
$env:CAREGRID_LOCAL_CORS="1"
$env:CAREGRID_CONSOLE_EMAIL="1"
$env:DB_HOST="localhost"
$env:DB_PORT="5432"
$env:DB_USER="postgres"
$env:DB_PASSWORD=[System.Net.NetworkCredential]::new("",(Read-Host "PostgreSQL role password" -AsSecureString)).Password
$env:DB_MOBILE_NAME="caregrid_mobile_db"
$env:DB_CORE_NAME="caregrid_core_db"
$env:DJANGO_SECRET_KEY=(python -c "import secrets; print(secrets.token_urlsafe(64))")
```

The reader role password is not needed in portal mode. This mode must not
point at your core database. Keep your Django secret key for later restarts;
changing it can invalidate sessions. Do not publish secret keys or passwords.
PowerShell environment variables last only as long as that terminal.

```powershell
python manage.py check
python manage.py shell -c "from django.db import connection; connection.ensure_connection(); print(connection.vendor, connection.settings_dict['NAME'])"
python manage.py migrate --database default
```

Expected connection: `postgresql caregrid_mobile_db`. If you see SQLite or
core DB, stop and correct the settings. Do not use `check_core_connection`
for this mode. Do not run `flush`, core migration or reimport older fixture data.

### Real verification email (optional)

The console setting above is for fictional test accounts. To receive sign-in
codes in a real inbox on web and Flutter, follow [SMTP setup](docs/SMTP_SETUP.md)
and set `CAREGRID_CONSOLE_EMAIL=0` before restarting Django.

## 2. Test accounts (once)

```powershell
python manage.py seed_live_workflows --confirm-local-fictional
```

Choose a strong fictional account password at the concealed prompt and confirm.
This command generates the following approved accounts at one fictional NGO,
including an active beneficiary Digital ID. It refuses to silently overwrite
existing fixture accounts.

| Role | Email |
|---|---|
| NGO owner (provider applications and oversight) | ngo@fullstack.caregrid.test |
| NGO administrator | ngo-admin@fullstack.caregrid.test |
| Beneficiary | beneficiary@fullstack.caregrid.test |
| Restaurant | restaurant@fullstack.caregrid.test |
| Sponsor | sponsor@fullstack.caregrid.test |
| Pharmacy | pharmacy@fullstack.caregrid.test |
| Laboratory | lab@fullstack.caregrid.test |
| Membership administrator | membership@fullstack.caregrid.test |

Use your existing Django superuser for System Admin. If none exists, run
`python manage.py createsuperuser` (choose your own credentials).

**Old test data:** a previous core-linked mobile account is not automatically
a local portal account. Existing records are retained but the new local test
tenant is separate. If you explicitly wish to reuse an already verified,
fictional core-linked account named beneficiary@caregrid.test, use this
alternative **instead of** the seed command above, before creating fixtures:

```powershell
python manage.py seed_live_workflows --confirm-local-fictional --reuse-fictional-core-login beneficiary@caregrid.test
```

Only use this alternative for a fictional account you own. It adds a separate
local portal identity, retaining the original password and complaint history;
it does not edit or synchronize the core beneficiary or its Digital ID.

## 3. Run both apps at the same time

Terminal 1 (keep the Django terminal open):

```powershell
python manage.py runserver 127.0.0.1:8001
```

**Actual web portal:** open http://127.0.0.1:8001/ in Chrome. Do not start the
standalone legacy/demo web server for this testing. Sign in with a role from
the table. Complete email OTP using the code printed in Terminal 1; the
local admin superuser uses its established password sign-in. If SMTP is
configured, check the registered test mailbox instead of the terminal. Open the
Live service workspace for pharmacy and laboratory tasks. NGO members stay
on the NGO dashboard. Open **Service providers** → **Add service provider**,
choose Restaurant, Pharmacy or Laboratory, then submit the requested fictional
documents. Only the assigned NGO Admin can review the pending application in
**Registration requests**. Open **Sponsors → Add sponsor** as the NGO owner to request approval. The
assigned NGO Admin can review the request under **Registration requests**.
An NGO Admin adding a sponsor directly, or a sponsor registering through the
public web or mobile form, completes registration immediately. Sign-in still
requires email verification.

**Sponsors** has Registered, Pending and Rejected tabs. Earlier pending
requests still need review. Names in **Internal sponsor notes** are notes
only. Use **Add sponsor** with the required details to register an account.
Make sure you are viewing the NGO selected during sign-up in the same
portal database. System Admin lands on the live oversight workspace;
Django administration is linked separately.

Terminal 2 (new terminal opened at the CareGrid root):

```powershell
cd frontend/mobile_app
flutter pub get
flutter run -d chrome --dart-define=CAREGRID_API_URL=http://127.0.0.1:8001/api/mobile/v1 --dart-define=CAREGRID_ALLOW_LOCAL_HTTP=true
```

Beneficiaries see **Home**, **Labs**, **Bookings**, **Support** and **Profile**.
Open the Digital ID pass from Home or Profile. The bell opens notifications.
Home also shows document and decision details, prescriptions, lab reports,
feedback and platform help. **Open live services** still lists all permitted
workflows for beneficiaries, restaurants and sponsors.

### Check a live beneficiary account

1. On upgrades, back up the portal database, keep the same database settings
   and run `python manage.py migrate` in the mobile service. Restart both apps.
   For a local SQLite checkout the file is `mobile.sqlite3`. Keep it private.
2. Sign in as a Django superuser at `/django-admin/`. Open the beneficiary
   record and set the monthly PKR limit and the lab and medicine percentages.
   All three default to zero. This setup applies to the integrated portal.
3. On the web, an approved lab in the same NGO publishes future test slots.
   Search a lab or category in Flutter and confirm a booking. Open Bookings
   to reschedule, cancel or download a report once the lab completes the test.
   Ask the approved pharmacy to review uploaded prescriptions on the web.
4. The monthly allowance covers both labs and medicines. A booking reserves
   support when requested. A pharmacy quote reserves support at review.
   Cancellation or rejection releases the corresponding reservation. Completed
   and dispensed services count in the month the support was reserved.
   The displayed amounts do not trigger money transfers.
5. Optional local OCR uses Tesseract for images and Poppler for the first
   page of PDFs (`brew install tesseract poppler` on macOS). Upload and manual
   review work without OCR. Always check scans against the original.
   Use fictional files. Chat searches a local set of platform help topics.

No emulator necessary. For multiple web accounts use separate browser profiles
or private windows; tabs in the same profile share a session. OTP resend
requires at least one minute. Sign out and sign in after switching portal modes.

See TESTING_GUIDE.md for ordered cross-role testing steps, API_DOCUMENTATION.md
for routes and authorization, and CHANGELOG.md for exact files.

### Upgrade eligibility and allocation

After backing up the integrated portal database, run `python manage.py migrate` from `backend/services/mobile_service` with the existing portal environment, then restart Django and Flutter. As an NGO administrator, open **Eligibility reviews**. Confirm a synthetic beneficiary under your test policy and ensure the Digital ID is active before requesting a subsidy or food. Old approved accounts do not receive a fabricated review. See [the demonstration](docs/ELIGIBILITY_AND_ALLOCATION.md).
