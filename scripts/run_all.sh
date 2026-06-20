#!/usr/bin/env bash
# ============================================================
# 전체 벤치마크 파이프라인 (로컬/OCI 공용).
#   기동 → 스키마 → 데이터 생성·적재 → 5개 통념 측정 → 결과 파일.
# 환경변수:
#   SCALE=small|medium|large   데이터 규모 (기본 medium)
#   OCI=1                       docker-compose.oci.yml 오버라이드 사용(메모리 상향)
#   REGEN=1                     기존 CSV 무시하고 재생성
# 결과: results/run_<timestamp>.log  (GitHub Actions가 이 디렉토리를 회수)
# ============================================================
set -euo pipefail
cd "$(dirname "$0")/.."

# 호출자가 준 SCALE을 보존한다. (아래 source .env 가 .env의 SCALE로 덮어쓰는 것 방지)
SCALE_OVERRIDE="${SCALE:-}"
SCALE="${SCALE:-medium}"
# python 인터프리터 자동 탐지(Windows=python / Linux=python3). 자식 스크립트도 상속.
export PY="${PY:-$(command -v python3 || command -v python)}"
COMPOSE="-f docker-compose.yml"
[ "${OCI:-0}" = "1" ] && COMPOSE="$COMPOSE -f docker-compose.oci.yml"
TS="$(date +%Y%m%d_%H%M%S)"
mkdir -p results
# data/out를 미리 만들어 둔다. (없으면 docker compose의 bind-mount가 root 소유로 생성 →
#  이후 generate.py가 쓰기 불가가 되는 Docker 고질 이슈 방지)
mkdir -p data/out
LOG="results/run_${TS}.log"

# 모든 출력(stdout+stderr)을 화면과 로그에 동시 기록
exec > >(tee "$LOG") 2>&1

set -a; source .env; set +a
# .env가 SCALE을 덮었으므로 호출자 지정값으로 복원
SCALE="${SCALE_OVERRIDE:-${SCALE:-medium}}"

echo "############################################################"
echo "# 벤치마크 시작  $(date)  SCALE=$SCALE  OCI=${OCI:-0}"
echo "############################################################"
docker version --format '  docker {{.Server.Version}}' || true

# ── 1) 기동 ──
echo "== [1/6] 컨테이너 기동 =="
docker compose $COMPOSE up -d
for i in $(seq 1 60); do
  pg=$(docker inspect -f '{{.State.Health.Status}}' bench_pg 2>/dev/null || echo none)
  my=$(docker inspect -f '{{.State.Health.Status}}' bench_mysql 2>/dev/null || echo none)
  [ "$pg" = healthy ] && [ "$my" = healthy ] && { echo "  both healthy"; break; }
  sleep 3
done
echo "-- 적용된 메모리 설정 확인 --"
docker exec -i bench_pg psql -U "$PG_USER" -d "$PG_DB" -At -c \
  "SELECT 'pg shared_buffers='||setting FROM pg_settings WHERE name='shared_buffers';" 2>/dev/null || true
docker exec -i bench_mysql mysql -u root -p"$MYSQL_ROOT_PASSWORD" -N -e \
  "SELECT CONCAT('mysql buffer_pool_mb=', @@innodb_buffer_pool_size/1024/1024);" 2>/dev/null || true

# ── 2) 스키마 ──
echo "== [2/6] 스키마 적재 =="
bash scripts/load_schema.sh 2>&1 | grep -viE "warning|world-writable|NOTICE" || true

# ── 3) 데이터 ──
echo "== [3/6] 데이터 생성·적재 (scale=$SCALE) =="
if [ "${REGEN:-0}" = "1" ] || [ ! -f data/out/orders.csv ]; then
  "$PY" data/generate.py --scale "$SCALE"
else
  echo "  기존 CSV 재사용 (REGEN=1로 강제 재생성)"
fi
bash scripts/load_data.sh 2>&1 | grep -viE "warning|world-writable" | grep -iE "COPY|->|done|ERROR" || true

# ── 4) 통념 측정 ──
echo "== [4/6] 통념 측정 =="

echo "######## ① 단순 OLTP (sysbench) ########"
if command -v sysbench >/dev/null; then
  bash benchmarks/claim1_simple_ops/run.sh || echo "  (claim1 sysbench 실패)"
else
  echo "  sysbench 미설치 → micro.py 폴백(드라이버 비대칭 주의)"
  for op in point_select insert; do
    "$PY" benchmarks/claim1_simple_ops/micro.py --engine mysql --op $op --threads 8 --seconds 15
    "$PY" benchmarks/claim1_simple_ops/micro.py --engine pg    --op $op --threads 8 --seconds 15
  done
fi

echo "######## ② 대규모 JOIN ########"
bash benchmarks/claim2_join/run.sh 5

echo "######## ③ 대규모 분석 ########"
bash benchmarks/claim3_largescale/run.sh

echo "######## ④ MVCC 동시 쓰기+읽기 ########"
WRITERS="${WRITERS:-16}" READERS="${READERS:-4}" SECONDS_RUN="${SECONDS_RUN:-60}" \
  bash benchmarks/claim4_mvcc/run.sh

echo "######## ⑤ 정합성/트랜잭션 ########"
ISO="${ISO:-RR}" T="${T:-10}" R="${R:-30}" START="${START:-100}" \
  bash benchmarks/claim5_integrity/run.sh

echo "== [5/6] 완료  $(date) =="
echo "== [6/6] 결과 파일: $LOG =="
