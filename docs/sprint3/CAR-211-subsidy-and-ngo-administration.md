# CAR-211 / S3-22 — Live category subsidies and NGO administrator management

Story lead: Huzaifa Kamran. Implementation integrates the existing consolidated portal and finance ledger rather than adding an independent subsidy source.

## User walkthrough

1. Sign in as the Membership Admin. Open **NGO administrators** from the Memberships page. Choose an approved NGO, then create its designated administrator using a separate email; use the same page to update credentials or revoke access. The existing authorization, password validation, audit history and session revocation remain in use.
2. Sign in as the designated NGO administrator and open **Subsidy oversight**. Authorize verified funds for the current month. Review all your NGO's beneficiaries and suspend or reinstate their existing coverage with an audited reason. The administrator cannot assign or alter percentages.
3. Sign in to the registered NGO account (not the separate administrator). Open **Assign subsidies** and choose independent medicine and laboratory percentages using 0, 25, 40, 50, 75 or 100% presets or a custom percentage (up to two decimals). Set a shared PKR monthly limit, optional last valid day in Pakistan time, and internal reason. The budget is read-only for this account. Revising a suspended rate cannot reinstate it.
4. Save the assignment. Each update closes the prior effective period and creates an audited rate version. A beneficiary receives a notification without private details.
5. The beneficiary signs in to the live mobile workspace, opens their Digital ID, and sees the NGO, both current effective rates, status and validity. Opening the card triggers a refresh; polling and manual refresh also update it without issuing a new card. The matching compact web and mobile cards show the unique ID, NGO, effective percentages, status and validity; the full CNIC and address stay in the separately protected profile/registry.
6. A paid medicine or laboratory charge is calculated from its own rate and capped by the shared available allowance and authorized funds. Donated food remains free and does not use subsidy funds.

## Sequence diagram

```mermaid
sequenceDiagram
    actor Officer as Registered NGO account
    actor Admin as Designated NGO administrator
    participant Portal as Subsidy workspace
    participant API as Django portal/API
    participant DB as Portal database
    actor Beneficiary
    participant Mobile as Live Digital ID

    Officer->>Portal: Select beneficiary, rates, validity and limit
    Portal->>API: POST assignment with CSRF and previous version
    API->>DB: Lock NGO, check permission, tenant, version and committed usage
    alt Invalid / foreign / stale
        API-->>Portal: Reject without mutation
    else Valid
        API->>DB: Close old period; insert new rate; audit; notify
        API-->>Portal: Saved
    end
    Admin->>Portal: Review assigned rates; authorize funds or change status
    Portal->>API: POST oversight with version and reason
    API->>DB: Preserve rate terms and record new status version
    Beneficiary->>Mobile: Open or refresh Digital ID
    Mobile->>API: GET /api/mobile/v1/beneficiary/me/digital-id/
    API->>DB: Read own ID, NGO, eligibility and latest effective period
    API-->>Mobile: Safe rate, status and validity (no private reason)
    Mobile-->>Beneficiary: Current medicine and lab coverage
```

## Decision table

| Rule | Account / card | Effective rate | Eligibility | Display / financial action |
|---|---|---|---|---|
| R1 | Own active card | Active, nonzero | Confirmed | Show category percentages and validity; cap actual paid charges by allowance/funds. |
| R2 | Own active card | Active, explicit zero | Confirmed | Display 0% and active status. No subsidy for zero-rated category. |
| R3 | Own card | No rate | Any | Unassigned, effective rate 0%; eligible free food is unaffected. |
| R4 | Own card | Suspended | Any | Suspended, effective 0%. |
| R5 | Own card | Past validity | Any | Expired, effective 0%. |
| R6 | Own card | Active | Unconfirmed / invalid ID | Inactive, effective 0%. |
| R7 | Other user / NGO | Any | Any | No foreign card; foreign assignment rejected. |
| R8 | Offline / cannot verify | Any | Any | Existing mobile refresh error screen hides stale card rather than promising coverage. |

## Test evidence

Local verification (31 Dec 2026): all eight CAR-211 Django tests passed on a disposable SQLite database. Django system checks and migration consistency checks passed. PostgreSQL/Flutter CI and actual AWS deployment are separate verification steps.

