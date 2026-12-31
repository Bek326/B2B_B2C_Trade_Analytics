#!/usr/bin/env python3
"""Build and execute the four project notebooks (Python/01..04).

    python scripts/make_trade_nb.py

The notebooks are ordinary .ipynb files and can also be run by hand in Jupyter, in order.
"""
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor
from nbformat.v4 import new_code_cell as code, new_markdown_cell as md, new_notebook

NB_DIR = Path(__file__).resolve().parents[1] / "Python"

SETUP = '''import json
from pathlib import Path

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

DATA, PROC, RESULTS = Path("../data"), Path("../data/processed"), Path("../results")
BLUE, ORANGE, AQUA, GRAY = "#257de0", "#f47230", "#00b894", "#8a8a8a"
plt.rcParams.update({"figure.figsize": (9, 3.8), "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": "#e7e7e7", "axes.axisbelow": True, "axes.titleweight": "bold",
                     "axes.titlelocation": "left"})
pd.options.display.float_format = "{:,.2f}".format'''

SAVE_METRICS = '''def save_metrics(section, values):
    """Merge one section into results/metrics.json (read by the README and the dashboard)."""
    RESULTS.mkdir(exist_ok=True)
    path = RESULTS / "metrics.json"
    data = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    data[section] = {k: (round(float(v), 6) if isinstance(v, (float, np.floating)) else int(v) if isinstance(v, np.integer) else v)
                     for k, v in values.items()}
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False) + "\\n", encoding="utf-8", newline="\\n")'''

NB = {}

NB["01_data_validation"] = [
    md("# 01. Data validation\n\nEvery check below is an assertion: if the data breaks a rule, the notebook stops."),
    code(SETUP),
    code('''products = pd.read_csv(DATA / "products.csv")
customers = pd.read_csv(DATA / "b2b_customers.csv", parse_dates=["start_date"])
orders = pd.read_csv(DATA / "b2b_orders.csv", parse_dates=["order_date"])
payments = pd.read_csv(DATA / "b2b_payments.csv", parse_dates=["invoice_date", "paid_date"])
b2c_customers = pd.read_csv(DATA / "b2c_customers.csv")
b2c = pd.read_csv(DATA / "b2c_orders.csv", parse_dates=["order_date", "order_ts"])

tables = {"products": products, "b2b_customers": customers, "b2b_orders": orders,
          "b2b_payments": payments, "b2c_customers": b2c_customers, "b2c_orders": b2c}
pd.DataFrame({name: {"rows": len(t), "columns": t.shape[1], "missing values": int(t.isna().sum().sum()),
                     "duplicate keys": int(t.iloc[:, 0].duplicated().sum())} for name, t in tables.items()}).T'''),
    md("## Keys, ranges and business rules"),
    code('''checks = {
    "no missing values": all(t.notna().all().all() for t in tables.values()),
    "primary keys are unique": all(t.iloc[:, 0].is_unique for t in tables.values()),
    "B2B orders reference known customers": orders["customer_id"].isin(customers["customer_id"]).all(),
    "B2B orders reference known products": orders["product_id"].isin(products["product_id"]).all(),
    "B2C orders reference known customers": b2c["customer_id"].isin(b2c_customers["customer_id"]).all(),
    "B2C orders reference known products": b2c["product_id"].isin(products["product_id"]).all(),
    "exactly one payment per B2B order": payments["order_id"].is_unique and set(payments["order_id"]) == set(orders["order_id"]),
    "quantities and amounts are positive": (orders[["qty", "net_value_rub", "cost_value_rub"]] > 0).all().all() and (b2c[["qty", "amount_rub"]] > 0).all().all(),
    "net = gross x (1 - discount), B2B": np.allclose(orders["net_value_rub"], orders["gross_value_rub"] * (1 - orders["discount_pct"] / 100), atol=0.011),
    "amount = price x qty x (1 - discount), B2C": np.allclose(b2c["amount_rub"], b2c["price_rub"] * b2c["qty"] * (1 - b2c["discount_pct"] / 100), atol=0.011),
    "no order before the customer's start date": (orders.merge(customers, on="customer_id").eval("order_date >= start_date")).all(),
    "no payment before its invoice": (payments["paid_date"] >= payments["invoice_date"]).all(),
    "orders stay inside 2023-2025": orders["order_date"].between("2023-01-01", "2025-12-31").all() and b2c["order_date"].between("2023-01-01", "2025-12-31").all(),
}
report = pd.Series(checks, name="passed").to_frame()
assert report["passed"].all(), report[~report["passed"]]
report'''),
    code('''orders[["qty", "discount_pct", "net_value_rub"]].describe().T.join(
    b2c[["qty", "discount_pct", "amount_rub"]].rename(columns={"amount_rub": "net_value_rub"}).describe().T, lsuffix=" B2B", rsuffix=" B2C")[
    ["mean B2B", "50% B2B", "max B2B", "mean B2C", "50% B2C", "max B2C"]]'''),
]

