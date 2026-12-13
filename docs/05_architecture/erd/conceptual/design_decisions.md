# CareGrid — Database Architecture and Design Decisions

## 1. Document Information

| Property | Details |
|---|---|
| Project | CareGrid |
| Sprint | Sprint 2 |
| Jira Task | S2-01 |
| Working Branch | feature/database |
| Design Level | Conceptual Database Design |
| Version | 1.0 |
| Status | Draft for Review |

## 2. Purpose

This document records the proposed architectural and database design decisions for the CareGrid welfare management platform.

It explains the rationale behind entity separation, data ownership, security, scalability, maintainability, referential integrity and compatibility with existing database migrations.

These decisions provide the foundation for S2-02 and S2-03.

## 3. Architecture Decision Record Summary

| Decision ID | Design Decision | Status |
|---|---|---|
| ADR-DB-01 | Domain-oriented database architecture | Proposed |
| ADR-DB-02 | PostgreSQL as the relational database engine | Selected |
| ADR-DB-03 | Service-specific database ownership | Proposed |
| ADR-DB-04 | Stable entity identifiers | Proposed |
| ADR-DB-05 | NGO-based data ownership | Required |
| ADR-DB-06 | Centralized identity and role management | Proposed |
| ADR-DB-07 | Separate beneficiary and Digital ID entities | Proposed |
| ADR-DB-08 | Service provider specialization | Proposed |
| ADR-DB-09 | Associative entities for complex relationships | Proposed |
| ADR-DB-10 | Third Normal Form normalization | Proposed |
| ADR-DB-11 | Historical subscription records | Proposed |
| ADR-DB-12 | Activity and audit record separation | Proposed |
| ADR-DB-13 | External document storage | Proposed |
| ADR-DB-14 | Record archival and controlled deletion | Proposed |
| ADR-DB-15 | Financial transaction integrity | Required |
| ADR-DB-16 | Database indexing strategy | Required |
| ADR-DB-17 | Migration compatibility | Required |
| ADR-DB-18 | Synthetic development data | Required |
| ADR-DB-19 | Database security and privacy | Required |
| ADR-DB-20 | Mobile service data synchronization | Proposed |
| ADR-DB-21 | Transaction and concurrency management | Proposed |
| ADR-DB-22 | Database backup and recovery | Proposed |
| ADR-DB-23 | Separation of AI-generated and verified records | Proposed |

## 4. Detailed Architecture Decisions

### ADR-DB-01 — Domain-Oriented Database Architecture

**Context:** CareGrid contains multiple business domains, including beneficiary management, food donation, healthcare, finance, licensing and administration.

**Decision:** Organize persistent entities according to their respective business domains and existing microservice structure.

**Alternative:** Maintain all entities within a single monolithic application database.

**Rationale:**

- Aligns with the existing repository architecture.
- Establishes clearer development responsibilities.
- Reduces unnecessary coupling between modules.
- Supports independent service development.

**Consequences:** Cross-service workflows require explicit integration and consistency mechanisms.

### ADR-DB-02 — PostgreSQL Database Engine

**Context:** CareGrid requires reliable relational storage for sensitive identity, financial and welfare information.

**Decision:** Use PostgreSQL for the planned relational backend database implementation.

**Alternatives:** MySQL, SQLite and document-oriented databases.

**Rationale:**

- Supports ACID transactions.
- Provides strong relational integrity.
- Supports advanced constraints and indexing.
- Integrates with Django ORM.
- Supports JSONB and optional extensions for specialized requirements.

**Consequences:** PostgreSQL configuration, database credentials, backups and dependency compatibility must be maintained.

The development environment currently uses PostgreSQL 19.0 on port 5433. Compatibility with the project dependencies must be verified during S2-03.

### ADR-DB-03 — Service-Specific Database Ownership

**Context:** The existing CareGrid backend is organized into multiple microservices.

**Decision:** Assign authoritative ownership of each entity to its corresponding business service. Independent service databases are the proposed target architecture.

