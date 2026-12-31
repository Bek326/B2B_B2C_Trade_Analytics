// Power Query (M): B2B_B2C_Trade_Analytics
//
// 1. Главная > Преобразование данных > Управление параметрами > Создать параметр.
//    Имя: ProjectFolder, тип: Текст, значение: полный путь к папке проекта без обратной черты в конце.
// 2. Для каждого блока ниже: Создать источник > Пустой запрос > Расширенный редактор,
//    вставьте блок целиком и назовите запрос так, как написано после "---".

// --- b2b_orders: оптовые заказы
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\processed\b2b_orders_enriched.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"order_id", type text},
        {"customer_id", type text},
        {"order_date", type date},
        {"product_id", type text},
        {"qty", Int64.Type},
        {"discount_pct", type number},
        {"gross_value_rub", type number},
        {"net_value_rub", type number},
        {"cost_value_rub", type number},
        {"segment", type text},
        {"region", type text},
        {"category", type text},
        {"sub_category", type text},
        {"gross_profit_rub", type number},
        {"month", type text}
    }, "en-US")
in
    Typed

// --- b2c_orders: розничные заказы
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\processed\b2c_orders_processed.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"order_id", type text},
        {"customer_id", type text},
        {"order_date", type date},
        {"order_ts", type datetime},
        {"channel", type text},
        {"acquisition", type text},
        {"product_id", type text},
        {"qty", Int64.Type},
        {"price_rub", type number},
        {"discount_pct", type number},
        {"amount_rub", type number},
        {"cost_value_rub", type number},
        {"returned", type logical},
        {"category", type text},
        {"sub_category", type text},
        {"net_revenue_rub", type number},
        {"gross_profit_rub", type number},
        {"month", type text}
    }, "en-US")
in
    Typed

// --- b2b_payments: оплаты по счетам
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\processed\b2b_payments_enriched.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"payment_id", type text},
        {"order_id", type text},
        {"customer_id", type text},
        {"invoice_date", type date},
        {"terms_days", Int64.Type},
        {"amount_rub", type number},
        {"early_discount", type logical},
        {"paid_date", type date},
        {"segment", type text},
        {"category", type text},
        {"days_to_pay", Int64.Type},
        {"days_late", Int64.Type},
        {"is_late", type logical},
        {"month", type text}
    }, "en-US")
in
    Typed

// --- b2b_customers: оптовые клиенты
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\processed\b2b_customers_dso.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"customer_id", type text},
        {"name", type text},
        {"city", type text},
        {"region", type text},
        {"segment", type text},
        {"net_terms", Int64.Type},
        {"credit_limit_rub", type number},
        {"start_date", type date},
        {"fast_payer", type logical},
        {"pay_type", Int64.Type},
        {"orders_count", type number},
        {"revenue_rub", type number},
        {"gross_profit_rub", type number},
        {"last_order", type date},
        {"avg_days_to_pay", type number},
        {"late_share", type number},
        {"days_since_last", type number},
        {"churn_flag", type logical}
    }, "en-US")
in
    Typed

// --- products: товары с классами ABC и XYZ
let
    Source = Csv.Document(File.Contents(ProjectFolder & "\data\processed\sku_abc_xyz.csv"), [Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]),
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Typed = Table.TransformColumnTypes(Headers, {
        {"product_id", type text},
        {"name", type text},
        {"category", type text},
        {"sub_category", type text},
        {"cost_rub", type number},
        {"wholesale_price_rub", type number},
        {"retail_price_rub", type number},
        {"margin_pct", type number},
        {"margin_band", type text},
        {"revenue_rub", type number},
        {"gross_profit_rub", type number},
        {"units", Int64.Type},
        {"realized_margin_pct", type number},
        {"cum_profit_share", type number},
        {"abc_class", type text},
        {"demand_cv", type number},
        {"xyz_class", type text}
    }, "en-US")
in
    Typed

// --- dim_date: календарь
let
    StartDate = #date(2023, 1, 1),
    EndDate = #date(2026, 6, 30),
    Days = List.Dates(StartDate, Duration.Days(EndDate - StartDate) + 1, #duration(1, 0, 0, 0)),
    Source = Table.FromList(Days, Splitter.SplitByNothing(), {"date"}),
    Typed = Table.TransformColumnTypes(Source, {{"date", type date}}),
    Year = Table.AddColumn(Typed, "year", each Date.Year([date]), Int64.Type),
    Quarter = Table.AddColumn(Year, "quarter", each Date.QuarterOfYear([date]), Int64.Type),
    MonthNumber = Table.AddColumn(Quarter, "month_number", each Date.Month([date]), Int64.Type),
    MonthStart = Table.AddColumn(MonthNumber, "month_start", each Date.StartOfMonth([date]), type date),
    Weekend = Table.AddColumn(MonthStart, "is_weekend", each Date.DayOfWeek([date], Day.Monday) >= 5, type logical)
in
    Weekend