NB["02_data_processing"] = [
    md("# 02. Data processing\n\nDefinitions used everywhere below:\n\n"
       "- **Gross profit** = net revenue - cost of goods.\n"
       "- **B2C revenue** excludes returned orders (money and goods both go back).\n"
       "- **Late payment**: paid later than the customer's payment terms (30 / 60 / 90 days).\n"
       "- **ABC**: SKUs ranked by gross profit; A = first 80%, B = next 15%, C = last 5%.\n"
       "- **XYZ**: coefficient of variation of monthly units; X <= 0.5, Y <= 1.0, Z above."),
    code(SETUP),
    code('''products = pd.read_csv(DATA / "products.csv")
customers = pd.read_csv(DATA / "b2b_customers.csv", parse_dates=["start_date"])
orders = pd.read_csv(DATA / "b2b_orders.csv", parse_dates=["order_date"])
payments = pd.read_csv(DATA / "b2b_payments.csv", parse_dates=["invoice_date", "paid_date"])
b2c = pd.read_csv(DATA / "b2c_orders.csv", parse_dates=["order_date", "order_ts"])
PROC.mkdir(exist_ok=True)

orders = orders.merge(customers[["customer_id", "segment", "region"]], on="customer_id").merge(
    products[["product_id", "category", "sub_category"]], on="product_id").sort_values("order_id")
orders["gross_profit_rub"] = (orders["net_value_rub"] - orders["cost_value_rub"]).round(2)
orders["month"] = orders["order_date"].dt.strftime("%Y-%m")

b2c = b2c.merge(products[["product_id", "category", "sub_category"]], on="product_id").sort_values("order_id")
b2c["net_revenue_rub"] = b2c["amount_rub"].where(~b2c["returned"], 0.0)
b2c["gross_profit_rub"] = (b2c["amount_rub"] - b2c["cost_value_rub"]).where(~b2c["returned"], 0.0).round(2)
b2c["month"] = b2c["order_date"].dt.strftime("%Y-%m")
orders.shape, b2c.shape'''),
    md("## Payment discipline"),
    code('''payments = payments.merge(orders[["order_id", "segment", "category"]], on="order_id")
payments["days_to_pay"] = (payments["paid_date"] - payments["invoice_date"]).dt.days
payments["days_late"] = (payments["days_to_pay"] - payments["terms_days"]).clip(lower=0)
payments["is_late"] = payments["days_late"] > 0
payments["month"] = payments["invoice_date"].dt.strftime("%Y-%m")
print(f"Late payments: {payments['is_late'].mean():.1%}, average {payments.loc[payments['is_late'], 'days_late'].mean():.0f} days past the terms")'''),
    md("## Customer table"),
    code('''last_day = orders["order_date"].max()
by_customer = orders.groupby("customer_id").agg(orders_count=("order_id", "count"), revenue_rub=("net_value_rub", "sum"),
    gross_profit_rub=("gross_profit_rub", "sum"), last_order=("order_date", "max"))
by_payment = payments.groupby("customer_id").agg(avg_days_to_pay=("days_to_pay", "mean"), late_share=("is_late", "mean"))
customers = customers.merge(by_customer, on="customer_id", how="left").merge(by_payment, on="customer_id", how="left")
customers["days_since_last"] = (last_day - customers["last_order"]).dt.days
# inactive = placed at least one order but none in the final 90 days
customers["churn_flag"] = customers["days_since_last"] >= 90
print(f"Ordered at least once: {customers['orders_count'].notna().sum()} of {len(customers)}; inactive for 90+ days: {customers['churn_flag'].sum()}")'''),
    md("## ABC / XYZ classes"),
    code('''sales = pd.concat([
    orders[["product_id", "month", "qty", "net_value_rub", "gross_profit_rub"]].rename(columns={"net_value_rub": "revenue_rub"}),
    b2c.loc[~b2c["returned"], ["product_id", "month", "qty", "net_revenue_rub", "gross_profit_rub"]].rename(columns={"net_revenue_rub": "revenue_rub"})])
sku = products.merge(sales.groupby("product_id").agg(revenue_rub=("revenue_rub", "sum"), gross_profit_rub=("gross_profit_rub", "sum"),
                                                     units=("qty", "sum")), on="product_id")
sku = sku.sort_values("gross_profit_rub", ascending=False).reset_index(drop=True)
sku["realized_margin_pct"] = 100 * sku["gross_profit_rub"] / sku["revenue_rub"]
sku["cum_profit_share"] = sku["gross_profit_rub"].cumsum() / sku["gross_profit_rub"].sum()
before = sku["cum_profit_share"].shift(fill_value=0)      # the SKU that crosses 80% still belongs to A
sku["abc_class"] = np.select([before < 0.80, before < 0.95], ["A", "B"], "C")
monthly_units = sales.pivot_table(index="product_id", columns="month", values="qty", aggfunc="sum", fill_value=0)
sku["demand_cv"] = sku["product_id"].map(monthly_units.std(axis=1) / monthly_units.mean(axis=1))
sku["xyz_class"] = np.select([sku["demand_cv"] <= 0.5, sku["demand_cv"] <= 1.0], ["X", "Y"], "Z")
pd.crosstab(sku["abc_class"], sku["xyz_class"], margins=True)'''),
    md("## Monthly P&L and export"),
    code('''def monthly(df, revenue):
    return df.groupby("month").agg(revenue=(revenue, "sum"), profit=("gross_profit_rub", "sum"), orders=("order_id", "count")).round(2).reset_index()

outputs = {"b2b_orders_enriched": orders, "b2c_orders_processed": b2c, "b2b_payments_enriched": payments,
           "b2b_customers_dso": customers.round(4), "sku_abc_xyz": sku.round(4),
           "b2b_monthly_pl": monthly(orders, "net_value_rub"), "b2c_monthly_pl": monthly(b2c, "net_revenue_rub")}
for name, df in outputs.items():
    df.to_csv(PROC / f"{name}.csv", index=False, lineterminator="\\n")
pd.Series({f"{k}.csv": len(v) for k, v in outputs.items()}, name="rows").to_frame()'''),
]

