-- Run with psql as postgres, connected to postgres, outside a transaction.
\set ON_ERROR_STOP on
SELECT 'CREATE DATABASE ' || quote_ident(name) || ' OWNER caregrid_dev'
FROM (VALUES ('caregrid_core_db'), ('caregrid_auth_db'), ('caregrid_admin_db'), ('caregrid_mobile_db'), ('caregrid_food_db'), ('caregrid_pharmacy_db'), ('caregrid_lab_db'), ('caregrid_finance_db'), ('caregrid_feedback_db'), ('caregrid_notification_db')) AS wanted(name)
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = wanted.name)
\gexec
SELECT datname, pg_get_userbyid(datdba) AS owner FROM pg_database WHERE datname LIKE 'caregrid_%' ORDER BY datname;
