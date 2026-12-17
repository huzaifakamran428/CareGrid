# Implementation status — consolidated development build

The integrated build is for local development with fictional data. Some
prototype screens still use sample data.
Original design assets, paths and standalone services have been retained.

## Live functionality in the integrated server

| Area | Live behavior | Client |
|---|---|---|
| Registration / authentication | Existing password hashing, email OTP, application status, role enforcement | Web; beneficiary, restaurant, sponsor mobile |
| Membership onboarding | Existing registration, documents, approvals, credential provisioning and membership restrictions | Membership Admin web |
| NGO record management | Existing beneficiary register/edit/search (extended to CNIC), Digital ID issuance/block/reactivate, account restrictions, participant and document review | NGO web |
| Participants | Sponsors who sign up themselves or are added by the assigned NGO Admin register immediately. Owner-submitted sponsors and provider applications require NGO Admin review. | NGO web |
| System administration | Added account oversight, annual license activation/renewal, food oversight, audit and complaint resolution | Web |
| Food | Listings, collection request/approval/rejection, collection, assignment of portions to eligible individuals, distribution, beneficiary allocation history | Restaurant and beneficiary mobile, NGO and System Admin web |
| Laboratory | Category search, slots, shared monthly subsidy, booking, rescheduling, approval/rejection/cancellation, private result upload/download | Beneficiary mobile, laboratory web |
| Pharmacy | Prescription upload/download, update/delete before review, optional local OCR, manual review/quote/rejection, subsidy and dispensing status | Beneficiary mobile, pharmacy web |
| Sponsorship | New persistent donation pledges and NGO acknowledgement/decline, admin oversight | Sponsor mobile, NGO and admin web |
| Support | Complaint tracking and responses, ranked local FAQ chat with saved history | Mobile/web by role |
| Feedback | Completed-service rating, review visibility and duplicate check | Beneficiary mobile; provider/NGO/admin web |
| Notifications | Persistent in-app notification records and mark read | Mobile/web |
| Audit | Actor, entity, action and timestamp for new workflow actions; existing NGO activity records retained | NGO/admin web |

New services share one authenticated local PostgreSQL portal record store.
The original canonical microservice APIs and database schemas remain separate.
All new domain logic is in owning `backend/services` packages, installed in
the mobile Django service for this consolidated build. The new API-driven
workspace is accessible from the role dashboards; it is not a pixel-for-pixel
conversion of every original prototype screen. The old previews are not
treated as live implementations.

## Remaining limitations (important)

- The authoritative central identity/core/audit APIs (S2-04, S2-05 and
  S2-06), separate service databases, and the local portal are not
  synchronized. A new portal record does not automatically update canonical
  `caregrid_core_db`. No existing core records are altered by these changes.
- While the new API-driven web and Flutter interfaces provide real local
  workflows, not every original Flutter/Figma/web screen has been rewired
  individually. Lab and pharmacy operators use web; Flutter's intended
  authenticated roles remain beneficiary, restaurant and sponsor.
- Donations are pledges and recorded acknowledgements only. No payment
  processing, bank transfer, refunds, reconciled balances, subsidy payouts or
  verified financial receipts. No map/geocoding/route service, real push/SMS,
  third-party identity/CNIC verification, verified medicine extraction, real-time tracking,
  clinical decision-making or connected AI model.
- Documents are protected for authenticated roles, use size and basic
  signature checks, and are saved to the portal database. Malware scanning,
  full compliance and document authenticity verification are not implemented.
- This uses local debug configuration and console OTP. Production deployment,
  security review, complete end-to-end UI tests, concurrency/load tests,
  reporting and external provider integrations are still needed.
- The old core-linked complaint account is not automatically a portal
  beneficiary. The optional synthetic fixture association, described in
  START_HERE.md, is explicitly for a fictional previously verified test user,
  not a production migration.

## Verification

Check [GitHub Actions](https://github.com/huzaifakamran428/CareGrid/actions) for results on the current revision. The mobile API job exercises the portal workflow and support suites on both SQLite and PostgreSQL. Flutter validation runs the analyzer and widget tests. Manual device and multi-user testing remain separate.

### Earlier packaging results

The packaging environment can run Django unit and API tests against a
disposable SQLite **test database** to exercise logic (not the runtime
database configured in START_HERE.md). PostgreSQL and Flutter SDK are not
available here, so real PostgreSQL execution and Flutter compilation/browser
testing must be completed on the user's Windows machine. See TESTING_GUIDE.md.

Packaging results:
- Django `check`: no issues.
- `makemigrations --check --dry-run`: no model changes lacking migrations.
- Full mobile_api suite: 55 tests passed; one additional bearer-session
  suspension test added afterward and run independently: passed (56 total
  test cases verified across these runs). All used disposable SQLite tests.
- JavaScript syntax check for live_workflows.js: passed.
- No Flutter SDK or live PostgreSQL instance in this packaging environment;
  no claim of Flutter build success or production readiness.
