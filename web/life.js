// Your life in order, one day and one subject. Everything clickable in the app ends up on one of these.
import { columns } from "./charts.js";
import { logo, mark, photos } from "./icons.js";
import { spiral } from "./field.js";
import { bars } from "./shapes.js";
import { args, count, date, el, get, go, head, key, link, month, nice, note, num, part, stain, words } from "./ui.js";

const at = ts => new Date(ts * 1000).toLocaleTimeString("en-GB", { hour: "2-digit", minute: "2-digit" }), dayOf = ts => new Date(ts * 1000).toLocaleDateString("en-CA");
export const long = d => new Date(d + "T12:00:00Z").toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric", timeZone: "UTC" });
export const openDay = day => go("day", { day }), about = a => go("about", a);
export const chips = (list, open) => list.map(([t, n]) => el("button", { type: "button", class: "chip", text: n ? `${t} ${num(n)}` : t, onclick: () => open(t) }));
const step = ([ts, source, kind, who, text]) => el("li", {}, el("time", { text: at(ts) }), logo(source, 20, kind), el("div", {}, el("small", { text: nice(kind) }, who && [", ", link(who, () => about({ who }))]), words(kind, text)));
const trail = t => el("article", { class: "trail" }, el("h3", {}, el("button", { type: "button", class: "link", text: t.topic, onclick: () => about({ topic: t.topic }) })), el("button", { type: "button", class: "link", text: long(dayOf(t.steps[0][0])), onclick: () => openDay(dayOf(t.steps[0][0])) }), el("ol", { class: "steps" }, t.steps.map(step)));

export async function life() {
  const [d, t, e, days] = await Promise.all([get("life"), get("trails"), get("evolution"), get("days")]), open = x => x.open.day ? openDay(x.open.day) : about(x.open);
  if (!d.years.length) return [head("Your life", "No moments stand out yet. More months, or another service on the Data page, give it something to work with.")];
  const years = [...d.years].reverse(), chapter = Object.fromEntries(e.chapters.map(c => [c.year, c])), total = days.days.reduce((s, [, by]) => s + Object.values(by).reduce((a, b) => a + b, 0), 0);
  const strip = list => list.length > 0 && el("div", { class: "strip" }, list.map(n => { const i = el("img", { src: `/photo/${n}`, loading: "lazy", alt: "" }); i.addEventListener("error", () => i.remove()); return i; }));
  const says = y => { const c = chapter[y]; if (!c) return null; const w = c.words.slice(0, 3).map(x => x[0]); return [w.length > 1 && `You kept searching for ${w.slice(0, -1).join(", ")} and ${w.at(-1)}.`, c.night && `Nights ended around ${c.night}.`].filter(Boolean).join(" "); };
  const when = x => new Date(x.day + "T12:00Z").toLocaleDateString("en-GB", { month: "short", ...(["day", "trip", "device"].includes(x.kind) ? { day: "numeric" } : {}) });
  const scenes = years.map(y => el("section", { class: "scene", id: "y" + y.year }, strip(y.photos) || el("div", { class: "murmur", "aria-hidden": "true" }, (chapter[y.year]?.words ?? []).slice(0, 12).map(w => el("span", { text: w[0] }))), el("h2", { text: y.year }), says(y.year) && el("p", { class: "says", text: says(y.year) }), el("ol", { class: "events" }, y.events.slice(0, 9).map(x => el("li", { class: x.kind }, el("time", { text: when(x) }), el("button", { type: "button", text: x.text, onclick: () => open(x) }))))));
  return [el("section", { class: "scene curtain" }, el("div", { class: "behind", "aria-hidden": "true" }, spiral(days)), el("h1", { text: `Your life since ${years[0]?.year}` }), el("p", { class: "says", text: `${num(total)} things you searched, watched, wrote and sent, over ${num(days.days.length)} days.` })), scenes,
    el("section", { class: "ring" }, el("h2", { text: "Every day of it" }), note("One turn is a year. Longer ticks are busier days. Click one to open that day."), key(days.sources.map(s => [nice(s), stain(s)])), spiral(days)),
    el("div", { class: "after" }, part("One thing led to another", "Real moments where a search, a video, a question or a like about the same topic followed each other within two hours.", el("div", { class: "trails" }, t.trails.map(trail)))),
    el("div", { class: "rail", role: "group", "aria-label": "Jump to a year" }, scenes.map((s, i) => el("button", { type: "button", text: years[i].year, onclick: () => s.scrollIntoView() })))];
}

// The day as one strip from midnight to midnight. Each block is a sitting; taller means more happened.
function clock24(d) {
  const from = new Date(d.day + "T00:00").getTime() / 1000, spot = ts => Math.max(0, Math.min(100, (ts - from) / 864)), most = Math.max(...d.sittings.map(s => s.n));
  return el("div", { class: "today" }, el("div", { class: "strip24" }, d.sittings.map((s, i) => el("button", { type: "button", "aria-label": `${at(s.from)} to ${at(s.to)}, ${num(s.n)} things`, title: `${at(s.from)} to ${at(s.to)}, ${num(s.n)} things`, style: { left: spot(s.from) + "%", width: Math.max(.6, spot(s.to) - spot(s.from)) + "%", height: 22 + 78 * Math.sqrt(s.n / most) + "%" }, onclick: () => document.getElementById("s" + i).scrollIntoView({ behavior: matchMedia("(prefers-reduced-motion: reduce)").matches || document.documentElement.classList.contains("calm") ? "auto" : "smooth", block: "center" }) }))),
    el("div", { class: "hours", "aria-hidden": "true" }, ["00:00", "06:00", "12:00", "18:00", "24:00"].map(t => el("span", { text: t }))));
}

