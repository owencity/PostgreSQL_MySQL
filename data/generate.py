#!/usr/bin/env python3
"""
주문-재고-배송 풀필먼트 데이터 생성기.
양 엔진(PG/MySQL)에 *동일한* CSV를 적재하기 위해 PK를 직접 부여한다.
CSV 컬럼 순서 = schema DDL 컬럼 순서. NULL은 빈 칸.

사용법:
    python data/generate.py --scale small      # 주문 20만 / order_items ~100만
    python data/generate.py --scale medium     # 주문 200만 / order_items ~1000만
    python data/generate.py --scale large      # 주문 600만 / order_items ~3000만
출력: data/out/*.csv
"""
import argparse, csv, json, os, random
from datetime import datetime, timedelta

SCALES = {
    "small":  {"customers": 1_000,  "products": 500,   "orders": 200_000},
    "medium": {"customers": 10_000, "products": 2_000, "orders": 2_000_000},
    "large":  {"customers": 50_000, "products": 5_000, "orders": 6_000_000},
}

OUT = os.path.join(os.path.dirname(__file__), "out")
START = datetime(2024, 1, 1)
DAYS = 365
GRADES = ["bronze"] * 50 + ["silver"] * 30 + ["gold"] * 15 + ["vip"] * 5
PAY_METHODS = ["card", "card", "card", "bank", "point"]
ORDER_STATUS = ["delivered"] * 70 + ["shipped"] * 12 + ["paid"] * 10 + \
               ["created"] * 5 + ["canceled"] * 3
CARRIER_NAMES = ["한진", "CJ대한통운", "로젠", "우체국", "롯데"]
REGIONS = ["수도권", "영남", "호남", "충청", "강원"]


def ts(dt): return dt.strftime("%Y-%m-%d %H:%M:%S")


