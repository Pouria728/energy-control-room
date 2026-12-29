"use strict";
{
const $ = id => document.getElementById(id), css = name => `var(--${name})`;
const MIX = ["Wind", "Solar", "Hydro", "Nuclear", "Gas", "Other"];
const RENEWABLE = ["Wind", "Solar", "Hydro", "Other renewable"];
let D, at, last;                       // data, day -> position, position of the latest complete day

// ---- small helpers ----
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
const node = (tag, props = {}, ...children) => { const e = Object.assign(document.createElement(tag), props); e.append(...children); return e; };
const svg = (tag, attrs, text) => { const e = document.createElementNS("http://www.w3.org/2000/svg", tag); for (const k in attrs) e.setAttribute(k, attrs[k]); if (text != null) e.textContent = text; return e; };

// ---- one chart function: lines, bars or stacked bars ----
const drawings = new Map();
const observer = new ResizeObserver(entries => entries.forEach(e => {
  const d = drawings.get(e.target), w = Math.round(e.contentRect.width);
  if (d && w && w !== d.width) { d.width = w; d.draw(); }
}));
function chart(box, options) {
  const d = {width: box.clientWidth, draw: () => paint(box, options, d.width)};
  drawings.set(box, d); observer.observe(box);
  if (d.width) d.draw();
}
function steps(lo, hi, count) {
  const raw = (hi - lo || 1) / count, p = 10 ** Math.floor(Math.log10(raw));
  const step = [1, 2, 2.5, 5, 10].find(m => m * p >= raw) * p, out = [];
  for (let v = Math.floor(lo / step) * step; ; v += step) { out.push(+v.toPrecision(10)); if (v >= hi - step * 1e-6) return out; }
}
function paint(box, o, W) {
  const {series, kind, labels, tips = labels, unit = "", digits = 0, zero = true} = o, n = labels.length, H = o.height || 300;
  const all = kind === "stack" ? labels.map((_, i) => sum(series.map(s => s.values[i] || 0))) : series.flatMap(s => s.values).filter(v => v != null);
  if (!all.length) return box.replaceChildren(node("p", {textContent: "No data for this period."}));
  const ticks = steps(zero ? Math.min(0, ...all) : Math.min(...all), Math.max(...all, zero ? 1e-9 : -Infinity), 4);
  const lo = ticks[0], hi = ticks.at(-1), places = Math.max(0, ...ticks.map(t => (String(t).split(".")[1] || "").length));
  const L = 14 + 7.5 * Math.max(...ticks.map(t => num(t, places).length)), T = o.marks ? 26 : 10, B = 28, step = (W - L) / n;
  const x = i => L + (i + .5) * step, y = v => T + (hi - v) / (hi - lo) * (H - T - B);
  const s = svg("svg", {viewBox: `0 0 ${W} ${H}`, height: H, role: "img", "aria-label": o.label});
  for (const t of ticks) s.append(svg("line", {x1: L, x2: W, y1: y(t), y2: y(t), stroke: css(t === 0 ? "soft" : "grid")}),
    svg("text", {x: L - 8, y: y(t) + 4, "text-anchor": "end"}, num(t, places)));
  const wide = Math.max(...labels.map(l => l.length)) * 7.5 + 14, every = Math.max(1, Math.ceil(wide / step));
  const shown = o.ticks || labels.map((_, i) => i).filter(i => i % every === 0), room = o.ticks ? Math.ceil(wide / ((W - L) / o.ticks.length)) : 1;
  shown.filter((_, k) => k % room === 0).forEach(i => {
    const half = labels[i].length * 3.6;
    s.append(svg("text", {x: Math.min(Math.max(x(i), half), W - half), y: H - 6, "text-anchor": "middle"}, labels[i]));
  });
  if (kind === "line") for (const one of series) {
    let path = "", pen = "M";
    one.values.forEach((v, i) => { if (v == null) pen = "M"; else { path += pen + x(i).toFixed(1) + " " + y(v).toFixed(1); pen = "L"; } });
    s.append(svg("path", {d: path, fill: "none", stroke: one.color, "stroke-width": one.dash ? 2 : 2.5, "stroke-linejoin": "round", ...(one.dash && {"stroke-dasharray": "5 5"})}));
  } else {
    const w = Math.max(1, Math.min(step - (step > 6 ? 2 : .5), 64));
    for (let i = 0; i < n; i++) {
      let base = 0;
      for (const one of series) {
        const v = one.values[i]; if (!v) continue;
        const top = Math.min(y(base + v), y(base)), h = Math.abs(y(base + v) - y(base));
        s.append(svg("rect", {x: x(i) - w / 2, width: w, y: top, height: Math.max(.5, h - (kind === "stack" && h > 4 ? 1.5 : 0)), rx: kind === "bar" && w > 6 ? 3 : 0, fill: one.colors ? one.colors[i] : one.color}));
        if (kind === "stack") base += v;
      }
    }
  }
  for (const m of o.marks || []) {
    const half = m.text.length * 4;
    s.append(svg("text", {class: "mark", x: Math.min(Math.max(x(m.i), L + half), W - half), y: y(m.v) - 9, "text-anchor": "middle"}, m.text));
  }
  const cursor = svg("line", {y1: T, y2: H - B, stroke: css("soft"), visibility: "hidden"});
  const hit = svg("rect", {x: L, y: 0, width: W - L, height: H, fill: "transparent"});
  if (kind === "line") s.append(cursor);
  s.append(hit);
  const spot = e => Math.max(0, Math.min(n - 1, Math.floor((e.clientX - s.getBoundingClientRect().left - L) / step)));
  hit.onpointermove = hit.onpointerdown = e => {
    const i = spot(e), tip = $("tip");
    cursor.setAttribute("x1", x(i)); cursor.setAttribute("x2", x(i)); cursor.setAttribute("visibility", "visible");
    const rows = (kind === "stack" ? [...series].reverse() : series).filter(q => q.values[i] != null)
      .map(q => node("span", {}, q.name, node("em", {textContent: num(q.values[i], digits) + unit, style: "font-style:normal"})));
    tip.replaceChildren(node("b", {textContent: tips[i]}), ...rows, ...(o.open ? [node("small", {textContent: "Click to open this day"})] : []));
    tip.hidden = false;
    const r = tip.getBoundingClientRect();
    tip.style.left = Math.max(8, Math.min(innerWidth - r.width - 8, e.clientX + 16)) + "px";
    tip.style.top = Math.max(8, e.clientY - r.height - 14) + "px";
  };
  hit.onpointerleave = hit.onpointercancel = () => { $("tip").hidden = true; cursor.setAttribute("visibility", "hidden"); };
  if (o.open) { hit.style.cursor = "pointer"; hit.onclick = e => { $("tip").hidden = true; o.open(spot(e)); }; }
  const parts = [];
  if (series.length > 1) parts.push(node("div", {className: "legend"}, ...series.map(q => {
    const key = node("i", {className: kind === "line" ? "l" + (q.dash ? " d" : "") : ""});
    key.style[kind === "line" ? "borderTopColor" : "background"] = q.color;
    return node("span", {}, key, q.name);
  })));
  box.replaceChildren(...parts, s);
  const details = box.nextElementSibling;
  if (details?.matches("details.table")) {
    const fill = () => { while (details.children.length > 1) details.lastChild.remove();
      if (details.open) details.append(table(["", ...series.map(q => q.name + (unit ? ` (${unit.trim()})` : ""))], tips.map((t, i) => [t, ...series.map(q => num(q.values[i], digits))]))); };
    details.ontoggle = fill; fill();
  }
}
function table(head, rows) {
  const line = (cells, tag) => node("tr", {}, ...cells.map(c => node(tag, {textContent: c})));
  return node("div", {className: "scroll", tabIndex: 0}, node("table", {}, node("thead", {}, line(head, "th")), node("tbody", {}, ...rows.map(r => line(r, "td")))));
}
function choices(box, items, pick) {
  box.replaceChildren(...items.map(([key, text]) => {
    const b = node("button", {type: "button", textContent: text, onclick: () => pick(key)}); b.dataset.key = key; return b;
  }));
}
const press = (box, key) => box.querySelectorAll("button").forEach(b => b.setAttribute("aria-pressed", b.dataset.key === key));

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
const share = f => MIX.map(m => [m, 100 * (m === "Other" ? f.total - sum(MIX.slice(0, 5).map(g => f.gen[g] || 0)) : f.gen[m] || 0) / f.total]);
const group = (m, i) => m === "Other" ? sum(Object.keys(D.generation).filter(g => !MIX.includes(g)).map(g => D.generation[g][i])) : D.generation[m]?.[i] || 0;
const best = (values, sign) => values.reduce((k, v, i) => v != null && (k < 0 || sign * v > sign * values[k]) ? i : k, -1);

// ---- home ----
function home() {
  const day = D.days[last], price = D.price[last], hours = hoursOf(price.length), low = best(price, -1), high = best(price, 1);
  const f = figures(last, last), usual = figures(Math.max(0, last - 30), last - 1), cents = v => num(v / 10, 1) + "¢";
  $("hero-title").textContent = `Power was cheapest at ${clock(hours[low])}`;
  $("hero-note").textContent = `Wholesale price in each hour of ${long(day)}, cents per kilowatt-hour`;
  chart($("hero-chart"), {kind: "bar", height: 330, labels: hours.map(clock), digits: 1, unit: " ¢/kWh", label: "Wholesale price by hour on the latest day",
    series: [{name: "Price", values: price.map(v => v / 10), colors: price.map((_, i) => css(i === low ? "Hydro" : i === high ? "brick" : "Other"))}],
    marks: [{i: low, v: Math.max(0, price[low] / 10), text: cents(price[low])}, {i: high, v: price[high] / 10, text: cents(price[high])}]});
  const word = (now, before, up, down) => now > before * 1.1 ? up : now < before * .9 ? down : "About the same as usual";
  const top = share(f).slice(0, 5).sort((p, q) => q[1] - p[1])[0];
  const fact = (big, title, text) => node("div", {}, node("strong", {textContent: big}), node("p", {className: "word", textContent: title}), node("p", {textContent: text}));
  $("glance-title").textContent = `${when(day, {weekday: "long", day: "numeric", month: "long"})} at a glance`;
  $("glance").replaceChildren(
    fact(cents(f.price), word(f.price, usual.price, "More expensive than usual", "Cheaper than usual"), `Average wholesale price of one kilowatt-hour, about one washing-machine load. The 30 days before averaged ${cents(usual.price)}.`),
    fact(num(f.renewable) + "%", word(f.renewable, usual.renewable, "Greener than usual", "Less green than usual"), `Share from wind, sun, water and other renewables. ${top[0]} made the most, with ${num(top[1])}%.`),
    fact(clock(f.peak.hour), "The busiest hour", `The country drew ${num(f.peak.v / 1000, 1)} gigawatts, roughly the output of ${num(f.peak.v / 1000)} large nuclear reactors.`));
}

// ---- explore ----
let range = [0, 0], metric = "price";
const PRESETS = {1: "Latest day", 7: "Last 7 days", 30: "Last 30 days", 365: "Last 12 months", all: "Everything"};
const METRICS = {
  price: {name: "Price", title: "Wholesale price", unit: " €/MWh", digits: 0, hourly: i => D.price[i], daily: i => mean(D.price[i])},
  use: {name: "Demand", title: "How much power was used", unit: " GW", digits: 1, hourly: i => D.demand[i].map(v => v / 1000), daily: i => mean(D.demand[i]) / 1000},
  green: {name: "Renewables", title: "Share from renewables", unit: "%", digits: 0, daily: i => figures(i, i).renewable},
  heat: {name: "Temperature", title: "Average temperature", unit: " °C", digits: 1, daily: i => D.temperature[i]},
};
const go = (a, b) => { location.hash = `explore/${D.days[a]}/${D.days[b]}`; };
const preset = key => go(key === "all" ? 0 : Math.max(0, last - key + 1), last);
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
  range = [a, b];
  const n = b - a + 1, f = figures(a, b), before = a - n >= 0 ? figures(a - n, a - 1) : null;
  const period = n === 1 ? long(D.days[a]) : `${full(D.days[a])} to ${full(D.days[b])}`;
  $("from").value = D.days[a]; $("to").value = D.days[b];
  $("earlier").disabled = a === 0; $("later").disabled = b === last;
  press($("presets"), Object.keys(PRESETS).find(k => b === last && a === (k === "all" ? 0 : Math.max(0, last - k + 1))));
  const prior = n === 1 ? "the day before" : `the ${n} days before`, change = before && 100 * (f.price / before.price - 1);
  const top = share(f).slice(0, 5).sort((p, q) => q[1] - p[1])[0];
  $("finding").textContent = (change == null || before.price <= 1 ? `Power cost ${num(f.price)} €/MWh on average. ` :
    Math.abs(change) < 3 ? `Power cost about the same as ${prior}. ` : change > 100 ? `Power cost ${num(f.price / before.price, 1)} times as much as ${prior}. ` :
    `Power was ${num(Math.abs(change))}% ${change < 0 ? "cheaper" : "more expensive"} than ${prior}. `) +
    `${top[0]} was the largest source, with ${num(top[1])}% of the total.`;
  const tile = (name, value, note) => node("div", {}, node("span", {textContent: name}), node("strong", {textContent: value}), node("small", {textContent: note}));
  const was = text => before ? `${text} ${prior}` : "No earlier period to compare";
  $("tiles").replaceChildren(
    tile("Average price", num(f.price) + " €/MWh", was(`${num(before?.price)} in`)),
    tile("From renewables", num(f.renewable) + "%", was(`${num(before?.renewable)}% in`)),
    tile(n === 1 ? "Electricity used" : "Used per day", num(f.use / n) + " GWh", was(`${num(before?.use / n)} in`)),
    tile("Busiest hour", num(f.peak.v / 1000, 1) + " GW", `${(n > 300 ? full : brief)(f.peak.day)} at ${clock(f.peak.hour)}`));
  trend();
  const parts = share(f), most = Math.max(...parts.map(p => p[1]));
  $("mix-note").textContent = `Share of all electricity generated, ${period}`;
  $("mix").replaceChildren(...parts.map(([m, v]) => { const bar = node("i"); bar.style.width = 100 * v / most + "%"; bar.style.background = css(m); return node("div", {}, node("span", {textContent: m}), bar, node("b", {textContent: num(v) + "%"})); }));
  const low = best(f.hours, -1), high = best(f.hours, 1);
  $("hours-title").textContent = `Cheapest around ${clock(low)}, dearest around ${clock(high)}`;
  chart($("hours"), {kind: "bar", height: 262, labels: f.hours.map((_, h) => clock(h)), unit: " €/MWh", label: "Average price at each hour of the day",
    series: [{name: "Price", values: f.hours, colors: f.hours.map((_, i) => css(i === low ? "Hydro" : i === high ? "brick" : "Other"))}]});
  $("stack-panel").hidden = n < 2;
  if (n > 1) {
    const size = n <= 45 ? "day" : n <= 200 ? "week" : "month", list = buckets(a, b, size);
    $("stack-note").textContent = size === "day" ? "Electricity generated each day, GWh" : `Average electricity generated per day in each ${size}, GWh`;
    chart($("stack"), {kind: "stack", height: 340, labels: list.map(k => k.label), tips: list.map(k => k.tip), unit: " GWh", label: "Generation by source over time",
      open: size === "day" ? i => go(a + i, a + i) : null,
      series: MIX.map(m => ({name: m, color: css(m), values: list.map(k => mean(k.days.map(i => group(m, i))))}))});
  }
}
function trend() {
  const [a, b] = range, n = b - a + 1, m = METRICS[n === 1 && !METRICS[metric].hourly ? "price" : metric];
  $("metrics").querySelectorAll("button").forEach(x => { x.disabled = n === 1 && !METRICS[x.dataset.key].hourly; });
  press($("metrics"), Object.keys(METRICS).find(k => METRICS[k] === m));
  const common = {kind: "line", height: 320, unit: m.unit, digits: m.digits, zero: m !== METRICS.heat, label: m.title + " over time"};
  const look = {name: m.name, color: css("Wind")};
  $("trend-title").textContent = m.title;
  if (m.hourly && n <= 14) {
    const labels = [], tips = [], values = [], ticks = [];
    for (let i = a; i <= b; i++) { const v = m.hourly(i), h = hoursOf(v.length); if (n > 1) ticks.push(values.length + 12);
      v.forEach((one, k) => { values.push(one); labels.push(n === 1 ? clock(h[k]) : brief(D.days[i])); tips.push(`${brief(D.days[i])}, ${clock(h[k])}`); }); }
    $("trend-note").textContent = `Every hour,${m.unit}`;
    return chart($("trend"), {...common, labels, tips, ticks: n > 1 ? ticks : null, series: [{...look, values}]});
  }
  const list = buckets(a, b, n > 400 ? "week" : "day");
  $("trend-note").textContent = `${n > 400 ? "Weekly" : "Daily"} average,${m.unit.startsWith("%") ? " %" : m.unit}`;
  chart($("trend"), {...common, labels: list.map(k => n > 200 ? when(D.days[k.days[0]], {month: "short", year: "2-digit"}) : k.label), tips: list.map(k => k.tip),
    open: n <= 400 ? i => go(a + i, a + i) : null, series: [{...look, values: list.map(k => mean(k.days.map(m.daily)))}]});
}

