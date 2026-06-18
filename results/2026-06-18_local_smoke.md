# 측정 결과 — 2026-06-18 / 로컬 Docker (스모크) / scale=small

> ⚠️ 로컬 스모크 측정. 데이터 1M행, 짧은 실행시간. **포트폴리오 최종 수치는 OCI에서
> scale=medium/large + 충분한 실행시간(60s+)으로 재측정**할 것. claim①/④의 처리량은
> 드라이버 비대칭 confounder가 있어 sysbench 확정 필요(아래 주의 참고).

## 환경 고정값
- PostgreSQL 16 (host:5433→5432) / MySQL 8.4 LTS (host:3306)
- shared_buffers = innodb_buffer_pool_size = **1536MB** (대칭 확인)
- work_mem = join_buffer_size = 64MB / redo·WAL = 4GB (대칭)
- CPU limit 4 / memory limit 6g (compose)
- 데이터: employees 1,000 / voucher_transactions 1,000,000

---

## ① 간단한 작업은 MySQL이 빠르다 — [ 보류: sysbench 재측정 필요 ]

| op (Python micro, 8스레드 10s) | MySQL | PostgreSQL |
|---|---|---|
| point_select (ops/sec) | 2,805 | 6,854 |
| insert (ops/sec) | 272 | 1,308 |

**주의**: 이 수치는 **신뢰 불가**. psycopg2(C) vs mysql-connector(순수 파이썬) 드라이버
오버헤드 차이가 결과를 지배함(2,800 ops/sec 수준 = 클라이언트 병목). 통념 ①은 OCI에서
sysbench(네이티브 드라이버)로 재측정해야 결론 가능.

---

## ② 대규모 JOIN은 PostgreSQL이 빠르다 — [ 참 ✅ ]

7테이블 정산 조인 + 집계 (2024-03~06, status=ok), 평균:

| | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| 실행시간 | **~3,600 ms** | **~440 ms** (≈8× 빠름) |
| 조인 전략 | Nested loop ×6 + per-row PK lookup (327,595 loops) | **Parallel Hash Join ×6** |
| 스캔 | Index range scan(재평가 반복) | Parallel Seq Scan (3 workers) |

**결론**: 다중 테이블 대용량 조인+집계에서 PG 플래너가 병렬 해시조인을 선택해 압도.
MySQL 8.4는 hash join이 있음에도 PK 조인 경로라 nested loop를 골라 327K회 반복 → 느림.
→ "MySQL은 NL뿐"은 옛말이지만, **대규모 조인 우위는 통념대로 PG**. ✅

---

## ③ 대규모 시스템은 PostgreSQL이 우위다 — [ 참 ✅ (병렬쿼리 한정) ]

| 쿼리 | MySQL ms | PG ms | PG 우위 | PG 병렬워커 |
|---|---|---|---|---|
| Q1 월별집계 | 622 | 91 | 6.8× | 3 (Gather) |
| Q2 윈도우랭킹 | 1,331 | 65 | 20× | 3 (Gather Merge) |
| Q3 그룹+HAVING | 2,070 | 57 | 36× | 3 (Gather Merge) |
| Q4 분기스캔 | 1,237 | 57 | 22× | 3 (Parallel Bitmap Heap Scan) |

**결론**: 대규모 분석 쿼리 전부 PG가 3워커 병렬 실행. MySQL은 단일스레드 → 큰 격차.
"대규모 분석/집계 워크로드"에서 PG 우위 통념 확인. ✅ (단 단순 OLTP는 별개 = 통념 ①)

---

## ④ PG는 MVCC라 동시 쓰기가 좋다 — [ 거짓/과장 ⚠️ — 핵심 발견 ]

12 writers + 3 readers, 15s:

| | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| 쓰기 commits/sec | **394** | 347 |
| 읽기 횟수(15s) | 24 | 112 |
| 읽기 지연 avg | 1,864 ms | 403 ms |
| 읽기 지연 95p | 2,003 ms | 959 ms |
| (PG) dead_tup (meal_vouchers) | — | 1,160 (15s만에) / autovacuum 발동 |

**관찰/결론**:
1. **쓰기 처리량은 오히려 MySQL이 근소 우위**(394 vs 347) → "PG가 MVCC라 쓰기가 좋다"는
   통념은 **부정확**. 둘 다 MVCC라 reader↔writer 무락은 동일.
2. PG의 "읽기 지연이 낮다"는 MVCC 때문이 아니라 **병렬쿼리(통념 ③)** 덕분(집계 읽기가 빠름).
   → 통념이 원인을 잘못 짚음. 현상(PG 동시성 체감 좋음)은 맞지만 **메커니즘 설명이 틀림**.
3. PG는 15초 만에 meal_vouchers에 dead tuple 1,160개 → 장기 쓰기 시 **VACUUM/bloat 부담**이
   실제로 관측됨. (드라이버 비대칭 confounder 있으니 OCI sysbench/네이티브로 재확인)

---

## 종합 (포트폴리오 한 줄)
> "②③(대규모 조인·분석·병렬)은 PostgreSQL 우위 통념을 데이터로 확인(8~36× 격차, 실행계획
> 근거 제시). 반면 ④('MVCC라 PG 쓰기 우위')는 검증 결과 **메커니즘 설명이 부정확** — 두 엔진
> 모두 MVCC이며 쓰기 처리량은 대등/MySQL 근소 우위였고, PG는 dead tuple/VACUUM 부담이 관측됨.
> ①(단순 OLTP)은 sysbench 재측정 예정. → 복잡쿼리·분석 비중이 큰 시스템엔 PostgreSQL이 합리적."
