# Finance data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_finance_db

## donations — Donation

Records financial contributions.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | donation_id | Internal (review) |
| `donor_reference_id` | UUID | EXT → users | Yes | — | donor_reference | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference | Internal (review) |
| `category_id` | UUID | FK → welfare_categories | No | — | category_reference | Internal (review) |
| `amount` | NUMERIC(14,2) | — | No | — | amount | Confidential |
| `donation_date` | DATE | — | No | — | donation_date | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `sponsor_account_reference_id` | UUID | EXT → sponsor_accounts | Yes | — | Proposed refinement | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: amount >= 0.

## welfare_categories — WelfareCategory

Defines welfare contribution categories.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | category_id | Internal (review) |
| `name` | TEXT | — | No | — | name | Confidential |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## payments — Payment

Records financial payment transactions.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | payment_id | Internal (review) |
| `donation_id` | UUID | FK → donations | Yes | — | donation_reference | Internal (review) |
| `subscription_reference_id` | UUID | EXT → ngo_subscriptions | Yes | — | subscription_reference | Internal (review) |
| `amount` | NUMERIC(14,2) | — | No | — | amount | Confidential |
| `payment_method` | TEXT | — | No | — | payment_method | Internal (review) |
| `transaction_reference` | TEXT | — | No | — | transaction_reference | Internal (review) |
| `payment_date` | DATE | — | No | — | payment_date | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: transaction_reference.

Constraints: Exactly one donation or subscription reference is populated.; amount >= 0.

## receipts — Receipt

Represents payment acknowledgments.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | receipt_id | Internal (review) |
| `payment_id` | UUID | FK → payments | No | — | payment_reference | Internal (review) |
| `receipt_number` | TEXT | — | No | — | receipt_number | Internal (review) |
| `issued_at` | TIMESTAMPTZ | — | No | — | issued_at | Internal (review) |

Candidate uniqueness: receipt_number; payment_id.

Constraints: Local FK validity and required fields; domain checks pending.

## subsidy_rules — SubsidyRule

Defines subsidy percentages and limits.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | rule_id | Internal (review) |
| `service_type` | VARCHAR(40) | — | No | — | service_type | Internal (review) |
| `percentage` | NUMERIC(5,2) | — | No | — | percentage | Internal (review) |
| `monthly_limit` | NUMERIC(14,2) | — | No | — | monthly_limit | Internal (review) |
| `effective_from` | DATE | — | No | — | effective_from | Internal (review) |
| `effective_until` | DATE | — | Yes | — | effective_until | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable.; percentage >= 0 and <= 100; monthly_limit >= 0.

## fund_allocations — FundAllocation

Records allocation of donated funds.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | allocation_id | Internal (review) |
| `donation_id` | UUID | FK → donations | No | — | donation_reference | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference | Internal (review) |
| `category_id` | UUID | FK → welfare_categories | No | — | category_reference | Internal (review) |
| `allocated_amount` | NUMERIC(14,2) | — | No | — | allocated_amount | Confidential |
| `allocated_at` | TIMESTAMPTZ | — | No | — | allocated_at | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: allocated_amount >= 0.

## settlements — Settlement

Records financial settlements with service providers.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | settlement_id | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference | Internal (review) |
| `provider_reference_id` | UUID | EXT → service_providers | No | — | provider_reference | Internal (review) |
| `amount` | NUMERIC(14,2) | — | No | — | amount | Confidential |
| `settlement_date` | DATE | — | No | — | settlement_date | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `medicine_bill_reference_id` | UUID | EXT → medicine_bills | Yes | — | polymorphic owner replacement | Internal (review) |
| `lab_bill_reference_id` | UUID | EXT → lab_bills | Yes | — | polymorphic owner replacement | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Exactly one of MedicineBill, LabBill references is populated (XOR).; amount >= 0.

## volunteer_contributions — VolunteerContribution

Candidate DP-02 non-monetary contribution

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference_id | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference_id | Internal (review) |
| `welfare_category_id` | UUID | FK → welfare_categories | No | — | welfare_category_id | Internal (review) |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `submitted_at` | TIMESTAMPTZ | — | No | — | submitted_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

