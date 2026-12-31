"""Builds Tableau/B2B_B2C_Trade_Analytics.twb and .twbx. Run after 00_generate_data.py."""
import metrics
from tableau_builder import BLUE, ORANGE, Sheet, Source, build

d = metrics.load()
SEGMENT = {"chain": "Сети", "horeca": "HoReCa", "indie": "Магазины"}
sales, pay = d["sales"], d["payments"]
sales["segment"] = sales["segment"].map(SEGMENT).fillna("Розница")
pay["segment"] = pay["segment"].map(SEGMENT)
for df in (sales, pay):
    df["month"] = df["month"] + "-01"

cube = sales.groupby(["month", "sales_channel", "segment", "category", "name"], as_index=False).agg(orders=("qty", "size"), revenue=("revenue", "sum"), profit=("profit", "sum")).round(2)
bills = pay.groupby(["month", "segment", "terms_days"], as_index=False).agg(invoices=("late", "size"), late=("late", "sum"), amount=("amount_rub", "sum")).round(2)

S = Source("sales", "Продажи", cube, {
    "month": ("date", "Месяц", ""), "sales_channel": ("string", "Канал", ""), "segment": ("string", "Сегмент", ""), "category": ("string", "Категория", ""), "name": ("string", "Товар", ""),
    "orders": ("integer", "Заказы", "n#,##0"), "revenue": ("real", "Выручка", "n#,##0"), "profit": ("real", "Валовая прибыль", "n#,##0")},
    {"margin": ("SUM([profit])/SUM([revenue])", "Маржа", "p0.0%")}, colors={"sales_channel": {"B2B": BLUE, "B2C": ORANGE}})
P = Source("payments", "Оплаты", bills, {
    "month": ("date", "Месяц", ""), "segment": ("string", "Сегмент", ""), "terms_days": ("integer", "Отсрочка, дней", ""),
    "invoices": ("integer", "Счета", "n#,##0"), "late": ("integer", "Поздние", "n#,##0"), "amount": ("real", "Сумма", "n#,##0")},
    {"late_rate": ("SUM([late])/SUM([invoices])", "Доля поздних оплат", "p0.0%")}, dimensions=["terms_days"])

F = ["sales_channel", "category"]
build("B2B_B2C_Trade_Analytics", "B2B и B2C торговля: где компания зарабатывает", [
    Sheet("Валовая прибыль по месяцам, ₽", S, "Area", ["sum:profit"], ["tmn:month"], color="none:sales_channel", filters=F),
    Sheet("Маржа по сегментам", S, "Bar", ["none:segment"], ["usr:margin"], label="usr:margin", sort=("none:segment", "usr:margin"), filters=F),
    Sheet("Топ-10 товаров по валовой прибыли, ₽", S, "Bar", ["none:name"], ["sum:profit"], label="sum:profit", sort=("none:name", "sum:profit"), filters=F, top=10),
    Sheet("Доля поздних оплат: сегмент и отсрочка", P, "Square", ["none:segment"], ["none:terms_days"], color="usr:late_rate", label="usr:late_rate"),
], F)
