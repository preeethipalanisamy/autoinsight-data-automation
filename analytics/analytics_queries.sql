-- AutoInsight analytical query set | MySQL 8
-- Monetary values in these queries are item/order values, not accounting revenue.

-- 1. Source-separated business summary.
SELECT * FROM vw_autoinsight_source_summary ORDER BY source_id;

-- 2. Monthly volume and order-item value. Compare sources only with their source context visible.
SELECT source_id, order_month, order_count, item_order_value
FROM vw_autoinsight_monthly_trends
ORDER BY source_id, order_month;

-- 3. Category contributions with a JSON-based category expansion.
SELECT source_id, category_name, orders_with_category, category_item_value
FROM vw_autoinsight_category_performance
ORDER BY source_id, category_item_value DESC;

-- 4. Repeat-customer classification using eligible orders only.
-- Customer keys are source-specific; never group across source_id.
WITH customer_orders AS (
    SELECT source_id, customer_key,
           SUM(CASE WHEN order_status NOT IN ('cancelled','canceled','payment_failed') THEN 1 ELSE 0 END) AS eligible_order_count,
           SUM(CASE WHEN order_status NOT IN ('cancelled','canceled','payment_failed') THEN order_value ELSE 0 END) AS eligible_item_order_value
    FROM analytics_order_facts
    WHERE customer_key IS NOT NULL
    GROUP BY source_id, customer_key
)
SELECT source_id,
       COUNT(*) AS identified_customers,
       SUM(CASE WHEN eligible_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_customers,
       100.0 * SUM(CASE WHEN eligible_order_count >= 2 THEN 1 ELSE 0 END) / NULLIF(COUNT(*),0) AS repeat_customer_pct,
       AVG(eligible_order_count) AS eligible_orders_per_identified_customer
FROM customer_orders
GROUP BY source_id;

-- 5. Synthetic payment outcomes only.
-- Olist payment rows are recorded payment methods/amounts, not authorisation outcomes.
SELECT source_id,
       COUNT(*) AS orders_with_payment_outcome,
       SUM(CASE WHEN payment_status = 'success' THEN 1 ELSE 0 END) AS successful_payments,
       SUM(CASE WHEN payment_status = 'failed' THEN 1 ELSE 0 END) AS failed_payments,
       100.0 * SUM(CASE WHEN payment_status = 'failed' THEN 1 ELSE 0 END)
         / NULLIF(SUM(CASE WHEN payment_status IN ('success','failed') THEN 1 ELSE 0 END),0) AS payment_failure_pct
FROM analytics_order_facts
WHERE source_id = 'AUTOINSIGHT_SYNTHETIC'
  AND payment_status IN ('success','failed')
GROUP BY source_id;

-- 6. Order status distribution.
SELECT source_id, order_status, COUNT(*) AS order_count
FROM analytics_order_facts
GROUP BY source_id, order_status
ORDER BY source_id, order_count DESC;

-- 7. Product and seller performance for AutoInsight synthetic transactions.
SELECT p.sku, p.name, c.name AS category, s.seller_name,
       SUM(oi.quantity) AS units_ordered,
       SUM(oi.line_total) AS ordered_item_value,
       COUNT(DISTINCT o.id) AS order_count
FROM orders o
JOIN order_items oi ON oi.order_id = o.id
JOIN products p ON p.id = oi.product_id
JOIN categories c ON c.id = p.category_id
JOIN sellers s ON s.id = p.seller_id
WHERE o.source_id = 'AUTOINSIGHT_SYNTHETIC'
  AND o.status NOT IN ('cancelled','canceled','payment_failed')
GROUP BY p.id, p.sku, p.name, c.name, s.seller_name
ORDER BY ordered_item_value DESC;

-- 8. Stock monitoring.
SELECT * FROM vw_autoinsight_low_stock ORDER BY quantity_available ASC, product_name;

-- 9. Data quality incident counts.
SELECT source_id, rule_code, severity, COUNT(*) AS incident_count
FROM data_quality_issues
GROUP BY source_id, rule_code, severity
ORDER BY incident_count DESC;

-- 10. Incremental pipeline monitoring.
SELECT * FROM pipeline_runs ORDER BY started_at DESC LIMIT 30;

-- 11. Reconciliation: source order item totals versus analytics facts (synthetic stream).
WITH operational AS (
    SELECT o.order_code,
           SUM(oi.line_total) AS item_value,
           SUM(oi.quantity) AS item_quantity
    FROM orders o JOIN order_items oi ON oi.order_id = o.id
    WHERE o.source_id = 'AUTOINSIGHT_SYNTHETIC'
    GROUP BY o.order_code
)
SELECT op.order_code, op.item_value AS operational_item_value,
       f.order_value AS analytics_item_value,
       op.item_quantity, f.item_count
FROM operational op
LEFT JOIN analytics_order_facts f
  ON f.source_id = 'AUTOINSIGHT_SYNTHETIC' AND f.source_order_id = op.order_code
WHERE f.id IS NULL
   OR ABS(op.item_value - f.order_value) > 0.01
   OR op.item_quantity <> f.item_count;
