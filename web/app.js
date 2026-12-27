// Menu and navigation. To add a page: write it, import it here and list it in a section.
import { chart, film, refresh, travel as move } from "./backdrop.js";
import { connect } from "./connect.js";
import { attention, companies, curious, relations, sleep } from "./deep.js";
import { algorithm, scrolling, wrapped } from "./fun.js";
import { graph } from "./graph.js";
import { facebook, groups } from "./groups.js";
import { home } from "./home.js";
import { mirror } from "./icons.js";
import { chapters, kinds, meanwhile, passed, reflexes } from "./joined.js";
import { day, life, subject } from "./life.js";
import { asking, taste } from "./links.js";
import { places } from "./map.js";
import { menu, stand } from "./nav.js";
import { evolution, interests, patterns, people, profile, rhythm } from "./pages.js";
import { settings } from "./settings.js";
import { sql } from "./sql.js";
import { body, explore, records } from "./tools.js";
import { travel } from "./travel.js";
import { channels, games, songs } from "./watched.js";
import { discord, chatgpt, claude, google, instagram, messenger, tiktok, x } from "./services.js";
import { $, el, head, SERIES, svg, tally, untip } from "./ui.js";
import { fitness } from "./fitness.js";
import { health } from "./health.js";
import { spotify } from "./spotify.js";
import { photosPage } from "./viewer.js";

const SECTIONS = {
  Home: { home: ["Home", home] },
  Life: { life: ["Your life", life], wrapped: ["Wrapped", wrapped], chapters: ["Chapters", chapters], evolution: ["Year by year", evolution], day: ["One day", day], photos: ["Photos", photosPage], places: ["Places", places], travel: ["Travel", travel] },
  People: { relations: ["Relationships", relations], groups: ["Groups", groups], graph: ["Graph", graph], people: ["Chats", people], taste: ["Shared taste", taste], passed: ["Passed on", passed] },
  Mind: { profile: ["Findings", profile], interests: ["Interests", interests], asking: ["Where you ask", asking], curious: ["Rabbit holes", curious], patterns: ["Patterns", patterns] },
  Habits: { rhythm: ["Rhythm", rhythm], sleep: ["Sleep", sleep], kinds: ["Kinds of days", kinds], reflexes: ["What follows what", reflexes], meanwhile: ["At the same time", meanwhile], attention: ["Attention", attention], scrolling: ["Scrolling", scrolling], fitness: ["Fitness", fitness], body: ["Body and time", body] },
  Watched: { algorithm: ["The algorithm", algorithm], channels: ["Channels", channels], games: ["Games", games], songs: ["Songs", songs], companies: ["Companies", companies] },
  Services: { google: ["Google", google], instagram: ["Instagram", instagram], messenger: ["Messenger", messenger], facebook: ["Facebook", facebook], discord: ["Discord", discord], tiktok: ["TikTok", tiktok], x: ["X", x], chatgpt: ["ChatGPT", chatgpt], claude: ["Claude", claude], health: ["Apple Health", health], spotify: ["Spotify", spotify] },
  Data: { connect: ["Connect", connect], explore: ["Explore", explore], records: ["Records", records], sql: ["SQL", sql] },
  Settings: { settings: ["Settings", settings(() => Object.fromEntries(Object.entries(VIEW).filter(([s]) => s !== "Settings")))] },   // opened from the top corner, not from the menu
};
let VIEW = SECTIONS;   // the part of the menu that has something to show for whoever's data this is
const PAGES = { ...Object.assign({}, ...Object.values(SECTIONS)), about: ["Detail", subject] }, FILM = ["life", "wrapped"], sectionOf = k => Object.keys(SECTIONS).find(s => k in SECTIONS[s]);
const TOOLS = ["home", "day", "connect", "explore", "records", "sql", "settings"], SERVICE = Object.keys(SECTIONS.Services); let ready = null; const shows = k => !ready || TOOLS.includes(k) || ready.has(k);
// The menu, its order and its colors follow the data: pages without findings wait in the finder, and the section with the most of someone's hours comes first.
function shape(f) {
  if (!f?.pages) return; ready = new Set([...f.pages, ...f.services]); const keep = (s, keys = Object.keys(SECTIONS[s])) => Object.fromEntries(keys.filter(k => SECTIONS[s][k] && shows(k)).map(k => [k, SECTIONS[s][k]]));
  VIEW = Object.fromEntries(["Home", "Life", ...f.order, "Habits", "Services", "Data", "Settings"].map(s => [s, keep(s, s === "Services" ? f.services : undefined)]).filter(([, p]) => Object.keys(p).length));
  for (const [s, c] of Object.entries(f.tint)) TINT[s] = c; chart(VIEW, TINT); menu(VIEW, LINE, TINT, Object.fromEntries(Object.entries(PAGES).filter(([k]) => k !== "about" && !shows(k))));
}
const here = await fetch("/api/services").then(r => r.json()).catch(() => ({}));
if (here.docker && !here.zone) await fetch("/api/zone", { method: "POST", body: JSON.stringify({ zone: Intl.DateTimeFormat().resolvedOptions().timeZone }) }).catch(() => 0);   // a container has no clock of its own
let turn = 0, section = "Life";
const TINT = { Home: "google", Life: "google", People: "messenger", Mind: "fifth", Habits: "instagram", Watched: "claude", Services: "tiktok", Data: "rest", Settings: "rest" };   // the color of each section, in the scene behind the pages and in links to them
$("mark").prepend(mirror());

