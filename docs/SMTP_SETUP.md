# Send CareGrid verification codes to real email inboxes

CareGrid's integrated web portal and Flutter mobile API share the same Django
mail configuration. After an eligible user enters valid login credentials,
the backend sends a personalized, branded plain-text and HTML message to the **registered
account email**, never to a different address supplied in the request.
The six-digit code is valid for five minutes, single-use, and is not returned
in the HTTP response. The greeting uses the account's stored full name (or a
neutral greeting when no name is available), with an embedded CareGrid logo.
Login eligibility and the existing System Admin
(superuser) password-only sign-in are unchanged.

## 1. Configure a dedicated sender mailbox

For example, use a Gmail account that your team controls. With Gmail, enable
2-Step Verification, then create an app password if your account supports it:
https://myaccount.google.com/apppasswords. Use the app password (not your normal
Google password). If app passwords are unavailable, use another SMTP provider
or your organization's approved SMTP relay. Use a sender verified with that
provider. Do not share credentials or commit them to the repository.

On your local computer, open the existing `backend/.env` file and add or
replace the following values. Do not overwrite your database configuration
or Django secret key. If the file is new, use `backend/.env.example` as a
reference. Replace every example value privately.

```dotenv
CAREGRID_CONSOLE_EMAIL=0
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-sender@gmail.com
EMAIL_HOST_PASSWORD=your-app-password-without-spaces
EMAIL_USE_TLS=1
EMAIL_USE_SSL=0
DEFAULT_FROM_EMAIL="CareGrid <your-sender@gmail.com>"
```

For a provider using implicit TLS (usually port 465), set
`EMAIL_USE_TLS=0` and `EMAIL_USE_SSL=1` instead. Do not enable both.
Use the provider's recommended host and port. Keep encryption enabled.
The display name is CareGrid; the address must be permitted by the SMTP
provider. If DEFAULT_FROM_EMAIL is omitted, it defaults to the SMTP username.

In local development Django reads `backend/.env` only when
`CAREGRID_LOCAL_DEV=1` is already set in the process environment. Existing
shell variables take precedence over the file. In the terminal running
Django, override any old console-mail setting:

macOS/Linux:

```sh
export CAREGRID_LOCAL_DEV=1
export CAREGRID_CONSOLE_EMAIL=0
```

Windows PowerShell:

```powershell
$env:CAREGRID_LOCAL_DEV="1"
$env:CAREGRID_CONSOLE_EMAIL="0"
```

If shell EMAIL_* variables are stale, unset them or update them securely.
Keep your existing database settings. In a deployed environment inject the
same variables privately using the hosting platform's secret/environment
settings. Never put credentials into Flutter, browser code, GitHub source
files or public logs.

## 2. Check SMTP before logging in

Activate your existing virtual environment with CareGrid's dependencies and
run from `backend/services/mobile_service`:

```sh
python manage.py check
python manage.py test_smtp your-recipient@example.com --name "Huzaifa"
```

Use a mailbox you control instead of the example address. This diagnostic
sends a clearly labelled preview of the actual branded email, using the name
you supply and a sample code that cannot sign in. It does not modify the
database or create a login challenge. Omit `--name` for a neutral greeting. SMTP acceptance is not a guarantee of inbox placement: check the
inbox and spam folder. If authentication fails, verify the app password, sender,
TLS settings and whether your network permits outbound SMTP.

## 3. Restart and verify both interfaces

Restart Django with your usual command and port. Register or use an eligible
test account with an email address you control. Enter the email and password,
check the inbox and enter the received six-digit code in CareGrid. The same
server delivers emails for both Flutter and web users. The existing signup,
role approval, membership and OTP protections remain in place.

If no message arrives, check the SMTP test first. A delivery error prevents
login from advancing to the OTP step; wait at least one minute before retrying.
The fictional fixture accounts ending in `.test` cannot receive public email.
For those accounts only, use `CAREGRID_CONSOLE_EMAIL=1` in local development
and restart Django to print codes in the terminal instead.

No database migration is needed for this SMTP change.
