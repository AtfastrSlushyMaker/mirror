// Bars, split bar, clock dial, link grid and small trend graphs.
import { mark } from "./icons.js";
import { fade, FMT, plot } from "./charts.js";
import { el, go, hot, key, more, num, pct, reveal, SERIES, svg } from "./ui.js";

const DATA = "var(--data)", DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], hh = h => String(h).padStart(2, "0") + ":00";

// rows: [[label, [values], argument for pick]]
export function bars(rows, { names = [], colours = names.length > 1 ? SERIES : [DATA], unit = "number", pick, max = 0, logos } = {}) {
  const f = FMT[unit], sum = r => r[1].reduce((a, b) => a + b, 0), lone = names.length < 2 && !max; max ||= Math.max(...rows.map(sum), 1e-9);
  return el("div", {}, names.length > 1 && key(names.map((n, i) => [n, colours[i]])), reveal(el("div", { class: "bars" }, rows.map((r, row) => {
    const b = el(pick ? "button" : "div", pick ? { type: "button" } : {}, el("span", { class: "name" }, logos && mark(String([r[2] ?? r[0]].flat().at(-1)), logos, 18), r[0]),
      el("span", { class: "track" }, r[1].map((v, i) => v ? el("i", { style: { width: v / max * 100 + "%", "--i": Math.min(row, 14), "--c": lone && sum(r) < max ? `color-mix(in oklab, ${colours[i]} 52%, var(--bg))` : colours[i] } }) : null)), el("span", { class: "n", text: f(sum(r)) }));
    return names.length > 1 || pick ? hot(b, r[0], names.length > 1 ? r[1].map((v, i) => [f(v), names[i], colours[i]]).filter((_, i) => r[1][i]) : [[f(sum(r)), names[0] ?? "records", colours[0]]], pick && (() => pick(r[2] ?? r[0]))) : b;
  }))));
}

export function split(parts, pick) {
  const total = parts.reduce((s, p) => s + p[1], 0) || 1;
  return el("div", {}, el("div", { class: "split" }, parts.map(([n, v], i) => hot(el("i", { class: v / total < 0.12 ? "thin" : null, style: { width: v / total * 100 + "%", "--c": SERIES[i] }, text: v / total < 0.12 ? "" : pct(v / total) }), n, [[num(v), pct(v / total), SERIES[i]]], pick && (() => pick(n))))), key(parts.map(([n, v], i) => [`${n}: ${num(v)}`, SERIES[i]])));
}

const arc = (r0, r1, a0, a1) => { const p = (r, a) => `${r * Math.sin(a)},${-r * Math.cos(a)}`; return `M${p(r0, a0)}L${p(r1, a0)}A${r1},${r1} 0 0 1 ${p(r1, a1)}L${p(r0, a1)}A${r0},${r0} 0 0 0 ${p(r0, a0)}Z`; };

// heat: [[weekday, hour, count]]. A 24-hour clock with midnight at the top and one ring per weekday.
// Click an hour to read it; `where` narrows that to one service or kind.
export function dial(heat, where = {}) {
  const at = Object.fromEntries(heat.map(([w, h, n]) => [`${w}-${h}`, n])), v = (w, h) => at[`${w}-${h}`] ?? 0, max = Math.max(...heat.map(x => x[2]), 1), R = 250, IN = 82, W = (R - IN) / 7, step = Math.PI / 12;
  const cells = DAYS.flatMap((d, w) => [...Array(24).keys()].map(h => hot(svg("path", { d: arc(IN + W * w + 1.5, IN + W * (w + 1) - 1, h * step + 0.012, (h + 1) * step - 0.012), style: { fill: `color-mix(in oklab, var(--data) ${Math.round((v(w, h) / max) ** 0.75 * 100)}%, var(--card))` } }), `${d}, ${hh(h)}`, [[num(v(w, h)), "records"]], v(w, h) ? () => go("records", { ...where, wd: w, hour: h }) : null)));
  const marks = [0, 3, 6, 9, 12, 15, 18, 21].map(h => svg("text", { x: (R + 24) * Math.sin(h * step), y: -(R + 24) * Math.cos(h * step) + 5, "text-anchor": "middle", text: hh(h) }));
  return el("div", { class: "dial" }, svg("svg", { viewBox: "-300 -292 600 584", role: "img", "aria-label": "Activity by hour and weekday on a 24-hour clock" }, cells, marks,
    svg("text", { class: "strong", y: -4, "text-anchor": "middle", text: "Mon inside" }), svg("text", { y: 16, "text-anchor": "middle", text: "Sun outside" })), more(["", ...DAYS], [...Array(24).keys()].map(h => [hh(h), ...DAYS.map((_, w) => v(w, h))])));
}

