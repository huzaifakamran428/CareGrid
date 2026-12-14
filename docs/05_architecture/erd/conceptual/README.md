# CareGrid — Complete System Conceptual ERD

## 1. Project Information

| Property | Details |
|---|---|
| Project Name | CareGrid |
| Project Type | Final Year Project |
| Sprint | Sprint 2 |
| Jira Task | S2-01 |
| Task Name | Complete System ERD (Conceptual Design) |
| Working Branch | feature/database |
| Design Level | Conceptual Database Design |
| Database Engine | PostgreSQL |
| Backend Framework | Django and FastAPI |
| Version | 1.0 |
| Status | Draft — Pending Final Validation |

## 2. Introduction

CareGrid is an integrated welfare management platform designed to connect beneficiaries, NGOs, restaurants, pharmacies, laboratories, sponsors, donors and system administrators.

The platform supports beneficiary registration, Digital ID management, food donation and redistribution, subsidized healthcare, financial contributions, NGO licensing, administrative monitoring and AI-assisted services.

The conceptual Entity Relationship Diagram represents the complete business data structure of CareGrid independently of physical database implementation.

## 3. Objectives

The objectives of the conceptual database design are to:

- Identify the major entities required across all CareGrid modules.
- Define the relevant business attributes of each entity.
- Establish relationships between entities.
- Define relationship cardinalities and optionality.
- Establish NGO ownership and organizational boundaries.
- Identify data integrity and security requirements.
- Support the existing microservice architecture.
- Provide a foundation for relational schema development.
- Support future PostgreSQL implementation.
- Maintain compatibility with existing database migrations.

## 4. Conceptual ERD

![CareGrid Complete System Conceptual ERD](./caregrid_conceptual_erd.png)

**Figure 1: CareGrid Complete System Conceptual Entity Relationship Diagram**

The diagram represents the proposed entities and business relationships across the complete CareGrid platform. It identifies the major data domains, organizational ownership relationships and interactions between welfare service modules.

The diagram must be reviewed against the entity inventory and relationship specification before final approval.

## 5. System Scope

The conceptual design covers the following business domains:

| Domain | Description |
|---|---|
| Authentication and Access Management | User accounts, roles, permissions and authentication sessions |
| NGO Management | Organization registration, membership and ownership |
| Beneficiary Management | Applications, personal records and supporting documents |
| Digital ID Management | Beneficiary identification, issuance and status |
| Service Provider Management | Restaurants, pharmacies and laboratories |
| Sponsor Management | Sponsor profiles and NGO-associated accounts |
| Food Donation | Restaurant food listings and availability |
| Food Collection and Redistribution | Collection requests, pickups and distribution |
| Subsidized Medicine | Medicine transactions, subsidies and bills |
| Subsidized Laboratory Services | Tests, appointments, reports and bills |
| Financial Management | Donations, payments, receipts, allocations and settlements |
| NGO Licensing | Trial periods, subscription plans and renewals |
| Notifications | User notifications and delivery information |
| Complaints and Feedback | Complaints, responses, feedback and ratings |
| Administration and Audit | Activity records, audit records and reporting |
| AI-Assisted Services | Food demand prediction, prescription OCR and RAG chatbot |

## 6. Documentation Structure

| File | Description |
|---|---|
| [caregrid_conceptual_erd.png](./caregrid_conceptual_erd.png) | Visual representation of the conceptual data model |
| [entity_inventory.md](./entity_inventory.md) | Complete proposed entity inventory and business attributes |
| [business_rules.md](./business_rules.md) | Business constraints, eligibility requirements and integrity rules |
| [entity_relationships.md](./entity_relationships.md) | Relationships, cardinalities, optionality and NGO ownership |
| [design_decisions.md](./design_decisions.md) | Architectural decisions, alternatives, rationale and identified risks |
| README.md | Overview, scope, documentation guide and acceptance checklist |

## 7. ERD Notation

The conceptual design uses the following relationship notation:

| Notation | Meaning |
|---|---|
| Entity | A distinguishable business object |
| Attribute | A business property associated with an entity |
| Relationship | An association between entities |
| 1 | Exactly one |
| 0..1 | Zero or one |
| 0..* | Zero or many |
| 1..* | One or many |
| 1:1 | One-to-one relationship |
| 1:N | One-to-many relationship |
| M:N | Many-to-many relationship |
| ISA | Generalization or specialization |

Physical primary keys, foreign keys, PostgreSQL data types and indexes will be formally defined during logical database design.

## 8. Architectural Overview

CareGrid follows a domain-oriented backend architecture with separate services responsible for different business capabilities.

The proposed authoritative data domains are:

- Authentication Service.
- Organization Service.
- Beneficiary Service.
- Food Service.
- Pharmacy Service.
- Laboratory Service.
- Finance Service.
- Subscription Service.
- Notification Service.
- Feedback Service.
- Administration Service.

The existing mobile service and AI services are also considered within the overall conceptual architecture.

Conceptual relationships may span multiple services. These relationships do not automatically imply physical foreign keys between independent service databases.

## 9. NGO Ownership Model

NGO ownership is a central requirement of the CareGrid database architecture.

An NGO may manage:

- Authorized NGO members.
- Registered beneficiaries.
- Beneficiary applications and documents.
- Beneficiary Digital IDs.
- Associated restaurants, pharmacies and laboratories.
- Sponsor accounts.
- Food collection and redistribution records.
- Relevant financial allocations.
- Subscription and licensing records.
- Organization activity and audit records.

