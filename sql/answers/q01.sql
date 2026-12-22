SELECT COUNT(*) AS delivered_orders
FROM read_parquet('data/processed/fact_orders.parquet');
