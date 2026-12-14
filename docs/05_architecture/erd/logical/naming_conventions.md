# Naming conventions

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

New tables plural snake_case; columns singular snake_case; Django classes PascalCase; PK id; local FK entity_id; external entity_reference_id; constraint prefixes pk_, fk_, uq_, ck_; index idx_ (Django explicit index names max 30 characters); PostgreSQL identifiers max 63 bytes. UTC timestamps _at; calendar dates _date; monetary NUMERIC; environment variables uppercase. Existing migration names and columns take precedence.
