# Administration data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_admin_db

## activity_logs — ActivityLog

Records user and NGO activities.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | activity_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | Yes | — | user_reference | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | Yes | — | ngo_reference | Internal (review) |
| `action` | TEXT | — | No | — | action | Internal (review) |
| `entity_type` | VARCHAR(40) | — | No | — | entity_type | Internal (review) |
| `entity_reference` | TEXT | — | No | — | entity_reference | Internal (review) |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `timestamp` | TIMESTAMPTZ | — | No | — | timestamp | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## audit_logs — AuditLog

Maintains accountable system changes.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | audit_id | Internal (review) |
| `actor_reference_id` | UUID | EXT → users | Yes | — | actor_reference | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | Yes | — | ngo_reference | Internal (review) |
| `action` | TEXT | — | No | — | action | Internal (review) |
| `affected_entity` | TEXT | — | No | — | affected_entity | Internal (review) |
| `affected_record` | TEXT | — | No | — | affected_record | Internal (review) |
| `change_details` | JSONB | — | No | — | change_details | Restricted |
| `timestamp` | TIMESTAMPTZ | — | No | — | timestamp | Internal (review) |
| `outcome` | TEXT | — | No | — | outcome | Internal (review) |
| `ip_address` | INET | — | Yes | — | Proposed refinement | Confidential |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## transaction_logs — TransactionLog

Records financial transaction events.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | log_id | Internal (review) |
| `transaction_type` | VARCHAR(40) | — | No | — | transaction_type | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `amount` | NUMERIC(14,2) | — | No | — | amount | Confidential |
| `timestamp` | TIMESTAMPTZ | — | No | — | timestamp | Internal (review) |
| `payment_reference_id` | UUID | EXT → payments | Yes | — | polymorphic owner replacement | Internal (review) |
| `settlement_reference_id` | UUID | EXT → settlements | Yes | — | polymorphic owner replacement | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Exactly one of Payment, Settlement references is populated (XOR).; amount >= 0.

## reports — Report

Represents generated administrative reports.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | report_id | Internal (review) |
| `report_type` | VARCHAR(40) | — | No | — | report_type | Internal (review) |
| `generated_by_reference_id` | UUID | EXT → users | Yes | — | generated_by | Internal (review) |
| `period_start` | DATE | — | No | — | period_start | Internal (review) |
| `period_end` | DATE | — | No | — | period_end | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `generated_at` | TIMESTAMPTZ | — | No | — | generated_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

