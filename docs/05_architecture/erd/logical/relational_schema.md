# Relational schema

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

## auth_service.users

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | user_id | Internal (review) |
| `full_name` | TEXT | — | No | — | full_name | Confidential |
| `email` | VARCHAR(254) | — | No | — | email | Confidential |
| `password_hash` | VARCHAR(255) | — | No | — | password_hash | Restricted |
| `phone` | VARCHAR(32) | — | No | — | phone | Confidential |
| `account_status` | VARCHAR(40) | — | No | — | account_status | Internal (review) |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |
| `updated_at` | TIMESTAMPTZ | — | No | — | updated_at | Internal (review) |

Candidate uniqueness: email.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.roles

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | role_id | Internal (review) |
| `name` | TEXT | — | No | — | name | Confidential |
| `description` | TEXT | — | No | — | description | Internal (review) |

Candidate uniqueness: name.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.permissions

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | permission_id | Internal (review) |
| `code` | TEXT | — | No | — | code | Internal (review) |
| `description` | TEXT | — | No | — | description | Internal (review) |

Candidate uniqueness: code.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.user_roles

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | assignment_id | Internal (review) |
| `user_id` | UUID | FK → users | No | — | user_reference | Internal (review) |
| `role_id` | UUID | FK → roles | No | — | role_reference | Internal (review) |
| `assigned_at` | TIMESTAMPTZ | — | No | — | assigned_at | Internal (review) |

Candidate uniqueness: user_id, role_id.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.role_permissions

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | assignment_id | Internal (review) |
| `role_id` | UUID | FK → roles | No | — | role_reference | Internal (review) |
| `permission_id` | UUID | FK → permissions | No | — | permission_reference | Internal (review) |

Candidate uniqueness: role_id, permission_id.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.login_sessions

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | session_id | Internal (review) |
| `user_id` | UUID | FK → users | No | — | user_reference | Internal (review) |
| `token_hash` | VARCHAR(255) | — | No | — | token_hash | Restricted |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |
| `expires_at` | TIMESTAMPTZ | — | No | — | expires_at | Internal (review) |
| `revoked_at` | TIMESTAMPTZ | — | Yes | — | revoked_at | Internal (review) |

Candidate uniqueness: token_hash.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.email_challenges

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | challenge_id | Internal (review) |
| `user_id` | UUID | FK → users | No | — | user_reference | Internal (review) |
| `code_hash` | VARCHAR(255) | — | No | — | code_hash | Restricted |
| `expires_at` | TIMESTAMPTZ | — | No | — | expires_at | Internal (review) |
| `attempts` | INTEGER | — | No | 0 | attempts | Internal (review) |
| `consumed` | BOOLEAN | — | No | false | consumed | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.kyc_profiles

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | profile_id | Internal (review) |
| `user_id` | UUID | FK → users | No | — | user_reference | Internal (review) |
| `verification_status` | VARCHAR(40) | — | No | — | verification_status | Internal (review) |
| `verified_at` | TIMESTAMPTZ | — | Yes | — | verified_at | Internal (review) |

Candidate uniqueness: user_id.

Constraints: Local FK validity and required fields; domain checks pending.

## auth_service.kyc_documents

Database: caregrid_auth_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | document_id | Internal (review) |
| `profile_id` | UUID | FK → kyc_profiles | No | — | profile_reference | Internal (review) |
| `document_type` | VARCHAR(40) | — | No | — | document_type | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.ngos

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | ngo_id | Internal (review) |
| `name` | TEXT | — | No | — | name | Confidential |
| `registration_number` | TEXT | — | No | — | registration_number | Internal (review) |
| `email` | VARCHAR(254) | — | No | — | email | Confidential |
| `phone` | VARCHAR(32) | — | No | — | phone | Confidential |
| `address` | TEXT | — | No | — | address | Confidential |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |

Candidate uniqueness: registration_number.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.ngo_profiles

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | profile_id | Internal (review) |
| `ngo_id` | UUID | FK → ngos | No | — | ngo_reference | Internal (review) |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `logo` | TEXT | — | Yes | — | logo | Internal (review) |
| `website` | TEXT | — | Yes | — | website | Internal (review) |
| `contact_person` | TEXT | — | No | — | contact_person | Internal (review) |

Candidate uniqueness: ngo_id.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.ngo_memberships

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | membership_id | Internal (review) |
| `ngo_id` | UUID | FK → ngos | No | — | ngo_reference | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference | Internal (review) |
| `designation` | TEXT | — | No | — | designation | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `joined_at` | TIMESTAMPTZ | — | No | — | joined_at | Internal (review) |

