// The pages about them. Tools and raw data are in tools.js.
import { columns, lines } from "./charts.js";
import { spiral } from "./field.js";
import { scales } from "./services.js";
import { bars, spark, split } from "./shapes.js";
import { date, el, get, go, head, key, link, nice, note, num, part, SERIES, stain, table, whole } from "./ui.js";
import { also, app, dated, days, lives, title } from "./watched.js";

const DATA = "var(--data)", year = y => ({ from: `${y}-01-01`, to: `${y}-12-31` }), asTable = (cols, rows) => el("details", {}, el("summary", { text: "Show as a table" }), table(cols, rows));

const fit = (w, px) => `min(${px}px, calc((100vw - 40px) / ${Math.max(1, w.length * .62).toFixed(1)}))`;   // a long word shrinks to the width of a phone

function draw(c) {   // the graph that comes with a finding
  if (!c) return null;
  const unit = c.unit ?? "number";
  return { line: () => lines(c.labels, [["Usual last activity", DATA, c.values]], { unit, zero: unit !== "clock" }), columns: () => columns(c.labels, [["Videos", DATA, c.values]], { pick: i => go("records", { kind: "watch", ...year(c.labels[i]) }) }),
    lines: () => lines(c.labels, c.series.map((s, i) => [s[0], SERIES[i], s[1]]), { unit }), split: () => split(c.parts), bars: () => bars(c.rows.map(([n, v]) => [n, [v]])) }[c.type]?.();
}

export async function profile() {
  const [d, days] = await Promise.all([get("profile"), get("days")]), total = days.days.reduce((s, [, by]) => s + Object.values(by).reduce((a, b) => a + b, 0), 0);
  const [top, ...rest] = d.findings, claim = f => link(f.claim, () => go(f.page), "bare"), sure = f => el("p", { class: "trust", text: `How sure: ${f.trust}` });
  if (!top) return [head("Findings", "There isn't enough data yet to say something about you. Add an export on the Data page.")];
  return [el("div", { class: "hero" }, el("div", {}, head(top.claim, dated(top.why)), sure(top), link(`See more about ${top.area.toLowerCase()}`, () => go(top.page), "link"),
    note(`${num(total)} things on ${num(days.days.length)} days. One turn is one year, with January at the top. Longer ticks are busier days, and a click opens one.`), key(days.sources.map(s => [nice(s), stain(s)]))), spiral(days)),
    rest.filter(f => f.chart).map(f => el("section", { class: "finding" }, el("div", {}, el("h2", {}, claim(f)), el("p", { text: dated(f.why) }), sure(f)), draw(f.chart))),
    rest.some(f => !f.chart) && part("Also true about you", null, el("div", { class: "truths" }, rest.filter(f => !f.chart).map(f => el("article", {}, el("h3", {}, claim(f)), el("div", {}, el("p", { text: dated(f.why) }), sure(f)))))),
    note(`${num(d.looked)} findings from ${num(d.areas)} areas were compared. The order is how big the difference is, times how sure it is, with at most two from one area.`)];
}