def w(name, rows, header):
    path = os.path.join(OUT, f"{name}.csv")
    with open(path, "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f); wr.writerow(header); wr.writerows(rows)
    print(f"  {name:22s} {len(rows):>12,} rows -> {path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--scale", choices=SCALES, default=os.environ.get("SCALE", "small"))
    ap.add_argument("--seed", type=int, default=42)
    a = ap.parse_args(); random.seed(a.seed)
    os.makedirs(OUT, exist_ok=True)

    cfg = SCALES[a.scale]
    n_cust, n_prod, n_order = cfg["customers"], cfg["products"], cfg["orders"]
    n_cat = 40
    n_supplier = max(5, n_prod // 50)
    n_wh = max(3, n_cust // 300)
    print(f"[generate] scale={a.scale} customers={n_cust:,} products={n_prod:,} orders={n_order:,}")

    # ── categories (2단계 계층: 상위 8, 하위 32) ──
    cats, top = [], 8
    for c in range(1, top + 1):
        cats.append([c, f"대분류{c}", ""])
    for c in range(top + 1, n_cat + 1):
        cats.append([c, f"소분류{c}", random.randint(1, top)])
    w("categories", cats, ["id", "name", "parent_id"])
    leaf_cats = list(range(top + 1, n_cat + 1))

    # ── suppliers ──
    sups = [[i, f"공급사{i}", f"{random.randint(100,999)}-{random.randint(10,99)}-{random.randint(10000,99999)}", ts(START)]
            for i in range(1, n_supplier + 1)]
    w("suppliers", sups, ["id", "name", "business_no", "created_at"])

    # ── carriers ──
    w("carriers", [[i, CARRIER_NAMES[(i - 1) % len(CARRIER_NAMES)]] for i in range(1, 6)],
      ["id", "name"])

    # ── warehouses ──
    whs = [[i, f"{REGIONS[(i-1) % len(REGIONS)]}센터{i}", REGIONS[(i-1) % len(REGIONS)], ts(START)]
           for i in range(1, n_wh + 1)]
    w("warehouses", whs, ["id", "name", "region", "created_at"])

    # ── customers ──
    custs = []
    for i in range(1, n_cust + 1):
        meta = json.dumps({"channel": random.choice(["web", "app", "store"]),
                           "marketing": random.choice([True, False])}, ensure_ascii=False)
        custs.append([i, f"고객{i}", f"cust{i}@mail.com", random.choice(GRADES), meta, ts(START)])
    w("customers", custs, ["id", "name", "email", "grade", "meta", "created_at"])

    # ── products ──
    prods, price_of = [], {}
    for i in range(1, n_prod + 1):
        price = random.choice([5000, 9900, 12000, 19000, 29000, 49000, 89000])
        cost = int(price * random.uniform(0.4, 0.7))
        attrs = json.dumps({"color": random.choice(["black", "white", "red", "blue"]),
                            "weight_g": random.randint(50, 5000)}, ensure_ascii=False)
        prods.append([i, random.choice(leaf_cats), random.randint(1, n_supplier),
                      f"SKU{i:07d}", f"상품{i}", price, cost,
                      random.choice(["active"] * 9 + ["discontinued"]), attrs, ts(START)])
        price_of[i] = price
    w("products", prods, ["id", "category_id", "supplier_id", "sku", "name",
                          "price", "cost", "status", "attrs", "created_at"])

    # ── inventory (창고 x 상품 일부) ──
    inv, inv_id = [], 1
    for whx in range(1, n_wh + 1):
        for p in range(1, n_prod + 1):
            if random.random() < 0.6:            # 모든 창고가 모든 상품을 갖진 않음
                inv.append([inv_id, whx, p, random.randint(0, 1000), random.randint(0, 50), ts(START)])
                inv_id += 1
    w("inventory", inv, ["id", "warehouse_id", "product_id", "quantity", "reserved", "updated_at"])

    # ── orders + order_items + payments + shipments + ... (스트리밍) ──
    f_ord = open(os.path.join(OUT, "orders.csv"), "w", newline="", encoding="utf-8")
    f_oi  = open(os.path.join(OUT, "order_items.csv"), "w", newline="", encoding="utf-8")
    f_pay = open(os.path.join(OUT, "payments.csv"), "w", newline="", encoding="utf-8")
    f_shp = open(os.path.join(OUT, "shipments.csv"), "w", newline="", encoding="utf-8")
    f_mov = open(os.path.join(OUT, "inventory_movements.csv"), "w", newline="", encoding="utf-8")
    f_ret = open(os.path.join(OUT, "returns.csv"), "w", newline="", encoding="utf-8")
    wo, wi, wp, ws, wm, wr = (csv.writer(x) for x in (f_ord, f_oi, f_pay, f_shp, f_mov, f_ret))
    wo.writerow(["id", "customer_id", "warehouse_id", "order_no", "status", "total_amount", "ordered_at"])
    wi.writerow(["id", "order_id", "product_id", "qty", "unit_price", "amount"])
    wp.writerow(["id", "order_id", "method", "amount", "status", "paid_at"])
    ws.writerow(["id", "order_id", "carrier_id", "status", "shipped_at", "delivered_at"])
    wm.writerow(["id", "warehouse_id", "product_id", "movement_type", "qty", "ref_order_id", "moved_at"])
    wr.writerow(["id", "order_id", "reason", "status", "requested_at"])

    oi_id = mov_id = ret_id = 0
    for oid in range(1, n_order + 1):
        cust = random.randint(1, n_cust)
        whx = random.randint(1, n_wh)
        day = random.randint(0, DAYS - 1)
        odt = START + timedelta(days=day, hours=random.randint(8, 23), minutes=random.randint(0, 59))
        status = random.choice(ORDER_STATUS)
        n_items = random.choices([1, 2, 3, 4, 5], weights=[40, 25, 18, 10, 7])[0]
        total = 0
        for _ in range(n_items):
            oi_id += 1
            p = random.randint(1, n_prod)
            qty = random.randint(1, 5)
            up = price_of[p]
            amt = up * qty
            total += amt
            wi.writerow([oi_id, oid, p, qty, up, amt])
            mov_id += 1
            wm.writerow([mov_id, whx, p, "out", qty, oid, ts(odt)])
        wo.writerow([oid, cust, whx, f"ORD{oid:09d}", status, total, ts(odt)])
        # 결제
        if status != "created":
            pst = "refunded" if status == "canceled" else "ok"
            wp.writerow([oid, oid, random.choice(PAY_METHODS), total, pst,
                         ts(odt + timedelta(minutes=2))])
        # 배송
        if status in ("shipped", "delivered"):
            sdt = odt + timedelta(days=1)
            ddt = ts(sdt + timedelta(days=2)) if status == "delivered" else ""
            ws.writerow([oid, oid, random.randint(1, 5),
                         "delivered" if status == "delivered" else "in_transit", ts(sdt), ddt])
        # 반품(소수)
        if status == "delivered" and random.random() < 0.05:
            ret_id += 1
            wr.writerow([ret_id, oid, random.choice(["단순변심", "불량", "오배송"]),
                         "completed", ts(odt + timedelta(days=5))])
        if oid % 500_000 == 0:
            print(f"    orders {oid:,} (order_items {oi_id:,}) ...")

    for fh in (f_ord, f_oi, f_pay, f_shp, f_mov, f_ret): fh.close()
    print(f"  orders={n_order:,} order_items={oi_id:,} movements={mov_id:,} returns={ret_id:,}")

    # ── shipment_items: 배송된 주문의 아이템 일부 (간략: 생략 가능, 빈 파일이라도 생성) ──
    w("shipment_items", [], ["id", "shipment_id", "order_item_id", "qty"])

    print("[generate] done.")


if __name__ == "__main__":
    main()