Candidate uniqueness: ngo_id, user_reference_id.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.organization_documents

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | document_id | Internal (review) |
| `document_type` | VARCHAR(40) | — | No | — | document_type | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |
| `verification_status` | VARCHAR(40) | — | No | — | verification_status | Internal (review) |
| `ngo_id` | UUID | FK → ngos | Yes | — | polymorphic owner replacement | Internal (review) |
| `service_provider_id` | UUID | FK → service_providers | Yes | — | polymorphic owner replacement | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Exactly one of NGO, ServiceProvider references is populated (XOR)..

## organization_service.registration_requests

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | request_id | Internal (review) |
| `requesting_ngo_id` | UUID | FK → ngos | Yes | — | requesting_ngo | Internal (review) |
| `applicant_type` | VARCHAR(40) | — | No | — | applicant_type | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `submitted_at` | TIMESTAMPTZ | — | No | — | submitted_at | Internal (review) |
| `reviewed_by_reference_id` | UUID | EXT → users | Yes | — | reviewed_by | Internal (review) |
| `reviewed_at` | TIMESTAMPTZ | — | Yes | — | reviewed_at | Internal (review) |
| `rejection_reason` | TEXT | — | Yes | — | rejection_reason | Internal (review) |
| `applicant_ngo_id` | UUID | FK → ngos | Yes | — | polymorphic owner replacement | Internal (review) |
| `service_provider_id` | UUID | FK → service_providers | Yes | — | polymorphic owner replacement | Internal (review) |
| `sponsor_id` | UUID | FK → sponsors | Yes | — | polymorphic owner replacement | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Exactly one of NGO, ServiceProvider, Sponsor references is populated (XOR).; Rejected status requires rejection_reason; reviewed decisions require reviewer and timestamp..

## beneficiary_service.beneficiaries

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | beneficiary_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | Yes | — | user_reference | Internal (review) |
| `ngo_id` | UUID | FK → ngos | Yes | — | ngo_reference | Internal (review) |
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

## beneficiary_service.beneficiary_applications

Database: caregrid_core_db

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

## beneficiary_service.application_documents

Database: caregrid_core_db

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

## beneficiary_service.digital_ids

Database: caregrid_core_db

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

## beneficiary_service.prescriptions

Database: caregrid_core_db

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

## organization_service.service_providers

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | provider_id | Internal (review) |
| `provider_type` | VARCHAR(40) | — | No | — | provider_type | Internal (review) |
| `name` | TEXT | — | No | — | name | Confidential |
| `contact_person` | TEXT | — | No | — | contact_person | Internal (review) |
| `email` | VARCHAR(254) | — | No | — | email | Confidential |
| `phone` | VARCHAR(32) | — | No | — | phone | Confidential |
| `address` | TEXT | — | No | — | address | Confidential |
| `registration_status` | VARCHAR(40) | — | No | — | registration_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.restaurants

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | restaurant_id | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `business_name` | TEXT | — | No | — | business_name | Confidential |
| `food_type` | VARCHAR(40) | — | No | — | food_type | Internal (review) |

Candidate uniqueness: provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.pharmacies

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | pharmacy_id | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `business_name` | TEXT | — | No | — | business_name | Confidential |
| `license_number` | TEXT | — | No | — | license_number | Internal (review) |

Candidate uniqueness: provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.laboratories

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | laboratory_id | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `lab_name` | TEXT | — | No | — | lab_name | Confidential |
| `license_number` | TEXT | — | No | — | license_number | Internal (review) |
| `lab_type` | VARCHAR(40) | — | No | — | lab_type | Internal (review) |

Candidate uniqueness: provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.ngo_provider_associations

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | association_id | Internal (review) |
| `ngo_id` | UUID | FK → ngos | No | — | ngo_reference | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `association_status` | VARCHAR(40) | — | No | — | association_status | Internal (review) |
| `registered_at` | TIMESTAMPTZ | — | No | — | registered_at | Internal (review) |

