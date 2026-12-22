SELECT hour_band,
       ROUND(100.0 * AVG(CASE WHEN delivered_minutes <= promised_minutes THEN 1 ELSE 0 END), 2) AS on_time_pct
FROM read_parquet('data/processed/fact_orders.parquet')
WHERE is_since_launch
GROUP BY hour_band;
