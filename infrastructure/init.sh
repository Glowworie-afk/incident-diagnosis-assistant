#!/bin/sh
set -eu
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname "$POSTGRES_DB" <<'SQL'
\getenv worker IDA_DB_PASSWORD
\getenv reader REPORT_PASSWORD
CREATE ROLE ida_worker LOGIN PASSWORD :'worker';
CREATE ROLE ida_reader LOGIN PASSWORD :'reader';
SQL
