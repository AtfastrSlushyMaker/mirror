// What the data says between the lines: relationships, likely sleep, attention, rabbit holes and firsts, and how companies label them.
import { columns, lines } from "./charts.js";
import { brand, logo } from "./icons.js";
import { long, openDay } from "./life.js";
import { jumps, narrow } from "./nav.js";
import { chat, friendship, together, wait } from "./people.js";
import { bars, split } from "./shapes.js";
import { clock, date, el, get, go, head, key, link, more, nice, note, num, part, pct, SERIES, stats, whole } from "./ui.js";
import { also, app, dated, days, title } from "./watched.js";

const YOU = SERIES[1], THEM = SERIES[2], DATA = "var(--data)", about = a => go("about", a), time = h => clock(h % 24);
const tug = (label, share) => el("div", { class: "tug" }, el("span", { text: pct(share) }), el("small", { text: label }), el("span", { text: pct(1 - share) }), el("div", { class: "track", "aria-hidden": "true" }, el("i", { style: { width: share * 100 + "%", "--c": YOU } }), el("i", { style: { width: (1 - share) * 100 + "%", "--c": THEM } })));

const MEANS = { "Best friends": "The most messages, over the longest time, from both sides.", Family: "Family names in the chat, or a last name you share.", Rivals: "You compete and tease more than in your other chats.", Tension: "Harsh words with no laugh nearby, more than in your other chats. It's a guess about words, not about how you feel.", "Drifted apart": "You used to talk a lot, then it went quiet." };
const FIX = "people", fixed = () => JSON.parse(localStorage.getItem(FIX) ?? "{}");

export async function relations() {
  const d = await get("relations"), b = d.bonds, pace = Object.fromEntries((b.pace ?? []).map(([w, me, them]) => [w, [me, them]])); if (!d.people.length) return [head("Relationships", "No chats in your data yet. Messenger and Instagram exports have them.")];
  const out = el("div"), unfolded = new Set(), people = d.people, late = [...people].filter(p => p.n >= 300).sort((a, b) => b.late - a.late).slice(0, 8);
  const groups = p => { const f = fixed()[p.who]; return f ? [f] : p.tags.length ? p.tags : ["Friends"]; };
  const inGroup = g => people.filter(p => groups(p).includes(g)), first = p => p.who.split(" ")[0];
  function move(p, to) { const f = fixed(); if (to) f[p.who] = to; else delete f[p.who]; localStorage.setItem(FIX, JSON.stringify(f)); draw(); }
  const card = p => el("article", { class: "person" }, el("button", { type: "button", onclick: () => about({ who: p.who }) }, el("h3", { text: p.who }), el("p", { class: "dim", text: `${num(p.n)} messages in ${num(p.talks)} conversations` })),
    fixed()[p.who] ? note("You put them here.") : p.why.length > 0 && el("ul", {}, p.why.slice(0, 4).map(w => el("li", { text: w[0].toUpperCase() + w.slice(1) }))),
    tug("start it", p.started), tug("write more", p.sent), pace[p.who] && el("p", { class: "dim", text: `You answer in ${wait(pace[p.who][0])}, they answer in ${wait(pace[p.who][1])}.` }),
    el("label", {}, "Wrong? Move to ", el("select", { onchange: e => move(p, e.target.value) }, [["", "Let Mirror decide"], ...d.order.map(o => [o, o])].map(([v, t]) => { const o = el("option", { value: v, text: t }); o.selected = v === (fixed()[p.who] ?? ""); return o; }))));
  const circle = [...d.circle].reverse().map(c => el("div", { class: "era" }, el("b", {}, link(c.year, () => go("wrapped", { year: c.year }), "bare")), el("div", {}, el("div", { class: "tags" }, c.top.map(([w, n]) => chat(w, n))), note(`${pct(c.share)} of the messages, out of ${c.chats} chat${c.chats === 1 ? "" : "s"}`))));
  function draw() {
    const shown = narrow() ? 1 : 2;
    out.replaceChildren(...d.order.filter(g => g !== "Friends").sort((a, b) => !inGroup(a).length - !inGroup(b).length).map((g, i) => { const list = inGroup(g), cards = () => el("div", {}, el("div", { class: "folk" }, list.slice(0, shown).map(card)), list.length > shown && el("details", {}, el("summary", { text: `Show ${num(list.length - shown)} more` }), el("div", { class: "folk" }, list.slice(shown).map(card))));
      if (narrow() && i && list.length) return el("details", { class: "fold", open: unfolded.has(g) ? "" : null, ontoggle: e => unfolded[e.target.open ? "add" : "delete"](g) }, el("summary", {}, el("h2", { text: g }), el("span", { text: `${num(list.length)} ${list.length === 1 ? "person" : "people"}` })), note(MEANS[g]), cards());   // on a phone the first group is open and the others say how many they hold
      return el("section", { class: list.length ? "group" : "group none" }, el("div", {}, el("h2", { text: g }), note(MEANS[g])), list.length ? cards() : note(g === "Family" ? "Nobody here looks like family from the words alone. Move someone here if they are." : "Nobody stands out.")); }),
      part("Everyone else", null, el("div", { class: "tags" }, people.filter(p => groups(p).includes("Friends")).map(p => chat(p.who, p.n)))));
  }
  draw();
  const years = narrow() ? 2 : 5, best = inGroup("Best friends").slice(0, 3).map(first), title = best.length > 1 ? `${best.slice(0, -1).join(", ")} and ${best.at(-1)}` : "Relationships";
  const body = [together(b), friendship(b.names),
    part("Who they seem to be", `${best.length > 1 ? `Closest by the messages: ${title}. ` : ""}Every label is a guess from how you write to each other, and you can change it.`, key([["You", YOU], ["Them", THEM]]), out),
    el("div", { class: "two" }, part("Who gets your nights", "Share of messages between midnight and 05:00.", bars(late.map(p => [p.who, [p.late]]), { unit: "percent", colours: [YOU], pick: who => about({ who }) })), part("How you react", "Every reaction you put on someone's message.", bars(d.emoji.map(([e, n]) => [e, [n]]), { colours: [YOU] }))),
    part("Your circle, year by year", "The five biggest chats each year, groups included.", circle.slice(0, years), circle.length > years && el("details", {}, el("summary", { text: `Show ${num(circle.length - years)} earlier year${circle.length === years + 1 ? "" : "s"}` }), circle.slice(years))),
    d.languages.length > 0 && part("Which language you use where", "Counted from telltale words, so read it as a rough picture.", el("div", { class: "two" }, d.languages.map(l => el("div", {}, el("h3", { text: l.name }), (l.years.length > 2 ? lines : columns)(l.years, l.series.map(([n, v], i) => [n, SERIES[i], v]), { unit: "percent", h: 240 })))))];
  return [head(b.told[0]?.[0] ?? title, b.told[0] ? dated(b.told[0][1]) : "Everything here is a guess from how you write to each other."), also(b.told.slice(0, 5)), jumps(body), body];
}

