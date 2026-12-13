# Normalization analysis

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Target 3NF for authoritative relations. Candidate dependencies below are proposed, not proven from production data. A surrogate PK alone does not establish 3NF.

| Relation | Candidate determinants | Analysis |
|---|---|---|
| users | id; email | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| roles | id; name | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| permissions | id; code | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| user_roles | id; user_id, role_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| role_permissions | id; role_id, permission_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| login_sessions | id; token_hash | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| email_challenges | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| kyc_profiles | id; user_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| kyc_documents | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| ngos | id; registration_number | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| ngo_profiles | id; ngo_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| ngo_memberships | id; ngo_id, user_reference_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| organization_documents | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| registration_requests | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| beneficiaries | id; user_reference_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| beneficiary_applications | id; reference_number | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| application_documents | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| digital_ids | id; unique_code | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| prescriptions | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| service_providers | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| restaurants | id; provider_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| pharmacies | id; provider_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| laboratories | id; provider_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| ngo_provider_associations | id; ngo_id, provider_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| sponsors | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| sponsor_accounts | id; account_number; sponsor_id, ngo_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| food_listings | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| listing_statuses | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| pickup_locations | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| collection_requests | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| pickups | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| distribution_records | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| distribution_targets | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| medicine_transactions | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| transaction_items | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| medicine_bills | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| subsidy_calculations | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| lab_tests | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| test_prices | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| appointment_slots | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| lab_bookings | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| medical_reports | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| lab_bills | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| donations | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| welfare_categories | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| payments | id; transaction_reference | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| receipts | id; receipt_number; payment_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| subsidy_rules | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| fund_allocations | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| settlements | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| subscription_plans | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| ngo_subscriptions | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| trials | id; subscription_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| subscription_histories | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| notifications | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| notification_templates | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| device_tokens | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| complaints | id; reference_number | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| complaint_responses | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| feedbacks | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| ratings | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| activity_logs | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| audit_logs | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| transaction_logs | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| reports | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| food_demand_predictions | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| ocr_results | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| chat_sessions | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| chat_messages | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| knowledge_documents | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| chat_source_references | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| beneficiary_ngo_histories | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| provider_memberships | id; service_provider_id, user_reference_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| trial_registrations | id; trial_id, beneficiary_reference_id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |
| volunteer_contributions | id | Atomic columns; non-key attributes assumed dependent on candidate key; verify additional business FDs |

Examples: UserRole separates repeating roles (1NF); assignment attributes depend on user+role pair (2NF); NGO contact details belong to NGOs, not memberships (3NF). TestPrice separates price history; provider common details belong to service_providers, specialization names may be aliases or redundant and need review. Trial dates/limits and subscription terms may duplicate entitlement data; treat as immutable snapshots or remove. FundAllocation NGO/category may be determined by donation; retain only if independent allocation context is approved. LabBill and MedicineTransaction calculated totals are controlled snapshots; reconcile with items/rules. Mobile projection deliberately denormalized. Audit JSON is event payload, not a substitute for normalized relations. Formal FD validation and lossless decomposition review pending.