NB["03_analysis"] = [
    md("# 03. Channel, customer and product analysis"),
    code(SETUP), code(SAVE_METRICS),
    code('''from scipy import stats

orders = pd.read_csv(PROC / "b2b_orders_enriched.csv", parse_dates=["order_date"])
b2c = pd.read_csv(PROC / "b2c_orders_processed.csv", parse_dates=["order_date"])
payments = pd.read_csv(PROC / "b2b_payments_enriched.csv", parse_dates=["invoice_date", "paid_date"])
customers = pd.read_csv(PROC / "b2b_customers_dso.csv")
sku = pd.read_csv(PROC / "sku_abc_xyz.csv")'''),
    md("## 1. B2B vs B2C"),
    code('''kept = b2c[~b2c["returned"]]            # returned orders bring neither revenue nor profit
channels = pd.DataFrame({
    "B2B": {"revenue": orders["net_value_rub"].sum(), "gross profit": orders["gross_profit_rub"].sum(), "orders": len(orders),
            "average order": orders["net_value_rub"].mean(), "customers": orders["customer_id"].nunique()},
    "B2C": {"revenue": kept["amount_rub"].sum(), "gross profit": kept["gross_profit_rub"].sum(), "orders": len(kept),
            "average order": kept["amount_rub"].mean(), "customers": kept["customer_id"].nunique()}})
channels.loc["margin, %"] = 100 * channels.loc["gross profit"] / channels.loc["revenue"]
channels.loc["share of revenue, %"] = 100 * channels.loc["revenue"] / channels.loc["revenue"].sum()
channels.loc["share of gross profit, %"] = 100 * channels.loc["gross profit"] / channels.loc["gross profit"].sum()
save_metrics("channels", {f"{c.lower()}_{k.replace(', %', '_pct').replace(' ', '_')}": v for c in channels for k, v in channels[c].items()})
channels'''),
    code('''m = pd.DataFrame({"B2B": orders.groupby("month")["net_value_rub"].sum(), "B2C": b2c.groupby("month")["net_revenue_rub"].sum()}) / 1e3
ax = m.plot(color=[BLUE, ORANGE], lw=2, title="Monthly net revenue, thousand RUB")
ax.set_xlabel(""); ax.set_ylim(0); plt.show()'''),
    md("## 2. B2B segments: volume against margin"),
    code('''seg = orders.groupby("segment").agg(customers=("customer_id", "nunique"), orders=("order_id", "count"), revenue=("net_value_rub", "sum"),
    profit=("gross_profit_rub", "sum"), discount=("discount_pct", "mean"))
seg["margin_pct"] = 100 * seg["profit"] / seg["revenue"]
seg["revenue_share_pct"] = 100 * seg["revenue"] / seg["revenue"].sum()
seg["profit_share_pct"] = 100 * seg["profit"] / seg["profit"].sum()
save_metrics("segments", {f"{s}_{c}": seg.loc[s, c] for s in seg.index for c in ["margin_pct", "discount", "revenue_share_pct", "profit_share_pct"]})
seg'''),
    md("## 3. Payment discipline (DSO)"),
    code('''late = payments.pivot_table(index="segment", columns="terms_days", values="is_late", aggfunc="mean") * 100
by_terms = payments.groupby("terms_days")[["days_to_pay", "days_late"]].mean()
late_seg = payments.groupby("segment")["is_late"].mean()
chi2, p_late, _, _ = stats.chi2_contingency(pd.crosstab(payments["segment"], payments["is_late"]))
save_metrics("payments", {"avg_days_to_pay": payments["days_to_pay"].mean(), "late_share": payments["is_late"].mean(),
    "avg_days_late": payments.loc[payments["is_late"], "days_late"].mean(), "late_amount_rub": payments.loc[payments["is_late"], "amount_rub"].sum(),
    **{f"late_share_{s}": v for s, v in late_seg.items()}, "chi2_p_late_by_segment": p_late})
print(f"Average days to pay: {payments['days_to_pay'].mean():.1f}; late: {payments['is_late'].mean():.1%}; late share by segment, chi-square p = {p_late:.2g}")
display(late.rename_axis(columns="late, % | terms"), by_terms)'''),
    md("## 4. Do late payers leave more often?\n\nEach customer is one observation, so the test is run on customers and not on invoices."),
    code('''active = customers[customers["orders_count"] >= 5].copy()
active["payer"] = np.where(active["late_share"] > 0.5, "mostly late", "mostly on time")
t = pd.crosstab(active["payer"], active["churn_flag"])
_, p_churn = stats.fisher_exact(t)
rate = active.groupby("payer")["churn_flag"].mean()
save_metrics("churn_vs_payment", {"churn_mostly_late": rate["mostly late"], "churn_on_time": rate["mostly on time"], "fisher_p": p_churn,
                                  "n_mostly_late": int(t.loc["mostly late"].sum()), "n_on_time": int(t.loc["mostly on time"].sum())})
print(f"Inactive 90+ days: mostly late {rate['mostly late']:.1%} vs on time {rate['mostly on time']:.1%} (Fisher exact p = {p_churn:.3g})")
t'''),
    md("## 5. ABC / XYZ"),
    code('''abc = sku.groupby("abc_class").agg(skus=("product_id", "count"), revenue=("revenue_rub", "sum"), profit=("gross_profit_rub", "sum"))
abc["margin_pct"] = 100 * abc["profit"] / abc["revenue"]
abc["profit_share_pct"] = 100 * abc["profit"] / abc["profit"].sum()
save_metrics("abc_xyz", {**{f"{c}_skus": abc.loc[c, "skus"] for c in "ABC"}, **{f"{c}_profit_share_pct": abc.loc[c, "profit_share_pct"] for c in "ABC"},
    "top10_profit_share_pct": 100 * sku["gross_profit_rub"].head(10).sum() / sku["gross_profit_rub"].sum(),
    **{f"{x}_skus": int((sku["xyz_class"] == x).sum()) for x in "XYZ"}})
display(abc, pd.crosstab(sku["abc_class"], sku["xyz_class"]))
top = sku.head(10).iloc[::-1]
plt.barh(top["name"], top["gross_profit_rub"] / 1e3, color=BLUE, height=0.6); plt.title("Top 10 SKU by gross profit, thousand RUB"); plt.grid(axis="y", visible=False); plt.show()'''),
    md("## 6. B2C repeat purchases\n\nOnly customers with at least 6 months of history after the first order are counted, so recent cohorts do not look worse than they are."),
    code('''first = b2c.groupby("customer_id").agg(first=("order_date", "min"), acquisition=("acquisition", "first"), channel=("channel", "first"))
x = b2c.merge(first["first"], left_on="customer_id", right_index=True)
gap = (x["order_date"] - x["first"]).dt.days
first["repeat_180d"] = first.index.isin(x.loc[gap.between(1, 180), "customer_id"])
mature = first[first["first"] <= b2c["order_date"].max() - pd.Timedelta(days=180)]
rep = mature.pivot_table(index="acquisition", columns="channel", values="repeat_180d", aggfunc="mean") * 100
_, p_rep, _, _ = stats.chi2_contingency(pd.crosstab(mature["acquisition"], mature["repeat_180d"]))
g = mature.groupby("acquisition")["repeat_180d"].mean(); ch = mature.groupby("channel")["repeat_180d"].mean()
save_metrics("b2c_repeat", {"organic": g["organic"], "campaign": g["campaign"], "app": ch["app"], "web": ch["web"], "chi2_p": p_rep, "customers": len(mature)})
print(f"Second purchase within 180 days: organic {g['organic']:.1%} vs campaign {g['campaign']:.1%} (p = {p_rep:.2g})")
rep.rename_axis(columns="repeat within 180 days, %")'''),
]

