# CareGrid — Database Business Rules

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

This document defines the business rules governing the CareGrid conceptual data model. These rules establish ownership, entity relationships, eligibility requirements, security restrictions and data integrity requirements across the platform.

## 3. Authentication and Access Management

| Rule ID | Business Rule |
|---|---|
| CG-AUTH-01 | Every registered user must have a unique system identifier. |
| CG-AUTH-02 | Every user account must have a unique email address. |
| CG-AUTH-03 | Passwords must be stored using secure password hashing. |
| CG-AUTH-04 | Every authenticated user must have at least one authorized role. |
| CG-AUTH-05 | Roles determine the permissions available to users. |
| CG-AUTH-06 | Suspended or blocked accounts must not access protected functionality. |
| CG-AUTH-07 | Authentication sessions must have defined expiration periods. |
| CG-AUTH-08 | Verification codes and session tokens must not be stored in plaintext. |
| CG-AUTH-09 | Membership Administrator and System Administrator permissions must be distinguishable. |

## 4. NGO and Organization Management

| Rule ID | Business Rule |
|---|---|
| CG-NGO-01 | Every NGO must have a unique organization identifier. |
| CG-NGO-02 | Every NGO must have identifiable registration and contact information. |
| CG-NGO-03 | An NGO may have multiple authorized members. |
| CG-NGO-04 | Every NGO membership must associate an existing user with an existing NGO. |
| CG-NGO-05 | An NGO may register and manage multiple beneficiaries. |
| CG-NGO-06 | NGO-owned records must be associated with their respective NGO. |
| CG-NGO-07 | An NGO must not access another NGO's restricted records without explicit authorization. |
| CG-NGO-08 | Organization registration requests must have a recorded approval status. |
| CG-NGO-09 | Organization approval and rejection decisions must identify the authorized reviewer. |
| CG-NGO-10 | NGO accounts may be activated, suspended or reactivated by authorized administrators. |
| CG-NGO-11 | Supporting organization documents must be associated with the relevant organization. |
| CG-NGO-12 | Changes to organization status must be auditable. |

## 5. Beneficiary Registration and Management

| Rule ID | Business Rule |
|---|---|
| CG-BEN-01 | Every beneficiary must have a unique system identifier. |
| CG-BEN-02 | A beneficiary registered by an NGO must be associated with that NGO. |
| CG-BEN-03 | A beneficiary may submit multiple applications over time. |
| CG-BEN-04 | Every application must have a unique reference number. |
| CG-BEN-05 | Applications must maintain their current approval status. |
| CG-BEN-06 | Supporting documents must belong to an identifiable application. |
| CG-BEN-07 | Rejected applications must record the rejection reason. |
| CG-BEN-08 | Application decisions must identify the authorized reviewer and decision date. |
| CG-BEN-09 | Only authorized users may modify beneficiary records. |
| CG-BEN-10 | Beneficiaries must only access their own restricted personal records. |
| CG-BEN-11 | Changes to beneficiary information must be reflected in authorized beneficiary views. |
| CG-BEN-12 | Beneficiary account status and application approval status must be treated as separate business concepts. |
| CG-BEN-13 | Beneficiary records must support searching by name, CNIC and Digital ID. |
| CG-BEN-14 | Duplicate beneficiary identities must be detected according to an approved identity uniqueness policy. |

## 6. Digital ID Management

| Rule ID | Business Rule |
|---|---|
| CG-DID-01 | Digital IDs may only be issued to eligible approved beneficiaries. |
| CG-DID-02 | Every issued Digital ID must have a globally unique identification code. |
| CG-DID-03 | Every Digital ID must belong to an identifiable beneficiary. |
| CG-DID-04 | A beneficiary must not have more than one active Digital ID at a time. |
| CG-DID-05 | Authorized NGO personnel may block or reactivate Digital IDs belonging to their NGO. |
| CG-DID-06 | Blocked, revoked or expired Digital IDs must not authorize subsidized services. |
| CG-DID-07 | Digital ID status changes must be reflected in beneficiary mobile views. |
| CG-DID-08 | Digital ID issuance, blocking and reactivation must be auditable. |
| CG-DID-09 | Digital ID expiry dates, where applicable, must occur after issuance dates. |

## 7. Service Provider Management

