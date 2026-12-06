-- Run as the designated warehouse owner with CREATEROLE in the coursework environment.
BEGIN;
DO $$ BEGIN
    IF NOT EXISTS (SELECT FROM pg_roles WHERE rolname='tre_p4_bi') THEN
        CREATE ROLE tre_p4_bi NOLOGIN;
    END IF;
END $$;
REVOKE ALL ON SCHEMA tre_dw FROM PUBLIC;
REVOKE ALL ON ALL TABLES IN SCHEMA tre_dw FROM PUBLIC;
GRANT USAGE ON SCHEMA tre_dw TO tre_p4_bi;
GRANT SELECT ON tre_dw.dashboard_sales TO tre_p4_bi;
COMMIT;
-- Grant tre_p4_bi to the dedicated BI login separately in the target environment.
