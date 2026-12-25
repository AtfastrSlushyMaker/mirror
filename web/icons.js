// Logos and photos. The logos of services are shapes in marks.js, all others come from this computer's own server.
import { MARKS } from "./marks.js";
import { el, nice, stain, svg } from "./ui.js";

const GOOGLE = [["#EA4335", "M24 9.5c3.54 0 6.71 1.22 9.21 3.6l6.85-6.85C35.9 2.38 30.47 0 24 0 14.62 0 6.51 5.38 2.56 13.22l7.98 6.19C12.43 13.72 17.74 9.5 24 9.5z"], ["#4285F4", "M46.98 24.55c0-1.57-.15-3.09-.38-4.55H24v9.02h12.94c-.58 2.96-2.26 5.48-4.78 7.18l7.73 6c4.51-4.18 7.09-10.36 7.09-17.65z"],
  ["#FBBC05", "M10.53 28.59c-.48-1.45-.76-2.99-.76-4.59s.27-3.14.76-4.59l-7.98-6.19C.92 16.46 0 20.12 0 24c0 3.88.92 7.54 2.56 10.78l7.97-6.19z"], ["#34A853", "M24 48c6.48 0 11.93-2.13 15.89-5.81l-7.73-6c-2.15 1.45-4.92 2.3-8.16 2.3-6.26 0-11.57-4.22-13.47-9.91l-7.98 6.19C6.51 42.62 14.62 48 24 48z"]];
const HEART = "M15.300 16.900c-3.500-2.500-5.300-4.500-5.300-6.800 0-1.800 1.350-3.100 2.950-3.100.95 0 1.800.45 2.350 1.200.55-.75 1.400-1.200 2.350-1.200 1.600 0 2.950 1.300 2.950 3.100 0 2.300-1.800 4.300-5.300 6.800Z"; let tiles = 0;   // Apple Health: a white tile with its heart
const health = size => { const id = `health${++tiles}`; return svg("svg", { class: "logo", viewBox: "0 0 24 24", width: size, height: size, role: "img", "aria-label": "Apple Health" }, svg("linearGradient", { id, x1: 0, x2: 0, y1: 0, y2: 1 }, svg("stop", { offset: 0, "stop-color": "#ff61ad" }), svg("stop", { offset: 1, "stop-color": "#ff2616" })), svg("rect", { x: .5, y: .5, width: 23, height: 23, rx: 5.4, fill: "#fff", stroke: "#0002" }), svg("path", { d: HEART, fill: `url(#${id})`, transform: "translate(-3.6 -3) scale(1.15)" })); };
// Google is many products, and Instagram's export includes Threads, so a kind of record can have a logo of its own.
const PRODUCT = { google: { watch: "youtube", video_ad: "youtube", video_like: "youtube", video_dislike: "youtube", video_search: "youtube", subscribe: "youtube", playlist_add: "youtube", comment: "youtube", live_chat: "youtube", comment_like: "youtube", vote: "youtube", map_search: "maps", map_view: "maps", directions: "maps", place_saved: "maps", place_review: "maps",
  install: "play", purchase: "play", store_search: "play", game: "play", ai_prompt: "gemini", notebook: "notebooklm" }, instagram: { thread_shown: "threads" } };
const ALSO = { "play store": "play", "google play": "play", "google maps": "maps", "google's ai": "google", twitter: "x" };   // other names of the services themselves
const draw = (name, label, size) => {
  const m = MARKS[name];
  return svg("svg", { class: "logo", viewBox: name === "google" ? "0 0 48 48" : m[2] ?? "0 0 24 24", width: size, height: size, role: "img", "aria-label": label }, name === "google" ? GOOGLE.map(([fill, d]) => svg("path", { d, fill })) : svg("path", { d: m[1], style: { fill: m[0] || "var(--ink)" } }));
};
const has = k => k === "google" || k in MARKS;

export const logo = (service, size = 20, kind = "") => {
  if (service === "health") return health(size); const name = PRODUCT[service]?.[kind] ?? service;
  return has(name) ? draw(name, nice(name), size) : svg("svg", { class: "logo", viewBox: "0 0 24 24", width: size, height: size, role: "img", "aria-label": nice(service) }, svg("circle", { cx: 12, cy: 12, r: 11, style: { fill: stain(service) } }), svg("text", { x: 12, y: 16.5, "text-anchor": "middle", style: { fill: "#fff", "font-size": "13px", "font-weight": 700 }, text: nice(service)[0] }));
};
export const brand = (name, size = 20, kind = "brand") => { const n = name.toLowerCase().trim(), k = ALSO[n] ?? n; return n === "apple health" ? health(size) : has(k) ? draw(k, "", size) : mark(name, kind, size); };

