// Column and line charts. They redraw to fit their space, answer hover and keyboard, and come with a table.
import { clock, date, el, hot, key, more, num, pct, reveal, svg, tip, untip } from "./ui.js";

export const FMT = { number: num, percent: pct, clock };
const soft = c => `color-mix(in oklab, ${c} 52%, var(--bg))`; let ids = 0;   // one series: the peak keeps its full color
export const fade = c => { const id = `fade${++ids}`; return [svg("linearGradient", { id, x1: 0, x2: 0, y1: 0, y2: 1 }, svg("stop", { offset: 0, style: { "stop-color": c, "stop-opacity": .42 } }), svg("stop", { offset: 1, style: { "stop-color": c, "stop-opacity": 0 } })), `url(#${id})`]; };
const short = n => n >= 1e4 ? +(n / 1e3).toFixed(n < 1e5 && n % 1e3 ? 1 : 0) + "K" : num(n);

export function plot(draw) {
  const box = el("div", { class: "plot" }); let last = 0;
  new ResizeObserver(() => { const w = Math.floor(box.clientWidth); if (w && w !== last) { last = w; box.replaceChildren(draw(w)); } }).observe(box);
  return reveal(box);
}
function ticks(lo, hi, n = 4) {
  const raw = (hi - lo) / n || 1, p = 10 ** Math.floor(Math.log10(raw)), step = [1, 2, 2.5, 5, 10].map(x => x * p).find(x => x >= raw * 0.999), out = [];
  for (let v = Math.floor(lo / step) * step; v < hi + step * 0.999; v += step) out.push(+v.toFixed(6));
  return out;
}
const cap = (x, y, w, h, r) => `M${x},${y + h}V${y + r}Q${x},${y} ${x + r},${y}H${x + w - r}Q${x + w},${y} ${x + w},${y + r}V${y + h}Z`;
const axis = (T, y, x0, x1, f) => T.map(t => [svg("line", { class: "grid", x1: x0, x2: x1, y1: y(t), y2: y(t) }), svg("text", { x: x0 - 10, y: y(t) + 4, "text-anchor": "end", text: f(t) })]);
const wide = labels => 14 + 7.5 * Math.max(...labels.map(l => String(l).length)), every = (n, room, need) => Math.max(1, Math.ceil(n * need / room));
const wrap = (labels, series, unit, box) => el("div", {}, series.length > 1 && key(series.map(s => [s[0], s[1]])), box,
  more(["", ...series.map(s => s[0])], labels.map((l, i) => [String(l), ...series.map(s => s[2][i] == null ? "" : unit === "number" ? s[2][i] : FMT[unit](s[2][i]))])));

// series: [[name, colour, values]]
export function columns(raw, series, { h = 280, unit = "number", pick, label = "Columns" } = {}) {
  const labels = raw.map(date), f = FMT[unit], total = labels.map((_, i) => series.reduce((s, x) => s + x[2][i], 0)), T = ticks(0, Math.max(...total, unit === "percent" ? 0.01 : 1)), top = total.indexOf(Math.max(...total));
  return wrap(labels, series, unit, plot(w => {
    const L = 50, y = v => h - 28 - v / T.at(-1) * (h - 50), band = (w - L) / labels.length, bw = Math.min(56, Math.max(2, band * 0.68)), skip = every(labels.length, w - L, wide(labels));
    const one = (l, i) => {
      let at = 0; const x = L + band * i + (band - bw) / 2, last = series.findLastIndex(s => s[2][i] > 0);
      const parts = series.map((s, k) => {
        const v = s[2][i]; if (!v) return null;
        const y1 = y(at + v), hh = Math.max(1, y(at) - y1 - (at ? 2 : 0)); at += v;
        return svg("path", { style: { fill: series.length === 1 && total[i] < total[top] ? soft(s[1]) : s[1] }, d: k === last ? cap(x, y1, bw, hh, Math.min(7, hh, bw / 2)) : `M${x},${y1}h${bw}v${hh}h${-bw}Z` });
      });
      const g = svg("g", { tabindex: labels.length < 40 ? 0 : null, role: "img", "aria-label": `${l}: ${f(total[i])}` }, svg("rect", { x: L + band * i, y: 0, width: band, height: h - 28, fill: "transparent" }), svg("g", { class: "col", style: { "--i": i / labels.length } }, parts),
        i === top && svg("text", { class: "strong", x: x + bw / 2, y: y(total[i]) - 8, "text-anchor": "middle", text: unit === "number" ? short(total[i]) : f(total[i]) }));
      hot(g, l, series.length > 1 ? [[f(total[i]), "in total"], ...series.filter(s => s[2][i]).map(s => [f(s[2][i]), s[0], s[1]])] : [[f(total[i]), series[0][0], series[0][1]]], pick && (() => pick(i)));
      return [g, i % skip === 0 && svg("text", { x: x + bw / 2, y: h - 8, "text-anchor": "middle", text: l })];
    };
    return svg("svg", { width: w, height: h, role: "group", "aria-label": label }, axis(T, y, L, w, unit === "number" ? short : f), labels.map(one));
  }));
}