// Rings that draw themselves like the years on the Life page. Quick pages open before it fades in.
const loading = title => el("div", { class: "loading", role: "status" }, svg("svg", { viewBox: "-110 -110 220 220", "aria-hidden": "true" }, [...Array(8).keys()].map(i => svg("circle", { r: 24 + i * 11, pathLength: 100, style: { stroke: SERIES[[0, 0, 2, 0, 1, 0, 1, 2][i]], "--i": i } }))), el("p", { text: `Loading ${title}` }));

// Where each page leads. The line says what is there, not what to feel about it.
const NEXT = { spotify: ["songs", "meanwhile", "channels"], health: ["fitness", "body", "sleep"], fitness: ["body", "sleep", "health"], meanwhile: ["discord", "games", "reflexes"], discord: ["meanwhile", "games", "groups"], home: ["life", "relations", "profile"], chapters: ["evolution", "life", "kinds"], reflexes: ["kinds", "attention", "asking"], kinds: ["reflexes", "sleep", "chapters"], passed: ["taste", "relations", "channels"], travel: ["places", "life", "groups"], groups: ["messenger", "relations", "facebook"], facebook: ["groups", "messenger", "relations"], evolution: ["interests", "wrapped", "profile"], day: ["life", "photos", "sleep"], photos: ["life", "places", "wrapped"], places: ["travel", "day", "evolution"], relations: ["taste", "graph", "people"], taste: ["relations", "algorithm", "tiktok"], games: ["channels", "interests", "curious"], channels: ["algorithm", "games", "google"], songs: ["spotify", "channels", "rhythm", "curious"], asking: ["chatgpt", "google", "curious"], graph: ["relations", "interests", "patterns"], people: ["relations", "messenger", "instagram"], profile: ["patterns", "evolution", "curious"], interests: ["curious", "evolution", "algorithm"], curious: ["interests", "google", "chatgpt"], patterns: ["rhythm", "profile", "graph"],
  rhythm: ["sleep", "attention", "day"], sleep: ["rhythm", "scrolling", "relations"], attention: ["scrolling", "sleep", "tiktok"], scrolling: ["attention", "tiktok", "algorithm"], body: ["sleep", "rhythm", "claude"], algorithm: ["companies", "instagram", "interests"], companies: ["algorithm", "x", "instagram"], google: ["asking", "curious", "attention"], instagram: ["algorithm", "relations", "messenger"], messenger: ["relations", "people", "instagram"], tiktok: ["scrolling", "attention", "relations"], x: ["companies", "interests"], chatgpt: ["asking", "claude", "curious"], claude: ["chatgpt", "body", "curious"], about: ["graph", "explore", "life"] };
