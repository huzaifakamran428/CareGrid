# CareGrid — Conceptual Entity Inventory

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

This document defines the conceptual entities and business attributes required by the CareGrid welfare management platform. It provides the foundation for the complete system ERD, relational schema, normalization, data dictionary and subsequent PostgreSQL implementation.

## 3. Authentication and Access Management

**Service:** auth_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| User | user_id, full_name, email, password_hash, phone, account_status, created_at, updated_at | Represents an authenticated system user. |
| Role | role_id, name, description | Defines system access roles. |
| Permission | permission_id, code, description | Defines authorized system operations. |
| UserRole | assignment_id, user_reference, role_reference, assigned_at | Associates users with roles. |
| RolePermission | assignment_id, role_reference, permission_reference | Associates roles with permissions. |
| LoginSession | session_id, user_reference, token_hash, created_at, expires_at, revoked_at | Maintains authentication sessions. |
| EmailChallenge | challenge_id, user_reference, code_hash, expires_at, attempts, consumed | Supports secure email verification. |
| KYCProfile | profile_id, user_reference, verification_status, verified_at | Maintains identity verification information. |
| KYCDocument | document_id, profile_reference, document_type, storage_reference, uploaded_at | Maintains supporting identity documents. |

Supported roles include System Administrator, Membership Administrator, NGO Administrator, Beneficiary, Restaurant, Pharmacy, Laboratory and Sponsor.

## 4. NGO and Organization Management

**Service:** organization_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| NGO | ngo_id, name, registration_number, email, phone, address, status, created_at | Represents a registered welfare organization. |
| NGOProfile | profile_id, ngo_reference, description, logo, website, contact_person | Maintains additional organization information. |
| NGOMembership | membership_id, ngo_reference, user_reference, designation, status, joined_at | Associates authorized users with an NGO. |
| OrganizationDocument | document_id, organization_reference, document_type, storage_reference, uploaded_at, verification_status | Maintains organization registration documents. |
| RegistrationRequest | request_id, requesting_ngo, applicant_reference, applicant_type, status, submitted_at, reviewed_by, reviewed_at, rejection_reason | Records organization and provider approval requests. |

## 5. Beneficiary Management

**Service:** beneficiary_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| Beneficiary | beneficiary_id, user_reference, ngo_reference, full_name, CNIC, date_of_birth, gender, phone, address, picture_reference, account_status | Maintains beneficiary identity and welfare information. |
| BeneficiaryApplication | application_id, beneficiary_reference, reference_number, employment_status, monthly_income, household_size, assistance_reason, submission_date, application_status, reviewed_by, reviewed_at, rejection_reason | Records applications for welfare assistance. |
| ApplicationDocument | document_id, application_reference, document_type, storage_reference, uploaded_at, verification_status | Maintains documents submitted with beneficiary applications. |
| DigitalID | digital_id, beneficiary_reference, unique_code, card_status, issued_at, expires_at, updated_at | Represents the unique beneficiary welfare identification card. |
| Prescription | prescription_id, beneficiary_reference, storage_reference, uploaded_at, prescription_date, status | Maintains beneficiary prescriptions. |

Supported application documents include CNIC, beneficiary picture, utility bills, bank statements and salary slips where applicable.

## 6. Service Provider Management

**Service:** organization_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| ServiceProvider | provider_id, provider_type, name, contact_person, email, phone, address, registration_status | Represents common service provider information. |
| Restaurant | restaurant_id, provider_reference, business_name, food_type | Represents a food donation provider. |
| Pharmacy | pharmacy_id, provider_reference, business_name, license_number | Represents a subsidized medicine provider. |
| Laboratory | laboratory_id, provider_reference, lab_name, license_number, lab_type | Represents a diagnostic laboratory. |
| NGOProviderAssociation | association_id, ngo_reference, provider_reference, association_status, registered_at | Associates NGOs with their registered service providers. |

Provider-specific registration documents are represented through OrganizationDocument at the conceptual level.

## 7. Sponsor Management

**Service:** organization_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| Sponsor | sponsor_id, full_name, organization_name, email, phone, sponsor_type, status | Represents an individual or organizational sponsor. |
| SponsorAccount | account_id, sponsor_reference, ngo_reference, user_reference, account_number, account_status, created_at | Represents a sponsor portal account associated with an NGO. |