Candidate uniqueness: ngo_id, provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.sponsors

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | sponsor_id | Internal (review) |
| `full_name` | TEXT | — | No | — | full_name | Confidential |
| `organization_name` | TEXT | — | Yes | — | organization_name | Confidential |
| `email` | VARCHAR(254) | — | No | — | email | Confidential |
| `phone` | VARCHAR(32) | — | No | — | phone | Confidential |
| `sponsor_type` | VARCHAR(40) | — | No | — | sponsor_type | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## organization_service.sponsor_accounts

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | account_id | Internal (review) |
| `sponsor_id` | UUID | FK → sponsors | No | — | sponsor_reference | Internal (review) |
| `ngo_id` | UUID | FK → ngos | No | — | ngo_reference | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference | Internal (review) |
| `account_number` | TEXT | — | No | — | account_number | Internal (review) |
| `account_status` | VARCHAR(40) | — | No | — | account_status | Internal (review) |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |

Candidate uniqueness: account_number; sponsor_id, ngo_id.

Constraints: Local FK validity and required fields; domain checks pending.

## food_service.food_listings

Database: caregrid_food_db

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

## food_service.listing_statuses

Database: caregrid_food_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | status_id | Internal (review) |
| `listing_id` | UUID | FK → food_listings | No | — | listing_reference | Internal (review) |
| `previous_status` | VARCHAR(40) | — | No | — | previous_status | Internal (review) |
| `new_status` | VARCHAR(40) | — | No | — | new_status | Internal (review) |
| `changed_at` | TIMESTAMPTZ | — | No | — | changed_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## food_service.pickup_locations

Database: caregrid_food_db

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

## food_service.collection_requests

Database: caregrid_food_db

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

## food_service.pickups

Database: caregrid_food_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | pickup_id | Internal (review) |
| `request_id` | UUID | FK → collection_requests | No | — | request_reference | Internal (review) |
| `collected_quantity` | NUMERIC(14,3) | — | No | — | collected_quantity | Internal (review) |
| `collection_time` | TIMESTAMPTZ | — | No | — | collection_time | Internal (review) |
| `pickup_status` | VARCHAR(40) | — | No | — | pickup_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: collected_quantity >= 0.

## food_service.distribution_records

Database: caregrid_food_db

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

## food_service.distribution_targets

Database: caregrid_food_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | target_id | Internal (review) |
| `distribution_id` | UUID | FK → distribution_records | No | — | distribution_reference | Internal (review) |
| `beneficiary_reference_id` | UUID | EXT → beneficiaries | Yes | — | beneficiary_reference | Internal (review) |
| `recipient_group` | TEXT | — | Yes | — | recipient_group | Internal (review) |
| `allocated_quantity` | NUMERIC(14,3) | — | No | — | allocated_quantity | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: allocated_quantity >= 0.

## pharmacy_service.medicine_transactions

Database: caregrid_pharmacy_db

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

## pharmacy_service.transaction_items

Database: caregrid_pharmacy_db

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

## pharmacy_service.medicine_bills

Database: caregrid_pharmacy_db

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

## pharmacy_service.subsidy_calculations

Database: caregrid_pharmacy_db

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

## lab_service.lab_tests

Database: caregrid_lab_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | test_id | Internal (review) |
| `laboratory_reference_id` | UUID | EXT → laboratories | No | — | laboratory_reference | Internal (review) |
| `test_name` | TEXT | — | No | — | test_name | Confidential |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `availability_status` | VARCHAR(40) | — | No | — | availability_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## lab_service.test_prices

Database: caregrid_lab_db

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

## lab_service.appointment_slots

Database: caregrid_lab_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | slot_id | Internal (review) |
| `laboratory_reference_id` | UUID | EXT → laboratories | No | — | laboratory_reference | Internal (review) |
| `start_time` | TIMESTAMPTZ | — | No | — | start_time | Internal (review) |
| `end_time` | TIMESTAMPTZ | — | No | — | end_time | Internal (review) |
| `availability_status` | VARCHAR(40) | — | No | — | availability_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable..

## lab_service.lab_bookings

Database: caregrid_lab_db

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

## lab_service.medical_reports

Database: caregrid_lab_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | report_id | Internal (review) |
| `booking_id` | UUID | FK → lab_bookings | No | — | booking_reference | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `report_date` | DATE | — | No | — | report_date | Internal (review) |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## lab_service.lab_bills

Database: caregrid_lab_db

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

## finance_service.donations

Database: caregrid_finance_db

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

## finance_service.welfare_categories

Database: caregrid_finance_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | category_id | Internal (review) |
| `name` | TEXT | — | No | — | name | Confidential |
| `description` | TEXT | — | No | — | description | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## finance_service.payments

Database: caregrid_finance_db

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

## finance_service.receipts