export function lines(raw, series, { h = 280, unit = "number", zero = true, pick, label = "Lines" } = {}) {
  const labels = raw.map(date), f = FMT[unit], all = series.flatMap(s => s[2]), low = zero ? 0 : Math.floor(Math.min(...all)), T = ticks(low, Math.max(...all) > low ? Math.max(...all) : low + 1), n = labels.length - 1;
  return wrap(labels, series, unit, plot(w => {
    const L = 56, R = 16, span = w - L - R, x = i => L + i * span / Math.max(1, n), y = v => h - 28 - (v - T[0]) / (T.at(-1) - T[0]) * (h - 50), skip = every(labels.length, span, wide(labels)), hold = i => Math.max(0, Math.min(n, i));
    const hair = svg("line", { y1: 8, y2: h - 28, stroke: "var(--dim)", visibility: "hidden" }), dots = series.map(s => svg("circle", { r: 6, fill: s[1], stroke: "var(--bg)", "stroke-width": 2, visibility: "hidden" })); let at = n;
    const show = (e, i) => {
      for (const k of ["x1", "x2"]) hair.setAttribute(k, x(i));
      dots.forEach((d, k) => { d.setAttribute("cx", x(i)); d.setAttribute("cy", y(series[k][2][i] ?? 0)); d.setAttribute("visibility", series[k][2][i] == null ? "hidden" : "visible"); });
      hair.setAttribute("visibility", "visible"); tip(e, labels[i], series.filter(s => s[2][i] != null).map(s => [f(s[2][i]), s[0], s[1]]));
    };
    const hide = () => { untip(); [hair, ...dots].forEach(m => m.setAttribute("visibility", "hidden")); };
    const move = e => { const r = e.currentTarget.getBoundingClientRect(); at = hold(Math.round((e.clientX - r.x - L) / span * n)); show(e, at); };
    const keys = e => { if (e.key === "Enter" && pick) return pick(at); const d = { ArrowLeft: -1, ArrowRight: 1 }[e.key]; if (!d) return; e.preventDefault(); at = hold(at + d); const r = e.currentTarget.getBoundingClientRect(); show({ clientX: r.x + x(at), clientY: r.y + 40 }, at); };
    const path = s => s[2].map((v, i) => v == null ? "" : `${i && s[2][i - 1] != null ? "L" : "M"}${x(i)},${y(v)}`).join("");   // a year without data is a gap, not a zero
    return svg("svg", { width: w, height: h, tabindex: 0, role: "img", "aria-label": `${label}. Arrow keys read each point.`, class: pick ? "pick" : null, onclick: pick ? () => pick(at) : null, onpointermove: move, onpointerleave: hide, onblur: hide, onkeydown: keys },
      svg("rect", { width: w, height: h, fill: "transparent" }), axis(T, y, L, w, unit === "number" ? short : f), labels.map((l, i) => i % skip === 0 && svg("text", { x: x(i), y: h - 8, "text-anchor": "middle", text: l })),
      series.map(s => { const [def, paint] = fade(s[1]); return [series.length === 1 && [def, svg("path", { class: "area", d: `${path(s)}L${x(n)},${y(T[0])}L${x(0)},${y(T[0])}Z`, fill: paint })], svg("path", { class: "ink", pathLength: 1, d: path(s), fill: "none", style: { stroke: s[1] }, "stroke-width": 3, "stroke-linejoin": "round", "stroke-linecap": "round" })]; }),
      series.map(s => s[2][n] != null && svg("circle", { cx: x(n), cy: y(s[2][n]), r: 5, fill: s[1], stroke: "var(--bg)", "stroke-width": 2 })), hair, dots);
  }));
}
