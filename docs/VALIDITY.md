# 🔬 할루시네이션 검증 로그 (Validity Audit)

> 이 프로젝트의 모든 결론은 **추측이 아니라 로그·코드 라인으로 뒷받침되어야 한다.**
> "그럴듯한 설명"을 적어두고 넘어가지 않기 위해, 결론을 의심하고 → 원본 증거로 검증하고 →
> 틀린 건 잡아낸 기록을 여기 남긴다. **목표: 측정값과 인과 설명 양쪽 모두 0 할루시.**

검증 대상 로그: [`results/oci/run_20260620_medium.log`](../results/oci/run_20260620_medium.log) (OCI 4vCPU/24GB, scale=medium)

---

## 0. 가장 중요한 원칙 — "순수 성능"의 정의

**한쪽을 더 튜닝하지 않았는가?** (사용자 요구: *"누굴 더 튜닝한 게 아니라 순수의 성능 차이"*)

| 항목 | PostgreSQL 16 | MySQL 8.4 | 대칭? |
|---|---|---|---|
| CPU | 4 vCPU | 4 vCPU | ✅ |
| 주 버퍼 | shared_buffers=6GB | innodb_buffer_pool=6GB | ✅ 동일 부여 (단 캐시 모델 다름 ¹) |
| 작업 메모리 | work_mem=128MB | join+sort_buffer=128M | ✅ 근사 |
| 내구성 | synchronous_commit=on | flush_log_at_trx_commit=1 | ✅ (둘 다 full fsync) |
| 병렬 워커 | max_parallel_workers_per_gather=4 | innodb_parallel_read_threads=4 | ⚠️ 둘 다 4, **단 메커니즘 다름** ² |

**¹ 주 버퍼 (캐시 모델 차이):** 둘 다 데이터+인덱스 페이지를 담는 DB 캐시이고 각 6GB로 맞췄다(관례적 공정).
단 InnoDB는 `flush_method=O_DIRECT`로 **OS 페이지 캐시를 우회** → 6GB가 캐시 전부. PostgreSQL은 O_DIRECT를
안 써 **OS 캐시를 추가로 활용**(이중 버퍼링)하므로 `effective_cache_size=12GB`로 플래너에 알린다. 즉 PG는
설계상 OS 캐시 여유를 더 얻는다. 단 우리 쿼리는 데이터가 6GB에 들어가 `shared hit`(디스크 read 0)이라 영향은 작았다.

**² 병렬 워커 (메커니즘 차이):** 이름이 다른 이유는 기능이 다르기 때문. PG `per_gather`는 일반 쿼리
(Seq Scan·Hash Join·Aggregate)를 병렬 실행해 우리 JOIN/GROUP BY에 **적용**되지만, MySQL
`parallel_read_threads`는 `COUNT(*)`·`CHECK TABLE` 등 **제한적 스캔만** 병렬화하고 일반 JOIN/GROUP BY는 단일스레드다.