| Rule ID | Business Rule |
|---|---|
| CG-SP-01 | Every service provider must have a unique provider identifier. |
| CG-SP-02 | Supported provider types include Restaurant, Pharmacy and Laboratory. |
| CG-SP-03 | NGOs may register service providers through the authorized registration process. |
| CG-SP-04 | Provider registration requests must maintain their approval status. |
| CG-SP-05 | Provider registration documents must belong to the relevant provider. |
| CG-SP-06 | Only approved and appropriately authorized providers may offer restricted welfare services. |
| CG-SP-07 | NGO-provider associations must identify both the NGO and service provider. |
| CG-SP-08 | Duplicate active associations between the same NGO and provider must be prevented. |

## 8. Sponsor Management

| Rule ID | Business Rule |
|---|---|
| CG-SPO-01 | Every sponsor must have a unique sponsor identifier. |
| CG-SPO-02 | NGOs may create and maintain sponsor portal accounts. |
| CG-SPO-03 | Every NGO-managed sponsor account must identify its associated NGO and sponsor. |
| CG-SPO-04 | Sponsor credentials must be managed through secure authentication mechanisms. |
| CG-SPO-05 | Sponsor account information may only be modified by authorized users. |
| CG-SPO-06 | Sponsors must only access financial and contribution records they are authorized to view. |
| CG-SPO-07 | Sponsor account activation and suspension must be auditable. |

## 9. NGO Subscription and Licensing

| Rule ID | Business Rule |
|---|---|
| CG-SL-01 | A newly eligible NGO may receive a one-month trial period. |
| CG-SL-02 | The Sprint 2 trial implementation targets a 30-day trial period, subject to confirmation of the calendar-month interpretation. |
| CG-SL-03 | An NGO operating under a trial may register a maximum of five beneficiaries. |
| CG-SL-04 | NGOs must be able to view their subscription status and remaining trial duration. |
| CG-SL-05 | Continued licensed access requires a valid annual subscription after trial expiry. |
| CG-SL-06 | Annual license pricing must be configurable by authorized administrators. |
| CG-SL-07 | Expired subscriptions must restrict functionality according to the licensing policy. |
| CG-SL-08 | Subscription expiry must occur after the subscription start date. |
| CG-SL-09 | An NGO must not have conflicting active entitlement periods. |
| CG-SL-10 | Subscription renewals must preserve historical subscription information. |
| CG-SL-11 | License issuance, renewal and status changes must be auditable. |
| CG-SL-12 | Only administrators with appropriate licensing permissions may issue or renew licenses. |

## 10. Food Donation Management

| Rule ID | Business Rule |
|---|---|
| CG-FD-01 | Every food listing must belong to a registered restaurant. |
| CG-FD-02 | Every food listing must have a unique identifier. |
| CG-FD-03 | Listed food quantities must be greater than zero. |
| CG-FD-04 | Food listings must maintain availability and collection deadline information. |
| CG-FD-05 | Restaurants may modify their own food listings subject to applicable restrictions. |
| CG-FD-06 | Expired or unavailable food listings must not accept new collection arrangements. |
| CG-FD-07 | Food listing status changes must be recorded. |

## 11. Food Collection and Redistribution

| Rule ID | Business Rule |
|---|---|
| CG-FC-01 | Every collection request must reference an existing food listing. |
| CG-FC-02 | Every collection request must identify the participating NGO. |
| CG-FC-03 | Collection requests may be initiated by NGOs or restaurants. |
| CG-FC-04 | Collection requests must maintain their current status. |
| CG-FC-05 | Collection requests must not be accepted after the applicable collection deadline. |
| CG-FC-06 | Collected quantities must not exceed the available allocated food quantity. |
| CG-FC-07 | Every pickup record must reference an authorized collection request. |
| CG-FC-08 | Every distribution record must reference collected food. |
| CG-FC-09 | Total distributed quantities must not exceed the corresponding collected quantity. |
| CG-FC-10 | Food collection and distribution records must remain traceable. |

## 12. Subsidized Medicine Management

