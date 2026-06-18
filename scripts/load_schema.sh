#!/usr/bin/env bash
# 양 엔진에 스키마 DDL 적재
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a

echo "[schema] PostgreSQL ..."
docker exec -i bench_pg psql -U "$PG_USER" -d "$PG_DB" < schema/postgres/01_schema.sql

echo "[schema] MySQL ..."
docker exec -i bench_mysql sh -c \
  "exec mysql -u root -p\"$MYSQL_ROOT_PASSWORD\" \"$MYSQL_DB\"" < schema/mysql/01_schema.sql

echo "[schema] done."
