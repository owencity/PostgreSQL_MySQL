#!/usr/bin/env python3
"""
통념 ⑤ "ERP/대규모 시스템엔 PostgreSQL의 정합성·트랜잭션 모델이 유리하다" 검증.

ERP 결정의 진짜 근거는 성능보다 정합성/트랜잭션 기능인 경우가 많다. 3가지 실측:

  (1) 트랜잭셔널 DDL : BEGIN; ALTER TABLE; ROLLBACK 후 컬럼이 남는가?
        - PG : DDL도 트랜잭션 → ROLLBACK 시 사라짐 (마이그레이션 중 실패해도 안전)
        - MySQL : DDL이 암묵 커밋 → ROLLBACK 해도 남음 (부분 적용 위험)
  (2) CHECK 제약 : 재고를 음수로 만드는 UPDATE를 거부하는가? (MySQL 8.0.16+ 실제 강제)
  (3) 동시 차감(lost update) : 같은 재고 row를 N스레드가 read-modify-write로 차감할 때
        격리수준별로 lost update(과다판매)가 나는가? PG는 REPEATABLE READ에서 직렬화
        실패로 차단(앱이 재시도), MySQL RR은 스냅샷 읽기 + 비차단으로 lost update 발생 가능.
        → ★ 결과는 단정하지 말고 실측 출력으로 판단한다(할루시 방지).

의존: pip install psycopg2-binary mysqlclient
  ※ claim⑤ 결과(DDL 롤백/CHECK/lost update)는 결정론적 동작이라 드라이버와 무관하지만,
    레포에서 순수 Python 드라이버를 완전히 제거하기 위해 claim④와 동일한 mysqlclient(C) 사용.
사용: python integrity.py --engine pg|mysql [--threads 10 --rounds 30 --start 100 --isolation RR|RC]
"""
import argparse, os, sys, threading
try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # cp949 콘솔 크래시 방지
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

ISO = {"RR": "REPEATABLE READ", "RC": "READ COMMITTED", "SER": "SERIALIZABLE"}

def connect(engine):
    if engine == "pg":
        import psycopg2
        return psycopg2.connect(host="127.0.0.1", port=int(E["PG_PORT"]),
            user=E["PG_USER"], password=E["PG_PASSWORD"], dbname=E["PG_DB"], client_encoding="UTF8")
    import MySQLdb
    return MySQLdb.connect(host="127.0.0.1", port=int(E["MYSQL_PORT"]),
        user=E["MYSQL_USER"], passwd=E["MYSQL_PASSWORD"], db=E["MYSQL_DB"], charset="utf8mb4")

def set_autocommit(conn, engine, value):
    # autocommit API가 드라이버마다 다름: psycopg2=속성, MySQLdb=메서드.
    if engine == "pg":
        conn.autocommit = value
    else:
        conn.autocommit(value)

def col_exists(engine, table, col):
    conn = connect(engine); cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM information_schema.columns "
                "WHERE table_name=%s AND column_name=%s", (table, col))
    n = cur.fetchone()[0]; cur.close(); conn.close(); return n > 0

# ── (1) 트랜잭셔널 DDL ────────────────────────────────
def test_transactional_ddl(engine):
    col = "zzz_tmp_ddl_test"
    conn = connect(engine); set_autocommit(conn, engine, False); cur = conn.cursor()
    try:
        cur.execute(f"ALTER TABLE products ADD COLUMN {col} INT")
        conn.rollback()
    except Exception as ex:
        conn.rollback(); print(f"  (1) DDL 실행 오류: {ex}")
    exists = col_exists(engine, "products", col)
    print(f"  (1) 트랜잭셔널 DDL: ALTER 후 ROLLBACK → 컬럼 잔존? {'예(롤백 안 됨)' if exists else '아니오(롤백 성공)'}")
    if exists:  # 정리 (MySQL)
        c2 = connect(engine); set_autocommit(c2, engine, True); cur2 = c2.cursor()
        try: cur2.execute(f"ALTER TABLE products DROP COLUMN {col}")
        except Exception: pass
        cur2.close(); c2.close()
    cur.close(); conn.close()

