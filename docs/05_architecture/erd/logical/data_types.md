# PostgreSQL data types

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

| Type | Purpose |
|---|---|
| UUID | New identifiers and references |
| TEXT | Descriptive fields; length limits at validation layer pending |
| VARCHAR(n) | Bounded codes, status and email |
| NUMERIC(14,2) | Money; precision provisional |
| NUMERIC(14,3) | Quantities with unit |
| NUMERIC(5,2) | Percent/confidence 0–100 |
| DATE | Calendar date |
| TIMESTAMPTZ | UTC-aware events |
| BOOLEAN | Binary flags |
| INTEGER | Counts |
| JSONB | Audit payload, not relational lists |
| INET | Optional audit IP |
| CHAR(3) | Currency code |

NULL means absent/unknown, not empty string. Existing mobile types are exceptions. Validate timezone, precision, rounding, status enums, maximum text lengths and encryption before implementation.
