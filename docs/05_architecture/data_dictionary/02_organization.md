# Organization data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_core_db

## ngos — NGO

Represents a registered welfare organization.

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

## ngo_profiles — NGOProfile

Maintains additional organization information.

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

## ngo_memberships — NGOMembership

Associates authorized users with an NGO.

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

## organization_documents — OrganizationDocument

Maintains organization registration documents.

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

## registration_requests — RegistrationRequest

Records organization and provider approval requests.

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

## service_providers — ServiceProvider

Represents common service provider information.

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

## restaurants — Restaurant

Represents a food donation provider.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | restaurant_id | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `business_name` | TEXT | — | No | — | business_name | Confidential |
| `food_type` | VARCHAR(40) | — | No | — | food_type | Internal (review) |

Candidate uniqueness: provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## pharmacies — Pharmacy

Represents a subsidized medicine provider.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | pharmacy_id | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `business_name` | TEXT | — | No | — | business_name | Confidential |
| `license_number` | TEXT | — | No | — | license_number | Internal (review) |

Candidate uniqueness: provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## laboratories — Laboratory

Represents a diagnostic laboratory.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | laboratory_id | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `lab_name` | TEXT | — | No | — | lab_name | Confidential |
| `license_number` | TEXT | — | No | — | license_number | Internal (review) |
| `lab_type` | VARCHAR(40) | — | No | — | lab_type | Internal (review) |

Candidate uniqueness: provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## ngo_provider_associations — NGOProviderAssociation

Associates NGOs with their registered service providers.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | association_id | Internal (review) |
| `ngo_id` | UUID | FK → ngos | No | — | ngo_reference | Internal (review) |
| `provider_id` | UUID | FK → service_providers | No | — | provider_reference | Internal (review) |
| `association_status` | VARCHAR(40) | — | No | — | association_status | Internal (review) |
| `registered_at` | TIMESTAMPTZ | — | No | — | registered_at | Internal (review) |

Candidate uniqueness: ngo_id, provider_id.

Constraints: Local FK validity and required fields; domain checks pending.

## sponsors — Sponsor

Represents an individual or organizational sponsor.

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

## sponsor_accounts — SponsorAccount

Represents a sponsor portal account associated with an NGO.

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

## provider_memberships — ProviderMembership

Proposed provider portal access

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | id | Internal (review) |
| `service_provider_id` | UUID | FK → service_providers | No | — | service_provider_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference_id | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |
| `joined_at` | TIMESTAMPTZ | — | No | — | joined_at | Internal (review) |

Candidate uniqueness: service_provider_id, user_reference_id.

Constraints: Local FK validity and required fields; domain checks pending.