Organization ownership must remain identifiable through direct or indirect relationships.

Backend authorization must enforce NGO-specific access restrictions. Entity relationships alone do not provide complete access control.

## 10. Database Design Principles

The conceptual design follows these principles:

1. Clear domain ownership.
2. Stable entity identification.
3. Relational data integrity.
4. Reduced unnecessary data duplication.
5. NGO-level data isolation.
6. Secure handling of sensitive information.
7. Historical transaction traceability.
8. Maintainable entity relationships.
9. Compatibility with existing migrations.
10. Separation of authoritative and AI-generated information.
11. Support for concurrent operations.
12. Scalability and future extensibility.

## 11. Existing Migration Compatibility

The feature/database branch contains an existing mobile service migration:

backend/services/mobile_service/mobile_api/migrations/0001_initial.py

The migration defines three models:

- Beneficiary.
- EmailChallenge.
- MobileSession.

The conceptual design considers these existing entities while proposing a separate authoritative beneficiary and Digital ID structure.

The existing migration must remain unchanged.

Future changes must preserve migration history and use compatible subsequent migrations.

The missing corresponding mobile model definitions and service integration requirements must be addressed before mobile database implementation.

## 12. Sprint 2 Database Deliverables

### S2-01 — Complete System ERD

Deliverables:

- Conceptual entity inventory.
- Business attributes.
- Business rules.
- Entity relationships.
- Cardinality and optionality specification.
- NGO ownership model.
- Conceptual ERD.
- Architecture design decisions.

### S2-02 — Relational Schema, Normalization and Data Dictionary

Planned deliverables:

- Logical ERD.
- Relational schema.
- Primary key definitions.
- Foreign key definitions.
- Attribute data types.
- Integrity constraints.
- Normalization analysis.
- Complete data dictionary.
- Service database ownership mapping.

### S2-03 — PostgreSQL Setup, Django Models and Migrations

Planned deliverables:

- PostgreSQL development configuration.
- Database connectivity.
- NGO-related Django models.
- Beneficiary and Digital ID models.
- Provider and sponsor associations.
- Licensing and activity records.
- Database constraints and indexes.
- Django migrations.
- Synthetic seed data.
- Migration and integrity testing.

The conceptual design covers the complete CareGrid system. Physical implementation during Sprint 2 is restricted to the assigned database development scope.

## 13. Acceptance Criteria Checklist

### Conceptual Documentation

- [x] Identify major entities across CareGrid business domains.
- [x] Draft business attributes for identified entities.
- [x] Draft conceptual business rules.
- [x] Draft entity relationships.
- [x] Define proposed cardinalities and optionality.
- [x] Document NGO ownership relationships.
- [x] Document provider and sponsor associations.
- [x] Document architectural decisions.
- [x] Consider existing mobile migration compatibility.
- [x] Prepare conceptual ERD documentation.

### Final Validation

- [ ] Verify that all required entities appear in the ERD.
- [ ] Verify all relationship endpoints.
- [ ] Verify cardinalities and optionality.
- [ ] Verify NGO ownership paths.
- [ ] Verify consistency between the ERD and entity inventory.
- [ ] Verify consistency between relationships and business rules.
- [ ] Verify coverage against the complete product backlog.
- [ ] Resolve or formally document outstanding design decisions.
- [ ] Obtain appropriate team or supervisor approval.
- [ ] Commit approved conceptual documentation to feature/database.

## 14. Outstanding Design Decisions

The following decisions remain subject to review:

- Global or NGO-scoped CNIC uniqueness.
- Beneficiary transfer between NGOs.
- Digital ID reissuance and historical records.
- Trial duration of 30 days versus one calendar month.
- Beneficiary counting policy during trial periods.
- Multiple NGO-provider associations.
- Multiple NGO-sponsor associations.
- Service-specific database topology.
- UUID and existing integer identifier compatibility.
- Mobile beneficiary data synchronization.
- Activity and audit record separation.
- Document storage and retention policies.
- Financial settlement structure.

These decisions must be resolved before implementing the affected physical database constraints.

## 15. Development and Security Policy

All assigned database work must remain on the feature/database branch.

The following must not be committed as part of database documentation:

- Database passwords.
- Production credentials.
- Environment secrets.
- Real beneficiary personal information.
- Real medical records.
- Unrelated frontend changes.
- Generated Android build files.
- Local development configuration files.

Synthetic data must be used for development and database testing.

Existing migrations must not be rewritten without an approved migration strategy.

## 16. Reference Materials

The design is based on the following project materials and technical findings:

- CareGrid Product Backlog.
- CareGrid Sprint 1 Class Diagram.
- CareGrid Sprint 2 Class Diagram.
- CareGrid Sprint 2 task requirements.
- Existing CareGrid backend service structure.
- Existing mobile service migration.
- PostgreSQL development environment.
- Conceptual database design principles.

## 17. Version History

| Version | Date | Description |
|---|---|---|
| 0.1 | December 13, 2026 | Initial conceptual ERD and entity identification |
| 0.2 | December 13, 2026 | Business rules and relationship documentation |
| 0.3 | December 13, 2026 | Architectural decisions and ownership documentation |
| 1.0 | Pending approval | Validated conceptual database design |

## 18. Conclusion

The CareGrid conceptual database design establishes the proposed business data structure for the complete welfare management platform.

It provides a documented foundation for relational schema development, normalization, data dictionary preparation and PostgreSQL implementation.

Final conceptual approval is required before proceeding with physical database development.
