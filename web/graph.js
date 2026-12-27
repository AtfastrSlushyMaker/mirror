// People, subjects, channels and games as dots, laid out in the circles the data falls into. Pick one to see what it is tied to and why.
import { brand } from "./icons.js";
import { room, sharp, stage } from "./stage.js";
import { el, get, go, head, note, num, SERIES, table } from "./ui.js";
import { also, dated } from "./watched.js";

const TYPES = { person: ["People", SERIES[1], "messages"], topic: ["Subjects", SERIES[0], "things"], found: ["Subjects found in your words", SERIES[4], "days"], channel: ["Channels", SERIES[2], "videos"], game: ["Games", SERIES[3], "sessions"], artist: ["Artists", "var(--spotify)", "songs"] };
const open = n => go("about", n.type === "topic" ? { topic: n.name } : n.type === "game" ? { q: n.name } : n.type === "found" ? { q: n.q } : { who: n.name });

// Each circle gets its own ground, then its dots settle inside it. The same data always gives the same picture.
function settle(nodes, links, circles, wide) {
  const packs = circles.map((c, i) => { const own = nodes.filter(n => n.circle === i); return { ...c, own, r: Math.sqrt(own.reduce((s, n) => s + (n.r + 30) ** 2, 0)) * 1.06 + 16, x: Math.cos(i * 2.4) * 160 * Math.sqrt(i) * wide, y: Math.sin(i * 2.4) * 160 * Math.sqrt(i) }; });
  const between = new Map(); for (const l of links) if (l.a.circle !== l.b.circle) { const k = [l.a.circle, l.b.circle].sort((a, b) => a - b).join(); between.set(k, (between.get(k) ?? 0) + l.w); }
  for (let step = 0; step < 500; step++) {
    const cool = 1 - step / 500;
    for (const p of packs) { p.x *= 1 - .02 * cool / wide; p.y *= 1 - .02 * cool * wide; }
    for (const [k, w] of between) { const [p, q] = k.split(",").map(i => packs[i]), x = q.x - p.x, y = q.y - p.y, d = Math.hypot(x, y) || 1, f = Math.max(0, d - p.r - q.r - 24) * .02 * Math.min(1, w) * cool; p.x += x / d * f; p.y += y / d * f; q.x -= x / d * f; q.y -= y / d * f; }
    for (let i = 0; i < packs.length; i++) for (let j = i + 1; j < packs.length; j++) { const p = packs[i], q = packs[j], x = q.x - p.x || .1, y = q.y - p.y || .1, d = Math.hypot(x, y), over = p.r + q.r + 26 - d; if (over > 0) { p.x -= x / d * over / 2; p.y -= y / d * over / 2; q.x += x / d * over / 2; q.y += y / d * over / 2; } }
  }
  for (const p of packs) p.own.sort((a, b) => b.r - a.r).forEach((n, i) => { const d = p.r * .82 * Math.sqrt(i / p.own.length); n.x = p.x + Math.cos(i * 2.4) * d; n.y = p.y + Math.sin(i * 2.4) * d; });
  for (let step = 0; step < 320; step++) {
    const cool = 1 - step / 320;
    for (const l of links) { const x = l.b.x - l.a.x, y = l.b.y - l.a.y, d = Math.hypot(x, y) || 1, same = l.a.circle === l.b.circle, f = (same ? (d - l.a.r - l.b.r - 46) * .05 : 1.2) * cool * (.4 + l.w); l.a.x += x / d * f; l.a.y += y / d * f; l.b.x -= x / d * f; l.b.y -= y / d * f; }
    for (const p of packs) for (let i = 0; i < p.own.length; i++) {
      const n = p.own[i]; for (let j = i + 1; j < p.own.length; j++) { const m = p.own[j], x = m.x - n.x || .1, y = (m.y - n.y || .1) * 1.15, d = Math.hypot(x, y), over = n.r + m.r + 34 - d; if (over > 0) { n.x -= x / d * over / 2; n.y -= y / d * over / 2; m.x += x / d * over / 2; m.y += y / d * over / 2; } }
      const x = n.x - p.x, y = n.y - p.y, d = Math.hypot(x, y), far = d + n.r + 14 - p.r; if (far > 0) { n.x -= x / d * far; n.y -= y / d * far; }
    }
  }
  return packs;
}

