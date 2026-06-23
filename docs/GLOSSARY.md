# 📚 용어 검증 사전 (Glossary & Terminology Audit)

> 이 프로젝트에서 내가(작성자/AI) 쓴 모든 기술 용어가 **실제 업계에서 쓰는 정식 용어인지** 전수 검증한 기록.
> 추측이나 지어낸 용어가 섞이면 포트폴리오 신뢰가 깨지고, 무엇보다 **내가 잘못된 용어를 외우게** 되므로.
> 결과 수치뿐 아니라 개념을 정확히 알기 위한 학습용 사전이기도 하다. (zero-hallucination 원칙의 일부)

**검증 등급**
- ✅ **표준** — 공식 문서/교과서에서 쓰는 정식 용어
- 📊 **로그 실측** — 우리 측정 로그·EXPLAIN 출력에 그 단어가 **실제로 등장**(가장 강한 검증)
- 🟡 **서술적** — 개념은 정확하나 정식 용어는 아님 → **정식 표현을 함께 표기**

---

## 1. MVCC · 스토리지

| 용어 | 등급 | 정의 / 검증 |
|---|---|---|
| **MVCC** (Multi-Version Concurrency Control) | ✅ | 다중 버전 동시성 제어. 읽기가 쓰기를 막지 않도록 행의 여러 버전을 유지. **InnoDB·PostgreSQL 둘 다 사용** — "PG만 MVCC"는 흔한 오해. |
| **heap** (PostgreSQL) | ✅ | PG에서 테이블 데이터가 저장되는 본체 구조. 행 버전(tuple)이 여기 쌓인다. |
| **in-heap MVCC** | 🟡 | 정식명 아님(서술적). 정확한 표현: *"PostgreSQL은 구(舊) 행 버전을 테이블 heap 안에 보관한다"*. 개념은 정확. |
| **undo log** (InnoDB) | ✅ | InnoDB가 구 행 버전을 보관하는 영역(rollback segment). PG의 heap 방식과 대비되는 InnoDB 방식. |
| **dead tuple** | ✅ 📊 | UPDATE/DELETE 후 더는 보이지 않는 구 행 버전. `pg_stat_user_tables.n_dead_tup`로 관측 — 우리 로그 L353에 `n_dead_tup=34169` 실제 등장. |
| **bloat** | ✅ | dead tuple이 쌓여 테이블/인덱스가 실제 데이터보다 커지는 현상. PG 운영의 핵심 관리 포인트. |
| **VACUUM / autovacuum** | ✅ 📊 | dead tuple을 회수하는 PG 명령/자동 프로세스. 우리 로그 `last_autovacuum` 컬럼에 등장. |
| **HOT** (Heap-Only Tuple) | ✅ | 인덱스 컬럼이 안 바뀌고 같은 페이지에 공간이 있으면 **인덱스 갱신 없이** UPDATE하는 PG 최적화. (이 글에선 직접 안 썼지만 ④ "write amplification"의 반대 개념) |
| **write amplification** | 🟡 | 원래 SSD/LSM 용어(논리 쓰기 대비 실제 물리 쓰기量). PG 맥락에선 "non-HOT UPDATE가 행 전체+모든 인덱스를 재기록"을 가리킬 때 비유적으로 쓰임. **현재 문서에선 부정확 소지로 제거**하고 "dead tuple bloat"로 대체함. |

---

## 2. 실행계획 · 병렬 (전부 EXPLAIN 출력의 정식 노드명)

