// Spotify: an equaliser with one column for every month. What the music has to do with the other services is on the Songs page too.
import { columns } from "./charts.js";
import { about, openDay } from "./life.js";
import { beside } from "./people.js";
import { opening } from "./services.js";
import { bars, dial } from "./shapes.js";
import { date, el, get, go, head, link, month, num, part, pct, stats, svg, table, whole } from "./ui.js";
import { also, app, days, lives, title } from "./watched.js";

const GREEN = "var(--spotify)", artist = who => link(who, () => about({ who })), song = s => link(s, () => about({ q: s })), hours = h => h < 1 ? `${num(Math.round(h * 60))} minutes` : `${num(Math.round(h * 10) / 10)} hours`;
const land = c => { try { return new Intl.DisplayNames(["en"], { type: "region" }).of(c); } catch { return c; } }, wait = s => s < 5400 ? `${num(Math.max(1, Math.round(s / 60)))} min` : s < 172800 ? `${num(Math.round(s / 3600))} hours` : days(Math.round(s / 86400));

function equaliser(months) {
  const n = months.length, W = 900, H = 440, floor = H - 40, step = Math.min(34, W / n), left = (W - step * n) / 2, most = Math.max(...months.map(m => m[1])), row = 13, rows = 28, x = i => left + (i + .5) * step, tall = h => h ? Math.max(1, Math.round(h / most * rows)) * row : 0;
  const bar = (i, h, name) => svg("line", { class: name, x1: x(i), x2: x(i), y1: floor, y2: floor - tall(h) + 4, "stroke-width": step * .74, "stroke-dasharray": `${row - 4} 4` });
  const cols = months.map(([, h, top], i) => svg("g", { style: { "--i": i / n } }, h > 0 && [bar(i, h, "all"), top[0] && bar(i, Math.min(h, top[0][1]), "first")])), hand = svg("rect", { class: "hand", y: 0, width: step, height: floor + 6, rx: 4 });
  const years = months.map((m, i) => [i, m[0].slice(0, 4)]).filter(([, y], i, a) => !i || y !== a[i - 1][1]).filter(([i], k, a) => k + 1 === a.length || (a[k + 1][0] - i) * step > 60), art = svg("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, svg("rect", { width: W, height: H, fill: "transparent" }), hand, cols, years.map(([i, y]) => svg("text", { x: Math.min(W - 44, left + i * step), y: H - 8, text: y })));
  return opening("equaliser", art, { n, start: months.findIndex(m => m[1] === most), name: "Month", text: "One column for every month, as high as the hours of music in it. The bright part is the artist you played most that month.",
    at: e => { const b = art.getBoundingClientRect(); return Math.floor(((e.clientX - b.left) / b.width * W - left) / step); },
    show: (i, was) => { hand.setAttribute("x", x(i) - step / 2); cols[was]?.classList.remove("on"); cols[i].classList.add("on"); },
    say: i => { const [m, h, top] = months[i]; return [[el("h2", {}, link(date(m), () => go("records", { source: "spotify", ...month(m) }), "bare")), el("p", { class: "much", text: h ? `${hours(h)} of music` : "No music" }), ...top.map(([w, t]) => el("p", {}, artist(w), `, ${hours(t)}`))], `${date(m)}, ${h ? hours(h) : "no music"}${top[0] ? `, mostly ${top[0][0]}` : ""}`]; } });
}

const HOW = { video: "A video", search: "A search", asked: "You asked what was playing" }, WITH = { person: ["wrote to", w => ({ who: w })], game: ["played", w => ({ q: w })], topic: ["looked up", w => ({ topic: w })] };
// What the music has to do with everything else. Nothing is said about a link that chance explains.
export function mixed(m) {
  if (!m) return null; const { found: f, pairs: p, during: d, asleep: s, places: w } = m, on = d.filter(r => r.music > 0);
  return [f?.n > 0 && part("Seen somewhere else first", `${num(f.of)} artists arrived later and stayed for five days or more. ${num(f.n)} of them had already turned up in a video, a search or a song you asked about, in the month before your first play. ${f.n >= 1.5 * f.after ? `In the month after it that is ${num(f.after)}.` : `In the month after it that is ${num(f.after)}, so on the whole one doesn't clearly lead to the other.`}`,
      table(["Artist", "What came first", "", "First play", "After", "Days since"], f.rows.map(r => [artist(r.who), link(date(r.day), () => openDay(r.day)), el("span", { class: "dim", dir: "auto", text: `${HOW[r.how]}: ${r.text}` }), song(r.song), wait(r.wait), r.days]))),
    p.tried > 0 && part("Artists that go with someone or something", p.rows.length ? `On the same days more often than chance allows, compared within each month. ${num(p.tried)} pairs were tested. It doesn't say why.` : `None. ${num(p.tried)} pairs of an artist with a person, a game or a subject were tested, month by month, and none stands out from chance.`,
      p.rows.length > 0 && table(["Artist", "And", "Days with both", "If unrelated"], p.rows.map(r => [artist(r.who), el("span", {}, `you ${WITH[r.kind][0]} `, link(r.with.replace(/ \(group\)$/, ""), () => about(WITH[r.kind][1](r.with)))), r.both, r.want]))),
    on.length > 0 && part("Music while you play and talk", "The share of the timed hours with Spotify on. Click one to read more.", bars(on.map(r => [`${r.who ?? (r.what === "calls" ? "In a call" : "All games")}${r.artist ? `, mostly ${r.artist}` : ""}`, [r.music], r]), { names: ["with music"], unit: "percent", colours: [GREEN], pick: r => r.who ? about({ who: r.who }) : go("meanwhile") })),
    s && part("Still playing after you stopped", `On ${num(s.n)} of ${num(s.of)} nights music went on for at least ten minutes after the last thing you touched. You may have been asleep, or only listening.`, el("p", {}, "The longest: ", link(date(s.longest[0]), () => openDay(s.longest[0])), `, ${num(s.longest[1])} minutes, starting with `, song(s.longest[3]), " by ", artist(s.longest[2]), ".")),
    w.length > 1 && part("Where your music plays", "Songs on Spotify, next to videos by the same artists on YouTube.", columns(w.map(y => y[0]), [["YouTube", "var(--claude)", w.map(y => y[1])], ["Spotify", GREEN, w.map(y => y[2])]], { h: 240, pick: i => go("records", { ...whole(w[i][0]), kind: "listen" }) }))];
}

export async function spotify() {
  const d = await get("spotify"), talk = d.podcasts.length > 0 && part("Podcasts", null, table(["Show", "Episodes started", "Days", "Hours"], d.podcasts.map(([w, n, k, h]) => [artist(w), n, k, h])));
  if (!d.n) return [head("Spotify", d.podcasts.length ? "Only podcasts so far, no music." : "No Spotify export yet. The Connect page says how to get one."), talk];
  const v = d.devices, k = d.skipped, tint = ["var(--spotify)", "var(--messenger)", "var(--instagram)", "var(--fifth)", "var(--google)", "var(--rest)"];
  return [title(d.told, `${num(d.hours)} hours of music`), stats([[num(d.hours), "hours of music"], [num(d.n), "songs played", () => go("records", { kind: "listen" })], [num(d.artists), "artists"], [num(d.songs), "different songs"], d.skips > 0 && [num(d.skips), "skipped within 30 seconds", () => go("records", { kind: "song_skipped" })]].filter(Boolean)), d.months.length > 2 && equaliser(d.months), also(d.told),
    d.years.length > 1 && part("Artist of the year", "By hours. Next to it the song you played most, and how much of the music came from artists you had never played before that year.", table(["Year", "Artist", "Hours", "Song", "Plays", "New artists"], d.years.map(y => [link(String(y.year), () => go("records", { kind: "listen", ...whole(y.year) })), artist(y.who), y.hours, el("span", {}, song(y.song[0]), ` by ${y.song[1]}`), y.song[2], y === d.years[0] ? "" : pct(y.new)]))),
    el("div", { class: "two" }, part("Most played artists", null, bars(d.top.map(([w, h]) => [w, [h], w]), { names: ["hours"], colours: [GREEN], pick: who => about({ who }) })), part("Most played songs", null, bars(d.tracks.map(([s, w, n]) => [`${s}, ${w}`, [n], s]), { names: ["plays"], colours: [GREEN], pick: q => about({ q }) }))),
    d.stuck.length > 0 && part("On repeat", "The songs you played most within seven days, and what became of them.", table(["Song", "Artist", "Week from", "Plays that week", "In all", "Last played"], d.stuck.map(([s, w, a, n, all, z]) => [song(s), artist(w), link(date(a), () => openDay(a)), n, all, link(date(z), () => openDay(z))]))),
    d.faithful.length > 2 && part("Who stayed, and since when", "The artists you played on the most days, by the day they arrived.", lives(d.faithful, r => about({ who: r.name }), "days played")),
    d.left.length > 0 && part("Left behind", "Artists you played often, now silent for more than twice your longest break from them.", lives(d.left, r => about({ who: r.name }), "days played")),
    d.night.length > 0 && part("After midnight", "Played between midnight and 05:00 on more days than others you play as often.", table(["Artist", "Days after midnight", "Usual for that many days"], d.night.map(([w, n, m]) => [artist(w), n, m]))),
    k && part("What you skip", `Within 30 seconds. Over everything it is ${pct(k.all)}.`, el("div", { class: "two" }, el("div", {}, el("h3", { text: "Most often" }), bars(k.most.map(([w, x]) => [w, [x], w]), { unit: "percent", max: 1, names: ["skipped"], colours: ["var(--rest)"], pick: who => about({ who }) })), el("div", {}, el("h3", { text: "Least often" }), bars(k.least.map(([w, x]) => [w, [x], w]), { unit: "percent", max: 1, names: ["skipped"], colours: [GREEN], pick: who => about({ who }) })))),
    mixed(d.mix),
    el("div", { class: "two" }, part("When you listen", "Midnight at the top. Each ring is a day, Monday inside. Click an hour to read it.", dial(d.heat, { kind: "listen" })), d.picked != null && part("Who chose the song", "You picked it, or it came on after another one. And whether it played to the end.", bars([["You picked it", [d.picked]], ...(d.finished != null ? [["Played to the end", [d.finished]]] : [])], { unit: "percent", max: 1, names: ["of the songs"], colours: [GREEN] }))),
    v.rows.length > 1 && v.years.length > 1 && part("What it played on", "Hours a year.", columns(v.years, v.rows.map(([n, r], i) => [n, tint[i], r]), { h: 260, pick: i => go("records", { kind: "listen", ...whole(v.years[i]) }) })),
    d.lands.length > 0 && part("Music in other countries", `Most of it played in ${land(d.home)}. Spotify guesses the country from the connection, so a VPN counts as a trip.`, table(["Country", "Days", "Hours", "Mostly", "First", "Last"], d.lands.map(([c, n, h, w, a, z]) => [land(c), n, h, artist(w), link(date(a), () => openDay(a)), link(date(z), () => openDay(z))]))),
    d.marathon.length > 2 && part("Longest without a break", "Music with no pause of ten minutes or more. It may have gone on without you.", table(["Day", "Hours", "Songs", "Mostly"], d.marathon.map(([a, h, n, w]) => [link(date(a), () => openDay(a)), h, n, artist(w)]))),
    talk, beside(d.beside, "spotify", "Spotify")];
}
