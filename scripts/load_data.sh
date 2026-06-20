#!/usr/bin/env bash
# 생성된 CSV(data/out/*.csv)를 양 엔진에 동일하게 적재.
# FK 안전 순서. PG=COPY, MySQL=LOAD DATA LOCAL INFILE.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; source .env; set +a

TABLES=(categories suppliers carriers warehouses customers products inventory
        inventory_movements orders order_items payments shipments shipment_items returns)

if [ ! -f data/out/orders.csv ]; then
  echo "ERROR: data/out/*.csv 없음. 먼저 'python data/generate.py --scale \$SCALE' 실행"; exit 1
fi

# ── PostgreSQL: COPY (CSV의 빈 필드 = NULL 자동) ──
echo "[load] PostgreSQL ..."
for t in "${TABLES[@]}"; do
  echo "  -> $t"
  docker exec -i bench_pg psql -U "$PG_USER" -d "$PG_DB" -c \
    "COPY $t FROM '/data/$t.csv' WITH (FORMAT csv, HEADER true);"
done
docker exec -i bench_pg psql -U "$PG_USER" -d "$PG_DB" -c "ANALYZE;"

# ── MySQL: LOAD DATA LOCAL INFILE (빈 문자열 → NULL 변환 필요 컬럼만 매핑) ──
echo "[load] MySQL ..."
run_mysql() { docker exec -i bench_mysql mysql --local-infile=1 -u root -p"$MYSQL_ROOT_PASSWORD" "$MYSQL_DB"; }

cols_for() {  # 빈 문자열을 NULL로 바꿔야 하는 테이블만 컬럼 매핑 반환
  case "$1" in
    categories) echo "(id,name,@p) SET parent_id=NULLIF(@p,'')";;
    payments)   echo "(id,order_id,method,amount,status,@pa) SET paid_at=NULLIF(@pa,'')";;
    shipments)  echo "(id,order_id,carrier_id,status,@s,@d) SET shipped_at=NULLIF(@s,''),delivered_at=NULLIF(@d,'')";;
    *)          echo "";;
  esac
}

for t in "${TABLES[@]}"; do
  echo "  -> $t"
  COLS="$(cols_for "$t")"
  echo "SET FOREIGN_KEY_CHECKS=0; SET UNIQUE_CHECKS=0;
        LOAD DATA LOCAL INFILE '/data/$t.csv' INTO TABLE $t
          FIELDS TERMINATED BY ',' OPTIONALLY ENCLOSED BY '\"'
          LINES TERMINATED BY '\n' IGNORE 1 LINES $COLS;
        SET FOREIGN_KEY_CHECKS=1;" | run_mysql 2>&1 | grep -v "Warning" || true
done
TLIST=$(IFS=,; echo "${TABLES[*]}")
echo "ANALYZE TABLE $TLIST;" | run_mysql 2>&1 | grep -v "Warning" || true

echo "[load] done."
