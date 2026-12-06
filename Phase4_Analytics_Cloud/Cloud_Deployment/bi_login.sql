-- Optional one-time provisioning by the database owner after roles.sql.
-- Intentionally fails if the name is taken. Set a unique secret privately with psql.
BEGIN;
CREATE ROLE tre_dashboard LOGIN NOINHERIT NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION NOBYPASSRLS;
GRANT tre_p4_bi TO tre_dashboard;
ALTER ROLE tre_dashboard SET default_transaction_read_only = on;
ALTER ROLE tre_dashboard SET statement_timeout = '15s';
COMMIT;
