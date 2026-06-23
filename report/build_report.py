#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
MySQL vs PostgreSQL 통념 검증 — 발표용 PPTX + 본인용 PDF + 차트 PNG 생성.
데이터 출처: results/oci/run_20260620_large.log (공정 측정), medium 로그.
실행: python report/build_report.py
"""
import os
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter

# ── 한글 폰트 (Windows 맑은 고딕) ──
plt.rcParams["font.family"] = "Malgun Gothic"
plt.rcParams["axes.unicode_minus"] = False

HERE = os.path.dirname(os.path.abspath(__file__))
CH = os.path.join(HERE, "charts")
os.makedirs(CH, exist_ok=True)

PG = "#336791"      # PostgreSQL 브랜드 블루
MY = "#E97817"      # MySQL 대비 오렌지
GREY = "#888888"

# ============================================================
# 데이터 (OCI large, 공정 측정 / 일부 medium 대비)
# ============================================================
# ① sysbench 처리량 (large)
sb_labels = ["point_select\n(/s)", "insert\n(/s)", "read_only\n(tps)", "read_write\n(tps)"]
sb_mysql  = [13636, 1319, 793, 397]
sb_pg     = [22495, 5117, 1146, 708]

# ② JOIN 실행시간(s) medium/large
join_med = {"PG": 5.81, "MySQL": 23.51}   # 4.0x
join_lrg = {"PG": 18.08, "MySQL": 85.49}  # 4.7x

# ③ 분석 쿼리 실행시간(s) large
an_labels = ["Q1\n월별집계", "Q2\n상품누적", "Q3\n고객상위", "Q4\n입출고13M"]
an_pg     = [0.785, 1.052, 0.976, 0.869]
an_mysql  = [5.5,   39.796, 20.573, 59.585]
an_mult   = [m/p for m, p in zip(an_mysql, an_pg)]

# ④ MVCC 쓰기 처리량 (공정성 전/후)
mvcc = {
    "medium\n(오염: MySQL 순수Python)": {"MySQL": 839, "PG": 1210, "mult": 1.44},
    "large\n(공정: 양쪽 C 드라이버)":    {"MySQL": 946, "PG": 1150, "mult": 1.22},
}
dead_tuple = {"medium": 8679, "large": 34169}

# ⑤ 정합성 lost update (large)
lost = {"MySQL": 257, "PG": 0}

# 요약 배율 (PG가 몇 배 — 처리량/속도)
summ_labels = ["①point_select", "①insert", "②7테이블JOIN", "③분석 Q4", "④동시쓰기"]
summ_mult   = [1.65, 3.88, 4.73, 68.6, 1.22]

# 발표 대본 (슬라이드 순서대로 — PPTX 노트 + 별도 마크다운 공용)
SPEAKER_NOTES = [
# 1 타이틀
"[약 20초] 안녕하세요. 신규 대규모 시스템의 DBMS로 PostgreSQL을 선택했는데, 그 결정이 '느낌'이 "
"아니라 '근거'인지 직접 측정해 검증한 기록을 공유합니다. MySQL 8.4와 PostgreSQL 16을 동일한 리소스로, "
"OCI 4코어 24기가 환경에서 주문 600만 건 규모로 비교했습니다.",
# 2 5가지 통념
"[약 40초] 현장에서 자주 듣는 다섯 가지 통념을 참/거짓/조건부로 가렸습니다. 단순작업은 MySQL이 빠르다, "
"대규모 조인과 분석은 PG가 빠르다, PG는 MVCC라 쓰기가 좋다, 그리고 ERP엔 PG 정합성이 유리하다. "
"미리 말씀드리면 'PostgreSQL이 다 이긴다'는 결론은 오히려 레드플래그로 봤습니다. 신뢰할 결론은 "
"트레이드오프 — PG가 어디서 이기고 MySQL이 어디서 이기는가 — 니까요.",
# 3 방법론
"[약 50초] 공정성이 핵심입니다. CPU 4코어, 주 버퍼 6기가, 내구성은 둘 다 최고 안전 모드, 병렬 워커도 "
"양쪽 4로 동일하게 줬고 같은 CSV를 적재했습니다. 단 두 가지는 정직하게 짚습니다. 버퍼는 6기가로 같이 "
"줬지만 PG는 OS 캐시를 추가로 쓰는 설계라 캐시 여유가 더 있고, 병렬 워커는 둘 다 4지만 메커니즘이 달라 "
"MySQL은 일반 조인·집계를 병렬화하지 못합니다. 이건 MySQL을 불리하게 튜닝한 게 아니라 아키텍처 차이를 "
"그대로 드러낸 겁니다. 그리고 측정 도중 드라이버 오염을 발견해 바로잡았는데, 그 얘기는 뒤에서 하겠습니다.",
# 4 ① sysbench
"[약 40초] 먼저 단순 OLTP입니다. sysbench로 단건 조회·삽입 처리량을 쟀고, 양쪽 다 네이티브 C 드라이버라 "
"공정합니다. 결과는 처리량 전 항목에서 PG가 앞섰습니다 — 통념과 반대죠. 다만 anti-claim 하나, 꼬리 지연 "
"즉 최악 응답시간은 insert에서 MySQL이 더 안정적이었습니다. PG는 평균은 빠른데 체크포인트나 오토배큠 때 "
"가끔 튑니다. 또 sysbench 전용 테이블에 warm cache 조건이라 '단순작업은 무조건 MySQL이 느리다'로 "
"일반화하면 안 됩니다.",
# 5 ② JOIN
"[약 45초] 7개 테이블을 조인하는 매출 리포트입니다. EXPLAIN ANALYZE로 서버 실행시간만 쟀습니다. PG가 "
"18초, MySQL이 85초로 4.7배 차이고, 데이터가 커질수록 격차가 벌어졌습니다. 이유는 실행계획에 그대로 "
"나옵니다 — PG는 병렬 해시 조인을, MySQL은 행마다 PK를 조회하는 네스티드 루프를 택했고 이 쿼리를 "
"병렬화하지 못합니다. 오해를 막자면 MySQL도 해시 조인 자체는 됩니다. 여기선 인덱스가 있어 네스티드 루프를 "
"고른 것뿐입니다.",
# 6 ③ 분석
"[약 40초] 집계·윈도우 함수 같은 분석 쿼리 넷입니다. 로그 스케일로 봐야 할 만큼 격차가 큽니다. 가장 큰 "
"테이블, 1300만 행을 훑는 Q4는 PG 0.9초 대 MySQL 60초, 69배입니다. 전부 PG는 병렬 워커 4개가 붙고 "
"MySQL은 단일 스레드로 돕니다. 스케일이 커질수록 격차가 더 벌어졌습니다.",
# 7 할루시 적발 (핵심)
"[약 60초 — 핵심 슬라이드] 여기가 이 프로젝트에서 제일 중요합니다. 동시 쓰기를 처음 쟀을 때 PG가 1.44배 "
"빨랐고 'PG가 쓰기도 빠르다'고 결론 내릴 뻔했습니다. 그런데 의심이 들어 코드를 봤더니, 이 테스트만 파이썬 "
"드라이버를 쓰는데 PG는 C 확장이고 MySQL은 순수 파이썬이었습니다. 차이의 상당 부분이 엔진이 아니라 "
"드라이버였던 거죠. 그래서 MySQL도 C 드라이버로 바꿔 다시 쟀고 격차가 1.44배에서 1.22배로 줄었습니다. "
"그럴듯한 설명을 적지 않고, 오염된 수치는 버리고 다시 측정했다 — 이 과정 자체를 기록으로 남겼습니다. "
"이게 이 검증의 신뢰도를 보여주는 부분이라고 생각합니다.",
# 8 ④ MVCC
"[약 40초] 공정화한 뒤의 결과입니다. 쓰기 격차는 1.22배로 modest하고, 무엇보다 'MVCC라서 빠르다'는 "
"인과는 틀렸습니다. 둘 다 MVCC고 읽기-쓰기 무락도 같으니까요. 오히려 PG는 그 대가로 hot row에 dead "
"tuple이 3만 4천 건 쌓여 VACUUM이 필요했습니다. 통념의 인과는 거짓이고, PG만의 구조적 비용이 따로 "
"있다는 게 진짜 발견입니다.",
# 9 ⑤ 정합성 (결정타)
"[약 50초 — 결정타] 이게 제 결정의 진짜 근거였습니다. 동일한 격리수준에서 naive하게 재고를 차감하는 "
"코드를 동시에 돌렸더니, MySQL은 과다판매 즉 lost update가 257건 났습니다. 조용히 덮어쓴 거죠. PG는 "
"0건입니다 — 충돌을 직렬화 오류로 거부해 앱이 재시도하게 만들거든요. 또 MySQL은 DDL을 롤백할 수 없는데 "
"PG는 됩니다. 이건 성능이 아니라 정확성 문제라 드라이버와도 무관하고, ERP에서 과다판매와 마이그레이션 "
"안전성은 양보할 수 없어 결정적이었습니다.",
# 10 종합
"[약 30초] 종합하면 조인과 분석은 PG가 압도적이고, 단순 작업과 동시 쓰기는 modest해서 맥락에 따라 "
"다릅니다. 정합성은 배율이 아니라 정확성으로 결정됐습니다. 이 그래프는 로그 스케일이라 1.2배부터 69배까지 "
"한 화면에 보이게 한 겁니다.",
# 11 결론
"[약 40초] 결론입니다. 직관으로 고른 PostgreSQL이, 우리 요구인 복잡 쿼리·분석·정합성에 한해서는 데이터로 "
"뒷받침되는 합리적 선택이었습니다. 단 단순 키-값 트래픽 위주였다면 결론이 달라질 수 있습니다. 그래서 "
"'PG가 무조건 낫다'가 아니라 '우리 맥락에선 맞다'가 정확한 결론입니다. 측정 과정과 한계, 용어 검증까지 "
"전부 문서로 남겨뒀습니다. 감사합니다.",
]

# 예상 면접 질문 (PDF 섹션 7) — 카테고리별 (질문, 답) 리스트
INTERVIEW = [
("A. 프로젝트 · 의사결정", [
 ("이 프로젝트를 왜 했나요?",
  "신규 대규모 시스템 DBMS로 PostgreSQL을 골랐는데 근거가 '복잡 쿼리·정합성엔 PG가 낫다더라' 수준의 통념이었습니다. "
  "한번 정하면 되돌리기 어려우니 통념 5가지를 동일 환경에서 직접 측정해 참/거짓/조건부로 검증했습니다."),
 ("결론을 한 문장으로?",
  "우리 시스템 요구(복잡 쿼리·분석·정합성)에 한해서는 PostgreSQL이 데이터로 뒷받침되는 합리적 선택이었다. "
  "단 단순 키-값 트래픽 위주였다면 결론이 달랐을 수 있다 — 즉 맥락 의존입니다."),
 ("'PostgreSQL이 다 이긴다'고 결론 냈나요?",
  "아니요. 그런 결론을 레드플래그로 봤습니다. 단순 OLTP 꼬리지연은 MySQL이 더 안정적이었고 동시 쓰기 우위는 "
  "1.22배로 modest했습니다. 트레이드오프를 보여주는 게 신뢰받는 결론이라 생각합니다."),
 ("MySQL을 일부러 불리하게 설정한 거 아닌가요?",
  "반대로 맞추려 했습니다. CPU 4, 주 버퍼 6GB, 내구성 최고 안전 모드, 병렬 워커도 양쪽 4. MySQL이 ②③에서 "
  "병렬을 못 쓴 건 설정이 아니라 일반 JOIN/GROUP BY를 병렬화 못 하는 아키텍처 한계입니다."),
]),
("B. MVCC", [
 ("MVCC가 뭔가요? PostgreSQL만 쓰나요?",
  "다중 버전 동시성 제어로, 행의 여러 버전을 둬 읽기가 쓰기를 막지 않게 합니다. InnoDB도 씁니다 — 'PG만 MVCC'는 "
  "오해입니다. 그래서 'PG는 MVCC라 쓰기가 빠르다'는 통념은 인과가 틀렸습니다."),
 ("둘의 MVCC 차이는?",
  "구버전을 어디 두냐가 다릅니다. PG는 테이블(heap)에 두고 VACUUM으로 청소(안 치우면 dead tuple bloat), InnoDB는 "
  "undo log에 두고 purge 스레드가 청소합니다. 실제로 PG hot row에 dead tuple 3.4만 건을 관측했습니다."),
 ("VACUUM이 뭐고 왜 필요한가요?",
  "PG에서 더 이상 안 보이는 구 버전(dead tuple)을 회수해 공간을 재사용하게 하는 작업입니다. UPDATE/DELETE가 많으면 "
  "bloat이 생기므로 autovacuum이 주기적으로 정리합니다."),
 ("일반 SELECT는 정말 락을 안 거나요?",
  "네, 두 엔진 다 일반 SELECT는 스냅샷을 읽어 잠금이 없습니다. 단 SELECT ... FOR UPDATE 같은 명시적 잠금 읽기는 "
  "다르고, 이 차이가 ⑤의 lost update 결과를 가릅니다."),
]),
("C. 실행계획 · 조인", [
 ("JOIN이 왜 PostgreSQL이 4.7배 빨랐나요?",
  "실행계획이 달랐습니다. PG는 병렬 Hash Join(워커 4)을, MySQL은 행마다 PK를 조회하는 Nested Loop를 골라 552만 번 "
  "반복했습니다. 단건 조회는 0.0017ms지만 552만 번이면 총합이 폭증합니다."),
 ("Nested Loop / Hash Join / Merge Join 차이는?",
  "NL은 바깥 행마다 안쪽 조회(바깥이 작거나 인덱스 선택적일 때 유리, 크면 느림). Hash Join은 작은 쪽으로 해시테이블 "
  "만들고 큰 쪽 탐침(큰 무인덱스 등가조인에 유리, work_mem 필요). Merge Join은 양쪽 정렬 후 병합."),
 ("MySQL은 Hash Join을 못 하나요?",
  "합니다(8.0.18+). 인덱스를 못 쓰는 등가조인에 주로 적용되고, 우리 쿼리는 PK 인덱스가 있어 옵티마이저가 NL을 "
  "택했습니다. 'MySQL은 해시조인 불가'는 틀린 말이라 선을 그었습니다."),
 ("EXPLAIN ANALYZE에서 loops가 왜 중요한가요?",
  "그 노드가 몇 번 실행됐는지입니다. NL 안쪽은 바깥 행마다 돌아 loops가 수백만이 될 수 있고 '단건은 빠른데 전체는 "
  "느린' 원인을 바로 보여줍니다. 제 측정에선 loops=5.52e+6이 85초의 범인이었습니다."),
 ("cost와 actual time 차이는?",
  "cost는 플래너의 추정 비용(단위 임의, 계획 비교용), actual time은 실제 실행 시간(ms)입니다. EXPLAIN(추정)과 "
  "EXPLAIN ANALYZE(실측)의 차이이기도 합니다."),
]),
("D. 병렬 쿼리", [
 ("대규모 분석에서 최대 69배가 난 이유는?",
  "PG는 무거운 스캔·집계를 워커 4개로 나눠 처리(Gather가 모음)하고 MySQL은 일반 쿼리에 병렬 기능이 없어 한 코어만 "
  "씁니다. 4코어 vs 1코어라 큰 테이블(1300만 행 Q4)일수록 격차가 커졌습니다(medium 53배→large 69배)."),
 ("MySQL은 병렬 처리를 전혀 못 하나요?",
  "일반 쿼리는 못 합니다. innodb_parallel_read_threads가 있지만 COUNT(*)·CHECK TABLE 같은 제한적 스캔에만 "
  "적용되고 JOIN/GROUP BY엔 안 됩니다."),
]),
("E. 격리수준 · 정합성", [
 ("격리수준 4가지와 각각 막는 이상현상은?",
  "READ UNCOMMITTED(안 막음)→READ COMMITTED(dirty read 차단)→REPEATABLE READ(non-repeatable read까지)→"
  "SERIALIZABLE(phantom까지). 이상현상은 dirty read, non-repeatable read, phantom, 그리고 실무 핵심인 lost update."),
 ("같은 RR인데 왜 MySQL은 lost update가 나고 PG는 안 났나요?",
  "구현이 다릅니다. 같은 행을 '읽고-계산-쓰는' naive 코드에서 PG RR은 쓰기 충돌을 감지해 직렬화 오류로 거부"
  "(first-updater-wins)→앱 재시도로 0건. MySQL RR은 스냅샷 읽기+비차단이라 통과→257건. 동일 격리수준입니다."),
 ("PG의 REPEATABLE READ가 표준 RR과 다른가요?",
  "네. PG의 RR은 사실 snapshot isolation이라 표준보다 강해 phantom도 막습니다. 단 write skew는 못 막고 그건 "
  "SERIALIZABLE(SSI)이 막습니다."),
 ("lost update를 코드로 막으려면?",
  "SELECT ... FOR UPDATE로 잠그거나, 원자적 UPDATE(SET quantity = quantity - 1 WHERE quantity >= 1)를 쓰거나, "
  "직렬화 오류 시 재시도를 둡니다. 핵심은 '읽고 따로 쓰는' 패턴이 위험하다는 점입니다."),
 ("트랜잭셔널 DDL이 뭐고 왜 중요한가요?",
  "DDL을 트랜잭션으로 묶어 ROLLBACK할 수 있는지입니다. PG는 되어 마이그레이션 실패 시 원상복구되고, MySQL은 DDL이 "
  "암묵 커밋이라 ROLLBACK해도 남습니다(부분 적용 위험). ERP 마이그레이션 안전성에서 PG가 유리한 이유입니다."),
 ("왜 ⑤(정합성)가 결정타였나요?",
  "①②③④는 성능이라 환경/튜닝에 따라 달라질 수 있지만 ⑤는 결정론적 동작이라 드라이버·환경과 무관합니다. ERP에서 "
  "과다판매와 마이그레이션 안전성은 양보할 수 없어 성능보다 이게 결정적이었습니다."),
]),
("F. 인덱스", [
 ("InnoDB와 PostgreSQL의 인덱스 구조 차이는?",
  "InnoDB는 PK가 클러스터드 인덱스라 테이블이 PK 순으로 물리 정렬되고 보조 인덱스는 PK를 포인터로 저장합니다. "
  "PG는 heap(정렬 안 됨) + 별도 인덱스가 행의 물리 위치(TID)를 가리킵니다."),
 ("'인덱스 패리티'는 무슨 뜻인가요?",
  "InnoDB는 FK 컬럼에 인덱스를 자동 생성하지만 PG는 안 합니다. 그대로면 PG가 불리하므로 PG에 동일한 FK 인덱스를 "
  "수동으로 만들어 조건을 맞췄습니다."),
]),
("G. 내구성 · 캐시", [
 ("synchronous_commit과 innodb_flush_log_at_trx_commit은 같은가요?",
  "기능적으로 동등합니다. 둘 다 '매 커밋마다 로그를 fsync한 뒤 성공 응답'=크래시에도 커밋 보존(ACID Durability). "
  "구현은 WAL vs redo log로 다르나 보장은 같고 양쪽 다 최고 안전 모드로 맞췄습니다."),
 ("버퍼를 둘 다 6GB 줬는데 완전히 공정한가요?",
  "완벽하진 않습니다. InnoDB는 O_DIRECT로 OS 캐시를 우회해 6GB가 캐시 전부지만 PG는 OS 페이지 캐시를 추가로 써서"
  "(double buffering) 여유가 더 있습니다. 단 데이터가 6GB에 들어가 디스크 read 0(warm cache)이라 영향은 작았습니다."),
 ("WAL이 뭔가요?",
  "Write-Ahead Logging. 변경을 데이터 파일보다 로그에 먼저 기록합니다. 커밋 시 이 로그만 fsync하면 되어 빠르고, "
  "크래시 후엔 로그를 재생(replay)해 복구합니다. InnoDB의 redo log가 대응됩니다."),
]),
("H. 방법론 · 벤치마크 함정", [
 ("측정하면서 발견한 문제가 있었나요? (버그 잡은 경험)",
  "네, 가장 중요한 발견입니다. 동시 쓰기에서 PG가 1.44배 빨라 'PG가 쓰기도 빠르다'고 결론 낼 뻔했는데, 코드를 보니 "
  "그 테스트만 Python 드라이버를 썼고 PG는 C 확장, MySQL은 순수 Python 모드라 비대칭이었습니다. 차이의 상당 부분이 "
  "엔진이 아니라 드라이버였죠. MySQL도 얇은 C 드라이버(mysqlclient)로 바꿔 재측정하니 1.22배로 줄었고, 오염된 수치는 "
  "버리고 다시 쟀습니다."),
 ("거기서 배운 건?",
  "'벤치마크는 엔진을 재야지 클라이언트를 재면 안 된다'는 것, 그리고 그럴듯한 인과를 지어내지 말고 로그로 검증해야 "
  "한다는 것입니다. 그래서 적발 과정을 문서(VALIDITY.md)로 남겼습니다."),
 ("측정값을 어떻게 신뢰할 수 있죠?",
  "①은 양쪽 네이티브 C 드라이버(sysbench), ②③은 EXPLAIN ANALYZE 서버측(드라이버 배제), ⑤는 결정론적 동작이라 "
  "드라이버 무관입니다. ④만 Python 하니스라 드라이버를 C로 통일해 공정화했고 신뢰 등급을 문서에 분류했습니다."),
 ("warm cache 측정이면 디스크가 느린 환경은 다르지 않나요?",
  "맞습니다, 가장 큰 한계입니다. 데이터가 버퍼에 다 들어간 CPU 바운드 상태라 디스크 I/O가 0이었습니다. I/O 바운드면 "
  "절대 배율은 달라질 수 있으나, 'MySQL이 일반 쿼리를 병렬화 못 한다' 같은 구조적 사실은 캐시와 무관하게 유지됩니다."),
]),
("I. 커브볼 (심화/압박)", [
 ("결국 MySQL은 쓰면 안 되나요?",
  "그렇게 말하면 안 됩니다. 단순 포인트 조회/삽입, 단순 키-값 트래픽, 또는 MySQL 운영 경험이 풍부한 팀이라면 MySQL이 "
  "합리적일 수 있습니다. 이번 결론은 '우리 워크로드에 한해'입니다."),
 ("NoSQL이나 다른 DB는 고려 안 했나요?",
  "이번 검증 범위는 MySQL vs PostgreSQL이었습니다. ERP의 강한 정합성·복잡 조인 요구가 관계형에 적합하다고 판단해 둘로 "
  "좁혔고 그 안에서 근거를 확보했습니다."),
 ("PostgreSQL의 단점(bloat)은 운영에서 어떻게 관리하죠?",
  "autovacuum 튜닝, hot 테이블 모니터링(n_dead_tup), 필요시 fillfactor 조정으로 HOT update 유도, 주기적 VACUUM/"
  "REINDEX를 둡니다. 이번에 dead tuple이 쌓이는 걸 직접 봐서 운영 시 이 지표를 보겠다는 계획이 생겼습니다."),
 ("측정을 더 했다면 무엇을 보완하겠습니까?",
  "① I/O 바운드(버퍼보다 큰 데이터) 시나리오, ② hot key skew, ③ 커넥션 풀·네트워크 포함 앱 레벨 측정, "
  "④ 장시간 실행 시 PG bloat과 MySQL undo 증가 추이 — 이 넷을 보완하고 싶습니다."),
]),
]


def _bars(ax, labels, mysql_vals, pg_vals, ylabel, title, log=False, fmt="{:,.0f}"):
    x = np.arange(len(labels)); w = 0.38
    b1 = ax.bar(x - w/2, mysql_vals, w, label="MySQL 8.4", color=MY)
    b2 = ax.bar(x + w/2, pg_vals,    w, label="PostgreSQL 16", color=PG)
    ax.set_xticks(x); ax.set_xticklabels(labels, fontsize=10)
    ax.set_ylabel(ylabel); ax.set_title(title, fontsize=14, fontweight="bold", pad=12)
    if log: ax.set_yscale("log")
    ax.legend(frameon=False, fontsize=10)
    ax.spines[["top", "right"]].set_visible(False)
    for bars in (b1, b2):
        for b in bars:
            h = b.get_height()
            ax.annotate(fmt.format(h), (b.get_x()+b.get_width()/2, h),
                        ha="center", va="bottom", fontsize=8.5,
                        xytext=(0, 2), textcoords="offset points")
    return ax


def chart1_sysbench():
    fig, ax = plt.subplots(figsize=(9, 5.2))
    _bars(ax, sb_labels, sb_mysql, sb_pg, "처리량 (높을수록 좋음)",
          "① 단순 OLTP (sysbench, 양쪽 네이티브 C 드라이버 = 공정)")
    ax.text(0.5, -0.22, "통념 '단순작업=MySQL'은 거짓 · 단 꼬리지연 max는 MySQL이 안정적(insert 44ms vs PG 268ms)",
            transform=ax.transAxes, ha="center", fontsize=9, color=GREY)
    fig.tight_layout(); fig.savefig(f"{CH}/c1_sysbench.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def chart2_join():
    fig, ax = plt.subplots(figsize=(9, 5.2))
    labels = ["medium\n(주문 200만)", "large\n(주문 607만)"]
    mysql_vals = [join_med["MySQL"], join_lrg["MySQL"]]
    pg_vals    = [join_med["PG"], join_lrg["PG"]]
    _bars(ax, labels, mysql_vals, pg_vals, "실행시간 (초, 낮을수록 좋음)",
          "② 7테이블 대규모 JOIN — 실행시간", fmt="{:,.1f}s")
    ax.text(0, max(mysql_vals)*0.55, "4.0×", ha="center", fontsize=13, fontweight="bold", color=PG)
    ax.text(1, max(mysql_vals)*0.92, "4.7×", ha="center", fontsize=13, fontweight="bold", color=PG)
    ax.text(0.5, -0.18, "PG=Parallel Hash Join(4워커) vs MySQL=행당 PK조회 Nested Loop · scale↑일수록 격차↑",
            transform=ax.transAxes, ha="center", fontsize=9, color=GREY)
    fig.tight_layout(); fig.savefig(f"{CH}/c2_join.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def chart3_analysis():
    fig, ax = plt.subplots(figsize=(9, 5.2))
    _bars(ax, an_labels, an_mysql, an_pg, "실행시간 (초, log, 낮을수록 좋음)",
          "③ 대규모 분석 쿼리 (large) — PG 병렬 vs MySQL 단일스레드", log=True, fmt="{:,.1f}s")
    for i, m in enumerate(an_mult):
        ax.text(i, max(an_mysql[i], an_pg[i])*1.4, f"{m:.0f}×",
                ha="center", fontsize=11, fontweight="bold", color=PG)
    ax.text(0.5, -0.20, "PG는 모든 쿼리에 병렬워커4 · MySQL은 단일스레드 · 최대 테이블(13M) Q4에서 69× 격차",
            transform=ax.transAxes, ha="center", fontsize=9, color=GREY)
    fig.tight_layout(); fig.savefig(f"{CH}/c3_analysis.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def chart4_mvcc():
    fig, ax = plt.subplots(figsize=(9, 5.2))
    labels = list(mvcc.keys())
    mysql_vals = [mvcc[k]["MySQL"] for k in labels]
    pg_vals    = [mvcc[k]["PG"] for k in labels]
    _bars(ax, labels, mysql_vals, pg_vals, "쓰기 commits/sec",
          "④ MVCC 동시쓰기 — 드라이버 공정화로 '과장' 적발", fmt="{:,.0f}")
    ax.text(0, max(pg_vals)*1.04, "격차 1.44×", ha="center", fontsize=11, fontweight="bold", color=GREY)
    ax.text(1, max(pg_vals)*1.04, "격차 1.22×", ha="center", fontsize=11, fontweight="bold", color=PG)
    ax.text(0.5, -0.20, "오염(C vs 순수Python) 제거하니 격차 축소 → 통념 인과('MVCC라 빠르다')는 거짓 · PG는 dead tuple 34K bloat 부담",
            transform=ax.transAxes, ha="center", fontsize=8.5, color=GREY)
    fig.tight_layout(); fig.savefig(f"{CH}/c4_mvcc.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def chart5_integrity():
    fig, ax = plt.subplots(figsize=(9, 5.2))
    names = ["MySQL 8.4\n(RR)", "PostgreSQL 16\n(RR)"]
    vals = [lost["MySQL"], lost["PG"]]
    bars = ax.bar(names, vals, color=[MY, PG], width=0.5)
    ax.set_ylabel("Lost Update 건수 (낮을수록 안전)")
    ax.set_title("⑤ 동시 재고차감 — 과다판매(lost update) 발생 수", fontsize=14, fontweight="bold", pad=12)
    ax.spines[["top", "right"]].set_visible(False)
    for b, v in zip(bars, vals):
        ax.annotate(f"{v}건", (b.get_x()+b.get_width()/2, v), ha="center", va="bottom",
                    fontsize=13, fontweight="bold", xytext=(0, 3), textcoords="offset points")
    ax.text(1, 12, "0건\n(직렬화 오류로 거부\n→ 재시도 유도)", ha="center", fontsize=9, color=PG)
    ax.text(0, 130, "264→257건\n과다판매\n(조용히 덮어씀)", ha="center", fontsize=9, color=MY)
    ax.text(0.5, -0.16, "동일 REPEATABLE READ · 결정론적 동작이라 드라이버 무관 · ERP 선택의 결정타",
            transform=ax.transAxes, ha="center", fontsize=9, color=GREY)
    fig.tight_layout(); fig.savefig(f"{CH}/c5_integrity.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def chart_summary():
    fig, ax = plt.subplots(figsize=(9, 5.2))
    y = np.arange(len(summ_labels))
    bars = ax.barh(y, summ_mult, color=PG, height=0.55)
    ax.set_yticks(y); ax.set_yticklabels(summ_labels, fontsize=11)
    ax.set_xscale("log")
    ax.set_xlabel("PostgreSQL이 MySQL보다 몇 배 (log)")
    ax.set_title("종합 — PostgreSQL 우위 배율 (OCI large)", fontsize=14, fontweight="bold", pad=12)
    ax.axvline(1, color=GREY, linewidth=1, linestyle="--")
    ax.spines[["top", "right"]].set_visible(False)
    for b, v in zip(bars, summ_mult):
        ax.annotate(f"{v:g}×", (v, b.get_y()+b.get_height()/2), va="center", ha="left",
                    fontsize=11, fontweight="bold", xytext=(4, 0), textcoords="offset points")
    ax.text(0.5, -0.16, "②③(조인·분석)은 압도적 · ①④는 modest(맥락 의존) · ⑤정합성은 배율 아닌 '정확성'이 결정타",
            transform=ax.transAxes, ha="center", fontsize=9, color=GREY)
    fig.tight_layout(); fig.savefig(f"{CH}/c0_summary.png", dpi=160, bbox_inches="tight"); plt.close(fig)


def build_charts():
    chart_summary(); chart1_sysbench(); chart2_join()
    chart3_analysis(); chart4_mvcc(); chart5_integrity()
    print("charts done ->", CH)


# ============================================================
# 발표용 PPTX
# ============================================================
def build_pptx():
    from pptx import Presentation
    from pptx.util import Inches, Pt
    from pptx.dml.color import RGBColor
    from pptx.enum.text import PP_ALIGN

    NAVY = RGBColor(0x22, 0x33, 0x55)
    PGc  = RGBColor(0x33, 0x67, 0x91)
    MYc  = RGBColor(0xE9, 0x78, 0x17)
    GR   = RGBColor(0x66, 0x66, 0x66)
    W, H = Inches(13.333), Inches(7.5)

    prs = Presentation(); prs.slide_width = W; prs.slide_height = H
    blank = prs.slide_layouts[6]

    def tb(slide, l, t, w, h):
        box = slide.shapes.add_textbox(l, t, w, h); box.text_frame.word_wrap = True
        return box.text_frame

    def setp(p, text, size, color=NAVY, bold=False, align=PP_ALIGN.LEFT):
        p.alignment = align
        r = p.add_run(); r.text = text
        r.font.size = Pt(size); r.font.bold = bold
        r.font.color.rgb = color; r.font.name = "Malgun Gothic"

    def bar(slide, color=NAVY):
        from pptx.util import Inches as I
        shp = slide.shapes.add_shape(1, 0, 0, W, I(0.12))
        shp.fill.solid(); shp.fill.fore_color.rgb = color; shp.line.fill.background()

    def title_slide():
        s = prs.slides.add_slide(blank); bar(s, PGc)
        tf = tb(s, Inches(0.8), Inches(2.2), Inches(11.7), Inches(2.0))
        setp(tf.paragraphs[0], "PostgreSQL vs MySQL", 44, NAVY, True)
        p = tf.add_paragraph(); setp(p, "신규 대규모 시스템 DBMS 선택 — 5가지 통념의 데이터 검증", 22, GR)
        p = tf.add_paragraph(); setp(p, "OCI 4vCPU/24GB · 동일 리소스 공정 비교 · scale=large(주문 607만)", 15, GR)
        ft = tb(s, Inches(0.8), Inches(6.4), Inches(11.7), Inches(0.6))
        setp(ft.paragraphs[0], "PostgreSQL 16  vs  MySQL 8.4 LTS    |    2026-06", 13, PGc, True)

    def chart_slide(title, verdict, vcolor, img):
        s = prs.slides.add_slide(blank); bar(s, PGc)
        tf = tb(s, Inches(0.5), Inches(0.28), Inches(12.3), Inches(0.7))
        setp(tf.paragraphs[0], title, 26, NAVY, True)
        vf = tb(s, Inches(0.5), Inches(1.02), Inches(12.3), Inches(0.5))
        setp(vf.paragraphs[0], verdict, 15, vcolor, True)
        s.shapes.add_picture(os.path.join(CH, img), Inches(1.85), Inches(1.65), height=Inches(5.4))

    def bullet_slide(title, bullets):
        s = prs.slides.add_slide(blank); bar(s, PGc)
        tf = tb(s, Inches(0.5), Inches(0.3), Inches(12.3), Inches(0.8))
        setp(tf.paragraphs[0], title, 26, NAVY, True)
        bf = tb(s, Inches(0.8), Inches(1.5), Inches(11.7), Inches(5.5))
        for i, (txt, color, sz, bold) in enumerate(bullets):
            p = bf.paragraphs[0] if i == 0 else bf.add_paragraph()
            setp(p, txt, sz, color, bold); p.space_after = Pt(10)

    title_slide()

    bullet_slide("검증할 5가지 통념", [
        ("① 간단한 작업은 MySQL이 빠르다        → 가설: 부분 참?", NAVY, 20, False),
        ("② 대규모 JOIN은 PostgreSQL이 빠르다   → 가설: 참", NAVY, 20, False),
        ("③ 대규모 분석은 PostgreSQL 우위        → 가설: 참", NAVY, 20, False),
        ("④ PG는 MVCC라 동시 쓰기가 좋다        → 가설: 부분 거짓?", MYc, 20, True),
        ("⑤ ERP엔 PG의 정합성·트랜잭션이 유리   → 가설: 참 (결정의 핵심)", NAVY, 20, False),
        ("", GR, 8, False),
        ("⚠ 'PostgreSQL이 다 이긴다'는 결론은 레드플래그 — 트레이드오프를 찾는다", GR, 16, True),
    ])

    bullet_slide("방법론 — '순수 성능' 공정 비교", [
        ("동일 리소스: CPU 4 · 주버퍼 6GB · full fsync(둘 다 안전모드) · 병렬워커 둘 다 4", NAVY, 18, True),
        ("동일 데이터: 같은 CSV를 양 엔진에 COPY/LOAD · 동일 인덱스(FK 패리티)", NAVY, 18, False),
        ("①=sysbench(네이티브 C) · ②③=EXPLAIN ANALYZE 서버측 · ④⑤=Python 하니스", NAVY, 18, False),
        ("", GR, 8, False),
        ("MySQL을 불리하게 만든 설정 없음 — 병렬워커는 둘 다 4지만 메커니즘이 다름:", GR, 16, True),
        ("   PG=일반쿼리 병렬 / MySQL=제한적 스캔만 → 일반 JOIN·GROUP BY는 단일스레드(아키텍처 한계)", GR, 15, False),
        ("🔬 측정 도중 '드라이버 비대칭' 오염을 적발 → 양쪽 C로 공정화 (다음 슬라이드)", PGc, 16, True),
    ])

    chart_slide("① 단순 OLTP (sysbench)", "❌ 통념 거짓(조건부) — 처리량은 PG 우위, 단 꼬리지연은 MySQL 안정적",
                MYc, "c1_sysbench.png")
    chart_slide("② 대규모 JOIN", "✅ 참 — PG 4.7× (Parallel Hash Join vs 행당 PK조회 Nested Loop)",
                PGc, "c2_join.png")
    chart_slide("③ 대규모 분석", "✅ 참 — PG 7~69× (병렬워커 vs 단일스레드) · scale↑일수록 격차↑",
                PGc, "c3_analysis.png")

    bullet_slide("🔬 할루시네이션 적발 — claim④ 공정화 스토리", [
        ("처음 측정: PG 1,210 vs MySQL 839 commits/sec (1.44×) → 'PG가 쓰기도 빠르다' 결론 직전", MYc, 18, True),
        ("의심 → 코드 검증: claim④는 Python 하니스인데 드라이버가 비대칭이었다", NAVY, 17, False),
        ("   · PG=psycopg2 (C 확장)   vs   MySQL=mysql-connector (순수 Python)", GR, 16, False),
        ("→ 처리량 차이의 상당부분이 '엔진'이 아니라 '드라이버' 였음", MYc, 17, True),
        ("조치: MySQL도 네이티브 C(mysqlclient)로 교체 → 양쪽 C, 공정 측정", PGc, 17, True),
        ("결과: 격차 1.44× → 1.22× 로 축소 (가설 입증)", PGc, 18, True),
        ("", GR, 6, False),
        ("교훈: 그럴듯한 인과('MVCC라 빠르다')를 적지 않고, 오염된 수치는 버리고 재측정", NAVY, 16, True),
    ])

    chart_slide("④ MVCC 동시 쓰기 (공정화 후)", "⚠️ 통념 인과 틀림 — 둘 다 MVCC · 공정 측정 1.22× · PG는 dead tuple bloat",
                MYc, "c4_mvcc.png")
    chart_slide("⑤ 정합성 — 동시 재고차감", "✅ 참 (결정타) — MySQL 과다판매 257건 / PG 0건",
                PGc, "c5_integrity.png")

    chart_slide("종합 — PostgreSQL 우위 배율", "②③ 압도적 · ①④ modest(맥락 의존) · ⑤는 배율 아닌 '정확성'이 결정",
                PGc, "c0_summary.png")

    bullet_slide("결론", [
        ("②③(복잡 조인·분석)은 PG가 분명히 빠르다 — 병렬 실행계획", PGc, 19, True),
        ("①(단순 OLTP)도 처리량은 PG 우위였지만 단정 금물 — 꼬리지연은 MySQL승", NAVY, 18, False),
        ("④('MVCC라 빠르다')는 인과 자체가 틀림 — 공정화하니 격차 modest", NAVY, 18, False),
        ("결정적 근거는 ⑤ 정합성 — lost update·DDL 롤백에서 PG가 ERP에 안전", PGc, 19, True),
        ("", GR, 8, False),
        ("→ 직관으로 고른 PostgreSQL이, 우리 요구(복잡쿼리·분석·정합성)엔 데이터로 합리적", NAVY, 19, True),
        ("   (단순 키-값 트래픽 위주였다면 결론이 달랐을 수 있음 → 맥락 의존)", GR, 15, False),
    ])

    # ── 발표자 노트(슬라이드 순서대로) ──
    for slide, note in zip(prs.slides, SPEAKER_NOTES):
        slide.notes_slide.notes_text_frame.text = note

    out = os.path.join(HERE, "MySQL_vs_PostgreSQL_발표.pptx")
    prs.save(out); print("pptx done ->", out)


# ============================================================
# 본인용 PDF
# ============================================================
def build_pdf():
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import cm
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Image,
                                    Table, TableStyle, PageBreak, Preformatted, KeepTogether)
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont

    pdfmetrics.registerFont(TTFont("Malgun", "C:/Windows/Fonts/malgun.ttf"))
    pdfmetrics.registerFont(TTFont("MalgunBd", "C:/Windows/Fonts/malgunbd.ttf"))

    PGc = colors.HexColor("#336791"); MYc = colors.HexColor("#E97817")
    NAVY = colors.HexColor("#223355"); GR = colors.HexColor("#666666")

    ss = getSampleStyleSheet()
    h1 = ParagraphStyle("h1", parent=ss["Title"], fontName="MalgunBd", fontSize=22,
                        textColor=NAVY, spaceAfter=6)
    sub = ParagraphStyle("sub", fontName="Malgun", fontSize=11, textColor=GR, spaceAfter=14)
    h2 = ParagraphStyle("h2", fontName="MalgunBd", fontSize=15, textColor=PGc,
                        spaceBefore=14, spaceAfter=6)
    body = ParagraphStyle("body", fontName="Malgun", fontSize=10.5, textColor=NAVY,
                          leading=16, spaceAfter=6)
    note = ParagraphStyle("note", fontName="Malgun", fontSize=9.5, textColor=GR, leading=14)
    h3 = ParagraphStyle("h3", fontName="MalgunBd", fontSize=11.5, textColor=NAVY,
                        spaceBefore=8, spaceAfter=3)
    code = ParagraphStyle("code", fontName="Courier", fontSize=7.6, leading=10.2,
                          textColor=colors.HexColor("#14304a"),
                          backColor=colors.HexColor("#F2F5F8"), borderPadding=6,
                          borderWidth=0.5, borderColor=colors.HexColor("#D5DEE6"),
                          spaceBefore=3, spaceAfter=9)

    def esc(s):
        return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")

    out = os.path.join(HERE, "MySQL_vs_PostgreSQL_리포트.pdf")
    doc = SimpleDocTemplate(out, pagesize=A4, leftMargin=1.8*cm, rightMargin=1.8*cm,
                            topMargin=1.6*cm, bottomMargin=1.6*cm)
    W = A4[0] - 3.6*cm
    fl = []

    def chart(img, frac=0.80):
        im = Image(os.path.join(CH, img), width=W*frac, height=W*frac*5.2/9.0)
        im.hAlign = "CENTER"; return im

    def sql(text):
        # Preformatted는 리터럴(마크업 미파싱) → 이스케이프하면 &gt; 등이 그대로 보임. 원문 그대로.
        return Preformatted(text.strip("\n"), code)

    fl.append(Paragraph("PostgreSQL vs MySQL — 통념 검증 리포트 (상세)", h1))
    fl.append(Paragraph("신규 대규모 시스템 DBMS 선택의 데이터 근거 · OCI 4vCPU/24GB · "
                        "동일 리소스 공정 비교 · scale=large(주문 607만 / order_items 1,321만) · 측정 2026-06-20 · "
                        "<i>본 문서는 '어떤 데이터로 어떻게 검증했는가'를 남기는 개인 기록용 상세판</i>", sub))

    # ── 0. 방법론 ──────────────────────────────────────
    fl.append(Paragraph("0. 방법론 — '순수 성능' 공정 비교", h2))
    data = [["항목", "PostgreSQL 16", "MySQL 8.4", "대칭?"],
            ["CPU", "4 vCPU", "4 vCPU", "동일"],
            ["주 버퍼", "shared_buffers 6GB", "buffer_pool 6GB", "동일 부여*"],
            ["내구성", "synchronous_commit=on", "flush_log_at_trx_commit=1", "동등**"],
            ["병렬", "per_gather=4 (일반쿼리)", "parallel_read_threads=4 (제한적)", "다름***"],
            ["데이터", "동일 CSV → COPY", "동일 CSV → LOAD DATA", "동일"],
            ["인덱스", "FK 수동 인덱스 부여", "FK 자동 인덱스", "패리티 보정"]]
    t = Table(data, colWidths=[W*0.13, W*0.33, W*0.37, W*0.17])
    t.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Malgun"), ("FONTSIZE", (0,0), (-1,-1), 8.5),
        ("BACKGROUND", (0,0), (-1,0), NAVY), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "MalgunBd"),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#CCCCCC")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F4F6F8")]),
        ("ALIGN", (3,0), (3,-1), "CENTER"), ("VALIGN", (0,0), (-1,-1), "MIDDLE")]))
    fl.append(t)
    fl.append(Spacer(1, 5))
    fl.append(Paragraph("<b>* 주 버퍼</b>: 둘 다 데이터+인덱스 페이지를 담는 DB 캐시이며 각 6GB로 맞췄다. "
        "단 아키텍처가 다르다 — InnoDB는 flush_method=O_DIRECT로 <b>OS 캐시를 우회</b>해 6GB가 캐시 전부이고, "
        "PostgreSQL은 O_DIRECT를 안 써 <b>OS 페이지 캐시를 추가로 활용</b>(이중 버퍼링)하므로 effective_cache_size=12GB로 "
        "플래너에 알려준다. 즉 PG는 설계상 OS 캐시 여유를 더 얻지만, 우리 쿼리는 데이터가 6GB에 들어가 "
        "shared hit(디스크 read 0)이라 영향은 작았다.", note))
    fl.append(Paragraph("<b>** 내구성</b>: 기능 동등. 둘 다 '매 커밋마다 트랜잭션 로그를 fsync한 뒤 성공 응답' = "
        "커밋된 트랜잭션은 크래시에도 보존(ACID Durability). 구현은 WAL vs redo log로 다르나 보장은 같고, "
        "양쪽 모두 최고 안전 모드라 한쪽이 내구성을 희생해 속도를 얻지 않는다.", note))
    fl.append(Paragraph("<b>*** 병렬</b>: 이름이 다른 이유는 기능이 다르기 때문. PG per_gather는 일반 쿼리"
        "(Seq Scan·Hash Join·Aggregate)를 병렬 실행해 우리 JOIN/GROUP BY에 적용되지만, MySQL "
        "parallel_read_threads는 COUNT(*)·CHECK TABLE 등 제한적 스캔만 병렬화하고 <b>일반 JOIN/GROUP BY는 단일스레드</b>다. "
        "양쪽 다 4로 설정했으므로 MySQL을 불리하게 한 게 아니라, MySQL이 구조적으로 못 쓰는 것 — 이것이 ②③ 격차의 근본 원인.", note))
    fl.append(Paragraph("<b>드라이버 공정화</b>: 측정 중 claim④의 비대칭(PG=psycopg2 C / MySQL=mysql-connector 순수 Python)을 "
        "적발해 MySQL도 네이티브 C(mysqlclient)로 교체 후 재측정 → 쓰기 격차 1.44×→1.22×로 축소. 전말은 docs/VALIDITY.md.", note))

    # ── 0b. 데이터 모델 & 스케일 ───────────────────────
    fl.append(Paragraph("0-1. 어떤 데이터로 검증했나 — 도메인 & 스케일", h2))
    fl.append(Paragraph("도메인은 <b>주문-재고-배송 풀필먼트(ERP의 SCM/주문/재고/결제/배송 축약) 14테이블</b>이다. "
        "다중조인·대규모 분석·동시성·정합성을 한 데이터셋으로 자극하기 위해 설계했다. 핵심 테이블:", body))
    fl.append(Paragraph("· 차원: customers, products, categories(자기참조 계층), suppliers, warehouses, carriers<br/>"
        "· 대용량 FACT: <b>orders, order_items, inventory_movements</b> (수백만~수천만 행)<br/>"
        "· 동시성 핫스팟: <b>inventory.quantity</b> (CHECK quantity&gt;=0 — 음수재고/과다판매 검증 대상)<br/>"
        "· 흐름: payments, shipments, shipment_items, returns", note))
    fl.append(Spacer(1, 4))
    sd = [["테이블 / 규모", "small", "medium", "large (측정에 사용)"],
          ["customers", "1,000", "10,000", "50,000"],
          ["products", "500", "2,000", "5,000"],
          ["orders", "200,000", "2,000,000", "6,069,259"],
          ["order_items", "~0.44M", "4,378,382", "13,210,536"],
          ["inventory_movements", "~0.44M", "4,378,382", "13,210,536"],
          ["payments / inventory", "비례", "1.9M / 39,656", "~5.7M / 498,452"]]
    t2 = Table(sd, colWidths=[W*0.30, W*0.18, W*0.22, W*0.30])
    t2.setStyle(TableStyle([
        ("FONTNAME", (0,0), (-1,-1), "Malgun"), ("FONTSIZE", (0,0), (-1,-1), 8.5),
        ("BACKGROUND", (0,0), (-1,0), PGc), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
        ("FONTNAME", (0,0), (-1,0), "MalgunBd"),
        ("GRID", (0,0), (-1,-1), 0.5, colors.HexColor("#CCCCCC")),
        ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F4F6F8")]),
        ("ALIGN", (1,0), (-1,-1), "RIGHT"), ("VALIGN", (0,0), (-1,-1), "MIDDLE")]))
    fl.append(t2)
    fl.append(Spacer(1, 5))
    fl.append(Paragraph("<b>생성 방식</b>(data/generate.py): PK를 생성기가 직접 부여(AUTO_INCREMENT 미사용) → "
        "<b>동일 CSV를 양 엔진에 그대로 적재</b>(PG=COPY, MySQL=LOAD DATA)해 데이터 분포 편향 제거. "
        "분포는 균등 랜덤이다(한계: 실무의 hot product·기간 집중(skew)은 미반영 → skew가 크면 PG bloat이 더 심해질 수 있음).", note))

    # ── 0-2. 개념 다지기 (주니어용 교과서 파트) ─────────
    cell = ParagraphStyle("cell", fontName="Malgun", fontSize=8.2, leading=11, textColor=NAVY)
    cellb = ParagraphStyle("cellb", parent=cell, fontName="MalgunBd")

    def ctable(header, rows, widths):
        td = [[Paragraph(c, cellb) for c in header]] + \
             [[Paragraph(c, cell) for c in r] for r in rows]
        tt = Table(td, colWidths=[W*w for w in widths])
        tt.setStyle(TableStyle([
            ("BACKGROUND", (0,0), (-1,0), NAVY), ("TEXTCOLOR", (0,0), (-1,0), colors.white),
            ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#DDDDDD")),
            ("ROWBACKGROUNDS", (0,1), (-1,-1), [colors.white, colors.HexColor("#F6F8FA")]),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING", (0,0), (-1,-1), 3), ("BOTTOMPADDING", (0,0), (-1,-1), 3)]))
        return tt

    fl.append(PageBreak())
    fl.append(Paragraph("0-2. 먼저 알아야 할 개념 (개념 다지기)", h2))
    fl.append(Paragraph("뒤의 결과를 '왜 그런지'까지 이해하려면 필요한 DB 기초. 각 개념 끝에 "
        "<b>[이 프로젝트와의 연결]</b>로 어느 통념과 닿는지 표시했다.", note))

    fl.append(Paragraph("① MVCC (다중 버전 동시성 제어)", h3))
    fl.append(Paragraph("‘쓰는 동안 읽기가 잠긴다’고 흔히 오해하지만, InnoDB·PostgreSQL <b>둘 다 MVCC</b>라 일반 "
        "SELECT는 잠금을 걸지 않는다. 쓰기는 행의 <b>새 버전</b>을 만들고, 읽는 트랜잭션은 자기 <b>스냅샷</b>에 "
        "‘보이던’ 버전을 본다(스냅샷 시점은 격리수준에 따라 다름 — RR=트랜잭션 시작, RC=문장마다). 그래서 "
        "읽기↔쓰기가 서로를 막지 않는다(둘 다 가진 공통 장점).", body))
    fl.append(Paragraph("<b>핵심 차이 — 구버전을 어디에 두나</b>: PostgreSQL은 <b>테이블(heap) 안</b>에 두고 "
        "나중에 VACUUM이 청소한다(안 치우면 dead tuple이 쌓여 ‘bloat’). InnoDB는 <b>undo log</b>에 따로 두고 "
        "purge 스레드가 청소한다. 그래서 UPDATE가 잦은 hot row에서 PG는 dead tuple이 쌓이는 구조적 비용이 있다.", body))
    fl.append(Paragraph("<b>[이 프로젝트와의 연결]</b> ④ — ‘PG는 MVCC라 쓰기가 빠르다’가 틀린 이유(둘 다 MVCC)이자, "
        "PG에서 dead tuple 3.4만 건이 관측된 이유.", note))

    fl.append(Paragraph("② 실행계획과 EXPLAIN ANALYZE 읽는 법", h3))
    fl.append(Paragraph("실행계획 = DB가 쿼리를 ‘어떤 순서·어떤 알고리즘’으로 처리할지 정한 계획. "
        "EXPLAIN ANALYZE는 실제 실행 후 그 계획에 <b>진짜 걸린 시간</b>을 붙여 보여준다. 읽을 때 보는 필드:", body))
    fl.append(ctable(["필드", "의미"], [
        ["cost=시작..총", "플래너의 추정 비용(단위 임의, 절대값 무의미·비교용)"],
        ["actual time=시작..총", "실제 걸린 시간(ms). 첫 행까지..마지막 행까지"],
        ["rows", "추정 행수 vs 실제 행수 (크게 다르면 통계 부정확 신호)"],
        ["loops", "그 노드가 실행된 횟수. Nested Loop 안쪽은 바깥 행마다 도니 수백만이 됨"],
        ["Buffers: shared hit / read", "캐시에서 읽은 / 디스크에서 읽은 블록 수 (read 0 = warm cache)"],
        ["Workers Planned / Launched", "계획된 / 실제 띄운 병렬 워커 수 (PG)"],
    ], [0.30, 0.70]))
    fl.append(Spacer(1, 4))
    fl.append(Paragraph("실제 출력 발췌 (우리 ② large) — 같은 쿼리, 전혀 다른 계획:", body))
    fl.append(sql(
"""[PostgreSQL]
Gather Merge (actual time=13577..15952 rows=6056299 loops=1)
  Workers Planned: 4   Workers Launched: 4         <- 병렬 워커 4개
  -> Parallel Hash Join (actual time=2432..4283 loops=5)   <- 리더+워커4 = 5
       -> Parallel Seq Scan on order_items (rows=2628521 loops=5)
  Buffers: shared hit=235680                        <- 전부 캐시(read 없음=warm)

