-- Runs once, the first time the local Docker database starts.
-- Creates the three database users from BACKEND-SCHEMA.md section 4, and two databases:
--   frontdesk       daily local work
--   frontdesk_test  automated tests, wiped by the tests
--
-- These passwords are for the local Docker database only. Its port is bound to this
-- computer (127.0.0.1), so nothing else can reach it. Neon users get real passwords,
-- which live only in .env and Parameter Store.

CREATE ROLE frontdesk_owner LOGIN PASSWORD 'frontdesk_local';   -- migrations only
CREATE ROLE frontdesk_setup LOGIN PASSWORD 'frontdesk_local';   -- demo copies, limits, cleanup
CREATE ROLE frontdesk_app   LOGIN PASSWORD 'frontdesk_local';   -- every normal request

CREATE DATABASE frontdesk      OWNER frontdesk_owner;
CREATE DATABASE frontdesk_test OWNER frontdesk_owner;

-- Only these three users may connect. Table rights come from the migrations (task 1.5).
REVOKE CONNECT ON DATABASE frontdesk, frontdesk_test FROM PUBLIC;
GRANT CONNECT ON DATABASE frontdesk, frontdesk_test TO frontdesk_owner, frontdesk_setup, frontdesk_app;

-- Only a superuser may create this one. The migrations create btree_gist themselves.
\connect frontdesk
CREATE EXTENSION IF NOT EXISTS vector;
\connect frontdesk_test
CREATE EXTENSION IF NOT EXISTS vector;
