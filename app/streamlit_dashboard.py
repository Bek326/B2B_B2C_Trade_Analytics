"""Streamlit version of the dashboard.  Run from the project root:  streamlit run app/streamlit_dashboard.py"""
import sys
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import metrics  # noqa: E402

st.set_page_config(page_title="B2B и B2C торговля", page_icon="📦", layout="wide")
BLUE, ORANGE, GRAY = "#257de0", "#f47230", "#8a8a8a"
SEGMENT = {"chain": "Сети", "horeca": "HoReCa", "indie": "Независимые магазины"}
CATEGORY = {"all": "Все категории", "Food": "Продукты", "Cleaning": "Бытовая химия", "Paper goods": "Бумага и канцтовары"}
FEATURE = {"orders_90d": "Заказы за 90 дней", "orders_prev_90d": "Заказы за предыдущие 90 дней", "revenue_90d": "Выручка за 90 дней", "days_since_last": "Дней с последнего заказа",
           "late_share": "Доля поздних оплат", "avg_days_late": "Средняя просрочка", "avg_discount": "Средняя скидка", "sku_count": "Число разных товаров", "order_trend": "Динамика заказов",
           "tenure_days": "Стаж клиента", "net_terms": "Отсрочка платежа", "is_chain": "Сеть", "is_horeca": "HoReCa"}


@st.cache_data(show_spinner="Загружаю данные…")
def load():
    return metrics.load()


def show(fig, height=360, **layout):
    fig.update_layout(height=height, separators=", ", margin=dict(l=0, r=0, t=30, b=0), legend=dict(orientation="h", y=1.12, title=None), **layout)
    st.plotly_chart(fig, width="stretch")


def mln(v):
    return f"{v / 1e6:,.2f}".replace(",", " ").replace(".", ",")


def comma(text):
    return text.replace(".", ",", 1)


def pct(v, digits=1):
    return comma(f"{v * 100:.{digits}f} %")


def delta(now, before, points=False):
    if before is None:
        return None
    return comma(f"{(now - before) * 100:+.1f} п.п." if points else f"{(now / before - 1) * 100:+.1f} %")


data = load()
st.title("B2B и B2C торговля")
st.caption("Синтетические данные дистрибьютора товаров повседневного спроса, 2023–2025. Возвраты B2C исключены.")
left, right = st.columns(2)
period = left.selectbox("Период", metrics.PERIODS, format_func=lambda p: "Всё время" if p == "all" else p)
category = right.selectbox("Категория", ["all", *data["categories"]], format_func=lambda c: CATEGORY.get(c, c))
v = metrics.view(data, period, category)
k, prev = v["kpi"], v["previous"] or {}

cols = st.columns(5)
cols[0].metric("Выручка, млн ₽", mln(k["revenue"]), delta(k["revenue"], prev.get("revenue")))
cols[1].metric("Прибыль, млн ₽", mln(k["profit"]), delta(k["profit"], prev.get("profit")))
cols[2].metric("Маржа", pct(k['margin']), delta(k["margin"], prev.get("margin"), points=True))
cols[3].metric("Средний чек B2B", f"{k['aov_b2b']:,.0f} ₽".replace(",", " "), delta(k["aov_b2b"], prev.get("aov_b2b")))
cols[4].metric("Поздние оплаты", pct(k['late_share']), delta(k["late_share"], prev.get("late_share"), points=True), delta_color="inverse")

sales, products, payments, models = st.tabs(["Каналы и сегменты", "Товары: ABC и XYZ", "Оплата", "Прогноз и отток"])
with sales:
    m = v["months"]
    fig = go.Figure([go.Scatter(x=m["labels"], y=[r / 1e3 for r in m[f"revenue_{c.lower()}"]], name=c, line=dict(color=color, width=2)) for c, color in (("B2B", BLUE), ("B2C", ORANGE))])
    st.subheader("Выручка по месяцам, тыс. ₽")
    show(fig, yaxis_rangemode="tozero", hovermode="x unified", xaxis_tickformat="%m.%Y", yaxis_hoverformat=",.0f")
    st.subheader("Сегменты B2B: доля в выручке и в прибыли")
    seg = pd.DataFrame(v["segments"]).assign(segment=lambda d: d["segment"].map(SEGMENT))
    fig = go.Figure([go.Bar(y=seg["segment"], x=seg[c], name=n, orientation="h", marker_color=color, texttemplate="%{x:.0%}") for c, n, color in (("revenue_share", "Выручка", BLUE), ("profit_share", "Прибыль", ORANGE))])
    show(fig, 300, xaxis_tickformat=".0%", yaxis_autorange="reversed")
