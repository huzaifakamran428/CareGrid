# Sprint 2 database alignment (15 December 2026)

Source: CareGrid Database Engineering & Backend Integration Handbook, baseline f0b27bc, sections 4–5 and 8.

## Authoritative core
The existing 24 physical models are retained. Organization service owns migrations. The new licensing migration replaces the 30-day trial constraint with five days, caps longer existing trial periods without resetting usage, and records shortened subscription dates in subscription history. Annual plans are unaffected. Rollback restores the old plan constraint but deliberately does not extend shortened entitlements. Backup first; reconcile inconsistent historical trial dates before migration.

`organization_service.apps.ngos.domain` is an internal transactional service layer for NGO registration/profile/documents, membership-admin evidence review and approval, trial subscription and ledger, NGO administrator association, beneficiary eligibility and documents, and annual administrator Digital ID issuance. It uses core UUIDs and foreign keys, not local registration UUIDs. Trial quota is locked on the NGO/subscription/trial; annual capacity follows the configured plan (no invented price or capacity). Required evidence references must already be stored in protected storage. The service expects verified external identity UUIDs and role claims; it is not an HTTP API. It does not validate identity ownership or store passwords itself.

## Integration boundary
The existing SQLite dashboards remain local-only. The mobile PostgreSQL read adapter remains read-only. Do not point the existing local portal at the core database or copy records by email, name or CNIC. Before switching the portal: implement central auth/RBAC and UUID provisioning, authorized API transport, protected upload storage, idempotent identity mapping/backfill and cross-service audit delivery. Then wire forms to core service calls, replace local membership controls with subscription lifecycle services (including suspension, renewal and audited expiry), and verify all tenant operations. The future 75-table design remains proposed. No production data migration or deployment has been performed.

## Verification
CI runs the new core workflow check on a disposable PostgreSQL database after the actual core migrations. It exercises approval evidence, tenant membership, quota, beneficiary review and Digital ID rules. Run core `makemigrations --check --dry-run` and `migrate --plan` before migrating an existing database. Never edit historical migrations. Existing mobile migrations are unchanged.
