// The menu: a marker that slides to where you are, a bar that slims while you read, a look at each section's pages, and a finder for all of them.
import { mark as badge } from "./icons.js";
import { $, el, get, go } from "./ui.js";

const still = matchMedia("(prefers-reduced-motion: reduce)"), bar = document.querySelector("header"), row = $("nav"), pages = $("rest"), peek = $("peek"), seek = $("seek"), field = seek.querySelector("input"), list = $("found"), touch = () => matchMedia("(hover: none)").matches;
const plain = t => t.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase(), read = () => { try { return JSON.parse(localStorage.getItem("recent")) ?? []; } catch { return []; } };
let all = {}, rest = {}, line = {}, tint = {}, marks = new Map(), shown = null, open = null, timer = 0;

// sections: {section: {page: [name, ...]}}, words: a line about each page. "Settings" has its own link in the corner.
export function menu(sections, words, tints, waiting = {}) {
  all = sections; rest = waiting; marks = new Map(); shown = null; row.replaceChildren(); line = words; tint = tints;
  row.append(...Object.entries(all).filter(([s]) => s !== "Settings").map(([s, p]) => {
    const many = Object.keys(p).length > 1, a = el("a", { href: "#" + Object.keys(p)[0], text: label(s), "aria-expanded": many ? "false" : null, "aria-controls": many ? "peek" : null }); marks.set(s, a); if (!many) { a.addEventListener("pointerenter", () => later(null)); a.addEventListener("focus", close); return a; }
    a.addEventListener("pointerenter", e => e.pointerType === "mouse" && later(s)); a.addEventListener("focus", () => a.matches(":focus-visible") && later(s, 320));
    a.addEventListener("click", e => { if (touch() && a.hasAttribute("aria-current") && open !== s) { e.preventDefault(); show(s); } else close(); });   // on a touch screen a second tap opens the list
    a.addEventListener("keydown", e => { if (e.key === "ArrowDown") { e.preventDefault(); show(s); peek.querySelector("a")?.focus(); } }); return a;
  }));
}

// A section with one page goes by the name of that page.
const label = s => { const p = Object.values(all[s]); return p.length === 1 ? p[0][0] : s; };

// The marker goes from the old place to the new one. Without an old place it is simply there.
function mark(nav, a, jump) {
  const i = nav.querySelector("i") ?? nav.appendChild(el("i", { "aria-hidden": "true" })); if (!a) { i.style.opacity = 0; return; }
  if (jump || i.style.opacity !== "1") i.style.transition = "none"; i.style.width = a.offsetWidth + "px"; i.style.transform = `translateX(${a.offsetLeft}px)`; i.style.opacity = 1; if (i.style.transition) { i.offsetWidth; i.style.transition = ""; }
}
// The pill carries its own copy of every name, in its own ink, and only the part under it shows. So the text on it is readable halfway through a move too.
function pill(a, jump) {
  if (!marks.size) return; let i = row.querySelector("i"); if (!i) i = row.appendChild(el("i", { "aria-hidden": "true" }, [...marks.keys()].map(s => el("span", { text: label(s) })))); if (!a) { i.style.opacity = 0; return; }
  const last = [...marks.values()].at(-1), all = last.offsetLeft + last.offsetWidth, to = `inset(0px ${all - a.offsetLeft - a.offsetWidth}px 0px ${a.offsetLeft}px round 22px)`; if (i.dataset.to === to && i.style.opacity === "1") return;   // on its way there already
  i.dataset.to = to; if (jump || i.style.opacity !== "1") i.style.transition = "none";
  i.style.width = all + "px"; [...marks.values()].forEach((x, n) => Object.assign(i.children[n].style, { left: x.offsetLeft + "px", width: x.offsetWidth + "px" }));
  i.style.clipPath = to; i.style.opacity = 1; if (i.style.transition) { i.offsetWidth; i.style.transition = ""; }
}
const fade = nav => { const more = nav.scrollWidth - nav.clientWidth; nav.classList.toggle("fl", nav.scrollLeft > 4); nav.classList.toggle("fr", nav.scrollLeft < more - 4); };
const center = (nav, a, jump) => { if (a) nav.scrollTo({ left: a.offsetLeft - (nav.clientWidth - a.offsetWidth) / 2, behavior: jump || still.matches ? "instant" : "smooth" }); fade(nav); };