const LINE = { spotify: "Month by month, and who you left behind", health: "Your weeks as one line, and how often each ring closed", fitness: "Rings, workouts and what you did on your stillest days", meanwhile: "What else you do during a call, a game or music", discord: "Evenings in voice, and what you played meanwhile", home: "Where to start", chapters: "Where one period of your life ended and the next began", reflexes: "What you open right after something else", kinds: "The few shapes your days take", passed: "Links that travelled between you and others", travel: "Where you went, and where you only looked", groups: "Who laughs, who answers, who carries", facebook: "Friends, games and logins since the start", life: "Year after year, with your photos", wrapped: "One year as a film", evolution: "What each year was about", day: "Midnight to midnight, hour by hour", photos: "Every picture and video, by month", places: "The map of where you were", relations: "Who is close, and who drifted", graph: "Who and what is tied together", people: "Every chat, sent and received", taste: "What friends send, and what you like", asking: "What moved from Google to AI", games: "What you played, and for how long", channels: "Who you left, and who is new", songs: "What you stopped to name, and what music goes with", profile: "What stands out in all of it", interests: "How topics rose and fell", curious: "First times and one-day obsessions", patterns: "What goes with what", rhythm: "The hours you keep", sleep: "Your quiet hours, estimated", attention: "How soon you skip to the next one", scrolling: "Kilometres of thumb", body: "Steps and minutes", algorithm: "Shown to you against liked by you", companies: "Who bought your attention", google: "Searches, videos and sites", instagram: "Likes, chats and follows", messenger: "Who writes first, who answers fast", tiktok: "Six months of videos", x: "Reads a lot, posts little", chatgpt: "What you ask, and when", claude: "What you ask, and for how long", explore: "Count anything by anything", records: "Read every single thing", connect: "Add a service or bring in a new export", sql: "Ask the database your own questions", settings: "Colors, background and movement" };
const onward = name => { const to = [...new Set([...NEXT[name] ?? [], ...Object.values(VIEW).flatMap(p => Object.keys(p))])].filter(k => k !== name && LINE[k] && PAGES[k] && shows(k)).slice(0, NEXT[name] ? 3 : 0); return to.length > 0 && el("nav", { class: "onward", "aria-label": "Related pages" }, to.map(k => el("a", { href: "#" + k, style: { "--c": `var(--${TINT[sectionOf(k)]})` } }, el("b", { class: "name", text: PAGES[k][0] }), el("span", { text: LINE[k] })))); };

const calm = matchMedia("(prefers-reduced-motion: reduce)"); let place = null; const spots = new Map();
history.scrollRestoration = "manual";   // going back returns to the same spot
const entry = () => window.navigation?.currentEntry?.key ?? location.href;

// The new page takes the place of the old one in one go. Nothing of the old page is drawn over it, and a click counts at every moment.
function swap(main, name, nodes) {
  const back = spots.get(place), dark = FILM.includes(name); main.className = dark ? "film" : ""; for (const e of [main, document.querySelector("header")]) dark ? e.dataset.theme = "cinema" : delete e.dataset.theme;
  film(dark); main.replaceChildren(...nodes); tally(main); scrollTo(0, back ?? 0); if (back) requestAnimationFrame(() => requestAnimationFrame(() => scrollTo(0, back)));   // graphs need a moment to take up their space
  if (!calm.matches && !document.hidden) main.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 260, easing: "ease-out" });
}

async function show() {
  const asked = location.hash.slice(1).split("?")[0], name = PAGES[asked] ? asked : here.empty ? "connect" : PAGES[localStorage.getItem("start")] ? localStorage.getItem("start") : "home", t = ++turn, main = $("main"); untip(); if (place) spots.set(place, scrollY); place = entry(); section = sectionOf(name) ?? section;
  stand(section, name, name === "about"); move(name); document.documentElement.style.setProperty("--tint", `var(--${TINT[section]})`); if (t > 1) document.documentElement.classList.remove("boot");   // the first page starts in its own color
  document.title = PAGES[name][0] + " | Mirror"; main.querySelector(".loading")?.remove(); main.classList.add("leaving"); main.append(loading(PAGES[name][0]));   // the old page is gone at once, and the loading picture only shows when the new one takes a while
  try {
    const nodes = (await PAGES[name][1]()).flat(9).filter(Boolean);
    if (t === turn) swap(main, name, [...nodes, FILM.includes(name) ? null : onward(name)].filter(Boolean));
  } catch (e) {
    if (t === turn) swap(main, name, head("This page didn't load", `Check that Mirror is still running, then reload. (${e.message})`));
  }
}
chart(SECTIONS, TINT); if (!here.empty) { const f = fetch("/api/frame").then(r => r.json()).catch(() => null), soon = await Promise.race([f, new Promise(r => setTimeout(r, 900, "late"))]); soon === "late" ? f.then(f => { shape(f); const now = location.hash.slice(1).split("?")[0], name = PAGES[now] ? now : "home"; stand(section, name, name === "about"); document.documentElement.style.setProperty("--tint", `var(--${TINT[section]})`); refresh(); move(name); }) : shape(soon); }   // the first time after an import it is still being worked out
refresh(); if (!ready) menu(SECTIONS, LINE, TINT);
let stale = false; addEventListener("imported", () => stale = true);   // new data can bring new pages, so the menu is worked out again on the way to the next one
addEventListener("hashchange", () => stale ? location.reload() : show()); addEventListener("theme", () => section !== "Settings" && show());   // canvases read the colors while they draw
show();
