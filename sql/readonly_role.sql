-- Run ONCE in the Supabase SQL Editor. Replace the password first.
-- The dashboard's AI assistant connects with this read-only role.
CREATE ROLE app_readonly LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD';
GRANT USAGE ON SCHEMA public TO app_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO app_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO app_readonly;
ALTER ROLE app_readonly SET default_transaction_read_only = on;
-- Re-run only the GRANT SELECT line after the pipeline creates new tables.-- Run ONCE in the Supabase SQL Editor (after the pipeline has created the tables).
-- Change the password first: letters, digits and underscores only.

-- 1. Read-only login for the dashboard's AI assistant
CREATE ROLE app_readonly LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD';
GRANT USAGE ON SCHEMA public TO app_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO app_readonly;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT ON TABLES TO app_readonly;
ALTER ROLE app_readonly SET default_transaction_read_only = on;

-- 2. Hardening: Supabase's public API roles should not touch these tables
REVOKE ALL ON ALL TABLES IN SCHEMA public FROM anon, authenticated;
ALTER DEFAULT PRIVILEGES IN SCHEMA public REVOKE ALL ON TABLES FROM anon, authenticated;

-- If you re-run the pipeline and new tables appear, re-run only this line:
-- GRANT SELECT ON ALL TABLES IN SCHEMA public TO app_readonly;