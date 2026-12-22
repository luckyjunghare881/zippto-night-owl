SELECT hour_band, ROUND(AVG(gmv), 2) AS aov
FROM read_parquet('data/processed/fact_orders.parquet')
WHERE is_since_launch
GROUP BY hour_band;
