-- Executed once by the official PostgreSQL image on an empty, dedicated volume.
-- The API never receives the bootstrap user's password.
BEGIN;
DO $role$
DECLARE
    app_secret text := rtrim(pg_read_file('/run/secrets/db-password'), E'\r\n');
    admin_secret text := rtrim(pg_read_file('/run/secrets/db-admin-password'), E'\r\n');
BEGIN
    IF least(length(app_secret), length(admin_secret)) < 24 OR app_secret = admin_secret THEN
        RAISE EXCEPTION 'Set two different database passwords of at least 24 characters each';
    END IF;
    EXECUTE format('CREATE ROLE reachly LOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOREPLICATION PASSWORD %L', app_secret);
END
$role$;
REVOKE ALL ON DATABASE reachly FROM PUBLIC;
GRANT CONNECT ON DATABASE reachly TO reachly;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO reachly;
COMMIT;
