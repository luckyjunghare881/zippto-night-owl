SELECT city_canonical AS city,
       ROUND(AVG(fully_loaded_cm_city) FILTER (WHERE is_night), 2) AS cm_per_night_order
FROM read_parquet('data/processed/fact_orders.parquet')
WHERE is_since_launch
GROUP BY 1
ORDER BY cm_per_night_order ASC
LIMIT 1;
