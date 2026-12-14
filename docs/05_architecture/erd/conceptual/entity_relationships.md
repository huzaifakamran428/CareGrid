# CareGrid — Conceptual Entity Relationships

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

This document defines the conceptual relationships between CareGrid entities, including relationship types, cardinalities, optionality, ownership and service boundaries.

It complements the conceptual ERD, entity inventory and business rules documentation.

## 3. Cardinality and Optionality Notation

| Notation | Meaning |
|---|---|
| 1 | Exactly one |
| 0..1 | Zero or one |
| 0..* | Zero or many |
| 1..* | One or many |
| 1:1 | One-to-one relationship |
| 1:N | One-to-many relationship |
| M:N | Many-to-many relationship |
| ISA | Generalization or specialization |

The cardinality columns indicate how many instances of the named entity may be associated with one instance of the opposite entity.

For example, NGO (1) — Beneficiary (0..*) means that an NGO may manage zero or many beneficiaries, while each assigned beneficiary belongs to exactly one NGO.

Optionality may depend on the lifecycle stage of a record.

## 4. Authentication and Access Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| User | 1 | UserRole | 0..* | Receives role assignments |
| Role | 1 | UserRole | 0..* | Defines assigned role |
| Role | 1 | RolePermission | 0..* | Receives permissions |
| Permission | 1 | RolePermission | 0..* | Defines assigned permission |
| User | 1 | LoginSession | 0..* | Establishes sessions |
| User | 1 | EmailChallenge | 0..* | Receives verification challenges |
| User | 1 | KYCProfile | 0..1 | Maintains identity verification |
| KYCProfile | 1 | KYCDocument | 0..* | Contains supporting documents |

### Relationship Constraints

- UserRole resolves the many-to-many relationship between User and Role.
- RolePermission resolves the many-to-many relationship between Role and Permission.
- Duplicate role and permission assignments must be prevented.
- Each session and verification challenge belongs to exactly one user.
- Active authenticated users must have appropriate role assignments.

## 5. NGO and Organization Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| NGO | 1 | NGOProfile | 0..1 | Maintains organization profile |
| NGO | 1 | NGOMembership | 0..* | Contains authorized members |
| User | 1 | NGOMembership | 0..* | Participates in NGO membership |
| NGO | 0..1 | Beneficiary | 0..* | Registers and manages beneficiaries |
| NGO | 1 | OrganizationDocument | 0..* | Maintains registration documents |
| NGO | 0..1 | RegistrationRequest | 0..* | Initiates registration requests |
| User | 0..1 | RegistrationRequest | 0..* | Reviews registration requests |
| NGO | 1 | SponsorAccount | 0..* | Manages sponsor accounts |
| NGO | 1 | NGOProviderAssociation | 0..* | Maintains provider associations |
| NGO | 1 | NGOSubscription | 0..* | Maintains subscription history |
| NGO | 0..1 | ActivityLog | 0..* | Has recorded activities |
| NGO | 0..1 | AuditLog | 0..* | Has auditable operations |

### Relationship Constraints

- NGOMembership associates users with NGOs.
- NGO-managed beneficiaries must have an assigned NGO.
- Online applicants may remain unassigned until their registration is processed.
- NGO ownership must be identifiable for all organization-scoped records.
- Membership does not automatically authorize access to every NGO operation.
- Organization documents must belong to exactly one applicable organization or provider.

## 6. Beneficiary Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| User | 0..1 | Beneficiary | 0..1 | Maintains beneficiary account |
| Beneficiary | 1 | BeneficiaryApplication | 0..* | Submits applications |
| BeneficiaryApplication | 1 | ApplicationDocument | 0..* | Contains supporting documents |
| User | 0..1 | BeneficiaryApplication | 0..* | Reviews applications |
| Beneficiary | 1 | DigitalID | 0..1 | Receives identification card |
| Beneficiary | 1 | Prescription | 0..* | Maintains prescriptions |

### Relationship Constraints

- A beneficiary may exist before portal credentials are provisioned.
- A mobile-enabled beneficiary must have an associated user account.
- Applications may be incomplete during the draft stage.
- Submitted applications must contain the required supporting documents.
- A pending application may not yet have an assigned reviewer.
- A beneficiary may exist without an issued Digital ID.
- Digital ID codes must be globally unique.
- Digital ID history requirements must be confirmed before finalizing the logical schema.