with products:
    a, b = st.columns(2)
    a.subheader("Топ-10 товаров по прибыли, тыс. ₽")
    top = pd.DataFrame(v["top"]).assign(profit=lambda d: d["profit"] / 1e3)
    with a:
        show(px.bar(top, x="profit", y="name", orientation="h", hover_data=["category", "margin", "cls"], color_discrete_sequence=[BLUE]), 420, yaxis_autorange="reversed", yaxis_title=None, xaxis_title=None)
    b.subheader("Матрица ABC / XYZ: число товаров")
    grid = pd.DataFrame(v["matrix"]).pivot(index="abc", columns="xyz", values="sku")
    with b:
        show(px.imshow(grid, text_auto=True, color_continuous_scale="Blues", aspect="auto"), 420, coloraxis_showscale=False, xaxis_title="Стабильность спроса", yaxis_title="Вклад в прибыль")
    st.caption("A: первые 80 % прибыли, B: следующие 15 %, C: последние 5 %. X: коэффициент вариации спроса до 0,5, Y: до 1, Z: выше.")
with payments:
    a, b = st.columns(2)
    terms = pd.DataFrame(v["terms"])
    a.subheader("Фактический срок оплаты против договора, дней")
    fig = go.Figure([go.Bar(x=terms["terms"].astype(str) + " дней", y=terms["days"], name="Факт", marker_color=BLUE, texttemplate="%{y:.0f}"),
                     go.Scatter(x=terms["terms"].astype(str) + " дней", y=terms["terms"], name="По договору", mode="markers", marker=dict(symbol="line-ew", size=60, line=dict(width=3, color=GRAY)))])
    with a:
        show(fig)
    b.subheader("Доля поздних оплат по сегментам")
    late = pd.DataFrame(v["late"]).assign(segment=lambda d: d["segment"].map(SEGMENT)).pivot(index="segment", columns="terms", values="late")
    with b:
        show(px.imshow(late, text_auto=".0%", color_continuous_scale="Blues", aspect="auto"), coloraxis_showscale=False, xaxis=dict(title="Отсрочка, дней", type="category"), yaxis_title=None)
with models:
    st.caption("Фильтры на этот раздел не действуют: модели обучены на всех данных.")
    f, r = data["forecast"], data["results"]
    st.subheader("Прогноз выручки на 6 месяцев, тыс. ₽")
    show(go.Figure([go.Scatter(x=f["month"], y=f["actual"] / 1e3, name="Факт", line=dict(color=BLUE, width=2)), go.Scatter(x=f["month"], y=f["backtest"] / 1e3, name="Проверка на прошлом", line=dict(color=ORANGE, width=2)),
                    go.Scatter(x=f["month"], y=f["forecast"] / 1e3, name="Прогноз", line=dict(color=ORANGE, width=2, dash="dash"))]), yaxis_rangemode="tozero", hovermode="x unified", xaxis_tickformat="%m.%Y", yaxis_hoverformat=",.0f")
    st.write(f"Модель {r['forecast']['best_model']}, средняя ошибка {pct(r['forecast']['best_mape_pct'] / 100)} на {r['forecast']['windows']} проверочных окнах.")
    c = r["churn_model"]
    st.subheader("Кто перестанет заказывать в ближайшие 90 дней")
    cols = st.columns(3)
    cols[0].metric("ROC AUC", comma(f"{c['roc_auc']:.2f}"), help=f"95 % интервал {comma(format(c['roc_auc_low'], '.2f'))}–{comma(format(c['roc_auc_high'], '.2f'))}")
    cols[1].metric("Уходит в среднем", pct(c['base_rate']))
    cols[2].metric("Найдено в 20 % самых рискованных", pct(c['top20_capture'], 0))
    drivers = data["drivers"].assign(feature=lambda d: d["feature"].map(FEATURE).fillna(d["feature"]))
    show(px.bar(drivers, x="weight", y="feature", orientation="h", color=drivers["weight"] > 0, color_discrete_map={True: ORANGE, False: BLUE}), showlegend=False, yaxis_autorange="reversed", yaxis_title=None, xaxis_title="Вес в логистической регрессии: справа повышает риск, слева снижает")
