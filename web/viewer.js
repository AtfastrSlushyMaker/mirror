// Opens any picture or video from the exports full size, and the Photos page. A click on anything whose source is /photo/N comes here, on every page.
import { logo } from "./icons.js";
import { also, date, el, get, go, head, args, link, nice, num, svg, untip } from "./ui.js";

const calm = matchMedia("(prefers-reduced-motion: reduce)"), still = () => calm.matches || document.hidden, EASE = "cubic-bezier(.2,.8,.2,1)";
if (history.state?.viewer) history.replaceState(null, "");   // reloaded while a picture was open

const MEDIA = "img, video, image", idOf = m => +(/^\/photo\/(\d+)/.exec(m?.getAttribute?.("src") ?? m?.getAttribute?.("href") ?? m?.dataset?.src ?? "")?.[1] ?? 0), inside = root => [...root.querySelectorAll(MEDIA)].filter(idOf);
const facts = new Map();   // what is known about each picture; null when it may not be shown
async function learn(ids) {
  const want = ids.filter(i => !facts.has(i)).slice(0, 60); if (!want.length) return;
  const { pictures } = await get("pictures", { ids: want.join() }); want.forEach(i => facts.set(i, null)); pictures.forEach(p => facts.set(p.id, p));
}
const glyph = d => svg("svg", { viewBox: "0 0 24 24", width: 22, height: 22, "aria-hidden": "true" }, svg("path", { d, fill: "none", stroke: "currentColor", "stroke-width": 1.8, "stroke-linecap": "round", "stroke-linejoin": "round" }));
const tool = (label, d, onclick, kind = "") => el("button", { type: "button", class: kind || null, "aria-label": label, title: label, onclick }, glyph(d));

// ---- the caption
const PAGES = new Set(["google", "instagram", "messenger", "facebook", "discord", "tiktok", "x", "chatgpt", "claude"]), UNKNOWN = /^(facebook|instagram) user$/i, bare = who => who.replace(/ \(group\)$/, "");
function caption(p) {
  const to = (text, page, a) => link(text, () => close(() => go(page, a)), "say"), person = w => !w || UNKNOWN.test(w) ? "someone the export doesn't name" : to(bare(w), "about", { who: w }), group = p.who.endsWith(" (group)");
  const told = p.self ? "You sent this to yourself" : p.way === "sent" ? ["You sent this to ", person(p.who)] : p.way === "posted" ? p.kind === "story_post" ? "You posted this in your story" : "You posted this"
    : !group ? [person(p.who), " sent you this"] : [p.by ? p.known ? person(p.by) : p.by : "Someone", " sent this in ", person(p.who)];
  const [lat, lng, how, own] = p.place ?? [];
  return [el("p", { class: "fact" }, logo(p.source, 18, p.kind), el("span", {}, told, " on ", PAGES.has(p.source) ? to(nice(p.source), p.source) : nice(p.source))), p.text && el("p", { class: "text", text: p.text }),
    el("p", { class: "ways" }, to(date(p.day), "day", { day: p.day }), el("span", { text: new Date(p.ts * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }) }), p.who && !UNKNOWN.test(p.who) && to("The chat that day", "records", { who: p.who, day: p.day }),
      p.place && to(own ? "Where it was taken or sent" : how === "guess" ? "Where you probably were" : "Where you were then", "places", { lat, lng }))];
}

// ---- the viewer
let box, now = null;   // now: { ids, i, from, back, shot, z, x, y }
function build() {
  const ways = { out: tool("Zoom out", "M5 12h14", () => zoom(now.z / 1.6)), into: tool("Zoom in", "M5 12h14M12 5v14", () => zoom(now.z * 1.6)), save: el("a", { "aria-label": "Save the original", title: "Save the original" }, glyph("M12 4v11M7 11l5 5 5-5M5 20h14")), full: el("a", { target: "_blank", rel: "noopener", "aria-label": "Open the file in a new tab", title: "Open the file in a new tab" }, glyph("M14 4h6v6M20 4l-9 9M18 14v5H5V6h5")) };
  box = { ...ways, shade: el("div", { class: "shade" }), at: el("p", { class: "at", "aria-live": "polite" }), pane: el("div", { class: "pane" }), told: el("div", { class: "caption" }), prev: tool("Previous picture", "M15 5l-7 7 7 7", () => step(-1), "prev"), next: tool("Next picture", "M9 5l7 7-7 7", () => step(1), "next") };
  box.tools = el("div", { class: "knobs" }, box.at, ways.out, ways.into, ways.save, ways.full, tool("Close", "M6 6l12 12M18 6L6 18", () => close()));
  box.root = el("dialog", { class: "viewer", "aria-label": "Picture", tabindex: -1, autofocus: "" }, box.shade, box.pane, box.prev, box.next, box.told, box.tools);
  box.root.addEventListener("cancel", e => { e.preventDefault(); close(); }); box.root.addEventListener("close", () => now && done()); box.root.addEventListener("keydown", keys); touch(box.pane); document.body.append(box.root);
  addEventListener("resize", () => { if (now) { fit(); place(); } });
}
const moves = (node, frames, ms) => still() ? Promise.resolve() : Promise.race([node.animate(frames, { duration: ms, easing: EASE, fill: "both" }).finished.catch(() => {}), new Promise(r => setTimeout(r, ms + 200))]);

