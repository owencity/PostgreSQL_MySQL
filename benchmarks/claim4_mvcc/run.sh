#!/usr/bin/env bash
# 통념 ④ 동시 쓰기+읽기. 양 엔진 동일 부하 후 PG bloat 관찰.
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a
PY="${PY:-$(command -v python3 || command -v python)}"
W="${WRITERS:-16}"; R="${READERS:-4}"; S="${SECONDS_RUN:-60}"

echo "### MySQL 8.4 ###"
"$PY" benchmarks/claim4_mvcc/concurrent.py --engine mysql --writers "$W" --readers "$R" --seconds "$S"

echo "### PostgreSQL 16 ###"
"$PY" benchmarks/claim4_mvcc/concurrent.py --engine pg --writers "$W" --readers "$R" --seconds "$S"

echo "--- PG dead tuple(bloat) 확인 ---"
docker exec -i bench_pg psql -U "$PG_USER" -d "$PG_DB" -c \
  "SELECT relname, n_live_tup, n_dead_tup, last_autovacuum
   FROM pg_stat_user_tables WHERE relname IN ('inventory','orders','order_items');"
echo "[claim4] 쓰기 commits/sec 비교 + 읽기 지연이 쓰기 부하에 흔들리는지 + PG dead_tup 증가 기록."
