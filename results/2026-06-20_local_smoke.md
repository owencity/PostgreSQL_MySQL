# 측정 결과 — 2026-06-20 / 로컬 Docker (스모크) / 주문-재고-배송 / scale=small

> ⚠️ 로컬 스모크. 주문 20만 / order_items ~44만, 짧은 실행. **포트폴리오 최종 수치는 OCI에서
> scale=medium/large + 60s+ 로 재측정**. ①④ 처리량은 드라이버 비대칭 confounder가 있어
> sysbench 확정 필요. ②③⑤는 방향·메커니즘이 명확해 그대로 신뢰 가능.

## 환경
- PostgreSQL 16 (host:5433) / MySQL 8.4 LTS (host:3306)
- shared_buffers = innodb_buffer_pool_size = 1536MB (대칭 확인), CPU 4 / mem 6g
- 데이터: customers 1,000 / products 500 / orders 200,000 / order_items 437,716 / movements 437,716

---

## ① 간단한 작업은 MySQL이 빠르다 — [ 보류: sysbench 재측정 필요 ]
micro.py(Python)는 드라이버 비대칭으로 신뢰 불가. OCI에서 sysbench `oltp_point_select`/
`oltp_insert`로 확정. (가설: 단순 PK 경로는 MySQL 근소 우위 가능)

---

## ② 대규모 JOIN은 PostgreSQL이 빠르다 — [ 참 ✅ ]
7테이블 매출조인(2024 2~3분기, 지역×카테고리×등급), 평균:

| | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| 실행시간 | **~2,500 ms** | **~530 ms** (≈4.7× 빠름) |
| 조인 전략 | Nested loop (202K loops) | **Parallel Hash Join + Parallel Seq Scan (2 workers)** |

**결론**: 대용량 다중조인+집계에서 PG 플래너가 병렬 해시조인 선택 → 압도. ✅

---

## ③ 대규모 시스템은 PostgreSQL이 우위다 — [ 참 ✅ (병렬 분석 한정) ]

| 쿼리 | MySQL ms | PG ms | PG 우위 | PG 병렬 |
|---|---|---|---|---|
| Q1 월별주문매출(orders 20만) | 155 | 90 | 1.7× | — (소형이라 격차 작음) |
| Q2 상품매출 윈도우(order_items 44만) | 1,229 | 50 | **24×** | 2 workers |
| Q3 고객매출 HAVING | 514 | 34 | **15×** | 1 worker |
| Q4 분기 출고집계(movements 44만) | 1,186 | 35 | **34×** | 2 workers (Bitmap) |

**결론**: 대용량 분석 쿼리는 PG가 병렬 실행, MySQL은 단일스레드 → 큰 격차. 단 데이터가
작은 Q1은 격차 작음(과장 금지). ✅ (조건부: 분석/집계 워크로드)

---

## ④ PG는 MVCC라 동시 쓰기가 좋다 — [ 거짓/과장 ⚠️ — 메커니즘 오류 ]
12 writers(주문생성=재고차감+주문INSERT) + 3 readers(대시보드 집계), 15s:

| | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| 쓰기 commits/sec | 311 | 332 |
| 읽기 지연 avg | 535 ms | **145 ms** |
| (PG) inventory dead_tup | — | 403 (15초 누적) |

**관찰/결론**:
1. 쓰기 처리량 대등(드라이버 비대칭 confounder 있음 → OCI sysbench 확정).
2. PG 읽기 지연이 낮은 건 **MVCC 락 때문이 아니라 병렬쿼리(③)** 덕분 → 통념이 **원인을 오인**.
   둘 다 MVCC라 reader↔writer 무락은 동일.
3. PG는 UPDATE 누적으로 inventory에 dead tuple 403개 → 장기 쓰기 시 **VACUUM/bloat 부담** 관측.
→ "PG가 MVCC라 쓰기 우위"는 부정확. 현상은 맞아도 설명이 틀림.

---

## ⑤ ERP엔 PG의 정합성·트랜잭션이 유리 — [ 참 ✅ — ERP 결정의 핵심 근거 ]

| 항목 | MySQL 8.4 | PostgreSQL 16 |
|---|---|---|
| (1) 트랜잭셔널 DDL (ALTER 후 ROLLBACK) | 컬럼 **잔존** (DDL 암묵 커밋) | 컬럼 **사라짐** (롤백 성공) |
| (2) CHECK 제약 (음수 재고 차단) | 거부됨 ✅ | 거부됨 ✅ (둘 다 작동) |
| (3) 동시 차감 lost update (RR, 10스레드×30) | 커밋 300 / **LOST UPDATE 269 (과다판매)** | 커밋 31 / 직렬화실패 269 / **LOST UPDATE 0** |

**핵심 발견**:
- **(1) 트랜잭셔널 DDL**: PG는 마이그레이션 도중 실패해도 깨끗이 롤백. MySQL은 DDL이 암묵
  커밋되어 부분 적용 위험 → **ERP 스키마 이관/배포 안전성에서 PG 결정적 우위**.
- **(3) lost update**: 같은 "REPEATABLE READ" 이름인데 동작이 정반대. MySQL RR은 스냅샷
  읽기+비차단 → 300번 "팔았다"고 커밋했지만 실재고는 31만 감소 = **269건 과다판매**.
  PG RR은 쓰기충돌을 직렬화 실패로 차단 → 앱 재시도 시 **정합성 100% 유지**.
  ★ 재고·잔액·회계가 핵심인 ERP에서 이 차이는 치명적. → PG 채택의 가장 강력한 근거.

---

## 종합 (포트폴리오 한 줄)
> "②③(대규모 조인·분석·병렬)은 PG 우위를 실행계획 근거와 함께 확인(4.7~34×). 그러나 ④
> ('MVCC라 PG 쓰기 우위')는 검증 결과 **메커니즘 설명이 부정확**(둘 다 MVCC, PG는 bloat 부담).
> ①(단순 OLTP)은 sysbench 재측정 예정. 결정적으로 ⑤에서 **MySQL은 동일 격리수준에서도 lost
> update로 과다판매가 발생**하고 **DDL 롤백이 불가**한 반면 PG는 정합성·트랜잭셔널 DDL을 보장 →
> 재고·정산 정합성이 생명인 우리 ERP에는 **PostgreSQL이 타당**."