// ---- forecast ----
const error = (guess, actual) => mean(guess.map((v, i) => 100 * Math.abs(v - actual[i]) / actual[i]));
let fcDays;
function forecast(day) {
  const f = D.forecast[day], actual = D.demand[at[day]], hours = hoursOf(f.model.length), gw = list => list.map(v => v / 1000), top = best(f.model, 1);
  $("fc-day").value = day; $("fc-earlier").disabled = day === fcDays[0]; $("fc-later").disabled = day === fcDays.at(-1);
  press($("fc-days"), day); $("fc-title").textContent = long(day);
  if (actual) {
    const e = error(f.model, actual), b = error(f.baseline, actual);
    $("fc-finding").textContent = `The forecast was off by ${num(e, 1)}% on average. Simply copying the same hours of the week before would have been off by ${num(b, 1)}%` + (e > b ? ", so on this day the simple guess was better." : ".");
  } else $("fc-finding").textContent = `The model expects the highest demand at ${clock(hours[top])}, about ${num(f.model[top] / 1000, 1)} gigawatts. The real figures were not in yet when this data was saved.`;
  chart($("fc-chart"), {kind: "line", height: 360, zero: false, labels: hours.map(clock), unit: " GW", digits: 1, label: "Actual demand, model forecast and last week's demand by hour",
    series: [...(actual ? [{name: "What happened", color: css("Wind"), values: gw(actual)}] : []), {name: "Model forecast", color: css("Solar"), values: gw(f.model)},
      {name: "Same hour the week before", color: css("Other"), dash: true, values: gw(f.baseline)}]});
}
function scores() {
  const r = D.model, t = r.overall, kinds = [["Working days", "working day"], ["Weekends", "weekend"], ["Regional holidays", "regional holiday"], ["National holidays", "national holiday"]];
  const most = Math.max(...kinds.map(k => r.by_day_type[k[1]].baseline_mape));
  $("score-title").textContent = `Average error: ${num(t.model_mape, 1)}%, against ${num(t.baseline_mape, 1)}% for copying last week`;
  $("score-note").textContent = `Measured on ${num(t.hours)} hours, ${full(r.test[0])} to ${full(r.test[1])}, that the model had not seen. Shorter bars are better.`;
  $("scores").replaceChildren(...kinds.map(([title, key]) => node("div", {}, node("h3", {textContent: title}), ...[["Model", "model_mape", "Solar"], ["Copy last week", "baseline_mape", "Other"]].map(([name, field, color]) => {
    const v = r.by_day_type[key][field], bar = node("i"); bar.style.width = 100 * v / most + "%"; bar.style.background = css(color);
    return node("div", {}, node("span", {textContent: name}), bar, node("b", {textContent: num(v, 1) + "%"}));
  }))));
  $("weakness").textContent = `On ${num(100 - r.days_model_beats_baseline_pct)}% of days, copying last week was closer. The worst day was ${full(r.worst_days[0].date)}, off by ${num(r.worst_days[0].model_mape, 1)}%.`;
}

