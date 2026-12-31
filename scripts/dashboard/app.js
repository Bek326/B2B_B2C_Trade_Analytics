'use strict';
const D = JSON.parse(byId('data').textContent);
const SEG = { chain: 'Сети', horeca: 'HoReCa', indie: 'Магазины' };
const CAT = { Food: 'Продукты', Cleaning: 'Бытовая химия', 'Paper goods': 'Бумага и канцтовары' };
const BLUE = 'var(--c1)', ORANGE = 'var(--c2)', p0 = fmt.pct(0), p1 = fmt.pct(1), CH = [['B2B', BLUE], ['B2C', ORANGE]];

function render() {
  const period = byId('f-period').value, v = D.views[`${period}|${byId('f-category').value}`], k = v.kpi, b = v.previous || {}, m = v.months;
  kpis([
    { label: 'Выручка', value: fmt.rub(k.revenue), now: k.revenue, before: b.revenue, goodUp: true, hint: 'B2B и B2C вместе' },
    { label: 'Валовая прибыль', value: fmt.rub(k.profit), now: k.profit, before: b.profit, goodUp: true, hint: 'выручка минус себестоимость' },
    { label: 'Маржа', value: p1(k.margin), now: k.margin, before: b.margin, points: true, goodUp: true, hint: 'прибыль к выручке' },
    { label: 'Заказы', value: fmt.int(k.orders), now: k.orders, before: b.orders, goodUp: true, hint: 'без возвратов' },
    { label: 'Средний чек B2B', value: fmt.int(k.aov_b2b) + NB + '₽', now: k.aov_b2b, before: b.aov_b2b, goodUp: true, hint: `B2C: ${fmt.int(k.aov_b2c)}${NB}₽` },
    { label: 'Поздние оплаты', value: p1(k.late_share), now: k.late_share, before: b.late_share, points: true, goodUp: false, hint: `на ${fmt.rub(k.late_amount)}` },
  ], +period - 1);

  const months = { labels: m.labels, xShort: (l) => (m.labels.length > 12 ? monthName(l).replace(' 20', ' ’') : MONTHS[+l.slice(5) - 1]), xLong: monthName };
  const share = m.revenue_b2b.reduce((a, x) => a + x, 0) / k.revenue, shareP = m.profit_b2b.reduce((a, x) => a + x, 0) / k.profit;
  card('c-revenue', { title: 'Выручка по месяцам', sub: 'Рублей в месяц', legend: CH.map(([n, c]) => [n, c, 'line']), note: `Опт даёт ${p0(share)} выручки.`,
    draw: (el_, w) => lineChart(el_, w, { label: 'Выручка по месяцам', ...months, y: fmt.rub, axis: fmt.axis, names: true, series: CH.map(([n, c]) => ({ name: n, color: c, values: m['revenue_' + n.toLowerCase()] })) }),
    table: () => ({ head: ['Месяц', 'B2B, ₽', 'B2C, ₽'], rows: m.labels.map((l, i) => [monthName(l), fmt.int(m.revenue_b2b[i]), fmt.int(m.revenue_b2c[i])]) }) });
  card('c-profit', { title: 'Валовая прибыль по месяцам', sub: 'Рублей в месяц', legend: CH, note: `В прибыли доля опта меньше: ${p0(shareP)}.`,
    draw: (el_, w) => columnChart(el_, w, { label: 'Валовая прибыль по месяцам', ...months, y: fmt.rub, axis: fmt.axis, stacked: true, total: 'Всего', series: CH.map(([n, c]) => ({ name: n, color: c, values: m['profit_' + n.toLowerCase()] })) }),
    table: () => ({ head: ['Месяц', 'B2B, ₽', 'B2C, ₽'], rows: m.labels.map((l, i) => [monthName(l), fmt.int(m.profit_b2b[i]), fmt.int(m.profit_b2c[i])]) }) });

  const s = v.segments, gap = s.map((x) => x.profit_share - x.revenue_share), worst = s[gap.indexOf(Math.min(...gap))];
  card('c-segments', { title: 'Кто из оптовых клиентов приносит прибыль', sub: 'Доля сегмента в выручке и в валовой прибыли B2B', legend: [['Выручка', BLUE], ['Прибыль', ORANGE]],
    note: `${SEG[worst.segment]}: ${p0(worst.revenue_share)} выручки, но ${p0(worst.profit_share)} прибыли. Средняя скидка ${p1(worst.discount)}, маржа ${p1(worst.margin)}.`,
    draw: (el_, w) => barChart(el_, w, { label: 'Доля сегментов в выручке и прибыли', colors: [BLUE, ORANGE], format: p0, rows: s.map((x) => ({ label: SEG[x.segment], values: [x.revenue_share, x.profit_share],
      tip: [['Доля выручки', p1(x.revenue_share), BLUE], ['Доля прибыли', p1(x.profit_share), ORANGE], ['Маржа', p1(x.margin)], ['Средняя скидка', p1(x.discount)], ['Заказы', fmt.int(x.orders)]] })) }),
    table: () => ({ head: ['Сегмент', 'Доля выручки', 'Доля прибыли', 'Маржа', 'Скидка', 'Заказы'], rows: s.map((x) => [SEG[x.segment], p1(x.revenue_share), p1(x.profit_share), p1(x.margin), p1(x.discount), fmt.int(x.orders)]) }) });
  card('c-top', { title: 'Топ-10 товаров по валовой прибыли', sub: 'Рублей за выбранный период, оба канала', note: `Эти 10 из ${v.sku_count} товаров дают ${p0(v.top_share)} прибыли.`,
    draw: (el_, w) => barChart(el_, w, { label: 'Топ-10 товаров по прибыли', format: fmt.rub, bar: 16, rows: v.top.map((x) => ({ label: x.name, values: [x.profit], tip: [['Прибыль', fmt.rub(x.profit)], ['Маржа', p1(x.margin)], ['Категория', CAT[x.category]], ['Класс', x.cls]] })) }),
    table: () => ({ head: ['Товар', 'Категория', 'Прибыль, ₽', 'Маржа', 'Класс'], rows: v.top.map((x) => [x.name, CAT[x.category], fmt.int(x.profit), p1(x.margin), x.cls]) }) });

  const cell = (a, x) => v.matrix.find((c) => c.abc === a && c.xyz === x), abc = ['A: 80 % прибыли', 'B: ещё 15 %', 'C: последние 5 %'], xyz = ['X: ровный', 'Y: колеблется', 'Z: скачет'];
  const az = cell('A', 'Y').sku + cell('A', 'Z').sku;
  card('c-matrix', { title: 'Товары по прибыли и спросу', sub: 'Матрица ABC × XYZ: число товаров и их доля в прибыли', note: `У ${az} товаров класса A спрос неровный: для них нужен страховой запас под сезон.`,
    draw: (el_, w) => heatmap(el_, w, { label: 'Матрица ABC и XYZ', rows: abc, cols: xyz, cellH: 84, colTitle: 'Спрос по месяцам', cells: ['A', 'B', 'C'].map((a) => ['X', 'Y', 'Z'].map((x) => { const c = cell(a, x); return c.sku ? { value: c.share, text: fmt.int(c.sku), sub: p1(c.share), tip: [['Товаров', fmt.int(c.sku)], ['Доля прибыли', p1(c.share)], ['Например', c.names.slice(0, 2).join(', ')]] } : null; })) }),
    table: () => ({ head: ['Класс', 'Товаров', 'Доля прибыли', 'Товары'], rows: v.matrix.map((c) => [c.abc + c.xyz, fmt.int(c.sku), p1(c.share), c.names.join(', ') + (c.sku > c.names.length ? '…' : '')]) }) });

  const longest = v.terms.reduce((a, x) => (x.late > a.late ? x : a));
  card('c-terms', { title: 'Когда клиенты платят на самом деле', sub: 'Средний срок оплаты, дней', legend: [['Факт', BLUE], ['Срок по договору', 'var(--ink)', 'tick']], note: `Среднее близко к договору, но скрывает опоздания. Чаще всего опаздывают при отсрочке ${longest.terms} дней: ${p0(longest.late)} счетов.`,
    draw: (el_, w) => barChart(el_, w, { label: 'Фактический срок оплаты против договорного', format: fmt.dec(1), bar: 28, rows: v.terms.map((x) => ({ label: `Отсрочка ${x.terms} дней`, values: [x.days], target: x.terms,
      tip: [['В среднем', fmt.dec(1)(x.days) + ' дня'], ['Договор', x.terms + ' дней'], ['90 % счетов оплачены за', fmt.int(x.p90) + ' дн.'], ['Оплачено поздно', p1(x.late)], ['Счетов', fmt.int(x.invoices)]] })) }),
    table: () => ({ head: ['Отсрочка, дней', 'В среднем', '90 % счетов за', 'Поздно', 'Счетов'], rows: v.terms.map((x) => [x.terms, fmt.dec(1)(x.days), fmt.int(x.p90), p1(x.late), fmt.int(x.invoices)]) }) });
  const late = v.late.filter((x) => x.invoices >= 20 && x.late != null).reduce((a, x) => (x.late > a.late ? x : a));
  card('c-late', { title: 'Где чаще платят с опозданием', sub: 'Доля поздних оплат по сегменту и отсрочке', note: `Самая рискованная группа: ${SEG[late.segment]}, отсрочка ${late.terms} дней. Позже срока приходит ${p0(late.late)} оплат.`,
    draw: (el_, w) => heatmap(el_, w, { label: 'Доля поздних оплат', rows: Object.values(SEG), cols: ['30 дней', '60 дней', '90 дней'], cellH: 46, scale: p0, cells: Object.keys(SEG).map((g) => [30, 60, 90].map((t) => { const c = v.late.find((x) => x.segment === g && x.terms === t); return c && c.invoices ? { value: c.late, text: p0(c.late), tip: [['Оплачено поздно', p1(c.late)], ['Счетов', fmt.int(c.invoices)]] } : null; })) }),
    table: () => ({ head: ['Сегмент', 'Отсрочка, дней', 'Поздно', 'Счетов'], rows: v.late.map((x) => [SEG[x.segment], x.terms, x.late == null ? '–' : p1(x.late), fmt.int(x.invoices)]) }) });
}

