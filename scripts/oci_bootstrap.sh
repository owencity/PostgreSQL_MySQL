#!/usr/bin/env bash
# ============================================================
# OCI Ubuntu(22.04/24.04) 1회성 부트스트랩.
# Docker + Compose 플러그인 + sysbench + Python 드라이버 설치.
# 사용(OCI에서 1번): bash scripts/oci_bootstrap.sh   (sudo 권한 필요)
# GitHub Actions 첫 실행 전에 수동으로 1번 돌려두면 됨.
# ============================================================
set -euo pipefail

echo "== apt 업데이트 =="
sudo apt-get update -y

echo "== Docker 설치(공식 스크립트, compose 플러그인 포함) =="
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sudo sh
fi
sudo usermod -aG docker "$USER" || true   # 재로그인 후 sudo 없이 docker 사용

echo "== sysbench / python / 빌드도구 설치 =="
# mysqlclient(C 드라이버) 빌드에 libmysqlclient-dev·build-essential·pkg-config 필요.
sudo apt-get install -y sysbench python3 python3-pip python-is-python3 rsync \
  default-libmysqlclient-dev build-essential pkg-config

echo "== Python DB 드라이버 설치 (양쪽 모두 네이티브 C: psycopg2 / mysqlclient) =="
# 공정성: claim④ 처리량 비교를 위해 MySQL도 순수 Python(mysql-connector) 대신 C 드라이버 사용.
pip3 install --user --quiet psycopg2-binary mysqlclient || \
  pip3 install --user --break-system-packages --quiet psycopg2-binary mysqlclient

echo "== OCI 방화벽: Docker 포트는 내부에서만 쓰므로 외부 개방 불필요 =="
echo "   (벤치마크 클라이언트도 같은 호스트에서 127.0.0.1로 접속)"

echo "== 확인 =="
docker --version || true
docker compose version || true
sysbench --version || true
python3 -c "import psycopg2, MySQLdb; print('python drivers OK (psycopg2 + mysqlclient, 양쪽 C)')" || true

echo "[oci_bootstrap] 완료. docker 그룹 반영을 위해 'exit' 후 재접속 권장."