Database: caregrid_finance_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | receipt_id | Internal (review) |
| `payment_id` | UUID | FK → payments | No | — | payment_reference | Internal (review) |
| `receipt_number` | TEXT | — | No | — | receipt_number | Internal (review) |
| `issued_at` | TIMESTAMPTZ | — | No | — | issued_at | Internal (review) |

Candidate uniqueness: receipt_number; payment_id.

Constraints: Local FK validity and required fields; domain checks pending.

## finance_service.subsidy_rules

Database: caregrid_finance_db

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

## finance_service.fund_allocations

Database: caregrid_finance_db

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

## finance_service.settlements

Database: caregrid_finance_db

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

## subscription_service.subscription_plans

Database: caregrid_core_db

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

## subscription_service.ngo_subscriptions

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | subscription_id | Internal (review) |
| `ngo_id` | UUID | FK → ngos | No | — | ngo_reference | Internal (review) |
| `plan_id` | UUID | FK → subscription_plans | No | — | plan_reference | Internal (review) |
| `start_date` | DATE | — | No | — | start_date | Internal (review) |
| `expiry_date` | DATE | — | No | — | expiry_date | Internal (review) |
| `subscription_status` | VARCHAR(40) | — | No | — | subscription_status | Internal (review) |
| `purchased_price` | NUMERIC(14,2) | — | Yes | — | Proposed refinement | Internal (review) |
| `currency` | CHAR(3) | — | No | — | Proposed refinement | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable.; purchased_price >= 0.

## subscription_service.trials

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | trial_id | Internal (review) |
| `subscription_id` | UUID | FK → ngo_subscriptions | No | — | subscription_reference | Internal (review) |
| `trial_start_date` | DATE | — | No | — | trial_start_date | Internal (review) |
| `trial_end_date` | DATE | — | No | — | trial_end_date | Internal (review) |
| `beneficiary_limit` | INTEGER | — | No | — | beneficiary_limit | Internal (review) |

Candidate uniqueness: subscription_id.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable..

## subscription_service.subscription_histories

Database: caregrid_core_db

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

## notification_service.notifications

Database: caregrid_notification_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | notification_id | Internal (review) |
| `recipient_reference_id` | UUID | EXT → users | No | — | recipient_reference | Internal (review) |
| `template_id` | UUID | FK → notification_templates | Yes | — | template_reference | Internal (review) |
| `title` | TEXT | — | No | — | title | Internal (review) |
| `message` | TEXT | — | No | — | message | Internal (review) |
| `event_reference` | TEXT | — | No | — | event_reference | Internal (review) |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |
| `read_at` | TIMESTAMPTZ | — | Yes | — | read_at | Internal (review) |
| `delivery_status` | VARCHAR(40) | — | No | — | delivery_status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## notification_service.notification_templates

Database: caregrid_notification_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | template_id | Internal (review) |
| `event_type` | VARCHAR(40) | — | No | — | event_type | Internal (review) |
| `title_template` | TEXT | — | No | — | title_template | Internal (review) |
| `message_template` | TEXT | — | No | — | message_template | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## notification_service.device_tokens

Database: caregrid_notification_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | token_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference | Internal (review) |
| `device_token` | TEXT | — | No | — | device_token | Restricted |
| `device_type` | VARCHAR(40) | — | No | — | device_type | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `updated_at` | TIMESTAMPTZ | — | No | — | updated_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## feedback_service.complaints

Database: caregrid_feedback_db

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

## feedback_service.complaint_responses

Database: caregrid_feedback_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | response_id | Internal (review) |
| `complaint_id` | UUID | FK → complaints | No | — | complaint_reference | Internal (review) |
| `responder_reference_id` | UUID | EXT → users | No | — | responder_reference | Internal (review) |
| `response_text` | TEXT | — | No | — | response_text | Internal (review) |
| `responded_at` | TIMESTAMPTZ | — | No | — | responded_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## feedback_service.feedbacks

Database: caregrid_feedback_db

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

## feedback_service.ratings

Database: caregrid_feedback_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | rating_id | Internal (review) |
| `feedback_id` | UUID | FK → feedbacks | No | — | feedback_reference | Internal (review) |
| `score` | INTEGER | — | No | — | score | Internal (review) |
| `criteria` | TEXT | — | No | — | criteria | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## admin_service.activity_logs

Database: caregrid_admin_db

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

## admin_service.audit_logs

Database: caregrid_admin_db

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

## admin_service.transaction_logs

Database: caregrid_admin_db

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

## admin_service.reports

Database: caregrid_admin_db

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

## ai_service.food_demand_predictions

