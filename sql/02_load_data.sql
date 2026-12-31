-- Загрузка CSV. Запускать через psql из корня проекта: пути относительные.
\set ON_ERROR_STOP on
\copy b2b.products  FROM 'data/products.csv'      WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy b2b.customers FROM 'data/b2b_customers.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy b2b.orders    FROM 'data/b2b_orders.csv'    WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy b2b.payments  FROM 'data/b2b_payments.csv'  WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy b2c.customers FROM 'data/b2c_customers.csv' WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
\copy b2c.orders    FROM 'data/b2c_orders.csv'    WITH (FORMAT csv, HEADER true, ENCODING 'UTF8')
ANALYZE;
SELECT 'products' AS table_name, COUNT(*) AS rows FROM b2b.products
UNION ALL SELECT 'b2b.customers', COUNT(*) FROM b2b.customers
UNION ALL SELECT 'b2b.orders',    COUNT(*) FROM b2b.orders
UNION ALL SELECT 'b2b.payments',  COUNT(*) FROM b2b.payments
UNION ALL SELECT 'b2c.customers', COUNT(*) FROM b2c.customers
UNION ALL SELECT 'b2c.orders',    COUNT(*) FROM b2c.orders;