**Alternative:** Allow all services to directly access a shared database schema.

**Rationale:**

- Prevents conflicting ownership of records.
- Reduces direct dependencies between services.
- Supports independent migrations.
- Establishes clearer service boundaries.

**Consequences:** Cross-service relationships must use stable identifiers and approved integration mechanisms instead of unrestricted cross-database foreign keys.

The exact physical database topology will be finalized during S2-02.

### ADR-DB-04 — Stable Entity Identifiers

**Context:** CareGrid entities may be referenced by multiple services.

**Decision:** Every persistent entity must have a stable, unique identifier. UUIDs are proposed for newly designed cross-service entities.

**Alternative:** Use sequential integer identifiers for all entities.

**Rationale:**

- Supports distributed identifier generation.
- Reduces identifier collision risks across services.
- Provides stable external references.

**Consequences:** UUIDs require more storage than standard integer identifiers.

Existing BigAutoField identifiers in the mobile migration must remain compatible. A blanket primary-key conversion is not required.

### ADR-DB-05 — NGO-Based Data Ownership

**Context:** Multiple NGOs operate independently within CareGrid.

**Decision:** Every NGO-scoped record must have an identifiable direct or indirect ownership relationship with its respective NGO.

**Alternative:** Maintain organization-independent records without explicit ownership.

**Rationale:**

- Supports organization-level data isolation.
- Enables NGO-specific reporting.
- Supports beneficiary and provider management.
- Establishes accountability for organizational activities.

**Consequences:** Backend authorization must validate organization ownership. Database relationships alone do not enforce complete access isolation.

### ADR-DB-06 — Centralized Identity and Role Management

**Context:** CareGrid supports multiple user roles and access permissions.

**Decision:** Maintain a common authoritative identity model with role and permission associations.

**Alternative:** Maintain independent user credential tables for every business module.

**Rationale:**

- Reduces duplicated authentication information.
- Supports consistent account management.
- Enables role-based access control.
- Simplifies account activation and suspension.

**Consequences:** Services require a trusted mechanism for validating user identities and permissions.

The existing mobile authentication implementation must be considered before introducing centralized identity integration.

### ADR-DB-07 — Separate Beneficiary and Digital ID Entities

**Context:** Beneficiary information and Digital ID information have different business lifecycles.

**Decision:** Represent Beneficiary and DigitalID as separate conceptual entities.

**Alternative:** Store all Digital ID attributes directly within the Beneficiary entity.

**Rationale:**

- Separates personal information from identification card information.
- Supports independent Digital ID status management.
- Supports issuance, blocking and reactivation.
- Allows future card history requirements to be accommodated.

**Consequences:** Additional relationships and synchronization mechanisms may be required.

The current mobile migration stores Digital ID attributes directly inside Beneficiary. That migration will remain unchanged.

Whether multiple historical Digital ID records are required remains subject to approval.

### ADR-DB-08 — Service Provider Specialization

**Context:** Restaurants, pharmacies and laboratories share common organizational information but perform different welfare services.

**Decision:** Introduce ServiceProvider as a conceptual supertype with Restaurant, Pharmacy and Laboratory specializations.

**Alternative:** Maintain three completely independent provider entities.

**Rationale:**

- Reduces duplication of common business attributes.
- Establishes consistent provider identification.
- Simplifies common registration and financial relationships.
- Retains provider-specific attributes.

**Consequences:** The logical design must determine an appropriate relational mapping strategy for specialization.

### ADR-DB-09 — Associative Entities

**Context:** Several CareGrid business relationships may involve multiple participating entities.

**Decision:** Introduce associative entities where many-to-many relationships or relationship-specific attributes are required.

**Examples:**

- UserRole.
- RolePermission.
- NGOMembership.
- NGOProviderAssociation.
- SponsorAccount.
- ChatSourceReference.

**Alternative:** Store multiple identifiers in a single attribute or duplicate entity records.

**Rationale:**