## 8. Food Donation and Redistribution

**Service:** food_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| FoodListing | listing_id, restaurant_reference, food_name, description, quantity, unit, preparation_time, collection_deadline, status, created_at | Represents available surplus food. |
| ListingStatus | status_id, listing_reference, previous_status, new_status, changed_at | Records food listing status changes. |
| PickupLocation | location_id, restaurant_reference, address, latitude, longitude, instructions | Maintains food collection locations. |
| CollectionRequest | request_id, listing_reference, ngo_reference, initiated_by, requested_quantity, request_date, status, response_date | Records food collection requests initiated by an NGO or restaurant. |
| Pickup | pickup_id, request_reference, collected_quantity, collection_time, pickup_status | Records food collection activities. |
| DistributionRecord | distribution_id, pickup_reference, ngo_reference, distributed_quantity, distribution_date, location | Records redistribution of collected food. |
| DistributionTarget | target_id, distribution_reference, beneficiary_reference, recipient_group, allocated_quantity | Identifies recipients or recipient groups receiving food. |

## 9. Subsidized Medicine Management

**Service:** pharmacy_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| MedicineTransaction | transaction_id, pharmacy_reference, beneficiary_reference, prescription_reference, transaction_date, total_amount, subsidy_amount, payable_amount, status | Records subsidized medicine transactions. |
| TransactionItem | item_id, transaction_reference, medicine_name, dosage, quantity, unit_price | Maintains individual medicine transaction items. |
| MedicineBill | bill_id, transaction_reference, bill_number, storage_reference, amount, uploaded_at, payment_status | Maintains medicine transaction bills. |
| SubsidyCalculation | calculation_id, transaction_reference, rule_reference, eligible_amount, subsidy_amount, calculated_at | Records calculated medicine subsidies. |

## 10. Subsidized Laboratory Management

**Service:** lab_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| LabTest | test_id, laboratory_reference, test_name, description, availability_status | Represents available laboratory tests. |
| TestPrice | price_id, test_reference, standard_price, subsidized_price, effective_from, effective_until | Maintains laboratory test pricing. |
| AppointmentSlot | slot_id, laboratory_reference, start_time, end_time, availability_status | Represents available appointment slots. |
| LabBooking | booking_id, beneficiary_reference, test_reference, slot_reference, booking_date, status | Records laboratory appointments. |
| MedicalReport | report_id, booking_reference, storage_reference, report_date, uploaded_at | Maintains laboratory medical reports. |
| LabBill | bill_id, booking_reference, bill_number, total_amount, subsidy_amount, remaining_amount, storage_reference, payment_status | Records laboratory service bills. |

## 11. Financial and Donation Management

**Service:** finance_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| Donation | donation_id, donor_reference, ngo_reference, category_reference, amount, donation_date, status | Records financial contributions. |
| WelfareCategory | category_id, name, description, status | Defines welfare contribution categories. |
| Payment | payment_id, donation_reference, subscription_reference, amount, payment_method, transaction_reference, payment_date, status | Records financial payment transactions. |
| Receipt | receipt_id, payment_reference, receipt_number, issued_at | Represents payment acknowledgments. |
| SubsidyRule | rule_id, service_type, percentage, monthly_limit, effective_from, effective_until, status | Defines subsidy percentages and limits. |
| FundAllocation | allocation_id, donation_reference, ngo_reference, category_reference, allocated_amount, allocated_at | Records allocation of donated funds. |
| Settlement | settlement_id, ngo_reference, provider_reference, bill_reference, amount, settlement_date, status | Records financial settlements with service providers. |

## 12. NGO Subscription and Licensing

**Service:** subscription_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| SubscriptionPlan | plan_id, plan_name, plan_type, duration, price, beneficiary_limit, status | Defines trial and annual licensing plans. |
| NGOSubscription | subscription_id, ngo_reference, plan_reference, start_date, expiry_date, subscription_status | Records NGO subscription periods. |
| Trial | trial_id, subscription_reference, trial_start_date, trial_end_date, beneficiary_limit | Represents an NGO trial period. |
| SubscriptionHistory | history_id, subscription_reference, action, previous_status, new_status, changed_by, changed_at | Records subscription and license changes. |

