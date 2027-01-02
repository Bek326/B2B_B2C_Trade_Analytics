#!/usr/bin/env python3
"""Build docs/index.html (English) and docs/ru.html (Russian).  Run after the notebooks:  python scripts/build_dashboard.py"""
import metrics
from dashboard_en import WORDS
from page_builder import build, num, num_en

d = metrics.load()
r = d["results"]
ch, seg, pay, abc, link = r["channels"], r["segments"], r["payments"], r["abc_xyz"], r["churn_vs_payment"]
insights = [
    (f"Опт даёт {num(ch['b2b_share_of_revenue_pct'])} % выручки, но {num(ch['b2b_share_of_gross_profit_pct'])} % прибыли",
     f"Маржа опта {num(ch['b2b_margin_pct'], 1)} % против {num(ch['b2c_margin_pct'], 1)} % в рознице.",
     "Что делать: считать цель по каналам в прибыли, а не в выручке."),
    ("Сети покупают больше всех, но дают меньше всего прибыли с рубля",
     f"{num(seg['chain_revenue_share_pct'])} % выручки опта, {num(seg['chain_profit_share_pct'])} % прибыли. Средняя скидка сети {num(seg['chain_discount'], 1)} %, магазина {num(seg['indie_discount'], 1)} %.",
     "Что делать: привязать скидку сетей к объёму и сроку оплаты."),
    (f"Поздно приходит {num(100 * pay['late_share'])} % оплат",
     f"В среднем на {num(pay['avg_days_late'])} дней позже срока. Клиенты, которые чаще опаздывают, перестают заказывать в {num(100 * link['churn_mostly_late'])} % случаев, остальные в {num(100 * link['churn_on_time'])} %.",
     "Что делать: две просрочки подряд считать сигналом для менеджера."),
    (f"10 товаров из 50 дают {num(abc['top10_profit_share_pct'])} % прибыли",
     f"{abc['C_skus']} товаров класса C вместе приносят {num(abc['C_profit_share_pct'], 1)} %.",
     "Что делать: держать запас по классу A, пересмотреть цены или ассортимент класса C."),
]
insights_en = [
    (f"Wholesale brings in {num_en(ch['b2b_share_of_revenue_pct'])}% of revenue but {num_en(ch['b2b_share_of_gross_profit_pct'])}% of profit",
     f"Wholesale margin is {num_en(ch['b2b_margin_pct'], 1)}% versus {num_en(ch['b2c_margin_pct'], 1)}% in retail.",
     "What to do: set channel targets in profit, not revenue."),
    ("Retail chains buy the most but earn the least profit per ruble of sales",
     f"{num_en(seg['chain_revenue_share_pct'])}% of wholesale revenue, {num_en(seg['chain_profit_share_pct'])}% of its profit. The average discount is {num_en(seg['chain_discount'], 1)}% for chains and {num_en(seg['indie_discount'], 1)}% for shops.",
     "What to do: tie the chains' discount to order volume and payment time."),
    (f"{num_en(100 * pay['late_share'])}% of payments arrive late",
     f"They are {num_en(pay['avg_days_late'])} days late on average. {num_en(100 * link['churn_mostly_late'])}% of customers who often pay late stop ordering, versus {num_en(100 * link['churn_on_time'])}% of the rest.",
     "What to do: treat two late payments in a row as an alert for the account manager."),
    (f"10 of 50 products bring in {num_en(abc['top10_profit_share_pct'])}% of profit",
     f"The {abc['C_skus']} class C products together bring in {num_en(abc['C_profit_share_pct'], 1)}%.",
     "What to do: keep class A in stock, and review prices or the range in class C."),
]
views = {f"{p}|{c}": metrics.view(d, p, c) for p in metrics.PERIODS for c in ["all", *d["categories"]]}
build({"views": views, "results": r, "forecast": d["forecast"].to_dict("records"), "drivers": d["drivers"].to_dict("records")}, insights, insights_en, WORDS)