// Shows where you are, at once, before the page itself is ready.
export function stand(section, name, back) {
  const first = !shown, order = Object.keys(all), from = order.indexOf(shown?.section), changed = shown?.section !== section; close(); wide();
  for (const [s, a] of marks) s === section ? a.setAttribute("aria-current", section === name || (Object.keys(all[s]).length === 1 && name in all[s]) ? "page" : "true") : a.removeAttribute("aria-current");
  pill(marks.get(section), first); center(row, marks.get(section), first);
  section === "Settings" ? $("more").setAttribute("aria-current", "page") : $("more").removeAttribute("aria-current");
  if (changed) { pages.replaceChildren(...Object.entries(all[section] ?? {}).map(([k, [text]]) => el("a", { href: "#" + k, text, "data-page": k }))); pages.setAttribute("aria-label", `Pages in ${section}`); if (!first) { pages.style.setProperty("--from", order.indexOf(section) > from ? "28px" : "-28px"); pages.classList.remove("in"); pages.offsetWidth; pages.classList.add("in"); } }
  pages.querySelector(".back")?.remove(); if (back) pages.prepend(el("button", { type: "button", class: "back", text: "Back", onclick: () => history.back() }));
  let on = null; for (const a of pages.querySelectorAll("a")) a.dataset.page === name ? (on = a).setAttribute("aria-current", "page") : a.removeAttribute("aria-current");
  pages.hidden = Object.keys(all[section] ?? {}).length < 2 && !back; mark(pages, on, changed); center(pages, on, changed); shown = { section, name }; measure();
  if (all[section]?.[name] && !["home", "settings"].includes(name)) try { localStorage.setItem("recent", JSON.stringify([name, ...read().filter(k => k !== name)].slice(0, 6))); } catch { /* a private window forgets */ }
}

// The bar keeps its height in the page, so nothing jumps. Only what you see of it gets smaller.
function measure() { bar.style.setProperty("--tuck", Math.max(0, bar.offsetHeight - $("mark").offsetTop - $("mark").offsetHeight - 8) + "px"); }
let was = 0, run = 0; const wide = () => { bar.classList.remove("slim"); run = 0; was = scrollY; };
addEventListener("scroll", () => {
  const y = Math.max(0, scrollY), d = y - was; was = y; bar.classList.toggle("over", y > 8); run = Math.sign(d) === Math.sign(run) ? run + d : d;
  if (y < 90 || run < -14) bar.classList.remove("slim"); else if (run > 24 && !open && !bar.querySelector(":focus-visible")) bar.classList.add("slim");
}, { passive: true });
bar.addEventListener("focusin", e => e.target.matches(":focus-visible") && wide());
new ResizeObserver(() => { measure(); pill(marks.get(shown?.section), true); mark(pages, pages.querySelector("[aria-current]"), true); fade(row); fade(pages); }).observe(bar); for (const n of [row, pages]) n.addEventListener("scroll", () => fade(n), { passive: true });

