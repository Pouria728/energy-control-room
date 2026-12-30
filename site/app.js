"use strict";
{
const $ = id => document.getElementById(id);
const MIX = ["Wind", "Solar", "Hydro", "Nuclear", "Gas", "Other"];
const COLORS = {Wind: "blue", Solar: "orange", Hydro: "teal", Nuclear: "yellow", Gas: "pink", Other: "gray-400"};
const ICONS = {Wind: "wind", Solar: "solar-panel", Hydro: "droplet", Nuclear: "atom", Gas: "flame", Other: "bolt"};
const RENEWABLE = ["Wind", "Solar", "Hydro", "Other renewable"];
const VIEWS = [["home", "Home", "home"], ["explore", "Explore", "chart-histogram"], ["forecast", "Forecast", "trending-up"], ["ask", "Ask", "message-chatbot"], ["about", "How it works", "info-circle"]];
let D, at, last;                       // data, day -> position, position of the latest complete day

// ---- text and dates ----
class Safe { constructor(text) { this.text = text; } toString() { return this.text; } }
const esc = v => v instanceof Safe ? v.text : Array.isArray(v) ? v.map(esc).join("") : String(v ?? "").replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`);
// Everything put into html`...` is escaped, unless it is itself html`...`.
const html = (parts, ...values) => new Safe(parts.reduce((t, p, i) => t + esc(values[i - 1]) + p));
const put = (id, content) => { $(id).innerHTML = esc(content); };
const icon = (name, extra = "") => html`<svg class="icon ${extra}" aria-hidden="true"><use href="icons.svg#${name}"/></svg>`;
const sum = a => a.reduce((t, v) => t + v, 0);
const mean = a => { const k = a.filter(v => v != null); return k.length ? sum(k) / k.length : null; };
const num = (v, digits = 0) => v == null ? "–" : v.toLocaleString("en-GB", {minimumFractionDigits: digits, maximumFractionDigits: digits});
const utc = day => new Date(day + "T00:00:00Z");
const when = (day, options) => utc(day).toLocaleDateString("en-GB", {timeZone: "UTC", ...options});
const long = day => when(day, {weekday: "long", day: "numeric", month: "long", year: "numeric"});
const brief = day => when(day, {day: "numeric", month: "short"});
const full = day => when(day, {day: "numeric", month: "short", year: "numeric"});
const shift = (day, n) => new Date(utc(day).getTime() + n * 864e5).toISOString().slice(0, 10);
const clock = h => String(h).padStart(2, "0") + ":00";
// Local hours of a day: 23 of them in March when clocks go forward, 25 in October when they go back.
const hoursOf = n => Array.from({length: n}, (_, i) => n === 23 && i > 1 ? i + 1 : n === 25 && i > 2 ? i - 1 : i);
const best = (values, sign) => values.reduce((k, v, i) => v != null && (k < 0 || sign * v > sign * values[k]) ? i : k, -1);

// ---- charts: Apache ECharts in Tabler's colours ----
// Tabler writes its colours as oklch(), which ECharts cannot read: it would drop a line or bar when the pointer
// is over it. Painting one pixel turns any colour into plain rgba().
const probe = document.body.appendChild(document.createElement("i")), pixel = new OffscreenCanvas(1, 1).getContext("2d", {willReadFrequently: true});
probe.hidden = true;
function color(name) {
  probe.style.color = `var(--tblr-${name})`; pixel.clearRect(0, 0, 1, 1); pixel.fillStyle = getComputedStyle(probe).color; pixel.fillRect(0, 0, 1, 1);
  const [r, g, b, a] = pixel.getImageData(0, 0, 1, 1).data; return `rgba(${r},${g},${b},${+(a / 255).toFixed(3)})`;
}
const resizer = new ResizeObserver(list => list.forEach(e => echarts.getInstanceByDom(e.target)?.resize()));
function canvas(box) {
  const old = echarts.getInstanceByDom(box); if (old) return old;
  resizer.observe(box); return echarts.init(box, null, {renderer: "svg"});
}
const tooltip = () => ({backgroundColor: color("bg-surface"), borderColor: color("border-color"), textStyle: {color: color("body-color"), fontFamily: "inherit", fontSize: 13}, confine: true});
function chart(box, {kind, labels, tips = labels, series, unit = "", digits = 0, zero = true, open, ticks, small, label}) {
  const c = canvas(box), soft = color("secondary"), many = series.length > 1, format = v => v == null ? "–" : num(v, digits) + unit;
  c.setOption({
    animationDuration: 300, textStyle: {fontFamily: getComputedStyle(document.body).fontFamily},
    aria: {enabled: true, label: {description: label}},
    grid: small ? {left: 0, right: 0, top: 4, bottom: 0} : {left: 4, right: 8, top: many ? 40 : 12, bottom: 4, containLabel: true},
    legend: many ? {top: 0, left: 0, icon: "circle", itemWidth: 9, itemHeight: 9, itemGap: 16, textStyle: {color: color("body-color")}, data: series.map(s => s.name)} : {show: false},
    tooltip: {trigger: "axis", axisPointer: {type: kind === "line" ? "line" : "shadow"}, valueFormatter: format, ...tooltip()},
    xAxis: {type: "category", data: tips, show: !small, boundaryGap: kind !== "line", axisLine: {lineStyle: {color: color("border-color")}}, axisTick: {show: false},
      axisLabel: {color: soft, hideOverlap: true, formatter: (_, i) => labels[i], ...(ticks && {interval: i => ticks.includes(i)})}},
    yAxis: {type: "value", show: !small, scale: !zero, splitNumber: 4, axisLabel: {color: soft, formatter: v => v.toLocaleString("en-GB")}, splitLine: {lineStyle: {color: color("border-color"), type: "dashed"}}},
    series: series.map(s => ({
      name: s.name, type: kind === "line" ? "line" : "bar", stack: kind === "stack" ? "all" : null, color: color(s.color), barMaxWidth: 48, barCategoryGap: "22%",
      data: s.colors ? s.values.map((v, i) => ({value: v, itemStyle: {color: color(s.colors[i])}})) : s.values,
      itemStyle: {borderRadius: kind === "bar" ? [3, 3, 0, 0] : 0}, showSymbol: false, symbolSize: 7,
      lineStyle: {width: 2, type: s.dash ? "dashed" : "solid"}, areaStyle: kind === "line" && !many ? {opacity: .12} : null,
    })),
  }, true);
  const z = c.getZr(); z.off("click");
  if (open) z.on("click", e => { if (c.containPixel("grid", [e.offsetX, e.offsetY])) open(c.convertFromPixel({gridIndex: 0}, [e.offsetX, e.offsetY])[0]); });
}
function donut(box, parts, label) {
  canvas(box).setOption({aria: {enabled: true, label: {description: label}}, textStyle: {fontFamily: getComputedStyle(document.body).fontFamily},
    tooltip: {trigger: "item", valueFormatter: v => num(v) + "%", ...tooltip()},
    legend: {bottom: 0, icon: "circle", itemWidth: 9, itemHeight: 9, itemGap: 12, textStyle: {color: color("body-color")}},
    series: [{type: "pie", radius: ["48%", "72%"], center: ["50%", "40%"], label: {show: false}, itemStyle: {borderColor: color("bg-surface"), borderWidth: 2, borderRadius: 4},
      data: parts.map(([name, value]) => ({name, value, itemStyle: {color: color(COLORS[name])}}))}]}, true);
}

// ---- pieces of Tabler markup used more than once ----
const bar = (value, tone, text) => html`<div class="row align-items-center g-2"><div class="col-auto" style="min-width:3.2rem">${text}</div><div class="col"><div class="progress progress-sm"><div class="progress-bar bg-${tone}" style="width:${Math.max(0, Math.min(100, value))}%"></div></div></div></div>`;
// `good` says which direction is welcome: 1 up, -1 down, 0 neither.
function change(now, before, good, points) {
  if (before == null || !points && before <= 1) return "";
  const d = points ? now - before : 100 * (now / before - 1); if (Math.abs(d) < .5) return html`<span class="text-secondary">no change</span>`;
  return html`<span class="text-${!good ? "secondary" : d * good > 0 ? "green" : "red"} d-inline-flex align-items-center lh-1">${d > 0 ? "+" : "−"}${num(Math.abs(d))}${points ? " pts" : "%"} ${icon(d > 0 ? "trending-up" : "trending-down", "ms-1 icon-2")}</span>`;
}
const stat = (title, value, trend, note, id) => html`<div class="card-body"><div class="subheader">${title}</div><div class="d-flex align-items-baseline"><div class="h1 mb-0 me-2">${value}</div><div class="me-auto">${trend}</div></div><div class="text-secondary mt-1">${note}</div></div>${id ? html`<div id="${id}" class="chart-sm mt-auto"></div>` : ""}`;
const small = (name, tone, title, note) => html`<div class="col-sm-6 col-lg-3"><div class="card card-sm"><div class="card-body"><div class="row align-items-center"><div class="col-auto"><span class="bg-${tone} text-white avatar avatar-square">${icon(name)}</span></div><div class="col"><div class="fw-medium">${title}</div><div class="text-secondary">${note}</div></div></div></div></div></div>`;
const entry = (name, tone, title, text, href) => { const inside = html`<div class="row align-items-center"><div class="col-auto"><span class="avatar bg-${tone}-lt">${icon(name)}</span></div><div class="col"><div class="fw-medium">${title}</div><div class="text-secondary">${text}</div></div>${href ? html`<div class="col-auto text-secondary">${icon("chevron-right")}</div>` : ""}</div>`;
  return href ? html`<a class="list-group-item list-group-item-action" href="${href}">${inside}</a>` : html`<div class="list-group-item">${inside}</div>`; };
function segments(id, items, pick) {
  put(id, items.map(([key, text]) => html`<button type="button" class="nav-link" data-key="${key}">${text}</button>`));
  $(id).querySelectorAll("button").forEach(b => { b.onclick = () => pick(b.dataset.key); });
}
const press = (id, key) => $(id).querySelectorAll("[data-key]").forEach(b => { b.classList.toggle("active", b.dataset.key === key); b.setAttribute("aria-pressed", b.dataset.key === key); });

// ---- figures for a range of days (positions a to b) ----
function figures(a, b) {
  const part = list => list.slice(a, b + 1), gen = {};
  for (const g in D.generation) gen[g] = sum(part(D.generation[g]));
  const total = sum(Object.values(gen)), demand = part(D.demand), prices = part(D.price).flat();
  const byHour = Array.from({length: 24}, () => []), peak = {v: -1};
  part(D.price).forEach(day => hoursOf(day.length).forEach((h, i) => day[i] != null && byHour[h].push(day[i])));
  demand.forEach((day, k) => day.forEach((v, i) => { if (v > peak.v) Object.assign(peak, {v, day: D.days[a + k], hour: hoursOf(day.length)[i]}); }));
  return {gen, total, peak, price: mean(prices), use: sum(demand.flat()) / 1000, renewable: 100 * sum(RENEWABLE.map(g => gen[g] || 0)) / total, hours: byHour.map(mean)};
}
const group = (m, i) => m === "Other" ? sum(Object.keys(D.generation).filter(g => !MIX.includes(g)).map(g => D.generation[g][i])) : D.generation[m]?.[i] || 0;
const amount = (f, m) => m === "Other" ? f.total - sum(MIX.slice(0, 5).map(g => f.gen[g] || 0)) : f.gen[m] || 0;
const share = f => MIX.map(m => [m, 100 * amount(f, m) / f.total]);
const top = f => share(f).slice(0, 5).sort((p, q) => q[1] - p[1])[0];
const cents = v => num(v / 10, 1) + "¢";

// ---- home ----
function home() {
  const day = D.days[last], price = D.price[last], hours = hoursOf(price.length), low = best(price, -1), high = best(price, 1);
  const f = figures(last, last), first = Math.max(0, last - 30), usual = figures(first, last - 1), recent = D.days.slice(first, last + 1), biggest = top(f);
  const next = fcDays.at(-1), plan = D.forecast[next].model, peak = best(plan, 1);
  const word = (now, before, up, down) => now > before * 1.1 ? up : now < before * .9 ? down : "about the same as usual";
  put("welcome", html`<h2 class="h2">Wholesale power was ${word(f.price, usual.price, "more expensive than usual", "cheaper than usual")}</h2>
    <p class="text-secondary">See what electricity cost on the wholesale market, what produced it and how much Spain used, for any day since January 2024.</p>
    <div class="mt-auto"><div class="subheader">Latest day</div><div class="h3">${when(day, {weekday: "long", day: "numeric", month: "long"})}</div>
    <div class="btn-list"><a class="btn btn-primary" href="#explore">Explore</a><a class="btn" href="#ask">Ask a question</a></div></div>`);
  donut($("home-mix"), share(f), "Share of each source on the latest day");
  put("home-price", stat("Wholesale price", cents(f.price), change(f.price, usual.price, -1), `per kWh on the market, not on a bill. The 30 days before: ${cents(usual.price)}`, "spark-price"));
  put("home-green", stat("From renewables", num(f.renewable) + "%", change(f.renewable, usual.renewable, 1, true), `of all power. The 30 days before: ${num(usual.renewable)}%`, "spark-green"));
  const spark = (id, values, tone, unit, digits) => chart($(id), {kind: "line", small: true, labels: recent.map(full), unit, digits, label: "The last 31 days", series: [{name: "Daily average", color: tone, values}]});
  spark("spark-price", recent.map((_, i) => mean(D.price[first + i]) / 10), "blue", "¢", 1);
  spark("spark-green", recent.map((_, i) => figures(first + i, first + i).renewable), "green", "%", 0);
  put("home-small", [small("coin", "teal", `Cheapest at ${clock(hours[low])}`, cents(price[low]) + " per kWh, wholesale"), small("clock", "red", `Dearest at ${clock(hours[high])}`, cents(price[high]) + " per kWh, wholesale"),
    small(ICONS[biggest[0]], COLORS[biggest[0]], `${biggest[0]} led with ${num(biggest[1])}%`, "Largest source of power"), small("trending-up", "purple", `Next peak: ${clock(hoursOf(plan.length)[peak])}`, `${brief(next)}, about ${num(plan[peak] / 1000, 1)} GW`)]);
  const score = D.model.overall;
  put("home-model", html`<div class="card-body"><div class="subheader">Forecast error in 2026</div><div class="d-flex align-items-baseline"><div class="h1 mb-0 me-2">${num(score.model_mape, 2)}%</div><div class="text-secondary">against ${num(score.baseline_mape, 2)}% for the baseline</div></div><div class="text-secondary mt-1">Average miss on ${num(score.hours)} hours the model had not seen. The baseline copies the same hour a week before.</div></div>`);
  $("hours-day-title").textContent = "Wholesale price hour by hour"; $("hours-day-note").textContent = `${long(day)}, cents per kilowatt-hour`;
  chart($("hours-day"), {kind: "bar", labels: hours.map(clock), digits: 1, unit: "¢", label: "Wholesale price by hour on the latest day",
    series: [{name: "Price", color: "blue", values: price.map(v => v / 10), colors: price.map((_, i) => i === low ? "teal" : i === high ? "red" : "blue")}]});
  put("uses", [entry("receipt", "teal", "You pay an electricity bill", "See when the market tends to be cheap. Your own bill also has taxes, grid charges and a margin.", "#explore"),
    entry("building-factory-2", "blue", "You work with energy", "Suppliers, factories and grid operators plan around tomorrow’s demand.", "#forecast"),
    entry("code", "purple", "You work with data", "Follow the path from public data to tests, a forecast and an assistant.", "#about"),
    entry("message-chatbot", "orange", "You just have a question", "See how the assistant answers, and check its query.", "#ask")]);
}

// ---- explore ----
let range = [0, 0], metric = "price", page = 0;
const PRESETS = {1: "Latest day", 7: "7 days", 30: "30 days", 365: "12 months", all: "Everything"};
const METRICS = {
  price: {name: "Price", title: "Wholesale price", unit: " €/MWh", digits: 0, color: "blue", hourly: i => D.price[i], daily: i => mean(D.price[i])},
  use: {name: "Demand", title: "How much power was used", unit: " GW", digits: 1, color: "purple", hourly: i => D.demand[i].map(v => v / 1000), daily: i => mean(D.demand[i]) / 1000},
  green: {name: "Renewables", title: "Share from renewables", unit: "%", digits: 0, color: "green", daily: i => figures(i, i).renewable},
  heat: {name: "Temperature", title: "Average temperature", unit: " °C", digits: 1, color: "orange", daily: i => D.temperature[i]},
};
const go = (a, b) => { location.hash = `explore/${D.days[a]}/${D.days[b]}`; };
const start0 = key => key === "all" ? 0 : Math.max(0, last - key + 1);
// Join days into weeks or months when there are too many to draw one by one.
function buckets(a, b, size) {
  const out = [];
  for (let i = a; i <= b; i++) {
    const day = D.days[i], key = size === "month" ? day.slice(0, 7) : size === "week" ? Math.floor((i - a) / 7) : i;
    if (out.at(-1)?.key !== key) out.push({key, days: [], label: size === "month" ? when(day, {month: "short", year: "2-digit"}) : brief(day), tip: size === "month" ? when(day, {month: "long", year: "numeric"}) : size === "week" ? "Week from " + full(day) : long(day)});
    out.at(-1).days.push(i);
  }
  return out;
}
function explore(a, b) {
  if (a !== range[0] || b !== range[1]) page = 0;
  range = [a, b];
  const n = b - a + 1, f = figures(a, b), before = a - n >= 0 ? figures(a - n, a - 1) : null, prior = n === 1 ? "the day before" : `the ${n} days before`;
  $("period").textContent = n === 1 ? long(D.days[a]) : `${full(D.days[a])} to ${full(D.days[b])}`;
  $("from").value = D.days[a]; $("to").value = D.days[b]; $("earlier").disabled = a === 0; $("later").disabled = b === last;
  press("presets", Object.keys(PRESETS).find(k => b === last && a === start0(k)));
  const gap = before && 100 * (f.price / before.price - 1), lead = top(f);
  $("finding").textContent = (gap == null || before.price <= 1 ? `Wholesale power cost ${num(f.price)} €/MWh on average. ` : Math.abs(gap) < 3 ? `Wholesale power cost about the same as ${prior}. ` :
    gap > 100 ? `Wholesale power cost ${num(f.price / before.price, 1)} times as much as ${prior}. ` : `Wholesale power was ${num(Math.abs(gap))}% ${gap < 0 ? "cheaper" : "more expensive"} than ${prior}. `) + `${lead[0]} was the largest source, with ${num(lead[1])}%.`;
  const was = text => before ? `${text} ${prior}` : "No earlier period to compare", card = inside => html`<div class="col-sm-6 col-lg-3"><div class="card">${inside}</div></div>`;
  put("tiles", [card(stat("Average wholesale price", num(f.price) + " €/MWh", change(f.price, before?.price, -1), was(`${num(before?.price)} in`))),
    card(stat("From renewables", num(f.renewable) + "%", change(f.renewable, before?.renewable, 1, true), was(`${num(before?.renewable)}% in`))),
    card(stat(n === 1 ? "Electricity used" : "Used per day", num(f.use / n) + " GWh", change(f.use, before?.use, 0), was(`${num(before?.use / n)} in`))),
    card(stat("Busiest hour", num(f.peak.v / 1000, 1) + " GW", "", `${(n > 300 ? full : brief)(f.peak.day)} at ${clock(f.peak.hour)}`))]);
  trend();
  const parts = share(f), most = Math.max(...parts.map(p => p[1]));
  put("mix", parts.map(([m, v]) => html`<tr><td class="text-nowrap"><span class="avatar avatar-xs bg-${COLORS[m] === "gray-400" ? "secondary" : COLORS[m]}-lt me-2">${icon(ICONS[m])}</span>${m}</td><td class="text-end text-secondary">${num(amount(f, m))}</td><td>${bar(100 * v / most, COLORS[m] === "gray-400" ? "secondary" : COLORS[m], num(v) + "%")}</td></tr>`));
  const low = best(f.hours, -1), high = best(f.hours, 1);
  $("hours-title").textContent = `Wholesale price: cheapest around ${clock(low)}, dearest around ${clock(high)}`;
  chart($("hours"), {kind: "bar", labels: f.hours.map((_, h) => clock(h)), unit: " €/MWh", label: "Average wholesale price at each hour of the day",
    series: [{name: "Price", color: "blue", values: f.hours, colors: f.hours.map((_, i) => i === low ? "teal" : i === high ? "red" : "blue")}]});
  $("stack-panel").hidden = n < 2;
  if (n > 1) {
    const size = n <= 45 ? "day" : n <= 200 ? "week" : "month", list = buckets(a, b, size);
    $("stack-note").textContent = size === "day" ? "Electricity generated each day, GWh. Click a day to open it." : `Average electricity generated per day in each ${size}, GWh`;
    chart($("stack"), {kind: "stack", labels: list.map(k => k.label), tips: list.map(k => k.tip), unit: " GWh", label: "Generation by source over time", open: size === "day" ? i => go(a + i, a + i) : null,
      series: MIX.map(m => ({name: m, color: COLORS[m], values: list.map(k => mean(k.days.map(i => group(m, i))))}))});
  }
  list();
}
function trend() {
  const [a, b] = range, n = b - a + 1, key = n === 1 && !METRICS[metric].hourly ? "price" : metric, m = METRICS[key];
  $("metrics").querySelectorAll("button").forEach(x => { x.disabled = n === 1 && !METRICS[x.dataset.key].hourly; });
  press("metrics", key); $("trend-title").textContent = m.title;
  const common = {kind: "line", unit: m.unit, digits: m.digits, zero: key !== "heat", label: m.title + " over time"}, look = {name: m.name, color: m.color};
  if (m.hourly && n <= 14) {
    const labels = [], tips = [], values = [], ticks = [];
    for (let i = a; i <= b; i++) { const v = m.hourly(i), h = hoursOf(v.length); if (n > 1) ticks.push(values.length + 12);
      v.forEach((one, k) => { values.push(one); labels.push(n === 1 ? clock(h[k]) : brief(D.days[i])); tips.push(`${brief(D.days[i])}, ${clock(h[k])}${h[k] === h[k - 1] ? " again" : ""}`); }); }
    $("trend-note").textContent = `Every hour,${m.unit}`;
    return chart($("trend"), {...common, labels, tips, ticks: n > 1 ? ticks : null, series: [{...look, values}]});
  }
  const list = buckets(a, b, n > 400 ? "week" : "day");
  $("trend-note").textContent = `${n > 400 ? "Weekly" : "Daily"} average,${m.unit === "%" ? " %" : m.unit}`;
  chart($("trend"), {...common, labels: list.map(k => n > 200 ? when(D.days[k.days[0]], {month: "short", year: "2-digit"}) : k.label), tips: list.map(k => k.tip),
    open: n <= 400 ? i => go(a + i, a + i) : null, series: [{...look, values: list.map(k => mean(k.days.map(m.daily)))}]});
}
function list() {
  const [a, b] = range, n = b - a + 1, size = 10;
  $("list-foot").hidden = n === 1;
  if (n === 1) {
    const price = D.price[a], dearest = Math.max(...price, 1);
    $("list-title").textContent = "Hour by hour"; $("list-note").textContent = long(D.days[a]);
    put("list-head", html`<tr><th>Hour</th><th class="w-50">Wholesale price, €/MWh</th><th class="text-end">Demand, GW</th></tr>`);
    return put("list", hoursOf(price.length).map((h, i) => html`<tr><td>${clock(h)}</td><td>${bar(100 * price[i] / dearest, "blue", num(price[i]))}</td><td class="text-end text-secondary">${num(D.demand[a][i] / 1000, 1)}</td></tr>`));
  }
  const from = b - page * size, to = Math.max(a, from - size + 1);
  $("list-title").textContent = "Day by day"; $("list-note").textContent = "Newest first. Click a row to open that day.";
  put("list-head", html`<tr><th>Day</th><th class="text-end">Wholesale price, €/MWh</th><th class="w-25">Renewables</th><th class="text-end">Used, GWh</th><th class="text-end">Peak, GW</th><th>Largest source</th></tr>`);
  put("list", Array.from({length: from - to + 1}, (_, k) => { const i = from - k, f = figures(i, i), lead = top(f)[0];
    return html`<tr data-day="${i}"><td class="text-nowrap"><a class="text-reset" href="#explore/${D.days[i]}/${D.days[i]}">${when(D.days[i], {weekday: "short", day: "numeric", month: "short", year: "numeric"})}</a></td><td class="text-end">${num(f.price)}</td><td>${bar(f.renewable, "green", num(f.renewable) + "%")}</td><td class="text-end text-secondary">${num(f.use)}</td><td class="text-end text-secondary">${num(f.peak.v / 1000, 1)}</td><td><span class="badge bg-${COLORS[lead]}-lt">${lead}</span></td></tr>`; }));
  $("list").querySelectorAll("tr").forEach(r => { r.onclick = () => { go(+r.dataset.day, +r.dataset.day); scrollTo(0, 0); }; });
  $("list-count").textContent = `${page * size + 1} to ${page * size + from - to + 1} of ${num(n)} days`;
  $("list-prev").disabled = page === 0; $("list-next").disabled = to === a;
  for (const id of ["list-prev", "list-next"]) $(id).parentElement.classList.toggle("disabled", $(id).disabled);
}

// ---- forecast ----
const error = (guess, actual) => mean(guess.map((v, i) => 100 * Math.abs(v - actual[i]) / actual[i]));
let fcDays;
function forecast(day) {
  const f = D.forecast[day], actual = D.demand[at[day]], hours = hoursOf(f.model.length), gw = list => list.map(v => v / 1000), peak = best(f.model, 1);
  $("fc-day").value = day; $("fc-earlier").disabled = day === fcDays[0]; $("fc-later").disabled = day === fcDays.at(-1); press("fc-days", day); $("fc-title").textContent = long(day);
  if (actual) {
    const e = error(f.model, actual), b = error(f.baseline, actual), most = Math.max(e, b);
    put("fc-result", html`<div class="subheader">Average miss</div><div class="h1 mb-1">${num(e, 1)}%</div><p class="text-secondary">${e < b ? "Closer than simply copying the week before." : "On this day, simply copying the week before was closer."}</p>
      <div class="mt-auto"><div class="mb-1">Model</div>${bar(100 * e / most, "orange", num(e, 1) + "%")}<div class="mb-1 mt-3">Copying last week</div>${bar(100 * b / most, "secondary", num(b, 1) + "%")}</div>`);
  } else put("fc-result", html`<div class="subheader">Expected peak</div><div class="h1 mb-1">${clock(hours[peak])}</div><p class="text-secondary">About ${num(f.model[peak] / 1000, 1)} gigawatts, roughly ${num(f.model[peak] / 1000)} large nuclear reactors.</p>
      <div class="mt-auto text-secondary">${icon("clock", "me-1")}The real figures were not in yet when this data was saved.</div>`);
  chart($("fc-chart"), {kind: "line", zero: false, labels: hours.map(clock), unit: " GW", digits: 1, label: "Actual demand, model forecast and last week's demand by hour",
    series: [...(actual ? [{name: "What happened", color: "blue", values: gw(actual)}] : []), {name: "Model forecast", color: "orange", values: gw(f.model)}, {name: "Same hour the week before", color: "gray-400", dash: true, values: gw(f.baseline)}]});
}
function scores() {
  const r = D.model, t = r.overall, worst = r.worst_days[0], kinds = [["All days", t], ["Working days", r.by_day_type["working day"]], ["Weekends", r.by_day_type.weekend], ["Regional holidays", r.by_day_type["regional holiday"]], ["National holidays", r.by_day_type["national holiday"]]];
  const most = Math.max(...kinds.map(k => k[1].baseline_mape));
  $("score-title").textContent = `Average error ${num(t.model_mape, 1)}%, against ${num(t.baseline_mape, 1)}% for copying last week`;
  $("score-note").textContent = `${num(t.hours)} hours the model had not seen, ${full(r.test[0])} to ${full(r.test[1])}. Lower is better.`;
  put("scores", kinds.map(([title, v]) => html`<tr><td class="text-nowrap">${title}</td><td>${bar(100 * v.model_mape / most, "orange", num(v.model_mape, 1) + "%")}</td><td>${bar(100 * v.baseline_mape / most, "secondary", num(v.baseline_mape, 1) + "%")}</td></tr>`));
  put("model-notes", [entry("chart-dots", "blue", "What it looks at", "Hour, weekday, public holidays, recent demand and the temperature forecast."),
    entry("checklist", "green", "What it may not see", "Anything after the end of the day two days before. Automatic tests check this."),
    entry("alert-triangle", "yellow", "Where it struggles", `On ${num(100 - r.days_model_beats_baseline_pct)}% of days, copying last week was closer. Its worst day was ${full(worst.date)}, off by ${num(worst.model_mape, 1)}%.`)]);
}

// ---- ask ----
let asking = 0, shown;
const pretty = c => { const t = c.replaceAll("_", " "); return t[0].toUpperCase() + t.slice(1); };
const cell = v => typeof v === "number" ? v.toLocaleString("en-GB", {maximumFractionDigits: 2, useGrouping: Math.abs(v) >= 1e4}) : String(v ?? "");
function bubbles(question, inside) {
  put("chat", html`<div><div class="row align-items-end justify-content-end"><div class="col col-lg-8"><div class="chat-bubble chat-bubble-me"><div class="chat-bubble-body"><p dir="auto">${question}</p></div></div></div><div class="col-auto"><span class="avatar">${icon("user")}</span></div></div></div>
    <div><div class="row align-items-start"><div class="col-auto"><span class="avatar bg-primary text-white">${icon("message-chatbot")}</span></div><div class="col"><div class="chat-bubble"><div class="chat-bubble-body">${inside}</div></div></div></div></div>`);
}
function answer(r) {
  shown = r;
  bubbles(r.question, html`<p dir="auto" class="fs-3">${r.answer}</p>${r.sql ? html`<div id="answer-chart" class="chart-md mt-3" hidden></div>
    <details class="mt-3"><summary class="link-primary">Check the query and the numbers</summary><pre class="mt-2">${r.sql}</pre><div class="table-responsive chat-result"><table class="table table-sm mb-0"><thead><tr>${r.columns.map(c => html`<th>${pretty(c)}</th>`)}</tr></thead><tbody>${r.rows.slice(0, 200).map(row => html`<tr>${row.map(v => html`<td>${cell(v)}</td>`)}</tr>`)}</tbody></table></div></details>` : ""}`);
  if (!r.sql) return;
  const measures = r.columns.map((_, i) => i).filter(i => i && r.rows.every(row => row[i] == null || typeof row[i] === "number"));
  if (r.chart === "none" || r.rows.length < 2 || !measures.length) return;
  // Several measures share the axis only when they are of a similar size; otherwise the last one is drawn.
  const size = i => Math.max(...r.rows.map(row => Math.abs(row[i] || 0))), sizes = measures.map(size);
  const drawn = measures.length < 4 && Math.max(...sizes) < 8 * Math.min(...sizes) ? measures : measures.slice(-1);
  const rows = r.rows.slice(0, 400), first = rows[0][0];
  if (typeof first === "number" || /^\d{4}-/.test(first)) rows.sort((p, q) => p[0] > q[0] ? 1 : -1);
  const monthly = rows.every(row => /^\d{4}-\d\d-01$/.test(row[0]));
  const text = v => monthly ? when(v, {month: "short"}) : /^\d{4}-\d\d-\d\d$/.test(v) ? brief(v) : /hour/i.test(r.columns[0]) && typeof v === "number" ? clock(v) : String(v);
  $("answer-chart").hidden = false;
  chart($("answer-chart"), {kind: r.chart === "bar" && drawn.length === 1 ? "bar" : "line", digits: size(drawn[0]) < 100 ? 1 : 0, labels: rows.map(row => text(row[0])), label: "Chart of the result",
    series: drawn.map((c, k) => ({name: pretty(r.columns[c]), color: ["blue", "orange", "teal"][k], values: rows.map(row => row[c])}))});
}
async function send(question) {
  const id = ++asking, button = $("ask-form").querySelector("button"); button.disabled = true;
  bubbles(question, html`<p class="text-secondary fst-italic mb-0">Looking it up<span class="animated-dots"></span></p>`);
  let r;
  try {
    const res = await fetch("ask", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({question})});
    r = await res.json(); if (!res.ok) throw new Error(r.error);
  } catch (e) { r = {answer: "That did not work: " + e.message, sql: ""}; }
  if (id === asking) { answer({...r, question}); button.disabled = false; }
}
function ask() {
  const items = D.answers.items;
  $("examples-title").textContent = D.live ? "Try one of these" : "Pick a question";
  put("examples", items.map((q, i) => html`<button type="button" class="list-group-item list-group-item-action" data-key="${i}">${q.question}</button>`));
  $("examples").querySelectorAll("button").forEach(b => { b.onclick = () => { const q = items[b.dataset.key]; press("examples", b.dataset.key);
    if (D.live) { $("q").value = q.question; send(q.question); } else answer(q); if (innerWidth < 992) $("chat").scrollIntoView({block: "center"}); }; });
  $("ask-form").hidden = !D.live;
  $("ask-form").onsubmit = e => { e.preventDefault(); press("examples", ""); send($("q").value.trim()); };
  $("ask-note").textContent = D.live ? "" : `These are the assistant’s own answers, recorded on ${full(D.answers.asked)}. Typing your own question works only on the author’s computer, because each one costs money and needs the database.`;
  $("ask-note").hidden = D.live; press("examples", "0"); shown = items[0];
  const card = (name, tone, title, text) => html`<div class="col-md-4"><div class="card"><div class="card-body"><span class="avatar bg-${tone}-lt mb-3">${icon(name)}</span><h3 class="card-title mb-1">${title}</h3><div class="text-secondary">${text}</div></div></div></div>`;
  put("ask-facts", [card("table", "blue", "What it knows", "Demand, wholesale prices and temperature by hour, sources of power by day, and how good the forecasts were."),
    card("info-circle", "yellow", "What it does not know", "Other countries, future prices, or your own bill. It should say so instead of guessing."),
    card("checklist", "green", `${$("ask-facts").dataset.accuracy} test questions right`, "It can still be wrong, so every answer comes with its query.")]);
}

// ---- how it works ----
function about() {
  put("steps", [["database-import", "blue", "Collect", "Yesterday’s demand, wholesale prices, sources and weather arrive from two public services."], ["wand", "purple", "Clean", "Units and clock changes are sorted out. The original stays untouched."],
    ["checklist", "green", "Test", "29 checks look for gaps, repeats and impossible values. If one fails, no forecast is made."], ["trending-up", "orange", "Forecast", "The model estimates demand for each hour of tomorrow."],
    ["bell", "red", "Warn", "An unusual wholesale price or demand sends a short message to the author’s phone."]].map(([name, tone, title, text], i) =>
    html`<div class="col-sm-6 col-lg"><div class="card"><div class="card-body"><div class="d-flex align-items-center mb-3"><span class="avatar bg-${tone}-lt">${icon(name)}</span><span class="ms-auto text-secondary">${i + 1}</span></div><h2 class="card-title mb-1">${title}</h2><div class="text-secondary">${text}</div></div></div></div>`));
  const e = D.example; if (!e) return;
  $("example-title").textContent = `The night of ${full(e.day)}`;
  chart($("example"), {kind: "line", labels: hoursOf(e.used.length).map(clock), unit: " GW", digits: 1, label: "Published and adjusted demand on one day",
    series: [{name: "As published", color: "red", values: e.reported.map(v => v / 1000)}, {name: "After our adjustment", color: "blue", values: e.used.map(v => v / 1000)}]});
}

// ---- moving between sections ----
const known = d => /^\d{4}-\d\d-\d\d$/.test(d || "") && d in at;
let current;
function route() {
  if (location.hash === "#content") return;
  const [name, x, y] = location.hash.slice(1).split("/"), view = VIEWS.some(v => v[0] === name) ? name : "home";
  document.querySelectorAll("[data-view]").forEach(v => { v.hidden = v.dataset.view !== view; });
  $("nav").querySelectorAll("li").forEach(li => { const on = li.dataset.key === view; li.classList.toggle("active", on); on ? li.firstChild.setAttribute("aria-current", "page") : li.firstChild.removeAttribute("aria-current"); });
  $("navbar-menu").classList.remove("show");
  // Charts are drawn once their section is visible, because they need its width.
  if (view === "home") home();
  if (view === "explore") known(x) && known(y) && x <= y ? explore(at[x], at[y]) : explore(start0(7), last);
  if (view === "forecast") forecast(D.forecast[x] ? x : fcDays.at(-1));
  if (view === "ask" && shown) answer(shown);
  if (view === "about") about();
  if (current && current !== view) scrollTo(0, 0);
  current = view;
}
function theme(name) {
  document.documentElement.dataset.bsTheme = name;
  $("theme").querySelector("use").setAttribute("href", "icons.svg#" + (name === "dark" ? "sun" : "moon"));
}
async function start() {
  const res = await fetch("data.json"); if (!res.ok) throw new Error(res.status);
  D = await res.json(); last = D.days.length - 1; at = Object.fromEntries(D.days.map((d, i) => [d, i])); fcDays = Object.keys(D.forecast).sort();
  $("loading").hidden = true; $("fresh").textContent = `Latest complete day: ${full(D.days[last])}`;
  for (const id of ["from", "to"]) { $(id).min = D.days[0]; $(id).max = D.days[last];
    $(id).onchange = () => { let a = $("from").value, b = $("to").value; if (!known(a) || !known(b)) return; if (a > b) id === "from" ? b = a : a = b; location.hash = `explore/${a}/${b}`; }; }
  segments("presets", Object.entries(PRESETS), key => go(start0(key), last));
  segments("metrics", Object.entries(METRICS).map(([k, m]) => [k, m.name]), k => { metric = k; trend(); });
  const move = way => { const [a, b] = range, n = b - a + 1, s = way < 0 ? Math.max(0, a - n) : Math.min(last - n + 1, a + n); go(s, s + n - 1); };
  $("earlier").onclick = () => move(-1); $("later").onclick = () => move(1);
  $("list-prev").onclick = () => { page--; list(); }; $("list-next").onclick = () => { page++; list(); };
  const open = day => { location.hash = "forecast/" + day; };
  segments("fc-days", [[fcDays.at(-1), "Next forecast"], [D.days[last], "Latest result"], ["2026-12-25", "Christmas Day"], [D.model.worst_days[0].date, "Worst day"]].filter(([d]) => D.forecast[d]), open);
  $("fc-day").min = fcDays[0]; $("fc-day").max = fcDays.at(-1);
  $("fc-day").onchange = () => D.forecast[$("fc-day").value] && open($("fc-day").value);
  $("fc-earlier").onclick = () => open(shift($("fc-day").value, -1)); $("fc-later").onclick = () => open(shift($("fc-day").value, 1));
  scores(); ask(); route(); onhashchange = route;
}
put("nav", VIEWS.map(([key, text, name]) => html`<li class="nav-item" data-key="${key}"><a class="nav-link" href="#${key}"><span class="nav-link-icon">${icon(name)}</span><span class="nav-link-title">${text}</span></a></li>`));
theme(document.documentElement.dataset.bsTheme);
$("theme").onclick = () => { const name = document.documentElement.dataset.bsTheme === "dark" ? "light" : "dark"; localStorage.setItem("theme", name); theme(name); if (D) route(); };
start().catch(e => { $("loading").textContent = "The data could not be loaded. Please reload the page."; console.error(e); });
}
