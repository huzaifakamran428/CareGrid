# Pharmacy data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_pharmacy_db

## medicine_transactions — MedicineTransaction

Records subsidized medicine transactions.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | transaction_id | Internal (review) |
| `pharmacy_reference_id` | UUID | EXT → pharmacies | No | — | pharmacy_reference | Internal (review) |
| `beneficiary_reference_id` | UUID | EXT → beneficiaries | No | — | beneficiary_reference | Internal (review) |
| `prescription_reference_id` | UUID | EXT → prescriptions | Yes | — | prescription_reference | Restricted |
| `transaction_date` | DATE | — | No | — | transaction_date | Internal (review) |
| `total_amount` | NUMERIC(14,2) | — | No | — | total_amount | Confidential |
| `subsidy_amount` | NUMERIC(14,2) | — | No | — | subsidy_amount | Confidential |
| `payable_amount` | NUMERIC(14,2) | — | No | — | payable_amount | Confidential |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | Proposed refinement | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: payable_amount = total_amount - subsidy_amount; subsidy_amount <= total_amount.; total_amount >= 0; subsidy_amount >= 0; payable_amount >= 0.

## transaction_items — TransactionItem

Maintains individual medicine transaction items.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | item_id | Internal (review) |
| `transaction_id` | UUID | FK → medicine_transactions | No | — | transaction_reference | Internal (review) |
| `medicine_name` | TEXT | — | No | — | medicine_name | Confidential |
| `dosage` | TEXT | — | No | — | dosage | Internal (review) |
| `quantity` | NUMERIC(14,3) | — | No | — | quantity | Internal (review) |
| `unit_price` | NUMERIC(14,2) | — | No | — | unit_price | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: quantity >= 0; unit_price >= 0.

## medicine_bills — MedicineBill

Maintains medicine transaction bills.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | bill_id | Internal (review) |
| `transaction_id` | UUID | FK → medicine_transactions | No | — | transaction_reference | Internal (review) |
| `bill_number` | TEXT | — | No | — | bill_number | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `amount` | NUMERIC(14,2) | — | No | — | amount | Confidential |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |
| `payment_status` | VARCHAR(40) | — | No | — | payment_status | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: amount >= 0.

## subsidy_calculations — SubsidyCalculation

Records calculated medicine subsidies.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | calculation_id | Internal (review) |
| `transaction_id` | UUID | FK → medicine_transactions | No | — | transaction_reference | Internal (review) |
| `rule_reference_id` | UUID | EXT → subsidy_rules | No | — | rule_reference | Internal (review) |
| `eligible_amount` | NUMERIC(14,2) | — | No | — | eligible_amount | Confidential |
| `subsidy_amount` | NUMERIC(14,2) | — | No | — | subsidy_amount | Confidential |
| `calculated_at` | TIMESTAMPTZ | — | No | — | calculated_at | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: eligible_amount >= 0; subsidy_amount >= 0.

