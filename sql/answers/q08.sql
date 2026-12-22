WITH night_customers AS (
  SELECT customer_id, COUNT(DISTINCT order_id) AS night_order_count
  FROM read_parquet('data/processed/fact_orders.parquet')
  WHERE is_since_launch AND is_night
  GROUP BY customer_id
)
SELECT ROUND(100.0 * AVG(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END), 2) AS repeat_pct
FROM night_customers;
