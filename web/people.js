// What two people have in common over the years, and one service next to the others. Used by Relationships and by every service page.
import { columns } from "./charts.js";
import { openDay } from "./life.js";
import { bars } from "./shapes.js";
import { date, el, get, go, hot, key, link, month, note, num, part, pct, reveal, SERIES, stain, stats, table } from "./ui.js";

const about = who => go("about", { who }), day = d => link(date(d), () => openDay(d)), person = (w, text = w) => link(text, () => about(w)), some = (n, one) => `${num(n)} ${one}${n === 1 ? "" : "s"}`;
const sum = v => v.reduce((a, b) => a + b, 0);
export const wait = s => s < 90 ? `${Math.round(s)} s` : s < 5400 ? `${Math.round(s / 60)} min` : s < 172800 ? `${Math.round(s / 3600)} h` : `${Math.round(s / 86400)} days`;
const brief = w => { const s = w.replace(/ \(group\)$/, ""); return s.length > 36 ? s.slice(0, 35).trimEnd() + "…" : s; };   // a group can be named after half a grammar book
export const chat = (w, n) => el("button", { type: "button", class: "chip chat", title: w, onclick: () => about(w) }, el("bdi", { text: brief(w) }), " ", el("small", { text: num(n) }));
export const chips = (list, open, label = x => x[0]) => el("div", { class: "tags" }, list.map(x => el("button", { type: "button", class: "chip", dir: "auto", text: label(x), onclick: () => open(x) })));

// Whoever had the most days with you, one block per stretch. Width is time. The six people who held it longest get a colour.
function reigns(eras) {
  const held = {}; for (const r of eras) held[r.who] = (held[r.who] ?? 0) + r.months;
  const top = Object.keys(held).sort((a, b) => held[b] - held[a]).slice(0, 5), paint = w => SERIES[top.indexOf(w)] ?? "var(--rest)", at = m => +m.slice(0, 4) * 12 + +m.slice(5) - 1, from = at(eras[0].from), all = at(eras.at(-1).to) + 1 - from;
  const years = []; for (let y = Math.ceil(from / 12); y * 12 < from + all; y++) years.push(y); const step = Math.ceil(years.length / 6);
  return el("div", { class: "reigns" }, key([...top.map(w => [w, paint(w)]), ...(Object.keys(held).length > 5 ? [["Others", "var(--rest)"]] : [])]),
    reveal(el("div", { class: "reign" }, eras.map((r, i) => hot(el("button", { type: "button", "aria-label": `${r.who}, ${date(r.from)} to ${date(r.to)}`, style: { left: (at(r.from) - from) / all * 100 + "%", width: r.months / all * 100 + "%", "--c": paint(r.who), "--i": i } }), r.who, [[`${date(r.from)} to ${date(r.to)}`, ""], [some(r.days, "day"), "with messages from both"]], () => about(r.who))))),
    el("div", { class: "ends", "aria-hidden": "true" }, years.filter((_, i) => i % step === 0).map(y => el("small", { style: { left: (y * 12 - from) / all * 100 + "%" }, text: y }))));
}

// Two dots per person on one scale of time, from seconds to days. A long line between them means one side waits much longer.
function paces(rows) {
  const v = rows.flatMap(r => [r[1], r[2]]).map(x => Math.log(Math.max(1, x))), lo = Math.min(...v), all = Math.max(...v) - lo || 1, x = s => (Math.log(Math.max(1, s)) - lo) / all;
  return el("div", {}, key([["You take", SERIES[1]], ["They take", SERIES[2]]]), reveal(el("div", { class: "paces" }, rows.map(([w, me, them], i) => { const a = x(me), b = x(them);
    return hot(el("button", { type: "button", style: { "--i": Math.min(i, 14) } }, el("span", { class: "name", text: w }), el("span", { class: "wire" }, el("i", { class: "apart", style: { left: Math.min(a, b) * 100 + "%", width: Math.abs(a - b) * 100 + "%" } }), el("i", { class: "bead", style: { left: a * 100 + "%", "--c": SERIES[1] } }), el("i", { class: "bead", style: { left: b * 100 + "%", "--c": SERIES[2] } })), el("span", { class: "both", text: `${wait(me)}, ${wait(them)}` })), w, [[wait(me), "you take", SERIES[1]], [wait(them), "they take", SERIES[2]]], () => about(w)); }))));
}