export async function curious() {
  const d = await get("curious");
  const years = [...new Set(d.firsts.map(f => f[1].slice(0, 4)))];
  if (![d.firsts, d.holes, d.back, d.again, d.held, d.dives].some(x => x.length)) return [head("Rabbit holes and firsts", "This needs a few months of searches or videos.")];
  return [title(d.told, "Rabbit holes and firsts"), also(d.told),
    d.dives.length > 0 && part("The deepest dives", "Sittings that stayed on one subject, across all your apps. A break of half an hour ends one.", el("ol", { class: "dives" }, d.dives.map(x => el("li", {}, el("button", { type: "button", onclick: () => openDay(x.day), title: "Open that day", style: { "--v": Math.sqrt(x.n / d.dives[0].n) } }, el("b", { text: `${num(x.n)} things` }), el("span", {}, x.name, el("small", { text: `${num(Math.max(1, x.minutes))} minute${x.minutes > 1 ? "s" : ""} on ${date(x.day)}, ${x.apps.map(app).join(" and ")}` }))))))),
    d.held.length > 0 && part("The strongest holds", "Stretches in which one subject came up far more often than it usually does for you. The number is the days it came up.", bars(d.held.map(h => [`${h.name}, ${date(h.from.slice(0, 7))}${h.from.slice(0, 7) === h.to.slice(0, 7) ? "" : ` to ${date(h.to.slice(0, 7))}`}`, [h.active], h]), { names: ["days"], pick: h => go("about", { q: h.q, from: h.from, to: h.to }) })),
    d.firsts.length > 0 && part("When things first showed up", "New names in your searches that kept coming back, worked out from the searches themselves. The first four months are left out, since everything looks new there.", years.map(y => el("div", { class: "era firsts" }, el("b", { text: y }), el("ol", {}, d.firsts.filter(f => f[1].startsWith(y)).map(([name, day, last, n]) => el("li", {}, el("button", { type: "button", onclick: () => about({ q: name }) }, brand(name, 38, "word"), el("b", { text: name })),
      el("button", { type: "button", class: "link", title: "Open that day", onclick: () => openDay(day) }, el("small", { text: date(day) }), el("span", { text: `${num(n)} days, last ${date(last)}` })))))))),
    d.holes.length > 0 && part("One-day rabbit holes", "Words you searched again and again on one day and hardly ever since.", el("div", { class: "trails" }, d.holes.map(h => el("article", { class: "trail" }, el("h3", {}, el("button", { type: "button", class: "link", text: h.word, onclick: () => about({ q: h.word }) })), el("button", { type: "button", class: "link", text: long(h.day), onclick: () => openDay(h.day) }), note(`${h.n} different searches`), h.asked.map(t => el("p", { text: t })))))),
    el("div", { class: "two" }, d.back.length > 0 && part("What you keep going back to", "Days on which you searched exactly this.", bars(d.back.map(([t, n]) => [t, [n]]), { names: ["days"], pick: q => about({ q }) })), d.again.length > 0 && part("Videos you came back to", "Different days you opened the same one.", bars(d.again.map(([t, w, n]) => [t, [n]]), { names: ["days"], pick: q => about({ q }) })))];
}

