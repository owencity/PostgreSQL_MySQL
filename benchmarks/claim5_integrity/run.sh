#!/usr/bin/env bash
# 통념 ⑤ 정합성/트랜잭션. 양 엔진을 동일 조건으로 비교.
set -euo pipefail
cd "$(dirname "$0")/../.."
PY="${PY:-$(command -v python3 || command -v python)}"
ISO="${ISO:-RR}"; T="${T:-10}"; R="${R:-30}"; START="${START:-100}"

for ENG in mysql pg; do
  "$PY" benchmarks/claim5_integrity/integrity.py --engine "$ENG" \
    --threads "$T" --rounds "$R" --start "$START" --isolation "$ISO"
  echo
done
echo "[claim5] (1)트랜잭셔널 DDL (2)CHECK (3)동시차감 lost update를 양 엔진 대조."
echo "        격리수준 바꿔 재현: ISO=RC bash benchmarks/claim5_integrity/run.sh"