function renderModels() {
  const f = D.forecast, r = D.results.forecast, c = D.results.churn_model, labels = f.map((x) => x.month), col = (n) => f.map((x) => x[n]);
  // connect the forecast to the last actual month, so the line has no gap
  const forecast = col('forecast'), last = col('actual').findLastIndex((x) => x != null); forecast[last] = f[last].actual;
  card('c-forecast', { title: 'Прогноз выручки на 6 месяцев', sub: 'Рублей в месяц, оба канала', legend: [['Факт', BLUE, 'line'], ['Проверка на прошлом', 'var(--c3)', 'line'], ['Прогноз', ORANGE, 'line dash']],
    note: `Ожидаем ${fmt.rub(r.next_6m_rub)}, на ${nf(r.growth_pct, 1)}${NB}% больше, чем год назад. Модель Хольта – Уинтерса ошибается в среднем на ${nf(r.best_mape_pct, 1)}${NB}% (${r.windows} проверок), простое правило «как год назад плюс рост» на ${nf(r['mape_Same month last year x growth'], 1)}${NB}%.`,
    draw: (el_, w) => lineChart(el_, w, { label: 'Прогноз выручки', labels, xShort: (l) => monthName(l).replace(' 20', ' ’'), xLong: monthName, y: fmt.rub, axis: fmt.axis, series: [{ name: 'Факт', color: BLUE, values: col('actual') }, { name: 'Проверка на прошлом', color: 'var(--c3)', values: col('backtest') }, { name: 'Прогноз', color: ORANGE, values: forecast, dash: true }] }),
    table: () => ({ head: ['Месяц', 'Факт, ₽', 'Проверка, ₽', 'Прогноз, ₽'], rows: f.map((x) => [monthName(x.month), ...['actual', 'backtest', 'forecast'].map((n) => (x[n] == null ? null : fmt.int(x[n])))]) }) });
  const NAME = { orders_90d: 'Заказы за 90 дней', orders_prev_90d: 'Заказы 90–180 дней назад', revenue_90d: 'Выручка за 90 дней', days_since_last: 'Дней с последнего заказа', late_share: 'Доля поздних оплат', avg_days_late: 'Средняя просрочка', avg_discount: 'Средняя скидка', sku_count: 'Число разных товаров', order_trend: 'Динамика заказов', tenure_days: 'Стаж клиента', net_terms: 'Длина отсрочки', is_chain: 'Сеть', is_horeca: 'HoReCa' };
  card('c-churn', { title: 'Что предсказывает уход оптового клиента', sub: 'Вес признака в логистической регрессии', legend: [['Повышает риск', ORANGE], ['Снижает риск', BLUE]],
    note: `Модель видит только прошлое и предсказывает следующие 90 дней. Среди 20${NB}% самых рискованных клиентов находятся ${p0(c.top20_capture)} всех ушедших. ROC AUC ${nf(c.roc_auc, 2)} (95${NB}% интервал ${nf(c.roc_auc_low, 2)}–${nf(c.roc_auc_high, 2)}), проверка на ${c.test_churned} уходах, поэтому точность оценена грубо.`,
    draw: (el_, w) => barChart(el_, w, { label: 'Факторы оттока', signed: true, colors: [BLUE, ORANGE], format: fmt.dec(2), bar: 16, rows: D.drivers.map((x) => ({ label: NAME[x.feature] || x.feature, values: [x.weight] })), names: ['Вес'] }),
    table: () => ({ head: ['Признак', 'Вес'], rows: D.drivers.map((x) => [NAME[x.feature] || x.feature, nf(x.weight, 3)]) }) });
}
startPage(render); renderModels();