// Pointing at a section shows its pages. The wait lets a hand cross other sections on its way down to the list.
let py = 0, down = false; bar.addEventListener("pointermove", e => { down = e.clientY > py + 1; py = e.clientY; });
function later(s, wait) { clearTimeout(timer); timer = setTimeout(() => s ? show(s) : close(), wait ?? (open ? down || !s ? 300 : 90 : 170)); }
function show(s) {
  clearTimeout(timer); if (open === s) return; for (const [k, a] of marks) if (a.hasAttribute("aria-expanded")) a.setAttribute("aria-expanded", String(k === s)); wide(); open = s;
  peek.setAttribute("aria-label", `Pages in ${s}`); peek.style.setProperty("--c", `var(--${tint[s]})`); peek.replaceChildren(...Object.entries(all[s]).map(([k, [text]]) => el("a", { href: "#" + k, "aria-current": k === shown?.name ? "page" : null, onclick: close }, el("b", { class: "name", text }), " ", line[k] && el("span", { text: line[k] })))); peek.hidden = false;
  const a = marks.get(s), box = bar.getBoundingClientRect(), r = a.getBoundingClientRect(); peek.style.top = box.height + 4 + "px"; peek.style.left = Math.max(12, Math.min(r.left - 8, box.width - peek.offsetWidth - 12)) + "px";
}
export function close() { clearTimeout(timer); if (!open) return; marks.get(open)?.setAttribute("aria-expanded", "false"); open = null; peek.hidden = true; }
peek.addEventListener("pointerenter", () => clearTimeout(timer)); for (const n of [peek, row]) n.addEventListener("pointerleave", e => e.pointerType === "mouse" && later(null));
document.addEventListener("pointerdown", e => { if (open && !e.target.closest("#peek, #nav")) close(); });
bar.addEventListener("focusout", e => { if (open && e.relatedTarget && !e.relatedTarget.closest("#peek, #nav")) close(); });
peek.addEventListener("keydown", e => {
  const links = [...peek.querySelectorAll("a")], i = links.indexOf(document.activeElement), to = { ArrowDown: i + 1, ArrowRight: i + 1, ArrowUp: i - 1, ArrowLeft: i - 1, Home: 0, End: links.length - 1 }[e.key]; if (to == null) return;
  e.preventDefault(); to < 0 ? marks.get(open)?.focus() : links[Math.min(to, links.length - 1)].focus();
});
addEventListener("keydown", e => { if (e.key === "Escape" && open) { const back = peek.contains(document.activeElement) && marks.get(open); close(); if (back) { back.focus(); clearTimeout(timer); } } });

// For long pages: a list of the parts, and long lists that start short on a phone. What is folded says how much there is.
export const narrow = () => matchMedia("(max-width: 700px)").matches;
export const few = (items, make, n = 3) => !narrow() || items.length < n + 2 ? make(items) : [make(items.slice(0, n)), el("details", { class: "rest" }, el("summary", { text: `Show ${items.length - n} more` }), make(items.slice(n)))];
export function jumps(nodes) {
  const parts = nodes.flat(9).filter(Boolean).flatMap(n => n.matches("section") ? [n] : n.matches(".two") ? [...n.children] : []).map(s => s.querySelector("h2")).filter(Boolean); if (parts.length < 5) return null;
  return el("nav", { class: "jumps", "aria-label": "On this page" }, parts.map(h => el("button", { type: "button", class: "chip", text: h.textContent, onclick: () => { h.tabIndex = -1; h.focus({ preventScroll: true }); h.scrollIntoView({ block: "start", behavior: still.matches ? "instant" : "smooth" }); } })));
}

