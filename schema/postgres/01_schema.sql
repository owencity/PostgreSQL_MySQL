-- ============================================================
-- 주문-재고-배송 풀필먼트 도메인 — PostgreSQL 16
-- ERP 모듈(상품/재고/주문/결제/배송) 축약. PK는 생성기 부여 BIGINT.
-- 정합성 테스트(claim5)를 위해 CHECK 제약을 의도적으로 포함.
-- ============================================================
CREATE EXTENSION IF NOT EXISTS pg_stat_statements;

DROP TABLE IF EXISTS returns, shipment_items, shipments, payments, order_items, orders,
                     inventory_movements, inventory, products, categories, suppliers,
                     warehouses, customers, carriers CASCADE;

-- ── 마스터/차원 ───────────────────────────────────────
CREATE TABLE categories (
    id         BIGINT PRIMARY KEY,
    name       TEXT NOT NULL,
    parent_id  BIGINT REFERENCES categories(id)     -- 계층(재귀 CTE 대상)
);
-- PG는 FK 컬럼에 자동 인덱스를 만들지 않음 → InnoDB(자동생성)와 공정 비교 위해 명시.
CREATE INDEX idx_cat_parent ON categories(parent_id);

CREATE TABLE suppliers (
    id           BIGINT PRIMARY KEY,
    name         TEXT NOT NULL,
    business_no  VARCHAR(20) NOT NULL,
    created_at   TIMESTAMPTZ NOT NULL
);

CREATE TABLE carriers (
    id    BIGINT PRIMARY KEY,
    name  TEXT NOT NULL
);

CREATE TABLE warehouses (
    id          BIGINT PRIMARY KEY,
    name        TEXT NOT NULL,
    region      TEXT,
    created_at  TIMESTAMPTZ NOT NULL
);

CREATE TABLE customers (
    id          BIGINT PRIMARY KEY,
    name        TEXT NOT NULL,
    email       TEXT,
    grade       VARCHAR(10) NOT NULL,                -- bronze/silver/gold/vip
    meta        JSONB,
    created_at  TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_cust_grade ON customers(grade);

CREATE TABLE products (
    id           BIGINT PRIMARY KEY,
    category_id  BIGINT NOT NULL REFERENCES categories(id),
    supplier_id  BIGINT NOT NULL REFERENCES suppliers(id),
    sku          VARCHAR(32) NOT NULL,
    name         TEXT NOT NULL,
    price        INTEGER NOT NULL CHECK (price >= 0),
    cost         INTEGER NOT NULL CHECK (cost  >= 0),
    status       VARCHAR(12) NOT NULL,               -- active/discontinued
    attrs        JSONB,                              -- 가변 속성(JSONB vs JSON)
    created_at   TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_prod_category ON products(category_id);
CREATE INDEX idx_prod_supplier ON products(supplier_id);

-- ── 재고 (핫로우 / CHECK 정합성 대상) ─────────────────
CREATE TABLE inventory (
    id            BIGINT PRIMARY KEY,
    warehouse_id  BIGINT NOT NULL REFERENCES warehouses(id),
    product_id    BIGINT NOT NULL REFERENCES products(id),
    quantity      INTEGER NOT NULL CHECK (quantity >= 0),   -- 음수 재고 금지
    reserved      INTEGER NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    updated_at    TIMESTAMPTZ NOT NULL,
    UNIQUE (warehouse_id, product_id)
);
CREATE INDEX idx_inv_product ON inventory(product_id);

CREATE TABLE inventory_movements (
    id            BIGINT PRIMARY KEY,
    warehouse_id  BIGINT NOT NULL REFERENCES warehouses(id),
    product_id    BIGINT NOT NULL REFERENCES products(id),
    movement_type VARCHAR(8) NOT NULL,              -- in/out/adjust
    qty           INTEGER NOT NULL,
    ref_order_id  BIGINT,
    moved_at      TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_mov_product ON inventory_movements(product_id);
CREATE INDEX idx_mov_moved_at ON inventory_movements(moved_at);

-- ── 주문 흐름 (대용량 FACT) ──────────────────────────
CREATE TABLE orders (
    id            BIGINT PRIMARY KEY,
    customer_id   BIGINT NOT NULL REFERENCES customers(id),
    warehouse_id  BIGINT NOT NULL REFERENCES warehouses(id),
    order_no      VARCHAR(24) NOT NULL,
    status        VARCHAR(12) NOT NULL,             -- created/paid/shipped/delivered/canceled
    total_amount  BIGINT NOT NULL CHECK (total_amount >= 0),
    ordered_at    TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_ord_customer ON orders(customer_id);
CREATE INDEX idx_ord_ordered_at ON orders(ordered_at);
CREATE INDEX idx_ord_status ON orders(status);
CREATE INDEX idx_ord_warehouse ON orders(warehouse_id);   -- InnoDB FK 자동인덱스 대응

CREATE TABLE order_items (
    id          BIGINT PRIMARY KEY,
    order_id    BIGINT NOT NULL REFERENCES orders(id),
    product_id  BIGINT NOT NULL REFERENCES products(id),
    qty         INTEGER NOT NULL CHECK (qty > 0),
    unit_price  INTEGER NOT NULL,
    amount      BIGINT NOT NULL
);
CREATE INDEX idx_oi_order ON order_items(order_id);
CREATE INDEX idx_oi_product ON order_items(product_id);

CREATE TABLE payments (
    id          BIGINT PRIMARY KEY,
    order_id    BIGINT NOT NULL REFERENCES orders(id),
    method      VARCHAR(12) NOT NULL,               -- card/bank/point
    amount      BIGINT NOT NULL,
    status      VARCHAR(10) NOT NULL,               -- ok/failed/refunded
    paid_at     TIMESTAMPTZ
);
CREATE INDEX idx_pay_order ON payments(order_id);

CREATE TABLE shipments (
    id            BIGINT PRIMARY KEY,
    order_id      BIGINT NOT NULL REFERENCES orders(id),
    carrier_id    BIGINT NOT NULL REFERENCES carriers(id),
    status        VARCHAR(12) NOT NULL,             -- ready/in_transit/delivered
    shipped_at    TIMESTAMPTZ,
    delivered_at  TIMESTAMPTZ
);
CREATE INDEX idx_ship_order ON shipments(order_id);
CREATE INDEX idx_ship_carrier ON shipments(carrier_id);   -- InnoDB FK 자동인덱스 대응

CREATE TABLE shipment_items (
    id             BIGINT PRIMARY KEY,
    shipment_id    BIGINT NOT NULL REFERENCES shipments(id),
    order_item_id  BIGINT NOT NULL REFERENCES order_items(id),
    qty            INTEGER NOT NULL
);
CREATE INDEX idx_si_shipment ON shipment_items(shipment_id);
CREATE INDEX idx_si_order_item ON shipment_items(order_item_id);   -- InnoDB FK 자동인덱스 대응

CREATE TABLE returns (
    id           BIGINT PRIMARY KEY,
    order_id     BIGINT NOT NULL REFERENCES orders(id),
    reason       VARCHAR(20),
    status       VARCHAR(12) NOT NULL,
    requested_at TIMESTAMPTZ NOT NULL
);
CREATE INDEX idx_ret_order ON returns(order_id);
