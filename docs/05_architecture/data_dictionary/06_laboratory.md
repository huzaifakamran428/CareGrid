# Laboratory data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_lab_db

## lab_tests — LabTest

Represents available laboratory tests.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | test_id | Internal (review) |
| `laboratory_reference_id` | UUID | EXT → laboratories | No | — | laboratory_reference | Internal (review) |
| `test_name` | TEXT | — | No | — | test_name | Confidential |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `availability_status` | VARCHAR(40) | — | No | — | availability_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## test_prices — TestPrice

Maintains laboratory test pricing.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | price_id | Internal (review) |
| `test_id` | UUID | FK → lab_tests | No | — | test_reference | Internal (review) |
| `standard_price` | NUMERIC(14,2) | — | No | — | standard_price | Internal (review) |
| `subsidized_price` | NUMERIC(14,2) | — | No | — | subsidized_price | Internal (review) |
| `effective_from` | DATE | — | No | — | effective_from | Internal (review) |
| `effective_until` | DATE | — | Yes | — | effective_until | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable.; standard_price >= 0; subsidized_price >= 0.

## appointment_slots — AppointmentSlot

Represents available appointment slots.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | slot_id | Internal (review) |
| `laboratory_reference_id` | UUID | EXT → laboratories | No | — | laboratory_reference | Internal (review) |
| `start_time` | TIMESTAMPTZ | — | No | — | start_time | Internal (review) |
| `end_time` | TIMESTAMPTZ | — | No | — | end_time | Internal (review) |
| `availability_status` | VARCHAR(40) | — | No | — | availability_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable..

## lab_bookings — LabBooking

Records laboratory appointments.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | booking_id | Internal (review) |
| `beneficiary_reference_id` | UUID | EXT → beneficiaries | No | — | beneficiary_reference | Internal (review) |
| `test_id` | UUID | FK → lab_tests | No | — | test_reference | Internal (review) |
| `slot_id` | UUID | FK → appointment_slots | No | — | slot_reference | Internal (review) |
| `booking_date` | DATE | — | No | — | booking_date | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | Proposed refinement | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Partial unique slot_id for active bookings; define active states before implementation. Validate test and slot belong to same laboratory..

## medical_reports — MedicalReport

Maintains laboratory medical reports.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | report_id | Internal (review) |
| `booking_id` | UUID | FK → lab_bookings | No | — | booking_reference | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `report_date` | DATE | — | No | — | report_date | Internal (review) |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## lab_bills — LabBill

Records laboratory service bills.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | bill_id | Internal (review) |
| `booking_id` | UUID | FK → lab_bookings | No | — | booking_reference | Internal (review) |
| `bill_number` | TEXT | — | No | — | bill_number | Internal (review) |
| `total_amount` | NUMERIC(14,2) | — | No | — | total_amount | Confidential |
| `subsidy_amount` | NUMERIC(14,2) | — | No | — | subsidy_amount | Confidential |
| `remaining_amount` | NUMERIC(14,2) | — | No | — | remaining_amount | Confidential |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `payment_status` | VARCHAR(40) | — | No | — | payment_status | Internal (review) |
| `subsidy_rule_reference_id` | UUID | EXT → subsidy_rules | Yes | — | Proposed refinement | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: remaining_amount = total_amount - subsidy_amount; subsidy_amount <= total_amount.; total_amount >= 0; subsidy_amount >= 0; remaining_amount >= 0.

