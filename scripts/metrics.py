"""Metrics for one dashboard selection. Shared by the HTML dashboard and the Streamlit app."""
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
PERIODS = ["all", "2025", "2024", "2023"]
SEGMENTS = ["chain", "horeca", "indie"]
TERMS = [30, 60, 90]


def load() -> dict:
    data = ROOT / "data"
    products = pd.read_csv(data / "products.csv")
    customers = pd.read_csv(data / "b2b_customers.csv")
    b2b = pd.read_csv(data / "b2b_orders.csv", parse_dates=["order_date"]).merge(customers[["customer_id", "segment"]], on="customer_id")
    b2c = pd.read_csv(data / "b2c_orders.csv", parse_dates=["order_date"])
    b2c = b2c[~b2c["returned"]]                       # a returned order brings neither revenue nor profit
    sales = pd.concat([
        b2b.assign(sales_channel="B2B", revenue=b2b["net_value_rub"])[["sales_channel", "segment", "order_date", "product_id", "qty", "discount_pct", "revenue", "cost_value_rub"]],
        b2c.assign(sales_channel="B2C", revenue=b2c["amount_rub"])[["sales_channel", "order_date", "product_id", "qty", "discount_pct", "revenue", "cost_value_rub"]],
    ], ignore_index=True).merge(products[["product_id", "name", "category"]], on="product_id")
    sales["profit"] = sales["revenue"] - sales["cost_value_rub"]
    sales["month"] = sales["order_date"].dt.strftime("%Y-%m")
    pay = pd.read_csv(data / "b2b_payments.csv", parse_dates=["invoice_date", "paid_date"]).merge(
        b2b[["order_id", "segment", "product_id"]], on="order_id").merge(products[["product_id", "category"]], on="product_id")
    pay["days"] = (pay["paid_date"] - pay["invoice_date"]).dt.days
    pay["late"] = pay["days"] > pay["terms_days"]
    pay["month"] = pay["invoice_date"].dt.strftime("%Y-%m")
    return {"sales": sales, "payments": pay, "categories": sorted(products["category"].unique()),
            "results": json.loads((ROOT / "results" / "metrics.json").read_text(encoding="utf-8")),
            "forecast": pd.read_csv(ROOT / "results" / "revenue_forecast.csv"), "drivers": pd.read_csv(ROOT / "results" / "churn_drivers.csv")}


def _select(df: pd.DataFrame, period: str, category: str) -> pd.DataFrame:
    if period != "all":
        df = df[df["month"].str.startswith(period)]
    return df if category == "all" else df[df["category"] == category]


def _kpi(s: pd.DataFrame, p: pd.DataFrame) -> dict:
    check = s.groupby("sales_channel")["revenue"].mean()
    return {"revenue": s["revenue"].sum(), "profit": s["profit"].sum(), "margin": s["profit"].sum() / s["revenue"].sum(), "orders": len(s),
            "aov_b2b": check["B2B"], "aov_b2c": check["B2C"], "late_share": p["late"].mean(), "late_amount": p.loc[p["late"], "amount_rub"].sum()}


def view(d: dict, period: str = "all", category: str = "all") -> dict:
    s, p = _select(d["sales"], period, category), _select(d["payments"], period, category)
    previous = str(int(period) - 1) if period != "all" else None
    out = {"kpi": _kpi(s, p), "previous": None}
    if previous in PERIODS:
        out["previous"] = _kpi(_select(d["sales"], previous, category), _select(d["payments"], previous, category))

    monthly = s.pivot_table(index="month", columns="sales_channel", values=["revenue", "profit"], aggfunc="sum", fill_value=0)
    out["months"] = {"labels": list(monthly.index), **{f"{m}_{c.lower()}": monthly[m][c].tolist() for m in ("revenue", "profit") for c in ("B2B", "B2C")}}

    b2b = s[s["sales_channel"] == "B2B"]
    g = b2b.groupby("segment").agg(revenue=("revenue", "sum"), profit=("profit", "sum"), discount=("discount_pct", "mean"), orders=("qty", "size")).reindex(SEGMENTS)
    out["segments"] = [{"segment": k, "revenue_share": r.revenue / g["revenue"].sum(), "profit_share": r.profit / g["profit"].sum(),
                        "margin": r.profit / r.revenue, "discount": r.discount / 100, "orders": int(r.orders)} for k, r in g.iterrows()]

    sku = s.groupby(["product_id", "name", "category"], as_index=False).agg(revenue=("revenue", "sum"), profit=("profit", "sum")).sort_values("profit", ascending=False)
    before = (sku["profit"].cumsum() / sku["profit"].sum()).shift(fill_value=0)
    units = s.pivot_table(index="product_id", columns="month", values="qty", aggfunc="sum", fill_value=0)
    sku["cv"] = sku["product_id"].map(units.std(axis=1) / units.mean(axis=1))
    sku["abc"] = np.select([before < 0.80, before < 0.95], ["A", "B"], "C")
    sku["xyz"] = np.select([sku["cv"] <= 0.5, sku["cv"] <= 1.0], ["X", "Y"], "Z")
    out["top"] = [{"name": r.name_, "category": r.category, "profit": r.profit, "margin": r.profit / r.revenue, "cls": r.abc + r.xyz}
                  for r in sku.rename(columns={"name": "name_"}).head(10).itertuples()]
    out["top_share"], out["sku_count"] = sku["profit"].head(10).sum() / sku["profit"].sum(), len(sku)
    out["matrix"] = [{"abc": a, "xyz": x, "sku": int(len(c)), "share": c["profit"].sum() / sku["profit"].sum(), "names": c["name"].tolist()[:6]}
                     for a in "ABC" for x in "XYZ" for c in [sku[(sku["abc"] == a) & (sku["xyz"] == x)]]]

    out["terms"] = [{"terms": t, "days": c["days"].mean(), "p90": c["days"].quantile(0.9), "late": c["late"].mean(), "invoices": len(c)}
                    for t in TERMS for c in [p[p["terms_days"] == t]] if len(c)]
    out["late"] = [{"segment": g_, "terms": t, "invoices": len(c), "late": c["late"].mean() if len(c) else None}
                   for g_ in SEGMENTS for t in TERMS for c in [p[(p["segment"] == g_) & (p["terms_days"] == t)]]]
    return out