// pairs: [{a, b, r, noise, days}]. Bigger circle, stronger link.
export function grid(pairs) {
  const names = [...new Set(pairs.flatMap(p => [p.a, p.b]))], find = (a, b) => pairs.find(p => (p.a === a && p.b === b) || (p.a === b && p.b === a));
  return plot(w => {
    const L = 148, c = Math.min(104, (w - L - 6) / (names.length - 1)), n = names.length;
    return svg("svg", { width: w, height: c * (n - 1) + 118, role: "img", "aria-label": "How strongly each pair of activities goes together" }, names.slice(1).map((a, i) => [svg("text", { x: L - 12, y: c * i + c / 2 + 5, "text-anchor": "end", text: a }),
      names.slice(0, i + 1).map((b, j) => { const p = find(a, b); if (!p) return null; const sure = Math.abs(p.r) >= p.noise * 1.5, x = L + c * j + c / 2, y = c * i + c / 2, s = (p.r > 0 ? "+" : "") + p.r.toFixed(2);
        return hot(svg("g", { tabindex: 0, role: "img", "aria-label": `${a} and ${b}: ${s}` }, svg("rect", { x: x - c / 2 + 1, y: y - c / 2 + 1, width: c - 2, height: c - 2, rx: 8, fill: "var(--card)" }), svg("circle", { cx: x, cy: y, r: Math.max(3, Math.sqrt(Math.abs(p.r)) * c * 0.46), fill: !sure ? "var(--rest)" : p.r > 0 ? "var(--data)" : "var(--messenger)" })),
          `${a} and ${b}`, [[s, sure ? (p.r > 0 ? "busy on the same days" : "one busy, the other quiet") : "no clear link"], [num(p.days), "days compared"]]); })]),
      names.slice(0, -1).map((b, j) => svg("text", { transform: `translate(${L + c * j + c / 2 + 4},${c * (n - 1) + 18}) rotate(-38)`, "text-anchor": "end", text: b })));
  });
}

export function spark(labels, values, { colour = DATA, unit = "number", h = 96 } = {}) {
  const max = Math.max(...values, 1e-9), top = values.indexOf(max);
  return plot(w => {
    const x = i => 6 + i * (w - 12) / Math.max(1, values.length - 1), y = v => h - 20 - v / max * (h - 40), d = values.map((v, i) => `${i ? "L" : "M"}${x(i)},${y(v)}`).join(""), [def, paint] = fade(colour);
    return svg("svg", { width: w, height: h, "aria-hidden": "true" }, def, svg("path", { class: "area", d: `${d}L${x(values.length - 1)},${h - 20}L${x(0)},${h - 20}Z`, fill: paint }), svg("path", { class: "ink", pathLength: 1, d, fill: "none", style: { stroke: colour }, "stroke-width": 2.5, "stroke-linejoin": "round" }), svg("circle", { cx: x(top), cy: y(max), r: 5, fill: colour, stroke: "var(--bg)", "stroke-width": 2 }),
      svg("text", { x: x(0), y: h - 3, text: labels[0] }), svg("text", { x: x(values.length - 1), y: h - 3, "text-anchor": "end", text: labels.at(-1) }), svg("text", { class: "strong", x: Math.max(26, Math.min(w - 26, x(top))), y: y(max) - 9, "text-anchor": "middle", text: FMT[unit](max) }));
  });
}