| 용어 | 등급 | 정의 / 검증 |
|---|---|---|
| **Sequential Scan / Parallel Seq Scan** | ✅ 📊 | 테이블 전체를 순차 스캔(+병렬). 로그 L213 `Parallel Seq Scan on order_items` 등장. |
| **Hash Join / Parallel Hash Join** | ✅ 📊 | 한쪽을 해시테이블로 만들어 조인하는 알고리즘(+병렬). 로그 L210 `Parallel Hash Join` 등장. |
| **Nested Loop (join)** | ✅ 📊 | 바깥 행마다 안쪽을 반복 조회하는 조인. MySQL이 우리 JOIN에서 선택. 로그 L280 `Nested loop inner join` 등장. |
| **Merge Join** | ✅ | 정렬된 양쪽을 병합하는 조인(우리 쿼리엔 안 나옴, 3대 조인 알고리즘 중 하나). |
| **Gather / Gather Merge** | ✅ 📊 | 병렬 워커 결과를 리더가 모으는 PG 노드(Merge=정렬 유지). 로그 L192 `Gather Merge` 등장. |
| **Bitmap Heap Scan / Parallel Bitmap Heap Scan** | ✅ 📊 | 인덱스로 비트맵을 만들어 heap을 읽는 PG 스캔. 로그 L338 `Parallel Bitmap Heap Scan` 등장. |
| **JIT** (Just-In-Time compilation) | ✅ 📊 | PG 11+가 쿼리식을 기계어로 컴파일하는 기능. 로그 L261-264 `JIT: Functions/Optimization/Emission` 등장. |
| **max_parallel_workers_per_gather** | ✅ | 한 쿼리의 Gather당 병렬 워커 상한(PG). 일반 쿼리 병렬화에 적용. |
| **innodb_parallel_read_threads** | ✅ | MySQL의 병렬 읽기 스레드. **`COUNT(*)`·`CHECK TABLE` 등 제한적 스캔만** — 일반 JOIN/GROUP BY엔 미적용(이게 ②③ 격차의 핵심). |

> [!NOTE]
> ②③의 모든 실행계획 용어는 **우리 EXPLAIN 로그에 그대로 찍힌 노드 이름**이다 → 용어 검증의 최상위 근거.

---

## 3. 동시성 · 격리수준

| 용어 | 등급 | 정의 / 검증 |
|---|---|---|
| **격리수준** READ COMMITTED / REPEATABLE READ / SERIALIZABLE | ✅ 📊 | SQL 표준 격리수준. claim⑤가 `REPEATABLE READ`로 측정 — 로그 L373 등장. |
| **snapshot isolation** (SI) | ✅ | 트랜잭션이 시작 시점 스냅샷을 보는 격리 방식. **PG의 RR은 실제로 SI**이고, 이 차이가 lost update 결과를 가른다. |
| **lost update** | ✅ 📊 | 두 트랜잭션이 같은 값을 읽고 각자 덮어써 한쪽 갱신이 사라지는 이상현상(과다판매). 로그 L368 `LOST UPDATE=257` 등장. |
| **write skew** | ✅ | 서로 다른 행을 갱신하지만 함께 보면 제약을 깨는 SI 특유의 이상현상(초기 대화에서 언급). |
| **dirty read / non-repeatable read / phantom** | ✅ | SQL 표준이 정의하는 3대 읽기 이상현상(격리수준을 가르는 기준). |
| **serialization failure** (SQLSTATE 40001, "could not serialize access") | ✅ 📊 | PG가 RR/SERIALIZABLE에서 쓰기 충돌 시 던지는 오류. claim⑤에서 `직렬화/데드락실패=250`으로 카운트됨. |
| **first-committer-wins** | ✅ | SI **이론**의 쓰기-쓰기 충돌 규칙(먼저 커밋한 쪽이 이기고 다른 쪽은 실패). |
| ↳ **first-updater-wins** | ✅ | 위의 **PostgreSQL 실제 구현** 명칭(행 잠금 기반이라 "먼저 갱신한 쪽"). VALIDITY에 "first-committer-wins"로 적었는데, PG 구현을 정확히 부르면 first-updater-wins. 둘 다 통용. |
| **deadlock** | ✅ | 두 트랜잭션이 서로의 잠금을 기다리는 교착. 우리 카운터가 serialization 실패와 함께 집계. |
| **fail-silent** | ✅ | 분산시스템 표준 용어 — 오류를 알리지 않고 조용히 지나감(MySQL이 lost update를 조용히 허용). |
| ↳ **fail-loud** | 🟡 | 비표준(서술적, fail-silent의 대비로 씀). 정식 표현은 **fail-fast**(문제를 즉시 드러내며 실패). PG가 직렬화 오류로 거부하는 것을 가리킴. |

---

## 4. 캐시 · 내구성

