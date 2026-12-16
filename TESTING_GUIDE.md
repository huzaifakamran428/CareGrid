# Integrated functionality — local acceptance testing

Start both apps following START_HERE.md. Use fictional records only. Verify
each action in the relevant web and mobile account after refreshing, then
restart Django and sign in again to ensure database persistence. Separate
browser profiles are necessary for simultaneous web roles.

| Test | Steps and expected result |
|---|---|
| Auth | Correct email/password + console OTP logs in. Wrong password/OTP, protected anonymous API and blocked account are denied. |
| Membership | Membership Admin registers another fictional NGO with documents, approves it, provisions a separate NGO administrator, suspends and reactivates membership. Verify denied access while suspended; sign in again after reactivation. |
| Annual license | System Admin chooses NGO license oversight and renews the approved NGO with a reason. Expiry advances 12 calendar months from the later of today or old expiry; suspension is not overridden. |
| Beneficiaries | NGO Admin registers fictional beneficiary with valid form, supporting files and unique email. Search by name/CNIC/Digital ID; edit, issue card, block/reactivate account and card. Beneficiary logs in on Flutter and checks profile and Digital ID; blocked account cannot sign in. |
| Sponsors | Register via public web, mobile and NGO Admin forms. Confirm each appears in Registered for only the selected NGO and has no pending review. Submit a fourth sponsor as NGO owner. Confirm Pending, denied mobile access, and a request visible only to that NGO Admin. Approve it, then verify the registered count, email OTP, sponsor services and persistence. Repeat with rejection and check that access stays blocked. |
| Providers | Submit a restaurant, pharmacy or lab from the NGO dashboard. Confirm its documents appear in Registration requests and only the assigned NGO Admin can decide. |
| Food | Restaurant on Flutter creates a listing with future expiry, quantity and pickup address. NGO Admin on web requests it; restaurant approves; NGO marks collected, assigns portions to an eligible beneficiary, and confirms distribution. Beneficiary on Flutter sees the assigned quantity; other beneficiaries cannot see it. Both see persisted status. Wrong role and other NGO cannot access. |
| Laboratory | Lab on web creates a future diagnostic slot and capacity. Beneficiary on Flutter books it. Lab approves and uploads a fictional PDF/JPEG/PNG report. Beneficiary downloads it. Repeated booking/full slot rejected. |
| Pharmacy | Beneficiary uploads a fictional prescription on Flutter and chooses approved pharmacy. Pharmacy on web reviews/quotes it and manually marks dispensed. Beneficiary sees status and can download original file. Inactive card blocks new requests/dispensing. |
| Sponsor | Sponsor on Flutter pledges an amount and category. NGO Admin on web acknowledges or declines it. Sponsor sees persisted result. No actual payment is taken. |
| Complaints | Beneficiary files complaint in original mobile support UI. System Admin opens Complaint resolution in web, responds and marks status. Beneficiary refreshes complaint history. |
| Feedback | Beneficiary rates a provider after completing a lab booking or dispensing record. Provider, NGO or System Admin sees allowed rating. Duplicate or ineligible feedback rejected. |
| Notifications | After actions, recipient opens Notifications, sees persistent notice, marks read; refresh verifies read state. |
| Help | User submits a support FAQ question, sees stored rule-based answer and history. No remote AI model. |
| Audit | NGO sees own service activity history; System Admin can inspect global recorded actions. Owner cannot write restricted operations. |
| Validation | Reject missing required fields, negative amounts, invalid state transitions, oversized/unsupported files, and unauthorized users. |
| Privacy | Try a protected report URL from the wrong beneficiary or organization. Expect 404/403 or 401, not the file. Web POST without CSRF denied. |

## Automated tests

From the mobile_service terminal, with your PostgreSQL settings, run:
```powershell
python manage.py test mobile_api.test_workflows mobile_api.test_support
```
Django normally creates and destroys a separate test database. The local
database role needs permission to create a test database. Do not point a test
database explicitly at your existing application database. Do not run tests
on real or production records.

Existing historic test suites also cover registration and legacy shared-core
mode. They must be run in their intended configuration. See
IMPLEMENTATION_STATUS.md for results actually obtained during packaging.