## 7. Service Provider Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| ServiceProvider | 1 | Restaurant | 0..1 | Specializes as restaurant |
| ServiceProvider | 1 | Pharmacy | 0..1 | Specializes as pharmacy |
| ServiceProvider | 1 | Laboratory | 0..1 | Specializes as laboratory |
| ServiceProvider | 1 | NGOProviderAssociation | 0..* | Participates in NGO partnerships |
| NGO | 1 | NGOProviderAssociation | 0..* | Registers provider partnerships |
| ServiceProvider | 1 | OrganizationDocument | 0..* | Maintains provider documents |
| ServiceProvider | 0..1 | RegistrationRequest | 0..* | Undergoes registration approval |

### Relationship Constraints

- ServiceProvider represents common provider information.
- Restaurant, Pharmacy and Laboratory are proposed specializations.
- Each provider belongs to exactly one provider specialization under the proposed model.
- NGOProviderAssociation resolves the proposed many-to-many NGO-provider relationship.
- Duplicate active NGO-provider associations must be prevented.
- Provider registration and partnership approval are separate business concepts.

## 8. Sponsor Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| Sponsor | 1 | SponsorAccount | 0..* | Maintains sponsor accounts |
| NGO | 1 | SponsorAccount | 0..* | Creates and manages accounts |
| User | 1 | SponsorAccount | 0..* | Authenticates sponsor access |

### Relationship Constraints

- Every sponsor account must identify its sponsor and associated NGO.
- Sponsor authentication credentials must be maintained through the authentication domain.
- Sponsor access must be restricted to authorized account associations.
- Sponsor identity and login account information must not be unnecessarily duplicated.

## 9. Food Donation and Redistribution

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| Restaurant | 1 | FoodListing | 0..* | Publishes food listings |
| Restaurant | 1 | PickupLocation | 0..* | Maintains collection locations |
| PickupLocation | 0..1 | FoodListing | 0..* | Identifies collection location |
| FoodListing | 1 | ListingStatus | 0..* | Maintains status history |
| FoodListing | 1 | CollectionRequest | 0..* | Receives collection requests |
| NGO | 1 | CollectionRequest | 0..* | Participates in collection |
| User | 1 | CollectionRequest | 0..* | Initiates collection requests |
| CollectionRequest | 1 | Pickup | 0..* | Results in collection activities |
| Pickup | 1 | DistributionRecord | 0..* | Supplies food for redistribution |
| NGO | 1 | DistributionRecord | 0..* | Performs redistribution |
| DistributionRecord | 1 | DistributionTarget | 0..* | Identifies recipients |
| Beneficiary | 0..1 | DistributionTarget | 0..* | Receives distributed food |

### Relationship Constraints

- Each food listing belongs to exactly one restaurant.
- A food listing may receive multiple collection requests.
- Collection requests must identify the participating NGO.
- Pickups must originate from authorized collection requests.
- Distribution records must reference collected food.
- Distribution targets may represent individual beneficiaries or recipient groups.
- Total distributed quantities must not exceed collected quantities.

## 10. Subsidized Medicine Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| Pharmacy | 1 | MedicineTransaction | 0..* | Processes medicine transactions |
| Beneficiary | 1 | MedicineTransaction | 0..* | Receives medicine services |
| Prescription | 0..1 | MedicineTransaction | 0..* | Supports medicine transaction |
| MedicineTransaction | 1 | TransactionItem | 0..* | Contains medicine items |
| MedicineTransaction | 1 | MedicineBill | 0..* | Generates supporting bills |
| MedicineTransaction | 1 | SubsidyCalculation | 0..* | Maintains subsidy calculations |
| SubsidyRule | 1 | SubsidyCalculation | 0..* | Determines applicable subsidy |

### Relationship Constraints

- Each medicine transaction must identify a pharmacy and beneficiary.
- A completed itemized transaction must contain at least one medicine item.
- Subsidy calculations must reference the applicable subsidy rule.
- A transaction may have no bill or subsidy calculation while it is incomplete.
- Historical calculations must remain traceable when subsidy rules change.