export async function graph() {
  const d = await get("graph"); if (!d.links.length) return [head("Graph", "There isn't enough in your data yet to link anything.")];
  const max = {}; for (const n of d.nodes) max[n.type] = Math.max(max[n.type] ?? 1, n.n);
  const nodes = d.nodes.map(n => ({ ...n, r: 7 + 19 * Math.sqrt(n.n / max[n.type]) * (n.type === "person" || n.type === "topic" ? 1 : .6) })), by = Object.fromEntries(nodes.map(n => [n.id, n])), links = d.links.map(l => ({ ...l, a: by[l.a], b: by[l.b] })), show = new Set(Object.keys(TYPES)), tied = n => links.filter(l => l.a === n || l.b === n);
  const canvas = el("canvas", { "aria-hidden": "true" }), side = el("aside", { class: "over" }), view = el("div", { class: "view", role: "group", "aria-label": "Graph. Every dot is also in the search box, and every link is in the table below." }, canvas), frame = el("div", { class: "stage web" }, view, side), lost = el("small", { class: "dim", role: "status" });
  let picked = null, over = null, circle = null, packs = [], light = 1, dim = 0;
  const live = n => show.has(n.type), box = list => [Math.min(...list.map(n => n.x - (n.r ?? 0))), Math.min(...list.map(n => n.y - (n.r ?? 0))) - 20, Math.max(...list.map(n => n.x + (n.r ?? 0))), Math.max(...list.map(n => n.y + (n.r ?? 0))) + 20];
  function paint(s) {
    const g = sharp(canvas, s), css = getComputedStyle(frame), memo = {}, v = c => memo[c] ??= css.getPropertyValue(c.slice(4, -1)), ink = v("var(--ink)"), focus = picked ?? over, near = focus ? new Set([focus, ...tied(focus).flatMap(l => [l.a, l.b])]) : circle != null ? new Set(packs[circle].own) : null, faint = n => near && !near.has(n) ? .14 : 1, X = n => s.sx(n.x), Y = n => s.sy(n.y), z = Math.min(1.5, Math.max(.72, s.k));
    packs.forEach((p, i) => { if (!p.own.some(live)) return; g.globalAlpha = circle === i ? .13 : near && !p.own.some(n => near.has(n)) ? .025 : .065; g.fillStyle = ink; g.beginPath(); g.arc(X(p), Y(p), p.r * s.k, 0, 7); g.fill(); });
    for (const l of links) if (live(l.a) && live(l.b)) {
      const lit = focus && (l.a === focus || l.b === focus), same = l.a.circle === l.b.circle; g.globalAlpha = lit ? .85 : near ? near.has(l.a) && near.has(l.b) && !focus ? .5 : .05 : same ? .32 : .13; g.strokeStyle = ink; g.lineWidth = (lit ? 1.4 : .7) + l.w * 2.2;
      const x = X(l.a), y = Y(l.a), x2 = X(l.b), y2 = Y(l.b); g.beginPath(); g.moveTo(x, y); if (same) g.lineTo(x2, y2); else g.quadraticCurveTo((x + x2) / 2 - (y2 - y) * .12, (y + y2) / 2 + (x2 - x) * .12, x2, y2); g.stroke();
    }
    for (const n of nodes) if (live(n)) { g.globalAlpha = faint(n); g.beginPath(); g.arc(X(n), Y(n), n.r * z * Math.min(1, s.k / .72), 0, 7); g.fillStyle = v(TYPES[n.type][1]); g.fill(); if (n === focus) { g.lineWidth = 3; g.strokeStyle = ink; g.stroke(); } }
    const free = room(s), font = css.getPropertyValue("--display"); g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round";
    for (const n of nodes) if (live(n)) { const r = n.r * z * .8; free(X(n), Y(n), r * 2, r * 2, true); }   // dots first, so no name sits on another dot
    const write = (text, x, y, size, a, weight = 600) => { g.font = `${weight} ${size}px ${font}`; const w = g.measureText(text).width; return [w, () => { g.globalAlpha = a; g.lineWidth = 4; g.strokeStyle = v("var(--field)"); g.strokeText(text, x, y); g.fillStyle = ink; g.fillText(text, x, y); }]; };
    for (const n of nodes.filter(live).sort((p, q) => (near?.has(q) ?? 0) - (near?.has(p) ?? 0) || (q === focus) - (p === focus) || q.r - p.r)) {
      const size = n === focus ? 16 : 13, text = n.name.length > 24 ? n.name.slice(0, 23) + "…" : n.name, [w, put] = write(text, 0, 0, size, 1), r = n.r * z, x = X(n), y = Y(n);
      if (near && !near.has(n)) continue;
      for (const [a, b] of [[0, r + 12], [0, -r - 12], [r + w / 2 + 7, 0], [-r - w / 2 - 7, 0]]) if (free(x + a, y + b, w + 6, size + 3)) { write(text, x + a, y + b, size, 1)[1](); break; }
    }
    g.globalAlpha = 1;
  }
  const s = stage(view, { paint, min: .15, max: 5, bounds: () => box(packs), grab: e => { const n = find(e); return n && ((ev, end) => { const [x, y] = s.at(ev); n.x = s.wx(x); n.y = s.wy(y); s.soon(); }); }, tap: e => { const n = find(e); if (n) pick(n); else { const [x, y] = s.at(e), i = packs.findIndex(p => Math.hypot(s.wx(x) - p.x, s.wy(y) - p.y) < p.r); if (picked || circle != null) pick(null); else if (i >= 0) ring(i); } }, ready: () => { panel(); packs = settle(nodes, links, d.circles, Math.max(.7, Math.min(1.7, (s.W - s.right) / s.H))); whole(1); } });
  // On a small screen the panel sits below the graph instead of over it.
  const panel = () => { s.right = getComputedStyle(side).position === "absolute" ? side.offsetWidth + 28 : 0; }, whole = ms => s.fit(box(packs), ms, 14);
  const find = e => { const [x, y] = s.at(e), z = Math.min(1.5, Math.max(.72, s.k)); return nodes.filter(live).map(n => [Math.hypot(s.sx(n.x) - x, s.sy(n.y) - y) - n.r * z, n]).filter(([d]) => d < 9).sort((a, b) => a[0] - b[0])[0]?.[1]; };
  view.addEventListener("pointermove", e => { if (view.classList.contains("moving") || e.pointerType === "touch") return; const n = e.target.closest(".over") ? null : find(e) ?? null; if (n !== over) { over = n; canvas.style.cursor = n ? "pointer" : ""; s.soon(); } }); view.addEventListener("pointerleave", () => { if (over) { over = null; s.soon(); } });
  const swatch = n => el("i", { class: "dot", style: { "--c": TYPES[n.type][1] } }), back = () => el("button", { type: "button", class: "chip", text: "Show everything", onclick: () => { pick(null); whole(); } });
  function pick(n) { picked = n; circle = null; over = null; if (n && !show.has(n.type)) toggle(n.type); tell(); if (n) s.fly(n.x, n.y, Math.max(s.k, 1.05)); s.soon(); }
  function ring(i) { circle = i; picked = over = null; tell(); const p = packs[i]; s.fit([p.x - p.r, p.y - p.r, p.x + p.r, p.y + p.r]); }
  function tell() {
    const n = picked, put = (...kids) => side.replaceChildren(...kids.filter(Boolean)); side.scrollTop = 0;
    if (n) put(el("h3", {}, brand(n.name, 20), " ", n.name), note([n.group, `${num(n.n)} ${TYPES[n.type][2]}`].filter(Boolean).join(", ")), n.words && note(`Words that keep turning up together: ${n.words.slice(0, 8).join(", ")}.`), el("div", { class: "row" }, el("button", { type: "button", class: "go", text: "See everything about it", onclick: () => open(n) }), back()), el("h4", { text: "Tied to" }), el("ul", {}, tied(n).sort((a, b) => b.w - a.w).map(l => { const o = l.a === n ? l.b : l.a; return el("li", {}, el("button", { type: "button", class: "link soft", onclick: () => pick(o) }, swatch(o), o.name), el("small", { text: l.why })); })));
    else if (circle != null) { const p = packs[circle]; put(el("h3", { text: p.name }), note(`${p.own.length} dots that are tied to each other more than to the rest.`), el("div", { class: "row" }, back()), el("ul", {}, p.own.map(o => el("li", {}, el("button", { type: "button", class: "link soft", onclick: () => pick(o) }, swatch(o), o.name))))); }
    else put(el("h3", { text: `${d.circles.length} circles` }), note("Found by how strongly things are tied, not by a list. Pick a circle or a dot."), el("ul", {}, d.circles.map((c, i) => el("li", {}, el("button", { type: "button", class: "link soft", text: c.name, onclick: () => ring(i) }), el("small", { text: c.members.slice(0, 4).join(", ") + (c.size > 4 ? ` and ${c.size - 4} more` : "") })))));
  }
  const buttons = {}, toggle = k => { show.has(k) ? show.delete(k) : show.add(k); buttons[k].setAttribute("aria-pressed", show.has(k)); if (picked && !live(picked)) { picked = null; tell(); } s.soon(); };
  for (const [k, [text, c]] of Object.entries(TYPES)) if (nodes.some(n => n.type === k)) buttons[k] = el("button", { type: "button", class: "toggle", "aria-pressed": "true", style: { "--c": c }, text, onclick: () => toggle(k) });
  const names = el("datalist", { id: "dots" }, nodes.map(n => el("option", { value: n.name }))), search = el("input", { type: "search", list: "dots", placeholder: "Find a dot", "aria-label": "Find a dot", oninput: e => { lost.textContent = ""; const n = nodes.find(n => n.name.toLowerCase() === e.target.value.trim().toLowerCase()); if (n) pick(n); }, onkeydown: e => { if (e.key === "Enter") { const q = e.target.value.trim().toLowerCase(), n = q && nodes.find(n => n.name.toLowerCase().includes(q)); if (n) pick(n); else if (q) lost.textContent = "Nothing here has that name."; } } });
  tell(); view.append(s.buttons(el("button", { type: "button", class: "fit", text: "Fit", "aria-label": "Show the whole graph", onclick: () => { pick(null); whole(); } }))); new ResizeObserver(panel).observe(view);
  const [first, ...rest] = d.told;
  return [head(first?.[0] ?? "Graph", first ? dated(first[1]) : null, "tool"), el("div", { class: "bar" }, search, names, lost, Object.values(buttons)), frame, also([null, ...rest]),
    el("details", {}, el("summary", { text: "Show every link as a table" }), table(["One", "Other", "Why"], d.links.map(l => [by[l.a].name, by[l.b].name, l.why])))];
}
