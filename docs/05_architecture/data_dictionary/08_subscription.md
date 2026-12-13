# Subscription data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

## subscription_plans — SubscriptionPlan

Defines trial and annual licensing plans.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | plan_id | Internal (review) |
| `plan_name` | TEXT | — | No | — | plan_name | Confidential |
| `plan_type` | VARCHAR(40) | — | No | — | plan_type | Internal (review) |
| `duration` | INTEGER | — | No | — | duration | Internal (review) |
| `price` | NUMERIC(14,2) | — | No | — | price | Internal (review) |
| `beneficiary_limit` | INTEGER | — | No | — | beneficiary_limit | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `currency` | CHAR(3) | — | No | PKR (application) | Proposed monetary context | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: price >= 0.

## ngo_subscriptions — NGOSubscription

Records NGO subscription periods.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | subscription_id | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference | Internal (review) |
| `plan_id` | UUID | FK → subscription_plans | No | — | plan_reference | Internal (review) |
| `start_date` | DATE | — | No | — | start_date | Internal (review) |
| `expiry_date` | DATE | — | No | — | expiry_date | Internal (review) |
| `subscription_status` | VARCHAR(40) | — | No | — | subscription_status | Internal (review) |
| `purchased_price` | NUMERIC(14,2) | — | Yes | — | Proposed refinement | Internal (review) |
| `currency` | CHAR(3) | — | No | — | Proposed refinement | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable.; purchased_price >= 0.

## trials — Trial

Represents an NGO trial period.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | trial_id | Internal (review) |
| `subscription_id` | UUID | FK → ngo_subscriptions | No | — | subscription_reference | Internal (review) |
| `trial_start_date` | DATE | — | No | — | trial_start_date | Internal (review) |
| `trial_end_date` | DATE | — | No | — | trial_end_date | Internal (review) |
| `beneficiary_limit` | INTEGER | — | No | — | beneficiary_limit | Internal (review) |

Candidate uniqueness: subscription_id.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable..

## subscription_histories — SubscriptionHistory

Records subscription and license changes.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | history_id | Internal (review) |
| `subscription_id` | UUID | FK → ngo_subscriptions | No | — | subscription_reference | Internal (review) |
| `action` | TEXT | — | No | — | action | Internal (review) |
| `previous_status` | VARCHAR(40) | — | No | — | previous_status | Internal (review) |
| `new_status` | VARCHAR(40) | — | No | — | new_status | Internal (review) |
| `changed_by_reference_id` | UUID | EXT → users | Yes | — | changed_by | Internal (review) |
| `changed_at` | TIMESTAMPTZ | — | No | — | changed_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## trial_registrations — TrialRegistration

Proposed trial usage ledger

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | id | Internal (review) |
| `trial_id` | UUID | FK → trials | No | — | trial_id | Internal (review) |
| `beneficiary_reference_id` | UUID | EXT → beneficiaries | No | — | beneficiary_reference_id | Internal (review) |
| `registered_at` | TIMESTAMPTZ | — | No | — | registered_at | Internal (review) |

Candidate uniqueness: trial_id, beneficiary_reference_id.

Constraints: Local FK validity and required fields; domain checks pending.

