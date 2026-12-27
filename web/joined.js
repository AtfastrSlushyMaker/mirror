// What only shows when the services are put side by side: chapters, kinds of days, what follows what, and links that travelled.
import { columns } from "./charts.js";
import { brand, mark, photos } from "./icons.js";
import { about, long, openDay } from "./life.js";
import { bars } from "./shapes.js";
import { clock, date, el, get, go, head, hot, link, note, num, part, pct, reveal, SERIES, stats, svg, table } from "./ui.js";
import { also, title } from "./watched.js";

const bare = w => { w = w.replace(" (group)", ""); const p = w.split(", "); return w.length <= 34 ? w : p.length > 2 ? `${p[0]}, ${p[1]} and others` : `${w.slice(0, 32).trim()}…`; }, list = w => w.length < 2 ? w.join("") : `${w.slice(0, -1).join(", ")} and ${w.at(-1)}`, between = kids => kids.flatMap((k, i) => i ? [i === kids.length - 1 ? " and " : ", ", k] : [k]), upper = t => t[0].toUpperCase() + t.slice(1);
const wait = s => s < 90 ? `${Math.max(1, Math.round(s))} second${Math.round(s) <= 1 ? "" : "s"}` : s < 5400 ? `${Math.round(s / 60)} minutes` : s < 129600 ? `${Math.round(s / 3600)} hours` : `${Math.round(s / 86400)} days`;

// Chapters: a strip as long as the years, then one part per chapter. What changed sits on the line between two of them.
const lasted = w => w < 17 ? `${w} weeks` : w < 104 ? `${Math.round(w / 4.35)} months` : `${(w / 52.18).toFixed(1).replace(".0", "")} years`;
const OF = { who: (x, i) => link(bare(x), () => about({ who: x })), what: x => link(x, () => about({ topic: x })), when: x => `activity ${x}`, much: x => x };
const turned = c => [true, false].map(up => { const w = c.change.filter(x => x[0] === up); return w.length > 0 && el("span", {}, up ? "More " : "Less ", between(w.map(x => OF[x[1]](x[2]))), ". "); });

export async function chapters() {
  const d = await get("chapters"), all = d.chapters ?? []; if (!all.length) return [head("Chapters", "This needs about half a year of messages, searches or videos to find where one period ends and the next begins.")];
  const parts = all.map((c, i) => el("section", { class: "part", id: "c" + i, style: { "--long": Math.sqrt(c.weeks) } },
    el("div", { class: "turn" }, i ? el("p", {}, turned(c)) : el("p", { text: "Where your data begins." }), i > 0 && el("small", { text: c.clear > 1.5 ? "A clear break" : c.clear > .5 ? "A change you can see" : "A gradual change" })),
    el("div", { class: "says" }, el("p", { class: "dates" }, link(date(c.from), () => openDay(c.from)), " to ", link(date(c.to), () => openDay(c.to)), `, ${lasted(c.weeks)}`), el("h2", {}, link(c.name, () => about({ from: c.from, to: c.to }), "plain")),
      c.who.length > 0 && el("p", {}, "Most of your messages were with ", between(c.who.slice(0, 3).map(([w, n]) => el("span", {}, link(bare(w), () => about({ who: w })), ` (${pct(n)})`))), "."),
      c.what.length > 0 && el("p", {}, "More than in your other chapters: ", between(c.what.slice(0, 3).map(t => link(t, () => about({ topic: t })))), "."),
      el("p", { class: "dim" }, [`About ${num(c.day)} things a day.`, c.night != null && ` The last thing you typed at night was usually around ${clock(c.night)}.`, c.places.length > 0 && ` Your phone was also ${list(c.places)}.`]),
      c.words.length > 0 && el("p", { class: "murmurs", "aria-label": "Words you searched more than in other chapters" }, c.words.map(([w, n]) => link(w, () => about({ q: w }))))),
    c.photo != null && el("div", { class: "shot" }, photos([c.photo[0]]), el("small", { text: c.photo[1] ? "Something you posted then" : "A picture you sent then" }))));
  const strip = el("nav", { class: "volume", "aria-label": "Jump to a chapter" }, all.map((c, i) => hot(el("button", { type: "button", style: { "flex-grow": c.weeks, "--i": i }, "aria-label": `${c.name}, ${date(c.from)} to ${date(c.to)}`, onclick: () => document.getElementById("c" + i).scrollIntoView({ behavior: "smooth", block: "start" }) }, el("span", { text: c.from.slice(0, 4) })), c.name, [[lasted(c.weeks), `${date(c.from)} to ${date(c.to)}`]])));
  return [title(d.told, "Chapters"), reveal(strip), also(d.told), el("div", { class: "parts" }, parts), note("Worked out from who you write to, what you look up and watch, and the hours you keep, week by week. Each service is only compared with itself, so one that starts or stops doesn't make a chapter. The dates are good to about a week or two.")];
}