| 용어 | 등급 | 정의 / 검증 |
|---|---|---|
| **buffer pool** (InnoDB) / **shared_buffers** (PG) | ✅ 📊 | 각 엔진이 데이터+인덱스 페이지를 캐시하는 DB 자체 메모리. 로그 L10-11에 둘 다 6GB 등장. |
| **OS page cache** | ✅ | 운영체제가 파일 I/O를 캐시하는 메모리. PG는 이걸 추가로 활용, InnoDB는 O_DIRECT로 우회. |
| **double buffering** | ✅ | 같은 데이터가 shared_buffers와 OS 캐시에 이중으로 캐시되는 현상(PG 특성). |
| **O_DIRECT** | ✅ | OS 캐시를 우회해 디스크에 직접 I/O하는 모드. `innodb_flush_method=O_DIRECT`로 설정. |
| **effective_cache_size** | ✅ | PG **플래너 힌트**(실제 메모리 할당이 아님) — "OS 캐시 포함 대략 이만큼 캐시됨"을 알려 인덱스/스캔 선택에 반영. |
| **WAL** (Write-Ahead Logging) | ✅ | PG의 트랜잭션 로그. 변경을 데이터파일보다 먼저 로그에 기록. |
| **redo log** | ✅ | InnoDB의 트랜잭션 로그(WAL에 대응). |
| **fsync** | ✅ | 버퍼의 내용을 디스크에 강제 동기화하는 시스템콜. "커밋 시 fsync"가 내구성의 핵심. |
| **synchronous_commit (PG) / innodb_flush_log_at_trx_commit (MySQL)** | ✅ 📊 | 커밋 시 로그 fsync 여부를 정하는 파라미터. 둘 다 안전 모드(on / 1)로 대칭. |
| **durability** (ACID의 D) | ✅ | 커밋된 트랜잭션은 크래시에도 보존된다는 보장. 위 두 설정이 이를 결정. |
| **warm cache / cold cache** | ✅ | 데이터가 캐시에 올라온 상태 / 디스크에서 읽어야 하는 상태. 우리 측정은 warm(`shared hit`, read 0). |
| **CPU-bound / I/O-bound** | ✅ | 병목이 CPU냐 디스크 I/O냐. warm cache라 CPU-bound 상태였음. |

---

## 5. 측정 · 도구

| 용어 | 등급 | 정의 / 검증 |
|---|---|---|
| **sysbench** / **sbtest** | ✅ 📊 | 표준 OLTP 벤치 도구 / 그 도구가 만드는 기본 테이블 이름. 우리 도메인과 무관한 범용 테이블. |
| **OLTP** (Online Transaction Processing) | ✅ | 단건 위주의 트랜잭션 처리 워크로드. (↔ OLAP=분석) |
| **oltp_point_select / oltp_insert / oltp_read_only / oltp_read_write** | ✅ 📊 | sysbench 워크로드 이름. 로그 L120-179에 그대로 등장. |
| **tps** (transactions/sec) · **commits/sec** · **p95 / 95th percentile** | ✅ 📊 | 처리량·꼬리지연 지표. sysbench·하니스 출력에 등장. |
| **EXPLAIN ANALYZE** / **BUFFERS** | ✅ 📊 | 실제 실행 후 계획+실측시간(+버퍼 접근)을 보여주는 명령/옵션. ②③ 측정의 근간. |
| **shared hit / read** (EXPLAIN BUFFERS) | ✅ 📊 | 버퍼 캐시 히트 / 디스크 읽기 블록 수. 로그가 `shared hit`만(read 없음) → warm cache 증거. |
| **psycopg2 / libpq** · **mysqlclient / libmysqlclient** · **mysql-connector-python** | ✅ | PG C드라이버/그 기반 C라이브러리 · MySQL C드라이버/C라이브러리 · MySQL 순수 Python 드라이버(C확장 옵션). claim④ 공정화의 핵심. |
| **index parity** (인덱스 패리티) | 🟡 | "parity"는 서술적 표현. 사실은 정확: **InnoDB는 FK 컬럼에 인덱스를 자동 생성, PostgreSQL은 안 함** → PG에 수동으로 동일 인덱스를 부여해 공정하게 맞춤. |

---

## 정리 — 손봐야 했던 용어 (🟡)

| 내가 쓴 표현 | 문제 | 정확한 표현 |
|---|---|---|
| in-heap MVCC | 정식명 아님(개념은 정확) | "구 행 버전을 heap에 보관" |
| write amplification | PG 맥락엔 부정확 소지 | 제거함 → "dead tuple bloat" / 정밀히는 non-HOT UPDATE |
| first-committer-wins | SI 이론 용어 | PG 구현은 **first-updater-wins** (둘 다 통용) |
| fail-loud | 비표준 | 표준은 **fail-fast** |
| index parity | "parity"는 서술적 | "FK 인덱스 자동생성 차이를 수동으로 보정" |

> 나머지 용어는 전부 표준이거나(✅) 우리 로그·EXPLAIN 출력에 실제로 등장한 정식 명칭(📊)이다.
> 측정·검증 전 과정: [VALIDITY.md](VALIDITY.md)
