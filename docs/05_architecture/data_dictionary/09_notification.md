# Notification data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: caregrid_notification_db

## notifications — Notification

Maintains system notifications.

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

## notification_templates — NotificationTemplate

Defines reusable notification content.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | template_id | Internal (review) |
| `event_type` | VARCHAR(40) | — | No | — | event_type | Internal (review) |
| `title_template` | TEXT | — | No | — | title_template | Internal (review) |
| `message_template` | TEXT | — | No | — | message_template | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## device_tokens — DeviceToken

Supports mobile notification delivery.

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

