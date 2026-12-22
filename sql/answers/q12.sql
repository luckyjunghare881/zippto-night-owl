WITH night_counts AS (
  SELECT customer_id, COUNT(*) AS night_orders
  FROM read_parquet('data/processed/fact_orders.parquet')
  WHERE is_since_launch AND is_night
  GROUP BY customer_id
),
user_totals AS (
  SELECT a.experiment_group, COALESCE(n.night_orders, 0) AS night_orders
  FROM read_parquet('data/processed/experiment_assignment.parquet') a
  LEFT JOIN night_counts n USING (customer_id)
)
SELECT experiment_group,
       ROUND(AVG(night_orders), 2) AS night_orders_per_assigned_user
FROM user_totals
GROUP BY experiment_group;
