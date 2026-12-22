SELECT city_canonical AS city,
       ROUND(SUM(gmv)-SUM(refund_gmv), 2) AS net_gmv
FROM read_parquet('data/processed/fact_orders.parquet')
WHERE is_since_launch
GROUP BY 1
ORDER BY net_gmv DESC;
