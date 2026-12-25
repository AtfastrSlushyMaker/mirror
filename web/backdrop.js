// The scene behind every page: one wide landscape in which every section and page has its own place. Changing page moves a camera along it.
// Whatever it paints lies between the page color and a tint that is only as strong as the text on top allows, so words stay readable by construction.
import { $, el, get } from "./ui.js";

const still = matchMedia("(prefers-reduced-motion: reduce)"), kept = k => { try { return localStorage.getItem(k); } catch { return null; } }, lerp = (a, b, t) => a + (b - a) * t, mix = (a, b, t) => a.map((v, i) => lerp(v, b[i], t)), clamp = (v, a, b) => Math.max(a, Math.min(b, v));
const hex = h => { h = h.trim().slice(1); if (h.length === 3) h = [...h].map(c => c + c).join(""); return [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) || 0); }, css = (c, a = 1) => `rgba(${c.map(Math.round)},${a.toFixed(4)})`;
const light = c => { const [r, g, b] = c.map(v => (v /= 255) <= .04045 ? v / 12.92 : ((v + .055) / 1.055) ** 2.4); return .2126 * r + .7152 * g + .0722 * b; };
export const contrast = (a, b) => { const [x, y] = [light(a), light(b)].sort((p, q) => q - p); return (x + .05) / (y + .05); };
// How far a color may go from the page color while every kind of text on it keeps 4.5:1. The aim is a little higher, for rounding and for mixed colors.
const cap = (bg, c, inks) => { let a = 0, b = .9; for (let i = 0; i < 11; i++) { const m = (a + b) / 2; inks.every(t => contrast(t, mix(bg, c, m)) >= 4.75) ? a = m : b = m; } return a; };

