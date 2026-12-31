SET client_encoding = 'UTF8';
-- =====================================================================
-- B2B_B2C_Trade_Analytics: аналитические запросы (PostgreSQL 12+)
-- Выполнены на PostgreSQL 17, результаты совпадают с ноутбуками Python/.
-- =====================================================================

-- 1. B2B против B2C: выручка, валовая прибыль, маржа, средний чек
SELECT sales_channel,
       COUNT(*)                                                                 AS orders,
       COUNT(DISTINCT customer_id)                                              AS customers,
       ROUND(SUM(revenue_rub))                                                  AS revenue_rub,
       ROUND(SUM(profit_rub))                                                   AS profit_rub,
       ROUND(100 * SUM(profit_rub) / SUM(revenue_rub), 1)                       AS margin_pct,
       ROUND(100 * SUM(revenue_rub) / SUM(SUM(revenue_rub)) OVER (), 1)         AS revenue_share_pct,
       ROUND(100 * SUM(profit_rub)  / SUM(SUM(profit_rub))  OVER (), 1)         AS profit_share_pct,
       ROUND(AVG(revenue_rub))                                                  AS avg_order_rub
FROM b2b.view_sales
GROUP BY sales_channel
ORDER BY sales_channel;

-- 2. Сегменты B2B: объём, маржа, просрочка и доля «замолчавших» клиентов.
--    Заказы и платежи агрегируются отдельно, иначе JOIN размножит строки.
WITH last_day AS (
    SELECT MAX(order_date) AS d FROM b2b.orders
), by_customer AS (
    SELECT customer_id, SUM(net_value_rub) AS revenue, SUM(net_value_rub - cost_value_rub) AS profit,
           (SELECT d FROM last_day) - MAX(order_date) >= 90 AS inactive_90d
    FROM b2b.orders GROUP BY customer_id
), pay AS (
    SELECT segment, AVG(days_to_pay) AS dso, AVG(is_late::int) AS late_share
    FROM b2b.view_payments GROUP BY segment
)
SELECT c.segment,
       COUNT(*)                                          AS customers,
       ROUND(SUM(b.revenue))                             AS revenue_rub,
       ROUND(100 * SUM(b.profit) / SUM(b.revenue), 1)    AS margin_pct,
       ROUND(MAX(pay.dso), 1)                            AS avg_days_to_pay,
       ROUND(100 * MAX(pay.late_share), 1)               AS late_pct,
       ROUND(100 * AVG(b.inactive_90d::int), 1)          AS inactive_90d_pct
FROM b2b.customers c
JOIN by_customer b USING (customer_id)
JOIN pay USING (segment)
GROUP BY c.segment
ORDER BY revenue_rub DESC;