## 11. Subsidized Laboratory Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| Laboratory | 1 | LabTest | 0..* | Offers laboratory tests |
| LabTest | 1 | TestPrice | 0..* | Maintains pricing history |
| Laboratory | 1 | AppointmentSlot | 0..* | Offers appointment slots |
| Beneficiary | 1 | LabBooking | 0..* | Makes laboratory bookings |
| LabTest | 1 | LabBooking | 0..* | Is selected for booking |
| AppointmentSlot | 1 | LabBooking | 0..* | Is reserved through bookings |
| LabBooking | 1 | MedicalReport | 0..* | Produces medical reports |
| LabBooking | 1 | LabBill | 0..* | Generates laboratory bills |

### Relationship Constraints

- Each laboratory test belongs to exactly one laboratory.
- Each booking must identify a beneficiary, test and appointment slot.
- The selected test and appointment slot must belong to the same laboratory.
- An appointment slot may have historical bookings but must not have conflicting active bookings.
- Medical reports and bills may not exist until the service is performed.
- Historical prices must remain available for financial traceability.

## 12. Financial and Donation Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| User | 0..1 | Donation | 0..* | Makes financial donations |
| NGO | 0..1 | Donation | 0..* | Receives designated donations |
| WelfareCategory | 0..1 | Donation | 0..* | Categorizes donations |
| Donation | 0..1 | Payment | 0..* | Receives payment attempts |
| NGOSubscription | 0..1 | Payment | 0..* | Receives license payments |
| Payment | 1 | Receipt | 0..1 | Generates payment receipt |
| Donation | 1 | FundAllocation | 0..* | Supplies allocated funds |
| NGO | 1 | FundAllocation | 0..* | Receives allocated funds |
| WelfareCategory | 1 | FundAllocation | 0..* | Identifies allocation purpose |
| NGO | 1 | Settlement | 0..* | Performs financial settlements |
| ServiceProvider | 1 | Settlement | 0..* | Receives settlement payments |
| MedicineBill | 0..1 | Settlement | 0..* | Supports medicine settlement |
| LabBill | 0..1 | Settlement | 0..* | Supports laboratory settlement |

### Relationship Constraints

- A donation may have multiple payment attempts.
- A payment must identify its applicable financial purpose.
- Donation payments and subscription payments must not be ambiguously associated.
- Receipts must only represent successfully processed payments.
- Fund allocations must not exceed confirmed available funds.
- A settlement must reference the applicable financial obligation.
- The proposed bill relationships assume one bill per settlement; consolidated settlement requirements must be confirmed.
- Anonymous donation support remains subject to approval.

## 13. NGO Subscription and Licensing

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| NGO | 1 | NGOSubscription | 0..* | Holds subscription periods |
| SubscriptionPlan | 1 | NGOSubscription | 0..* | Defines subscription terms |
| NGOSubscription | 1 | Trial | 0..1 | Contains trial information |
| NGOSubscription | 1 | SubscriptionHistory | 0..* | Maintains license history |
| User | 0..1 | SubscriptionHistory | 0..* | Performs license changes |

### Relationship Constraints

- An NGO may maintain multiple historical subscription records.
- Each subscription must reference exactly one subscription plan.
- A trial record is applicable only to an eligible trial subscription.
- Trial registration is limited to five beneficiaries.
- Conflicting active subscription periods must be prevented.
- License renewals must preserve historical information.
- Automated subscription changes may not have a human actor.
- Trial duration and beneficiary counting policies require final confirmation.

## 14. Notification Management

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| User | 1 | Notification | 0..* | Receives notifications |
| NotificationTemplate | 0..1 | Notification | 0..* | Defines notification content |
| User | 1 | DeviceToken | 0..* | Registers notification devices |

### Relationship Constraints

- Each notification must identify its intended recipient.
- Notifications may use predefined templates or authorized custom content.
- Users may register multiple notification devices.
- Device tokens must not be associated ambiguously with active user accounts.

## 15. Complaints and Feedback

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| Beneficiary | 1 | Complaint | 0..* | Submits complaints |
| Complaint | 1 | ComplaintResponse | 0..* | Receives responses |
| User | 1 | ComplaintResponse | 0..* | Responds to complaints |
| Beneficiary | 1 | Feedback | 0..* | Submits feedback |
| Feedback | 1 | Rating | 0..* | Contains rating information |
| ServiceProvider | 0..1 | Feedback | 0..* | Receives provider feedback |

### Relationship Constraints

- Each complaint must identify its submitting beneficiary.
- Complaints may receive multiple authorized responses.
- Feedback must identify the applicable welfare service.
- Provider-specific feedback must reference the relevant provider.
- Ratings must comply with the approved rating scale.