export function together(d) {
  const b = d.began;
  return [d.eras?.length > 1 && part("Who was closest, and when", "The person with the most days on which you both wrote, over three months at a time. Private chats only.", reigns(d.eras)),
    d.pace?.length > 1 && part("Who waits for whom", "The middle wait for an answer. Messages that never got one count too, for as long as they waited.", paces(d.pace.slice(0, 14))),
    (d.quiet?.length > 0 || d.back?.length > 0) && el("div", { class: "two folks" }, d.quiet?.length > 0 && part("Quieter than ever", "Days since the last private message, for chats now silent for longer than any break you two had before.", bars(d.quiet.map(([w, n, old]) => [w, [old, n - old], w]), { names: ["Longest break before", "Past that"], colours: ["var(--rest)", SERIES[1]], pick: about })),
      d.back?.length > 0 && part("Found each other again", "At least two months of nothing, then you were back.", table(["Person", "Days apart", "Back on", "Days talked since"], d.back.map(([w, n, , to, k]) => [person(w), n, day(to), k])))),
    d.react?.length > 1 && part("Reactions, both ways", "For every 100 messages, from when both directions are in your data.", twin(d.react.map(([w, you, they]) => [w, [you, they], w]), { names: ["You react to them", "They react to you"], colours: [SERIES[1], SERIES[2]], pick: about })),
    b?.slow.length > 0 && part("Friends first, words much later", `Of ${num(b.n)} Facebook friends you have a private chat with, ${num(b.same)} got a message on the day you became friends and ${num(b.before)} before it.`, table(["Friend", "Friends since", "First message", "Days in between"], b.slow.map(([w, x, y, n]) => [person(w), day(x), day(y), n]))),
    d.same?.length > 0 && part("Likely the same person", "The names have the same letters once dots, accents and order are gone. It's a guess, so their numbers stay apart.", el("details", {}, el("summary", { text: `Show ${some(d.same.length, "match").replace("matchs", "matches")}` }), table(["In your chats", "Also seen as", "On"], d.same.map(s => [person(s.who), person(s.as), s.on.map(x => x[0].toUpperCase() + x.slice(1)).join(", ")]))))];
}