// Kinds of days: every kind as the shape of its 24 hours, and a wall with every day in its color.
const TONE = [...SERIES.slice(0, 5), "var(--tiktok)", "var(--spotify)", "var(--rest)"], WEEK = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], MONTHS = [..."JFMAMJJASOND"];
const ORDER = [...Array(24).keys()].map(h => (h + 6) % 24);   // from six in the morning, like the days themselves

export async function kinds() {
  const d = await get("kinds"), all = d.kinds ?? []; if (!all.length) return [head("Kinds of days", d.n >= 60 ? "Your days are too alike to split into kinds. No grouping stood out from the same numbers shuffled." : "This needs at least 60 days with a few things in them.")];
  const years = Object.keys(d.days).filter(y => /\d/.test(d.days[y])), top = Math.max(...all.flatMap(k => k.hours)); let on = null, year = years.at(-1);
  const hill = k => { const v = ORDER.map(h => k.hours[h]), at = v.map((x, i) => [i / 23 * 240, 62 - x / top * 58]), line = at.map(([x, y], i) => i ? `C${(at[i - 1][0] + x) / 2} ${at[i - 1][1]} ${(at[i - 1][0] + x) / 2} ${y} ${x} ${y}` : `M${x} ${y}`).join(""); return svg("svg", { viewBox: "0 0 240 64", preserveAspectRatio: "none", "aria-hidden": "true" }, svg("path", { d: `${line}V64H0Z`, class: "fill" }), svg("path", { d: line, class: "edge" })); };
  const rows = all.map((k, i) => el("button", { type: "button", class: "sort", "aria-pressed": "false", style: { "--c": TONE[i] }, onclick: () => pick(on === i ? null : i) }, el("span", { class: "name", text: k.name }), hill(k), el("span", { class: "tick", text: `${Math.round(k.share * 100)}%` })));
  const wall = el("div", { class: "wall", role: "group" }), more = el("div", { class: "sorted", "aria-live": "polite" }), tabs = el("div", { class: "pickyear" }, years.map(y => el("button", { type: "button", class: "chip", text: y, onclick: () => { year = y; paint(); } })));
  function paint() {
    [...tabs.children].forEach(b => b.setAttribute("aria-current", b.textContent === year)); [...tabs.children].forEach(b => b.textContent === year || b.removeAttribute("aria-current")); wall.setAttribute("aria-label", `Every day of ${year}`); const s = d.days[year]; let i = 0; const out = [];
    for (let m = 0; m < 12; m++) { const n = new Date(Date.UTC(+year, m + 1, 0)).getUTCDate(); out.push(el("i", { class: "m", text: MONTHS[m] })); for (let j = 0; j < 31; j++) { if (j >= n) { out.push(el("i")); continue; } const c = s[i++], day = `${year}-${String(m + 1).padStart(2, "0")}-${String(j + 1).padStart(2, "0")}`; out.push(c === "." ? el("i", { class: "none" }) : hot(el("button", { type: "button", "aria-label": `${date(day)}, ${all[c].name}`, style: { "--c": TONE[c] }, class: on != null && on !== +c ? "off" : "", onclick: () => openDay(day) }), date(day), [[all[c].name, ""]])); } }
    wall.replaceChildren(...out);
  }
  function pick(i) {
    on = i; rows.forEach((r, j) => r.setAttribute("aria-pressed", j === i)); paint(); if (i == null) return more.replaceChildren(note("Pick a kind to see its days on the wall."));
    const k = all[i], next = d.next.filter(x => x[0] === i), most = Math.max(...k.week);
    more.replaceChildren(el("h3", { text: `${k.name}, ${num(k.n)} days` }), el("p", {}, k.more.length > 0 && `More ${list(k.more)} than usual. `, k.less.length > 0 && `Less ${list(k.less)}. `, `Usually about ${num(k.things)} things.`),
      el("p", {}, "The most typical one is ", link(long(k.typical), () => openDay(k.typical), "link"), ". The one that fits least is ", link(long(k.strange), () => openDay(k.strange), "link"), ".", k.run[2] > 2 && [" The longest row is ", num(k.run[2]), " days, from ", link(date(k.run[0]), () => about({ from: k.run[0], to: k.run[1] }), "link"), "."]),
      next.length > 0 && el("p", { class: "dim", text: next.map(([, y, p, q]) => `${y === i ? "Another one follows" : `The next day is “${all[y].name.toLowerCase()}”`} ${pct(p)} of the time, against ${pct(q)} for any day.`).join(" ") }),
      el("div", { class: "days7", style: { "--c": TONE[i] } }, k.week.map((v, w) => el("div", { title: `${pct(v)} of ${WEEK[w]}s` }, el("i", { style: { height: `${Math.max(3, v / most * 100)}%` } }), el("small", { text: WEEK[w] }), el("small", { text: pct(v) })))));
  }
  pick(null);
  return [title(d.told, "Kinds of days"), reveal(el("div", { class: "sorts" }, el("div", { class: "sort ends", "aria-hidden": "true" }, el("span"), el("div", {}, ["06:00", "12:00", "18:00", "00:00"].map(t => el("small", { text: t }))), el("span")), rows)), more, part("Every day", null, tabs, wall), also(d.told),
    part("The day that fits nowhere", null, el("p", {}, link(long(d.odd[0]), () => openDay(d.odd[0]), "link"), d.odd[1].length > 0 && ` is the furthest from every kind: ${list(d.odd[1])} than in the weeks around it.`)),
    d.years.length > 1 && part("Year by year", "The share of each year's days.", columns(d.years.map(y => y[0]), all.map((k, i) => [k.name, TONE[i], d.years.map(y => Math.floor(y[1][i] * 998) / 1000)]), { unit: "percent", h: 260, pick: i => { year = d.years[i][0]; paint(); wall.scrollIntoView({ behavior: "smooth", block: "center" }); } })),
    note("Each day is compared with the four weeks around it, and runs from 06:00 to 06:00. The number of kinds comes from the data: it is the one that stands out most from the same numbers shuffled.")];
}