- Supports normalization.
- Preserves relationship-specific information.
- Enables uniqueness constraints.
- Improves relationship traceability.

**Consequences:** Additional entities and joins may be required.

### ADR-DB-10 — Database Normalization

**Context:** CareGrid contains repeated organizational, beneficiary and financial information.

**Decision:** Target Third Normal Form for the authoritative relational schema.

**Alternative:** Use extensively denormalized tables.

**Rationale:**

- Reduces unnecessary data duplication.
- Prevents insertion, update and deletion anomalies.
- Improves consistency.
- Simplifies long-term maintenance.

**Consequences:** Some queries may require additional joins.

Controlled denormalization may be introduced for historical snapshots, reporting or service-specific projections when justified.

Detailed functional dependencies and normalization analysis belong to S2-02.

### ADR-DB-11 — Historical Subscription Records

**Context:** NGOs may receive trial access, purchase annual licenses and renew subscriptions.

**Decision:** Maintain separate subscription plans, NGO subscription periods and relevant subscription history.

**Alternative:** Store only the current license status and expiry date directly in NGO.

**Rationale:**

- Preserves historical license information.
- Supports renewal tracking.
- Supports configurable subscription pricing.
- Enables administrative reporting.

**Consequences:** Active subscription status must be determined consistently from subscription records and applicable business rules.

The distinction between a 30-day trial and one calendar month remains unresolved.

### ADR-DB-12 — Activity and Audit Records

**Context:** CareGrid requires operational history and accountability for sensitive administrative actions.

**Decision:** Distinguish operational activity records from security-sensitive audit records at the conceptual level.

**Alternative:** Maintain a single generic logging entity.

**Rationale:**

- Separates operational reporting from accountability requirements.
- Supports different access and retention policies.
- Improves administrative traceability.
- Supports investigation of unauthorized or unexpected changes.

**Consequences:** Separate records may increase storage requirements.

The final decision to implement separate physical tables or a unified event model will be made during logical design.

### ADR-DB-13 — External Document Storage

**Context:** CareGrid processes identity documents, prescriptions, medical reports, registration documents and financial bills.

**Decision:** Store document metadata and protected storage references in the relational database. Store document contents in an approved file or object storage system.

**Alternative:** Store all document contents as binary database fields.

**Rationale:**

- Reduces relational database storage overhead.
- Supports independent document management.
- Simplifies handling of large files.
- Supports controlled document access.

**Consequences:** File storage and database metadata must remain consistent.

Document access, encryption, retention and orphaned-file cleanup require appropriate controls.

### ADR-DB-14 — Record Archival and Controlled Deletion

**Context:** CareGrid must preserve historical welfare, financial and administrative information.

**Decision:** Use status-based deactivation or archival for records requiring historical traceability.

**Alternative:** Permanently delete all records immediately when removed by a user.

**Rationale:**

- Preserves historical relationships.
- Supports accountability.
- Prevents accidental loss of financial history.
- Supports record reactivation where appropriate.

**Consequences:** Queries must distinguish active and archived records.

Permanent deletion must remain available where required by approved privacy and retention policies.

### ADR-DB-15 — Financial Transaction Integrity

**Context:** CareGrid manages donations, payments, subsidies and settlements.

**Decision:** Use exact decimal representations for monetary values and transactional operations for related financial updates.

**Alternative:** Use floating-point monetary values and independent non-transactional updates.

**Rationale:**

- Avoids floating-point rounding errors.
- Preserves financial consistency.
- Supports accurate subsidy calculations.
- Reduces duplicate payment processing risks.

**Consequences:** Financial operations require appropriate transaction boundaries, uniqueness constraints and reconciliation mechanisms.

Precision, scale and currency representation will be defined during S2-02.

### ADR-DB-16 — Database Indexing Strategy

**Context:** NGOs must efficiently search beneficiary records using names, CNIC and Digital IDs.

**Decision:** Introduce appropriate indexes based on search requirements, ownership relationships and frequently accessed records.

