-- ThreatLens Postgres bootstrap (runs once, on first cluster init).
-- The audit_log table is created later by Alembic; this script prepares the
-- append-only enforcement function and a read-only audit role.

-- 1) Append-only enforcement: any UPDATE/DELETE on audit_log raises.
CREATE OR REPLACE FUNCTION prevent_audit_log_mutation()
RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_log is append-only: % is not permitted', TG_OP;
END;
$$ LANGUAGE plpgsql;

-- 2) Read-only role for auditors / BI tooling.
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'audit_reader') THEN
        CREATE ROLE audit_reader LOGIN PASSWORD 'audit_reader';
    END IF;
END
$$;

GRANT CONNECT ON DATABASE threatlens TO audit_reader;
GRANT USAGE ON SCHEMA public TO audit_reader;
ALTER DEFAULT PRIVILEGES FOR ROLE threatlens IN SCHEMA public
    GRANT SELECT ON TABLES TO audit_reader;
