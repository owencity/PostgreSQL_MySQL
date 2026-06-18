#!/usr/bin/env bash
# 통념 ② JOIN 성능 측정. EXPLAIN ANALYZE를 N회 실행해 서버측 실행시간을 수집한다.
# (클라이언트 왕복 노이즈 배제 — 순수 엔진 실행시간 비교)
set -euo pipefail
cd "$(dirname "$0")/../.."
set -a; source .env; set +a
RUNS="${1:-5}"
Q="$(cat benchmarks/claim2_join/query.sql)"

# SQL은 stdin으로 전달(멀티라인/따옴표 안전).
pg()  { docker exec -i bench_pg psql -U "$PG_USER" -d "$PG_DB" -qAt; }
my()  { docker exec -i bench_mysql mysql -u root -p"$MYSQL_ROOT_PASSWORD" -N "$MYSQL_DB" 2>/dev/null; }
render() { sed 's/\\n/\n/g'; }   # MySQL 배치출력의 리터럴 \n 복원

echo "================ PostgreSQL 16 — 실행계획 ================"
echo "EXPLAIN (ANALYZE, BUFFERS) $Q" | pg | sed 's/^/  /'
echo "---- PG 실행시간(ms) x$RUNS ----"
for i in $(seq 1 "$RUNS"); do
  echo "EXPLAIN (ANALYZE) $Q" | pg | grep -i "Execution Time" | sed "s/^/  run $i: /"
done

echo "================ MySQL 8.4 — 실행계획 ================"
echo "EXPLAIN ANALYZE $Q" | my | render | sed 's/^/  /'
echo "---- MySQL 실행시간(ms) x$RUNS (트리 최상단 actual time 끝값) ----"
for i in $(seq 1 "$RUNS"); do
  echo "EXPLAIN ANALYZE $Q" | my | grep -oE "actual time=[0-9.e+-]+\.\.[0-9.e+-]+" \
    | head -1 | sed "s/^/  run $i: /"
done
echo "[claim2] 비교 포인트: PG=Parallel Hash Join 다단 vs MySQL=Nested loop+per-row lookup."
