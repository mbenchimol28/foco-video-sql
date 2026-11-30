#!/bin/sh
set -eu

create_mode() {
    mode=$1
    loader=$2
    reader=$3
    db="portfolio_$mode"
    writer="loader_$mode"
    viewer="reader_$mode"

    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
      -v db="$db" -v writer="$writer" -v viewer="$viewer" -v writepass="$loader" -v readpass="$reader" <<'SQL'
CREATE ROLE :"writer" LOGIN PASSWORD :'writepass';
CREATE ROLE :"viewer" LOGIN PASSWORD :'readpass';
CREATE DATABASE :"db" OWNER :"writer";
REVOKE CONNECT ON DATABASE :"db" FROM PUBLIC;
GRANT CONNECT ON DATABASE :"db" TO :"writer", :"viewer";
SQL

    psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$db" -v writer="$writer" -v viewer="$viewer" <<'SQL'
CREATE SCHEMA report AUTHORIZATION :"writer";
GRANT USAGE ON SCHEMA report TO :"viewer";
ALTER DEFAULT PRIVILEGES FOR ROLE :"writer" IN SCHEMA report GRANT SELECT ON TABLES TO :"viewer";
REVOKE CREATE ON SCHEMA public FROM PUBLIC;
SQL
}

create_mode demo "$DB_DEMO_LOADER" "$DB_DEMO_READER"
create_mode takeout "$DB_TAKEOUT_LOADER" "$DB_TAKEOUT_READER"