**Proposed indexed attributes:**

- Beneficiary name.
- Beneficiary CNIC.
- Digital ID code.
- NGO reference.
- User email.
- Subscription status and expiry date.
- Audit timestamp.
- Financial transaction reference.

**Alternative:** Rely exclusively on primary-key indexes.

**Rationale:**

- Improves record retrieval.
- Supports NGO-scoped beneficiary searches.
- Supports administrative reporting.
- Reduces unnecessary full-table scans.

**Consequences:** Indexes consume storage and increase write overhead.

The final index types and composite index definitions will be determined during S2-02 and tested during S2-03.

### ADR-DB-17 — Existing Migration Compatibility

**Context:** The feature/database branch already contains an initial mobile service migration.

**Existing commit:** 79216751a84b7d94232dd1e7d4c6cdbe0791a9ca

**Existing migration:**

backend/services/mobile_service/mobile_api/migrations/0001_initial.py

The migration defines:

- Beneficiary.
- EmailChallenge.
- MobileSession.

**Decision:** Preserve the existing migration without modification or deletion.

**Alternative:** Rewrite the initial migration to match the proposed conceptual model.

**Rationale:**

- Preserves existing development history.
- Avoids breaking previously applied migrations.
- Reduces integration conflicts.
- Protects existing mobile service dependencies.

**Consequences:** Future schema changes must use compatible subsequent migrations.

The corresponding mobile model definitions are currently missing from the database branch. This dependency must be resolved before executing mobile service migrations.

### ADR-DB-18 — Synthetic Development Data

**Context:** CareGrid handles sensitive personal, medical and financial information.

**Decision:** Use synthetic records for development, testing and demonstration.

**Alternative:** Use actual beneficiary or organization records during development.

**Rationale:**

- Protects personal information.
- Supports repeatable testing.
- Reduces privacy risks.
- Enables controlled demonstration scenarios.

**Consequences:** Synthetic datasets must represent realistic business relationships and validation cases without containing real sensitive information.

### ADR-DB-19 — Database Security and Privacy

**Context:** CareGrid stores sensitive welfare and identity information.

**Decision:** Apply security controls appropriate to the sensitivity of each data domain.

**Proposed controls:**

- Secure password hashing.
- Hashed authentication and verification tokens.
- Restricted database permissions.
- Environment-based credential configuration.
- Protected document storage.
- Encrypted network connections where required.
- Restricted access to sensitive records.
- Auditable administrative changes.
- Appropriate retention and deletion policies.

**Alternative:** Rely exclusively on frontend access restrictions.

**Rationale:** Database security must complement backend authentication and authorization.

**Consequences:** Security controls require configuration, monitoring and verification across the application stack.

Database passwords and production secrets must never be committed to GitHub.

### ADR-DB-20 — Mobile Service Data Synchronization

**Context:** The existing mobile migration stores beneficiary details, NGO references and Digital ID attributes.

**Decision:** Treat the existing mobile beneficiary record as a candidate service-specific projection of authoritative beneficiary information.

**Alternative:** Maintain independent authoritative beneficiary records in both beneficiary_service and mobile_service.

**Rationale:**

- Reduces conflicting ownership.
- Supports consistent beneficiary status.
- Supports synchronization of Digital ID changes.
- Reduces inconsistent updates.

**Consequences:** A reliable integration mechanism must be designed.

Synchronization may use service APIs or approved event-driven mechanisms. The final approach requires coordination with the backend and mobile developers.

### ADR-DB-21 — Transaction and Concurrency Management

**Context:** Multiple users may simultaneously register beneficiaries, update records, reserve appointments or process financial transactions.

**Decision:** Use database constraints and transactional operations for concurrency-sensitive workflows.

**Examples:**

- Preventing duplicate Digital ID issuance.
- Preventing conflicting appointment bookings.
- Maintaining financial balances.
- Enforcing beneficiary registration limits.
- Preventing duplicate payment processing.

