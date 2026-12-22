SELECT hour_band, ROUND(AVG(CASE WHEN is_night THEN fully_loaded_cm ELSE variable_cm END), 2) AS cm_per_order
FROM read_parquet('data/processed/fact_orders.parquet')
WHERE is_since_launch
GROUP BY hour_band;
