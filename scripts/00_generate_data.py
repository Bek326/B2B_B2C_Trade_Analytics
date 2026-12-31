#!/usr/bin/env python3
"""Synthetic dataset for the B2B + B2C FMCG distributor project (seed=42).

Every run produces byte-identical files in data/:
  products.csv       50 SKU: cost, wholesale price (B2B) and retail price (B2C)
  b2b_customers.csv  200 wholesale customers: segment, payment terms, credit limit
  b2b_orders.csv     wholesale orders, 2023-01-01 .. 2025-12-31 (one SKU per order)
  b2b_payments.csv   one payment per B2B order (payment export dated 2026-06-30)
  b2c_customers.csv  retail customers: acquisition source and preferred channel
  b2c_orders.csv     web / app orders (one SKU per order)

Built-in patterns the analysis is expected to find:
  - chains buy the most but get the largest discounts and the longest terms;
  - a minority of customers pays late systematically, and late payers churn more often;
  - orders thin out in the last months before a customer leaves;
  - demand is seasonal: drinks peak in summer, household goods in December;
  - campaign traffic comes back less often than organic, app users more often than web.
"""
from pathlib import Path

import numpy as np
import pandas as pd

SEED = 42
rng = np.random.default_rng(SEED)
DATA = Path(__file__).resolve().parents[1] / "data"

START, END = pd.Timestamp("2023-01-01"), pd.Timestamp("2025-12-31")
MONTHS = pd.period_range(START, END, freq="M")
N_MONTHS = len(MONTHS)

# (category, sub_category, SKU count, median unit cost, seasonal profile)
CATALOG = [
    ("Food", "Drinks", 8, 48, "summer"),
    ("Food", "Grocery", 9, 74, "flat"),
    ("Food", "Snacks", 7, 58, "flat"),
    ("Cleaning", "Detergents", 8, 165, "winter"),
    ("Cleaning", "Soap", 7, 62, "flat"),
    ("Paper goods", "Tissue", 6, 92, "winter"),
    ("Paper goods", "Stationery", 5, 55, "school"),
]
SEASON = {
    "flat":   [0.96, 0.95, 0.98, 1.00, 1.00, 0.98, 0.97, 0.98, 1.00, 1.02, 1.05, 1.11],
    "summer": [0.65, 0.68, 0.80, 0.98, 1.22, 1.45, 1.55, 1.42, 1.05, 0.80, 0.68, 0.72],
    "winter": [0.90, 0.88, 0.92, 0.94, 0.92, 0.90, 0.90, 0.94, 1.02, 1.10, 1.22, 1.36],
    "school": [0.90, 0.80, 0.78, 0.78, 0.75, 0.72, 0.95, 1.95, 1.65, 0.95, 0.85, 0.92],
}
B2B_SEASON = [0.82, 0.88, 0.98, 1.00, 1.02, 1.00, 0.97, 1.00, 1.04, 1.06, 1.14, 1.26]
B2C_SEASON = [0.86, 0.90, 1.00, 0.97, 0.96, 0.94, 0.92, 0.98, 1.02, 1.05, 1.22, 1.38]

CITIES = [("Moscow", "Central"), ("Tula", "Central"), ("Saint Petersburg", "North-West"),
          ("Kaliningrad", "North-West"), ("Kazan", "Volga"), ("Samara", "Volga"),
          ("Yekaterinburg", "Ural"), ("Chelyabinsk", "Ural"), ("Novosibirsk", "Siberia"),
          ("Krasnodar", "South")]
CITY_P = [0.24, 0.06, 0.15, 0.04, 0.11, 0.10, 0.10, 0.06, 0.07, 0.07]

SEGMENTS = {  # share, orders/month, median qty, discount range %, P(terms 30/60/90), P(pay_type 0/1/2)
    "chain":  dict(p=0.25, rate=1.55, qty=66, disc=(8, 15), terms=(0.10, 0.45, 0.45), pay=(0.50, 0.30, 0.20)),
    "horeca": dict(p=0.30, rate=1.05, qty=34, disc=(4, 9),  terms=(0.40, 0.45, 0.15), pay=(0.58, 0.27, 0.15)),
    "indie":  dict(p=0.45, rate=0.80, qty=21, disc=(0, 5),  terms=(0.65, 0.30, 0.05), pay=(0.68, 0.22, 0.10)),
}


