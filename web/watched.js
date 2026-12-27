// Games, channels and songs. The titles are findings the server ranked for this person; the strongest one comes first.
import { columns } from "./charts.js";
import { mark } from "./icons.js";
import { openDay } from "./life.js";
import { bars } from "./shapes.js";
import { mixed } from "./spotify.js";
import { also as fit, date, el, get, go, head, hot, link, month, nice, note, num, part, reveal, stats, svg, table, whole } from "./ui.js";

const about = a => go("about", a); export const dated = t => t.replace(/\{([\d-]+)\}/g, (_, d) => date(d));
const at = d => +d.slice(0, 4) + (d.slice(5, 7) - 1) / 12;
export const title = (told, or) => head(told[0]?.[0] ?? or, told[0] ? dated(told[0][1]) : null);
const linked = text => text.split(/(\{[\d-]+\})/).filter(Boolean).map(t => /^\{\d{4}-\d\d-\d\d\}$/.test(t) ? link(date(t.slice(1, -1)), () => openDay(t.slice(1, -1))) : dated(t));   // a full date opens that day
export const also = told => told.length > 1 && fit(told.slice(1).map(([t, text]) => el("article", {}, el("h3", { text: t }), el("p", { class: "dim" }, linked(text)))));

const APPS = { google: "Google", youtube: "YouTube", chatgpt: "ChatGPT", claude: "Claude", instagram: "Instagram", facebook: "Facebook", discord: "Discord", tiktok: "TikTok", x: "X", "google ai": "Google's AI", "play store": "Play Store", maps: "Maps", messenger: "Messenger", spotify: "Spotify" };
export const app = s => APPS[s] ?? nice(s), days = n => `${num(n)} day${n === 1 ? "" : "s"}`;

// A line from the first day to the last. Every month with something in it is a mark, taller and brighter the more days it had.
export function lives(rows, pick, unit = "days", logos) {
  const from = Math.floor(Math.min(...rows.map(r => at(r.first)))), to = Math.max(...rows.map(r => at(r.last))) + 1 / 12, x = t => (t - from) / (to - from) * 100 + "%", years = [...Array(Math.ceil(to - from)).keys()].map(i => from + i), step = Math.ceil(years.length / 6);
  return el("div", { class: "lives" }, el("div", { class: "life ends", "aria-hidden": "true" }, el("span"), el("div", { class: "span" }, years.filter((_, i) => i % step === 0).map(y => el("small", { style: { left: x(y) }, text: y }))), el("span")),
    reveal(el("div", {}, rows.map((r, i) => { const marks = Object.entries(r.months), max = Math.max(1, ...marks.map(m => m[1]));
      return hot(el("button", { type: "button", class: "life", style: { "--i": Math.min(i, 14) } }, el("span", { class: "name" }, logos && mark(r.name, logos, 18), r.name), el("span", { class: "span" }, el("i", { class: "thread", style: { left: x(at(r.first)), right: `calc(100% - ${x(at(r.last) + 1 / 12)})` } }),
        (r.holds ?? []).map(([a, b]) => el("i", { class: "hold", style: { left: x(at(a) + (a.slice(8) - 1) / 372), right: `calc(100% - ${x(at(b) + b.slice(8) / 372)})` } })), marks.map(([m, n]) => el("i", { class: "beat", style: { left: x(at(m)), width: `max(3px, calc(${100 / 12 / (to - from)}% - 1px))`, "--v": Math.sqrt(n / max), "--d": (at(m) - from) / (to - from) } }))), el("span", { class: "n", text: r.n ? num(r.n) : "" })), r.name, [[date(r.first), "first"], [date(r.last), "last"], ...(r.n ? [[num(r.n), unit]] : [])], () => pick(r)); }))));
}

