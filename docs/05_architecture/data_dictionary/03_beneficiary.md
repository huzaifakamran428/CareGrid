# Beneficiary data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

## beneficiaries — Beneficiary

Maintains beneficiary identity and welfare information.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | beneficiary_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | Yes | — | user_reference | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | Yes | — | ngo_reference | Internal (review) |
| `full_name` | TEXT | — | No | — | full_name | Confidential |
| `cnic` | VARCHAR(13) | — | Yes | — | CNIC | Restricted |
| `date_of_birth` | DATE | — | Yes | — | date_of_birth | Internal (review) |
| `gender` | TEXT | — | Yes | — | gender | Internal (review) |
| `phone` | VARCHAR(32) | — | Yes | — | phone | Confidential |
| `address` | TEXT | — | No | — | address | Confidential |
| `picture_reference` | TEXT | — | Yes | — | picture_reference | Internal (review) |
| `account_status` | VARCHAR(40) | — | No | — | account_status | Internal (review) |
| `cnic_verified_at` | TIMESTAMPTZ | — | Yes | — | Proposed refinement | Restricted |

Candidate uniqueness: user_reference_id.

Constraints: Partial unique canonical CNIC where cnic_verified_at IS NOT NULL; require CNIC when verified.; CNIC format: 13 ASCII digits; approved NGO-managed records require NGO reference..

## beneficiary_applications — BeneficiaryApplication

Records applications for welfare assistance.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | application_id | Internal (review) |
| `beneficiary_id` | UUID | FK → beneficiaries | No | — | beneficiary_reference | Internal (review) |
| `reference_number` | TEXT | — | No | — | reference_number | Internal (review) |
| `employment_status` | VARCHAR(40) | — | No | — | employment_status | Internal (review) |
| `monthly_income` | NUMERIC(14,2) | — | No | — | monthly_income | Confidential |
| `household_size` | INTEGER | — | No | — | household_size | Internal (review) |
| `assistance_reason` | TEXT | — | No | — | assistance_reason | Internal (review) |
| `submission_date` | DATE | — | No | — | submission_date | Internal (review) |
| `application_status` | VARCHAR(40) | — | No | — | application_status | Internal (review) |
| `reviewed_by_reference_id` | UUID | EXT → users | Yes | — | reviewed_by | Internal (review) |
| `reviewed_at` | TIMESTAMPTZ | — | Yes | — | reviewed_at | Internal (review) |
| `rejection_reason` | TEXT | — | Yes | — | rejection_reason | Internal (review) |

Candidate uniqueness: reference_number.

Constraints: Rejected status requires rejection_reason; reviewed decisions require reviewer and timestamp.; monthly_income >= 0.

## application_documents — ApplicationDocument

Maintains documents submitted with beneficiary applications.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | document_id | Internal (review) |
| `application_id` | UUID | FK → beneficiary_applications | No | — | application_reference | Internal (review) |
| `document_type` | VARCHAR(40) | — | No | — | document_type | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |
| `verification_status` | VARCHAR(40) | — | No | — | verification_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## digital_ids — DigitalID

Represents the unique beneficiary welfare identification card.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | digital_id | Internal (review) |
| `beneficiary_id` | UUID | FK → beneficiaries | No | — | beneficiary_reference | Internal (review) |
| `unique_code` | TEXT | — | No | — | unique_code | Internal (review) |
| `card_status` | VARCHAR(40) | — | No | — | card_status | Internal (review) |
| `issued_at` | TIMESTAMPTZ | — | No | — | issued_at | Internal (review) |
| `expires_at` | TIMESTAMPTZ | — | Yes | — | expires_at | Internal (review) |
| `updated_at` | TIMESTAMPTZ | — | No | — | updated_at | Internal (review) |

Candidate uniqueness: unique_code.

Constraints: Partial unique beneficiary_id where card_status = active; expired cards must be transitioned before new issuance..

## prescriptions — Prescription

Maintains beneficiary prescriptions.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | prescription_id | Internal (review) |
| `beneficiary_id` | UUID | FK → beneficiaries | No | — | beneficiary_reference | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |
| `prescription_date` | DATE | — | Yes | — | prescription_date | Restricted |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## beneficiary_ngo_histories — BeneficiaryNGOHistory

Proposed ownership history

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | id | Internal (review) |
| `beneficiary_id` | UUID | FK → beneficiaries | No | — | beneficiary_id | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference_id | Internal (review) |
| `start_at` | TIMESTAMPTZ | — | No | — | start_at | Internal (review) |
| `end_at` | TIMESTAMPTZ | — | Yes | — | end_at | Internal (review) |
| `transfer_reason` | TEXT | — | No | — | transfer_reason | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Non-overlapping ownership periods per beneficiary; one open period; current owner synchronized transactionally..

