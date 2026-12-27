// The lighter pages: a year as a film, how far you scrolled, and what the algorithm shows you against what you like.
import { shine } from "./backdrop.js";
import { brand } from "./icons.js";
import { long, openDay } from "./life.js";
import { bars } from "./shapes.js";
import { args, date, el, get, go, head, link, note, num, part, pct, SERIES, stain, table } from "./ui.js";
import { also, days, title } from "./watched.js";

const about = a => go("about", a), one = x => x.toLocaleString("en", { maximumFractionDigits: x < 10 ? 1 : 0 });

const AI = { chatgpt: "ChatGPT", claude: "Claude", google: "Gemini", x: "Grok" };
function walked(m, slide, rank) {
  const far = m.metres >= 1000, trained = `${num(m.trained)} ${m.trained === 1 ? "workout" : "workouts"}`, kinds = m.workouts.length > 0 && rank(m.workouts, () => go("fitness"), "times");
  if (!m.days) return slide("You trained", `${num(m.trained)} times`, kinds, "var(--health)");
  return slide(far ? "You walked" : "You took", far ? `${num(Math.round(m.metres / 1000))} km` : `${num(m.steps)} steps`, el("div", {}, el("p", { class: "dim", text: [far && m.steps > 0 && `${num(m.steps)} steps.`, `Counted on ${days(m.days)}.`, m.trained > 0 && `${trained}.`].filter(Boolean).join(" ") }),
    m.best && el("button", { type: "button", class: "link", text: `Most on ${long(m.best[0])}: ${m.steps ? `${num(m.best[1])} steps` : `${one(m.best[1] / 1000)} km`}`, onclick: () => openDay(m.best[0]) }), kinds), "var(--health)");
}

export async function wrapped() {
  const d = await get("wrapped", args().year ? { year: args().year } : {}); if (!d.years.length) return [head("Wrapped", "A year needs at least 300 things in it.")];
  const slide = (say, big, more, tint) => el("section", { class: "scene slide", style: { "--tint": tint } }, el("p", { class: "says", text: say }), el("h2", { class: String(big).length > 9 ? "long" : null, text: big }), more);
  const rank = (rows, open, unit) => el("ol", { class: "rank" }, rows.map(([name, n]) => el("li", {}, el("button", { type: "button", onclick: () => open(name) }, brand(name, 34), el("span", { text: name })), el("small", { text: `${num(n)} ${n === 1 ? unit.replace(/s$/, "") : unit}` })))), more = d.before && d.total / d.before;
  const slides = [el("section", { class: "scene curtain slide", style: { "--tint": SERIES[0] } }, el("h1", { class: "year", text: d.year }), el("p", { class: "says", text: `${num(d.total)} things you did, on ${d.days} days.${more ? more > 1.1 ? ` ${one((more - 1) * 100)}% more than the year before.` : more < .9 ? ` ${one((1 - more) * 100)}% less than the year before.` : " About the same as the year before." : ""}` }),
    el("div", { class: "bar" }, d.years.map(y => el("button", { type: "button", class: "chip", "aria-current": y === d.year ? "true" : null, text: y, onclick: () => go("wrapped", { year: y }) })))),
    d.first && slide("It started with a search for", d.first[0], el("button", { type: "button", class: "link", text: long(d.first[1]), onclick: () => openDay(d.first[1]) }), SERIES[0]),
    d.held && slide("What had a hold on you", d.held[2], el("div", {}, el("p", { class: "dim", text: `It came up on ${days(d.held[1])} between ${date(d.held[4])} and ${date(d.held[5])}, far more often than usual.` }), el("button", { type: "button", class: "link", text: "See all of it", onclick: () => about({ q: d.held[3] }) })), SERIES[1]),
    d.topics.length > 0 && slide("Your mind was on", d.topics[0][0], rank(d.topics.slice(1), topic => about({ topic }), "things"), SERIES[4]),
    d.words.length > 1 && slide("The word that set this year apart", d.words[0][0], rank(d.words.slice(1), q => about({ q }), "searches"), SERIES[0]),
    d.people.length > 0 && slide("You talked most with", d.people[0][0], rank(d.people.slice(1), who => about({ who }), "messages"), SERIES[1]),
    d.new && slide("Someone new", d.new[0], el("div", {}, el("p", { class: "dim", text: `${num(d.new[1])} messages since the first one.` }), el("button", { type: "button", class: "link", text: long(d.new[2]), onclick: () => openDay(d.new[2]) })), SERIES[3]),
    d.channels.length > 0 && slide("You kept watching", d.channels[0][0], rank(d.channels.slice(1), who => about({ who }), "videos"), SERIES[3]),
    d.creators.length > 0 && slide("You liked most from", d.creators[0][0], rank(d.creators.slice(1), who => about({ who }), "likes"), SERIES[2]),
    d.games.length > 0 && slide("You played", d.games[0][0], rank(d.games.slice(1), q => about({ q }), "sessions"), SERIES[4]),
    d.artists.length > 0 && slide("You played the music of", d.artists[0][0], el("div", {}, rank(d.artists.slice(1), who => about({ who }), "songs"), d.music > 0 && el("p", { class: "dim", text: `Out of ${num(d.music)} hours of music.` })), "var(--spotify)"),
    d.songs.length > 0 && slide("On repeat", d.songs[0][0], rank(d.songs.slice(1).map(([s, , n]) => [s, n]), q => about({ q }), "plays"), "var(--spotify)"),
    d.discord && (d.discord.hours >= 2 ? slide("You spent in Discord voice", `${num(d.discord.hours)} hours`, el("div", {}, el("p", { class: "dim", text: `On ${days(d.discord.evenings)}.${d.discord.servers.length ? " You wrote most in:" : ""}` }), rank(d.discord.servers.slice(0, 4), who => about({ who }), "messages")), "var(--discord)")
      : slide("On Discord you wrote most in", d.discord.servers[0][0], rank(d.discord.servers.slice(1), who => about({ who }), "messages"), "var(--discord)")),
    d.asked && slide("You asked an AI", `${num(d.asked.n)} times`, el("div", {}, el("p", { class: "dim", text: `On ${days(d.asked.days)}, most of all in ${date(d.asked.month[0])} with ${num(d.asked.month[1])}.` }), d.asked.per.length > 1 && rank(d.asked.per.map(([s, n]) => [AI[s] ?? s, n]), n => { const s = Object.keys(AI).find(k => AI[k] === n) ?? n; go(s); }, "questions")), stain(d.asked.per[0][0])),
    d.moved && walked(d.moved, slide, rank),
    d.dive && slide("Your deepest dive", `${num(Math.max(1, d.dive.minutes))} minutes`, el("div", {}, el("p", { class: "dim", text: `${num(d.dive.n)} things about ${d.dive.name}, without a break of half an hour.` }), el("button", { type: "button", class: "link", text: long(d.dive.day), onclick: () => openDay(d.dive.day) })), SERIES[0]),
    d.metres > 100 && slide("Your thumb travelled", d.metres >= 1000 ? `${one(d.metres / 1000)} km` : `${num(d.metres)} m`, el("p", { class: "dim", text: `${num(d.feed)} videos and reels, one screen each. That's ${one(d.metres / 330)} Eiffel Towers.` }), SERIES[2]),
    slide("Your busiest day", num(d.busiest[1]), el("button", { type: "button", class: "link", text: long(d.busiest[0]), onclick: () => openDay(d.busiest[0]) }), SERIES[0]),
    d.late && slide("Your latest night ended at", d.late[1], el("button", { type: "button", class: "link", text: long(d.late[0]), onclick: () => openDay(d.late[0]) }), SERIES[4]),
    slide("You showed up", `${d.streak} days`, el("p", { class: "dim", text: "in a row, your longest run without a day off." }), SERIES[1])].filter(Boolean);
  // One light for the whole film: it stays put, and drifts and changes color when the next slide reaches the middle of the screen.
  const watch = new IntersectionObserver(seen => { for (const { target, isIntersecting } of seen) { target.classList.toggle("on", isIntersecting); if (isIntersecting && target.isConnected) shine(target.style.getPropertyValue("--tint"), [0, -.28, .28][slides.indexOf(target) % 3]); } }, { rootMargin: "-49% 0px -49% 0px" });
  for (const x of slides) watch.observe(x);
  return slides;
}

