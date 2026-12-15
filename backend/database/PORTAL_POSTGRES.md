# Local PostgreSQL portal setup

The Django web portal and Flutter mobile endpoints can run in PostgreSQL portal mode (caregrid_mobile_db). The organization API separately uses the canonical core, identity and audit databases. These are not synchronized; do not assume that an NGO created in one interface appears in the other. The legacy read-only core mode is still available. Never point the portal at caregrid_core_db.

Stop servers, back up mobile.sqlite3, and activate the existing venv. From the repository root:

```sh
python -m pip install -r backend/requirements-database.txt -r backend/services/mobile_service/requirements.txt -r backend/services/auth_service/requirements.txt
export CAREGRID_LOCAL_DEV=1 CAREGRID_SQLITE=1 CAREGRID_PORTAL_POSTGRES=0 CAREGRID_INTEGRATED_ADMIN=1
python backend/services/mobile_service/manage.py migrate
export CAREGRID_PORTAL_POSTGRES=1 CAREGRID_SQLITE=0
python backend/services/mobile_service/manage.py migrate
# Run only once, on an empty target, if migrating existing records:
python backend/services/mobile_service/manage.py import_local_portal
python backend/services/mobile_service/manage.py check
python backend/services/mobile_service/manage.py runserver 127.0.0.1:8000
```

Connection credentials are read from backend/.env (existing shell variables override it). The import retains user IDs, password hashes, applications, documents, NGO links, beneficiary records, cards, photos, correction and activity history; sessions and OTPs are intentionally excluded. Use separate browser profiles or private windows for concurrent accounts; tabs in one browser profile share a cookie. Sign in again after switching databases. No records are deleted from SQLite.

For the central API, in another terminal with the same backend environment, apply organization migrations on identity, audit, and default aliases, then start organization_service on port 8001. The API dashboard is /api/docs/. Shared identity and protected document integration with the live portal are outstanding.