**Rationale:**

- Reduces race conditions.
- Protects data integrity.
- Supports reliable concurrent operations.

**Consequences:** Some workflows require locking, transaction isolation or application-level coordination.

Cross-service transactions require separate integration strategies.

### ADR-DB-22 — Backup and Recovery

**Context:** Loss of welfare, financial or beneficiary records may affect CareGrid operations.

**Decision:** Establish database backup, restoration and migration recovery procedures.

**Proposed mechanisms:**

- PostgreSQL database backups.
- Controlled restoration procedures.
- Test database environments.
- Migration rollback verification.
- Protected backup storage.

**Rationale:**

- Supports recovery from failures.
- Reduces accidental data loss.
- Improves deployment reliability.

**Consequences:** Backup schedules, retention periods and recovery objectives require operational approval.

### ADR-DB-23 — AI-Generated and Verified Records

**Context:** CareGrid includes food demand prediction, prescription OCR and an AI chatbot.

**Decision:** Maintain AI-generated results separately from authoritative verified business records.

**Alternative:** Directly overwrite verified records with AI-generated outputs.

**Rationale:**

- Preserves original source information.
- Supports traceability of AI processing.
- Distinguishes predictions from confirmed records.
- Reduces the risk of unverified medical information being treated as authoritative.

**Consequences:** AI outputs may require validation before being used in business workflows.

## 5. Proposed Database Ownership

| Service | Proposed Authoritative Entities |
|---|---|
| auth_service | User, Role, Permission, LoginSession, EmailChallenge, KYCProfile |
| organization_service | NGO, NGOProfile, NGOMembership, ServiceProvider, Sponsor, SponsorAccount |
| beneficiary_service | Beneficiary, BeneficiaryApplication, ApplicationDocument, DigitalID, Prescription |
| subscription_service | SubscriptionPlan, NGOSubscription, Trial, SubscriptionHistory |
| food_service | FoodListing, CollectionRequest, Pickup, DistributionRecord |
| pharmacy_service | MedicineTransaction, TransactionItem, MedicineBill, SubsidyCalculation |
| lab_service | LabTest, TestPrice, AppointmentSlot, LabBooking, MedicalReport, LabBill |
| finance_service | Donation, Payment, Receipt, Settlement, SubsidyRule, FundAllocation |
| notification_service | Notification, NotificationTemplate, DeviceToken |
| feedback_service | Complaint, ComplaintResponse, Feedback, Rating |
| admin_service | ActivityLog, AuditLog, TransactionLog, Report |
| mobile_service | Mobile authentication records and proposed beneficiary projection |
| AI Services | FoodDemandPrediction, OCRResult, ChatSession, ChatMessage, KnowledgeDocument |

This table summarizes the principal entities. The complete inventory is maintained in entity_inventory.md.

## 6. Existing Repository Assessment

The feature/database branch contains the following relevant findings:

- Existing microservice directory structure.
- Model files that are currently empty placeholders.
- Database initialization scripts that currently contain no implementation.
- Existing mobile service initial migration.
- Existing database seed-data directory structure.
- PostgreSQL development environment available on port 5433.

The conceptual design does not assume that the scaffolded services are operational.

## 7. Sprint Scope Boundaries

| Jira Task | Responsibility |
|---|---|
| S2-01 | Conceptual entities, business attributes, relationships, cardinalities and ownership |
| S2-02 | Relational tables, primary keys, foreign keys, data types, normalization and data dictionary |
| S2-03 | PostgreSQL configuration, NGO-related Django models, migrations, indexes, constraints and synthetic data |
| Backend Tasks | APIs, authentication workflows, permissions, business rules and audit-event generation |
| Frontend Tasks | Mobile and web interfaces and API integration |

The complete system ERD covers all CareGrid business domains. Physical implementation during S2-03 is restricted to the assigned NGO-related database scope.

## 8. Risk Assessment