// Pick a person and see that one friendship: its firsts, its months and its own words.
export function friendship(names) {
  if (!names?.length) return null;
  const out = el("div", { class: "bond", "aria-live": "polite" }), pick = el("select", { "aria-label": "Person", onchange: () => show(pick.value) }, names.map(n => el("option", { value: n, text: n }))); let asked = 0;
  async function show(who) {
    const mine = ++asked; out.setAttribute("aria-busy", "true"); let d;
    try { d = await get("relations", { who }); } catch { if (mine === asked) { out.removeAttribute("aria-busy"); out.replaceChildren(note("This one could not be loaded. Pick it again to retry.")); } return; }
    if (mine !== asked) return; out.removeAttribute("aria-busy");
    if (!d.n) return out.replaceChildren(note("No private messages with them."));
    const months = Object.keys(d.months).sort(), span = []; if (months.length) for (let [y, m] = months[0].split("-").map(Number); ;) { const k = `${y}-${String(m).padStart(2, "0")}`; span.push(k); if (k >= months.at(-1)) break; if (++m > 12) { m = 1; y++; } }
    const facts = [d.me != null && `You answer in ${wait(d.me)}.`, d.them != null && `They answer in ${wait(d.them)}.`, d.night > 1.3 * d.usual_night && d.night > .05 && `${pct(d.night)} of it is after midnight, against ${pct(d.usual_night)} in your other chats.`, sum(d.calls) > 0 && `${some(d.calls[0], "call")}, ${num(d.calls[1])} more that you missed and ${num(d.calls[2])} that they missed.`, d.react && `For every 100 messages, you react to ${d.react[0]} of theirs and they react to ${d.react[1]} of yours.`, d.as.length > 0 && `Likely also ${d.as.join(" and ")}.`].filter(Boolean);
    out.replaceChildren(...[stats([[num(d.both), "days you both wrote", () => about(who)], [num(d.n), "messages", () => go("records", { who })], [pct(d.sent), "written by you"], d.gap && d.gap[0] > 1 && [num(d.gap[0]), "days, your longest break", () => openDay(d.gap[1])]].filter(Boolean)),
      facts.length > 0 && el("p", { text: facts.join(" ") }),
      span.length > 1 && columns(span, [["Days you both wrote", SERIES[1], span.map(m => d.months[m] ?? 0)]], { h: 200, pick: i => go("records", { who, ...month(span[i]) }) }),
      el("div", { class: "two" }, el("div", {}, el("h3", { text: "Your firsts" }), el("ol", { class: "firsts2" }, d.firsts.map(([x, t, n]) => el("li", {}, day(x), el("span", { text: n ? `${t}, and ${num(n - 1)} more since` : t }))))),
        el("div", {}, d.words.length > 0 && [el("h3", { text: "Words of this chat" }), note("Used far more here than in your other chats, by either of you."), chips(d.words, ([q]) => go("records", { who, q }))],
          d.rooms.length > 0 && [el("h3", { text: "Groups you share" }), chips(d.rooms, r => about(r[1]), r => brief(r[0]))],
          d.nick.length > 0 && [el("h3", { text: "Their latest nicknames" }), chips(d.nick, r => openDay(r[0]), r => r[1])]))].filter(Boolean));
  }
  show(names[0]); return part("One friendship", "Pick someone. Private messages, calls, friend dates and shared groups, put together.", pick, out);
}

// Two rates per row, one under the other on the same scale. They are shares of different things, so they are never added up.
export function twin(rows, { names, colours = SERIES, unit = "number", pick }) {
  const f = unit === "percent" ? pct : num, max = Math.max(...rows.flatMap(r => r[1]), 1e-9);
  return el("div", {}, key(names.map((n, i) => [n, colours[i]])), reveal(el("div", { class: "bars twin" }, rows.map(([name, v, to], i) => hot(el("button", { type: "button" }, el("span", { class: "name", dir: "auto", text: name }), el("span", { class: "pair" }, v.map((x, k) => [el("span", { class: "track" }, x > 0 && el("i", { style: { width: x / max * 100 + "%", "--i": Math.min(i, 14), "--c": colours[k] } })), el("span", { class: "n", text: f(x) })]))), name, v.map((x, k) => [f(x), names[k], colours[k]]), () => pick(to ?? name))))));
}

// The last part of every service page: this service among the others.
export function beside(b, source, title) {
  if (!b) return null; const { share, with: near, stopped } = b;
  return (share.length > 0 || near.length > 0 || stopped.length > 0) && part(`${title} among everything else`, "Only things you did yourself count here, not what you were shown or sent.", el("div", { class: share.length > 0 && near.length + stopped.length > 0 ? "two" : null },
    share.length > 0 && el("div", {}, el("h3", { text: "Share of your days" }), columns(share.map(s => s[0]), [["Days you used it", stain(source), share.map(s => s[1])]], { unit: "percent", h: 220, pick: i => go("records", { source, from: `${share[i][0]}-01-01`, to: `${share[i][0]}-12-31` }) })),
    (near.length > 0 || stopped.length > 0) && el("div", {}, near.length > 0 && [el("h3", { text: "Same days" }), table(["With", "Days with both", "If unrelated"], near.map(([s, name, n, m]) => [link(name, () => go(s)), n, m]))],
      stopped.length > 0 && [el("h3", { text: "What you stopped doing" }), table(["What", "Last time", "Days you did it"], stopped.map(([k, doing, last, , , n]) => [link(doing[0].toUpperCase() + doing.slice(1), () => go("records", { source, kind: k })), day(last), n]))])));
}
