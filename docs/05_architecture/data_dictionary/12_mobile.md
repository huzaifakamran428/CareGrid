# Mobile data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_mobile_db

## Existing migration contract (preserve unchanged)

Actual Django table names depend on app metadata; expected defaults mobile_api_beneficiary, mobile_api_emailchallenge, mobile_api_mobilesession. AUTH_USER_MODEL PK type must be inspected; local FK, not external UUID by assumption.

| Model | Column | Type | Null / constraints |
|---|---|---|---|
| Beneficiary | id | BIGINT | PK |
| Beneficiary | user_id | AUTH_USER_MODEL PK type | unique FK CASCADE |
| Beneficiary | ngo_reference | VARCHAR(80) | indexed |
| Beneficiary | ngo_name | VARCHAR(200) | required |
| Beneficiary | full_name | VARCHAR(200) | required |
| Beneficiary | cnic | VARCHAR(15) | blank allowed |
| Beneficiary | address | VARCHAR(500) | blank allowed |
| Beneficiary | phone | VARCHAR(32) | blank allowed |
| Beneficiary | account_status | VARCHAR | active/pending/blocked default pending |
| Beneficiary | digital_id | VARCHAR(80) | nullable unique |
| Beneficiary | card_status | VARCHAR | not_issued/active/blocked/expired default not_issued |
| Beneficiary | issued_at | DATE | nullable |
| Beneficiary | expires_at | DATE | nullable |
| Beneficiary | updated_at | TIMESTAMPTZ | auto_now |
| EmailChallenge | id | UUID | PK |
| EmailChallenge | user_id | AUTH_USER_MODEL PK type | FK CASCADE |
| EmailChallenge | code_hash | VARCHAR(255) | required |
| EmailChallenge | expires_at | TIMESTAMPTZ | required |
| EmailChallenge | created_at | TIMESTAMPTZ | auto_now_add |
| EmailChallenge | attempts | SMALLINT | nonnegative default 0 |
| EmailChallenge | consumed | BOOLEAN | default false |
| MobileSession | id | BIGINT | PK |
| MobileSession | user_id | AUTH_USER_MODEL PK type | FK CASCADE |
| MobileSession | token_hash | VARCHAR(64) | unique |
| MobileSession | expires_at | TIMESTAMPTZ | required |
| MobileSession | created_at | TIMESTAMPTZ | auto_now_add |

Projection synchronization and authoritative beneficiary UUID mapping are pending. Existing model definitions and migration must be checked in repository before S2-03. No changes to existing migration.