def make_products() -> pd.DataFrame:
    rows = []
    for category, sub, n, cost_median, _ in CATALOG:
        for k in range(1, n + 1):
            cost = round(float(cost_median * rng.lognormal(0, 0.38)), 2)
            wholesale = round(cost * float(rng.uniform(1.04, 1.52)), 2)
            retail = round(wholesale * float(rng.uniform(1.22, 1.48)), 2)
            rows.append([f"{sub} {k:02d}", category, sub, cost, wholesale, retail])
    df = pd.DataFrame(rows, columns=["name", "category", "sub_category", "cost_rub",
                                     "wholesale_price_rub", "retail_price_rub"])
    df.insert(0, "product_id", [f"P{i:03d}" for i in range(1, len(df) + 1)])
    df["margin_pct"] = (100 * (1 - df["cost_rub"] / df["wholesale_price_rub"])).round(1)
    df["margin_band"] = pd.cut(df["margin_pct"], [-np.inf, 12, 24, np.inf],
                               labels=["Low", "Medium", "High"]).astype(str)
    return df


def sku_picker(products: pd.DataFrame):
    """Return pick(calendar_month, n) -> product indices; popularity is Zipf-like and seasonal."""
    profile = {sub: p for _, sub, _, _, p in CATALOG}
    popularity = 1 / (rng.permutation(len(products)) + 3.0) ** 0.85
    weights = np.array([[popularity[i] * SEASON[profile[s]][m] for i, s in enumerate(products["sub_category"])]
                        for m in range(12)])
    weights /= weights.sum(axis=1, keepdims=True)
    return lambda month, n: rng.choice(len(products), size=n, p=weights[month - 1])


def random_days(period: pd.Period, n: int) -> pd.DatetimeIndex:
    return period.start_time.normalize() + pd.to_timedelta(rng.integers(0, period.days_in_month, n), unit="D")


def make_b2b_customers(n: int = 200) -> pd.DataFrame:
    names = list(SEGMENTS)
    segment = rng.choice(names, size=n, p=[SEGMENTS[s]["p"] for s in names])
    city = rng.choice(len(CITIES), size=n, p=CITY_P)
    rows = []
    for i in range(n):
        cfg = SEGMENTS[segment[i]]
        if rng.random() < 0.72:   # already a customer when the period starts
            start = START - pd.Timedelta(days=int(rng.integers(30, 900)))
        else:                     # signed during the period
            start = START + pd.Timedelta(days=int(rng.integers(0, 850)))
        pay_type = int(rng.choice(3, p=cfg["pay"]))
        limit = {"chain": (400, 2500), "horeca": (150, 900), "indie": (50, 400)}[segment[i]]
        rows.append([f"CUST{i + 1:04d}", f"Customer {i + 1:03d}", *CITIES[city[i]], segment[i],
                     int(rng.choice([30, 60, 90], p=cfg["terms"])), int(rng.integers(*limit)) * 1000,
                     start.date(), bool(pay_type == 0 and rng.random() < 0.30), pay_type])
    return pd.DataFrame(rows, columns=["customer_id", "name", "city", "region", "segment", "net_terms",
                                       "credit_limit_rub", "start_date", "fast_payer", "pay_type"])


def make_b2b_orders(customers: pd.DataFrame, products: pd.DataFrame, pick) -> pd.DataFrame:
    price, cost = products["wholesale_price_rub"].to_numpy(), products["cost_rub"].to_numpy()
    parts = []
    for c in customers.itertuples():
        cfg = SEGMENTS[c.segment]
        base_rate = cfg["rate"] * rng.gamma(6, 1 / 6)
        hazard = [0.006, 0.014, 0.034][c.pay_type]     # monthly probability of leaving
        discount = rng.uniform(*cfg["disc"])
        first = max(0, (pd.Timestamp(c.start_date).to_period("M") - MONTHS[0]).n)
        leave = first + int(rng.geometric(hazard)) + 2
        for m in range(first, min(leave, N_MONTHS)):
            fade = {1: 0.40, 2: 0.60, 3: 0.80}.get(leave - m, 1.0)
            lam = base_rate * B2B_SEASON[m % 12] * (1 + 0.08 * m / 12) * fade
            n = int(rng.poisson(lam))
            if n == 0:
                continue
            idx = pick(m % 12 + 1, n)
            qty = np.maximum(1, np.round(cfg["qty"] * rng.lognormal(0, 0.45, n))).astype(int)
            disc = np.clip(np.round(discount + rng.normal(0, 1.2, n), 1), 0, 20)
            dates = random_days(MONTHS[m], n)
            keep = dates >= pd.Timestamp(c.start_date)
            gross = np.round(price[idx] * qty, 2)
            parts.append(pd.DataFrame({
                "customer_id": c.customer_id, "order_date": dates,
                "product_id": products["product_id"].to_numpy()[idx], "qty": qty, "discount_pct": disc,
                "gross_value_rub": gross, "net_value_rub": np.round(gross * (1 - disc / 100), 2),
                "cost_value_rub": np.round(cost[idx] * qty, 2)})[keep])
    df = pd.concat(parts, ignore_index=True).sort_values(["order_date", "customer_id", "product_id"], kind="stable")
    df = df.reset_index(drop=True)
    df.insert(0, "order_id", [f"B2B{i:05d}" for i in range(1, len(df) + 1)])
    return df