## 16. Administration and Audit

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| User | 0..1 | ActivityLog | 0..* | Performs recorded activities |
| NGO | 0..1 | ActivityLog | 0..* | Owns organization activities |
| User | 0..1 | AuditLog | 0..* | Performs audited operations |
| NGO | 0..1 | AuditLog | 0..* | Provides organization context |
| Payment | 0..1 | TransactionLog | 0..* | Generates payment events |
| Settlement | 0..1 | TransactionLog | 0..* | Generates settlement events |
| User | 0..1 | Report | 0..* | Generates administrative reports |

### Relationship Constraints

- Audit records must identify the actor or automated system process.
- NGO-related audit records must retain the appropriate organization context.
- Audit records must identify the affected entity and record.
- Historical audit records must remain traceable even when the affected record is archived.
- Transaction logs must identify their originating financial operation.
- Audit records must not be removed through ordinary cascading deletions.

## 17. AI-Assisted Services

| Entity A | A Cardinality | Entity B | B Cardinality | Relationship |
|---|---|---|---|---|
| NGO | 0..1 | FoodDemandPrediction | 0..* | Receives demand predictions |
| Prescription | 1 | OCRResult | 0..* | Produces OCR results |
| User | 1 | ChatSession | 0..* | Initiates conversations |
| ChatSession | 1 | ChatMessage | 0..* | Contains messages |
| ChatMessage | 1 | ChatSourceReference | 0..* | References supporting sources |
| KnowledgeDocument | 1 | ChatSourceReference | 0..* | Supports generated responses |

### Relationship Constraints

- OCR results must reference their originating prescriptions.
- Multiple OCR processing attempts may be retained.
- Food demand predictions may be organization-specific or location-based.
- Each chat message must belong to exactly one chat session.
- ChatSourceReference resolves the many-to-many relationship between messages and knowledge documents.
- AI-generated information must remain distinguishable from verified business and medical records.

## 18. Associative Entities

Associative entities resolve many-to-many relationships and retain relationship-specific business information.

| Associative Entity | Entity A | Entity B | Purpose |
|---|---|---|---|
| UserRole | User | Role | User role assignment |
| RolePermission | Role | Permission | Permission assignment |
| NGOMembership | User | NGO | Organization membership |
| NGOProviderAssociation | NGO | ServiceProvider | Provider partnership |
| SponsorAccount | Sponsor | NGO | NGO-specific sponsor account |
| CollectionRequest | FoodListing | NGO | Food collection arrangement |
| FundAllocation | Donation | NGO | Financial fund allocation |
| ChatSourceReference | ChatMessage | KnowledgeDocument | AI source attribution |

## 19. NGO Ownership Matrix

| Entity | Ownership Classification | Ownership Path |
|---|---|---|
| NGOProfile | Direct | NGOProfile → NGO |
| NGOMembership | Direct | NGOMembership → NGO |
| Beneficiary | Direct after assignment | Beneficiary → NGO |
| BeneficiaryApplication | Indirect | Application → Beneficiary → NGO |
| ApplicationDocument | Indirect | Document → Application → Beneficiary → NGO |
| DigitalID | Indirect | DigitalID → Beneficiary → NGO |
| Prescription | Indirect | Prescription → Beneficiary → NGO |
| SponsorAccount | Direct | SponsorAccount → NGO |
| NGOProviderAssociation | Direct association | Association → NGO |
| NGOSubscription | Direct | Subscription → NGO |
| Trial | Indirect | Trial → Subscription → NGO |
| SubscriptionHistory | Indirect | History → Subscription → NGO |
| CollectionRequest | Direct | CollectionRequest → NGO |
| DistributionRecord | Direct | DistributionRecord → NGO |
| DistributionTarget | Indirect | Target → DistributionRecord → NGO |
| MedicineTransaction | Indirect | Transaction → Beneficiary → NGO |
| LabBooking | Indirect | Booking → Beneficiary → NGO |
| FundAllocation | Direct | FundAllocation → NGO |
| Settlement | Direct | Settlement → NGO |
| ActivityLog | Contextual | ActivityLog → NGO |
| AuditLog | Contextual | AuditLog → NGO |

Ownership classification identifies the organization context of a record. It does not independently grant authorization to access medical, financial or personal information.

Historical transactions must retain their original organization context if beneficiary transfers are supported.

## 20. Proposed Service Ownership