// The picture, cropped and shrunk so that it lies exactly on its thumbnail.
function onto(shot, thumb) {
  const t = thumb?.isConnected && thumb.getBoundingClientRect(), f = shot.getBoundingClientRect(); if (!t || !t.width || !f.width || t.bottom < 0 || t.top > innerHeight) return null;
  const s = Math.max(t.width / f.width, t.height / f.height), up = Math.max(0, (f.height - t.height / s) / 2), across = Math.max(0, (f.width - t.width / s) / 2), r = (parseFloat(getComputedStyle(thumb).borderTopLeftRadius) || 0) / s;
  return { transform: `translate(${t.x + t.width / 2 - f.x - f.width / 2}px,${t.y + t.height / 2 - f.y - f.height / 2}px) scale(${s})`, clipPath: `inset(${up}px ${across}px round ${r}px)` };
}
const WHOLE = { transform: "none", clipPath: "inset(0px 0px round 0px)" };
const hide = thumb => { if (now.hid) now.hid.style.visibility = ""; now.hid = thumb; if (thumb) thumb.style.visibility = "hidden"; };

export function view(ids, i = 0, { from = () => null, back = from } = {}) {
  if (now || !ids.length) return; if (!box) build(); untip();
  now = { ids, i, from, back, z: 1, x: 0, y: 0, focus: document.activeElement }; const bar = innerWidth - document.documentElement.clientWidth, root = document.documentElement.style;
  root.overflow = "hidden"; if (bar > 0) root.paddingRight = bar + "px";   // the page keeps its width without its scrollbar
  history.pushState({ viewer: 1 }, ""); box.root.showModal(); box.root.focus();
  const thumb = from(ids[i]); show(0, thumb); const start = onto(now.shot, thumb); hide(thumb);
  moves(box.shade, [{ opacity: 0 }, { opacity: 1 }], 260); for (const n of [box.tools, box.told, box.prev, box.next]) moves(n, [{ opacity: 0 }, { opacity: 1 }], 420);
  moves(now.shot, start ? [start, WHOLE] : [{ opacity: 0 }, { opacity: 1 }], start ? 420 : 200).then(loose);
}
const loose = () => now?.shot.getAnimations?.().forEach(a => a.cancel());   // a finished animation would hold the picture in place and block zooming