| Rule ID | Business Rule |
|---|---|
| CG-SM-01 | Pharmacies must verify beneficiary identity using the Digital ID. |
| CG-SM-02 | Subsidized medicine services require an eligible beneficiary. |
| CG-SM-03 | Every medicine transaction must identify the pharmacy and beneficiary. |
| CG-SM-04 | Prescriptions must be associated with their respective beneficiaries. |
| CG-SM-05 | Every medicine transaction must maintain its total, subsidy and beneficiary payable amounts. |
| CG-SM-06 | Subsidy amounts must comply with the applicable subsidy rules and limits. |
| CG-SM-07 | Financial amounts must not be negative. |
| CG-SM-08 | The subsidy amount must not exceed the eligible transaction amount. |
| CG-SM-09 | The beneficiary payable amount equals the transaction total minus the applied subsidy, assuming no other adjustments. |
| CG-SM-10 | Every uploaded medicine bill must reference an identifiable transaction. |
| CG-SM-11 | Medicine transactions and bills must be accessible only to authorized users. |

## 13. Subsidized Laboratory Management

| Rule ID | Business Rule |
|---|---|
| CG-LT-01 | Every laboratory test must belong to a registered laboratory. |
| CG-LT-02 | Laboratory test prices must not be negative. |
| CG-LT-03 | Every appointment slot must identify its laboratory. |
| CG-LT-04 | An appointment slot's end time must occur after its start time. |
| CG-LT-05 | Every booking must identify a beneficiary, laboratory test and appointment slot. |
| CG-LT-06 | The selected test and appointment slot must belong to the same laboratory. |
| CG-LT-07 | An appointment slot must not have more than one active booking. |
| CG-LT-08 | Laboratories must verify beneficiary identity and eligibility for subsidized services. |
| CG-LT-09 | Every medical report must reference an identifiable booking. |
| CG-LT-10 | Every laboratory bill must reference an identifiable booking. |
| CG-LT-11 | Medical reports must only be accessible to authorized users. |
| CG-LT-12 | Laboratory subsidy and remaining payment amounts must be consistent with the applicable financial rules. |

## 14. Financial and Donation Management

| Rule ID | Business Rule |
|---|---|
| CG-FIN-01 | Every donation must have a unique transaction identifier. |
| CG-FIN-02 | Donation amounts must be greater than zero. |
| CG-FIN-03 | Donations must identify the donor or an approved anonymous donation classification. |
| CG-FIN-04 | Donations must retain the selected welfare category where applicable. |
| CG-FIN-05 | Payment records must maintain their amount, method and transaction status. |
| CG-FIN-06 | Successful payments may generate uniquely identified receipts. |
| CG-FIN-07 | Failed payments must not be treated as successfully received funds. |
| CG-FIN-08 | Subsidy percentages must remain between zero and one hundred percent. |
| CG-FIN-09 | Subsidy limits must not be negative. |
| CG-FIN-10 | Fund allocations must not exceed available confirmed funds. |
| CG-FIN-11 | Settlements must reference valid outstanding financial obligations. |
| CG-FIN-12 | Duplicate payment processing must be prevented. |
| CG-FIN-13 | Financial records must remain traceable and auditable. |
| CG-FIN-14 | Financial transaction corrections must preserve the original transaction history. |

## 15. Notification Management

| Rule ID | Business Rule |
|---|---|
| CG-NF-01 | Every notification must identify its intended recipient. |
| CG-NF-02 | Notifications must maintain their creation and delivery information. |
| CG-NF-03 | Beneficiaries must receive relevant application decision notifications. |
| CG-NF-04 | NGOs must receive relevant food collection status notifications. |
| CG-NF-05 | Relevant laboratory booking and account events may generate notifications. |
| CG-NF-06 | Notification content must not expose sensitive information to unauthorized recipients. |

## 16. Complaints and Feedback

| Rule ID | Business Rule |
|---|---|
| CG-FB-01 | Every complaint must have a unique reference number. |
| CG-FB-02 | Every beneficiary complaint must identify its submitting beneficiary. |
| CG-FB-03 | Complaints must maintain their current resolution status. |
| CG-FB-04 | Complaint responses must reference existing complaints. |
| CG-FB-05 | Every administrative response must identify its authorized responder. |
| CG-FB-06 | Feedback must identify the relevant welfare service. |
| CG-FB-07 | Ratings must comply with the approved rating scale. |
| CG-FB-08 | Complaint and feedback records must only be accessible to authorized users. |

## 17. AI-Assisted Services

