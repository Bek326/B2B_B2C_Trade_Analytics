# B2B and B2C trade: where the company makes its money

[Русская версия](README.ru.md)

A distributor of everyday consumer goods sells wholesale to retail chains, restaurants and shops, and directly to consumers through its website and app. This project shows which channel and which customers bring in profit, who pays late, and what to expect over the next six months.

**[Open the interactive dashboard](https://Bek326.github.io/B2B_B2C_Trade_Analytics/)** · [All projects](https://Bek326.github.io/DA_Portfolio/)

<a href="https://Bek326.github.io/B2B_B2C_Trade_Analytics/">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="images/dashboard_dark.png">
    <img src="images/dashboard.png" alt="Dashboard: findings, metrics, monthly revenue and profit, top products, ABC and XYZ matrix" width="900">
  </picture>
</a>

## Key findings

| Finding | Numbers | What to do |
|---|---|---|
| Wholesale brings in 82% of revenue but only 60% of profit | Margin of 11.6% versus 36.3% in retail | Set channel targets in profit, not revenue |
| Retail chains buy the most and earn the least per ruble of sales | 57% of wholesale revenue, 41% of its profit; 12.2% discount, 8.5% margin | Tie the chains' discount to order volume and payment time |
| Payments are often late | 39% of invoices, worth ₽10.7M, arrive an average of 15 days late; for chains with 60-day terms, 59% are late | Treat two late payments in a row as an alert for the account manager |
| Late payment is linked to losing the customer | 42% of frequent late payers stopped ordering, versus 22% of the rest (p = 0.005) | Call the customer before they go quiet |
| Profit depends on a few products | 10 of 50 products bring in 51% of profit; the 15 class C products bring in 5% | Keep class A in stock and review class C |

## What's inside

| Folder | Contents |
|---|---|
| [`Python/`](Python) | Data validation, processing, analysis, forecast and churn model |
| [`sql/`](sql) | Schema, data loading and analytical queries for PostgreSQL |
| [`docs/`](docs) | HTML dashboard with filters, tooltips and a dark theme |
| [`app/`](app) | Streamlit dashboard (in Russian) |
| [`Power_BI/`](Power_BI), [`Tableau/`](Tableau) | Files for BI tools |
| [`scripts/`](scripts) | Data generation, notebook and dashboard builds |
| [`results/`](results) | Final metrics and model results |

The data is synthetic. [`scripts/00_generate_data.py`](scripts/00_generate_data.py) creates it with a fixed `seed=42`, so running it again gives the same files. The numbers demonstrate the method of analysis, not the results of a real company.

| File | Rows | Contents |
|---|---:|---|
| `data/products.csv` | 50 | Products: unit cost, wholesale and retail price |
| `data/b2b_customers.csv` | 200 | Wholesale customers: segment, region, payment terms |
| `data/b2b_orders.csv` | 6,330 | Wholesale orders |
| `data/b2b_payments.csv` | 6,330 | Invoices and payment dates |
| `data/b2c_customers.csv` | 4,200 | Retail customers |
| `data/b2c_orders.csv` | 11,297 | Retail orders, including returns |

## How to run

Tested on Python 3.10. Run the commands from the project root.

```powershell
pip install -r requirements.txt
python -m streamlit run app/streamlit_dashboard.py
```

The HTML dashboard needs no installation: open `docs/index.html` in a browser.

To rebuild everything from scratch:

```powershell
python scripts/00_generate_data.py
python scripts/make_trade_nb.py
python scripts/build_dashboard.py
```

The second command runs the notebooks and updates `data/processed/` and `results/`. The third builds the dashboard in English (`docs/index.html`) and Russian (`docs/ru.html`).

### SQL in PostgreSQL

```powershell
createdb -U postgres trade
psql -U postgres -d trade -f sql/01_create_tables.sql -f sql/02_load_data.sql -f sql/03_analysis_queries.sql
```

The first file recreates the project schemas. The second loads the CSV files and works only through `psql`. You can run the queries in the third file one at a time in pgAdmin or DBeaver.

Nine queries: channel and segment margins, ABC and XYZ, actual versus agreed payment time, the cost of the early payment discount, repeat purchases, the link between late payment and churn, and year-over-year growth.

### Power BI and Tableau

- [`Power_BI/HOWTO.md`](Power_BI/HOWTO.md): ready-made Power Query queries, DAX measures, relationships and control totals for checking (in Russian).
- [`Tableau/B2B_B2C_Trade_Analytics.twbx`](Tableau/B2B_B2C_Trade_Analytics.twbx): a workbook with the dashboard and its data, which opens in the free Tableau Public.

## Method

- **Profit** is revenue minus cost of goods. Returned retail orders are excluded.
- **ABC** groups products by their share of profit (80 / 15 / 5%). **XYZ** groups them by the coefficient of variation of monthly demand (up to 0.5, up to 1, above 1).
- **Forecast.** Four methods were compared on seven 6-month windows. The best, Holt-Winters, has an average error of 7.1%. A simple "same as last year plus growth" rule is almost as good, at 7.3%. The forecast for the next six months is ₽5.68M, 6% more than a year earlier.
- **Churn.** The model sees only past data and predicts whether a customer will stop ordering in the next 90 days. ROC AUC is 0.76. The 20% of customers with the highest risk include 46% of those who left.

## Limitations

- The churn model was tested on only 24 lost customers, so the 95% interval for ROC AUC is wide: 0.69–0.83.
- The link between late payment and churn does not prove a cause: the customer's business may simply be struggling.
- Profit does not include logistics, advertising or salaries.

## Author

Beksultan Valiev, data analyst. [MIT](LICENSE) license.
