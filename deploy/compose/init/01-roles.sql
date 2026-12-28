-- Runs once, when the database volume is empty.
-- tradeguard_owner changes the schema. tradeguard_app is what the API uses.
\set ON_ERROR_STOP on
\getenv owner_password DB_OWNER_PASSWORD
\getenv app_password DB_APP_PASSWORD

CREATE ROLE tradeguard_owner LOGIN PASSWORD :'owner_password';
CREATE ROLE tradeguard_app LOGIN PASSWORD :'app_password';
CREATE DATABASE tradeguard OWNER tradeguard_owner;
REVOKE ALL ON DATABASE tradeguard FROM PUBLIC;
GRANT CONNECT ON DATABASE tradeguard TO tradeguard_app;

\connect tradeguard
ALTER SCHEMA public OWNER TO tradeguard_owner;
REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE ON SCHEMA public TO tradeguard_app;
