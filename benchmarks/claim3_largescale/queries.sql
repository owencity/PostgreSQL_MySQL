-- ============================================================
-- 통념 ③ "대규모 시스템은 PostgreSQL이 우위다" (주문-재고-배송 도메인)
-- 대용량 분석 쿼리. 핵심: 병렬 스캔(PG 일반쿼리 병렬 / MySQL 제한적), 윈도우 함수.
-- 실제 실행/측정은 run.sh가 엔진별로 수행(날짜함수 Q1만 상이).
-- ============================================================

-- Q1. 월별 주문매출 (orders 풀스캔 + GROUP BY)
SELECT date_trunc('month', ordered_at) AS ym, COUNT(*), SUM(total_amount)
FROM orders WHERE status <> 'canceled' GROUP BY 1 ORDER BY 1;
-- MySQL: SELECT DATE_FORMAT(ordered_at,'%Y-%m-01') ym, COUNT(*), SUM(total_amount) ...

-- Q2. 상품별 매출 순위 + 누적비중 (order_items 대용량 + 윈도우)
SELECT product_id, total,
       RANK() OVER (ORDER BY total DESC) AS rnk,
       ROUND(100.0 * total / SUM(total) OVER (), 2) AS pct
FROM (SELECT product_id, SUM(amount) AS total FROM order_items GROUP BY product_id) s
ORDER BY total DESC LIMIT 100;

-- Q3. 고객별 매출 상위 (그룹 + HAVING)
SELECT customer_id, COUNT(*) AS cnt, SUM(total_amount) AS spent
FROM orders WHERE status <> 'canceled'
GROUP BY customer_id HAVING COUNT(*) > 50
ORDER BY spent DESC LIMIT 100;

-- Q4. 분기 출고량 집계 (inventory_movements 대용량 + 범위스캔)
SELECT product_id, COUNT(*), SUM(qty)
FROM inventory_movements
WHERE movement_type = 'out' AND moved_at >= DATE '2024-01-01' AND moved_at < DATE '2024-04-01'
GROUP BY product_id ORDER BY 3 DESC LIMIT 100;
