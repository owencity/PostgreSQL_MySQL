#!/usr/bin/env bash
# ============================================================
# 통념 ① "간단한 작업은 MySQL이 빠르다"
# sysbench 표준 OLTP 마이크로벤치로 단순 경로 처리량/지연 비교.
#  - oltp_point_select : PK 단건 조회 (식권 1장 조회)
#  - oltp_insert       : 단건 INSERT  (식권 1장 사용 기록)
#  - oltp_read_only / oltp_read_write : 혼합
# sysbench는 자체 테이블(sbtest)을 prepare로 생성하므로 식권 스키마와 무관.
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a

THREADS="${THREADS:-8}"
TABLES="${TABLES:-10}"
ROWS="${ROWS:-100000}"
TIME="${TIME:-30}"

need() { command -v "$1" >/dev/null || { echo "ERROR: '$1' 필요. (apt install sysbench / brew install sysbench)"; exit 1; }; }
need sysbench

PG_ARGS="--db-driver=pgsql --pgsql-host=127.0.0.1 --pgsql-port=$PG_PORT \
  --pgsql-user=$PG_USER --pgsql-password=$PG_PASSWORD --pgsql-db=$PG_DB"
MY_ARGS="--db-driver=mysql --mysql-host=127.0.0.1 --mysql-port=$MYSQL_PORT \
  --mysql-user=$MYSQL_USER --mysql-password=$MYSQL_PASSWORD --mysql-db=$MYSQL_DB"

bench() {  # $1=라벨 $2=DB_ARGS $3=workload
  local label="$1" args="$2" wl="$3"
  echo "----- [$label] $wl -----"
  sysbench $wl $args --tables="$TABLES" --table-size="$ROWS" prepare >/dev/null 2>&1 || true
  sysbench $wl $args --tables="$TABLES" --table-size="$ROWS" \
    --threads="$THREADS" --time="$TIME" --report-interval=10 run \
    | grep -iE "queries:|transactions:|avg:|95th|min:|max:" | sed 's/^/  /'
  sysbench $wl $args --tables="$TABLES" --table-size="$ROWS" cleanup >/dev/null 2>&1 || true
}

for WL in oltp_point_select oltp_insert oltp_read_only oltp_read_write; do
  echo "################ workload: $WL ################"
  bench "MySQL 8.4"     "$MY_ARGS" "$WL"
  bench "PostgreSQL 16" "$PG_ARGS" "$WL"
done
echo "[claim1] point_select/insert에서 MySQL 우위 여부, read_write 혼합에서 역전 여부 기록."
