// Moving around a picture that is bigger than its frame: drag, pinch, buttons, arrow keys, and flying to a spot. The graph and the map both use it.
// One finger or a plain scroll still moves the page, so the picture never traps anyone.
import { el } from "./ui.js";

const calm = matchMedia("(prefers-reduced-motion: reduce)");

// paint(s) draws. s.x and s.y are the middle of the frame in the picture's own units, s.k is pixels per unit.
// tap(e) gets clicks that weren't drags. grab(e) may return a function that takes over the drag. ready(s) runs once the size is known.
export function stage(box, { paint, tap, grab, ready, min = .1, max = 50, bounds }) {
  const s = { x: 0, y: 0, k: 1, W: 0, H: 0, left: 0, right: 0 }, down = new Map(), hint = el("p", { class: "hint", "aria-hidden": "true", text: /Mac|iP/.test(navigator.platform) ? "Hold ⌘ and scroll to zoom" : "Hold Ctrl and scroll to zoom" });
  let queued = 0, flight = 0, moved = false, held = null, from = null, spread = 0, hush = 0;
  s.soon = () => { queued ||= requestAnimationFrame(() => { queued = 0; if (s.W) paint(s); }); };
  s.sx = x => s.W / 2 + (s.right - s.left) / -2 + (x - s.x) * s.k; s.sy = y => s.H / 2 + (y - s.y) * s.k; s.wx = px => (px - s.W / 2 + (s.right - s.left) / 2) / s.k + s.x; s.wy = py => (py - s.H / 2) / s.k + s.y;   // right and left: room taken by a panel on top of the picture
  const keep = () => { s.k = Math.max(min, Math.min(max, s.k)); if (bounds) { const [a, b, c, d] = bounds(); s.x = Math.max(a, Math.min(c, s.x)); s.y = Math.max(b, Math.min(d, s.y)); } };
  const land = () => { cancelAnimationFrame(flight); flight = 0; };
  s.zoom = (f, px = s.sx(s.x), py = s.H / 2) => { land(); const x = s.wx(px), y = s.wy(py); s.k *= f; keep(); s.x += x - s.wx(px); s.y += y - s.wy(py); keep(); s.soon(); };
  s.fly = (x, y, k = s.k, ms = 750) => {
    land(); const a = [s.x, s.y, s.k], b = [x, y, Math.max(min, Math.min(max, k))]; if (calm.matches || !s.W || document.hidden) { [s.x, s.y, s.k] = b; return s.soon(); }
    const start = performance.now(), step = now => { const t = Math.min(1, Math.max(0, now - start) / ms), e = t < .5 ? 4 * t ** 3 : 1 - (-2 * t + 2) ** 3 / 2, w = 1 / ((1 - e) / a[2] + e / b[2]), p = Math.abs(1 / b[2] - 1 / a[2]) < 1e-9 ? e : (1 / w - 1 / a[2]) / (1 / b[2] - 1 / a[2]); s.k = w; s.x = a[0] + (b[0] - a[0]) * p; s.y = a[1] + (b[1] - a[1]) * p; paint(s); flight = t < 1 ? requestAnimationFrame(step) : 0; }; flight = requestAnimationFrame(step);
  };
  s.fit = ([x0, y0, x1, y1], ms = 750, room = 40) => { const wide = s.W - s.left - s.right; s.fly((x0 + x1) / 2, (y0 + y1) / 2, Math.min((wide - 2 * room) / Math.max(1e-6, x1 - x0), (s.H - 2 * room) / Math.max(1e-6, y1 - y0)), ms); };
  s.at = e => { const r = box.getBoundingClientRect(); return [e.clientX - r.x, e.clientY - r.y]; };
  const middle = () => { const p = [...down.values()]; return [p.reduce((n, q) => n + q[0], 0) / p.length, p.reduce((n, q) => n + q[1], 0) / p.length, p.length > 1 ? Math.hypot(p[0][0] - p[1][0], p[0][1] - p[1][1]) : 0]; };
  const begin = () => { if (down.size) { const [x, y, d] = middle(); from = [x, y, s.x, s.y]; spread = d; } };
  box.addEventListener("pointerdown", e => { if (e.button || e.target.closest("button, a, input, select, .over")) return; land(); down.set(e.pointerId, s.at(e)); if (down.size === 1) { moved = false; held = grab?.(e) ?? null; } else held = null; begin(); });
  addEventListener("pointermove", on); addEventListener("pointerup", off); addEventListener("pointercancel", off);
  function on(e) {
    if (!box.isConnected) { for (const [k, f] of [["pointermove", on], ["pointerup", off], ["pointercancel", off]]) removeEventListener(k, f); return; }
    if (!down.has(e.pointerId)) return; down.set(e.pointerId, s.at(e)); const [x, y, d] = middle();
    if (!moved && Math.hypot(x - from[0], y - from[1]) < 5 && Math.abs(d - spread) < 5) return; if (!moved) { moved = true; box.classList.add("moving"); }
    if (held) return held(e, false);
    if (spread && d) { const f = d / spread; spread = d; const X = s.wx(x), Y = s.wy(y); s.k *= f; keep(); s.x += X - s.wx(x); s.y += Y - s.wy(y); from = [x, y, s.x, s.y]; }
    s.x = from[2] - (x - from[0]) / s.k; s.y = from[3] - (y - from[1]) / s.k; keep(); s.soon();
  }
  function off(e) { if (!down.delete(e.pointerId)) return; if (held && moved) held(e, true); else if (!moved && !down.size && e.type === "pointerup") tap?.(e); if (!down.size) { held = null; box.classList.remove("moving"); } begin(); }
  box.addEventListener("click", e => { if (moved) { e.stopPropagation(); e.preventDefault(); moved = false; } }, true);
  box.addEventListener("wheel", e => { if (e.target.closest(".over")) return; if (e.ctrlKey || e.metaKey) { e.preventDefault(); s.zoom(Math.exp(-Math.max(-60, Math.min(60, e.deltaY)) * .006), ...s.at(e)); } else { hint.classList.add("on"); clearTimeout(hush); hush = setTimeout(() => hint.classList.remove("on"), 1100); } }, { passive: false });
  box.addEventListener("dblclick", e => { if (!e.target.closest("button, .over")) { const [x, y] = s.at(e), X = s.wx(x), Y = s.wy(y); s.fly(X, Y, s.k * 2, 400); } });
  box.addEventListener("keydown", e => { if (e.target !== box) return; const go = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1] }[e.key]; if (go) { e.preventDefault(); s.fly(s.x + go[0] * 90 / s.k, s.y + go[1] * 90 / s.k, s.k, 200); } else if (e.key === "+" || e.key === "=") s.zoom(1.4); else if (e.key === "-") s.zoom(1 / 1.4); });
  const resized = new ResizeObserver(() => { const w = box.clientWidth, h = box.clientHeight; if (!w || (w === s.W && h === s.H)) return; const first = !s.W; s.W = w; s.H = h; if (first) ready?.(s); s.soon(); }); resized.observe(box);
  box.tabIndex = 0; box.append(hint);
  s.buttons = (...more) => el("div", { class: "zoom over" }, el("button", { type: "button", text: "+", "aria-label": "Zoom in", onclick: () => s.fly(s.x, s.y, s.k * 1.7, 260) }), el("button", { type: "button", text: "−", "aria-label": "Zoom out", onclick: () => s.fly(s.x, s.y, s.k / 1.7, 260) }), more);
  return s;
}

// A canvas that stays sharp on any screen.
export function sharp(canvas, s) { const r = devicePixelRatio || 1, w = Math.round(s.W * r), h = Math.round(s.H * r); if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; } const g = canvas.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); g.clearRect(0, 0, s.W, s.H); return g; }

// Keeps names from covering each other: ask before writing one.
export function room(s, edge = 6) { const taken = []; return (x, y, w, h, force) => { const b = [x - w / 2, y - h / 2, x + w / 2, y + h / 2]; if (!force && (b[0] < edge + s.left || b[1] < edge || b[2] > s.W - edge - s.right || b[3] > s.H - edge || taken.some(t => t[0] < b[2] && t[2] > b[0] && t[1] < b[3] && t[3] > b[1]))) return false; taken.push(b); return true; }; }
