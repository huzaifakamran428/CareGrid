# Integrity constraints

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

## users
- Unique: email

## roles
- Unique: name

## permissions
- Unique: code

## user_roles
- Unique: user_id, role_id

## role_permissions
- Unique: role_id, permission_id

## login_sessions
- Unique: token_hash

## email_challenges
- Unique: PK

## kyc_profiles
- Unique: user_id

## kyc_documents
- Unique: PK

## ngos
- Unique: registration_number

## ngo_profiles
- Unique: ngo_id

## ngo_memberships
- Unique: ngo_id, user_reference_id

## organization_documents
- Unique: PK
- Exactly one of NGO, ServiceProvider references is populated (XOR).
## registration_requests
- Unique: PK
- Exactly one of NGO, ServiceProvider, Sponsor references is populated (XOR).
- Rejected status requires rejection_reason; reviewed decisions require reviewer and timestamp.
## beneficiaries
- Unique: user_reference_id
- Partial unique canonical CNIC where cnic_verified_at IS NOT NULL; require CNIC when verified.
- CNIC format: 13 ASCII digits; approved NGO-managed records require NGO reference.
## beneficiary_applications
- Unique: reference_number
- Rejected status requires rejection_reason; reviewed decisions require reviewer and timestamp.
- monthly_income >= 0
## application_documents
- Unique: PK

## digital_ids
- Unique: unique_code
- Partial unique beneficiary_id where card_status = active; expired cards must be transitioned before new issuance.
## prescriptions
- Unique: PK

## service_providers
- Unique: PK

## restaurants
- Unique: provider_id

## pharmacies
- Unique: provider_id

## laboratories
- Unique: provider_id

## ngo_provider_associations
- Unique: ngo_id, provider_id

## sponsors
- Unique: PK

## sponsor_accounts
- Unique: account_number; sponsor_id, ngo_id

## food_listings
- Unique: PK
- quantity >= 0
## listing_statuses
- Unique: PK

## pickup_locations
- Unique: PK

## collection_requests
- Unique: PK
- requested_quantity >= 0
## pickups
- Unique: PK
- collected_quantity >= 0
## distribution_records
- Unique: PK
- distributed_quantity >= 0
## distribution_targets
- Unique: PK
- allocated_quantity >= 0
## medicine_transactions
- Unique: PK
- payable_amount = total_amount - subsidy_amount; subsidy_amount <= total_amount.
- total_amount >= 0
- subsidy_amount >= 0
- payable_amount >= 0
## transaction_items
- Unique: PK
- quantity >= 0
- unit_price >= 0
## medicine_bills
- Unique: PK
- amount >= 0
## subsidy_calculations
- Unique: PK
- eligible_amount >= 0
- subsidy_amount >= 0
## lab_tests
- Unique: PK

## test_prices
- Unique: PK
- End/expiry must follow start/effective date; nullable end means open-ended where applicable.
- standard_price >= 0
- subsidized_price >= 0
## appointment_slots
- Unique: PK
- End/expiry must follow start/effective date; nullable end means open-ended where applicable.
## lab_bookings
- Unique: PK
- Partial unique slot_id for active bookings; define active states before implementation. Validate test and slot belong to same laboratory.
## medical_reports
- Unique: PK

## lab_bills
- Unique: PK
- remaining_amount = total_amount - subsidy_amount; subsidy_amount <= total_amount.
- total_amount >= 0
- subsidy_amount >= 0
- remaining_amount >= 0
## donations
- Unique: PK
- amount >= 0
## welfare_categories
- Unique: PK

## payments
- Unique: transaction_reference
- Exactly one donation or subscription reference is populated.
- amount >= 0
## receipts
- Unique: receipt_number; payment_id

## subsidy_rules
- Unique: PK
- End/expiry must follow start/effective date; nullable end means open-ended where applicable.
- percentage >= 0 and <= 100
- monthly_limit >= 0
## fund_allocations
- Unique: PK
- allocated_amount >= 0
## settlements
- Unique: PK
- Exactly one of MedicineBill, LabBill references is populated (XOR).
- amount >= 0
## subscription_plans
- Unique: PK
- price >= 0
## ngo_subscriptions
- Unique: PK
- End/expiry must follow start/effective date; nullable end means open-ended where applicable.
- purchased_price >= 0
## trials
- Unique: subscription_id
- End/expiry must follow start/effective date; nullable end means open-ended where applicable.
## subscription_histories
- Unique: PK

## notifications
- Unique: PK

## notification_templates
- Unique: PK

## device_tokens
- Unique: PK

## complaints
- Unique: reference_number

## complaint_responses
- Unique: PK

## feedbacks
- Unique: PK

## ratings
- Unique: PK

## activity_logs
- Unique: PK

## audit_logs
- Unique: PK

## transaction_logs
- Unique: PK
- Exactly one of Payment, Settlement references is populated (XOR).
- amount >= 0
## reports
- Unique: PK

## food_demand_predictions
- Unique: PK
- End/expiry must follow start/effective date; nullable end means open-ended where applicable.
- predicted_quantity >= 0
- confidence >= 0 and <= 100
## ocr_results
- Unique: PK
- confidence >= 0 and <= 100
## chat_sessions
- Unique: PK

## chat_messages
- Unique: PK

## knowledge_documents
- Unique: PK

## chat_source_references
- Unique: PK

## beneficiary_ngo_histories
- Unique: PK
- Non-overlapping ownership periods per beneficiary; one open period; current owner synchronized transactionally.
## provider_memberships
- Unique: service_provider_id, user_reference_id

## trial_registrations
- Unique: trial_id, beneficiary_id

## volunteer_contributions
- Unique: PK


## Cross-row and service rules
Trial max five requires entitlement locking and idempotent registration ledger; core transaction with row locking and unique ledger entry required; cross-database operations still require reservation/compensation as appropriate. Food collected <= accepted quantity, distribution <= pickup, allocations <= confirmed donations, subsidy limits across transactions require transactional aggregate enforcement. No ordinary CHECK can enforce these across rows. Provider specialization exactly one; validate transaction NGO snapshots, payment purpose, approval transitions and external references. Audit events generated by backend tasks. Status vocabularies and retention pending.
