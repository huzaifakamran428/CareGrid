# Feedback data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_feedback_db

## complaints — Complaint

Records beneficiary complaints.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | complaint_id | Internal (review) |
| `beneficiary_reference_id` | UUID | EXT → beneficiaries | No | — | beneficiary_reference | Internal (review) |
| `reference_number` | TEXT | — | No | — | reference_number | Internal (review) |
| `subject` | TEXT | — | No | — | subject | Internal (review) |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `submitted_at` | TIMESTAMPTZ | — | No | — | submitted_at | Internal (review) |

Candidate uniqueness: reference_number.

Constraints: Local FK validity and required fields; domain checks pending.

## complaint_responses — ComplaintResponse

Records authorized responses to complaints.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | response_id | Internal (review) |
| `complaint_id` | UUID | FK → complaints | No | — | complaint_reference | Internal (review) |
| `responder_reference_id` | UUID | EXT → users | No | — | responder_reference | Internal (review) |
| `response_text` | TEXT | — | No | — | response_text | Internal (review) |
| `responded_at` | TIMESTAMPTZ | — | No | — | responded_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## feedbacks — Feedback

Records service feedback.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | feedback_id | Internal (review) |
| `beneficiary_reference_id` | UUID | EXT → beneficiaries | No | — | beneficiary_reference | Internal (review) |
| `service_reference_id` | UUID | EXT → service_providers | Yes | — | service_reference | Internal (review) |
| `service_type` | VARCHAR(40) | — | No | — | service_type | Internal (review) |
| `comments` | TEXT | — | No | — | comments | Internal (review) |
| `submitted_at` | TIMESTAMPTZ | — | No | — | submitted_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## ratings — Rating

Records service ratings.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | rating_id | Internal (review) |
| `feedback_id` | UUID | FK → feedbacks | No | — | feedback_reference | Internal (review) |
| `score` | INTEGER | — | No | — | score | Internal (review) |
| `criteria` | TEXT | — | No | — | criteria | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