export async function evolution() {
  const d = await get("evolution"); if (!d.years.length) return [head("Year by year", "A year needs at least 200 things you searched, watched or wrote.")];
  const n = d.years.length, out = el("div"), chips = list => list.map(t => el("button", { type: "button", class: "chip", text: t, onclick: () => go("about", { topic: t }) }));
  const pick = value => el("select", { onchange: () => compare() }, d.years.map(y => { const o = el("option", { value: y, text: y }); o.selected = y === value; return o; })), a = pick(d.years[Math.max(0, n - 7)]), b = pick(d.years[n - 1]);
  function compare() {
    const i = d.years.indexOf(+a.value), j = d.years.indexOf(+b.value), big = t => Math.max(t.years[i], t.years[j]), top = [...d.topics].sort((x, y) => big(y) - big(x)).slice(0, 9), max = Math.max(...top.map(big), 1);
    out.replaceChildren(key([[a.value, SERIES[1]], [b.value, SERIES[2]]]), el("div", { class: "versus" }, top.map(t => el("div", {}, el("h3", {}, link(t.topic, () => go("about", { topic: t.topic }))), bars([[a.value, [t.years[i]]]], { colours: [SERIES[1]], max }), bars([[b.value, [t.years[j]]]], { colours: [SERIES[2]], max })))));
  }
  compare();
  const list = (title, rows, kind, y) => rows.length > 0 && el("div", {}, el("h3", { text: title }), bars(rows.slice(0, 5).map(([t, c]) => [t, [c]]), { pick: q => go("records", { kind, q, ...year(y) }) }));
  const chapter = c => el("section", { class: "chapter" }, el("div", { class: "when", id: "y" + c.year }, el("b", {}, link(c.year, () => go("wrapped", { year: c.year }), "bare")), c.night && el("span", { text: `Nights ended around ${c.night}` }),
    c.busiest && el("button", { type: "button", class: "link", text: `Busiest day: ${date(c.busiest[0])}`, onclick: () => go("day", { day: c.busiest[0] }) })),
    el("div", {}, c.words.length > 0 && el("div", { class: "words" }, c.words.slice(0, 10).map(([w, k], i) => el("button", { type: "button", text: w, title: `${num(k)} searches`, style: { "font-size": fit(w, Math.max(20, 76 - i * 8)) }, onclick: () => go("about", { q: w }) }))),
      el("div", { class: "shifts" }, c.up.length > 0 && el("p", {}, "More ", chips(c.up)), c.down.length > 0 && el("p", {}, "Less ", chips(c.down))),
      el("div", { class: "small" }, el("div", {}, el("h3", { text: "Topics, per 1,000" }), bars(c.topics.slice(0, 5).map(([t, v]) => [t, [v]]), { pick: topic => go("about", { topic, ...whole(c.year) }) })), list("Most searched", c.searches, "search", c.year), list("Most watched", c.channels, "watch", c.year), list("Games", c.games, "game", c.year)),
      c.first && el("p", { class: "dim first" }, "First search of the year: “", link(c.first[0], () => go("about", { q: c.first[0] })), "”, on ", link(date(c.first[1]), () => go("day", { day: c.first[1] })))));
  const told = d.chapters.filter(c => c.words.length), name = told.length > 1 ? `From ${told[0].words[0][0]} to ${told.at(-1).words[0][0]}` : "Year by year";
  return [head(name, told.length > 1 ? `The words that set ${told[0].year} and ${told.at(-1).year} apart, and who you were in between.` : "Who you were each year, going by what you searched, watched and wrote."),
    part("Compare two years", "Out of every 1,000 things you looked at or wrote, how many were about each topic, corrected for services that begin or end.", el("form", { onsubmit: e => e.preventDefault() }, el("label", {}, "From", a), el("label", {}, "To", b)), out), [...d.chapters].reverse().map(chapter)];
}