NB["04_forecast_churn"] = [
    md("# 04. Revenue forecast and B2B churn model"),
    code(SETUP), code(SAVE_METRICS),
    md("## 1. Forecast\n\nModels are compared on a **rolling backtest**: seven starting points, each predicting the next 6 months from the past only. "
       "One holdout window is not enough, because a simple rule can win it by luck. Naive rules are the baseline: a model that cannot beat them is not worth using."),
    code('''from statsmodels.tsa.holtwinters import ExponentialSmoothing

b2b_pl, b2c_pl = pd.read_csv(PROC / "b2b_monthly_pl.csv"), pd.read_csv(PROC / "b2c_monthly_pl.csv")
total = b2b_pl.set_index("month")["revenue"] + b2c_pl.set_index("month")["revenue"]
total.index = pd.DatetimeIndex(total.index + "-01", freq="MS")
H = 6

def holt_winters(y): return ExponentialSmoothing(y, trend="add", seasonal="mul", seasonal_periods=12, initialization_method="estimated").fit().forecast(H).to_numpy()
def same_month(y): return y[-12:-12 + H].to_numpy()
def same_month_growth(y): return same_month(y) * y[-12:].sum() / y[-24:-12].sum()
def last_month(y): return np.repeat(y.iloc[-1], H)
models = {"Holt-Winters": holt_winters, "Same month last year x growth": same_month_growth, "Same month last year": same_month, "Last month repeated": last_month}

errors, last_window = [], {}
for origin in range(24, len(total) - H + 1):
    train, test = total[:origin], total[origin:origin + H]
    for name, f in models.items():
        pred = f(train)
        last_window[name] = pd.Series(pred, test.index)
        errors += [{"model": name, "origin": test.index[0], "horizon": h + 1, "ape": 100 * abs(p - t) / t} for h, (p, t) in enumerate(zip(pred, test))]
errors = pd.DataFrame(errors)
mape = errors.groupby("model")["ape"].mean().sort_values().rename("MAPE, %")
best = mape.index[0]
print(f"{errors['origin'].nunique()} windows x {H} months; best: {best}")
errors.pivot_table(index="model", columns="origin", values="ape").loc[mape.index].rename(columns=lambda d: f"{d:%Y-%m}").assign(average=mape)'''),
    code('''future_index = pd.date_range(total.index[-1] + pd.offsets.MonthBegin(), periods=H, freq="MS")
future = pd.Series(models[best](total), future_index)
year_ago = total[-12:-12 + H].sum()
out = pd.concat([pd.DataFrame({"month": total.index, "actual": total.to_numpy(), "backtest": last_window[best].reindex(total.index).to_numpy()}),
                 pd.DataFrame({"month": future_index, "forecast": future.to_numpy()})])
out["month"] = out["month"].dt.strftime("%Y-%m")
out.round(2).to_csv(RESULTS / "revenue_forecast.csv", index=False, lineterminator="\\n")
save_metrics("forecast", {"best_model": best, "best_mape_pct": mape.iloc[0], "windows": int(errors["origin"].nunique()), "next_6m_rub": future.sum(), "same_6m_last_year_rub": year_ago,
                          "growth_pct": 100 * (future.sum() / year_ago - 1), **{f"mape_{k}": v for k, v in mape.items()}})
fig, ax = plt.subplots()
ax.plot(total / 1e3, color=BLUE, lw=2, label="actual"); ax.plot(last_window[best] / 1e3, color=ORANGE, lw=2, label="last backtest window")
ax.plot(future / 1e3, color=ORANGE, lw=2, ls="--", label="next 6 months"); ax.legend(frameon=False); ax.set_title(f"Total net revenue, thousand RUB ({best})"); ax.set_ylim(0); plt.show()
future.rename("forecast, RUB").to_frame()'''),
    md("## 2. Churn model\n\n**Why not a one-off flag.** If churn is defined as 'no orders for 90 days' and days since the last order is also a feature, the model simply reads the answer and scores AUC 1.0.\n\n"
       "Here the past and the future are separated: at the end of each quarter we take customers who are still active, build features **only from data known on that date**, and check whether they order in the **next** 90 days. "
       "The model learns on earlier quarters and is tested on the two latest ones."),
    code('''orders = pd.read_csv(PROC / "b2b_orders_enriched.csv", parse_dates=["order_date"])
payments = pd.read_csv(PROC / "b2b_payments_enriched.csv", parse_dates=["invoice_date", "paid_date"])
customers = pd.read_csv(DATA / "b2b_customers.csv", parse_dates=["start_date"])
day = pd.Timedelta(days=1)

def snapshot(cutoff):
    past = orders[orders["order_date"] <= cutoff]
    recent = past[past["order_date"] > cutoff - 90 * day]
    previous = past[past["order_date"].between(cutoff - 180 * day, cutoff - 90 * day)]
    known = payments[payments["paid_date"] <= cutoff]            # only invoices already paid by the cutoff
    f = pd.DataFrame(index=sorted(recent["customer_id"].unique()))
    f["orders_90d"] = recent.groupby("customer_id").size()
    f["orders_prev_90d"] = previous.groupby("customer_id").size()
    f["revenue_90d"] = recent.groupby("customer_id")["net_value_rub"].sum()
    f["days_since_last"] = (cutoff - recent.groupby("customer_id")["order_date"].max()).dt.days
    f["late_share"] = known.groupby("customer_id")["is_late"].mean()
    f["avg_days_late"] = known.groupby("customer_id")["days_late"].mean()
    f["avg_discount"] = past.groupby("customer_id")["discount_pct"].mean()
    f["sku_count"] = past.groupby("customer_id")["product_id"].nunique()
    f = f.fillna(0)
    f["order_trend"] = f["orders_90d"] / (f["orders_prev_90d"] + 1)
    info = customers.set_index("customer_id").loc[f.index]
    f["tenure_days"] = (cutoff - info["start_date"]).dt.days
    f["net_terms"] = info["net_terms"]
    f["is_chain"], f["is_horeca"] = (info["segment"] == "chain").astype(int), (info["segment"] == "horeca").astype(int)
    future = orders[(orders["order_date"] > cutoff) & (orders["order_date"] <= cutoff + 90 * day)]
    f["churn"] = (~f.index.isin(future["customer_id"])).astype(int)
    f["cutoff"] = cutoff
    return f

cutoffs = pd.date_range("2023-09-30", "2025-09-30", freq="QE")
panel = pd.concat([snapshot(c) for c in cutoffs])
panel.groupby("cutoff")["churn"].agg(customers="size", churned="sum", rate="mean")'''),
    code('''from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

features = [c for c in panel.columns if c not in ("churn", "cutoff")]
is_test = panel["cutoff"] > cutoffs[-3]
train_df, test_df = panel[~is_test], panel[is_test]
models = {"Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(C=0.3, max_iter=2000, class_weight="balanced")),
          "Random forest": RandomForestClassifier(n_estimators=400, min_samples_leaf=8, class_weight="balanced_subsample", random_state=42, n_jobs=-1)}
rows, scores = {}, {}
for name, model in models.items():
    model.fit(train_df[features], train_df["churn"])
    s = scores[name] = model.predict_proba(test_df[features])[:, 1]
    top = np.argsort(-s)[: int(round(len(s) * 0.2))]
    rows[name] = {"ROC AUC": roc_auc_score(test_df["churn"], s), "PR AUC": average_precision_score(test_df["churn"], s),
                  "churn rate in top 20% risk": test_df["churn"].to_numpy()[top].mean(), "share of churners in top 20%": test_df["churn"].to_numpy()[top].sum() / test_df["churn"].sum()}
rows["Baseline (random)"] = {"ROC AUC": 0.5, "PR AUC": test_df["churn"].mean(), "churn rate in top 20% risk": test_df["churn"].mean(), "share of churners in top 20%": 0.2}
result = pd.DataFrame(rows).T
result.round(4).to_json(RESULTS / "churn_model_results.json", orient="index", indent=2)
print(f"Train: {len(train_df)} customer-quarters, test: {len(test_df)} ({int(test_df['churn'].sum())} churned)")
result.round(3)'''),
    code('''best_model = result.drop("Baseline (random)")["ROC AUC"].idxmax()
rng = np.random.default_rng(42)
y, s = test_df["churn"].to_numpy(), scores[best_model]
boot = [roc_auc_score(y[i], s[i]) for i in (rng.integers(0, len(y), len(y)) for _ in range(1000)) if y[i].min() != y[i].max()]
low, high = np.percentile(boot, [2.5, 97.5])
coef = pd.Series(models["Logistic regression"][-1].coef_[0], features).sort_values(key=np.abs, ascending=False).head(8)
save_metrics("churn_model", {"best_model": best_model, "roc_auc": result.loc[best_model, "ROC AUC"], "roc_auc_low": low, "roc_auc_high": high,
    "pr_auc": result.loc[best_model, "PR AUC"], "base_rate": y.mean(), "top20_capture": result.loc[best_model, "share of churners in top 20%"],
    "top20_rate": result.loc[best_model, "churn rate in top 20% risk"], "test_rows": len(y), "test_churned": int(y.sum()), "train_rows": len(train_df)})
pd.DataFrame(coef.rename("weight")).to_csv(RESULTS / "churn_drivers.csv", index_label="feature", lineterminator="\\n")
print(f"{best_model}: ROC AUC {result.loc[best_model, 'ROC AUC']:.3f}, 95% interval {low:.2f}-{high:.2f}")
coef[::-1].plot.barh(color=[ORANGE if v > 0 else BLUE for v in coef[::-1]], title="What raises (orange) and lowers (blue) churn risk, standardised weights"); plt.grid(axis="y", visible=False); plt.show()'''),
]


def main() -> None:
    NB_DIR.mkdir(exist_ok=True)
    for name, cells in NB.items():
        nb = new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3", "language": "python"},
                                                 "language_info": {"name": "python"}})
        for i, cell in enumerate(nb.cells):
            cell["id"] = f"{name[:2]}-{i:02d}"
        ExecutePreprocessor(timeout=600, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(NB_DIR)}})
        for cell in nb.cells:
            cell.metadata.pop("execution", None)
        (NB_DIR / f"{name}.ipynb").write_text(nbformat.writes(nb) + "\n", encoding="utf-8", newline="\n")
        print("executed", name)


if __name__ == "__main__":
    main()