function show(way, thumb = now.from(now.ids[now.i])) {
  const { ids, i } = now, id = ids[i], old = now.shot, known = facts.get(id), film = known?.video || thumb?.tagName === "VIDEO"; Object.assign(now, { z: 1, x: 0, y: 0 });
  now.w = thumb?.naturalWidth || thumb?.videoWidth || 0; now.h = thumb?.naturalHeight || thumb?.videoHeight || 0;
  const put = shot => { if (now.shot?.isConnected && now.shot !== old) now.shot.replaceWith(shot); else box.pane.append(shot); now.shot = shot; fit(); };
  const mine = () => now && now.ids[now.i] === id && now.ids === ids, sized = (w, h) => { if (mine()) { now.w = w; now.h = h; now.shot.classList.remove("waits"); fit(); place(); } };
  const broken = () => { if (!mine()) return; put(el("div", { class: "sight broken" }, el("b", { text: "This file can't be shown" }), el("span", { text: "It may have been moved or deleted since the import." }))); tools(false); };
  const asVideo = () => { const v = el("video", { class: "sight waits", src: `/photo/${id}`, controls: "", preload: "metadata", playsinline: "" }); v.addEventListener("loadedmetadata", () => sized(v.videoWidth || 640, v.videoHeight || 90)); v.addEventListener("error", broken); put(v); tools(true, true); };
  if (film) asVideo(); else {
    const p = el("img", { class: "sight waits", src: `/photo/${id}`, alt: "Picture from your export", draggable: "false" }); p.addEventListener("load", () => sized(p.naturalWidth, p.naturalHeight));
    p.addEventListener("error", async () => { await learn([id]).catch(() => {}); if (mine()) facts.get(id)?.video !== false && facts.get(id) ? asVideo() : broken(); }); put(p); tools(true);
  }
  if (old) { old.pause?.(); moves(old, [{ opacity: 1, translate: "0" }, { opacity: 0, translate: `${-way * 70}px` }], 170).then(() => old.remove()); const fresh = now.shot; moves(fresh, [{ opacity: 0, translate: `${way * 70}px` }, { opacity: 1, translate: "0" }], 260).then(() => fresh.getAnimations().forEach(a => a.cancel())); }
  box.at.textContent = ids.length > 1 ? `${num(i + 1)} of ${num(ids.length)}` : ""; for (const [b, no] of [[box.prev, i === 0], [box.next, i === ids.length - 1]]) { b.setAttribute("aria-disabled", no); b.hidden = ids.length < 2; }
  box.full.href = `/photo/${id}`; box.save.href = `/photo/${id}`;
  const tell = () => { if (!mine()) return; const p = facts.get(id); box.told.scrollTop = 0; box.told.replaceChildren(...(p ? caption(p) : [el("p", { class: "fact", text: "Nothing else is known about this picture." })]).filter(Boolean)); if (p) { box.save.setAttribute("download", `${p.day} ${p.source} ${id}.${p.type}`); if (p.video && now.shot.tagName === "IMG") asVideo(); } };
  if (known !== undefined) tell(); else box.told.replaceChildren();
  learn(facts.has(id) && facts.has(ids[i + 4] ?? id) && facts.has(ids[i - 4] ?? id) ? [] : ids.slice(Math.max(0, i - 15), i + 30)).then(tell, () => mine() && !facts.has(id) && box.told.replaceChildren(el("p", { class: "fact", text: "The details didn't load. Check that Mirror is still running." })))
    .then(() => { if (mine()) for (const n of [ids[i + 1], ids[i - 1]]) if (n && facts.get(n) && !facts.get(n).video) new Image().src = `/photo/${n}`; });
}
const tools = (file, video = false) => { box.out.hidden = box.into.hidden = !file || video; box.save.hidden = box.full.hidden = !file; };

function step(n) {
  if (!now || now.closing) return; const i = Math.max(0, Math.min(now.ids.length - 1, now.i + n)); if (i === now.i) return settle();
  const way = Math.sign(i - now.i); now.i = i; show(way); hide(now.from(now.ids[i]));
}

function close(then) {
  if (!now || now.closing) return; now.closing = true;
  const left = history.state?.viewer ? new Promise(r => { addEventListener("popstate", r, { once: true }); history.back(); }) : Promise.resolve();
  if (then) { done(); return left.then(then); }   // a link in the caption: the page changes, so nothing flies back
  now.shot.pause?.(); const thumb = now.back(now.ids[now.i]); if (thumb !== now.hid) hide(thumb);
  if (now.shot.classList.contains("broken")) now.shot.style.transform = ""; const end = now.z === 1 && !now.shot.classList.contains("broken") && !now.shot.classList.contains("waits") && (now.shot.style.transform = "", onto(now.shot, thumb));
  for (const n of [box.tools, box.told, box.prev, box.next]) moves(n, [{ opacity: 1 }, { opacity: 0 }], 160); moves(box.shade, [{ opacity: 1 }, { opacity: 0 }], 300);
  moves(now.shot, end ? [now.drag ? { transform: now.drag, clipPath: WHOLE.clipPath } : WHOLE, end] : [{ opacity: 1 }, { opacity: 0 }], end ? 300 : 180).then(done);
}
function done() {
  if (!now) return; const { focus, hid } = now, thumb = hid?.isConnected && (hid.closest("[tabindex], button") ?? hid), root = document.documentElement.style; hide(null); now = null;
  box.root.close(); box.pane.replaceChildren(); for (const n of [box.shade, box.tools, box.told, box.prev, box.next]) n.getAnimations().forEach(a => a.cancel());
  root.overflow = root.paddingRight = ""; const to = thumb && thumb.tabIndex >= 0 ? thumb : focus; if (to?.isConnected) to.focus({ preventScroll: true });
}
addEventListener("popstate", () => close());

