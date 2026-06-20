#!/usr/bin/env python3
"""
통념 ① "간단한 작업은 MySQL이 빠르다" — 휴대용(Python) 마이크로벤치.

⚠️ 공정성 경고: 이 스크립트는 psycopg2(C 확장)와 mysql-connector-python(순수 파이썬)을
   쓰는데, 두 드라이버의 오버헤드가 크게 달라 *엔진 간 처리량 비교에는 부적합*하다.
   (순수 파이썬 드라이버가 느려 MySQL이 불리하게 나옴 — 측정되는 건 드라이버지 엔진이 아님)
   → 통념 ①의 신뢰할 수 있는 수치는 반드시 run.sh(sysbench, 양쪽 네이티브 드라이버)로,
     OCI/Linux에서 측정할 것. 이 micro.py는 "로컬에서 돌아가는지" 확인용 스모크 도구.

측정:
  point_select : PK 단건 조회 (식권 1장 조회)  → 초당 처리량
  insert       : 단건 INSERT (식권 사용 기록)    → 초당 처리량
동일 부하를 PG/MySQL에 N스레드로 가한다.

사용: python micro.py --engine pg|mysql --op point_select|insert --threads 8 --seconds 15
"""
import argparse, os, random, threading, time, sys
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

def connect(engine):
    if engine == "pg":
        import psycopg2
        return psycopg2.connect(host="127.0.0.1", port=int(E["PG_PORT"]),
            user=E["PG_USER"], password=E["PG_PASSWORD"], dbname=E["PG_DB"],
            client_encoding="UTF8")
    import mysql.connector
    return mysql.connector.connect(host="127.0.0.1", port=int(E["MYSQL_PORT"]),
        user=E["MYSQL_USER"], password=E["MYSQL_PASSWORD"], database=E["MYSQL_DB"])

class C:
    def __init__(self): self.n = 0; self.lock = threading.Lock(); self.stop = False

def max_id(engine, table):
    conn = connect(engine); cur = conn.cursor()
    cur.execute(f"SELECT MAX(id) FROM {table}")
    v = cur.fetchone()[0]; cur.close(); conn.close(); return int(v or 1)

def worker(engine, op, cnt, max_oi, max_order, max_prod, wid):
    conn = connect(engine); conn.autocommit = True; cur = conn.cursor()
    ph = "%s"
    base = 7 * 10**12 + wid * 10**9
    local = 0
    while not cnt.stop:
        if op == "point_select":
            cur.execute(f"SELECT id,order_id,product_id,amount FROM order_items WHERE id={ph}",
                        (random.randint(1, max_oi),))
            cur.fetchall()
        else:  # insert (order_items 단건)
            cur.execute(
                f"INSERT INTO order_items (id,order_id,product_id,qty,unit_price,amount) "
                f"VALUES ({ph},{ph},{ph},1,9900,9900)",
                (base + local, random.randint(1, max_order), random.randint(1, max_prod)))
            local += 1
        with cnt.lock:
            cnt.n += 1
    cur.close(); conn.close()

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["pg", "mysql"], required=True)
    ap.add_argument("--op", choices=["point_select", "insert"], default="point_select")
    ap.add_argument("--threads", type=int, default=8)
    ap.add_argument("--seconds", type=int, default=15)
    a = ap.parse_args()

    args = (max_id(a.engine, "order_items"), max_id(a.engine, "orders"),
            max_id(a.engine, "products"))
    cnt = C(); ts = []
    for i in range(a.threads):
        t = threading.Thread(target=worker, args=(a.engine, a.op, cnt, *args, i)); t.start(); ts.append(t)
    time.sleep(a.seconds); cnt.stop = True
    for t in ts: t.join()
    print(f"[{a.engine:5s}] {a.op:13s} threads={a.threads} {a.seconds}s : "
          f"{cnt.n:,} ops  ({cnt.n / a.seconds:,.0f} ops/sec)")

if __name__ == "__main__":
    main()