# ── (2) CHECK 제약 ───────────────────────────────────
def test_check_constraint(engine):
    conn = connect(engine); set_autocommit(conn, engine, True); cur = conn.cursor()
    cur.execute("SELECT id FROM inventory ORDER BY id LIMIT 1")
    inv_id = cur.fetchone()[0]
    try:
        cur.execute("UPDATE inventory SET quantity = quantity - 999999999 WHERE id=%s", (inv_id,))
        print("  (2) CHECK 제약: 음수 재고 UPDATE 허용됨 [WARN] (제약 미작동)")
    except Exception as ex:
        print(f"  (2) CHECK 제약: 음수 재고 UPDATE 거부됨 [OK] ({type(ex).__name__})")
    cur.close(); conn.close()

# ── (3) 동시 차감 lost update ─────────────────────────
def test_lost_update(engine, threads, rounds, start, iso):
    conn = connect(engine); set_autocommit(conn, engine, True); cur = conn.cursor()
    cur.execute("SELECT id FROM inventory ORDER BY id LIMIT 1")
    inv_id = cur.fetchone()[0]
    cur.execute("UPDATE inventory SET quantity=%s, reserved=0 WHERE id=%s", (start, inv_id))
    cur.close(); conn.close()

    stat = {"ok": 0, "serial_fail": 0, "other_err": 0}
    lock = threading.Lock()

    def work():
        c = connect(engine); set_autocommit(c, engine, False); cu = c.cursor()
        if engine == "pg":
            c.set_session(isolation_level=ISO[iso])
        else:
            cu.execute(f"SET SESSION TRANSACTION ISOLATION LEVEL {ISO[iso]}")
        for _ in range(rounds):
            try:
                # read-modify-write (의도적으로 lost update에 취약한 패턴: 읽고 → 리터럴로 씀)
                cu.execute("SELECT quantity FROM inventory WHERE id=%s", (inv_id,))
                q = cu.fetchone()[0]
                if q <= 0:
                    c.rollback(); continue
                cu.execute("UPDATE inventory SET quantity=%s WHERE id=%s", (q - 1, inv_id))
                c.commit()
                with lock: stat["ok"] += 1
            except Exception as ex:
                c.rollback()
                msg = str(ex).lower()
                with lock:
                    if "serial" in msg or "deadlock" in msg or "could not serialize" in msg:
                        stat["serial_fail"] += 1
                    else:
                        stat["other_err"] += 1
        cu.close(); c.close()

    ts = [threading.Thread(target=work) for _ in range(threads)]
    for t in ts: t.start()
    for t in ts: t.join()

    conn = connect(engine); cur = conn.cursor()
    cur.execute("SELECT quantity FROM inventory WHERE id=%s", (inv_id,))
    final = cur.fetchone()[0]; cur.close(); conn.close()

    decremented = start - final
    lost = stat["ok"] - decremented   # 커밋 성공 횟수보다 실제 차감이 적으면 lost update
    print(f"  (3) 동시 차감 [{ISO[iso]}] threads={threads} rounds={rounds} start={start}")
    print(f"      커밋성공={stat['ok']}  직렬화/데드락실패={stat['serial_fail']}  기타오류={stat['other_err']}")
    print(f"      최종재고={final}  실제차감={decremented}  →  LOST UPDATE={lost} "
          f"{'[WARN] 과다판매 발생' if lost > 0 else '[OK] 정합성 유지'}")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--engine", choices=["pg", "mysql"], required=True)
    ap.add_argument("--threads", type=int, default=10)
    ap.add_argument("--rounds", type=int, default=30)
    ap.add_argument("--start", type=int, default=100)
    ap.add_argument("--isolation", choices=["RR", "RC", "SER"], default="RR")
    a = ap.parse_args()
    print(f"===== [{a.engine}] 정합성/트랜잭션 검증 =====")
    test_transactional_ddl(a.engine)
    test_check_constraint(a.engine)
    test_lost_update(a.engine, a.threads, a.rounds, a.start, a.isolation)

if __name__ == "__main__":
    main()