| Risk ID | Risk | Impact | Mitigation |
|---|---|---|---|
| DB-R01 | Duplicate beneficiary records | High | Define identity uniqueness policy |
| DB-R02 | Cross-NGO data exposure | High | Ownership references and backend authorization |
| DB-R03 | Conflicting service ownership | High | Assign authoritative data owners |
| DB-R04 | Migration incompatibility | High | Preserve existing migrations and test subsequent changes |
| DB-R05 | Financial inconsistency | High | Decimal values, transactions and reconciliation |
| DB-R06 | Concurrent trial registrations | High | Transactional limit enforcement |
| DB-R07 | Unauthorized document access | High | Protected storage and access controls |
| DB-R08 | Missing indexes | Medium | Query-oriented index design |
| DB-R09 | Excessive normalization overhead | Medium | Evaluate query performance |
| DB-R10 | Mobile data inconsistency | High | Define synchronization mechanism |
| DB-R11 | Database branch divergence | High | Document integration dependencies |
| DB-R12 | Accidental data loss | High | Backup and restoration procedures |
| DB-R13 | PostgreSQL dependency incompatibility | Medium | Verify supported versions and dependencies |
| DB-R14 | ERD and documentation inconsistency | High | Validate entities and relationships before approval |

## 9. Outstanding Design Decisions

| Decision | Proposed Direction | Status |
|---|---|---|
| CNIC uniqueness | Establish approved global or NGO-scoped policy | Pending |
| Beneficiary transfer | Preserve historical NGO ownership | Pending |
| Digital ID history | Maintain one active card; historical retention to be confirmed | Pending |
| Trial duration | Resolve 30 days versus one calendar month | Pending |
| Trial beneficiary limit | Define which beneficiary statuses count toward the limit | Pending |
| Provider partnerships | Support multiple NGO associations | Pending |
| Sponsor accounts | Support NGO-specific sponsor associations | Pending |
| Database topology | Independent service databases | Pending |
| Identifier strategy | UUIDs for new cross-service entities | Pending |
| Mobile synchronization | Service-specific beneficiary projection | Pending |
| Audit architecture | Separate activity and audit concepts | Pending |
| Document storage | Protected external file or object storage | Pending |
| Data retention | Define approved retention and deletion policies | Pending |
| Financial settlement | Confirm single-bill or consolidated settlements | Pending |

## 10. Git Branch and Development Policy

All assigned database development activities will be performed on feature/database.

The existing mobile migration must be preserved.

Unrelated frontend configuration, generated files, local environment files and database credentials must not be included in database commits.

No other development branches will be modified or merged as part of the assigned database work without explicit authorization.

Integration dependencies will be documented for coordination with the development team.

## 11. Acceptance Criteria Traceability

| S2-01 Acceptance Criterion | Supporting Deliverable |
|---|---|
| Identify entities across all modules | entity_inventory.md |
| Define business attributes | entity_inventory.md |
| Define relationships and cardinalities | entity_relationships.md |
| Define optionality | entity_relationships.md |
| Represent NGO ownership | entity_relationships.md and business_rules.md |
| Document architectural rationale | design_decisions.md |
| Deliver conceptual ERD | caregrid_conceptual_erd.png |
| Review and validate conceptual design | README.md and final review checklist |

## 12. References

- CareGrid Product Backlog.
- CareGrid Sprint 1 Class Diagram.
- CareGrid Sprint 2 Class Diagram.
- CareGrid Sprint 2 Backlog.
- CareGrid Conceptual Entity Inventory.
- CareGrid Database Business Rules.
- CareGrid Conceptual Entity Relationships.
- Existing CareGrid backend repository.
- Existing mobile service migration 0001_initial.py.

## 13. Conclusion

The proposed CareGrid database architecture emphasizes domain ownership, relational integrity, NGO isolation, security, maintainability and migration compatibility.

These design decisions establish the architectural foundation for relational schema development and PostgreSQL implementation.

Outstanding decisions must be reviewed and resolved before implementing the affected physical database constraints.
