# Schema design decisions

**Status:** Proposed logical design; not approved DDL. Source: S2-01 ZIP entity inventory, relationships and business rules; product backlog Pasted markdown(1).md. New choices are working assumptions.

Working assumptions: independent service databases, UUID new entities, globally unique verified CNIC, one current NGO with proposed history, historical Digital IDs with one active, configurable trial duration (30 days vs calendar month unresolved), five successful registrations proposed counting policy, multiple NGO-provider/sponsor associations, central identity, protected external documents, archival subject to deletion rights, exact money, separate audit/activity logs, mobile projection, 3NF, preserved migrations, synthetic data.

Four candidate extensions: BeneficiaryNGOHistory, ProviderMembership, TrialRegistration, VolunteerContribution. All require approval and S2-01 reconciliation. DP-01 requires NGO/category; anonymous/general funds not assumed. RegistrationRequest uses exclusive applicant references; organization documents exclusive owner; payment and settlement exclusive purpose. Provider specialization exclusivity, status transitions, historical snapshots, retention, AI database topology and integration consistency remain pending. No physical implementation authorized.
