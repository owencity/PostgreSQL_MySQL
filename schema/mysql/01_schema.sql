-- ============================================================
-- 주문-재고-배송 풀필먼트 도메인 — MySQL 8.4 LTS
-- PostgreSQL 스키마와 동등. CHECK 제약 포함(MySQL 8.0.16+ 실제 강제).
-- ============================================================
SET FOREIGN_KEY_CHECKS = 0;
DROP TABLE IF EXISTS returns, shipment_items, shipments, payments, order_items, orders,
                     inventory_movements, inventory, products, categories, suppliers,
                     warehouses, customers, carriers;
SET FOREIGN_KEY_CHECKS = 1;

-- ── 마스터/차원 ───────────────────────────────────────
CREATE TABLE categories (
    id         BIGINT PRIMARY KEY,
    name       VARCHAR(255) NOT NULL,
    parent_id  BIGINT NULL,
    KEY idx_cat_parent (parent_id),
    CONSTRAINT fk_cat_parent FOREIGN KEY (parent_id) REFERENCES categories(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE suppliers (
    id           BIGINT PRIMARY KEY,
    name         VARCHAR(255) NOT NULL,
    business_no  VARCHAR(20) NOT NULL,
    created_at   DATETIME NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE carriers (
    id    BIGINT PRIMARY KEY,
    name  VARCHAR(255) NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE warehouses (
    id          BIGINT PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    region      VARCHAR(100),
    created_at  DATETIME NOT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE customers (
    id          BIGINT PRIMARY KEY,
    name        VARCHAR(255) NOT NULL,
    email       VARCHAR(255),
    grade       VARCHAR(10) NOT NULL,
    meta        JSON,
    created_at  DATETIME NOT NULL,
    KEY idx_cust_grade (grade)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE products (
    id           BIGINT PRIMARY KEY,
    category_id  BIGINT NOT NULL,
    supplier_id  BIGINT NOT NULL,
    sku          VARCHAR(32) NOT NULL,
    name         VARCHAR(255) NOT NULL,
    price        INT NOT NULL CHECK (price >= 0),
    cost         INT NOT NULL CHECK (cost  >= 0),
    status       VARCHAR(12) NOT NULL,
    attrs        JSON,
    created_at   DATETIME NOT NULL,
    KEY idx_prod_category (category_id),
    KEY idx_prod_supplier (supplier_id),
    CONSTRAINT fk_prod_cat FOREIGN KEY (category_id) REFERENCES categories(id),
    CONSTRAINT fk_prod_sup FOREIGN KEY (supplier_id) REFERENCES suppliers(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ── 재고 (핫로우 / CHECK 정합성 대상) ─────────────────
CREATE TABLE inventory (
    id            BIGINT PRIMARY KEY,
    warehouse_id  BIGINT NOT NULL,
    product_id    BIGINT NOT NULL,
    quantity      INT NOT NULL CHECK (quantity >= 0),
    reserved      INT NOT NULL DEFAULT 0 CHECK (reserved >= 0),
    updated_at    DATETIME NOT NULL,
    UNIQUE KEY uq_inv (warehouse_id, product_id),
    KEY idx_inv_product (product_id),
    CONSTRAINT fk_inv_wh FOREIGN KEY (warehouse_id) REFERENCES warehouses(id),
    CONSTRAINT fk_inv_prod FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE inventory_movements (
    id            BIGINT PRIMARY KEY,
    warehouse_id  BIGINT NOT NULL,
    product_id    BIGINT NOT NULL,
    movement_type VARCHAR(8) NOT NULL,
    qty           INT NOT NULL,
    ref_order_id  BIGINT NULL,
    moved_at      DATETIME NOT NULL,
    KEY idx_mov_product (product_id),
    KEY idx_mov_moved_at (moved_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- ── 주문 흐름 (대용량 FACT) ──────────────────────────
CREATE TABLE orders (
    id            BIGINT PRIMARY KEY,
    customer_id   BIGINT NOT NULL,
    warehouse_id  BIGINT NOT NULL,
    order_no      VARCHAR(24) NOT NULL,
    status        VARCHAR(12) NOT NULL,
    total_amount  BIGINT NOT NULL CHECK (total_amount >= 0),
    ordered_at    DATETIME NOT NULL,
    KEY idx_ord_customer (customer_id),
    KEY idx_ord_ordered_at (ordered_at),
    KEY idx_ord_status (status),
    CONSTRAINT fk_ord_cust FOREIGN KEY (customer_id) REFERENCES customers(id),
    CONSTRAINT fk_ord_wh FOREIGN KEY (warehouse_id) REFERENCES warehouses(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE order_items (
    id          BIGINT PRIMARY KEY,
    order_id    BIGINT NOT NULL,
    product_id  BIGINT NOT NULL,
    qty         INT NOT NULL CHECK (qty > 0),
    unit_price  INT NOT NULL,
    amount      BIGINT NOT NULL,
    KEY idx_oi_order (order_id),
    KEY idx_oi_product (product_id),
    CONSTRAINT fk_oi_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT fk_oi_prod FOREIGN KEY (product_id) REFERENCES products(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE payments (
    id          BIGINT PRIMARY KEY,
    order_id    BIGINT NOT NULL,
    method      VARCHAR(12) NOT NULL,
    amount      BIGINT NOT NULL,
    status      VARCHAR(10) NOT NULL,
    paid_at     DATETIME,
    KEY idx_pay_order (order_id),
    CONSTRAINT fk_pay_order FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE shipments (
    id            BIGINT PRIMARY KEY,
    order_id      BIGINT NOT NULL,
    carrier_id    BIGINT NOT NULL,
    status        VARCHAR(12) NOT NULL,
    shipped_at    DATETIME,
    delivered_at  DATETIME,
    KEY idx_ship_order (order_id),
    CONSTRAINT fk_ship_order FOREIGN KEY (order_id) REFERENCES orders(id),
    CONSTRAINT fk_ship_carrier FOREIGN KEY (carrier_id) REFERENCES carriers(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE shipment_items (
    id             BIGINT PRIMARY KEY,
    shipment_id    BIGINT NOT NULL,
    order_item_id  BIGINT NOT NULL,
    qty            INT NOT NULL,
    KEY idx_si_shipment (shipment_id),
    CONSTRAINT fk_si_ship FOREIGN KEY (shipment_id) REFERENCES shipments(id),
    CONSTRAINT fk_si_oi FOREIGN KEY (order_item_id) REFERENCES order_items(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

CREATE TABLE returns (
    id           BIGINT PRIMARY KEY,
    order_id     BIGINT NOT NULL,
    reason       VARCHAR(20),
    status       VARCHAR(12) NOT NULL,
    requested_at DATETIME NOT NULL,
    KEY idx_ret_order (order_id),
    CONSTRAINT fk_ret_order FOREIGN KEY (order_id) REFERENCES orders(id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