Automated tests: `mobile_api.test_car211_subsidy.SubsidyStoryTests`; Flutter integration/widget fixture: `frontend/mobile_app/test/live_dashboard_test.dart`.

| Case | Synthetic input | Expected |
|---|---|---|
| S3-T08-1 | A medicine 40%/lab 75%; B 50%/25% | Isolated independent cards and no reason disclosure. |
| S3-T08-2 | A changes to 60%/25% | Same ID, new rate, B unchanged, old history retained. |
| S3-T08-3 | 0%, unassigned, suspended, expired | Explicit states and current validity; zero-price food remains free. |
| S3-T08-4 | Foreign beneficiary, unauthorized role, stale form, invalid percentage/date | Rejected; no unauthorized mutation. |
| S3-T08-5 | Medicine and lab quotes / shared limit | Snapshot proper category percentage; cap by remaining allowance; release cancellation once. |
| S3-T08-6 | Membership administrator directory | Create and revoke designated admin; non-membership roles cannot access. |
| S3-T08-7 | Registered NGO account assigns; administrator oversees | Owner cannot authorize funds or lift suspension; admin cannot assign percentages; changes remain tenant-scoped and versioned. |
| S3-T08-8 | Compact Digital ID | Effective independent rates and unique ID on compact card; private assessment and foreign ID omitted. |

Run on the disposable SQLite configuration:
```sh
cd backend/services/mobile_service
CAREGRID_LOCAL_DEV=1 CAREGRID_SQLITE=1 CAREGRID_INTEGRATED_ADMIN=1 CAREGRID_CONSOLE_EMAIL=1 DJANGO_SECRET_KEY=test-only-secret DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1,testserver python manage.py test mobile_api.test_car211_subsidy -v 2
```

## Deployment

Migration `finance_live.0013_separate_medicine_lab_rates` adds nullable category percentages and range checks. Existing records retain their old shared rate via the null fallback; previous quotes and historical rows are not rewritten. Apply migrations through the existing release process **before** starting updated backend replicas; use the existing portal PostgreSQL database, not the read-only shared core. Update Flutter with the normal mobile build. This follow-up changes permissions and presentation only and introduces no new migration. No credentials, AWS settings, deployment pipelines, or branch history are changed.

The new feature is part of the authenticated integrated portal, not the static GitHub Pages demonstration. Actual AWS deployment and production migration must be verified separately. Do not expose representative synthetic test data or medical records in publicly visible test evidence.

## Mobile Digital ID photograph follow-up

The live mobile card displays the beneficiary's current registered photograph, including approved NGO replacements. It fetches a normalized, metadata-free JPEG thumbnail (at most 192 × 256 pixels) from `GET /api/mobile/v1/beneficiary/me/digital-id/photo/` during the existing live refresh. The route requires the beneficiary's own valid mobile bearer session and an active card in an approved NGO; it accepts no beneficiary selector. Responses are private/no-store and the application keeps the portrait only in memory. If no valid photograph is available or the card is inactive, the default silhouette appears; the existing card and coverage values are otherwise unaffected. No migration, storage infrastructure or public photo URL is needed. The original application evidence is unchanged.

Regression tests: `mobile_api.test_digital_id_photo` and `flutter test test/digital_id_photo_test.dart`. These cover original/replacement photos, tenant isolation, expired sessions, inactive cards, missing/corrupt photos and Flutter refresh/fallback behavior. Native installed apps must be rebuilt to receive the client changes.

## Eligibility persistence and independent expiry

Eligibility is an audited database decision, not a browser or mobile session flag. Signing out revokes the session, not the review. The NGO administrator sees the saved confirmation and its validity date; deliberate renewal is separate from viewing it. An identical normalized photograph saved again through either NGO photo or beneficiary-edit form does not create a new photo revision or invalidate the existing decision. Actual changes to identity evidence still require review. The confirmation, card status, NGO access and assigned subsidy validity are independent; the portal and mobile card explain the relevant inactive/expired coverage reason. No existing validity date is extended automatically.

Regression tests exercise web sign-out, successive authenticated mobile sessions, unchanged and materially changed photo uploads, and rate expiry/card status independent of the saved review. No new migration or deployment configuration is required.