Database: pending AI persistence

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | prediction_id | Internal (review) |
| `ngo_reference_id` | UUID | EXT → ngos | Yes | — | ngo_reference | Internal (review) |
| `location` | TEXT | — | No | — | location | Internal (review) |
| `prediction_date` | DATE | — | No | — | prediction_date | Internal (review) |
| `predicted_quantity` | NUMERIC(14,3) | — | No | — | predicted_quantity | Internal (review) |
| `confidence` | NUMERIC(5,2) | — | No | — | confidence | Internal (review) |
| `generated_at` | TIMESTAMPTZ | — | No | — | generated_at | Internal (review) |
| `period_start` | DATE | — | No | — | Proposed refinement | Internal (review) |
| `period_end` | DATE | — | No | — | Proposed refinement | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: End/expiry must follow start/effective date; nullable end means open-ended where applicable.; predicted_quantity >= 0; confidence >= 0 and <= 100.

## ai_service.ocr_results

Database: pending AI persistence

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | result_id | Internal (review) |
| `prescription_reference_id` | UUID | EXT → prescriptions | No | — | prescription_reference | Restricted |
| `extracted_text` | TEXT | — | No | — | extracted_text | Restricted |
| `confidence` | NUMERIC(5,2) | — | No | — | confidence | Internal (review) |
| `processing_status` | VARCHAR(40) | — | No | — | processing_status | Internal (review) |
| `processed_at` | TIMESTAMPTZ | — | No | — | processed_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: confidence >= 0 and <= 100.

## ai_service.chat_sessions

Database: pending AI persistence

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | session_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference | Internal (review) |
| `started_at` | TIMESTAMPTZ | — | No | — | started_at | Internal (review) |
| `ended_at` | TIMESTAMPTZ | — | Yes | — | ended_at | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## ai_service.chat_messages

Database: pending AI persistence

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | message_id | Internal (review) |
| `session_id` | UUID | FK → chat_sessions | No | — | session_reference | Internal (review) |
| `sender_type` | VARCHAR(40) | — | No | — | sender_type | Internal (review) |
| `content` | TEXT | — | No | — | content | Confidential |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## ai_service.knowledge_documents

Database: pending AI persistence

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | document_id | Internal (review) |
| `title` | TEXT | — | No | — | title | Internal (review) |
| `source_reference` | TEXT | — | No | — | source_reference | Internal (review) |
| `content_reference` | TEXT | — | No | — | content_reference | Confidential |
| `version` | TEXT | — | No | — | version | Internal (review) |
| `indexed_at` | TIMESTAMPTZ | — | No | — | indexed_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## ai_service.chat_source_references

Database: pending AI persistence

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | reference_id | Internal (review) |
| `message_id` | UUID | FK → chat_messages | No | — | message_reference | Internal (review) |
| `document_id` | UUID | FK → knowledge_documents | No | — | document_reference | Internal (review) |
| `excerpt` | TEXT | — | No | — | excerpt | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## beneficiary_service.beneficiary_ngo_histories

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | id | Internal (review) |
| `beneficiary_id` | UUID | FK → beneficiaries | No | — | beneficiary_id | Internal (review) |
| `ngo_id` | UUID | FK → ngos | No | — | ngo_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference_id | Internal (review) |
| `start_at` | TIMESTAMPTZ | — | No | — | start_at | Internal (review) |
| `end_at` | TIMESTAMPTZ | — | Yes | — | end_at | Internal (review) |
| `transfer_reason` | TEXT | — | No | — | transfer_reason | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Non-overlapping ownership periods per beneficiary; one open period; current owner synchronized transactionally..

## organization_service.provider_memberships

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | id | Internal (review) |
| `service_provider_id` | UUID | FK → service_providers | No | — | service_provider_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference_id | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `joined_at` | TIMESTAMPTZ | — | No | — | joined_at | Internal (review) |

Candidate uniqueness: service_provider_id, user_reference_id.

Constraints: Local FK validity and required fields; domain checks pending.

## subscription_service.trial_registrations

Database: caregrid_core_db

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | id | Internal (review) |
| `trial_id` | UUID | FK → trials | No | — | trial_id | Internal (review) |
| `beneficiary_id` | UUID | FK → beneficiaries | No | — | beneficiary_id | Internal (review) |
| `registered_at` | TIMESTAMPTZ | — | No | — | registered_at | Internal (review) |

Candidate uniqueness: trial_id, beneficiary_id.

Constraints: Local FK validity and required fields; domain checks pending.

## finance_service.volunteer_contributions

Database: caregrid_finance_db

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