export async function day() {
  const d = await get("day", args()), pick = el("input", { type: "date", "aria-label": "Day", onchange: e => e.target.value && openDay(e.target.value) }); pick.value = d.day;
  const step2 = (to, text) => to && el("button", { type: "button", class: "go", text, onclick: () => openDay(to) });
  return [head(long(d.day), d.n ? `${num(d.n)} things in ${d.sittings.length} sitting${d.sittings.length === 1 ? "" : "s"}. A break of 45 minutes starts a new one.` : "Nothing recorded on this day."), el("div", { class: "more center" }, step2(d.before, "Day before"), pick, step2(d.after, "Day after")), d.usual && el("p", { class: "center says2" }, `${num(d.usual.n)} of them were your own doing, ${d.usual.above >= .4 && d.usual.above <= .6 ? "a normal amount for that year" : d.usual.above > .6 ? `more than on ${Math.floor(d.usual.above * 100)}% of the days that year` : `fewer than on most days that year`}. The middle day had ${num(d.usual.typical)}.`), d.n > 0 && clock24(d),
    d.new.length > 0 && el("section", { class: "began" }, el("h2", { text: "It began on this day" }), d.new.map(([who, kind, n]) => el("p", {}, kind === "person" ? "Your first message with " : "The first video from ", link(who, () => about({ who })), kind === "person" ? `. You have talked on ${num(n)} days.` : `. You have watched it on ${num(n)} days.`))),
    d.sittings.map((s, i) => el("section", { class: "sitting", id: "s" + i }, el("div", { class: "when" }, el("h2", { text: at(s.from) === at(s.to) ? at(s.from) : `${at(s.from)} to ${at(s.to)}` }), s.place && el("button", { type: "button", class: "link", text: s.place[2] === "guess" ? "Rough area, guessed by Google" : "On the map", onclick: () => go("places", { lat: s.place[0], lng: s.place[1] }) })),
      el("div", {}, el("p", {}, s.kinds.map(([k, n], j) => [j > 0 && ", ", link(count(k, n), () => go("records", { kind: k, day: d.day }))])), chips(s.topics, topic => about({ topic })), chips(s.people, who => about({ who })), photos(s.photos), s.items.length > 0 && el("details", { open: s.items.length <= 12 ? "" : null }, el("summary", { text: `What happened (${s.items.length})` }), el("ol", { class: "steps" }, s.items.map(step)))))),
    d.same.length > 1 && part("The same date in other years", null, bars(d.same.map(([k, n]) => [k.slice(0, 4), [n], k]), { names: ["things"], pick: openDay }))];
}

const link2 = (open, ...kids) => el("button", { type: "button", class: "plain", onclick: open }, kids);

export async function subject() {
  const a = args(), d = await get("connect", a), name = a.topic ?? a.who ?? a.q ?? (a.lat ? (d.near ?? `Around ${a.lat}, ${a.lng}`) : a.from && a.to ? (a.from === a.to ? long(a.from) : `${long(a.from)} to ${long(a.to)}`) : "Everything");
  if (!d.n) return [head(name, "Nothing matches this.")];
  const months = [...new Set(d.months.map(m => m[0]))], by = Object.fromEntries(d.months.map(([m, s, n]) => [m + s, n])), hours = Array(24).fill(0); for (const [h, n] of d.hours) hours[h] = n;
  const near = (title, rows, open) => rows.length > 0 && part(title, null, bars(rows.map(([k, , x]) => [k, [x]]), { names: ["times more than on an ordinary day"], pick: open }));
  return [a.q && el("div", { class: "crest" }, mark(name, d.kinds.some(k => k[0] === "game") ? "game" : "word", 54)), head(name, `${num(d.n)} things you did on ${num(d.days)} days, from ${long(d.first)} to ${long(d.last)}.${d.got ? ` ${num(d.got)} messages came back.` : ""}`), el("div", { class: "logos center" }, d.sources.map(s => link2(() => go("records", { ...a, source: s }), logo(s, 26), nice(s)))),
    part("Over time", "Click a month to read it.", columns(months, d.sources.map(s => [nice(s), stain(s), months.map(m => by[m + s] ?? 0)]), { h: 260, pick: i => go("records", { ...a, ...month(months[i]) }) })),
    d.trails.length > 0 && part("One thing led to another", null, el("div", { class: "trails" }, d.trails.map(trail))),
    part("On the same days", "What shows up more on these days than on an ordinary day. It doesn't mean one caused the other.", el("div", { class: "small" }, near("People you wrote to", d.people, who => about({ who })), near("Topics", d.topics, topic => about({ topic })), near("Channels", d.channels, who => about({ who })), near("Artists", d.artists, who => about({ who })))),
    el("div", { class: "two" }, part("Time of day", null, columns(hours.map((_, h) => String(h).padStart(2, "0")), [["Things", "var(--data)", hours]], { h: 200, pick: hour => go("records", { ...a, hour }) })), part("Busiest days", null, bars(d.peaks.map(([k, n]) => [date(k), [n], k]), { pick: openDay }))),
    d.words.length > 0 && part("Words that come with it", null, chips(d.words, q => about({ q }))), d.photos.length > 0 && part("Photos", null, photos(d.photos)),
    part("What it is made of", null, el("div", { class: "logos" }, d.kinds.map(([k, s, n]) => link2(() => go("records", { ...a, source: s, kind: k }), logo(s, 22, k), count(k, n))))), el("button", { type: "button", class: "go", text: "Read every record", onclick: () => go("records", a) })];
}
