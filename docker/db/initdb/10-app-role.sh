#!/bin/sh
# Creates the application role and hands it the application database.
# Runs ONLY when the data directory is empty (first start of a fresh volume).
# To re-run it: just infra-reset (destroys all local data).
#
# payflow_app is LOGIN, NOSUPERUSER, NOCREATEROLE, NOCREATEDB. Owning the database makes
# it the owner of the public schema too (pg_database_owner, PostgreSQL 15+), so it can run
# migrations without superuser rights.
set -eu

psql -v ON_ERROR_STOP=1 \
    --username "$POSTGRES_USER" \
    --dbname "$POSTGRES_DB" \
    -v app_user="$APP_DB_USER" \
    -v app_password="$APP_DB_PASSWORD" \
    -v app_db="$APP_DB_NAME" <<'SQL'
CREATE ROLE :"app_user" LOGIN NOSUPERUSER NOCREATEROLE NOCREATEDB PASSWORD :'app_password';
ALTER DATABASE :"app_db" OWNER TO :"app_user";
SQL
