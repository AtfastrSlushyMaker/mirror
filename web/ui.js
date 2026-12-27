// Building blocks shared by every page. Text always goes in as text, never as HTML.
export const $ = id => document.getElementById(id), num = n => Number(n).toLocaleString("en"), pct = x => x === 0 ? "0%" : (x * 100).toFixed(x < 0.1 ? 1 : 0) + "%";
export const nice = k => { k = String(k).replaceAll("_", " ").replace(/^dm /, "message ").replace(/^ai /, "AI ").replace(/^tiktok/, "TikTok").replace(/^chatgpt/, "ChatGPT").replace(/^health$/, "Apple Health").replace(/^x /, "X "); return k[0]?.toUpperCase() + k.slice(1); };
const MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
export const date = d => { const m = /^(\d{4})-(\d\d)(?:-(\d\d))?$/.exec(d); return m ? `${m[3] ? +m[3] + " " : ""}${MONTHS[m[2] - 1]} ${m[1]}` : String(d); };   // 2024-05-08 as 8 May 2024
const COUNT = { dm_received: "message* received", dm_sent: "message* sent", chat_sent: "Discord message* sent", server_message: "server message* sent", bot_command: "bot command*", voice_chat: "visit* to a voice room", server_join: "server* joined", server_leave: "server* left", watch: "video* watched", listen: "song* played", song_skipped: "song* skipped", podcast: "podcast episode* played", video_shown: "video* shown", reel_shown: "reel* shown", post_shown: "post* shown", thread_shown: "thread* shown", ad_shown: "ad* shown", video_ad: "video ad*", search: "search+", image_search: "image search+", video_search: "video search+", store_search: "store search+", map_search: "map search+", ai_search: "AI search+", auto_search: "automatic search+", visit: "page* opened", image_view: "image* opened", post_like: "post like*", video_like: "video like*", story_like: "story like*", comment_like: "comment like*", reaction: "reaction*", comment: "comment*", ai_prompt: "AI prompt*", map_view: "map view*", game: "game session*", install: "app* installed", follow: "new follow*", device_access: "app* opened", post_saved: "post* saved", call: "call*", tiktok_watch: "TikTok* watched", live_watch: "live* watched", series_watch: "series watched", x_like: "X like*", post: "post* written", repost: "repost*", live_chat: "live comment*", workout: "workout*" };
COUNT.reaction_got = "reaction* received"; COUNT.reaction_sent = "reaction* sent";
export const count = (k, n) => `${num(n)} ${COUNT[k] ? COUNT[k].replace("*", n === 1 ? "" : "s").replace("+", n === 1 ? "" : "es") : nice(k).toLowerCase()}`;
export const clock = h => { const m = Math.round(h * 60) % 1440; return String(Math.floor(m / 60)).padStart(2, "0") + ":" + String(m % 60).padStart(2, "0"); };
const STAINS = { google: "var(--google)", messenger: "var(--messenger)", instagram: "var(--instagram)", claude: "var(--claude)", chatgpt: "var(--chatgpt)", tiktok: "var(--tiktok)", x: "var(--x)", facebook: "var(--facebook)", discord: "var(--discord)", spotify: "var(--spotify)" };
export const stain = s => STAINS[s] ?? "var(--rest)", SERIES = ["var(--google)", "var(--messenger)", "var(--instagram)", "var(--claude)", "var(--fifth)", "var(--rest)"];

function fill(e, props, kids) {
  for (const [k, v] of Object.entries(props)) {
    if (v == null) continue;
    if (k === "text") e.textContent = v;
    else if (k === "style") Object.entries(v).forEach(([a, b]) => e.style.setProperty(a, b));
    else if (k.startsWith("on")) e.addEventListener(k.slice(2), v);
    else e.setAttribute(k, v);
  }
  e.append(...kids.flat(9).filter(x => x != null && x !== false));
  return e;
}
export const el = (tag, props = {}, ...kids) => fill(document.createElement(tag), props, kids);
export const svg = (tag, props = {}, ...kids) => fill(document.createElementNS("http://www.w3.org/2000/svg", tag), props, kids);

export async function get(name, args = {}) {
  const r = await fetch(`/api/${name}?` + new URLSearchParams(args));
  if (!r.ok) throw Error(`${name} returned ${r.status}`);
  return r.json();
}
export const go = (page, args = {}) => { location.hash = page + "?" + new URLSearchParams(args); };
export const args = () => Object.fromEntries(new URLSearchParams(location.hash.split("?")[1] ?? ""));

export const note = t => el("p", { class: "dim", text: t }), // The top of a page. Most open with a finding in large type; "tool" keeps it small so the tool itself is in view.
  head = (t, d, kind = "") => [el("div", { class: `open ${kind}` }, el("h1", { class: String(t).length > 24 ? "long" : null, text: t }), d && el("p", { class: "lead", text: d }))];