The trial period is one month with a maximum of five registered beneficiaries. Continued access requires an appropriate active license.

## 13. Notification Management

**Service:** notification_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| Notification | notification_id, recipient_reference, template_reference, title, message, event_reference, created_at, read_at, delivery_status | Maintains system notifications. |
| NotificationTemplate | template_id, event_type, title_template, message_template | Defines reusable notification content. |
| DeviceToken | token_id, user_reference, device_token, device_type, status, updated_at | Supports mobile notification delivery. |

## 14. Complaints and Feedback

**Service:** feedback_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| Complaint | complaint_id, beneficiary_reference, reference_number, subject, description, status, submitted_at | Records beneficiary complaints. |
| ComplaintResponse | response_id, complaint_reference, responder_reference, response_text, responded_at | Records authorized responses to complaints. |
| Feedback | feedback_id, beneficiary_reference, service_reference, service_type, comments, submitted_at | Records service feedback. |
| Rating | rating_id, feedback_reference, score, criteria | Records service ratings. |

## 15. Administration and Audit

**Service:** admin_service

| Entity | Business Attributes | Responsibility |
|---|---|---|
| ActivityLog | activity_id, user_reference, ngo_reference, action, entity_type, entity_reference, description, timestamp | Records user and NGO activities. |
| AuditLog | audit_id, actor_reference, ngo_reference, action, affected_entity, affected_record, change_details, timestamp, outcome | Maintains accountable system changes. |
| TransactionLog | log_id, transaction_reference, transaction_type, status, amount, timestamp | Records financial transaction events. |
| Report | report_id, report_type, generated_by, period_start, period_end, storage_reference, generated_at | Represents generated administrative reports. |

Dashboard information is derived from existing system records and does not necessarily require an independent persistent entity.

## 16. AI-Assisted Services

**Services:** Food Demand Prediction, Prescription OCR and RAG Chatbot

| Entity | Business Attributes | Responsibility |
|---|---|---|
| FoodDemandPrediction | prediction_id, ngo_reference, location, prediction_date, predicted_quantity, confidence, generated_at | Stores food demand prediction results. |
| OCRResult | result_id, prescription_reference, extracted_text, confidence, processing_status, processed_at | Maintains extracted prescription information. |
| ChatSession | session_id, user_reference, started_at, ended_at, status | Represents AI assistant conversations. |
| ChatMessage | message_id, session_reference, sender_type, content, created_at | Maintains individual conversation messages. |
| KnowledgeDocument | document_id, title, source_reference, content_reference, version, indexed_at | Represents chatbot knowledge sources. |
| ChatSourceReference | reference_id, message_reference, document_reference, excerpt | Associates generated responses with supporting knowledge sources. |

## 17. Existing Mobile Migration Compatibility

The existing mobile service migration defines Beneficiary, EmailChallenge and MobileSession.

The conceptual model separates beneficiary information from Digital ID information to establish clearer ownership and lifecycle management.

The existing migration must remain unchanged. Compatibility between the mobile service and the authoritative beneficiary records will be addressed during logical and physical database design.

MobileSession is represented conceptually by LoginSession. The mobile Beneficiary model is considered a potential service-specific projection rather than an additional authoritative beneficiary entity.

## 18. Design Constraints

- NGO-owned records must have identifiable organization ownership.
- Digital IDs must be unique.
- Sensitive identity, medical and financial information must be protected.
- Authentication credentials and verification codes must not be stored in plaintext.
- Cross-service relationships represent conceptual associations and do not automatically imply physical database foreign keys.
- Physical data types, primary keys, foreign keys, indexes and normalization decisions will be finalized during S2-02.
- PostgreSQL models and migrations will be implemented during S2-03.

## 19. References

- CareGrid Product Backlog
- CareGrid Sprint 1 Class Diagram
- CareGrid Sprint 2 Class Diagram
- CareGrid Sprint 2 Backlog
- Existing CareGrid backend service structure
- Existing mobile service migration 0001_initial.py

## 20. Conclusion

This inventory establishes the proposed conceptual data model for the complete CareGrid platform. It provides the foundation for relationship specification, business rule documentation, conceptual ERD validation and logical database design.
