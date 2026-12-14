# Authentication data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_auth_db

## users — User

Represents an authenticated system user.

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

## roles — Role

Defines system access roles.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | role_id | Internal (review) |
| `name` | TEXT | — | No | — | name | Confidential |
| `description` | TEXT | — | No | — | description | Internal (review) |

Candidate uniqueness: name.

Constraints: Local FK validity and required fields; domain checks pending.

## permissions — Permission

Defines authorized system operations.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | permission_id | Internal (review) |
| `code` | TEXT | — | No | — | code | Internal (review) |
| `description` | TEXT | — | No | — | description | Internal (review) |

Candidate uniqueness: code.

Constraints: Local FK validity and required fields; domain checks pending.

## user_roles — UserRole

Associates users with roles.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | assignment_id | Internal (review) |
| `user_id` | UUID | FK → users | No | — | user_reference | Internal (review) |
| `role_id` | UUID | FK → roles | No | — | role_reference | Internal (review) |
| `assigned_at` | TIMESTAMPTZ | — | No | — | assigned_at | Internal (review) |

Candidate uniqueness: user_id, role_id.

Constraints: Local FK validity and required fields; domain checks pending.

## role_permissions — RolePermission

Associates roles with permissions.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | assignment_id | Internal (review) |
| `role_id` | UUID | FK → roles | No | — | role_reference | Internal (review) |
| `permission_id` | UUID | FK → permissions | No | — | permission_reference | Internal (review) |

Candidate uniqueness: role_id, permission_id.

Constraints: Local FK validity and required fields; domain checks pending.

## login_sessions — LoginSession

Maintains authentication sessions.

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

## email_challenges — EmailChallenge

Supports secure email verification.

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

## kyc_profiles — KYCProfile

Maintains identity verification information.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | profile_id | Internal (review) |
| `user_id` | UUID | FK → users | No | — | user_reference | Internal (review) |
| `verification_status` | VARCHAR(40) | — | No | — | verification_status | Internal (review) |
| `verified_at` | TIMESTAMPTZ | — | Yes | — | verified_at | Internal (review) |

Candidate uniqueness: user_id.

Constraints: Local FK validity and required fields; domain checks pending.

## kyc_documents — KYCDocument

Maintains supporting identity documents.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | document_id | Internal (review) |
| `profile_id` | UUID | FK → kyc_profiles | No | — | profile_reference | Internal (review) |
| `document_type` | VARCHAR(40) | — | No | — | document_type | Internal (review) |
| `storage_reference` | TEXT | — | No | — | storage_reference | Restricted |
| `uploaded_at` | TIMESTAMPTZ | — | No | — | uploaded_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