| Service | Authoritative Data Domain |
|---|---|
| auth_service | Users, roles, permissions and authentication |
| organization_service | NGOs, memberships, providers and sponsors |
| beneficiary_service | Beneficiaries, applications, Digital IDs and prescriptions |
| subscription_service | Subscription plans, trials and licenses |
| food_service | Food listings, collection and redistribution |
| pharmacy_service | Medicine transactions, items and bills |
| lab_service | Laboratory tests, appointments, bills and reports |
| finance_service | Donations, payments, receipts, subsidies and settlements |
| notification_service | Notifications and device registrations |
| feedback_service | Complaints, feedback and ratings |
| admin_service | Administrative activity, audit and reports |
| mobile_service | Mobile-specific authentication and beneficiary projection |
| AI Services | Predictions, OCR results and chatbot knowledge |

## 21. Cross-Service Relationship Policy

The conceptual ERD represents business relationships across the complete CareGrid platform.

Relationships between entities owned by different services must not automatically be implemented as physical database foreign keys.

### Within-Service Relationships

Relationships between entities stored within the same service database may use relational foreign keys and database-level referential integrity.

Examples:

- NGO and NGOProfile.
- BeneficiaryApplication and ApplicationDocument.
- MedicineTransaction and TransactionItem.
- LabBooking and MedicalReport.

### Cross-Service Relationships

Relationships between entities owned by different service databases should use stable external identifiers and approved integration mechanisms.

Examples:

- Beneficiary referencing NGO.
- NGOSubscription referencing NGO.
- MedicineTransaction referencing Beneficiary.
- LabBooking referencing Laboratory.
- Notification referencing User.

Cross-service existence checks, synchronization and authorization must be addressed through backend integration mechanisms.

The final database topology and identifier strategy will be documented during S2-02.

## 22. Existing Mobile Migration Compatibility

The existing mobile migration defines:

- Beneficiary
- EmailChallenge
- MobileSession

The existing Beneficiary model maintains a one-to-one relationship with the Django authentication user model.

It stores NGO references and Digital ID attributes directly within the beneficiary record.

The proposed conceptual design separates the authoritative beneficiary entity from DigitalID and treats the mobile beneficiary representation as a potential service-specific projection.

The existing migration must not be modified or deleted.

Any future schema changes must preserve migration history and be introduced through compatible subsequent migrations.

## 23. Relationship Decisions Requiring Approval

The following relationship decisions remain subject to review:

1. Whether beneficiaries may transfer between NGOs.
2. Whether beneficiaries must have login accounts immediately upon registration.
3. Whether online applicants can remain temporarily unassigned to an NGO.
4. Whether service providers may partner with multiple NGOs.
5. Whether sponsors may maintain accounts across multiple NGOs.
6. Whether Digital ID reissuance requires multiple historical card records.
7. Whether collection requests may result in multiple pickups.
8. Whether laboratory bookings support multiple tests.
9. Whether financial settlements may cover multiple bills.
10. Whether anonymous donations are permitted.
11. Whether provider portal accounts require a separate membership entity.
12. Whether activity and audit records should be maintained separately.
13. Whether the mobile beneficiary record is a synchronized projection or an independent authoritative record.
14. Whether organization registration documents require separate provider-specific entities.

## 24. Conceptual Relationship Validation

The final conceptual ERD must satisfy the following checks:

- Every documented entity appears in the entity inventory.
- Every relationship identifies valid participating entities.
- Cardinality is defined at both relationship ends.
- Optionality reflects the relevant business lifecycle.
- Many-to-many relationships are identified.
- NGO ownership paths are documented.
- Cross-service relationships are distinguishable.
- Financial and medical records remain traceable.
- Existing migration compatibility is considered.
- The ERD image and relationship documentation remain consistent.

## 25. References

- CareGrid Product Backlog
- CareGrid Sprint 1 Class Diagram
- CareGrid Sprint 2 Class Diagram
- CareGrid Sprint 2 Backlog
- CareGrid Conceptual Entity Inventory
- CareGrid Database Business Rules
- Existing CareGrid Mobile Service Migration

## 26. Conclusion

This document establishes the proposed conceptual relationships for the complete CareGrid system.

It provides the foundation for logical database design, normalization, relational constraints, data dictionary development and PostgreSQL implementation.

All unresolved cardinality, ownership and lifecycle decisions must be reviewed before the conceptual design is approved.
