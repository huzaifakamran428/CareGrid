# Food data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_food_db

## food_listings — FoodListing

Represents available surplus food.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | listing_id | Internal (review) |
| `restaurant_reference_id` | UUID | EXT → restaurants | No | — | restaurant_reference | Internal (review) |
| `food_name` | TEXT | — | No | — | food_name | Confidential |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `quantity` | NUMERIC(14,3) | — | No | — | quantity | Internal (review) |
| `unit` | TEXT | — | No | — | unit | Internal (review) |
| `preparation_time` | TIMESTAMPTZ | — | No | — | preparation_time | Internal (review) |
| `collection_deadline` | TIMESTAMPTZ | — | No | — | collection_deadline | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |
| `pickup_location_id` | UUID | FK → pickup_locations | Yes | — | Proposed refinement | Internal (review) |
| `food_type` | VARCHAR(40) | — | No | — | Proposed refinement | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: quantity >= 0.

## listing_statuses — ListingStatus

Records food listing status changes.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | status_id | Internal (review) |
| `listing_id` | UUID | FK → food_listings | No | — | listing_reference | Internal (review) |
| `previous_status` | VARCHAR(40) | — | No | — | previous_status | Internal (review) |
| `new_status` | VARCHAR(40) | — | No | — | new_status | Internal (review) |
| `changed_at` | TIMESTAMPTZ | — | No | — | changed_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## pickup_locations — PickupLocation

Maintains food collection locations.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | location_id | Internal (review) |
| `restaurant_reference_id` | UUID | EXT → restaurants | No | — | restaurant_reference | Internal (review) |
| `address` | TEXT | — | No | — | address | Confidential |
| `latitude` | NUMERIC(9,6) | — | No | — | latitude | Internal (review) |
| `longitude` | NUMERIC(9,6) | — | No | — | longitude | Internal (review) |
| `instructions` | TEXT | — | No | — | instructions | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## collection_requests — CollectionRequest

Records food collection requests initiated by an NGO or restaurant.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | request_id | Internal (review) |
| `listing_id` | UUID | FK → food_listings | No | — | listing_reference | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference | Internal (review) |
| `initiated_by_reference_id` | UUID | EXT → users | No | — | initiated_by | Internal (review) |
| `requested_quantity` | NUMERIC(14,3) | — | No | — | requested_quantity | Internal (review) |
| `request_date` | DATE | — | No | — | request_date | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `response_date` | DATE | — | Yes | — | response_date | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: requested_quantity >= 0.

## pickups — Pickup

Records food collection activities.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | pickup_id | Internal (review) |
| `request_id` | UUID | FK → collection_requests | No | — | request_reference | Internal (review) |
| `collected_quantity` | NUMERIC(14,3) | — | No | — | collected_quantity | Internal (review) |
| `collection_time` | TIMESTAMPTZ | — | No | — | collection_time | Internal (review) |
| `pickup_status` | VARCHAR(40) | — | No | — | pickup_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: collected_quantity >= 0.

## distribution_records — DistributionRecord

Records redistribution of collected food.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | distribution_id | Internal (review) |
| `pickup_id` | UUID | FK → pickups | No | — | pickup_reference | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | No | — | ngo_reference | Internal (review) |
| `distributed_quantity` | NUMERIC(14,3) | — | No | — | distributed_quantity | Internal (review) |
| `distribution_date` | DATE | — | No | — | distribution_date | Internal (review) |
| `location` | TEXT | — | No | — | location | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: distributed_quantity >= 0.

## distribution_targets — DistributionTarget

Identifies recipients or recipient groups receiving food.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | target_id | Internal (review) |
| `distribution_id` | UUID | FK → distribution_records | No | — | distribution_reference | Internal (review) |
| `beneficiary_reference_id` | UUID | EXT → beneficiaries | Yes | — | beneficiary_reference | Internal (review) |
| `recipient_group` | TEXT | — | Yes | — | recipient_group | Internal (review) |
| `allocated_quantity` | NUMERIC(14,3) | — | No | — | allocated_quantity | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: allocated_quantity >= 0.