export async function interests() {
  const [d, e] = await Promise.all([get("drift"), get("eras")]);
  if (!d.rows.length && !d.arcs.length) return [head("Interests", "This needs searches, videos, likes or AI prompts from at least one service.")];
  const p = d.path, first = (p.first ?? []).filter(([, n]) => n >= 2), widest = Math.max(...first.map(([a, n]) => Math.max(n / p.n, p.share[a] ?? 0))), away = s => s.now ? "still going" : `last seen ${date(s.last)}`, open = s => go("about", { q: s.q });
  return [title(d.told, "Interests"), also(d.told),
    d.arcs.length > 0 && part("What took hold of you, and when it let go", `Nobody named these. They are words that keep turning up together in what you search, watch, like and ask. Each mark is a month, and the band behind it is a time when the subject came up at least several times more often than it usually does.${d.typical ? ` Half of the ${num(d.holds)} times lasted longer than ${days(Math.round(d.typical))}.` : ""}`, lives([...d.arcs].sort((a, b) => a.holds[0][0] < b.holds[0][0] ? -1 : 1), open, "days"),
      el("details", {}, el("summary", { text: "Show every time as a table" }), table(["Subject", "Times", "Longest", "Strongest", ""], d.arcs.map(s => { const long = Math.max(...s.holds.map(h => h[3])), top = [...s.holds].sort((a, b) => b[2] - a[2])[0]; return [link(s.name, () => open(s)), s.holds.length, days(long), link(`${date(top[0])} to ${date(top[1])}`, () => go("about", { from: top[0], to: top[1] })), away(s)]; })))),
    p.n >= 10 && first.length > 1 && part("Where a subject starts, and where it goes next", `The app that showed the first sign, for ${num(p.n)} times that a subject took hold. The second bar is that app's share of everything, so a longer first bar means it really is where things begin.`, el("div", { class: "two" }, el("div", { class: "begins" }, first.map(([a, n]) => el("div", {}, el("h3", { text: app(a) }), bars([["Started here", [n / p.n]]], { colours: ["var(--data)"], unit: "percent", max: widest }), bars([["Of everything", [p.share[a] ?? 0]]], { colours: ["var(--rest)"], unit: "percent", max: widest })))),
      p.next.length > 0 && el("ol", { class: "routes" }, p.next.slice(0, 5).map(([a, b, n]) => el("li", {}, el("span", { text: `${app(a)}, then ${app(b)}` }), el("b", { text: num(n) })))))),
    d.rows.length > 0 && el("section", {}, el("h2", { text: "Topics, year by year" }), note("Out of every 1,000 things you searched, watched, liked or asked, how many were about each topic. The number marks its peak year. Every service has its own usual mix, so a service that begins or ends doesn't count as a change in you.")), el("section", { class: "small" }, d.rows.map(r => el("button", { type: "button", onclick: () => go("about", { topic: r.topic }) }, el("h3", { text: r.topic }), spark(d.years, r.years)))),
    d.starts.length > 1 && note(`Not everything goes back equally far: ${d.starts.map(([k, day]) => `${{ search: "searches", watch: "YouTube", post_like: "Instagram likes", ai_prompt: "AI prompts" }[k]} from ${date(day.slice(0, 7))}`).join(", ")}. Before those dates there is less to go by.`), asTable(["Topic", ...d.years], d.rows.map(r => [link(r.topic, () => go("about", { topic: r.topic })), ...r.years])),
    part("The words of each year", "What you searched far more that year than in the others. Bigger is more typical of that year.", [...e.eras].reverse().map(x => el("div", { class: "era" }, el("b", { text: x.year }),
      el("div", { class: "words" }, x.words.map(([w, c], i) => el("button", { type: "button", text: w, title: `${num(c)} searches`, style: { "font-size": fit(w, Math.max(17, 60 - i * 5)) }, onclick: () => go("records", { kind: "search", q: w, ...year(x.year) }) }))))))];
}

export async function people() {
  const d = await get("people"); if (!d.rows.length) return [head("Chats", "This needs an export with messages, such as Messenger, Instagram or Discord.")]; const top = d.rows.slice(0, 12), open = who => go("about", { who });
  return [title(d.told, "Chats"), scales(d, [SERIES[1], SERIES[2]]), also(d.told),
    part("Sent and received", "Click a chat to read it.", bars(top.map(r => [r.who, [r.sent, r.received]]), { names: ["Sent", "Received"], colours: [SERIES[1], SERIES[2]], pick: open })),
    d.wide.length > 2 && part("How widely you spread your messages", "The number of equal chats that would give the same spread. One chat that takes nearly everything gives about 1.", columns(d.wide.map(w => w[0]), [["Equal chats", SERIES[1], d.wide.map(w => w[1])]], { h: 240, pick: i => go("records", { kind: "dm_sent", ...whole(d.wide[i][0]) }) })),
    d.apps.length > 0 && part("Where each friendship lives", "People you write to in more than one app. Exports can start at different dates, so an early year may miss one app.", (s => bars(d.apps.map(([w, by]) => [w, s.map(k => by[k] ?? 0), w]), { names: s.map(nice), colours: s.map(stain), pick: open }))([...new Set(d.apps.flatMap(([, by]) => Object.keys(by)))])),
    d.met.rows.length > 0 && part("From follow to first message", `${d.met.days == null ? "" : `Usually ${num(Math.round(d.met.days))} day${Math.round(d.met.days) === 1 ? "" : "s"} after you followed them on Instagram. `}${d.met.before ? `With ${num(d.met.before)} more, you were already talking.` : ""}`, table(["Person", "Followed", "First message"], d.met.rows.slice(0, 20).map(([w, day, n]) => [link(w, () => open(w)), link(date(day), () => go("day", { day })), n ? `${num(n)} day${n === 1 ? "" : "s"} later` : "the same day"]))),
    part("How each chat came and went", "Messages per year.", el("div", { class: "small" }, top.map(r => el("button", { type: "button", onclick: () => open(r.who) }, el("h3", { text: r.who }), spark(d.years, r.years, { colour: SERIES[1] }))))),
    asTable(["Chat", "Sent", "Received", ...d.years], d.rows.map(r => [link(r.who, () => open(r.who)), r.sent, r.received, ...r.years]))];
}
export { rhythm, patterns } from "./habits.js";