def make_b2b_payments(orders: pd.DataFrame, customers: pd.DataFrame) -> pd.DataFrame:
    o = orders.merge(customers[["customer_id", "net_terms", "fast_payer", "pay_type"]], on="customer_id")
    n = len(o)
    early = o["fast_payer"].to_numpy() & (rng.random(n) < 0.70)
    shift = rng.normal(np.array([-4.0, 9.0, 27.0])[o["pay_type"]], np.array([4.0, 7.0, 13.0])[o["pay_type"]])
    days = np.maximum(3, np.round(o["net_terms"] + shift)).astype(int)
    days = np.where(early, rng.integers(4, 13, n), days)
    return pd.DataFrame({
        "payment_id": [f"PAY{i:05d}" for i in range(1, n + 1)],
        "order_id": o["order_id"], "customer_id": o["customer_id"], "invoice_date": o["order_date"],
        "terms_days": o["net_terms"],
        "amount_rub": np.round(o["net_value_rub"] * np.where(early, 0.98, 1.0), 2),
        "early_discount": early, "paid_date": o["order_date"] + pd.to_timedelta(days, unit="D")})


def make_b2c(products: pd.DataFrame, pick, n: int = 4200) -> tuple[pd.DataFrame, pd.DataFrame]:
    price, cost = products["retail_price_rub"].to_numpy(), products["cost_rub"].to_numpy()
    growth = np.array([B2C_SEASON[m % 12] * (1 + 0.30 * m / 12) for m in range(N_MONTHS)])
    first = rng.choice(N_MONTHS, size=n, p=growth / growth.sum())
    source = rng.choice(["organic", "campaign"], size=n, p=[0.58, 0.42])
    channel = rng.choice(["web", "app"], size=n, p=[0.60, 0.40])
    customers = pd.DataFrame({"customer_id": [f"RET{i:05d}" for i in range(1, n + 1)],
                              "acquisition": source, "channel": channel})
    parts = []
    for i in range(n):
        base = (0.26 if source[i] == "organic" else 0.15) * (1.30 if channel[i] == "app" else 1.0)
        months = [first[i]] + [m for m in range(first[i] + 1, N_MONTHS)
                               if rng.random() < base * (m - first[i]) ** -0.42 * B2C_SEASON[m % 12]]
        idx = np.concatenate([pick(m % 12 + 1, 1) for m in months])
        k = len(months)
        qty = 1 + rng.poisson(3.1, k)
        disc = (rng.integers(8, 19, k) if source[i] == "campaign" else rng.integers(0, 7, k)).astype(float)
        ts = pd.DatetimeIndex([random_days(MONTHS[m], 1)[0] for m in months]) + pd.to_timedelta(
            np.clip(rng.normal(15.5, 4.2, k), 0, 23.98), unit="h").floor("s")
        parts.append(pd.DataFrame({
            "customer_id": customers["customer_id"][i], "order_ts": ts, "channel": channel[i],
            "acquisition": source[i], "product_id": products["product_id"].to_numpy()[idx], "qty": qty,
            "price_rub": price[idx], "discount_pct": disc,
            "amount_rub": np.round(price[idx] * qty * (1 - disc / 100), 2),
            "cost_value_rub": np.round(cost[idx] * qty, 2),
            "returned": rng.random(k) < (0.055 if channel[i] == "web" else 0.032)}))
    df = pd.concat(parts, ignore_index=True).sort_values(["order_ts", "customer_id"], kind="stable").reset_index(drop=True)
    df.insert(0, "order_id", [f"B2C{i:05d}" for i in range(1, len(df) + 1)])
    df.insert(2, "order_date", df["order_ts"].dt.normalize())
    return customers, df


def main() -> None:
    DATA.mkdir(parents=True, exist_ok=True)
    products = make_products()
    pick = sku_picker(products)
    customers = make_b2b_customers()
    orders = make_b2b_orders(customers, products, pick)
    payments = make_b2b_payments(orders, customers)
    retail_customers, retail_orders = make_b2c(products, pick)
    for name, df in {"products": products, "b2b_customers": customers, "b2b_orders": orders,
                     "b2b_payments": payments, "b2c_customers": retail_customers,
                     "b2c_orders": retail_orders}.items():
        df.to_csv(DATA / f"{name}.csv", index=False, lineterminator="\n")
        print(f"{name:14s} {len(df):>6,} rows")


if __name__ == "__main__":
    main()