| Rule ID | Business Rule |
|---|---|
| CG-AI-01 | Food demand predictions must identify the relevant location and prediction period. |
| CG-AI-02 | Predicted food quantities must not be negative. |
| CG-AI-03 | OCR results must reference their originating prescriptions. |
| CG-AI-04 | OCR processing must preserve the original prescription document. |
| CG-AI-05 | AI-extracted prescription information must not be treated as independently verified medical information. |
| CG-AI-06 | Chat messages must belong to identifiable chat sessions. |
| CG-AI-07 | Chatbot source references must identify the relevant knowledge sources where available. |
| CG-AI-08 | AI services must respect applicable data access and privacy restrictions. |

## 18. Administration and Audit

| Rule ID | Business Rule |
|---|---|
| CG-AD-01 | Administrative operations must require appropriate authorization. |
| CG-AD-02 | Significant changes to user and organization records must be auditable. |
| CG-AD-03 | Audit records must identify the actor, action, affected record and timestamp. |
| CG-AD-04 | NGO-related audit records must identify the relevant NGO where applicable. |
| CG-AD-05 | Audit records must preserve historical information. |
| CG-AD-06 | Ordinary application users must not modify or delete audit records. |
| CG-AD-07 | Audit records must only be accessible to appropriately authorized users. |
| CG-AD-08 | Administrative reports must be derived from authorized system records. |
| CG-AD-09 | Audit records must not contain plaintext passwords, authentication tokens or unnecessary sensitive information. |
| CG-AD-10 | License changes, beneficiary modifications and Digital ID status changes must be traceable. |

## 19. General Data Integrity and Security

| Rule ID | Business Rule |
|---|---|
| CG-DI-01 | Every persistent entity must have an identifiable primary identity. |
| CG-DI-02 | Mandatory business attributes must be provided before record completion. |
| CG-DI-03 | Relationships must reference valid associated records. |
| CG-DI-04 | Duplicate records must be prevented according to approved uniqueness requirements. |
| CG-DI-05 | Record deletion must not create invalid dependent records. |
| CG-DI-06 | Sensitive personal, medical and financial information must be protected. |
| CG-DI-07 | Date ranges must maintain chronological consistency. |
| CG-DI-08 | Concurrent operations must preserve business integrity. |
| CG-DI-09 | Historical financial and audit records must not be silently overwritten. |
| CG-DI-10 | Development and testing must use synthetic data rather than real beneficiary information. |
| CG-DI-11 | Cross-service references must use stable identifiers and appropriate consistency mechanisms. |
| CG-DI-12 | Physical foreign keys must respect the approved service database boundaries. |

## 20. Implementation Responsibility

Business rules will be enforced through appropriate combinations of database constraints, Django model validation, transactional operations and backend authorization.

### Database Responsibility

- Primary identity and uniqueness constraints.
- Local referential integrity.
- Mandatory attributes.
- Valid value ranges.
- Appropriate indexes.
- Transactional consistency.
- Schema migrations.

### Backend Responsibility

- Authentication and authorization.
- NGO access isolation.
- Eligibility verification.
- Subscription access enforcement.
- Audit-event generation.
- Cross-service validation.
- Notification generation.
- Business workflow transitions.

### Frontend Responsibility

- User input validation.
- Displaying account and application status.
- Displaying validation errors.
- Presenting authorized records.

Frontend validation must not replace backend or database integrity controls.

## 21. Design Decisions Requiring Approval

The following decisions require confirmation during logical database design:

- Whether beneficiary CNIC uniqueness applies globally or within an NGO.
- Whether beneficiaries may transfer between NGOs.
- Whether providers may maintain associations with multiple NGOs.
- Whether Digital ID reissuance requires historical card records.
- Whether trial duration means 30 days or one calendar month.
- Whether the five-beneficiary limit counts all registrations or only currently active beneficiaries.
- Whether anonymous financial donations are supported.
- Whether activity logs and audit logs require separate persistent entities.
- The exact feedback rating scale.
- Cross-service data synchronization and ownership policies.

## 22. References

- CareGrid Product Backlog
- CareGrid Sprint 1 Class Diagram
- CareGrid Sprint 2 Class Diagram
- CareGrid Sprint 2 Backlog
- CareGrid Conceptual Entity Inventory
- Existing Mobile Service Migration

## 23. Conclusion

These business rules establish the proposed integrity and operational requirements for the CareGrid conceptual data model. They will guide relationship specification, relational schema development, normalization, database constraints and PostgreSQL implementation.

The rules remain subject to stakeholder review and approval before physical database implementation.