export async function games() {
  const d = await get("games"), open = r => r.open ? about({ q: r.name }) : openDay(r.first); if (!d.n && !d.looked.length) return [head("Games", "This needs a Discord package, a Google export with Play Games, or some searches about games.")];
  return [title(d.told, "Games you look up"), d.n > 0 && [stats([[num(d.n), "games"], [num(d.once), "opened on one day only"], d.won > 0 && [num(d.won), "achievements"], d.spent > 0 && [num(d.spent), "hours of play", () => go("records", { kind: "game" })], d.month && d.month[1] > 2 && [num(d.month[1]), `new games in ${date(d.month[0])}`, () => go("records", month(d.month[0]))]].filter(Boolean)), also(d.told),
    d.years.length > 1 && part("Game of the year", "The one that took the most hours in each year, among the sittings that were timed.", bars(d.years.map(([y, g, h, all]) => [`${y}, ${g}`, [h, all - h], [y, g]]), { names: ["hours of this game", "hours of all the others"], logos: "game", colours: ["var(--discord)", "var(--rest)"], pick: ([y, g]) => go("records", { kind: "game", who: g, from: `${y}-01-01`, to: `${y}-12-31` }) })),
    d.hours.length > 1 && part("Where the hours went", "As long as the game was seen running. Click one for everything about it.", bars(d.hours.map(([g, h]) => [g, [Math.round(h)], g]), { names: ["hours"], logos: "game", colours: ["var(--discord)"], pick: q => about({ who: q }) })),
    part("How long each one lasted", "The games you opened on the most days, by the day they arrived. The number is those days, as far as each service kept them. A line with no marks only has a first and a last day.", lives(d.rows, r => r.open ? about({ who: r.name }) : openDay(r.first), "days opened", "game")),
    d.bought.length > 0 && part("Where money went", "Things bought in a store whose name matches one of these games. Free ones count too.", table(["Game", "Bought", "First", "Last"], d.bought.map(g => [link(g.name, () => about({ q: g.name })), g.n, link(date(g.first), () => openDay(g.first)), link(date(g.last), () => openDay(g.last))])))],
    d.looked.length > 0 && part("Games on your mind", "Names found in your searches about games, on any device. The number is the days you searched for it.", lives(d.looked, open, "days searched", "game"))];
}

export async function channels() {
  const d = await get("channels"), open = r => about({ who: r.name }), app = { instagram: "Instagram", tiktok: "TikTok", x: "X", google: "YouTube" }; if (!d.n) return [head("Channels", "This needs YouTube history from a Google export.")];
  return [title(d.told, "Channels"), stats([[num(d.n), "channels watched"], d.subs > 0 && [num(d.subs), "subscribed to"], d.subs > 0 && [num(d.never), "of those never watched in this history"]].filter(Boolean)), also(d.told),
    d.left.length > 0 && part("Channels you left behind", "You watched these often, and have now been away at least twice as long as any break you took before. A channel that changed its name also lands here.", lives(d.left, open, "videos", "channel")),
    d.kept.length > 1 && part("Who made it to the next year", `Of the ${d.kept[0][1]} channels you watched most in a year, how many were still among the ${d.kept[0][1]} most watched one year later.`, columns(d.kept.map(k => `${k[0]} to ${k[0] + 1}`), [["Still there", "var(--data)", d.kept.map(k => k[2])]], { h: 220, pick: i => go("evolution", { year: d.kept[i][0] }) })),
    d.new.length > 0 && part("New this past year", "First seen in the last twelve months, on at least five days.", bars(d.new.map(r => [r.name, [r.n], r.name]), { names: ["videos"], logos: "channel", pick: who => about({ who }) })),
    d.everywhere.length > 0 && part("The same creator, on several apps", "Matched by name, so a fan account with the same name can slip in.", table(["Creator", "YouTube videos", "Instagram likes", "You follow them on"], d.everywhere.map(r => [link(r.name, () => open(r)), r.watch, r.likes, r.follow.map(s => app[s] ?? s).join(", ")]))),
    d.share.length > 1 && part("How much of it you chose", "The share of videos from channels you subscribed to. The rest came from recommendations, searches and Shorts.", columns(d.share.map(s => s[0]), [["From subscriptions", "var(--data)", d.share.map(s => s[1])]], { unit: "percent", h: 240, pick: i => go("records", { kind: "watch", ...whole(d.share[i][0]) }) })),
    note(`YouTube history here runs from ${date(d.from)} to ${date(d.to)}. Skipped videos count too.`)];
}