// ---- size, zoom and touch
function room() { const s = getComputedStyle(box.pane), n = k => parseFloat(s[k]); return [box.pane.clientWidth - n("paddingLeft") - n("paddingRight"), box.pane.clientHeight - n("paddingTop") - n("paddingBottom")]; }
function fit() {
  if (now.shot.classList.contains("broken")) return; const [W, H] = room(), w = now.w || Math.min(W, H), h = now.h || w, s = Math.min(1, W / w, H / h);
  now.shot.style.width = w * s + "px"; now.shot.style.height = h * s + "px";
}
function place(soft = false) {
  const { shot, z } = now, W = box.pane.clientWidth, H = box.pane.clientHeight, cx = shot.offsetLeft + shot.offsetWidth / 2, cy = shot.offsetTop + shot.offsetHeight / 2, keep = (v, size, all, c) => size <= all ? 0 : Math.max(all - c - size / 2, Math.min(size / 2 - c, v));
  if (z > 1) { now.x = keep(now.x, shot.offsetWidth * z, W, cx); now.y = keep(now.y, shot.offsetHeight * z, H, cy); } else now.x = now.y = 0;
  shot.classList.toggle("soft", soft && !still()); shot.style.transform = z === 1 ? "" : `translate(${now.x}px,${now.y}px) scale(${z})`; box.root.classList.toggle("near", z > 1); box.out.setAttribute("aria-disabled", z <= 1); box.into.setAttribute("aria-disabled", z >= 8);
}
function zoom(z, px, py, soft = true) {
  const { shot } = now; if (shot.tagName !== "IMG" || now.closing) return; loose(); z = z < 1.05 ? 1 : Math.min(8, z);
  const cx = shot.offsetLeft + shot.offsetWidth / 2, cy = shot.offsetTop + shot.offsetHeight / 2, dx = (px ?? innerWidth / 2) - cx, dy = (py ?? innerHeight / 2) - cy, k = z / now.z;
  now.x = dx - (dx - now.x) * k; now.y = dy - (dy - now.y) * k; now.z = z; place(soft);
}
const settle = () => { now.drag = null; place(true); };

function touch(pane) {
  const at = new Map(); let start = null, tap = null, last = null, pinch = null;
  const two = () => { const [a, b] = [...at.values()]; return { d: Math.hypot(a.x - b.x, a.y - b.y) || 1, x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 }; };
  pane.addEventListener("dragstart", e => e.preventDefault());
  pane.addEventListener("pointerdown", e => {
    if (e.button || !now || now.closing || e.target.tagName === "VIDEO") return; pane.setPointerCapture(e.pointerId); at.set(e.pointerId, { x: e.clientX, y: e.clientY }); tap = null;
    if (at.size === 2) { pinch = { ...two(), z: now.z }; start = null; } else if (at.size === 1) { loose(); start = { x: e.clientX, y: e.clientY, t: e.timeStamp, ox: now.x, oy: now.y, on: e.target === now.shot, far: 0 }; }
  });
  pane.addEventListener("pointermove", e => {
    if (!at.has(e.pointerId) || !now || now.closing) return; at.set(e.pointerId, { x: e.clientX, y: e.clientY });
    if (pinch && at.size === 2) { const n = two(); now.x += n.x - pinch.x; now.y += n.y - pinch.y; zoom(now.z * n.d / pinch.d, n.x, n.y, false); pinch = { ...n, z: now.z }; return; }
    if (!start) return; const dx = e.clientX - start.x, dy = e.clientY - start.y; start.far = Math.max(start.far, Math.hypot(dx, dy)); if (start.far < 6) return;
    if (now.z > 1) { now.x = start.ox + dx; now.y = start.oy + dy; place(); }
    else { const flat = Math.abs(dx) > Math.abs(dy), edge = now.ids.length < 2 || dx > 0 && now.i === 0 || dx < 0 && now.i === now.ids.length - 1; now.shot.classList.remove("soft"); now.shot.style.transform = now.drag = flat ? `translate(${dx * (edge ? .25 : 1)}px,0)` : dy > 0 ? `translate(0,${dy}px) scale(${Math.max(.6, 1 - dy / 1200)})` : `translate(0,${dy * .25}px)`; }
  });
  const up = e => {
    if (!at.delete(e.pointerId) || !now || now.closing) return; if (pinch) { pinch = null; if (now.z < 1.05) { now.z = 1; settle(); } return; } if (!start) return;
    const s = start, dx = e.clientX - s.x, dy = e.clientY - s.y, fast = Math.max(Math.abs(dx), Math.abs(dy)) / Math.max(1, e.timeStamp - s.t) > .5; start = null;
    if (e.type === "pointercancel") return settle(); if (s.far < 6) { tap = s; return; } if (now.z > 1) return;
    if (Math.abs(dx) > Math.abs(dy) && Math.abs(dx) > (fast ? 30 : Math.min(160, innerWidth * .2))) { now.drag = null; step(dx < 0 ? 1 : -1); } else if (dy > (fast ? 50 : 130) && dy > Math.abs(dx)) close(); else settle();
  };
  pane.addEventListener("pointerup", up); pane.addEventListener("pointercancel", up);
  pane.addEventListener("click", e => {   // one press beside the picture closes, two on it zoom
    if (!tap || !now) return; const t = tap; tap = null; if (!t.on) return close();
    if (last && e.timeStamp - last.t < 350 && Math.hypot(e.clientX - last.x, e.clientY - last.y) < 30) { last = null; zoom(now.z > 1 ? 1 : 2.5, e.clientX, e.clientY); } else last = { t: e.timeStamp, x: e.clientX, y: e.clientY };
  });
  pane.addEventListener("wheel", e => { e.preventDefault(); if (!now || now.closing) return; if (e.ctrlKey) zoom(now.z * Math.exp(-e.deltaY * (Math.abs(e.deltaY) < 40 ? .012 : .003)), e.clientX, e.clientY, false); else if (now.z > 1) { now.x -= e.deltaX; now.y -= e.deltaY; place(); } }, { passive: false });
}
function keys(e) {
  if (!now || now.closing || e.altKey || e.metaKey || e.ctrlKey) return; const video = e.target.tagName === "VIDEO";   // a video keeps its own keys while it has the focus
  const run = { ArrowLeft: () => step(-1), ArrowRight: () => step(1), Home: () => step(-Infinity), End: () => step(Infinity), "+": () => zoom(now.z * 1.6), "=": () => zoom(now.z * 1.6), "-": () => zoom(now.z / 1.6), 0: () => zoom(1) }[e.key];
  if (run && !video) { e.preventDefault(); run(); }
}