const VERDICT = { more: "You like it more than most of what you're shown", less: "Shown more than you like it", same: "About average", few: "Too few to tell" };
export async function algorithm() {
  const d = await get("algorithm"), top = (rows, unit) => bars(rows.slice(0, 12).map(([w, n, a, b]) => [a === b ? `${w}, ${a}` : `${w}, ${a} to ${b}`, [n], w]), { names: [unit], pick: who => about({ who }) });
  const mine = d.topics.filter(t => t.verdict === "more"), push = d.topics.filter(t => t.verdict !== "few" && t.rate < d.rate).sort((a, b) => b.shown - a.shown);
  if (!d.shown && !d.creators.length && !d.channels.length) return [head("The algorithm", "This needs an Instagram, TikTok or YouTube export.")];
  return [title(d.told, "What you pick yourself"), also(d.told),
    d.apps.length > 1 && part("Which feed earns your likes", "The share of videos on your screen that you liked. Only the time in which a service kept both the views and the likes is counted, and a video you skipped counts as seen.", bars(d.apps.map(x => [`${x.name}, ${num(x.liked)} of ${num(x.n)}`, [x.rate], x.name]), { unit: "percent", names: ["liked"], pick: n => go(n === "TikTok" ? "tiktok" : n === "YouTube" ? "channels" : "instagram") })),
    d.shown > 0 && part("Every reel it showed you", `From ${long(d.from)} to ${long(d.to)}. The bright ones are the ones you liked.`, el("div", { class: "reels", role: "img", "aria-label": `${d.shown} reels, ${d.liked} liked` }, [...d.stream].map(x => el("i", { class: x === "1" ? "yes" : null })))),
    d.shown > 0 && el("div", { class: "two" }, part("It got you right on", "You liked these clearly more often than the rest.", mine.length ? bars(mine.map(t => [t.topic, [t.rate]]), { unit: "percent", colours: ["var(--data)"], pick: topic => about({ topic }) }) : note("Nothing stands out yet.")),
      part("It keeps trying", "Shown a lot, liked less than average.", bars(push.slice(0, 6).map(t => [t.topic, [t.shown]]), { names: ["reels shown"], colours: ["var(--rest)"], pick: topic => about({ topic }) }))),
    el("div", { class: "two" }, d.creators.length > 0 && part("Accounts you like most", null, top(d.creators, "likes")), d.channels.length > 0 && part("Channels you watch most", null, top(d.channels, "videos"))),
    d.shown > 0 && el("details", {}, el("summary", { text: "Show every topic as a table" }), table(["Topic", "Shown", "Liked", "Liked share", ""], d.topics.map(t => [link(t.topic, () => about({ topic: t.topic })), t.shown, t.liked, pct(t.rate), VERDICT[t.verdict]])))];
}
export { scrolling } from "./habits.js";