[MySQL]
-> Nested loop inner join (actual time=3.85..51765 rows=6.06e+6)
   -> Single-row index lookup on o using PRIMARY
        (actual time=0.0016..0.0017 rows=1 loops=5.52e+6)   <- 552만 번 반복!"""))
    fl.append(Paragraph("→ MySQL은 행 1건 조회는 0.0017ms로 빠르지만 그걸 <b>552만 번</b> 반복(loops=5.52e+6)해 "
        "총합이 폭증한다. PG는 같은 일을 4워커가 나눠 병렬 처리. <b>[연결]</b> ②③의 격차가 ‘왜’ 나는지의 직접 증거.", note))

    fl.append(Paragraph("③ 조인 알고리즘 — 같은 JOIN도 방법이 다르다", h3))
    fl.append(ctable(["알고리즘", "방식", "복잡도 / 언제 유리"], [
        ["Nested Loop", "바깥 행마다 안쪽을 조회(보통 인덱스로)", "O(외×조회). 바깥이 작거나 인덱스가 선택적일 때. 바깥이 수백만이면 느림"],
        ["Hash Join", "작은 쪽으로 해시테이블 만들고 큰 쪽으로 탐침", "O(외+내). 큰 무인덱스 등가조인에 유리. work_mem 메모리 필요"],
        ["Merge Join", "양쪽을 정렬한 뒤 지퍼처럼 병합", "정렬돼 있거나 정렬 비용이 쌀 때 유리"],
    ], [0.18, 0.40, 0.42]))
    fl.append(Spacer(1, 3))
    fl.append(Paragraph("MySQL은 오래 Nested Loop 위주였고 Hash Join은 8.0.18+에서 ‘인덱스를 못 쓰는 등가조인’에만 "
        "쓴다. <b>[연결]</b> ②에서 MySQL은 PK 인덱스가 있어 NL을 골라 552만 번 조회 → 85초, PG는 병렬 Hash Join → 18초.", note))

    fl.append(Paragraph("④ 병렬 쿼리 (Parallel Query)", h3))
    fl.append(Paragraph("PG는 무거운 스캔·조인·집계를 <b>여러 워커 프로세스</b>로 나눠 동시에 처리하고 Gather 노드가 "
        "결과를 모은다(4코어면 최대 4배 효과). MySQL은 일반 SELECT/JOIN/GROUP BY에 이 기능이 없어 <b>한 코어</b>만 쓴다. "
        "<b>[연결]</b> ③에서 4코어 vs 1코어 효과로 데이터가 클수록 격차가 커지는 이유.", body))

    fl.append(Paragraph("⑤ 격리수준과 이상현상 (Isolation & Anomalies)", h3))
    fl.append(Paragraph("동시 트랜잭션이 서로 간섭해 생기는 이상현상: <b>Dirty Read</b>(커밋 안 된 값을 읽음), "
        "<b>Non-repeatable Read</b>(같은 행을 또 읽으니 값이 바뀜), <b>Phantom</b>(같은 조건 검색의 행 수가 바뀜), "
        "<b>Lost Update</b>(둘이 읽고 각자 써서 한쪽 갱신이 사라짐 = 과다판매). 격리수준은 무엇까지 막느냐로 나뉜다:", body))
    fl.append(ctable(["격리수준", "Dirty Read", "Non-repeat.", "Phantom"], [
        ["READ UNCOMMITTED", "발생가능", "발생가능", "발생가능"],
        ["READ COMMITTED", "차단", "발생가능", "발생가능"],
        ["REPEATABLE READ", "차단", "차단", "발생가능*"],
        ["SERIALIZABLE", "차단", "차단", "차단"],
    ], [0.34, 0.22, 0.22, 0.22]))
    fl.append(Spacer(1, 3))
    fl.append(Paragraph("* 표준 기준. 단 구현이 다르다 — <b>PG의 RR은 사실 snapshot isolation</b>이라 표준보다 강해 "
        "phantom도 막지만 write skew는 못 막는다(그건 SERIALIZABLE/SSI). MySQL RR은 next-key lock 방식.", note))
    fl.append(Paragraph("<b>Lost Update</b>는 표준 3종 표엔 없지만 실무 핵심이다. 같은 행을 ‘읽고-계산-쓰는’ naive "
        "코드에서, PG RR은 쓰기 충돌을 감지해 직렬화 오류로 거부(first-updater-wins)하므로 앱이 재시도→0건. "
        "MySQL RR은 스냅샷 읽기+비차단이라 그냥 통과→257건. (SELECT ... FOR UPDATE로 잠그면 MySQL도 막지만, "
        "‘잠그는 걸 깜빡한’ 흔한 코드가 사고를 낸다.) <b>[연결]</b> ⑤ — ERP 선택의 결정타.", body))

    fl.append(Paragraph("⑥ 내구성 · WAL/redo log · fsync", h3))
    fl.append(Paragraph("DB는 변경을 데이터 파일보다 <b>로그에 먼저</b> 쓴다(Write-Ahead Logging; PG=WAL, InnoDB=redo log). "
        "커밋 때 이 로그를 <b>fsync</b>(디스크에 강제 기록)해야 정전·크래시에도 커밋이 살아남는다(ACID의 Durability). "
        "fsync는 느려서 커밋 처리량의 상한이 되며(그래서 둘 다 group commit으로 모아 기록), 우리는 양쪽을 최고 안전 "
        "모드(synchronous_commit=on / flush_log_at_trx_commit=1)로 맞춰 한쪽이 안전을 희생해 빨라지지 않게 했다.", body))

    fl.append(Paragraph("⑦ 버퍼풀 vs OS 캐시 · O_DIRECT", h3))
    fl.append(Paragraph("DB는 디스크 페이지를 자체 캐시(buffer_pool / shared_buffers)에 올려 재사용한다. "
        "PostgreSQL은 추가로 <b>OS 페이지 캐시</b>도 쓰므로 같은 데이터가 두 곳에 캐시될 수 있다(double buffering). "
        "InnoDB는 <b>O_DIRECT</b>로 OS 캐시를 건너뛰어 이중 캐시를 피한다. effective_cache_size는 ‘OS 캐시 포함 "
        "대략 이만큼 캐시돼 있다’고 플래너에 알려주는 <b>힌트(메모리 할당 아님)</b>다. <b>[연결]</b> 방법론의 ‘버퍼 6GB는 "
        "동일 부여지만 PG가 캐시 여유를 더 얻는다’는 각주의 근거.", body))

    fl.append(Paragraph("⑧ 인덱스 — B-tree · 클러스터드 vs heap · FK 인덱스", h3))
    fl.append(Paragraph("B-tree 인덱스는 O(log n)로 행을 찾는다. <b>InnoDB</b>는 PK가 클러스터드 인덱스라 테이블이 "
        "PK 순으로 물리 정렬되고 보조 인덱스는 PK 값을 포인터로 저장한다. <b>PostgreSQL</b>은 heap(정렬 안 됨) + 별도 "
        "인덱스가 행의 물리 위치(TID)를 가리킨다. 중요한 차이: <b>InnoDB는 FK 컬럼에 인덱스를 자동 생성, PG는 안 함</b> → "
        "공정성을 위해 PG에 동일 인덱스를 수동 부여했다(‘인덱스 패리티’). <b>[연결]</b> 방법론 인덱스 행.", body))

    fl.append(Paragraph("⑨ 드라이버 — 벤치마크의 함정", h3))
    fl.append(Paragraph("드라이버 = 앱이 DB와 통신하게 해주는 클라이언트 라이브러리. <b>얇은 C 래퍼</b>(psycopg2→libpq, "
        "mysqlclient→libmysqlclient)는 결과 파싱을 C로 해 빠르다. 처음 ④에 쓴 <b>mysql-connector-python은 순수 Python "
        "모드로 동작</b>해(파싱을 Python으로) 처리량 테스트에서 병목이 됐다 — 즉 ‘느린 건 엔진이 아니라 클라이언트’였다. "
        "(connector는 C 확장 옵션도 있으나 우리 환경에선 순수 Python 경로였다.) 교훈: <b>벤치마크는 엔진을 재야지 "
        "클라이언트를 재면 안 된다</b>. <b>[연결]</b> ④에서 이 함정을 적발해 양쪽을 얇은 C 드라이버로 통일.", body))

    # ── 통념별 상세 ────────────────────────────────────
    fl.append(PageBreak())
    fl.append(Paragraph("1. ① 간단한 작업은 MySQL이 빠르다", h2))
    fl.append(Paragraph("<b>측정 도구/방법</b>: sysbench 표준 OLTP 마이크로벤치. 자체 sbtest 테이블"
        "(10개 × 10만행)을 prepare로 만들어 쓰므로 우리 도메인 스키마와 무관 — '순수 단순경로 처리량'만 본다. "
        "양쪽 모두 <b>네이티브 C 드라이버</b>(pgsql=libpq / mysql=libmysqlclient)라 드라이버 공정.", body))
    fl.append(sql(
"""# sbtest 테이블 대상, 8 스레드 × 30초
sysbench oltp_point_select --tables=10 --table-size=100000 \\
         --threads=8 --time=30 run     # 단건 PK 조회
