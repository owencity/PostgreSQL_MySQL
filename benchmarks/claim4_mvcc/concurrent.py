#!/usr/bin/env python3
"""
통념 ④ "PG는 MVCC라 읽을 때 락이 없어 동시 쓰기가 좋다" 검증. (주문-재고-배송 도메인)

시나리오(주문 폭주):
  - WRITER N개: 주문 생성 = inventory 차감 UPDATE + orders INSERT + order_items INSERT (1트랜잭션)
  - READER M개: 운영 대시보드 = 지역별 매출 집계 SELECT 반복
동일 부하를 PG/MySQL에 가하고 쓰기 처리량(commits/sec), 읽기 지연(avg/95p)을 측정.

정직한 가설: 둘 다 MVCC라 reader↔writer 무락은 동일. PG는 UPDATE마다 dead tuple이
쌓여 VACUUM 부담 → 장시간 쓰기에서 반례 가능. 그 차이를 데이터로 보이는 것이 목표.

공정성: 처리량을 엔진끼리 비교하려면 드라이버도 대등해야 한다. PG psycopg2(C)와 맞추기 위해
MySQL도 네이티브 C 드라이버 mysqlclient(MySQLdb)를 쓴다. (구 mysql-connector-python은
순수 Python이라 처리량이 드라이버 단에서 깎여 측정이 오염됐었음 → 교체. docs/VALIDITY.md §1 참조)

의존: pip install psycopg2-binary mysqlclient
사용: python concurrent.py --engine pg|mysql --writers 16 --readers 4 --seconds 60
"""
import argparse, os, random, threading, time, statistics, sys
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

def load_env():
    env = {}
    with open(os.path.join(os.path.dirname(__file__), "../../.env"), encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1); env[k] = v
    return env
E = load_env()

READ_SQL = ("SELECT w.region, COUNT(*), SUM(o.total_amount) "
            "FROM orders o JOIN warehouses w ON w.id = o.warehouse_id "
            "WHERE o.ordered_at >= '2024-06-01' GROUP BY w.region")

class Counters:
    def __init__(self):
        self.writes = 0; self.read_latencies = []
        self.lock = threading.Lock(); self.stop = False

def connect(engine):
    if engine == "pg":
        import psycopg2
        return psycopg2.connect(host="127.0.0.1", port=int(E["PG_PORT"]),
            user=E["PG_USER"], password=E["PG_PASSWORD"], dbname=E["PG_DB"],
            client_encoding="UTF8")
    # 공정성: 네이티브 C 드라이버(mysqlclient/MySQLdb). psycopg2(C)와 대등 비교용.
    import MySQLdb
    return MySQLdb.connect(host="127.0.0.1", port=int(E["MYSQL_PORT"]),
        user=E["MYSQL_USER"], passwd=E["MYSQL_PASSWORD"], db=E["MYSQL_DB"],
        charset="utf8mb4")

def set_autocommit(conn, engine, value):
    # autocommit API가 드라이버마다 다름: psycopg2=속성, MySQLdb=메서드.
    if engine == "pg":
        conn.autocommit = value
    else:
        conn.autocommit(value)

def max_id(engine, table):
    conn = connect(engine); cur = conn.cursor()
    cur.execute(f"SELECT MAX(id) FROM {table}")
    v = cur.fetchone()[0]; cur.close(); conn.close(); return int(v or 1)

def writer(engine, cnt, ids, wid):
    max_cust, max_wh, max_prod, max_inv = ids
    conn = connect(engine); set_autocommit(conn, engine, False); cur = conn.cursor()
    ph = "%s"
    base_o  = 10**12 + wid * 10**9          # 스레드별 PK 영역 분리
    base_oi = 5 * 10**12 + wid * 10**9
    local = 0
    while not cnt.stop:
        oid  = base_o + local
        oiid = base_oi + local
        cust = random.randint(1, max_cust)
        whx  = random.randint(1, max_wh)
        prod = random.randint(1, max_prod)
        inv  = random.randint(1, max_inv)
        qty  = 1
        amt  = 9900
        try:
            # 재고 차감 (음수 금지 CHECK + 조건). 재고 없으면 차감 0건이어도 주문은 진행.
            cur.execute(f"UPDATE inventory SET quantity = quantity - {ph} "
                        f"WHERE id = {ph} AND quantity >= {ph}", (qty, inv, qty))
            cur.execute(
                f"INSERT INTO orders (id,customer_id,warehouse_id,order_no,status,total_amount,ordered_at) "
                f"VALUES ({ph},{ph},{ph},{ph},'paid',{ph},'2024-06-15 12:00:00')",
                (oid, cust, whx, f"BENCH{oid}", amt))
            cur.execute(
                f"INSERT INTO order_items (id,order_id,product_id,qty,unit_price,amount) "
                f"VALUES ({ph},{ph},{ph},{ph},{ph},{ph})",
                (oiid, oid, prod, qty, amt, amt))
            conn.commit()
            local += 1
            with cnt.lock: cnt.writes += 1
        except Exception:
            conn.rollback()
    cur.close(); conn.close()

def reader(engine, cnt):
    conn = connect(engine); set_autocommit(conn, engine, True); cur = conn.cursor()
    while not cnt.stop:
        t0 = time.perf_counter()
        cur.execute(READ_SQL); cur.fetchall()
        with cnt.lock: cnt.read_latencies.append((time.perf_counter() - t0) * 1000)
    cur.close(); conn.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["pg", "mysql"], required=True)
    ap.add_argument("--writers", type=int, default=16)
    ap.add_argument("--readers", type=int, default=4)
    ap.add_argument("--seconds", type=int, default=60)
    a = ap.parse_args()

    ids = (max_id(a.engine, "customers"), max_id(a.engine, "warehouses"),
           max_id(a.engine, "products"), max_id(a.engine, "inventory"))
    cnt = Counters(); threads = []
    for i in range(a.writers):
        t = threading.Thread(target=writer, args=(a.engine, cnt, ids, i)); t.start(); threads.append(t)
    for _ in range(a.readers):
        t = threading.Thread(target=reader, args=(a.engine, cnt)); t.start(); threads.append(t)
    time.sleep(a.seconds); cnt.stop = True
    for t in threads: t.join()

    lat = cnt.read_latencies
    p95 = statistics.quantiles(lat, n=20)[18] if len(lat) > 20 else (max(lat) if lat else 0)
    print(f"\n===== [{a.engine}] writers={a.writers} readers={a.readers} {a.seconds}s =====")
    print(f"  쓰기 커밋    : {cnt.writes:,}  ({cnt.writes / a.seconds:,.0f} commits/sec)")
    print(f"  읽기 횟수    : {len(lat):,}")
    if lat:
        print(f"  읽기 지연 avg: {statistics.mean(lat):.1f} ms")
        print(f"  읽기 지연 95p: {p95:.1f} ms")
    print("  [참고] PG는 'SELECT relname,n_dead_tup FROM pg_stat_user_tables' 로 bloat 확인")

if __name__ == "__main__":
    main()
