# CareGrid S2-02 logical design

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

75 proposed tables (including four candidate extensions), plus three existing mobile migration models documented separately. 114 typed relationship references.

![Logical ERD](caregrid_logical_erd.png)

[Scalable SVG](caregrid_logical_erd.svg) | [Editable Graphviz](caregrid_logical_erd.dot) | [Data dictionary](../../data_dictionary/README.md)

- [data_types.md](./data_types.md)
- [database_service_mapping.md](./database_service_mapping.md)
- [indexing_strategy.md](./indexing_strategy.md)
- [integrity_constraints.md](./integrity_constraints.md)
- [naming_conventions.md](./naming_conventions.md)
- [normalization.md](./normalization.md)
- [primary_foreign_keys.md](./primary_foreign_keys.md)
- [relational_schema.md](./relational_schema.md)
- [requirements_traceability.md](./requirements_traceability.md)
- [schema_design_decisions.md](./schema_design_decisions.md)

Review gates: approve business assumptions; reconcile S2-01; verify exact mobile migration and Sprint 2 backlog; validate every candidate key, nullable field, status and external reference; inspect diagram; approve before S2-03. No database or Django changes included.
