#!/bin/bash
# Runs once on an empty data volume: one database + owner per service.
set -euo pipefail
create_db() {
  local db="$1" user="$2" pass="$3"
  psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
    -v db="$db" -v usr="$user" -v pw="$pass" <<'SQL'
SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', :'usr', :'pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = :'usr') \gexec
SELECT format('CREATE DATABASE %I OWNER %I', :'db', :'usr')
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = :'db') \gexec
SQL
}
create_db polaris  polaris  "$POLARIS_DB_PASSWORD"
# Polaris (relational-jdbc) needs its schema to exist before bootstrap; see currentSchema in catalog.yml.
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname polaris   -c "CREATE SCHEMA IF NOT EXISTS polaris AUTHORIZATION polaris"
create_db airflow  airflow  "$AIRFLOW_DB_PASSWORD"
create_db superset superset "$SUPERSET_DB_PASSWORD"