// A record with one groove per song, the oldest outside. Drag across it, or use the slider, and the needle moves: the disc turns until that song's mark is under it.
function disc(songs) {
  if (songs.length < 3) return null;
  const n = songs.length, R = i => 94 - i * (58 / Math.max(1, n - 1)), day = s => (Date.parse(s.day) - Date.parse(s.day.slice(0, 4) + "-01-01")) / 864e5 / 366 * 360, most = Math.max(1, ...songs.map(s => s.days)), P = [112, -84], D = Math.hypot(...P), L = 112;
  const thick = Math.min(3.4, 42 / n), rings = songs.map((s, i) => svg("g", { class: s.days ? "stuck" : s.soon ? "soon" : null }, svg("circle", { r: R(i), "stroke-width": thick / 3 }), svg("circle", { class: "mark", r: R(i), pathLength: 360, "stroke-width": thick, "stroke-dasharray": `${s.days ? 24 + 100 * s.days / most : 12} 360`, transform: `rotate(${day(s) - 90})` })));
  const plate = svg("g", { class: "plate" }, svg("circle", { class: "vinyl", r: 99 }), rings, svg("circle", { class: "label", r: 27 }), svg("circle", { class: "hole", r: 2.5 })), arm = svg("g", { class: "arm" }, svg("line", { x2: L }), svg("circle", { cx: L, r: 3 })), art = svg("svg", { viewBox: "-102 -102 226 204", "aria-hidden": "true" }, plate, svg("g", { transform: `translate(${P})` }, svg("circle", { class: "base", r: 9 }), arm));
  const said = el("div", { class: "playing", "aria-live": "polite" }), pick = el("input", { type: "range", min: 0, max: n - 1, "aria-label": "Song under the needle", oninput: () => put(+pick.value) }); let now = -1, turned = 0;
  function put(i) {
    if (i === now) return; now = i; const s = songs[i], r = R(i), b = Math.acos((D * D + L * L - r * r) / (2 * D * L)), a = Math.atan2(-P[1], -P[0]) - b, at = Math.atan2(P[1] + L * Math.sin(a), P[0] + L * Math.cos(a)) * 180 / Math.PI;
    turned += ((at + 90 - day(s) - turned) % 360 + 540) % 360 - 180; plate.style.transform = `rotate(${turned}deg)`; arm.style.transform = `rotate(${a}rad)`; rings.forEach((g, j) => g.classList.toggle("on", j === i)); pick.value = i; pick.setAttribute("aria-valuetext", `${s.song}, ${date(s.day)}`);
    said.replaceChildren(el("h2", { dir: "auto" }, link(s.song, () => about({ q: s.song }), "bare")), el("p", {}, link(s.who, () => about({ who: s.who })), ", ", link(date(s.day), () => openDay(s.day))), note(s.days ? `You came back to it on ${num(s.days)} later day${s.days > 1 ? "s" : ""}, last ${date(s.last)}.` : s.soon ? "You searched or played it right after." : "No sign of it again in your searches or YouTube."));
  }
  const near = e => { const m = plate.parentNode.getScreenCTM(), r = Math.hypot((e.clientX - m.e) / m.a, (e.clientY - m.f) / m.d); if (r < 102) put(Math.max(0, Math.min(n - 1, Math.round((94 - r) / 58 * (n - 1))))); };
  art.addEventListener("pointerdown", e => { near(e); art.setPointerCapture(e.pointerId); }); art.addEventListener("pointermove", e => { if (e.buttons || e.pressure) near(e); });
  put(Math.max(0, songs.indexOf(songs.reduce((a, b) => b.days > a.days ? b : a))));
  return el("section", { class: "disc" }, reveal(art), el("div", {}, said, pick, note("One groove for each song Google named, the oldest outside. The mark sits at its day of the year, and is longer the more days you came back to it.")));
}

export async function songs() {
  const d = await get("songs"), p = d.playlists, lists = p?.checked > 0 && part("Saved, and played again", `You came back to ${num(p.again)} of ${num(p.checked)} saved videos on a later day. Plays outside YouTube aren't in here.`, table(["Playlist", "Saved", "Played again", "Came back to most"], p.rows.map(r => [link(r.name || "No name", () => go("records", { kind: "playlist_add", q: r.name })), r.n, r.checked ? `${num(r.again)} of ${num(r.checked)}` : "", r.most ? link(`${r.most[0]}, ${days(r.most[1])}`, () => about({ q: r.most[0] })) : ""])));
  if (!d.n) return [d.mix && d.told.length ? title(d.told, "Songs") : head("Songs", d.mix ? "What the music you play has to do with the rest of your data." : "This needs songs you asked Google to name, or Spotify together with another service."), d.mix && also(d.told), mixed(d.mix), lists];
  const peak = d.hours.indexOf(Math.max(...d.hours)), hh = h => String(h).padStart(2, "0") + ":00", card = s => el("li", {}, el("h3", { dir: "auto" }, link(s.song, () => about({ q: s.song }), "link")), el("p", { class: "dim" }, link(s.who, () => about({ who: s.who })), ", ", link(date(s.day), () => openDay(s.day))), s.as && el("small", { text: s.days ? `${num(s.days)} later day${s.days > 1 ? "s" : ""}` : "Right after" }));
  return [title(d.told, "Songs"), stats([[num(d.n), "times you asked"], [num(d.known), "songs named"], [num(d.soon), "looked up within a week"], [hh(peak), "the hour you ask most", () => go("records", { kind: "song", hour: peak })]]), disc(d.every), also(d.told),
    d.stuck.length > 0 && part("Songs that stuck", `You searched or played these after finding out the name. In the week before asking, the same check finds ${num(d.luck)}, so ${d.luck < d.soon / 2 ? "few are" : "some may be"} luck.`, el("ol", { class: "setlist" }, d.stuck.map(card))),
    d.gone.length > 0 && part("Named, then left", `No sign of these again in your searches${d.heard ? ", YouTube or Spotify" : " or YouTube"}. You may have played them somewhere else.`, el("ol", { class: "setlist" }, d.gone.map(card))),
    mixed(d.mix), lists, part("When a song makes you ask", null, columns(d.hours.map((_, h) => hh(h)), [["Times asked", "var(--data)", d.hours]], { h: 220, pick: h => go("records", { kind: "song", hour: h }) }))];
}
