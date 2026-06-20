-- ============================================================
-- 통념 ② "대규모 JOIN은 PostgreSQL이 빠르다"
-- 매출 리포트: 주문·주문상세·상품·카테고리·고객·창고·결제 7테이블 조인 + 집계
-- 같은 SQL을 양 엔진에 던지고 EXPLAIN으로 조인 전략(hash/merge/NL)을 비교한다.
-- ============================================================

-- ▼ 측정 쿼리: 2024 2~3분기 지역(창고)·카테고리·고객등급별 매출 집계
SELECT
    w.region                        AS region,
    c.name                          AS category,
    cu.grade                        AS grade,
    COUNT(DISTINCT o.id)            AS orders,
    SUM(oi.amount)                  AS revenue,
    COUNT(DISTINCT o.customer_id)   AS buyers
FROM order_items oi
JOIN orders o      ON o.id = oi.order_id
JOIN products p    ON p.id = oi.product_id
JOIN categories c  ON c.id = p.category_id
JOIN customers cu  ON cu.id = o.customer_id
JOIN warehouses w  ON w.id = o.warehouse_id
JOIN payments pay  ON pay.order_id = o.id AND pay.status = 'ok'
WHERE o.status IN ('paid', 'shipped', 'delivered')
  AND o.ordered_at >= DATE '2024-04-01'
  AND o.ordered_at <  DATE '2024-10-01'
GROUP BY w.region, c.name, cu.grade
ORDER BY revenue DESC
LIMIT 100;