export const SCENES = { glass: ["Ribbed glass", "Your busy months light it from below, and it follows your cursor"], light: ["Light", "One lamp per section, and its reflection"], horizon: ["Horizon", "Hills made from your own months, over still water"], dial: ["Dial", "A clock face that turns to each page"], plain: ["Plain", "Only the page color"], picture: ["Your picture", "Stays in this browser"] };
export const chosen = () => ({ scene: SCENES[kept("scene")] ? kept("scene") : "glass", strength: clamp(Number(kept("strength") ?? 85) || 0, 0, 100), move: ["off", "alive"].find(m => m === kept("move")) ?? "tabs", hue: ["theme", "own"].find(h => h === kept("hue")) ?? "section", color: /^#[\da-f]{6}$/i.test(kept("color") ?? "") ? kept("color") : "#3f7fd0" });

// The map of the landscape: pages of a section stand close together, sections further apart.
const place = {}, stops = []; let end = 0, tints = {}, hills = null, shot = null, shown = null;
export function chart(sections, tint) {
  tints = tint; stops.length = 0; for (const k in place) delete place[k]; let x = 0;
  for (const [s, pages] of Object.entries(sections)) { const from = x; for (const k of Object.keys(pages)) { place[k] = x; x += .3; } stops.push({ s, from, to: x - .3 }); x += .7; }
  end = x - 1;
}

// Every color of a theme that the scene needs. "of" is the element that wears the theme.
function palette(of, o = chosen()) {
  const look = getComputedStyle(of), v = k => hex(look.getPropertyValue("--" + k)), dark = light(v("bg")) < .2, bg = v("bg"), inks = [v("ink"), v("dim"), ...dark ? [v("side-text")] : []];
  const strong = c => mix(bg, c, cap(bg, c, inks) * o.strength / 100), one = o.hue === "own" ? strong(hex(o.color)) : o.hue === "theme" ? strong(v("accent")) : null, memo = {}, named = k => one ?? (memo[k] ??= strong(v(k)));
  const edge = dark ? [255, 255, 255] : [0, 0, 0];
  return { bg, dark, named, strength: o.strength / 100, reach: lerp(dark ? 0 : 255, edge[0], cap(dark ? [0, 0, 0] : [255, 255, 255], edge, inks)) / 255, list: stops.map(p => named(tints[p.s])) };
}
// The color of a spot: the section's own, blending into the next one on the way there.
function toned(list, x) {
  if (x <= stops[0].from) return list[0];
  for (let i = 0; i < stops.length; i++) { if (x <= stops[i].to) return list[i]; const n = stops[i + 1]; if (n && x < n.from) return mix(list[i], list[i + 1], (x - stops[i].to) / (n.from - stops[i].to)); }
  return list.at(-1);
}

const EASE = [[0, 1], [.2, .83], [.4, .54], [.6, .27], [.8, .08], [1, 0]], seed = n => { const s = Math.sin(n * 127.1 + 11.7) * 43758.5453; return s - Math.floor(s); };
function pool(g, x, y, rx, ry, c, a) { if (a < .01) return; const f = g.createRadialGradient(0, 0, 0, 0, 0, 1); for (const [at, k] of EASE) f.addColorStop(at, css(c, a * k)); g.save(); g.translate(x, y); g.scale(rx, ry); g.fillStyle = f; g.beginPath(); g.arc(0, 0, 1, 0, 7); g.fill(); g.restore(); }
function veil(g, W, H, list) { const f = g.createLinearGradient(0, 0, 0, H); for (const [at, a] of list) f.addColorStop(at, `rgba(0,0,0,${a})`); g.globalCompositeOperation = "destination-in"; g.fillStyle = f; g.fillRect(0, 0, W, H); g.globalCompositeOperation = "source-over"; }

// Each scene paints one picture. v: x where the camera is, lean how far the light stands aside, floor 1 on film pages, t seconds for slow movement, tone(x) the color of a spot, bg.
const PAINT = {
  light(g, W, H, v) {
    const sway = Math.sin(v.t * .21) * .05;
    for (const s of stops) {
      const mid = (s.from + s.to) / 2, off = Math.max(0, Math.abs(v.x - mid) - (s.to - s.from) / 2), a = Math.exp(-((off * .95) ** 2)), x = W * (.5 + v.lean + sway + (mid - v.x) * .17), c = v.tone(mid); if (a < .01) continue;
      pool(g, x, H * lerp(-.12, 1.12, v.floor), W * .86, H * .8, c, a); pool(g, W - x, H * lerp(1.14, -.14, v.floor), W * .5, H * .3, c, a * .45);
    }
  },
  horizon(g, W, H, v, box) {
    const y0 = Math.round(H * .64), far = x => v.x + v.lean + (x / W - .5) * 2.6, sky = g.createLinearGradient(0, 0, W, 0); for (let i = 0; i <= 8; i++) sky.addColorStop(i / 8, css(v.tone(far(i / 8 * W))));
    g.fillStyle = sky; g.fillRect(0, 0, W, y0); veil(g, W, H, [[0, .1], [.3, .22], [.56, .72], [.64, 1], [1, 1]]);
    // Two rows of hills. The near one has a peak for each busy month; both hide the glow, so they are only the page color.
    const ridge = (unit, high, at, a) => { g.beginPath(); g.moveTo(0, y0); for (let x = 0; x <= W + 4; x += 4) g.lineTo(x, y0 - high * at(v.x + (x - W / 2) / unit)); g.lineTo(W, y0); g.fillStyle = css(v.bg, a); g.fill(); }, u = clamp(W, 420, 1300);
    ridge(u * .2, H * .2, x => .5 + .28 * Math.sin(x * 1.7) + .17 * Math.sin(x * 4.1 + 2), .45);
    ridge(u * .42, H * .17, x => { if (!hills) return .25 + .3 * (Math.sin(x * 3.1) * .5 + .5) + .3 * (Math.sin(x * 7.3 + 1) * .5 + .5); const i = clamp((x + .8) / (end + 1.6), 0, 1) * (hills.length - 1), n = Math.floor(i), f = i - n; return .04 + lerp(hills[n], hills[Math.min(n + 1, hills.length - 1)], f * f * (3 - 2 * f)); }, 1);
    // The water shows the same picture upside down, in strips that slip aside more the nearer they are.
    const c = g.canvas, k = c.width / W, rest = H - y0, n = Math.ceil(rest / 7), deep = rest / n; g.globalAlpha = .62;
    for (let i = 0; i < n; i++) { const d = i / n, slip = Math.sin(i * 1.9 + v.t * .8) * d * 13, from = y0 - (i + 1) * deep * 1.35; if (from < 0) break; g.drawImage(c, 0, from * k, c.width, deep * 1.35 * k, slip - 14, y0 + i * deep, W + 28, deep + .6); }
    g.globalAlpha = 1; veil(g, W, H, [[0, 1], [.64, 1], [1, .12]]);
    g.fillStyle = sky; g.fillRect(0, y0 - .5, W, 1);
  },
  glass(g, W, H, v) {
    const n = Math.max(9, Math.round(W / clamp(W / 32, 26, 56))), rib = W / n, span = clamp(W / 420, 1.5, 3.4), lamps = Object.values(place).filter(x => Math.abs(x - v.x) < span + 1.2);
    const near = v.near ?? 0, pull = near * ((v.px ?? .5) - .5) * span * .6;   // everything behind the glass leans after the pointer
    // Each rib is a lens: it shows a wider piece of what's behind it, the other way round.
    const at = x => { let a = 0; for (const p of lamps) { const w = .07 + .17 * seed(p), d = (x - p - Math.sin(v.t * .3 + p * 5) * .05) / w; if (d * d < 9) a += (.45 + .55 * seed(p + 9)) * Math.exp(-d * d); } return Math.min(1, .07 + a); };
    for (let i = 0; i < n; i++) { const f = g.createLinearGradient(i * rib, 0, (i + 1) * rib, 0); for (let j = 0; j <= 6; j++) { const u = j / 6, x = v.x - v.lean - pull + ((i + .5 - (u - .5) * 5.5) * rib / W - .5) * span; f.addColorStop(u, css(v.tone(x), at(x) * (1 - .45 * near) * (1 - .55 * (2 * u - 1) ** 4))); } g.fillStyle = f; g.fillRect(i * rib, 0, rib + .5, H); g.fillStyle = css(v.tone(v.x - v.lean - pull + ((i + .5) * rib / W - .5) * span), .16 + .5 * at(v.x - pull + (i * rib / W - .5) * span)); g.fillRect(i * rib, 0, 1, H); }   // the last line is the edge that catches the light
    const a = [.95, .8, .45, .3, .42]; veil(g, W, H, a.map((k, i) => [i / 4, lerp(k, a[4 - i], v.floor)]));
    // Your history from left to right, one stretch per rib. The light stands as high as that stretch was busy. On film pages it hangs from the top.
    const from = i => { const p = clamp((i + .5) / n, 0, 1) * (hills.length - 1), a = Math.floor(p); return lerp(hills[a], hills[Math.min(a + 1, hills.length - 1)], p - a); };
    if (hills) for (let i = 0; i < n; i++) { const h = H * (.05 + .3 * from(i)) * (1 + .05 * Math.sin(v.t * .5 + i)), up = v.floor < .5, y = up ? H : 0, c = v.tone(v.x), f = g.createLinearGradient(0, y, 0, up ? H - h : h); for (const [at, k] of EASE) f.addColorStop(at, css(c, .62 * k * Math.abs(1 - 2 * v.floor))); g.fillStyle = f; g.fillRect(i * rib + 1, up ? H - h : 0, rib - 1.5, h); }
    if (v.wave > 0 && v.wave < 1) for (let i = 0; i < n; i++) { const d = Math.abs((i + .5) * rib - v.wx * W) - v.wave * W * .8, k = Math.exp(-((d / (rib * 2.2)) ** 2)) * (1 - v.wave) ** 1.5; if (k > .02) pool(g, (i + .5) * rib, v.wy * H, rib * .5, H * (.25 + .5 * v.wave), v.tone(v.x), k); }   // a click runs outwards through the ribs
    if (near < .01) return; const px = v.px * W, R = clamp(W * .3, 190, 420), c = v.tone(v.x);   // the lamp you hold, once in every rib around you, each time a little to the other side
    for (let i = Math.max(0, Math.floor((px - R) / rib)); i < n && i * rib < px + R; i++) { const m = (i + .5) * rib, d = (m - px) / R; if (d * d >= 1) continue; g.save(); g.beginPath(); g.rect(i * rib, 0, rib + .5, H); g.clip(); pool(g, m - clamp((px - m) / 5.5, -rib * .42, rib * .42), v.py * H, rib * .95, R * 1.15 * Math.sqrt(1 - d * d), c, near * (1 - d * d)); g.restore(); }
  },
  dial(g, W, H, v) {
    const R = Math.max(H * 1.05, W * .66), cx = W * (.5 + v.lean * .5), cy = H * .17 + R, unit = clamp(W * .55, 300, 700) / R;
    pool(g, cx, cy - R, W * .62, H * .62, v.tone(v.x), .3);
    const rim = (r, k) => { const f = g.createLinearGradient(cx - W * .62, 0, cx + W * .62, 0), c = v.tone(v.x); for (const [at, a] of [[0, 0], [.22, .35], [.5, 1], [.78, .35], [1, 0]]) f.addColorStop(at, css(c, a * k)); g.strokeStyle = f; g.lineWidth = 1.5; g.beginPath(); g.arc(cx, cy, r, -Math.PI, 0); g.stroke(); };
    const tick = (a, from, to, c, k, wide) => { const s = Math.sin(a), o = -Math.cos(a), fade = Math.exp(-((a * R / (W * .5)) ** 2)) * k; if (fade < .015) return; g.globalAlpha = fade; g.strokeStyle = css(c); g.lineWidth = wide; g.beginPath(); g.moveTo(cx + from * s, cy + from * o); g.lineTo(cx + to * s, cy + to * o); g.stroke(); };
    const reach = Math.min(1.5, W * .8 / R) / unit, first = Math.ceil((v.x - reach) / .06), long = Object.values(place);
    for (let i = first; i * .06 <= v.x + reach; i++) tick((i * .06 - v.x) * unit, R - 12, R, v.tone(i * .06), .85, 1.5);
    for (const x of long) tick((x - v.x) * unit, R - 40, R, v.tone(x), 1, 3);
    for (const s of stops) tick((s.from - v.x) * unit, R - 92, R, v.tone(s.from), 1, 6);
    // An inner ring turns the other way, as the smaller hand of a clock does against the larger.
    const turn = v.x * .4 + v.t * .012, r = R * .8, step = .05; for (let i = Math.floor((-reach * unit - turn * unit) / step); i * step + turn * unit < reach * unit; i++) tick(i * step + turn * unit, r - (i % 5 ? 9 : 26), r, v.tone(v.x), .8, 1.5);
    g.globalAlpha = 1; rim(R + 7, 1); rim(r + 6, .7); g.strokeStyle = css(v.tone(v.x)); g.lineWidth = 3; g.beginPath(); g.moveTo(cx, cy - R - 40); g.lineTo(cx, cy - R - 8); g.stroke();
  },
  picture(g, W, H, v) { if (!v.shot) return; const { width: w, height: h } = v.shot, k = Math.max(W * 1.16 / w, H / h); g.drawImage(v.shot, -(w * k - W) * clamp((v.x + .5) / (end + 1) + v.lean * .1, 0, 1), (H - h * k) / 2, w * k, h * k); },
  plain() {},
};
// Faint noise keeps slow gradients from showing steps on dark screens.
let grain = null; const speckle = () => { const c = el("canvas"), g = (c.width = c.height = 160, c.getContext("2d")), d = g.createImageData(160, 160); for (let i = 0; i < d.data.length; i += 4) { d.data[i] = d.data[i + 1] = d.data[i + 2] = Math.random() < .5 ? 0 : 255; d.data[i + 3] = Math.random() * 3.2; } g.putImageData(d, 0, 0); return c; };

const S = {}, spring = (k, v = 0) => { S[k] = { v, to: v, by: 0 }; }; for (const k of ["x", "lean", "floor", "over", "r", "g", "b"]) spring(k); spring("fresh", 1); for (const k of ["px", "py", "near"]) { spring(k, k === "near" ? 0 : .5); S[k].w = k === "near" ? 4 : 9; } spring("wave", 1); S.wave.w = 3.2; const hit = { x: .5, y: .5 };   // the pointer, as a part of the window: its light trails a little behind
const lamp = $("glow"), canvas = el("canvas"), sharpness = { light: .5, picture: 1, glass: 1, horizon: 1, dial: 1.5 }; lamp.append(canvas);
let now = chosen(), tone = null, before = null, frame = 0, last = 0, clock = 0, begun = false;
const moves = () => now.move !== "off" && !still.matches && !document.hidden, alive = () => now.move === "alive" && !still.matches && !document.hidden && !["plain", "picture"].includes(now.scene) && now.strength > 0;

export function paint(c, scene, W, H, view, sharp = 1) {
  const w = Math.max(1, Math.round(W * sharp)), h = Math.max(1, Math.round(H * sharp)), g = c.getContext("2d"); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  g.setTransform(w / W, 0, 0, h / H, 0, 0); g.globalAlpha = 1; g.clearRect(0, 0, W, H); PAINT[scene](g, W, H, view); if (scene === "light" || scene === "horizon") { g.setTransform(1, 0, 0, 1, 0, 0); g.globalAlpha = 1; g.fillStyle = g.createPattern(grain ??= speckle(), "repeat"); g.globalCompositeOperation = "source-atop"; g.fillRect(0, 0, w, h); g.globalCompositeOperation = "source-over"; }
}
export function draw() {
  const W = lamp.clientWidth, H = lamp.clientHeight; if (!W || !tone) return;
  const over = [S.r.v, S.g.v, S.b.v], k = clamp(S.fresh.v, 0, 1), old = before;
  paint(canvas, now.scene, W, H, { x: S.x.v, lean: S.lean.v, floor: clamp(S.floor.v, 0, 1), t: clock, px: S.px.v, py: S.py.v, near: S.near.v, wave: S.wave.v, wx: hit.x, wy: hit.y, bg: old && k < 1 ? mix(old.bg, tone.bg, k) : tone.bg, shot: shown, tone: x => { let c = toned(tone.list, x); if (old && k < 1) c = mix(toned(old.list, x), c, k); return S.over.v > .001 ? mix(c, over, clamp(S.over.v, 0, 1)) : c; } }, Math.min(devicePixelRatio || 1, sharpness[now.scene] ?? 1));
}
// A spring that never overshoots. It starts from wherever the camera is and however fast it goes, so a new click only bends the way there.
function step(at) {
  frame = 0; const dt = Math.min(.05, (at - last) / 1000 || .016); if (alive() && !busy() && at - last < 30) return void (frame = requestAnimationFrame(step)); last = at; if (alive()) clock += dt;
  for (const s of Object.values(S)) { const d = s.v - s.to, w = s.w ?? 5.4, q = (s.by + w * d) * dt, e = Math.exp(-w * dt); s.v = s.to + (d + q) * e; s.by = (s.by - w * q) * e; if (Math.abs(s.v - s.to) < .0004 && Math.abs(s.by) < .004) { s.v = s.to; s.by = 0; } }
  draw(); if (moves() && (busy() || alive())) frame = requestAnimationFrame(step);
}
const busy = () => Object.values(S).some(s => s.v !== s.to || s.by), settle = () => { for (const s of Object.values(S)) { s.v = s.to; s.by = 0; } };
function wake() { if (!moves() || !begun) { settle(); draw(); } if (begun && moves() && (busy() || alive()) && !frame) { last = performance.now(); frame = requestAnimationFrame(step); } }

// Where the page called "name" stands. A page without its own place, such as Detail, leaves the camera where it is.
export function travel(name) { S.x.to = place[name] ?? (begun ? S.x.to : place.life ?? 0); S.lean.to = 0; S.over.to = 0; wake(); if (!begun) { begun = true; wake(); } }
// Film pages are always black, with the light on the floor.
export function film(on) { const was = lamp.dataset.theme === "cinema"; S.floor.to = on ? 1 : 0; if (on !== was) { before = tone; on ? lamp.dataset.theme = "cinema" : delete lamp.dataset.theme; tone = palette(lamp, now); S.fresh.v = 0; S.fresh.by = 0; if (shown) shown = develop(tone); } wake(); }
// A page may borrow the light for a while: its color, and how far it stands left or right of the middle (-.5 to .5).
export function shine(tint, lean = 0) { if (!tone) return; const c = tone.named(tint.replace(/^var\(--|\)$/g, "")); [S.r, S.g, S.b].forEach((s, i) => { s.to = c[i]; if (!S.over.v) { s.v = c[i]; s.by = 0; } }); S.over.to = 1; S.lean.to = lean; wake(); }

// The person's own picture, made smaller and kept in this browser only. It is drawn, never linked, so the page's strict rules about images stay as they are.
const store = async (mode, use) => { const db = await new Promise((yes, no) => { const r = indexedDB.open("mirror", 1); r.onupgradeneeded = () => r.result.createObjectStore("kept"); r.onsuccess = () => yes(r.result); r.onerror = () => no(r.error); }); try { return await new Promise((yes, no) => { const t = db.transaction("kept", mode), r = use(t.objectStore("kept")); t.oncomplete = () => yes(r.result); t.onerror = t.onabort = () => no(t.error); }); } finally { db.close(); } };
export async function setPicture(file) {
  if (!file) { shot = shown = null; await store("readwrite", s => s.delete("picture")); return refresh(); }
  const full = await createImageBitmap(file), k = Math.min(1, 2000 / Math.max(full.width, full.height)), c = el("canvas", { width: Math.max(1, Math.round(full.width * k)), height: Math.max(1, Math.round(full.height * k)) });
  c.getContext("2d").drawImage(full, 0, 0, c.width, c.height); full.close(); shot = c; const blob = await new Promise(yes => c.toBlob(yes, "image/jpeg", .86)); refresh();
  await store("readwrite", s => s.put(blob, "picture"));
}
export const hasPicture = async () => shot ? true : !!(shot = await store("readonly", s => s.get("picture")).then(b => b ? createImageBitmap(b) : null).catch(() => null));
// Every pixel is pulled into the range where text stays readable, so a white sky can't swallow the words in a dark theme.
function develop(p, wide = shot.width) {
  const c = el("canvas", { width: wide, height: Math.max(1, Math.round(shot.height * wide / shot.width)) }), g = c.getContext("2d", { willReadFrequently: true }); g.drawImage(shot, 0, 0, c.width, c.height); const d = g.getImageData(0, 0, c.width, c.height), a = d.data;
  const curve = p.bg.map(b => Uint8ClampedArray.from({ length: 256 }, (_, v) => lerp(b, 255 * (p.dark ? p.reach * (v / 255) ** .8 : 1 - (1 - p.reach) * (1 - v / 255) ** .8), p.strength)));
  for (let i = 0; i < a.length; i += 4) { a[i] = curve[0][a[i]]; a[i + 1] = curve[1][a[i + 1]]; a[i + 2] = curve[2][a[i + 2]]; } g.putImageData(d, 0, 0); return c;
}
// The hills: how much happened in each month, against a busy month.
async function measure() { const d = await get("days").catch(() => null), by = new Map(); for (const [day, n] of d?.days ?? []) { const m = day.slice(0, 7); by.set(m, (by.get(m) ?? 0) + Object.values(n).reduce((a, b) => a + b, 0)); } const all = [...by.values()].sort((a, b) => a - b), top = all[Math.floor(all.length * .92)]; if (all.length < 12) return;
  hills = []; for (let [y, m] = [...by.keys()].sort()[0].split("-").map(Number), last = [...by.keys()].sort().at(-1), k = ""; k < last; m === 12 ? (y++, m = 1) : m++) { k = `${y}-${String(m).padStart(2, "0")}`; hills.push(Math.min(1.15, Math.sqrt((by.get(k) ?? 0) / top))); } }

// Reads the choices and the theme again and repaints. Previews in Settings listen for "scene".
export async function refresh() {
  now = chosen(); tone = palette(lamp, now); before = null; S.fresh.v = S.fresh.to = 1; shown = shot && now.scene === "picture" ? develop(tone) : null; wake(); dispatchEvent(new Event("scene"));
  if (["horizon", "glass"].includes(now.scene) && !hills) { await measure(); if (hills) { draw(); dispatchEvent(new Event("scene")); } }
  if (now.scene === "picture" && !shot && await hasPicture()) { shown = develop(tone); draw(); dispatchEvent(new Event("scene")); }
}
// A small copy of a scene for Settings, in the colors of the page it stands on.
export const sample = (c, scene, x, t = 0) => { const p = palette(document.documentElement), W = 640, H = 400; paint(c, scene, W, H, { x, lean: 0, floor: 0, t, bg: p.bg, shot: scene === "picture" && shot ? develop(p, Math.min(640, shot.width)) : null, tone: q => toned(p.list, q) }, 1);
  if (scene === "picture" && !shot) { const g = c.getContext("2d"); g.strokeStyle = getComputedStyle(document.documentElement).getPropertyValue("--dim"); g.lineWidth = 7; g.lineJoin = g.lineCap = "round"; g.beginPath(); g.roundRect(245, 140, 150, 120, 16); g.moveTo(262, 236); g.lineTo(302, 194); g.lineTo(328, 220); g.lineTo(346, 204); g.lineTo(378, 236); g.moveTo(364, 172); g.arc(355, 172, 9, 0, 7); g.stroke(); }   // nothing chosen yet
};

// Puts on a theme. The new one passes over the page once; pages that draw on a canvas repaint when they hear "theme".
let turns = 0;
export function wear(v) {
  const root = document.documentElement, put = () => { dress(v); refresh(); dispatchEvent(new Event("theme")); }, id = ++turns; if (still.matches || document.hidden || !document.startViewTransition) return put();
  root.classList.add("retheme"); const t = document.startViewTransition(put); for (const p of [t.ready, t.updateCallbackDone]) p.catch(() => {}); t.finished.catch(() => {}).then(() => { if (id === turns) root.classList.remove("retheme"); });
}
dress.night.addEventListener("change", () => { if (kept("theme") === "auto") wear("auto"); });
addEventListener("storage", e => { if (["theme", "dark", "light"].includes(e.key)) wear(kept("theme")); else if (["scene", "strength", "move", "hue", "color"].includes(e.key)) refresh(); });   // chosen in another tab
// Ribbed glass follows the mouse. A finger scrolls the page, so touch leaves it alone.
addEventListener("pointermove", e => { if (now.scene !== "glass" || e.pointerType === "touch" || !moves() || !lamp.clientWidth) return; const x = e.clientX / lamp.clientWidth, y = e.clientY / lamp.clientHeight; if (S.near.v < .02) { S.px.v = x; S.py.v = y; } S.px.to = x; S.py.to = y; S.near.to = 1; wake(); }, { passive: true });
addEventListener("pointerdown", e => { if (now.scene !== "glass" || !moves() || !lamp.clientWidth) return; hit.x = e.clientX / lamp.clientWidth; hit.y = e.clientY / lamp.clientHeight; S.wave.v = 0; S.wave.by = 0; S.wave.to = 1; wake(); }, { passive: true });
document.documentElement.addEventListener("pointerleave", () => { S.near.to = 0; wake(); });
document.addEventListener("visibilitychange", () => { if (!document.hidden) wake(); }); new ResizeObserver(draw).observe(lamp);