// ---- every picture on every page
const wall = new WeakMap();   // the Photos page only draws what is on screen, so it hands over its whole list
function opens(m) {
  const album = m.closest(".album"); if (album && wall.has(album)) return wall.get(album)(idOf(m));
  let group = m.closest(".photos, .strip"); if (!group) { group = m; while (group.parentElement && !group.parentElement.matches("main, section, body") && inside(group).length < 2) group = group.parentElement; }
  const list = group === m ? [m] : inside(group), ids = [...new Set(list.map(idOf))], from = id => list.find(x => x.isConnected && idOf(x) === id);
  view(ids, ids.indexOf(idOf(m)), { from, back: id => { const t = from(id); t?.scrollIntoView({ block: "nearest", inline: "nearest" }); return t; } });
}
document.addEventListener("click", e => {
  if (e.button || e.ctrlKey || e.shiftKey || e.metaKey || !e.target.closest || e.target.closest(".viewer")) return;
  let m = e.target.closest(MEDIA) ?? e.target.closest(".cell")?.querySelector(MEDIA); if (!idOf(m)) m = e.detail && !e.target.closest("a, button, input, select, summary") ? document.elementsFromPoint(e.clientX, e.clientY).find(x => idOf(x) && e.target.contains(x)) : null;   // a shade may lie over the pictures
  if (idOf(m)) { e.preventDefault(); e.stopPropagation(); opens(m); }
}, true);
document.addEventListener("keydown", e => { if ((e.key === "Enter" || e.key === " ") && idOf(e.target) && !e.target.closest(".viewer")) { e.preventDefault(); opens(e.target); } });
// Pictures can be reached with the keyboard, unless something around them already can or they are only decoration.
const reach = m => { if (idOf(m) && !m.closest("a, button, .viewer, [aria-hidden=true]")) { m.setAttribute("tabindex", 0); m.setAttribute("role", "button"); if (!m.getAttribute("alt") && !m.hasAttribute("aria-label")) m.setAttribute("aria-label", "Picture from your export"); m.classList.add("opens"); } };
new MutationObserver(list => { for (const { addedNodes } of list) for (const n of addedNodes) if (n.nodeType === 1) { if (n.matches(MEDIA)) reach(n); inside(n).forEach(reach); } }).observe(document.body, { childList: true, subtree: true }); inside(document.body).forEach(reach);