sysbench oltp_insert       ... run     # 단건 INSERT
sysbench oltp_read_only    ... run     # 읽기 트랜잭션(여러 SELECT)
sysbench oltp_read_write   ... run     # 읽기+쓰기 혼합"""))
    fl.append(chart("c1_sysbench.png"))
    fl.append(Paragraph("<b>판정: 거짓(조건부).</b> 처리량은 large에서도 전 항목 PG 우위(point_select 1.65×, insert 3.9×). "
        "단 anti-claim — 꼬리지연 max는 MySQL이 안정적(insert 44ms vs PG 268ms; PG는 체크포인트/오토배큠 스파이크). "
        "sbtest·warm cache 조건이라 'MySQL이 단순작업에 무조건 느리다'로 일반화는 금물.", body))

    fl.append(PageBreak())
    fl.append(Paragraph("2. ② 대규모 JOIN은 PostgreSQL이 빠르다", h2))
    fl.append(Paragraph("<b>측정 도구/방법</b>: 7테이블 매출 리포트 쿼리를 <b>EXPLAIN ANALYZE로 5회</b> 실행, "
        "서버측 실행시간만 수집(클라이언트 왕복·드라이버 배제). 같은 SQL을 양 엔진에 던지고 조인 전략을 실행계획으로 대조.", body))
    fl.append(sql(
"""SELECT w.region, c.name AS category, cu.grade,
       COUNT(DISTINCT o.id)          AS orders,
       SUM(oi.amount)                AS revenue,
       COUNT(DISTINCT o.customer_id) AS buyers
FROM order_items oi
JOIN orders     o   ON o.id  = oi.order_id
JOIN products   p   ON p.id  = oi.product_id
JOIN categories c   ON c.id  = p.category_id
JOIN customers  cu  ON cu.id = o.customer_id
JOIN warehouses w   ON w.id  = o.warehouse_id
JOIN payments   pay ON pay.order_id = o.id AND pay.status = 'ok'
WHERE o.status IN ('paid','shipped','delivered')
  AND o.ordered_at >= DATE '2024-04-01'
  AND o.ordered_at <  DATE '2024-10-01'
GROUP BY w.region, c.name, cu.grade
ORDER BY revenue DESC
LIMIT 100;"""))
    fl.append(chart("c2_join.png"))
    fl.append(Paragraph("<b>판정: 참.</b> PG ~18.1s vs MySQL ~85.5s = 4.7×(medium 4.0×→확대). 실행계획: "
        "PG=Parallel Hash Join 다단(4워커) / MySQL=행당 PK 조회 Nested Loop(loops 5.5M회). "
        "주의: MySQL도 hash join 자체는 가능(8.0.18+)하나, PK 인덱스가 있어 NL을 택했고 이 쿼리를 병렬화하지 못한다.", body))

    fl.append(PageBreak())
    fl.append(Paragraph("3. ③ 대규모 분석은 PostgreSQL 우위", h2))
    fl.append(Paragraph("<b>측정 도구/방법</b>: 집계·윈도우·범위스캔 4종을 EXPLAIN ANALYZE로 양 엔진 대조. "
        "PG에 Gather/병렬워커가 붙는지 vs MySQL이 단일스레드인지 관찰. (Q1만 날짜함수가 엔진별로 다르고 나머지는 동일 SQL)", body))
    fl.append(sql(
"""Q1 월별 주문매출 (orders 풀스캔 + GROUP BY):
   SELECT date_trunc('month',ordered_at), COUNT(*), SUM(total_amount)
   FROM orders WHERE status <> 'canceled' GROUP BY 1 ORDER BY 1;

Q2 상품별 매출순위 + 누적비중 (order_items 대용량 + 윈도우):
   SELECT product_id, total, RANK() OVER (ORDER BY total DESC),
          ROUND(100.0*total/SUM(total) OVER(), 2)
   FROM (SELECT product_id, SUM(amount) total FROM order_items GROUP BY product_id) s
   ORDER BY total DESC LIMIT 100;

Q3 고객별 매출상위 (GROUP + HAVING):
   SELECT customer_id, COUNT(*), SUM(total_amount) FROM orders
   WHERE status <> 'canceled' GROUP BY customer_id HAVING COUNT(*) > 50
   ORDER BY 3 DESC LIMIT 100;

Q4 분기 출고량 집계 (inventory_movements 13.2M + 범위스캔):
   SELECT product_id, COUNT(*), SUM(qty) FROM inventory_movements
   WHERE movement_type='out' AND moved_at >= '2024-01-01' AND moved_at < '2024-04-01'
   GROUP BY product_id ORDER BY 3 DESC LIMIT 100;"""))
    fl.append(chart("c3_analysis.png"))
    fl.append(Paragraph("<b>판정: 참.</b> 전부 PG 병렬워커(4) vs MySQL 단일스레드. 최대 테이블을 훑는 Q4가 "
        "PG 0.87s vs MySQL 59.6s = 69×. scale↑일수록(medium 53×→large 69×) MySQL 단일스레드 한계가 더 드러난다. "
        "조건: warm cache(shared hit, 디스크 read 0) CPU 바운드 상태 — I/O 바운드면 절대배율은 달라질 수 있으나 병렬 유무는 불변.", body))

    fl.append(PageBreak())
    fl.append(Paragraph("4. ④ PG는 MVCC라 동시 쓰기가 좋다", h2))
    fl.append(Paragraph("<b>측정 도구/방법</b>: Python 동시부하 하니스(주문 폭주 시나리오). WRITER 16개가 "
        "1트랜잭션으로 재고차감+주문+상세를 쓰고, READER 4개가 지역별 매출 집계를 반복. 60초간 commits/sec와 읽기지연 측정. "
        "<b>양쪽 네이티브 C 드라이버</b>(psycopg2 / mysqlclient)로 공정화한 뒤의 수치다.", body))
    fl.append(sql(
"""-- WRITER ×16 (1 트랜잭션):
UPDATE inventory SET quantity = quantity - 1 WHERE id = ? AND quantity >= 1;
INSERT INTO orders      (id, customer_id, warehouse_id, ...) VALUES (...);
INSERT INTO order_items (id, order_id, product_id, qty, ...) VALUES (...);
COMMIT;

-- READER ×4 (운영 대시보드 집계, 반복):
SELECT w.region, COUNT(*), SUM(o.total_amount)
FROM orders o JOIN warehouses w ON w.id = o.warehouse_id
WHERE o.ordered_at >= '2024-06-01' GROUP BY w.region;

-- 측정 후 PG bloat 확인:
SELECT relname, n_live_tup, n_dead_tup FROM pg_stat_user_tables;"""))
    fl.append(chart("c4_mvcc.png"))
    fl.append(Paragraph("<b>판정: 통념 인과 틀림.</b> 둘 다 MVCC, 읽기-쓰기 무락도 동일. 공정화 후 쓰기 격차는 "
        "PG 1.22×(modest) — 이전 1.44×의 상당부분은 엔진이 아닌 드라이버였다. PG는 그 대가로 hot row(inventory)에 "
        "dead tuple 34,169건 bloat을 진다(VACUUM 필요). 한편 쓰기 부하 중 읽기 지연은 PG가 5.5× 유리(집계 읽기가 빨라서, ②③과 일관).", body))

    fl.append(PageBreak())
    fl.append(Paragraph("5. ⑤ ERP엔 PG의 정합성·트랜잭션이 유리", h2))
    fl.append(Paragraph("<b>측정 도구/방법</b>: Python 트랜잭션 제어로 3가지를 양 엔진 대조. 성능이 아니라 "
        "<b>결정론적 동작</b>(되나/안되나)을 보므로 드라이버와 무관하다.", body))
    fl.append(sql(
"""(1) 트랜잭셔널 DDL:  BEGIN; ALTER TABLE products ADD COLUMN tmp INT; ROLLBACK;
    → 롤백 후 컬럼이 남는가?  (PG=사라짐 / MySQL=DDL 암묵커밋이라 잔존)

(2) CHECK 제약:  UPDATE inventory SET quantity = quantity - 999999999 WHERE id = ?;
    → 음수 재고를 거부하는가?  (CHECK quantity >= 0)

(3) 동시 차감 lost update (REPEATABLE READ, 10스레드 × 30회):
    SELECT quantity FROM inventory WHERE id = ?;   -- 읽고
    UPDATE inventory SET quantity = (읽은값 - 1) WHERE id = ?;  -- 리터럴로 씀
    COMMIT;
    → 커밋성공 수보다 실제차감이 적으면 lost update(과다판매)"""))
    fl.append(chart("c5_integrity.png"))
    fl.append(Paragraph("<b>판정: 참 (결정타).</b> 동일 RR에서 MySQL은 lost update 257건(과다판매)을 조용히 허용"
        "(fail-silent: 커밋 300/직렬화실패 0). PG는 충돌을 직렬화 오류로 거부(fail-loud: 커밋 50/실패 250 → 앱이 재시도)해 0건. "
        "또 MySQL은 DDL 롤백 불가 / PG는 가능. ERP의 과다판매·마이그레이션 안전성에서 PG가 유리.", body))

    fl.append(PageBreak())
    fl.append(Paragraph("6. 종합 & 결론", h2))
    fl.append(chart("c0_summary.png"))
    fl.append(Paragraph("②③(복잡 조인·분석)은 PG가 압도적(병렬 실행계획), ①④는 modest(맥락 의존), ⑤ 정합성은 "
        "배율이 아닌 '정확성'이 결정타다. <b>직관으로 고른 PostgreSQL이, 우리 요구(복잡쿼리·분석·정합성)에 한해서는 "
        "데이터로 뒷받침되는 합리적 선택</b>이었다. 단순 키-값 트래픽 위주였다면 결론이 달랐을 수 있다(맥락 의존).", body))
    fl.append(Paragraph("<b>한계(정직)</b>: ① warm cache(디스크 I/O 0) CPU 바운드 — I/O 바운드 환경 미검증. "
        "② 균등 분포(실무 skew 없음). ③ sysbench는 sbtest(도메인 아님). ④ shipment_items 0행이라 배송-품목 조인 경로 미검증. "
        "할루시 적발·검증 전 과정은 저장소의 docs/VALIDITY.md 참조.", note))

    # ── 7. 예상 면접 질문 & 모범답안 ───────────────────
    qst = ParagraphStyle("qst", fontName="MalgunBd", fontSize=10, textColor=PGc,
                         leading=14, spaceBefore=8, spaceAfter=2)
    ast = ParagraphStyle("ast", fontName="Malgun", fontSize=9.3, textColor=NAVY,
                         leading=13.5, spaceAfter=3, leftIndent=11)
    fl.append(PageBreak())
    fl.append(Paragraph("7. 예상 면접 질문 &amp; 모범답안", h2))
    fl.append(Paragraph("이 프로젝트를 포트폴리오로 들고 갔을 때 받기 쉬운 34문항. 답은 "
        "<b>결론 → 근거(수치/원리) → 한계 인정</b> 3단으로. 모르면 '측정 안 했습니다'가 지어낸 답보다 신뢰를 준다.", note))
    for cat, qas in INTERVIEW:
        fl.append(Paragraph(cat, h3))
        for q, a in qas:
            fl.append(Paragraph("Q. " + esc(q), qst))
            fl.append(Paragraph("A. " + esc(a), ast))

    # ── 부록(맨 뒤): 용어 검증 사전 ────────────────────
    fl.append(PageBreak())
    fl.append(Paragraph("부록. 용어 검증 사전", h2))
    fl.append(Paragraph("이 문서에서 쓴 기술 용어가 실제 정식 용어인지 전수 검증한 결과. "
        "<b>[표준]</b>=공식 문서 용어 · <b>[로그]</b>=우리 EXPLAIN/측정 출력에 그 단어가 실제로 등장(최강 검증) · "
        "<b>[서술]</b>=개념은 맞으나 정식명은 아님(정식 표현 병기). 전체는 docs/GLOSSARY.md.", note))

    gloss = [
        ("MVCC · 스토리지", [
            ("MVCC", "[표준]", "다중 버전 동시성 제어. InnoDB·PG 둘 다 사용(‘PG만 MVCC’는 오해)."),
            ("heap / undo log", "[표준]", "구 행 버전 보관 위치 — PG=테이블 heap, InnoDB=undo log."),
            ("dead tuple / bloat", "[로그]", "회수 안 된 구 버전 / 그게 쌓여 커지는 현상. n_dead_tup 로그 등장."),
            ("VACUUM / autovacuum", "[로그]", "dead tuple 회수 명령/자동 프로세스. last_autovacuum 등장."),
            ("in-heap MVCC", "[서술]", "정식명 아님 → ‘구 버전을 heap에 보관’이 정확."),
            ("write amplification", "[서술]", "PG 맥락엔 부정확 → ‘dead tuple bloat’/non-HOT UPDATE로 대체."),
        ]),
        ("실행계획 · 병렬", [
            ("Parallel Hash Join", "[로그]", "병렬 해시 조인. PG가 ②에서 선택, 로그에 등장."),
            ("Nested Loop", "[로그]", "행마다 안쪽 반복 조회. MySQL이 ②에서 선택."),
            ("Gather / Gather Merge", "[로그]", "병렬 워커 결과를 리더가 수집(Merge=정렬 유지)."),
            ("Parallel Seq/Bitmap Scan", "[로그]", "병렬 순차/비트맵 스캔. ③ 쿼리에 등장."),
            ("JIT", "[로그]", "PG의 쿼리식 기계어 컴파일(11+). 로그에 등장."),
            ("parallel_read_threads", "[표준]", "MySQL 병렬 읽기 — COUNT(*)·CHECK 등 제한적, 일반 JOIN 미적용."),
        ]),
        ("동시성 · 격리", [
            ("REPEATABLE READ 등", "[로그]", "SQL 표준 격리수준. claim⑤가 RR로 측정."),
            ("snapshot isolation", "[표준]", "시작 스냅샷을 보는 격리. PG의 RR이 실제로 이것."),
            ("lost update / write skew", "[로그]", "동시 갱신 손실/SI 특유 이상현상. LOST UPDATE 로그 등장."),
            ("serialization failure", "[로그]", "PG의 쓰기충돌 오류(40001). ‘직렬화실패’로 카운트."),
            ("first-committer-wins", "[표준]", "SI 이론 용어 → PG 구현명은 first-updater-wins."),
            ("fail-loud", "[서술]", "비표준 → 표준은 fail-fast(즉시 드러내며 실패). ↔ fail-silent."),
        ]),
        ("캐시 · 내구성 · 도구", [
            ("buffer pool / shared_buffers", "[로그]", "각 엔진의 데이터+인덱스 캐시. 둘 다 6GB."),
            ("O_DIRECT / double buffering", "[표준]", "OS캐시 우회(InnoDB) / shared_buffers+OS캐시 이중(PG)."),
            ("effective_cache_size", "[표준]", "PG 플래너 힌트(할당 아님). OS캐시 포함 추정치."),
            ("WAL / redo log / fsync", "[표준]", "트랜잭션 로그(PG/InnoDB)와 디스크 강제동기화."),
            ("EXPLAIN ANALYZE / shared hit", "[로그]", "실측 실행계획 / 버퍼 캐시 히트(read 0=warm cache)."),
            ("index parity", "[서술]", "‘parity’는 서술적 → ‘FK 자동인덱스 차이를 수동 보정’."),
        ]),
    ]
    gst = ParagraphStyle("gst", fontName="Malgun", fontSize=8, leading=10.5, textColor=NAVY)
    for cat, rows in gloss:
        fl.append(Paragraph(cat, h3))
        td = [[Paragraph(f"<b>{t}</b>", gst), Paragraph(g, gst), Paragraph(d, gst)] for t, g, d in rows]
        gt = Table(td, colWidths=[W*0.24, W*0.12, W*0.64])
        gt.setStyle(TableStyle([
            ("GRID", (0,0), (-1,-1), 0.4, colors.HexColor("#DDDDDD")),
            ("ROWBACKGROUNDS", (0,0), (-1,-1), [colors.white, colors.HexColor("#F6F8FA")]),
            ("VALIGN", (0,0), (-1,-1), "MIDDLE"),
            ("TOPPADDING", (0,0), (-1,-1), 3), ("BOTTOMPADDING", (0,0), (-1,-1), 3)]))
        fl.append(gt); fl.append(Spacer(1, 4))

    doc.build(fl)
    print("pdf done ->", out)


if __name__ == "__main__":
    build_charts()
    build_pptx()
    build_pdf()
