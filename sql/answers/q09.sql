SELECT hour_band,
       ROUND(100.0 * SUM(refund_gmv) / NULLIF(SUM(gmv), 0), 2) AS refund_rate_pct
FROM read_parquet('data/processed/fact_orders.parquet')
WHERE is_since_launch
GROUP BY hour_band;
