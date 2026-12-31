# Модель и страницы отчёта Power BI

## Таблицы

`b2b_orders`, `b2c_orders`, `b2b_payments`, `b2b_customers`, `products`, `dim_date`. Их создают запросы из [`pq_queries.m`](pq_queries.m).

## Связи

Все связи «многие к одному», направление фильтра одностороннее.

| Многие | Один |
|---|---|
| `b2b_orders.customer_id` | `b2b_customers.customer_id` |
| `b2b_orders.product_id` | `products.product_id` |
| `b2b_orders.order_date` | `dim_date.date` |
| `b2c_orders.product_id` | `products.product_id` |
| `b2c_orders.order_date` | `dim_date.date` |
| `b2b_payments.customer_id` | `b2b_customers.customer_id` |
| `b2b_payments.invoice_date` | `dim_date.date` |

## Страницы

1. **Обзор.** Карточки и линия выручки по месяцам, два канала. Меры: `Total Revenue`, `Total Profit`, `Total Margin`, `Revenue YoY`.
2. **Опт.** Столбцы: доля выручки и прибыли по `b2b_customers[segment]`. Меры: `B2B Revenue`, `B2B Profit`, `B2B Margin`, `B2B Avg Discount`.
3. **Оплаты.** Матрица: `b2b_customers[segment]` на `b2b_payments[terms_days]`. Меры: `Late Share`, `Late Amount`, `Avg Days To Pay`.
4. **Товары.** Матрица ABC на XYZ и полосы по 10 товарам. Меры: `Total Profit`, `A Class Profit Share`, `Top 10 Profit Share`.

## Проверка

Без фильтров меры должны показать такие значения. Они посчитаны в ноутбуках, SQL и дашборде.

| Мера | Значение |
|---|---|
| `Total Revenue` | 30,84 млн ₽ |
| `Total Profit` | 4,93 млн ₽ |
| `Total Margin` | 16,0 % |
| `B2B Revenue Share` | 82,3 % |
| `B2B Profit Share` | 59,7 % |
| `B2B Margin` | 11,6 % |
| `B2C Margin` | 36,3 % |
| `B2B AOV` | 4 008 ₽ |
| `B2C AOV` | 506 ₽ |
| `Late Share` | 39,1 % |
| `Top 10 Profit Share` | 50,7 % |