// What follows what: a ring of the places you go, with a line for every move that happens more than chance.
const HUE = { Google: "var(--google)", YouTube: "var(--claude)", Messenger: "var(--messenger)", Instagram: "var(--instagram)", TikTok: "var(--tiktok)", ChatGPT: "var(--chatgpt)", Claude: "var(--fifth)", X: "var(--x)", Facebook: "var(--facebook)", Discord: "var(--discord)", Spotify: "var(--spotify)" }, hue = n => { const c = HUE[n.replace(" chats", "")] ?? "var(--rest)"; return n.endsWith(" chats") ? `color-mix(in oklab, ${c} 55%, var(--ink))` : c; };
const icon = n => brand(n.replace(" chats", ""), 22);

function ring(d) {
  const nodes = d.nodes, spot = Object.fromEntries(nodes.map((n, i) => { const t = i / nodes.length * 2 * Math.PI - Math.PI / 2; return [n.name, [50 + 39 * Math.cos(t), 50 + 41 * Math.sin(t)]]; })), real = d.links.filter(l => l.z && l.share > 1.05 * l.want), side = el("div", { class: "leads", "aria-live": "polite" }), dots = {};
  const lines = real.map(l => { const [x, y] = spot[l.a], [u, v] = spot[l.b], w = .25 + 3 * (l.share - l.want), nx = (v - y) * .12, ny = (x - u) * .12, mx = (x + u) / 2 * .6 + 20 + nx, my = (y + v) / 2 * .6 + 20 + ny; return [l, svg("path", { d: `M${x} ${y}Q${mx} ${my} ${u} ${v}`, pathLength: 100, style: { stroke: hue(l.a), "stroke-width": Math.min(2.4, w) } })]; });
  const show = name => {
    for (const [n, b] of Object.entries(dots)) { b.setAttribute("aria-pressed", n === name); b.classList.toggle("off", !!name && n !== name && !real.some(l => l.a === name && l.b === n)); } for (const [l, p] of lines) p.setAttribute("class", !name ? "" : l.a === name ? "on" : "off");
    if (!name) return side.replaceChildren(el("h3", { text: "Pick a place" }), note("Lines only show moves that happen more often than chance, and hold up on many different days. Thicker is further above chance."), el("ol", { class: "moves2" }, d.strong.slice(0, 5).map(l => el("li", {}, link(`${l.a} to ${l.b}`, () => show(l.a)), el("small", { text: `${pct(l.share)}, chance ${pct(l.want)}` })))));
    const n = nodes.find(x => x.name === name), to = d.links.filter(l => l.a === name).sort((a, b) => b.n - a.n).slice(0, 6);
    side.replaceChildren(el("h3", { text: `After ${name}` }), note(`${n.gap != null ? `When something follows within half an hour, it's usually ${wait(n.gap)} later. ` : ""}Nothing follows for half an hour ${pct(n.end)} of the time.`), el("ol", { class: "moves2" }, to.map(l => el("li", { class: l.z && l.share > l.want ? "real" : "" }, link(l.b, () => show(l.b)), el("small", { text: `${pct(l.share)}, chance ${pct(l.want)}` }), el("i", { class: "meter", style: { "--p": l.share, "--q": l.want, "--c": hue(name) } })))), el("button", { type: "button", class: "chip", text: "Show everything", onclick: () => show(null) }));
  };
  const most = Math.max(...nodes.map(n => n.n)), circle = el("div", { class: "orbit" }, svg("svg", { viewBox: "0 0 100 100", "aria-hidden": "true" }, lines.map(l => l[1])), nodes.map(n => dots[n.name] = el("button", { type: "button", "aria-pressed": "false", style: { left: spot[n.name][0] + "%", top: spot[n.name][1] + "%", "--c": hue(n.name), "--s": .55 + .45 * Math.sqrt(n.n / most) }, onclick: e => show(e.currentTarget.getAttribute("aria-pressed") === "true" ? null : n.name) }, el("i", {}, icon(n.name) ?? n.name[0]), el("span", { text: n.name }))));
  show(null); return el("div", { class: "ringed" }, reveal(circle), side);
}

export async function reflexes() {
  const d = await get("reflexes"); if (!d.n) return [head("What follows what", "This needs at least two services with a few hundred things in them.")];
  const beads = c => hot(el("li", {}, c.path.flatMap((p, i) => [i > 0 && el("i", { class: "then", "aria-hidden": "true" }), el("span", { style: { "--c": hue(p) } }, icon(p), p)]), el("small", { text: `${num(c.n)} times on ${num(c.days)} days` })), c.path.join(", "), [[`${c.lift.toFixed(1)}×`, "what the single steps would give"]]);
  const over = (t, text, s, kind) => s.years.length > 1 && s.rows.length > 0 && part(t, text, columns(s.years, s.rows.map(([n, v]) => [n, hue(n), v.map(x => Math.floor(x * 998) / 1000)]), { unit: "percent", h: 240, pick: () => go("rhythm") }));
  const gap = d.late.length > 0 && note(`${list(d.late.map(([n, day]) => `${n} (${date(day)})`))} ${d.late.length > 1 ? "only record" : "only records"} most of what you did from the date shown, so earlier years can't be compared with later ones.`);
  return [title(d.told, "What follows what"), ring(d), also(d.told),
    d.chains.length > 0 && part("Three in a row", "Different places, each within five minutes of the last. Only the ones that happen more than the single steps explain.", el("ol", { class: "beads" }, d.chains.map(beads))),
    el("div", { class: "two" }, over("First thing", "What you open after a pause of five hours or more.", d.first), over("Last thing", "What came right before a pause that long.", d.last)), gap,
    d.people.length > 0 && part("Whose messages come before a search", "How often you searched or watched something within ten minutes of a new message, next to everyone else's messages in the same months. Something else can explain it, such as the hour they usually write.", table(["Person", "After theirs", "After anyone's", "Messages counted"], d.people.map(p => [link(p.who, () => about({ who: p.who })), pct(p.share), pct(p.want), p.n]))),
    d.years.rows.length > 0 && d.years.years.length > 1 && part("Which habits stayed", "The share of times you moved on from the first to the second, by year.", table(["Move", ...d.years.years], d.years.rows.map(([x, y, v]) => [`${x} to ${y}`, ...v.map(n => n == null ? "" : pct(n))]))),
    note(`From ${num(d.n)} moves on ${num(d.days)} days. A video only records when it starts, so a long one can look like a pause.`)];
}

// Passed on: ribbons from the people who send you links to what became of them.
const FATE = [["after", "Opened or liked after", "var(--tiktok)"], ["before", "You already knew it", "var(--google)"], ["not", "No sign of it", "var(--rest)"]];

function flow(d) {
  const people = [...d.people.slice(0, 9)], left = d.people.slice(9).reduce((s, p) => ({ n: s.n + p.n, after: s.after + p.after, before: s.before + p.before, not: s.not + p.not }), { ...d.rest }); if (left.n) people.push({ who: null, ...left });
  const H = 460, gap = 8, size = v => Math.sqrt(v), sum = people.reduce((s, p) => s + size(p.n), 0), k = (H - gap * (people.length - 1)) / sum, all = Object.fromEntries(FATE.map(([f]) => [f, people.reduce((s, p) => s + size(p.n) * p[f] / p.n, 0)])), k2 = (H - 60) / sum, ends = {}, out = []; let y = 0, z = 0;
  for (const [f] of FATE) { ends[f] = { y: z, h: all[f] * k2, at: z }; z += all[f] * k2 + 30; }
  const names = people.map(p => { const h = size(p.n) * k, from = y; let at = y; y += h + gap;
    for (const [f, , c] of FATE) { const a = size(p.n) * p[f] / p.n * k, b = size(p.n) * p[f] / p.n * k2, e = ends[f]; if (!p[f]) continue; out.push(hot(svg("path", { d: `M0 ${at}C50 ${at} 50 ${e.at} 100 ${e.at}V${e.at + b}C50 ${e.at + b} 50 ${at + a} 0 ${at + a}Z`, style: { fill: c } }), p.who ? bare(p.who) : "Everyone else", [[num(p[f]), `of ${num(p.n)}: ${FATE.find(x => x[0] === f)[1].toLowerCase()}`]], p.who ? () => about({ who: p.who }) : null)); at += a; e.at += b; }
    return el(p.who ? "button" : "span", { ...(p.who ? { type: "button", onclick: () => about({ who: p.who }) } : {}), style: { top: (from + h / 2) / H * 100 + "%" } }, el("b", { text: p.who ? bare(p.who) : `${num(d.others + Math.max(0, d.people.length - 9))} others` }), el("small", { text: `${num(p.after)} of ${num(p.n)}` })); });
  return el("div", { class: "river" }, el("div", { class: "froms" }, names), reveal(el("div", { class: "ribbons" }, svg("svg", { viewBox: `0 0 100 ${H}`, preserveAspectRatio: "none", "aria-hidden": "true" }, out))), el("div", { class: "tos" }, FATE.filter(([f]) => all[f]).map(([f, t, c]) => el("span", { style: { top: (ends[f].y + ends[f].h / 2) / H * 100 + "%", "--c": c } }, el("b", { text: num(d.people.reduce((s, p) => s + p[f], d.rest[f])) }), el("small", { text: t })))));
}

const WEB = { Instagram: c => `https://www.instagram.com/p/${c}/`, YouTube: c => `https://www.youtube.com/watch?v=${c}`, TikTok: c => `https://www.tiktok.com/@/video/${c}`, Facebook: c => `https://www.facebook.com/watch/?v=${c}`, X: c => `https://x.com/i/status/${c}` };
const tale = t => el("article", { class: "tale" }, el("h3", {}, brand(t.site, 18), " ", t.text ? t.text.split("\n")[0].slice(0, 90) : t.by ? `A post by ${t.by}` : `${/^[AEIOU]/.test(t.site) ? "An" : "A"} ${t.site} ${t.site === "Instagram" ? "post" : "video"}`),
  el("ol", {}, t.steps.map((s, i) => [i > 0 && el("li", { class: "lag", text: `${wait(s.ts - t.steps[i - 1].ts)} later` }), el("li", { class: s.you ? "you" : "" }, el("span", {}, s.you ? "You sent it to " : "You got it from ", between(s.who.map(w => link(bare(w), () => about({ who: w }))))), el("small", {}, link(date(s.day), () => openDay(s.day))))])), WEB[t.site] && el("a", { class: "link soft dim", href: WEB[t.site](t.code), target: "_blank", rel: "noopener noreferrer", text: `Open on ${t.site}` }));

export async function passed() {
  const d = await get("passed"); if (!d.n && !d.twice?.n) return [head("Passed on", "This needs chats with links in them, from Messenger, Instagram, TikTok or X.")];
  const open = q => about({ q }), clean = t => t.replace(/^the /, "");
  return [title(d.told, "Passed on"), d.got > 0 && [part("Where the links you get end up", `${num(d.got)} YouTube, TikTok and Instagram links from other people, only from the time your exports can show it.${d.speed != null ? ` When you do open one, it's usually ${wait(d.speed)} later.` : ""} Instagram doesn't say which posts you saw in a chat, so there it only counts when you liked it. Wider bands are more links, drawn so that small senders stay visible.`, flow(d))], also(d.told),
    d.tales.length > 0 && part("Links with a history", "The same post or video, each time it went from one person to another.", el("div", { class: "tales" }, d.tales.map(tale))),
    (d.sent > 0 || d.relay.n > 0) && part("What you send", null, stats([[num(d.sent), "different links you sent"], d.liked > 0 && [num(d.liked), "you had liked first"], d.relay.n > 0 && [num(d.relay.n), "came from someone else first"], d.several > 0 && [num(d.several), "reached you from more than one person"]].filter(Boolean)),
      d.spread.length > 0 && [el("h3", { text: "From watching to sending" }), bars(d.spread.map(([n, k]) => [upper(n), [k]]), { names: ["links"] })]),
    d.relay.routes.length > 0 && part("Your usual routes", "From one chat to another, through you.", el("ol", { class: "hops" }, d.relay.routes.map(([x, y, n]) => el("li", {}, el("b", { class: "tick", text: num(n) }), link(bare(x), () => about({ who: x })), el("i", { class: "then", "aria-hidden": "true" }), link(bare(y), () => about({ who: y })))))),
    d.makers.length > 0 && part("Whose posts travel", null, table(["Account", "Sent to you", "Sent by you"], d.makers.map(([w, g, s]) => [link(w, () => about({ who: w })), g, s]))),
    d.twice.n > 0 && part("The same words in two places", `${num(d.twice.n)} times you typed exactly the same thing on two services on the same day.`, d.twice.ways.length > 1 && bars(d.twice.ways.map(([x, y, n]) => [`${upper(clean(x))}, then ${clean(y)}`, [n]]), { names: ["times"] }), el("ul", { class: "echoes" }, d.twice.shown.map(([day, q, v]) => el("li", {}, link(q, () => open(q)), el("small", {}, v.map(x => clean(x[0])).join(", then "), ", ", link(date(day), () => openDay(day))))))),
    d.blind > 0 && note(`${num(d.blind)} more links are shortened by TikTok or Facebook. The video can't be read from them, so they are left out.`)];
}

// At the same time: a scale with the usual amount in the middle. What you use less sits left of it, what you use more sits right.
const DURING = { calls: () => "In a call", games: () => "Playing", with: w => `In a call with ${bare(w)}`, game: w => `Playing ${w}` };
function scale(k) {
  const at = r => 50 + 50 * Math.max(-1, Math.min(1, Math.log2(r) / 3));
  return el("div", { class: "lean" }, el("div", { class: "poles", "aria-hidden": "true" }, el("span", { text: "Less than usual" }), el("span", { text: "Usual" }), el("span", { text: "More than usual" })),
    k.rows.map(([n, r, now, was]) => { const x = at(r); return hot(el("div", { class: "pull", style: { "--c": hue(n), "--a": Math.min(50, x) + "%", "--w": Math.abs(x - 50) + "%", "--o": r > 1 ? "0 50%" : "100% 50%" } }, el("b", {}, icon(n), n), el("i"), el("span", { text: r >= 1 ? `${r.toFixed(1)}\u00d7` : `${pct(1 - r)} less` })), n, [[now.toFixed(1), "five-minute stretches an hour, during it"], [was.toFixed(1), "at the same hours in other weeks"]]); }));
}

export async function meanwhile() {
  const d = await get("meanwhile"); if (!d.n) return [head("At the same time", "This needs at least twenty hours of calls or games with their length. Discord, Messenger and Instagram keep those.")];
  const view = el("div", { class: "during", "aria-live": "polite" }), chips = d.kinds.map(k => el("button", { type: "button", class: "chip", onclick: () => show(k) }, k.what === "game" && mark(k.who, "game", 16), " ", DURING[k.what](k.who)));
  const show = k => { chips.forEach((c, i) => c.toggleAttribute("aria-current", d.kinds[i] === k)); view.replaceChildren(...[note(`${num(k.hours)} hours, compared with the same weekday and hour in the four weeks before and after, when you were up but not doing this.`), k.rows.length > 0 && scale(k), k.subjects.length > 0 && el("div", { class: "asked" }, el("h3", { text: "What you looked up meanwhile" }), el("p", { class: "murmurs" }, k.subjects.map(([w, n, s]) => hot(link(w, () => about({ q: w })), w, [[num(n), "searches with it"], [pct(s), "of all your searches with it"]])))), k.who && el("button", { type: "button", class: "chip", text: `More about ${bare(k.who)}`, onclick: () => about(k.what === "game" ? { q: k.who } : { who: k.who }) })].filter(Boolean)); };
  if (d.kinds.length) show(d.kinds[0]);
  return [title(d.told, "At the same time"), d.kinds.length > 0 && part("What the other apps do", "Pick what you were doing.", el("div", { class: "pickyear" }, chips), view), also(d.told),
    d.nights.length > 0 && part("How the night goes after", "When the longest quiet stretch begins, against other evenings of the same weekday nearby. Quiet is an estimate of sleep.", stats(d.nights.map(n => [`${Math.round(Math.abs(n.shift) * 60)} min`, `${n.shift > 0 ? "later" : "earlier"} after an evening ${n.what === "games" ? "of games" : "in calls"}, over ${num(n.n)} evenings`]))),
    note("An app only counts when it recorded something, so scrolling without a trace is missing. Two things at the same time don't explain each other.")];
}
