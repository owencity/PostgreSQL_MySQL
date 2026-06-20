#!/usr/bin/env bash
# 통념 ③ 대규모 분석 쿼리. 각 쿼리를 양 엔진에서 EXPLAIN ANALYZE 비교.
# 날짜함수만 엔진별로 다르고(Q1) 나머지(윈도우 함수 등)는 동일 SQL.
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a

# SQL은 stdin으로 전달(멀티라인/따옴표 안전).
pg()    { echo "EXPLAIN (ANALYZE) $1" | docker exec -i bench_pg psql -U "$PG_USER" -d "$PG_DB" -qAt \
          | grep -iE "Execution Time|Parallel|Workers|Seq Scan|Gather"; }
my()    { echo "EXPLAIN ANALYZE $1" | docker exec -i bench_mysql mysql -u root -p"$MYSQL_ROOT_PASSWORD" -N "$MYSQL_DB" 2>/dev/null \
          | grep -oE "actual time=[0-9.e+-]+\.\.[0-9.e+-]+|Parallel" | head -2; }

declare -A PGQ MYQ

# Q1 월별 주문매출 (orders 풀스캔 + GROUP BY → 병렬성 차이). 날짜함수만 엔진별 상이.
PGQ[Q1]="SELECT date_trunc('month',ordered_at) ym, COUNT(*), SUM(total_amount) FROM orders WHERE status<>'canceled' GROUP BY 1 ORDER BY 1"
MYQ[Q1]="SELECT DATE_FORMAT(ordered_at,'%Y-%m-01') ym, COUNT(*), SUM(total_amount) FROM orders WHERE status<>'canceled' GROUP BY 1 ORDER BY 1"

# Q2 상품별 매출 순위 + 누적비중 (order_items 대용량 스캔 + 윈도우)
Q2="SELECT product_id,total, RANK() OVER (ORDER BY total DESC) rnk, ROUND(100.0*total/SUM(total) OVER(),2) pct FROM (SELECT product_id,SUM(amount) total FROM order_items GROUP BY product_id) s ORDER BY total DESC LIMIT 100"
PGQ[Q2]="$Q2"; MYQ[Q2]="$Q2"

# Q3 고객별 매출 상위 (그룹 + HAVING)
Q3="SELECT customer_id,COUNT(*) cnt,SUM(total_amount) spent FROM orders WHERE status<>'canceled' GROUP BY customer_id HAVING COUNT(*)>50 ORDER BY spent DESC LIMIT 100"
PGQ[Q3]="$Q3"; MYQ[Q3]="$Q3"

# Q4 분기 출고량 집계 (inventory_movements 대용량 + 범위스캔)
Q4="SELECT product_id,COUNT(*),SUM(qty) FROM inventory_movements WHERE movement_type='out' AND moved_at>='2024-01-01' AND moved_at<'2024-04-01' GROUP BY product_id ORDER BY 3 DESC LIMIT 100"
PGQ[Q4]="$Q4"; MYQ[Q4]="$Q4"

for q in Q1 Q2 Q3 Q4; do
  echo "################ $q ################"
  echo "-- PostgreSQL 16 --"; pg "${PGQ[$q]}" | sed 's/^/  /'
  echo "-- MySQL 8.4 --";     my "${MYQ[$q]}" | sed 's/^/  /'
done
echo "[claim3] PG에 Parallel/Gather Workers가 붙는지, MySQL은 병렬 없이 단일스레드인지 대비 기록."
