USE autoinsight_db;

CREATE OR REPLACE VIEW vw_autoinsight_source_summary AS
SELECT
    source_id,
    CASE WHEN source_id = 'OLIST_HISTORICAL' THEN 'BRL' ELSE 'INR' END AS currency_code,
    'eligible_item_order_value' AS value_basis,
    COUNT(*) AS order_count,
    SUM(CASE WHEN order_status NOT IN ('cancelled', 'canceled', 'payment_failed') THEN order_value ELSE 0 END) AS item_order_value,
    SUM(CASE WHEN order_status NOT IN ('cancelled', 'canceled', 'payment_failed') THEN 1 ELSE 0 END) AS eligible_order_count,
    SUM(CASE WHEN order_status NOT IN ('cancelled', 'canceled', 'payment_failed') THEN order_value ELSE 0 END)
      / NULLIF(SUM(CASE WHEN order_status NOT IN ('cancelled', 'canceled', 'payment_failed') THEN 1 ELSE 0 END), 0) AS average_order_value, 
    COUNT(DISTINCT customer_key) AS unique_customers,
    SUM(CASE WHEN order_status IN ('cancelled', 'canceled') THEN 1 ELSE 0 END) AS cancelled_orders,
    100.0 * SUM(CASE WHEN order_status IN ('cancelled', 'canceled') THEN 1 ELSE 0 END) / NULLIF(COUNT(*), 0) AS cancellation_rate_pct
FROM analytics_order_facts
GROUP BY source_id;

CREATE OR REPLACE VIEW vw_autoinsight_monthly_trends AS
SELECT
    source_id,
    CASE WHEN source_id = 'OLIST_HISTORICAL' THEN 'BRL' ELSE 'INR' END AS currency_code,
    'eligible_item_order_value' AS value_basis,
    DATE_FORMAT(order_timestamp, '%Y-%m') AS order_month,
    COUNT(*) AS order_count,
    SUM(CASE WHEN order_status NOT IN ('cancelled', 'canceled', 'payment_failed') THEN order_value ELSE 0 END) AS item_order_value
FROM analytics_order_facts
GROUP BY source_id, DATE_FORMAT(order_timestamp, '%Y-%m');

CREATE OR REPLACE VIEW vw_autoinsight_low_stock AS
SELECT p.id AS product_id, p.sku, p.name AS product_name,
       c.name AS category_name, i.quantity_available, i.reorder_level,
       CASE WHEN i.quantity_available = 0 THEN 'OUT_OF_STOCK' ELSE 'LOW_STOCK' END AS stock_status
FROM inventory i
JOIN products p ON p.id = i.product_id
JOIN categories c ON c.id = p.category_id
WHERE i.quantity_available <= i.reorder_level;

-- Category value uses the exact per-order category breakdown produced by the ETL.
-- MySQL 8 JSON_TABLE expands the object keys without equal-splitting order value.
CREATE OR REPLACE VIEW vw_autoinsight_category_performance AS
SELECT f.source_id,
       CASE WHEN f.source_id = 'OLIST_HISTORICAL' THEN 'BRL' ELSE 'INR' END AS currency_code,
       'eligible_item_order_value' AS value_basis,
       category_keys.category_name,
       COUNT(*) AS orders_with_category,
       SUM(CAST(JSON_UNQUOTE(JSON_EXTRACT(
           f.category_breakdown,
           CONCAT('$."', REPLACE(category_keys.category_name, '"', '\\"'), '"')
       )) AS DECIMAL(12,2))) AS category_item_value
FROM analytics_order_facts AS f
JOIN JSON_TABLE(
    JSON_KEYS(f.category_breakdown),
    '$[*]' COLUMNS (category_name VARCHAR(160) PATH '$')
) AS category_keys
WHERE f.order_status NOT IN ('cancelled', 'canceled', 'payment_failed')
GROUP BY f.source_id, category_keys.category_name;

CREATE OR REPLACE VIEW vw_autoinsight_pipeline_health AS
SELECT run_type, status, COUNT(*) AS run_count,
       SUM(records_read) AS records_read,
       SUM(records_loaded) AS records_loaded,
       SUM(records_updated) AS records_updated,
       SUM(records_rejected) AS records_rejected,
       AVG(duration_seconds) AS average_duration_seconds,
       MAX(finished_at) AS latest_finish
FROM pipeline_runs
GROUP BY run_type, status;