> [!IMPORTANT]
> **MySQL을 불리하게 만든 설정은 없다.** 병렬 워커를 **양쪽 다 4로** 줬다.
> MySQL이 ②③에서 병렬을 못 쓴 건 우리가 안 줘서가 아니라 위 ²의 **아키텍처 한계**다.
> 근거: [docker-compose.oci.yml](../docker-compose.oci.yml#L27) (PG) vs [#L52](../docker-compose.oci.yml#L52) (MySQL).
> → 이건 "저격 튜닝"이 아니라 **설계 차이를 그대로 노출**한 것.

---

## 1. 🔴 할루시 적발 — claim④ "PG 쓰기 우위 원인 = 병렬 I/O"

**의심한 문장(내가 처음 결과 MD에 썼던 것):** *"PG 우위 원인은 MVCC 아닌 병렬 I/O."*

**검증:** [claim4_mvcc/concurrent.py](../benchmarks/claim4_mvcc/concurrent.py#L41-L49) 의 드라이버 확인.
```python
if engine == "pg":
    import psycopg2                 # ← C 확장 (libpq), 빠름
    ...
import mysql.connector              # ← 순수 Python 구현, 느림
```

**증거:** claim④는 Python 하니스로 측정 → **드라이버가 비대칭**이다.
- `psycopg2` = C 확장 (네이티브 libpq)
- `mysql-connector-python` = 순수 Python
- 이건 claim①에서 우리가 **sysbench로 갈아탄 바로 그 이유**와 동일한 오염.

**판정:** ❌ **할루시였음.**
1. "병렬 I/O"라는 원인은 **어떤 로그에도 근거가 없다** — 내가 지어낸 설명.
2. claim④의 **commits/sec(1,210 vs 839)·읽기지연(1,208 vs 5,638ms) 절대값은 신뢰 불가** —
   엔진이 아니라 드라이버 속도차가 섞여 있다.

**조치 (1차 — medium):**
- 결과 MD·README에서 "병렬 I/O" 문장 **삭제**.
- medium의 claim④ **처리량 절대값은 폐기**. 신뢰 가능한 신호는 PG `n_dead_tup=8,679`
  (`pg_stat_user_tables` 엔진 내부값, 드라이버 무관). → claim④ 결론을 "처리량이 빠르다"가 아니라
  **"PG는 in-heap MVCC라 hot row에서 bloat이 실제로 쌓인다"**로 재정의.
- 로그 증거: run_20260620_medium.log L353-358 `inventory | n_dead_tup=8,679`.

**조치 (2차 — 측정법 자체를 공정화, large부터 적용):**
- 폐기에 그치지 않고 **드라이버 자체를 대등하게** 맞췄다. MySQL 측 하니스를
  `mysql-connector-python`(순수 Python) → **`mysqlclient`(MySQLdb, 네이티브 C)** 로 교체.
  → PG `psycopg2`(C) vs MySQL `mysqlclient`(C) = **양쪽 네이티브 C, 공정 비교 성립.**
- 적용: [concurrent.py](../benchmarks/claim4_mvcc/concurrent.py) (claim④), [integrity.py](../benchmarks/claim5_integrity/integrity.py) (claim⑤도 통일 — 순수 Python 드라이버를 레포에서 완전 제거),
  [oci_bootstrap.sh](../scripts/oci_bootstrap.sh) (mysqlclient + libmysqlclient-dev 설치).
- ⇒ **large 측정부터 claim④ 처리량은 신뢰값**으로 보고 가능. medium 수치는 구 드라이버라 폐기 상태 유지(측정법이 달라 scale 비교 불가, 기록용으로 남김).

**검증 결과 (가설 입증):** 공정화 전후 쓰기 처리량 격차가 실제로 좁혀졌다.
| | MySQL commits/sec | PG commits/sec | 격차 |
|---|---|---|---|
| medium (오염: MySQL=순수 Python) | 839 | 1,210 | PG 1.44× |
| large (공정: 양쪽 C) | **946** | 1,150 | PG **1.22×** |

→ MySQL 측이 C 드라이버로 바뀌자 처리량이 올라가 격차가 1.44×→1.22×로 축소.
**이전 격차의 상당부분이 엔진이 아니라 드라이버였음**이 데이터로 확인됐다. 공정 측정 후에도 PG가
modest하게 앞서지만(1.22×), 이는 "MVCC 덕분"이 아니며 PG는 dead tuple 34,169건 bloat을 대가로 치른다.
(스모크 검증 3s에서도 동일 방향: MySQL 435 vs PG 539 commits/sec.)

---

## 2. 🟡 과잉 일반화 차단 — claim① "단순작업도 PG가 빠르다"

**의심:** sysbench에서 PG가 다 이겼다고 "MySQL은 단순작업도 느리다"로 일반화해도 되나?

**검증 A — 드라이버는 공정한가?** [claim1/run.sh](../benchmarks/claim1_simple_ops/run.sh#L22-L25):
```
--db-driver=pgsql ... (libpq, 네이티브 C)
--db-driver=mysql ... (libmysqlclient, 네이티브 C)
```
→ ✅ **공정.** sysbench는 양쪽 다 네이티브 C 드라이버. claim④와 달리 오염 없음.

**검증 B — 무엇을 측정했나?** [run.sh#L8](../benchmarks/claim1_simple_ops/run.sh#L8):
> "sysbench는 자체 테이블(sbtest)을 prepare로 생성하므로 식권 스키마와 무관."

→ claim①은 **sbtest(10테이블×10만행) 범용 OLTP**이지, 우리 ERP 도메인 테이블의 단건 조회가 아니다.

**검증 C — PG가 *모든* 면에서 이겼나? (anti-claim 탐색)** medium 로그 tail latency:
| | MySQL max | PG max |
|---|---|---|
| point_select (L118/125) | 43.45ms | 28.60ms (PG승) |
| **insert (L134/140)** | **75.77ms** | **204.18ms (MySQL승!)** |
| read_write (L164/170) | 98.12ms | 55.00ms (PG승) |

→ **insert의 꼬리지연(max)은 MySQL이 더 안정적.** PG는 처리량은 높지만 체크포인트/오토배큠
스파이크로 가끔 튄다. **"PG가 다 이긴다"는 거짓.**

**판정:** ⚠️ **조건부 참.** 처리량은 이 환경에서 PG 우위가 맞지만 (공정 드라이버),
"단순작업 = MySQL"은 거짓. 단 ① 일반화 금지(sbtest·warm cache), ② insert 꼬리지연은 MySQL 우위.

**조치:** README ①에 "이 환경에서" 단서 + insert tail latency anti-claim 추가.

---

## 3. 🟡 인과 정밀화 — claim② "PG 플래너가 더 똑똑해서 이긴다"

**의심:** "플래너가 똑똑하다"는 평가어. 실제 무슨 일이 일어났는지로 바꿔야 함.

**검증:** EXPLAIN ANALYZE 원문 (서버측 실행시간, [run.sh#L16](../benchmarks/claim2_join/run.sh#L16) — 클라이언트 왕복 배제 = 드라이버 오염 없음).
- **PG** (L184, L202): `Gather Merge · Workers Launched: 4` + `Parallel Hash Join` 다단.
- **MySQL** (L271-285): `Nested loop inner join` 5중첩 + `Single-row index lookup ... loops=1.84e+6`
  (행마다 PK 조회 184만 회).

**판정:** ✅ 결과(4×)는 사실. 단 인과는 **정밀하게**:
- ❌ "PG 플래너가 똑똑" (평가)
- ✅ "PG는 Parallel Hash Join(4워커) 선택, MySQL은 행당 PK 조회 Nested Loop 선택 + 이 쿼리 모양을 병렬화 못 함" (사실)
- 주의: MySQL도 8.0.18+에서 hash join을 한다. **여기서 NL을 고른 건 PK 인덱스가 있어서**지
  "MySQL은 hash join을 못 한다"가 아니다. (이 표현도 할루시 후보 → 사용 금지)

**조치:** README/결과 MD에서 "각 엔진이 실제로 선택한 실행계획"으로 기술.

---

## 4. 🟡 조건 명시 — claim③ "분석 쿼리 최대 53×"

**의심:** 53×는 너무 큰 숫자. 재현 조건이 빠지면 할루시처럼 보인다.

**검증 — warm cache 여부:** claim② PG 플랜 L198 `Buffers: shared hit=78133`
→ **전부 `hit`, `read=` 없음 = 디스크 I/O 0, 100% 버퍼 캐시 히트.**

**판정:** ✅ 수치는 사실(로그 그대로). 단 **조건부**:
- 6GB 버퍼에 medium 데이터가 거의 다 올라간 **CPU 바운드 상태**. I/O 바운드 환경에선 절대 배율이 달라질 수 있다.
- 단, "MySQL은 이 쿼리들을 병렬화 못 한다"는 사실은 캐시 여부와 무관하게 유지됨.

**조치:** ③ 결과에 "warm cache(디스크 I/O 0) 조건" 명시.

---

## 5. 🟡 인과 정밀화 — claim⑤ "PG가 lost update를 막아준다"

**의심:** "PG가 막아준다"는 표현이 "PG가 자동으로 안전하다"로 오해될 수 있음.

**검증:** [integrity.py#L99-L116](../benchmarks/claim5_integrity/integrity.py#L99-L116) + 로그 L366-375.
- MySQL RR: 커밋성공=300, 직렬화실패=0 → **264건 조용히 손실(lost update)**.
- PG RR: 커밋성공=39, **직렬화실패=261** → lost update=0.

**중요한 뉘앙스:** PG가 "막은" 방식은 **충돌 트랜잭션을 직렬화 오류로 중단**시킨 것이다
(snapshot isolation 이론의 *first-committer-wins*, PG 구현 명칭으로는 *first-updater-wins*). 즉
PG=**시끄럽게 실패(앱이 재시도해야 함; 표준 용어로 fail-fast)**, MySQL=**조용히 데이터 손실(fail-silent)**.
※ 용어 정식성 검증은 [GLOSSARY.md](GLOSSARY.md) 참조.

**판정:** ✅ 결론(ERP 정합성은 PG 유리)은 사실 + **드라이버 무관**(성능 아닌 결정론적 동작이라
psycopg2/mysql-connector 속도차의 영향 없음). 단 표현은:
- ❌ "PG가 lost update를 자동으로 막는다"
- ✅ "PG는 충돌을 직렬화 오류로 거부(fail-loud, 재시도 유도), MySQL RR은 무락 통과로 조용히 덮어씀(fail-silent)"

**조치:** README ⑤ 표현 정밀화.

---

## 6. 🟢 단위 오해 방지 — "pg shared_buffers=786432"

**검증:** 로그 L10 `pg shared_buffers=786432`. PG는 이 값을 **8kB 페이지 수**로 보고한다.
→ 786,432 × 8KB = **6GB** (의도한 값 정상). "786,432 MB"가 아니다.

**조치:** 결과 문서에 단위 주석.

---

## 7. 🟢 데이터 공백 인지 — shipment_items = 0행

**검증:** 로그 L65/91-92 `shipment_items 0 rows / COPY 0`. (생성기가 의도적으로 비움)

**영향 분석:** 측정에 쓰인 쿼리 점검 →
- claim② ([query.sql](../benchmarks/claim2_join/query.sql)): order_items·orders·products·categories·customers·warehouses·payments. **shipment_items 미사용.**
- claim③ ([run.sh#L17-30](../benchmarks/claim3_largescale/run.sh#L17-L30)): orders·order_items·inventory_movements. **미사용.**

**판정:** ✅ **영향 없음** — 측정된 어떤 claim도 shipment_items를 조인하지 않는다.
다만 "배송-품목 경로는 이 벤치에서 검증되지 않음"은 명시해 둔다.

---

## 종합 — 신뢰 등급

| claim | 측정 방식 | 드라이버 공정성 | 신뢰 |
|:-:|---|---|:-:|
| ① 단순 OLTP | sysbench (네이티브 C 양쪽) | ✅ 공정 | **높음** (단 sbtest·warm cache 단서) |
| ② JOIN | EXPLAIN ANALYZE (서버측) | ✅ 드라이버 무관 | **높음** |
| ③ 분석 | EXPLAIN ANALYZE (서버측) | ✅ 드라이버 무관 | **높음** (warm cache 조건) |
| ④ MVCC 처리량 | Python 하니스 | ❌ **비대칭(오염)** | **낮음 — 처리량 절대값 폐기** |
| ④ dead tuple | pg_stat_user_tables | ✅ 엔진 내부값 | **높음** (이게 ④의 진짜 결론) |
| ⑤ 정합성 | 결정론적 동작 | ✅ 드라이버 무관 | **높음** |

**핵심 교훈:** claim④의 처리량 숫자를 근거로 인과를 설명하려다 "병렬 I/O" 할루시가 나왔다.
드라이버가 오염된 측정값은 **버리고**, 오염되지 않은 신호(dead tuple)로만 결론을 세웠다.
