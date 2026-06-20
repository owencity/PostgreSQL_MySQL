# 측정 결과 기록 — <날짜> / <환경: 로컬 or OCI 4vCPU24GB> / scale=<small|medium|large>

> 포트폴리오의 원천 데이터. 각 통념마다 **숫자 + 실행계획 근거 + 결론(참/거짓/조건부)** 을 적는다.

## 환경 고정값
- PostgreSQL 16 / MySQL 8.4 LTS (Docker)
- shared_buffers = innodb_buffer_pool_size = ___ MB (대칭)
- CPU limit ___ / memory limit ___
- 데이터: employees ___ / voucher_transactions ___ 행

---

## ① 간단한 작업은 MySQL이 빠르다 — [ 참 / 거짓 / 조건부 ]

| workload | MySQL (qps/tps) | PostgreSQL (qps/tps) | 승자 | 비고 |
|---|---|---|---|---|
| oltp_point_select | | | | |
| oltp_insert | | | | |
| oltp_read_only | | | | |
| oltp_read_write | | | | |

**결론**: 

---

## ② 대규모 JOIN은 PostgreSQL이 빠르다 — [ 참 / 거짓 / 조건부 ]

| | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| 실행시간(평균 ms) | | |
| 조인 전략 | (예: nested loop / hash) | (예: Hash Join x6) |
| 스캔 방식 | | |

**실행계획 핵심 차이**: 

**결론**: 

---

## ③ 대규모 시스템은 PostgreSQL이 우위다 — [ 참 / 거짓 / 조건부 ]

| 쿼리 | MySQL ms | PG ms | PG 병렬워커 | 비고 |
|---|---|---|---|---|
| Q1 월별집계 | | | | |
| Q2 윈도우랭킹 | | | | |
| Q3 그룹+HAVING | | | | |
| Q4 분기스캔 | | | | |

**병렬쿼리 관찰**: (PG는 Gather/Parallel Seq Scan 사용? MySQL은?)

**결론**: 

---

## ④ PG는 MVCC라 동시 쓰기가 좋다 — [ 참 / 거짓 / 조건부 ]

| | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| 쓰기 commits/sec | | |
| 읽기 지연 avg ms | | |
| 읽기 지연 95p ms | | |
| (PG) dead_tup 증가 | — | |

**관찰**: reader가 writer를 막았는가? PG bloat가 처리량에 영향?

**결론**: (가설대로 통념이 과장/부정확했는가?)

---

## ⑤ ERP엔 PG의 정합성·트랜잭션이 유리 — [ 참 / 거짓 / 조건부 ]

| 항목 | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| (1) 트랜잭셔널 DDL (ALTER 후 ROLLBACK) | | |
| (2) CHECK 제약 (음수 재고 차단) | | |
| (3) 동시 차감 lost update (격리수준=___) | 커밋__ / LOST__ | 커밋__ / 직렬화실패__ / LOST__ |

**관찰**: (lost update 발생? 트랜잭셔널 DDL 차이?)

**결론**: 

---

## 종합 결론 (포트폴리오 한 줄 요약)
> 예: "②③은 대규모 분석·병렬에서 PG 우위 확인. ①은 단순 PK 경로에서 MySQL 근소 우위.
>      ④는 두 엔진 모두 MVCC라 통념의 'PG만 무락'은 부정확 — 오히려 장기 쓰기에서 PG
>      VACUUM 부담 관찰. → 우리 시스템(복잡쿼리·분석 비중 높음)에는 PostgreSQL이 합리적."
