SET client_encoding = 'UTF8';
-- =====================================================================
-- B2B_B2C_Trade_Analytics: схема данных (PostgreSQL 12+)
-- Порядок запуска: 01_create_tables -> 02_load_data -> 03_analysis_queries
-- Внимание: схемы b2b и b2c удаляются и создаются заново.
-- =====================================================================
DROP SCHEMA IF EXISTS b2c CASCADE;
DROP SCHEMA IF EXISTS b2b CASCADE;
CREATE SCHEMA b2b;
CREATE SCHEMA b2c;

-- Товары: общие для обоих каналов
CREATE TABLE b2b.products (
    product_id          TEXT PRIMARY KEY,
    name                TEXT NOT NULL,
    category            TEXT NOT NULL,
    sub_category        TEXT NOT NULL,
    cost_rub            NUMERIC(10,2) NOT NULL CHECK (cost_rub > 0),
    wholesale_price_rub NUMERIC(10,2) NOT NULL,           -- цена B2B
    retail_price_rub    NUMERIC(10,2) NOT NULL,           -- цена B2C
    margin_pct          NUMERIC(5,1)  NOT NULL,           -- маржа по оптовому прайсу, без скидок
    margin_band         TEXT NOT NULL CHECK (margin_band IN ('Low', 'Medium', 'High'))
);

CREATE TABLE b2b.customers (
    customer_id      TEXT PRIMARY KEY,
    name             TEXT NOT NULL,
    city             TEXT NOT NULL,
    region           TEXT NOT NULL,
    segment          TEXT NOT NULL CHECK (segment IN ('chain', 'horeca', 'indie')),
    net_terms        INTEGER NOT NULL CHECK (net_terms IN (30, 60, 90)),   -- отсрочка, дней
    credit_limit_rub NUMERIC(15,2) NOT NULL,
    start_date       DATE NOT NULL,
    fast_payer       BOOLEAN NOT NULL,                    -- пользуется скидкой 2% за раннюю оплату
    pay_type         SMALLINT NOT NULL                    -- 0 = в срок, 1 = затягивает, 2 = системно опаздывает
);

CREATE TABLE b2b.orders (
    order_id        TEXT PRIMARY KEY,
    customer_id     TEXT NOT NULL REFERENCES b2b.customers,
    order_date      DATE NOT NULL,
    product_id      TEXT NOT NULL REFERENCES b2b.products,
    qty             INTEGER NOT NULL CHECK (qty > 0),
    discount_pct    NUMERIC(5,2) NOT NULL,
    gross_value_rub NUMERIC(14,2) NOT NULL,               -- до скидки
    net_value_rub   NUMERIC(14,2) NOT NULL,               -- выручка
    cost_value_rub  NUMERIC(14,2) NOT NULL                -- себестоимость
);

CREATE TABLE b2b.payments (
    payment_id     TEXT PRIMARY KEY,
    order_id       TEXT NOT NULL UNIQUE REFERENCES b2b.orders,
    customer_id    TEXT NOT NULL REFERENCES b2b.customers,
    invoice_date   DATE NOT NULL,
    terms_days     INTEGER NOT NULL,
    amount_rub     NUMERIC(14,2) NOT NULL,
    early_discount BOOLEAN NOT NULL,
    paid_date      DATE NOT NULL CHECK (paid_date >= invoice_date)
);

CREATE TABLE b2c.customers (
    customer_id TEXT PRIMARY KEY,
    acquisition TEXT NOT NULL CHECK (acquisition IN ('organic', 'campaign')),
    channel     TEXT NOT NULL CHECK (channel IN ('web', 'app'))
);

CREATE TABLE b2c.orders (
    order_id       TEXT PRIMARY KEY,
    customer_id    TEXT NOT NULL REFERENCES b2c.customers,
    order_date     DATE NOT NULL,
    order_ts       TIMESTAMP NOT NULL,
    channel        TEXT NOT NULL,
    acquisition    TEXT NOT NULL,
    product_id     TEXT NOT NULL REFERENCES b2b.products,
    qty            INTEGER NOT NULL CHECK (qty > 0),
    price_rub      NUMERIC(10,2) NOT NULL,
    discount_pct   NUMERIC(5,2) NOT NULL,
    amount_rub     NUMERIC(12,2) NOT NULL,                -- сумма к оплате, скидка уже учтена
    cost_value_rub NUMERIC(12,2) NOT NULL,
    returned       BOOLEAN NOT NULL
);

CREATE INDEX ON b2b.orders (customer_id, order_date);
CREATE INDEX ON b2b.orders (product_id);
CREATE INDEX ON b2b.payments (customer_id);
CREATE INDEX ON b2c.orders (customer_id, order_date);

-- Срок оплаты по каждому счёту
CREATE VIEW b2b.view_payments AS
SELECT p.*,
       c.segment,
       p.paid_date - p.invoice_date                              AS days_to_pay,
       GREATEST(p.paid_date - p.invoice_date - p.terms_days, 0)  AS days_late,
       p.paid_date - p.invoice_date > p.terms_days               AS is_late
FROM b2b.payments p
JOIN b2b.customers c USING (customer_id);

-- Продажи обоих каналов в одном виде; возвраты B2C исключены
CREATE VIEW b2b.view_sales AS
SELECT 'B2B' AS sales_channel, order_id, customer_id, order_date, product_id, qty,
       net_value_rub AS revenue_rub, net_value_rub - cost_value_rub AS profit_rub
FROM b2b.orders
UNION ALL
SELECT 'B2C', order_id, customer_id, order_date, product_id, qty,
       amount_rub, amount_rub - cost_value_rub
FROM b2c.orders
WHERE NOT returned;
