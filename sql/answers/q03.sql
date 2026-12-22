SELECT ROUND(100.0 * AVG(CASE WHEN is_night THEN 1 ELSE 0 END), 2) AS night_share_pct
FROM read_parquet('data/processed/fact_orders.parquet')
WHERE is_since_launch;
