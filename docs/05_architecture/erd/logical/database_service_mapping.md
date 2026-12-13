# Database and service ownership

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

| Service | Proposed database | Tables |
|---|---|---|
| auth_service | caregrid_auth_db | users, roles, permissions, user_roles, role_permissions, login_sessions, email_challenges, kyc_profiles, kyc_documents |
| organization_service | caregrid_core_db | ngos, ngo_profiles, ngo_memberships, organization_documents, registration_requests, service_providers, restaurants, pharmacies, laboratories, ngo_provider_associations, sponsors, sponsor_accounts, provider_memberships |
| beneficiary_service | caregrid_core_db | beneficiaries, beneficiary_applications, application_documents, digital_ids, prescriptions, beneficiary_ngo_histories |
| food_service | caregrid_food_db | food_listings, listing_statuses, pickup_locations, collection_requests, pickups, distribution_records, distribution_targets |
| pharmacy_service | caregrid_pharmacy_db | medicine_transactions, transaction_items, medicine_bills, subsidy_calculations |
| lab_service | caregrid_lab_db | lab_tests, test_prices, appointment_slots, lab_bookings, medical_reports, lab_bills |
| finance_service | caregrid_finance_db | donations, welfare_categories, payments, receipts, subsidy_rules, fund_allocations, settlements, volunteer_contributions |
| subscription_service | caregrid_core_db | subscription_plans, ngo_subscriptions, trials, subscription_histories, trial_registrations |
| notification_service | caregrid_notification_db | notifications, notification_templates, device_tokens |
| feedback_service | caregrid_feedback_db | complaints, complaint_responses, feedbacks, ratings |
| admin_service | caregrid_admin_db | activity_logs, audit_logs, transaction_logs, reports |
| mobile_service | caregrid_mobile_db |  |
| ai_service | pending AI persistence | food_demand_predictions, ocr_results, chat_sessions, chat_messages, knowledge_documents, chat_source_references |

Mobile owns existing projection/auth compatibility records. AI persistence topology pending. Organization, beneficiary and subscription share the core database; same-database references are physical FKs. One coordinated Django migration project must own all core apps; other services must not independently migrate those tables. Cross-database reads via approved API/events; no cross-database FK. Transactional outbox/idempotent consumers and reconciliation proposed, not implemented.
