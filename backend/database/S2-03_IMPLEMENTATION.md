# CareGrid — S2-03 Database implementation and handover

## Scope and status
PostgreSQL development configuration, NGO-related models, migrations, indexes, integrity constraints and synthetic fixtures. Migration execution and initial seed insertion were verified from developer terminal output on 2026-12-13. Repeatability and integrity/rollback test results remain pending documented evidence. This is not production certification.

## Architecture
Hybrid database-per-service architecture: organization, beneficiary and subscription share `caregrid_core_db`, with organization_service as migration owner. Administration uses `caregrid_admin_db`. Separate databases are provisioned for auth, mobile, food, pharmacy, lab, finance, feedback and notification. Cross-database references are external identifiers, not PostgreSQL foreign keys. AI persistence is deferred.

Development: Python 3.14.11, Django 5.2.20, PostgreSQL 19.0, localhost:5433, role caregrid_dev. Use backend/.env.example to configure backend/.env locally; never commit credentials. Install backend/requirements-database.txt into the virtual environment. Initialize databases using backend/database/init/create_databases.sql as a database administrator after checking existing databases.

## Physical schema
| Module | Tables |
|---|---|
| Organization | ngos, ngo_profiles, ngo_memberships, service_providers, organization_documents, ngo_provider_associations |
| Beneficiary | beneficiaries, beneficiary_applications, application_documents, digital_ids |
| Sponsor | sponsors, sponsor_accounts |
| Approvals | registration_requests |
| Provider specializations | laboratories, pharmacies, restaurants |
| Licensing | subscription_plans, ngo_subscriptions, subscription_histories, trials, trial_registrations |
| Administration | activity_logs, audit_logs, transaction_logs |

21 core and 3 administration business tables; each database also has django_content_type and django_migrations. 13 migrations applied successfully across both databases. Conceptual and logical designs are under docs/05_architecture/erd; data dictionary under docs/05_architecture/data_dictionary. The logical design covers more than the implemented Sprint 2 scope.

## Migration runbook
From repository root with the virtual environment active, verify database names and role using Django shell and SELECT current_database(), current_user. Review migration plans and back up any existing data before changes.

```powershell
python backend/services/organization_service/manage.py makemigrations --check --dry-run
python backend/services/admin_service/manage.py makemigrations --check --dry-run
python backend/services/organization_service/manage.py migrate --plan
python backend/services/admin_service/manage.py migrate --plan
python backend/services/organization_service/manage.py migrate
python backend/services/admin_service/manage.py migrate
python backend/services/organization_service/manage.py showmigrations
python backend/services/admin_service/manage.py showmigrations
```
Do not independently migrate the other two core services. Do not rewrite applied migrations.

## Synthetic fixtures
Run the following in local development only, core first:
```powershell
python backend/services/organization_service/manage.py shell -c "exec(open('backend/database/seed_data/synthetic_demo/seed.py', encoding='utf-8').read())"
python backend/services/admin_service/manage.py shell -c "exec(open('backend/database/seed_data/synthetic_demo/seed.py', encoding='utf-8').read())"
```
Initial observed results: core created=90, admin created=3. Three NGOs, nine beneficiaries, three Digital IDs and three subscriptions were queried successfully. Deterministic UUIDs and get_or_create are intended to avoid duplicates; rerun evidence is pending. Expected rerun: created=0 for both databases. Existing fixtures are not refreshed. External identity/payment/document references are fictional. Annual price and capacity are demonstration values.

## Integrity and rollback
Create disposable caregrid_core_test_db and caregrid_admin_test_db owned by caregrid_dev, checking they do not already contain valuable data. Override DB_CORE_NAME and DB_ADMIN_NAME in the current PowerShell process, verify both database names and role, then migrate both. Run backend/database/tests/integrity.py through each service's Django shell using exec(open(..., encoding='utf-8').read(), {}). The script seeds test fixtures, attempts invalid writes, checks rollback and reverses/reapplies project migrations. It is destructive to project tables in the test databases; never use on development or production data. Record actual output, failures and counts rather than assuming success. Remove both environment overrides after testing and verify development connectivity and nine beneficiary records.

## Known limitations and decisions
- Trial duration is provisionally 30 days; calendar-month interpretation needs approval. Trial capacity is five, but aggregate quota and concurrency enforcement require application logic.
- Annual duration is provisionally 12 months. Automatic expiry, renewal rules and historical overlap enforcement are not complete.
- Verified CNIC uniqueness and one active Digital ID are database constraints; identity verification and approval eligibility are application responsibilities.
- NGO ownership relationships do not implement authorization or tenant isolation by themselves. External references are not validated by cross-database foreign keys.
- Provider subtype consistency, secure document storage, authentication integration, audit event generation and mobile synchronization require further implementation.
- Remaining product modules, production hardening, backup/restore drills and API testing are outside this verified implementation.

## Delivery evidence
S2-01 conceptual design commit ae4aa15; S2-02 logical design commit 054b0c2; S2-03 model/migration commit 43a1ef8; seed commit 0888625 (push verified). Test commit and final documentation commit: pending evidence. Work exclusively on feature/database; do not merge other branches or stage unrelated Android files.