export async function companies() {
  const d = await get("companies"), firms = Object.entries(d.advertisers), total = firms.reduce((s, [, v]) => s + v.length, 0), find = el("input", { type: "search", "aria-label": "Find a company", placeholder: "Find a company" }), out = el("div");
  const list = () => { const q = find.value.toLowerCase(), hit = firms.flatMap(([, v]) => v).filter(x => x.toLowerCase().includes(q)); out.replaceChildren(note(q ? `${num(hit.length)} match` : `The first 80 of ${num(hit.length)}`), el("ul", { class: "names" }, hit.slice(0, 80).map(text => el("li", { text })))); };
  find.addEventListener("input", list); list();
  if (!total && !d.judged && !d.years.length) return [head("Companies", "This needs a Facebook, Instagram or X export.")];
  const j = d.judged, fold = (say, tags) => tags.length > 0 && el("details", {}, el("summary", { text: say }), el("div", { class: "tags" }, tags.map(x => el("button", { type: "button", class: "chip", text: x, onclick: () => about({ q: x }) }))));
  const lists = (rows, title, text) => Object.entries(rows).map(([s, v]) => part(title, text, el("div", { class: "logos" }, el("span", {}, logo(s, 24), nice(s))), el("div", { class: "tags" }, v.map(x => el("button", { type: "button", class: "chip", onclick: () => about({ q: x }) }, brand(x, 18), " ", x)))));
  return [title(d.told, "Companies"), stats([[num(d.every), "advertisers with you on a list"], d.both > 0 && [num(d.both), "on more than one service's list"], [num(Object.values(d.labels).flat().length), "labels on you"], d.clicked.length > 0 && [num(d.clicked.length), "ads clicked on record"]].filter(Boolean)), also(d.told),
    j?.services.some(s => s.n >= 5) && part("What they think you like, checked", `Every label against what you searched, watched, liked, asked and followed. A label fits when its words come up together on at least ${num(j.floor)} days. No trace doesn't prove it wrong: age, travel or devices don't show up as words.`,
      j.services.filter(s => s.n >= 5).map(s => el("div", { class: "judged" }, el("h3", {}, logo(s.name, 22), ` ${nice(s.name)}, ${num(s.n)} labels`), split([["Fits you", s.fits], ["A few signs", s.n - s.fits - s.none], ["No trace", s.none]].filter(x => x[1])), s.best.length > 0 && bars(s.best.slice(0, 5).map(([t, n]) => [t, [n]]), { names: ["days"], pick: q => about({ q: q.replace(/ \(.*\)/, "") }) }), fold(s.none > s.odd.length ? `${s.odd.length} of the ${num(s.none)} with no trace` : `${num(s.none)} with no trace`, s.odd)))),
    j?.missed.length > 0 && part("What they missed", "Subjects that keep coming up for you, with no label that mentions them. A label in other words could still cover one.", bars(j.missed.map(([t, q, n]) => [t, [n], q]), { names: ["days"], pick: q => about({ q }) })),
    d.met.length > 0 && part("Advertisers you know", `${num(d.met_n)} of ${num(d.every)} have a name you ever searched, visited, bought from or installed. The rest found you.`, el("div", { class: "tags" }, d.met.map(([x, n]) => el("button", { type: "button", class: "chip", onclick: () => about({ q: x }) }, brand(x, 18), ` ${x} `, el("small", { text: days(n) }))))),
    Object.keys(d.labels).length > 0 && el("details", {}, el("summary", { text: "Read every label" }), lists(d.labels, "Labels they gave you", null)), lists(d.places, "Places they think you care about", null),
    total > 0 && part("Who is using your information", "These companies uploaded a list you're on, or you visited their site or app.", find, out),
    el("div", { class: "two" }, d.topics.length > 0 && part("Topics in the ads you got", "YouTube and Instagram ads whose text was clear enough.", bars(d.topics.map(([t, n]) => [t, [n]]), { pick: topic => about({ topic }) })), d.shown.length > 0 && part("Who showed you the most ads", "Instagram only keeps the recent ones.", bars(d.shown.map(([w, n]) => [w, [n]]), { pick: who => about({ who }) }))),
    d.years.length > 0 && part("Ads per year in the data", null, columns(d.years.map(r => r[0]), [["Ads", DATA, d.years.map(r => r[1])]], { h: 220, pick: i => go("records", { kind: "ad_shown", ...whole(d.years[i][0]) }) }))];
}
export { sleep, attention } from "./habits.js";