// Logos of everything else come from the pack on this computer (logos.py). Names are asked for together, once, and what isn't clear stays without one.
// The kind says what a name is known to be: game, channel, brand, site, or word.
const KNOWN = new Map(), SHAPES = {}; let waiting = [], timer = 0;
const light = h => [0, 2, 4].map(i => parseInt(h.slice(i, i + 2), 16) / 255).reduce((s, v, i) => s + v * [.3, .59, .11][i], 0);
function paint(box, i) {
  if (Array.isArray(i)) { const size = Math.min(box.dataset.size, i[1]); box.className = "mark-of"; box.title = i[0]; box.append(el("img", { class: "logo", src: `/logo/${i[0]}`, width: size, height: size, alt: "" })); return; }   // found online, never drawn larger than it is
  const [title, hex, d] = SHAPES[i], l = light(hex), size = box.dataset.size; box.className = "mark-of"; box.title = title;
  box.append(svg("svg", { class: "logo", viewBox: "0 0 24 24", width: size, height: size, "aria-hidden": "true" }, svg("path", { d, style: { fill: l < .08 || l > .92 ? "var(--ink)" : l < .3 ? `color-mix(in oklab, #${hex} 62%, var(--ink))` : `#${hex}` } })));
}
async function settle() {
  const all = waiting; waiting = []; const ask = {}; for (const [box, name, kind] of all) if (!KNOWN.has(kind + name)) (ask[kind] ??= new Set()).add(name);
  if (Object.keys(ask).length) try {
    const r = await fetch("/api/logos", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Object.fromEntries(Object.entries(ask).map(([k, v]) => [k, [...v].slice(0, 300)]))) }); if (!r.ok) return; const d = await r.json(); Object.assign(SHAPES, d.marks);
    for (const [k, v] of Object.entries(ask)) for (const n of v) KNOWN.set(k + n, d.found[k]?.[n] ?? null);
  } catch { return; }
  for (const [box, name, kind] of all) { const i = KNOWN.get(kind + name); if (i != null && !box.firstChild) paint(box, i); }
  if (online()) search(all.filter(x => KNOWN.get(x[2] + x[1]) === null));
}
// Off unless it was turned on in Settings: the names without a logo are looked up online, once.
export const online = () => { try { return localStorage.getItem("logos") === "online"; } catch { return false; } };
const SEARCHED = new Map();
async function search(all) {
  const ask = {}; for (const [, name, kind] of all) if (!SEARCHED.has(kind + name)) (ask[kind] ??= new Set()).add(name);
  const mine = Object.keys(ask).length && fetch("/api/logos/online", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(Object.fromEntries(Object.entries(ask).map(([k, v]) => [k, [...v].slice(0, 100)]))) }).then(r => r.ok ? r.json() : {}).catch(() => ({}));
  if (mine) for (const [k, v] of Object.entries(ask)) for (const n of v) SEARCHED.set(k + n, mine);
  for (const [box, name, kind] of all) SEARCHED.get(kind + name).then(d => { const i = d[kind]?.[name]; if (i) KNOWN.set(kind + name, i); if (i && !box.firstChild) paint(box, i); });
}
export function mark(name, kind = "word", size = 18) {
  const box = el("span", { "data-size": size, "aria-hidden": "true" }), i = KNOWN.get(kind + name); if (i != null) paint(box, i); else if (i === undefined) { waiting.push([box, name, kind]); clearTimeout(timer); timer = setTimeout(settle, 20); } return box;
}

// The logo: a solid circle and its outline, overlapping. The left is you, the right is the shape your data draws of you.
export const mirror = (size = 34) => svg("svg", { class: "me", viewBox: "0 5 32 22", width: size, height: size * 11 / 16, fill: "currentColor", "aria-hidden": "true" }, ["M16 7.690A9.600 9.600 0 1 0 16 24.310A9.600 9.600 0 0 1 16 7.690Z", "M16 7.690A9.600 9.600 0 1 1 16 24.310A9.600 9.600 0 0 0 18.250 22.520A7 7 0 1 0 18.250 9.480A9.600 9.600 0 0 0 16 7.690Z"].map(d => svg("path", { d })));

// Photos and videos from the exports, served by number from this computer. viewer.js opens them full size.
export const photos = list => list.length > 0 && el("div", { class: "photos" }, list.map(n => {
  const img = el("img", { src: `/photo/${n}`, loading: "lazy", alt: "Photo from your export" }), gone = () => el("span", { class: "gone", text: "File not found" });
  img.addEventListener("error", () => { const v = el("video", { src: `/photo/${n}`, preload: "metadata", muted: "", playsinline: "", "aria-label": "Video from your export" }), clip = el("span", { class: "clip" }, v); v.addEventListener("error", () => clip.replaceWith(gone())); img.replaceWith(clip); }, { once: true });
  return img;
}));