// The finder. An empty box lists where you were and every page, so on a phone it's also the whole menu.
let rows = [], at = 0, known = null;
const KIND = { Person: ["People", "messenger", t => ({ who: t })], Subject: ["Mind", "fifth", t => ({ topic: t })], Channel: ["Watched", "google", t => ({ who: t })], Artist: ["Watched", "spotify", t => ({ who: t })], Game: ["Watched", "claude", t => ({ q: t })], Place: ["Life", "instagram", t => ({ q: t })] };
// The names in someone's own data. They are asked for once, the first time the finder opens.
const learn = () => known ??= get("home").then(d => Object.entries(d.find ?? {}).flatMap(([k, names]) => KIND[k] ? names.map(t => [k, t, plain(t.replace(/ \(group\)$/, ""))]) : [])).then(n => { known = n; if (seek.open && field.value.trim()) fill(); return n; }).catch(() => { known = null; });
function named(q) {
  if (!Array.isArray(known) || q.length < 2) return []; const parts = plain(q).split(/\s+/).filter(Boolean);
  return known.map(([k, t, n], i) => { const s = parts.map(w => n === w ? 9 : n.startsWith(w) ? 6 : n.split(/[^\p{L}\d]+/u).some(x => x.startsWith(w)) ? 4 : w.length > 2 && n.includes(w) ? 1 : 0); return [s.every(Boolean) ? s.reduce((a, b) => a + b, 0) + (n === plain(q) ? 20 : 0) : 0, i, k, t]; }).filter(x => x[0]).sort((a, b) => b[0] - a[0] || a[1] - b[1]).slice(0, 7);
}
function rank(q) {
  const parts = plain(q).split(/\s+/).filter(Boolean), out = [];
  for (const [s, p] of Object.entries(all)) for (const [k, [name]] of Object.entries(p)) {
    const n = plain(name), l = plain(line[k] ?? ""), score = parts.map(w => n === w ? 9 : n.startsWith(w) ? 7 : n.split(/\s+/).some(x => x.startsWith(w)) ? 5 : l.split(/[^\p{L}\d]+/u).some(x => x.startsWith(w)) ? 3 : n.includes(w) ? 2 : plain(s).startsWith(w) ? 1 : 0);
    if (score.every(Boolean)) out.push([score.reduce((a, b) => a + b, 0) + (n === plain(q.trim()) ? 20 : 0), s, k]);
  }
  for (const [k, [name]] of Object.entries(rest)) if (parts.every(w => plain(name).includes(w))) out.push([0, null, k]);
  return out.sort((a, b) => b[0] - a[0]).map(([, s, k]) => [s, k]);
}
function fill() {
  const q = field.value.trim(), option = (page, name, text, c, open, logo) => { const n = rows.push(open) - 1; return el("li", { id: "f" + n, role: "option", "aria-selected": "false", style: { "--c": c }, onclick: () => pick(n), onpointermove: () => at !== n && aim(n) }, el("b", {}, logo && badge(name, logo, 17), name), " ", text && el("span", { text })); };
  const idle = k => option(k, rest[k][0], line[k], "var(--rest)", () => { location.hash = k; }), item = (s, k) => s ? option(k, all[s][k][0], line[k] ?? s, `var(--${tint[s]})`, () => { location.hash = k; }) : idle(k), group = (name, items) => items.length > 0 && el("ul", { role: "group", "aria-label": name }, el("li", { role: "presentation", class: "of", text: name }), items); rows = [];
  if (q) { const hits = rank(q).slice(0, 6); list.replaceChildren(el("ul", { role: "group", "aria-label": "Results" }, hits.map(([s, k]) => item(s, k)), named(q).map(([, , k, t]) => option("about", t.replace(/ \(group\)$/, ""), k, `var(--${KIND[k][1]})`, () => go("about", KIND[k][2](t)), { Game: "game", Channel: "channel" }[k])), option("records", `Search your records for \u201c${q}\u201d`, null, "var(--rest)", () => go("records", { q })))); }
  else { const of = k => Object.keys(all).find(s => k in all[s]), recent = read().filter(k => k !== shown?.name && of(k)).slice(0, 5); list.replaceChildren(...[group("Recent", recent.map(k => item(of(k), k))), ...Object.entries(all).map(([s, p]) => group(s, Object.keys(p).map(k => item(s, k)))), group("Needs more data", Object.keys(rest).map(idle))].filter(Boolean)); }
  list.classList.toggle("every", !q); aim(0); list.scrollTop = 0;
}
function aim(n) { at = (n + rows.length) % rows.length; for (const li of list.querySelectorAll("[role=option]")) { const on = li.id === "f" + at; li.setAttribute("aria-selected", String(on)); if (on) li.scrollIntoView({ block: "nearest" }); } field.setAttribute("aria-activedescendant", "f" + at); }
function pick(n) { const open = rows[n]; seek.close(); open?.(); }
export function find() { if (seek.open) return; close(); field.value = ""; seek.showModal(); fill(); field.focus(); learn(); }
$("find").addEventListener("click", find); $("find").title = /Mac|iP/.test(navigator.platform) ? "Find a page (⌘K)" : "Find a page (Ctrl+K)"; field.addEventListener("input", fill); seek.addEventListener("click", e => e.target === seek && seek.close()); seek.querySelector("button").addEventListener("click", () => seek.close());
field.addEventListener("keydown", e => { const by = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (by) { e.preventDefault(); aim(at + by); } else if (e.key === "Enter" && !e.isComposing) { e.preventDefault(); pick(at); } });
addEventListener("keydown", e => {
  const typing = e.target.closest?.("input, textarea, select, [contenteditable]"); if ((e.ctrlKey || e.metaKey) && !e.altKey && !e.shiftKey && e.key.toLowerCase() === "k") { e.preventDefault(); seek.open ? seek.close() : document.querySelector("dialog[open]") || find(); } else if (e.key === "/" && !typing && !e.ctrlKey && !e.metaKey && !e.altKey && !document.querySelector("dialog[open]")) { e.preventDefault(); find(); }
});
$("skip").addEventListener("click", e => { e.preventDefault(); $("main").focus(); });   // the address says which page is open, so this link can't change it
