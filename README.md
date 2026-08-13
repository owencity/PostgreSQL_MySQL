<div align="center">

# 🐘 PostgreSQL vs 🐬 MySQL — 통념 검증 사이드 프로젝트

**신규 대규모 시스템에 PostgreSQL을 선택한 결정이 '느낌'이 아니라 '근거'인지, 직접 측정해 검증한 기록**

![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16-336791?style=for-the-badge&logo=postgresql&logoColor=white)
![MySQL](https://img.shields.io/badge/MySQL-8.4_LTS-4479A1?style=for-the-badge&logo=mysql&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=for-the-badge&logo=python&logoColor=white)

![sysbench](https://img.shields.io/badge/Bench-sysbench-00599C?style=flat-square)
![OCI](https://img.shields.io/badge/Oracle_Cloud-4vCPU_·_24GB-F80000?style=flat-square&logo=oracle&logoColor=white)
![CI](https://img.shields.io/badge/CI-GitHub_Actions-2088FF?style=flat-square&logo=githubactions&logoColor=white)

<sub>상세 측정치 · 실행계획 · 분석은 **개인 사이트 포트폴리오**에서. 이 문서는 배경 · 구조 · 요약.</sub>

</div>

---

## 📑 목차
[Why](#-why--왜-시작했나) · [What](#-what--무엇을-검증하나) · [How](#-how--어떻게) · [Opinion](#-opinion--검증-후-결론) · [스택](#-기술-스택) · [아키텍처](#%EF%B8%8F-아키텍처) · [ERD](#-데이터-모델-erd) · [테스트](#-무엇으로-테스트했나) · [요약](#-테스트-요약)

---

## 🤔 Why — 왜 시작했나

사내에서 **신규 대규모 시스템 도입 + 기존 시스템 마이그레이션**을 진행 중인데, 아직 라이브 전이라
비교적 자유롭게 DBMS를 새로 고를 수 있는 상황이었다. 이 기회에 관성적으로 쓰던 **MySQL 대신
PostgreSQL을 선택**했다.

문제는 그 근거가 *"복잡 쿼리·정합성엔 PG가 낫다더라"* 수준의 **통념**에 머물러 있었다는 것.
대규모 시스템의 DBMS는 한번 정하면 되돌리기 어렵다. → **내 선택을 데이터로 검증**하려 시작했다.

## 🎯 What — 무엇을 검증하나

현장에서 자주 듣는 **5가지 통념**을 참/거짓/조건부로 가린다.

| # | 통념 | 사전 가설 |
|:-:|---|---|
| ① | 간단한 작업은 MySQL이 빠르다 | 부분 참 가능 (단순 PK 경로) |
| ② | 대규모 JOIN은 PostgreSQL이 빠르다 | 참 예상 (플래너·병렬) |
| ③ | 대규모 분석은 PostgreSQL이 우위 | 참 예상 (병렬 쿼리) |
| ④ | PG는 MVCC라 동시 쓰기가 좋다 | ⚠️ **부분 거짓 예상** (둘 다 MVCC) |
| ⑤ | ERP엔 PG의 정합성·트랜잭션이 유리 | 참 예상 (**결정의 핵심**) |

> [!IMPORTANT]
> **"PostgreSQL이 다 이긴다"는 결론은 레드플래그.** 신뢰받는 결론은 트레이드오프 —
> *"PG가 X·Y에서, MySQL이 Z에서 이긴다. 우리 시스템은 X·Y가 핵심이라 PG."*

도메인은 **주문-재고-배송 풀필먼트**(ERP의 SCM/주문/재고/결제/배송 모듈 축약, 14테이블)를 데이터
그릇으로 사용해 다중조인 · 대규모 분석 · 동시성 · 정합성을 한 번에 자극한다.

## ⚙️ How — 어떻게

- 두 엔진을 **동일 코어 · 동일 버퍼 · 동일 데이터(CSV)** 로 맞춰 공정 비교
- 단순 OLTP = **sysbench**, 복합 쿼리 = **`EXPLAIN ANALYZE`**(왜 빠른지 실행계획으로 증명),
  동시성·정합성 = **Python 하니스**
- 개발은 로컬 Docker, 최종 측정은 **OCI(4vCPU/24GB) + GitHub Actions** 자동화

## 💡 Opinion — 검증 후 결론

- **②③(대규모 조인·분석)은 PG가 분명히 빠르다** — 실행계획상 PG는 병렬 해시조인/병렬 스캔을 쓰고
  MySQL은 이 쿼리 모양을 병렬화하지 못한다(아키텍처 한계, 튜닝 문제 아님).
- **①(단순 OLTP)도 sysbench 처리량은 PG가 앞섰지만 단정은 금물** — sbtest·warm cache 조건이고,
  insert 꼬리지연은 오히려 MySQL이 안정적이었다(= "PG가 다 이긴다"는 거짓).
- **④("MVCC라 PG 쓰기 우위")는 통념의 인과 자체가 틀렸다** — 둘 다 MVCC다. 처음엔 드라이버 비대칭으로
  측정이 오염됐던 걸 적발해 양쪽 C 드라이버로 **공정화**했고, 그 결과 쓰기 격차는 1.44×→**1.22×로 좁혀졌다**
  (modest한 우위, "MVCC 덕분" 아님). PG는 그 대가로 hot row dead tuple bloat을 진다.
- **결정적 근거는 ⑤ 정합성**이었다. 같은 격리수준에서도 MySQL은 naive한 동시 차감 코드에서
  **과다판매(lost update)** 를 조용히 내고(fail-silent) **DDL 롤백이 안 되는** 반면, PG는 충돌을
  직렬화 오류로 거부(fail-loud)하고 DDL도 롤백된다.
- ✅ **결론: 직관으로 고른 PostgreSQL이, 우리 시스템 요구(복잡 쿼리·분석·정합성)에 한해서는 데이터로
  뒷받침되는 합리적 선택이었다.** (단순 키-값 트래픽 위주였다면 결론이 달랐을 수 있음 → **맥락 의존**.)

---

## 🧱 기술 스택

| 구분 | 사용 |
|---|---|
| **DBMS** | PostgreSQL 16 · MySQL 8.4 LTS (둘 다 현재 주류 LTS급, 공정한 최신판 대결) |
| **컨테이너** | Docker · Docker Compose (리소스·튜닝 대칭 구성) |
| **부하·측정** | sysbench · Python(`psycopg2`, `mysqlclient` — 둘 다 네이티브 C 드라이버) · `EXPLAIN ANALYZE` |
| **자동화** | GitHub Actions(`workflow_dispatch`) → SSH → OCI |
| **인프라** | Oracle Cloud(OCI) Ubuntu, 4 vCPU / 24 GB |

---

## 🏗️ 아키텍처

```mermaid
flowchart LR
    subgraph LOCAL["🖥️ 로컬 Docker · 개발/반복"]
        direction TB
        L1[(PostgreSQL 16<br/>buffer 1.5GB)]
        L2[(MySQL 8.4<br/>buffer 1.5GB)]
    end
    subgraph GHA["⚙️ GitHub Actions · 리모컨"]
        direction TB
        W["workflow_dispatch<br/>checkout → rsync<br/>→ run_all.sh → 결과 회수"]
    end
    subgraph OCI["☁️ OCI 4vCPU·24GB · 최종 측정"]
        direction TB
        O1[(PostgreSQL 16<br/>buffer 6GB)]
        O2[(MySQL 8.4<br/>buffer 6GB)]
    end
    LOCAL -. "동일 compose<br/>(+OCI 오버라이드)" .-> OCI
    W == "SSH / rsync" ==> OCI
    OCI -. "results/ 아티팩트" .-> W
```

**핵심 설계 원칙**
- 🎛️ **호스팅 러너는 트리거(리모컨)만**, 실제 DB·측정은 전용 OCI 하드웨어에서 → "전용 환경 측정" 신뢰성 확보
- 🧬 **동일 CSV 적재**로 데이터 분포 편향 제거 (`generate.py` → COPY/LOAD DATA)
- 🪞 **공정성 보정**: 동일 코어 · 동일 버퍼 · 동일 통계(ANALYZE) · **인덱스 패리티**
  (InnoDB는 FK 자동 인덱스, PG는 수동 → PG에 명시적으로 동일 부여)

---

## 🗺️ 데이터 모델 (ERD)

> 주문-재고-배송 풀필먼트 14테이블 (PostgreSQL/MySQL 동등 스키마)

```mermaid
erDiagram
    categories          ||--o{ products            : "분류"
    suppliers           ||--o{ products            : "공급"
    categories          ||--o{ categories          : "상위-하위"
    products            ||--o{ inventory           : "재고"
    warehouses          ||--o{ inventory           : "보관"
    products            ||--o{ inventory_movements : "이동"
    warehouses          ||--o{ inventory_movements : "입출고"
    customers           ||--o{ orders              : "주문"
    warehouses          ||--o{ orders              : "출고지"
    orders              ||--o{ order_items         : "상세"
    products            ||--o{ order_items         : "품목"
    orders              ||--o{ payments            : "결제"
    orders              ||--o{ shipments           : "배송"
    carriers            ||--o{ shipments           : "택배사"
    shipments           ||--o{ shipment_items      : "구성"
    order_items         ||--o{ shipment_items      : "발송"
    orders              ||--o{ returns             : "반품"

    customers {
        bigint    id PK
        text      name
        text      email
        varchar   grade "bronze/silver/gold/vip"
        jsonb     meta
        timestamptz created_at
    }
    categories {
        bigint    id PK
        text      name
        bigint    parent_id FK "self"
    }
    suppliers {
        bigint    id PK
        text      name
        varchar   business_no
        timestamptz created_at
    }
    carriers {
        bigint    id PK
        text      name
    }
    warehouses {
        bigint    id PK
        text      name
        text      region
        timestamptz created_at
    }
    products {
        bigint    id PK
        bigint    category_id FK
        bigint    supplier_id FK
        varchar   sku
        text      name
        int       price "CHECK >= 0"
        int       cost "CHECK >= 0"
        varchar   status "active/discontinued"
        jsonb     attrs
        timestamptz created_at
    }
    inventory {
        bigint    id PK
        bigint    warehouse_id FK "UQ(wh,prod)"
        bigint    product_id FK
        int       quantity "CHECK >= 0"
        int       reserved "CHECK >= 0"
        timestamptz updated_at
    }
    inventory_movements {
        bigint    id PK
        bigint    warehouse_id FK
        bigint    product_id FK
        varchar   movement_type "in/out/adjust"
        int       qty
        bigint    ref_order_id
        timestamptz moved_at
    }
    orders {
        bigint    id PK
        bigint    customer_id FK
        bigint    warehouse_id FK
        varchar   order_no
        varchar   status "created/paid/shipped/delivered/canceled"
        bigint    total_amount "CHECK >= 0"
        timestamptz ordered_at
    }
    order_items {
        bigint    id PK
        bigint    order_id FK
        bigint    product_id FK
        int       qty "CHECK > 0"
        int       unit_price
        bigint    amount
    }
    payments {
        bigint    id PK
        bigint    order_id FK
        varchar   method "card/bank/point"
        bigint    amount
        varchar   status "ok/failed/refunded"
        timestamptz paid_at
    }
    shipments {
        bigint    id PK
        bigint    order_id FK
        bigint    carrier_id FK
        varchar   status "ready/in_transit/delivered"
        timestamptz shipped_at
        timestamptz delivered_at
    }
    shipment_items {
        bigint    id PK
        bigint    shipment_id FK
        bigint    order_item_id FK
        int       qty
    }
    returns {
        bigint    id PK
        bigint    order_id FK
        varchar   reason
        varchar   status
        timestamptz requested_at
    }
```

<sub>🔑 대용량 FACT: `order_items` · `inventory_movements` (수백만~수천만 행) · 🔥 동시성 핫스팟: `inventory.quantity`</sub>

---

## 🧪 무엇으로 테스트했나

| # | 측정 도구 | 시나리오 |
|:-:|---|---|
| ① 단순 OLTP | sysbench `oltp_point_select`/`oltp_insert` | 단건 조회·삽입 처리량 |
| ② 다중조인 | 커스텀 SQL + `EXPLAIN ANALYZE` | 7테이블 매출 리포트 (조인 전략 비교) |
| ③ 대규모 분석 | 커스텀 SQL + `EXPLAIN ANALYZE` | 집계·윈도우·병렬 쿼리 (병렬워커 관찰) |
| ④ 동시성 | Python 동시 부하 하니스 | 주문 폭주(재고차감+INSERT) + 대시보드 동시 집계 |
| ⑤ 정합성 | Python 트랜잭션 제어 | 트랜잭셔널 DDL / CHECK / 동시 차감 lost update |

> [!NOTE]
> **방법론 투명성 (드라이버 공정성)**: ①은 **sysbench**로 측정 — PG/MySQL 모두 **네이티브 C 드라이버**(libpq/libmysqlclient)라 공정. ②③은 **`EXPLAIN ANALYZE` 서버측 실행시간**(클라이언트·드라이버 배제), ⑤는 **결정론적 동작**(성능 무관)이라 모두 드라이버 영향 없음.
> ④는 Python 하니스다. medium까지 MySQL이 순수 Python(`mysql-connector`)이라 **처리량이 비대칭 오염**됐고, 이를 적발해 **MySQL도 네이티브 C(`mysqlclient`)로 교체** → large부터 PG `psycopg2`(C) vs MySQL `mysqlclient`(C)로 **공정 측정**(격차 1.44×→1.22×로 축소). 적발·수정 전말: [`docs/VALIDITY.md`](docs/VALIDITY.md).

---

## 📊 테스트 요약

> **OCI large 실측치** (2026-06-20 · OCI 4vCPU/24GB · buffer 6GB 각 · scale=large **주문 607만 / order_items 1,321만**) · 상세는 개인 사이트.
> claim④·⑤는 **양쪽 네이티브 C 드라이버**로 공정 측정(드라이버 오염 제거). medium 결과·검증 경위는 아래 링크.

| # | 통념 | 결과 | 핵심 근거 (OCI large 실측) |
|:-:|---|:-:|---|
| ① | 단순작업 MySQL↑ | ❌ **거짓(조건부)** | sysbench(양쪽 네이티브 C, 공정) point\_select: PG 22,495/s vs MySQL 13,636/s **(1.65×)** · insert: PG 5,117/s vs MySQL 1,319/s **(3.9×)** · **단 anti-claim**: 꼬리지연 max는 MySQL이 안정적(insert 44ms vs PG 268ms) · sbtest·warm cache 단서 |
| ② | 대규모 JOIN PG↑ | ✅ **참** | 7테이블 조인 PG **~18.1s** vs MySQL **~85.5s** · **PG 4.7×**(medium 4.0×→확대) · PG=Parallel Hash Join(4워커) / MySQL=행당 PK조회 Nested Loop |
| ③ | 대규모 분석 PG↑ | ✅ **참** | Q4(입출고 집계 13M행) PG **0.87s** vs MySQL **59.6s** **(69×)** · Q2 **38×** · PG=병렬워커4 / MySQL=단일스레드 · scale↑일수록 격차↑ |
| ④ | MVCC라 PG 쓰기↑ | ⚠️ **인과 틀림** | 통념 인과("MVCC라 빠르다")는 **거짓**(둘 다 MVCC) · **공정 측정**(양쪽 C): 쓰기 PG 1,150 vs MySQL 946 commits/sec = **1.22×**(오염 측정 1.44×보다 좁혀짐) · PG는 hot row dead tuple **34,169건** bloat 부담 |
| ⑤ | ERP 정합성 PG↑ | ✅ **참(결정타)** | 동일 RR에서 MySQL lost update **257건**(fail-silent, 조용히 덮어씀) / PG **0건**(fail-loud, 충돌을 직렬화 오류로 거부→재시도) · MySQL은 DDL 롤백 불가 / PG는 가능 · **결정론적 동작이라 드라이버 무관** |

📄 원천 데이터 → [`results/oci/`](results/oci/) ([large](results/oci/2026-06-20_large.md) · [medium](results/oci/2026-06-20_medium.md)) · 🔬 **할루시 검증 로그 → [`docs/VALIDITY.md`](docs/VALIDITY.md)** · 📚 **용어 검증 사전 → [`docs/GLOSSARY.md`](docs/GLOSSARY.md)** · OCI 가이드 → [`docs/OCI.md`](docs/OCI.md)

---

## 🚀 재현 방법

```bash
docker compose up -d
bash scripts/load_schema.sh
python data/generate.py --scale small        # small / medium / large
bash scripts/load_data.sh
SCALE=small OCI=0 bash scripts/run_all.sh     # 전체 파이프라인 → results/run_*.log
```

OCI 자동 측정(GitHub Actions)은 [docs/OCI.md](docs/OCI.md) 참조.