export const part = (title, text, ...kids) => el("section", {}, el("h2", { text: title }), text && note(text), kids);
export const stats = list => el("div", { class: `stats${list.length > 5 ? " many" : ""}`, style: { "--n": Math.ceil(list.length / 2) } }, list.map(([v, t, open]) => el(open ? "button" : "div", open ? { type: "button", onclick: open } : {}, el("b", { text: v }), el("span", { text: t }))));   // the third value makes a number clickable
export const link = (text, open, look = "link soft") => el("button", { type: "button", class: look, text, onclick: open });   // goes in a sentence or in a table cell
export const month = m => ({ from: `${m}-01`, to: `${m}-31` }), whole = y => ({ from: `${y}-01-01`, to: `${y}-12-31` });
// The words of one record. A search, a video or a title opens everything around it; a message is only text.
const OPENS = new Set(["search", "image_search", "video_search", "store_search", "map_search", "ai_search", "watch", "game", "song", "listen", "song_skipped", "podcast", "install", "visit", "video_like"]);
export const words = (kind, text) => !text ? null : OPENS.has(kind) && text.length <= 160 ? el("p", {}, link(text, () => go("about", { q: text }))) : el("p", { text });
export const key = names => el("div", { class: "key" }, names.map(([n, c]) => el("span", { text: n, style: { "--c": c } })));
export const table = (cols, rows) => el("div", { class: "scroll", tabindex: 0 }, el("table", {},
  el("thead", {}, el("tr", {}, cols.map((c, i) => el("th", { class: typeof rows[0]?.[i] === "number" ? "n" : null, text: c })))),
  el("tbody", {}, rows.map(r => el("tr", {}, r.map(v => el("td", { class: typeof v === "number" ? "n" : "t", text: v instanceof Node ? null : typeof v === "number" ? num(v) : v ?? "" }, v instanceof Node && v)))))));
export const more = (cols, rows) => el("details", {}, el("summary", { text: "Show as a table" }), table(cols, rows));

// Graphs draw themselves once, when they come into view.
const calm = matchMedia("(prefers-reduced-motion: reduce)");
const seen = new IntersectionObserver(list => { for (const { target, isIntersecting } of list) if (isIntersecting) { seen.unobserve(target); target.classList.add("go"); setTimeout(() => target.classList.remove("draw", "go"), 1600); } }, { rootMargin: "0px 0px -8% 0px" });
export function reveal(node) { if (!calm.matches) { node.classList.add("draw"); seen.observe(node); } return node; }

// The findings after the first. The rows always fill the page: pairs of unequal width, then threes, and one alone takes the whole line.
export const also = kids => {
  const n = kids.length, twos = n % 3 ? 3 - n % 3 : n > 3 ? 3 : 0, wide = n === 1 ? [12] : [...Array(twos).keys()].flatMap(i => i % 2 ? [5, 7] : [7, 5]);
  return n > 0 && reveal(el("div", { class: "also" }, kids.map((k, i) => { k.style.setProperty("--w", wide[i] ?? 4); k.style.setProperty("--i", i); if ((wide[i] ?? 4) > 4) k.classList.add("wide"); if (n === 1) k.classList.add("alone"); return k; })));
};

// Numbers count up once, when they come into view. Years and clock times stay still. A screen reader gets the final number.
const COUNTS = /^([^\d]{0,3})(\d{1,3}(?:,\d{3})+|\d+)(\.\d+)?([^\d:]{0,8})$/, counting = new IntersectionObserver(list => { for (const { target, isIntersecting } of list) if (isIntersecting) { counting.unobserve(target); target.climb?.(); } });
export function tally(root) {
  if (calm.matches || document.hidden) return;
  for (const b of root.querySelectorAll(".stats b, .tick, .bars .n, .life .n, .big")) {
    const last = b.textContent, m = b.childElementCount ? null : COUNTS.exec(last); if (!m || (!m[4] && !m[2].includes(",") && +m[2] >= 1900 && +m[2] <= 2100)) continue;
    const to = +(m[2].replaceAll(",", "") + (m[3] ?? "")), places = m[3] ? m[3].length - 1 : 0, put = v => { b.textContent = m[1] + v.toLocaleString("en", { minimumFractionDigits: places, maximumFractionDigits: places, useGrouping: m[2].includes(",") || to < 1000 }) + m[4]; };
    if (!to) continue;
    b.style.minWidth = b.getBoundingClientRect().width + "px"; b.setAttribute("aria-label", last); b.classList.add("climbs"); put(0);
    b.climb = () => { const start = performance.now(), end = () => { b.textContent = last; b.style.minWidth = ""; }, step = now => { const t = Math.min(1, (now - start) / 1100); if (t < 1) { put(to * (1 - (1 - t) ** 4)); b.frame = requestAnimationFrame(step); } }; b.frame = requestAnimationFrame(step); setTimeout(() => { cancelAnimationFrame(b.frame); end(); }, 1150); };
    counting.observe(b);
  }
}

const box = el("div", { id: "tip", hidden: "" }); document.body.append(box);
export function tip(e, title, rows) {   // rows: [value, label, colour]
  box.replaceChildren(el("div", { text: title }), ...rows.map(([v, l, c]) => el("div", {}, c && el("i", { style: { "--c": c } }), el("b", { text: v }), el("span", { text: l }))));
  box.hidden = false;
  const r = e.clientX == null || e.type === "focus" ? e.target.getBoundingClientRect() : null, x = r ? r.x + r.width / 2 : e.clientX, y = r ? r.y : e.clientY;
  box.style.left = Math.max(8, Math.min(x + 16, innerWidth - box.offsetWidth - 8)) + "px"; box.style.top = (y - box.offsetHeight - 14 < 8 ? y + 20 : y - box.offsetHeight - 14) + "px";
}
export const untip = () => { box.hidden = true; };
export function hot(node, title, rows, pick) {
  const on = e => tip(e, title, rows);
  node.addEventListener("pointermove", on); node.addEventListener("focus", on); node.addEventListener("pointerleave", untip); node.addEventListener("blur", untip);
  node.classList.add("hot");
  if (pick) { node.classList.add("pick"); node.addEventListener("click", pick); node.addEventListener("keydown", e => { if (e.key === "Enter") pick(); }); }
  return node;
}
