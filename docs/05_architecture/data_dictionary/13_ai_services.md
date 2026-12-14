# Ai Services data dictionary

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Database: pending AI persistence

## food_demand_predictions — FoodDemandPrediction

Stores food demand prediction results.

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

## ocr_results — OCRResult

Maintains extracted prescription information.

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

## chat_sessions — ChatSession

Represents AI assistant conversations.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | session_id | Internal (review) |
| `user_reference_id` | UUID | EXT → users | No | — | user_reference | Internal (review) |
| `started_at` | TIMESTAMPTZ | — | No | — | started_at | Internal (review) |
| `ended_at` | TIMESTAMPTZ | — | Yes | — | ended_at | Internal (review) |
| `status` | VARCHAR(40) | — | No | — | status | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## chat_messages — ChatMessage

Maintains individual conversation messages.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | message_id | Internal (review) |
| `session_id` | UUID | FK → chat_sessions | No | — | session_reference | Internal (review) |
| `sender_type` | VARCHAR(40) | — | No | — | sender_type | Internal (review) |
| `content` | TEXT | — | No | — | content | Confidential |
| `created_at` | TIMESTAMPTZ | — | No | — | created_at | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

## knowledge_documents — KnowledgeDocument

Represents chatbot knowledge sources.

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

## chat_source_references — ChatSourceReference

Associates generated responses with supporting knowledge sources.

| Column | PostgreSQL type | Key | Nullable | Default | Source / purpose | Sensitivity |
|---|---|---|---|---|---|---|
| `id` | UUID | PK | No | Application UUID | reference_id | Internal (review) |
| `message_id` | UUID | FK → chat_messages | No | — | message_reference | Internal (review) |
| `document_id` | UUID | FK → knowledge_documents | No | — | document_reference | Internal (review) |
| `excerpt` | TEXT | — | No | — | excerpt | Internal (review) |

Candidate uniqueness: PK only; review business keys.

Constraints: Local FK validity and required fields; domain checks pending.