// ---- the Photos page
const KEYS = ["source", "way", "who", "year"], ANY = { source: "Every service", way: "Sent, received and posted", who: "Everyone", year: "Every year" }, NAME = { source: nice, way: nice, who: w => w.endsWith(" (group)") ? `${bare(w)}, group` : w, year: String };
const months = t => t.replace(/\{([\d-]+)\}/g, (_, d) => date(d)), amount = d => { const v = d.videos.length, p = d.ids.length - v; return [p && `${num(p)} picture${p === 1 ? "" : "s"}`, v && `${num(v)} video${v === 1 ? "" : "s"}`].filter(Boolean).join(" and "); };

export async function photosPage() {
  const had = args(), kept = Object.fromEntries(KEYS.filter(k => had[k]).map(k => [k, had[k]])), all = await get("photos"); let d = Object.keys(kept).length ? await get("photos", kept) : all, turn = 0;
  if (!all.total) return [head("Photos", "No pictures or videos came with the exports you added. Chat and social exports include them when you ask for media.")];
  const album = shelf(), line = el("p", { class: "dim", role: "status" }), form = el("form", { onsubmit: e => e.preventDefault() }), first = all.told[0];
  const open = t => t.open && (() => { const [page, a] = t.open; if (page !== "photos") return go(page, a); if (Object.keys(kept).length) { KEYS.forEach(k => delete kept[k]); load().then(() => album.jump(a.at)); } else album.jump(a.at); });
  const said = t => t.open ? link(t.title, open(t), "bare") : t.title;
  function draw() {
    form.replaceChildren(...KEYS.map(k => { const list = d.filters[k], pick = el("select", { onchange: e => { e.target.value ? kept[k] = e.target.value : delete kept[k]; load(k); } }, el("option", { value: "", text: ANY[k] }), list.map(([v, n]) => el("option", { value: v, text: `${NAME[k](v)} (${num(n)})` }))); if (kept[k] && !list.some(([v]) => String(v) === kept[k])) pick.append(el("option", { value: kept[k], text: NAME[k](kept[k]) })); pick.value = kept[k] ?? ""; pick.name = k; return el("label", {}, { source: "Service", way: "Direction", who: "Chat", year: "Year" }[k], pick); }),
      Object.keys(kept).length > 0 && el("button", { type: "button", class: "chip", text: "Show everything", onclick: () => { KEYS.forEach(k => delete kept[k]); load("source"); } }) || "");
    line.textContent = d.ids.length ? `${amount(d)}, newest first.` : "Nothing matches all of these."; album.fill(d);
  }
  async function load(focus) {
    const t = ++turn; history.replaceState(history.state, "", "#photos" + (Object.keys(kept).length ? "?" + new URLSearchParams(kept) : "")); line.textContent = "Loading"; let got;
    try { got = await get("photos", kept); } catch { if (t === turn) line.textContent = "These didn't load. Check that Mirror is still running."; return; }
    if (t === turn) { d = got; draw(); if (focus) form.elements[focus]?.focus({ preventScroll: true }); }
  }
  draw(); if (had.at) album.jump(had.at);
  return [head(first?.title ?? "Photos", first ? months(first.text) : `${amount(all)} from your exports.`), first?.open && el("p", { class: "seeit" }, link({ day: "Open that day", photos: "Show that month", about: "Open that chat" }[first.open[0]] ?? "Open it", open(first), "link")),
    all.told.length > 1 && also(all.told.slice(1).map(t => el("article", {}, el("h3", {}, said(t)), el("p", { class: "dim", text: months(t.text) })))),
    el("section", { class: "photopage" }, el("h2", { text: "All of them, in order" }), form, line, album.rail, album.node)];
}

// The next frame, or a moment later where no frames are drawn, as in a hidden tab.
const soon = fn => { let ran = false; const once = () => { if (!ran) { ran = true; cancelAnimationFrame(f); clearTimeout(t); fn(); } }, t = setTimeout(once, 120), f = requestAnimationFrame(once); };