// ---- ask ----
function answer(r) {
  $("asked").textContent = r.question; $("reply").textContent = r.answer; $("sql").textContent = r.sql; $("proof").hidden = !r.sql;
  $("answer-chart").replaceChildren(); drawings.delete($("answer-chart"));
  if (!r.sql) return;
  const pretty = c => { const t = c.replaceAll("_", " "); return t[0].toUpperCase() + t.slice(1); };
  $("rows").replaceChildren(table(r.columns.map(pretty), r.rows.slice(0, 200).map(row => row.map(v => typeof v === "number" ? v.toLocaleString("en-GB", {maximumFractionDigits: 2, useGrouping: Math.abs(v) >= 1e4}) : String(v ?? "")))));
  const measures = r.columns.map((_, i) => i).filter(i => i && r.rows.every(row => row[i] == null || typeof row[i] === "number"));
  if (r.chart === "none" || r.rows.length < 2 || !measures.length) return;
  // Several measures share the axis only when they are of a similar size; otherwise the last one is drawn.
  const size = i => Math.max(...r.rows.map(row => Math.abs(row[i] || 0))), sizes = measures.map(size);
  const drawn = measures.length < 4 && Math.max(...sizes) < 8 * Math.min(...sizes) ? measures : measures.slice(-1);
  const rows = [...r.rows].slice(0, 400), first = rows[0][0];
  if (typeof first === "number" || /^\d{4}-/.test(first)) rows.sort((p, q) => p[0] > q[0] ? 1 : -1);
  const monthly = rows.every(row => /^\d{4}-\d\d-01$/.test(row[0]));
  const text = v => monthly ? when(v, {month: "short"}) : /^\d{4}-\d\d-\d\d$/.test(v) ? brief(v) : /hour/i.test(r.columns[0]) && typeof v === "number" ? clock(v) : String(v);
  const colors = ["Wind", "Solar", "Hydro"];
  chart($("answer-chart"), {kind: r.chart === "bar" && drawn.length === 1 ? "bar" : "line", height: 260, digits: size(drawn[0]) < 100 ? 1 : 0, labels: rows.map(row => text(row[0])), label: "Chart of the result",
    series: drawn.map((c, k) => ({name: pretty(r.columns[c]), color: css(colors[k]), values: rows.map(row => row[c])}))});
}
let asking = 0;
async function send(question) {
  const id = ++asking, button = $("ask-form").querySelector("button");
  button.disabled = true;
  answer({question, answer: "Working on it. This takes a few seconds…", sql: ""});
  let r;
  try {
    const res = await fetch("ask", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({question})});
    r = await res.json(); if (!res.ok) throw new Error(r.error);
  } catch (e) { r = {answer: "That did not work: " + e.message, sql: ""}; }
  if (id === asking) { answer({...r, question}); button.disabled = false; }
}
function ask() {
  const items = D.answers.items;
  $("examples-title").textContent = D.live ? "Or try one of these" : "Pick a question";
  choices($("examples"), items.map((q, i) => [String(i), q.question]), k => {
    press($("examples"), k);
    if (D.live) { $("q").value = items[k].question; send(items[k].question); }
    else { answer(items[k]); if (innerWidth <= 900) $("answer").scrollIntoView(); }
  });
  $("ask-form").hidden = !D.live;
  $("ask-form").onsubmit = e => { e.preventDefault(); press($("examples"), ""); send($("q").value.trim()); };
  $("ask-note").textContent = D.live ? "Each new question uses a tiny amount of the owner’s Claude API credit."
    : `These are the assistant’s own answers, recorded on ${full(D.answers.asked)}. Typing your own question works only in the version on the author’s computer, because every question costs money and needs the database.`;
  press($("examples"), "0"); answer(items[0]);
}

