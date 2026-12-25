// The spiral of every day on the Profile page.
import { el, go, nice, num, stain, tip, untip } from "./ui.js";

const DAY = 864e5, still = matchMedia("(prefers-reduced-motion:reduce)").matches, css = v => getComputedStyle(document.getElementById("main")).getPropertyValue(v.slice(4, -1)).trim();

// days: [[day, {service: count}]]. One turn is one year, January at the top. A longer tick is a busier day.
export function spiral({ days, sources }) {
  const canvas = el("canvas", { role: "img", "aria-label": `${num(days.length)} days with activity, one turn per year. Records lists the same days.` }), box = el("div", { class: "lens" }, canvas), colour = {};
  const list = days.map(([day, by]) => {
    const t = Date.parse(day), y = +day.slice(0, 4), start = Date.UTC(y, 0, 1), turn = (t - start) / (Date.UTC(y + 1, 0, 1) - start), n = Object.values(by).reduce((a, b) => a + b, 0);
    return { day, by, n, at: y + turn, turn, top: Object.keys(by).reduce((a, b) => by[a] >= by[b] ? a : b) };
  });
  const first = Math.floor(list[0]?.at ?? 0), end = list.at(-1)?.at ?? 1, most = Math.max(...list.map(d => d.n), 1); let size = 0, on = null, shown = still ? 1 : 0;
  const place = d => { const R = size / 2, gap = R * 0.8 / (end - first + 1), r = R * 0.15 + (d.at - first) * gap, a = d.turn * 2 * Math.PI; return { R, gap, r, a, len: Math.max(1.5, Math.sqrt(d.n / most) * 1.5 * gap) }; };
  let done = 0, base = null;   // ticks already painted, and the finished picture
  const line = (c, d, wide, reach) => { const { r, a, len } = place(d), s = Math.sin(a), o = -Math.cos(a); c.lineWidth = wide; c.beginPath(); c.moveTo(r * s, r * o); c.lineTo((r + len * reach) * s, (r + len * reach) * o); c.stroke(); };
  function draw() {   // each tick is painted once; pointing at a day only puts the finished picture back and adds one line
    if (!size) return;
    const c = canvas.getContext("2d"), k = devicePixelRatio || 1; c.setTransform(k, 0, 0, k, 0, 0); if (base || !done) c.clearRect(0, 0, size, size);
    if (base) c.drawImage(base, 0, 0, size, size); c.translate(size / 2, size / 2);
    if (!base) {
      const to = Math.ceil(list.length * shown); for (const d of list.slice(done, to)) { c.strokeStyle = colour[d.top] ??= css(stain(d.top)); line(c, d, Math.max(1.1, place(d).r * 2 * Math.PI / 366 * 0.8), 1); }
      done = to; if (shown < 1) return;
      c.fillStyle = css("var(--ink)"); c.font = "600 12px Segoe UI, sans-serif"; c.textAlign = "center"; c.strokeStyle = css("var(--field)"); c.lineWidth = 5;
      for (let y = first; y <= end; y++) if (y % 2 === 0) { const { r } = place({ at: y, turn: 0, n: 0 }); c.strokeText(y, 0, -r - 2); c.fillText(y, 0, -r - 2); }
      base = el("canvas"); base.width = canvas.width; base.height = canvas.height; base.getContext("2d").drawImage(canvas, 0, 0);
    }
    if (on) { c.strokeStyle = css("var(--ink)"); line(c, on, 5, 1.25); }
  }
  let t0 = 0; const step = t => { t0 ||= t; shown = Math.min(1, (t - t0) / 1300); draw(); if (shown < 1 && canvas.isConnected) requestAnimationFrame(step); };
  new ResizeObserver(() => { const w = Math.floor(box.clientWidth); if (!w || w === size) return; const fresh = !size; size = w; canvas.width = canvas.height = w * (devicePixelRatio || 1); done = 0; base = null; if (fresh && !still) { requestAnimationFrame(step); setTimeout(() => { if (shown < 1) { shown = 1; draw(); } }, 2500); } else draw(); }).observe(box);
  function near(e) {
    const b = canvas.getBoundingClientRect(), x = e.clientX - b.x - size / 2, y = e.clientY - b.y - size / 2, r = Math.hypot(x, y); let best = null, score = 14;
    for (const d of list) { const p = place(d), over = Math.max(p.r - r, r - p.r - p.len, 0), side = Math.abs(Math.atan2(Math.sin(p.a - Math.atan2(x, -y)), Math.cos(p.a - Math.atan2(x, -y)))) * r, s = over + side; if (s < score) { score = s; best = d; } }
    return best;
  }
  canvas.addEventListener("pointermove", e => {
    const d = near(e); if (d !== on) { on = d; draw(); }
    if (!d) return untip();
    tip(e, new Date(Date.parse(d.day)).toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" }), sources.filter(s => d.by[s]).map(s => [num(d.by[s]), nice(s), stain(s)]));
  });
  canvas.addEventListener("pointerleave", () => { on = null; draw(); untip(); });
  canvas.addEventListener("click", e => { const d = on ?? near(e); if (d) go("day", { day: d.day }); });
  return box;
}
