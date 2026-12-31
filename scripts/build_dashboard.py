#!/usr/bin/env python3
"""Build docs/index.html.  Run after the notebooks:  python scripts/build_dashboard.py"""
import metrics
from page_builder import build, num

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
views = {f"{p}|{c}": metrics.view(d, p, c) for p in metrics.PERIODS for c in ["all", *d["categories"]]}
build({"views": views, "results": r, "forecast": d["forecast"].to_dict("records"), "drivers": d["drivers"].to_dict("records")}, insights)