// ---- how it works ----
function about() {
  const e = D.example; if (!e) return;
  const wrong = best(e.reported.map((v, i) => v - e.used[i]), 1), hours = hoursOf(e.used.length);
  chart($("example"), {kind: "line", height: 320, labels: hours.map(clock), unit: " GW", digits: 1, label: "Published and adjusted demand on one day",
    series: [{name: "As published", color: css("brick"), values: e.reported.map(v => v / 1000)}, {name: "After our adjustment", color: css("Wind"), values: e.used.map(v => v / 1000)}],
    marks: [{i: wrong, v: e.reported[wrong] / 1000, text: `${full(e.day)}, ${clock(hours[wrong])}`}]});
}

// ---- moving between sections ----
const known = d => /^\d{4}-\d\d-\d\d$/.test(d || "") && d in at;
function route(first) {
  const [name, x, y] = location.hash.slice(1).split("/"), views = [...document.querySelectorAll("[data-view]")];
  const view = views.some(v => v.dataset.view === name) ? name : "home", changed = views.find(v => !v.hidden)?.dataset.view !== view;
  views.forEach(v => { v.hidden = v.dataset.view !== view; });
  document.querySelectorAll("nav a").forEach(a => a.hash === "#" + view ? a.setAttribute("aria-current", "page") : a.removeAttribute("aria-current"));
  $("tip").hidden = true;
  if (view === "explore") known(x) && known(y) && x <= y ? explore(at[x], at[y]) : explore(Math.max(0, last - 6), last);
  if (view === "forecast") forecast(D.forecast[x] ? x : fcDays.at(-1));
  if (changed && !first) scrollTo(0, 0);
}
async function start() {
  const res = await fetch("data.json"); if (!res.ok) throw new Error(res.status);
  D = await res.json(); last = D.days.length - 1; at = Object.fromEntries(D.days.map((d, i) => [d, i])); fcDays = Object.keys(D.forecast).sort();
  $("loading").hidden = true; document.querySelector("main").hidden = false;
  $("fresh").textContent = `Latest complete day: ${long(D.days[last])}.`;
  for (const id of ["from", "to"]) { $(id).min = D.days[0]; $(id).max = D.days[last];
    $(id).onchange = () => { let a = $("from").value, b = $("to").value; if (!known(a) || !known(b)) return; if (a > b) id === "from" ? b = a : a = b; location.hash = `explore/${a}/${b}`; }; }
  choices($("presets"), Object.entries(PRESETS), preset);
  choices($("metrics"), Object.entries(METRICS).map(([k, m]) => [k, m.name]), k => { metric = k; trend(); });
  const move = way => { const [a, b] = range, n = b - a + 1, s = way < 0 ? Math.max(0, a - n) : Math.min(last - n + 1, a + n); go(s, s + n - 1); };
  $("earlier").onclick = () => move(-1); $("later").onclick = () => move(1);
  const open = day => { location.hash = "forecast/" + day; };
  const worst = D.model.worst_days[0].date;
  choices($("fc-days"), [[fcDays.at(-1), "Next forecast"], [D.days[last], "Latest result"], ["2026-12-25", "Christmas Day"], [worst, "Worst day"]].filter(([d]) => D.forecast[d]), open);
  $("fc-day").min = fcDays[0]; $("fc-day").max = fcDays.at(-1);
  $("fc-day").onchange = () => D.forecast[$("fc-day").value] && open($("fc-day").value);
  $("fc-earlier").onclick = () => open(shift($("fc-day").value, -1)); $("fc-later").onclick = () => open(shift($("fc-day").value, 1));
  home(); scores(); ask(); about(); route(true);
  onhashchange = () => route();
}
start().catch(e => { $("loading").textContent = "The data could not be loaded. Please reload the page."; console.error(e); });
}