-- 3. ABC (вклад в прибыль) и XYZ (стабильность спроса).
--    Месяцы без продаж учитываются нулями: их даёт CROSS JOIN с календарём.
WITH profit AS (
    SELECT product_id, SUM(profit_rub) AS profit, SUM(revenue_rub) AS revenue
    FROM b2b.view_sales GROUP BY product_id
), abc AS (
    SELECT product_id, profit, revenue,
           COALESCE(SUM(profit) OVER (ORDER BY profit DESC ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0)
               / SUM(profit) OVER () AS share_before
    FROM profit
), months AS (
    SELECT DISTINCT date_trunc('month', order_date) AS m FROM b2b.view_sales
), units AS (
    SELECT p.product_id, m.m, COALESCE(SUM(s.qty), 0) AS qty
    FROM profit p CROSS JOIN months m
    LEFT JOIN b2b.view_sales s ON s.product_id = p.product_id AND date_trunc('month', s.order_date) = m.m
    GROUP BY p.product_id, m.m
), xyz AS (
    SELECT product_id, STDDEV_SAMP(qty) / AVG(qty) AS cv FROM units GROUP BY product_id
), classes AS (
    SELECT abc.*, xyz.cv,
           CASE WHEN share_before < 0.80 THEN 'A' WHEN share_before < 0.95 THEN 'B' ELSE 'C' END AS abc_class,
           CASE WHEN cv <= 0.5 THEN 'X' WHEN cv <= 1.0 THEN 'Y' ELSE 'Z' END                     AS xyz_class
    FROM abc JOIN xyz USING (product_id)
)
SELECT abc_class,
       COUNT(*)                                               AS sku,
       COUNT(*) FILTER (WHERE xyz_class = 'X')                AS x_stable,
       COUNT(*) FILTER (WHERE xyz_class = 'Y')                AS y_variable,
       COUNT(*) FILTER (WHERE xyz_class = 'Z')                AS z_erratic,
       ROUND(SUM(profit))                                     AS profit_rub,
       ROUND(100 * SUM(profit) / SUM(SUM(profit)) OVER (), 1) AS profit_share_pct,
       ROUND(100 * SUM(profit) / SUM(revenue), 1)             AS margin_pct
FROM classes
GROUP BY abc_class
ORDER BY abc_class;

-- 4. Фактический срок оплаты против договорного
SELECT terms_days,
       COUNT(*)                                          AS invoices,
       ROUND(AVG(days_to_pay), 1)                        AS avg_days_to_pay,
       PERCENTILE_CONT(0.9) WITHIN GROUP (ORDER BY days_to_pay) AS p90_days_to_pay,
       ROUND(100 * AVG(is_late::int), 1)                 AS late_pct,
       ROUND(AVG(days_late) FILTER (WHERE is_late), 1)   AS avg_days_late,
       ROUND(SUM(amount_rub) FILTER (WHERE is_late))     AS late_amount_rub
FROM b2b.view_payments
GROUP BY terms_days
ORDER BY terms_days;

-- 5. Скидка 2% за раннюю оплату: во что обходится и насколько раньше приходят деньги.
--    annual_cost_pct - годовая ставка, под которую компания фактически «занимает» у клиента.
SELECT segment,
       COUNT(*)                                                        AS early_payments,
       ROUND(SUM(amount_rub / 0.98 - amount_rub))                      AS discount_cost_rub,
       ROUND(AVG(terms_days - days_to_pay), 1)                         AS avg_days_earlier,
       ROUND(100 * (0.02 / 0.98) * 365 / AVG(terms_days - days_to_pay), 1) AS annual_cost_pct
FROM b2b.view_payments
WHERE early_discount
GROUP BY segment
ORDER BY discount_cost_rub DESC;

-- 6. Повторная покупка B2C в течение 180 дней.
--    Берём только клиентов, у которых эти 180 дней уже прошли.
WITH firsts AS (
    SELECT customer_id, acquisition, channel, MIN(order_date) AS first_date
    FROM b2c.orders GROUP BY customer_id, acquisition, channel
), flags AS (
    SELECT f.*, EXISTS (SELECT 1 FROM b2c.orders o
                        WHERE o.customer_id = f.customer_id
                          AND o.order_date > f.first_date AND o.order_date <= f.first_date + 180) AS repeated
    FROM firsts f
    WHERE f.first_date <= (SELECT MAX(order_date) FROM b2c.orders) - 180
)
SELECT acquisition, channel, COUNT(*) AS customers, ROUND(100 * AVG(repeated::int), 1) AS repeat_180d_pct
FROM flags
GROUP BY acquisition, channel
ORDER BY repeat_180d_pct DESC;

-- 7. Уходят ли опаздывающие с оплатой чаще остальных (клиенты с 5+ заказами)
WITH o AS (
    SELECT customer_id, COUNT(*) AS n, (SELECT MAX(order_date) FROM b2b.orders) - MAX(order_date) >= 90 AS inactive
    FROM b2b.orders GROUP BY customer_id HAVING COUNT(*) >= 5
), p AS (
    SELECT customer_id, AVG(is_late::int) AS late_share FROM b2b.view_payments GROUP BY customer_id
)
SELECT CASE WHEN p.late_share > 0.5 THEN 'mostly late' ELSE 'mostly on time' END AS payer,
       COUNT(*)                              AS customers,
       COUNT(*) FILTER (WHERE inactive)      AS inactive_90d,
       ROUND(100 * AVG(inactive::int), 1)    AS inactive_pct
FROM o JOIN p USING (customer_id)
GROUP BY 1
ORDER BY 1;

-- 8. Топ-10 SKU по валовой прибыли
SELECT p.product_id, p.name, p.category,
       ROUND(SUM(s.profit_rub))                                                    AS profit_rub,
       ROUND(100 * SUM(s.profit_rub) / SUM(s.revenue_rub), 1)                      AS margin_pct,
       ROUND(100 * SUM(s.profit_rub) / (SELECT SUM(profit_rub) FROM b2b.view_sales), 1) AS profit_share_pct,
       COUNT(*)                                                                    AS orders
FROM b2b.view_sales s
JOIN b2b.products p USING (product_id)
GROUP BY p.product_id, p.name, p.category
ORDER BY profit_rub DESC
LIMIT 10;

-- 9. Выручка по месяцам и рост к тому же месяцу прошлого года
WITH m AS (
    SELECT date_trunc('month', order_date)::date AS month, SUM(revenue_rub) AS revenue
    FROM b2b.view_sales GROUP BY 1
)
SELECT to_char(month, 'YYYY-MM') AS month,
       ROUND(revenue)            AS revenue_rub,
       ROUND(100 * (revenue / LAG(revenue, 12) OVER (ORDER BY month) - 1), 1) AS yoy_pct
FROM m
ORDER BY month DESC
LIMIT 12;