// Tens of thousands of pictures in a page of the right height from the start. Only the rows near the screen exist.
function shelf() {
  const node = el("div", { class: "album", role: "group", "aria-label": "Pictures, newest first. Use the arrow keys to move." }), years = el("div", { class: "bands" }), when = el("b", { class: "month" }), rail = el("div", { class: "rail2" }, when, years), live = new Map(), GAP = 4, HEAD = 58;
  let d = null, video = new Set(), rows = [], cols = 3, cell = 100, width = 0, cur = 0, goal = null, timer = 0, asked = 0, frame = 0, was = false, pin = null;
  const rowOf = i => { let a = 0, b = rows.length - 1; while (a < b) { const m = (a + b + 1) >> 1; rows[m].start <= i ? a = m : b = m - 1; } return a; }, over = () => menu() + rail.offsetHeight;
  const menu = () => { const h = document.querySelector("header"); return h ? h.offsetHeight - (h.classList.contains("slim") ? parseFloat(getComputedStyle(h).getPropertyValue("--tuck")) || 0 : 0) : 0; };   // its lower rows tuck away while you scroll down
  function lay() {
    width = node.clientWidth; if (!width || !d) return; cols = width < 560 ? 3 : Math.max(4, Math.floor(width / 168)); cell = (width - GAP * (cols - 1)) / cols; rows = []; let y = 0, i = 0;
    for (const [m, n] of d.months) { rows.push({ y, h: HEAD, start: i, n: 0, m, all: n }); y += HEAD; for (let k = 0; k < n; k += cols) { rows.push({ y, h: cell + GAP, start: i + k, n: Math.min(cols, n - k), m }); y += cell + GAP; } y += 18; i += n; }
    node.style.height = y + "px"; live.forEach(r => r.remove()); live.clear(); paint();
  }
  const one = (i, m) => { const id = d.ids[i], film = video.has(id), what = film ? el("video", { "data-src": `/photo/${id}`, preload: "metadata", muted: "", playsinline: "", tabindex: -1 }) : el("img", { "data-src": `/photo/${id}`, alt: "", decoding: "async" }), c = el("button", { type: "button", class: film ? "cell clip" : "cell", "data-i": i, tabindex: i === cur ? 0 : -1, "aria-label": `${film ? "Video" : "Picture"} ${num(i + 1)} of ${num(d.ids.length)}, ${date(m)}` }, what);
    what.addEventListener(film ? "loadeddata" : "load", () => c.classList.add("in")); what.addEventListener("error", () => { if (what.getAttribute("src")) { c.classList.add("lost"); what.style.display = "none"; c.append(el("span", { text: "File not found" })); } }); return c; };
  const fetchNow = () => { clearTimeout(timer); asked = 0; node.querySelectorAll("[data-src]").forEach(x => { x.setAttribute("src", x.dataset.src); x.removeAttribute("data-src"); }); };
  function paint() {
    if (!rows.length) return; rail.style.top = menu() + "px"; const top = -node.getBoundingClientRect().top, a = Math.max(0, near(top - 500) - 1), b = near(top + innerHeight + 500), first = !live.size;
    for (const [r, n] of live) if ((r < a || r > b) && !n.contains(document.activeElement)) { n.querySelectorAll("img, video").forEach(x => x.removeAttribute("src")); n.remove(); live.delete(r); }   // stops what was still loading
    if (cur < rows[a].start || cur > rows[b].start + cols) { if (![...live.values()].some(n => n.contains(document.activeElement))) { cur = rows[Math.min(rows.length - 1, near(top + over()))].start; live.forEach(n => n.querySelectorAll(".cell").forEach(c => { c.tabIndex = +c.dataset.i === cur ? 0 : -1; })); } }
    for (let r = a; r <= b; r++) if (!live.has(r)) {
      const w = rows[r], n = w.n ? el("div", { class: "line", style: { top: w.y + "px", height: cell + "px", "grid-template-columns": `repeat(${cols}, ${cell}px)` } }, Array.from({ length: w.n }, (_, k) => one(w.start + k, w.m))) : el("h3", { style: { top: w.y + "px", height: HEAD + "px" } }, el("span", { text: date(w.m) }), el("small", { text: num(w.all) }));
      const after = Math.min(...[...live.keys()].filter(k => k > r)); node.insertBefore(n, live.get(after) ?? null); live.set(r, n);
    }
    const m = rows[near(Math.max(0, top + over() + 8))].m; when.textContent = date(m); for (const y of years.children) y.setAttribute("aria-current", y.dataset.y === m.slice(0, 4)); const lit = years.querySelector("[aria-current=true]"); if (lit && lit.dataset.y !== years.dataset.on) { years.dataset.on = lit.dataset.y; years.scrollLeft = lit.offsetLeft - years.clientWidth / 2 + lit.offsetWidth / 2; }
    if (first) fetchNow(); else if (!asked || Date.now() - asked < 200) { asked ||= Date.now(); clearTimeout(timer); timer = setTimeout(fetchNow, 90); }   // a fast scroll doesn't ask for everything it passes, and a long slow one doesn't wait for its end
  }
  const near = y => { let a = 0, b = rows.length - 1; while (a < b) { const m = (a + b + 1) >> 1; rows[m].y <= y ? a = m : b = m - 1; } return a; };
  const to = y => scrollTo({ top: Math.max(0, scrollY + node.getBoundingClientRect().top + y - over()), behavior: "instant" });
  const at = i => node.querySelector(`.cell[data-i="${i}"]`), bring = i => { const r = rows[rowOf(i)], y = node.getBoundingClientRect().top + r.y; if (y < over() || y + r.h > innerHeight) scrollBy({ top: y - (innerHeight + over()) / 2 + r.h / 2, behavior: "instant" }); paint(); fetchNow(); return at(i); };
  const onscroll = () => { if (!node.isConnected) { if (was) { removeEventListener("scroll", onscroll); size.disconnect(); clearTimeout(timer); } return; } if (frame) return; frame = 1; soon(() => { frame = 0; if (!node.isConnected) return; if (pin && menu() !== pin[1]) { if (Date.now() - pin[2] < 1500) to(pin[0]); pin = null; } paint(); }); };   // the menu may tuck away because of the jump itself
  const fitted = () => { was ||= node.isConnected; if (node.isConnected && node.clientWidth !== width) { lay(); if (goal) { const m = goal; goal = null; jump(m); } } }, size = new ResizeObserver(fitted); size.observe(node); let tries = 0; const early = setInterval(() => { fitted(); if (width || ++tries > 50) clearInterval(early); }, 200);   // a hidden tab measures nothing by itself
  addEventListener("scroll", onscroll, { passive: true });
  function jump(m) { if (!width || !rows.length) { goal = m; return; } const r = rows.find(x => x.m === m) ?? rows.find(x => x.m <= m) ?? rows[0]; to(r.y); paint(); pin = [r.y, menu(), Date.now()]; }
  node.addEventListener("focusin", e => { const c = e.target.closest(".cell"); if (c) { at(cur)?.setAttribute("tabindex", -1); cur = +c.dataset.i; c.tabIndex = 0; } });
  node.addEventListener("keydown", e => {
    const c = e.target.closest(".cell"); if (!c) return; const i = +c.dataset.i, r = rowOf(i), col = i - rows[r].start, line = n => { let k = r + n; while (rows[k] && !rows[k].n) k += n; return rows[k] ? rows[k].start + Math.min(col, rows[k].n - 1) : i; };
    const next = { ArrowLeft: i - 1, ArrowRight: i + 1, ArrowUp: line(-1), ArrowDown: line(1), Home: 0, End: d.ids.length - 1 }[e.key]; if (next == null) return; e.preventDefault(); bring(Math.max(0, Math.min(d.ids.length - 1, next)))?.focus({ preventScroll: true });
  });
  years.addEventListener("click", e => { const y = e.target.closest("button"); if (y) jump(e.detail && e.target.dataset.m || y.dataset.last); });
  wall.set(node, id => view(d.ids, d.ids.indexOf(id), { from: i => at(d.ids.indexOf(i))?.firstChild, back: i => { cur = d.ids.indexOf(i); const c = bring(cur); node.querySelectorAll(".cell").forEach(x => { x.tabIndex = x === c ? 0 : -1; }); return c?.firstChild; } }));
  return { node, rail, jump, fill(x) {
    d = x; video = new Set(d.videos); cur = 0; const by = {}, most = Math.max(1, ...d.months.map(m => m[1])); for (const [m, n] of d.months) (by[m.slice(0, 4)] ??= {})[m] = n; rail.hidden = !d.ids.length; rows = []; live.forEach(r => r.remove()); live.clear(); node.style.height = "0"; delete years.dataset.on;
    years.replaceChildren(...Object.entries(by).map(([y, ms]) => el("button", { type: "button", "data-y": y, "data-last": Object.keys(ms).sort().at(-1), "aria-label": `${y}, ${num(Object.values(ms).reduce((a, b) => a + b, 0))}` }, el("span", { class: "monthbars" }, Array.from({ length: 12 }, (_, i) => { const m = `${y}-${String(i + 1).padStart(2, "0")}`; return el("i", { "data-m": ms[m] ? m : null, title: ms[m] ? `${date(m)}, ${num(ms[m])}` : null, style: { "--h": ms[m] ? Math.max(.08, Math.sqrt(ms[m] / most)) : 0 } }); })), el("span", { text: y })))); lay();
  } };
}
