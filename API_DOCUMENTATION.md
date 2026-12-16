# Shared local workflow API

Base URL: `http://127.0.0.1:8001/api/mobile/v1/`.

Existing login, verification, logout, profile, Digital ID, registration,
complaint endpoints remain in mobile_api/urls.py. Bearer tokens are issued
after mobile login and verification; browser portal uses Django sessions
and CSRF. New endpoints:
- GET `workflows/` lists authorized module IDs and role.
- GET `workflows/{module}/` returns title, description, forms, records.
- POST `workflows/{module}/` accepts JSON or multipart (for file fields),
  with action, optional record_id, and action-specific fields.
- GET `workflows/{module}/{integer-id}/download/` returns private report or
  prescription attachment after server-side authorization.

Modules: participants, food, lab, pharmacy, donations, feedback, assistant,
notifications, complaints, oversight, licenses, audit. The server returns allowed forms
and actions based on role/state. Each form has action, label, fields
(name, label, kind, required, options). Each record has id, title, details,
actions and download flag. Errors use HTTP 400/401/403/404 as appropriate.
The API validates tenant/roles and actions independently of the client.
Files have a 5 MB limit and basic signatures for PDF/JPEG/PNG. No automatic
verification of authenticity and no malware scanning; local fictional files only.
For browser POST, include a CSRF token; credentials are same-origin.

### Sponsor registration

Public web sign-up and multipart POST `auth/signup/` with role `sponsor`
return an approved registration after validating the selected NGO and identity file.
The mobile response includes `reference` and `status`. Sign-in still requires OTP.
For POST `workflows/participants/` with action `register_sponsor` and for
the NGO dashboard, the session determines the NGO and submitter. An assigned
NGO Admin registers directly. An owner creates a pending request. Only the
assigned NGO Admin may approve or reject it. Existing pending applications
keep their status. Other roles retain their existing review rules.

New persistent models and migrations are under the corresponding existing
backend/services folders. All added workflow apps are installed into the
consolidated mobile Django service and use its default PostgreSQL database.
Separate canonical services' contracts are not replaced or silently mirrored.
