// One page per service: what only that service can tell.
import { columns } from "./charts.js";
import { long, openDay } from "./life.js";
import { beside, chips, twin } from "./people.js";
import { bars, dial, split } from "./shapes.js";
import { date, el, get, go, head, link, month, note, num, part, pct, reveal, stain, stats, svg, table, tip, untip, whole } from "./ui.js";
import { also, title as say } from "./watched.js";

const one = x => x.toLocaleString("en", { maximumFractionDigits: x < 10 ? 1 : 0 }), about = a => go("about", a), quotes = rows => el("div", { class: "quotes" }, rows), read = a => () => go("records", a), when = day => link(date(day), () => openDay(day));

export async function tiktok() {
  const d = await get("tiktok"); if (!d.n) return [head("TikTok", "No TikTok export yet. The Connect page says how to get one.")];
  const best = [...d.people].sort((a, b) => b.streak[0] - a.streak[0])[0], open = who => about({ who }), dm = d.people.filter(p => p.videos_sent + p.videos_got > 0);
  return [say(d.told, `${num(d.n)} TikToks in ${num(d.every)} days`),
    stats([[num(d.n), `videos, ${date(d.from)} to ${date(d.to)}`, read({ source: "tiktok", kind: "tiktok_watch" })], [num(Math.round(d.hours)), "hours, estimated"], [num(Math.round(d.usual)), "videos on a usual day"], [`${one(d.stay)} s`, "typical time on a video"], [pct(d.skipped), "skipped within 3 seconds"], [pct(d.night), "between midnight and 05:00", read({ source: "tiktok", night: 1 })]]), d.reel && reel(d.reel), also(d.told.slice(0, 5)),
    part("Every month", "Videos watched. The first month is not complete.", columns(d.months.map(m => m[0]), [["Videos", "var(--tiktok)", d.months.map(m => m[1])]], { pick: i => go("records", { source: "tiktok", from: `${d.months[i][0]}-01`, to: `${d.months[i][0]}-31` }) })),
    el("div", { class: "two" }, part("Your week on TikTok", "Midnight at the top. Each ring is a day, Monday inside. Click an hour to read it.", dial(d.heat, { source: "tiktok" })),
      el("div", {}, part("Longest sessions", `${num(d.sittings)} sessions in all. One ends after five minutes with nothing new.`, bars(d.longest.map(([day, at, m, n]) => [`${date(day)} at ${at}, ${num(n)} videos`, [m], day]), { names: ["minutes"], pick: openDay })),
        part("Your biggest day", null, el("button", { type: "button", class: "link", text: `${long(d.busiest[0])}: ${num(d.busiest[1])} videos`, onclick: () => openDay(d.busiest[0]) })))),
    d.opens.length > 0 && part(`You open it ${num(Math.round(d.open_usual))} times on a usual day`, "Average per day with at least one visit. This list goes further back than the videos.", columns(d.opens.map(o => o[0]), [["Times a day", "var(--tiktok)", d.opens.map(o => Math.round(o[1] / o[2] * 10) / 10)]], { h: 240 })),
    part("How fresh the videos are", `How long after posting each one reached you.${d.oldest ? ` The oldest was posted on ${date(d.oldest[0])}.` : ""}`, split(d.age)),
    d.again.length > 0 && part("Videos you kept coming back to", "TikTok gives no titles, only links. A video that loops or reopens can count more than once.", table(["Video", "Times", "Posted"], d.again.map(([u, n, day]) => [/^https:\/\/www\.tiktok/.test(u) ? el("a", { class: "link soft", href: u, target: "_blank", rel: "noopener noreferrer", text: u }) : u, n, day && date(day)]))),
    part("Likes", `You liked ${pct(d.liked)} of the different videos you saw since the first like in the export, ${num(d.likes)} likes in all.`),
    d.people.length > 0 && el("div", { class: "two" }, part("Videos sent back and forth", best?.streak[0] > 2 ? `Longest run with ${best.who}: ${best.streak[0]} days in a row with messages from both of you, ending ${date(best.streak[1])}.` : null, bars(dm.map(p => [p.who, [p.videos_sent, p.videos_got], p.who]), { names: ["You sent", "They sent"], colours: ["var(--tiktok)", "var(--rest)"], pick: open })),
      part("All messages", "Videos, photos and text.", bars(d.people.map(p => [p.who, [p.sent, p.got], p.who]), { names: ["You sent", "They sent"], colours: ["var(--tiktok)", "var(--rest)"], pick: open }))),
    d.searches[0] > 0 && el("div", { class: "two" }, part(`${num(d.searches[0])} searches`, `${num(d.searches[1])} of them different.`, bars(d.topics.map(([t, n]) => [t, [n]]), { names: ["searches"], pick: topic => about({ topic }) })),
      d.back.length > 0 && part("Searched on more than one day", null, bars(d.back.map(([q, n]) => [q, [n]]), { names: ["days"], pick: q => go("records", { source: "tiktok", kind: "search", q }) }))),
    d.lives.length > 0 && part(`${num(d.lives.reduce((s, l) => s + l[1], 0))} lives watched`, d.said.length > 0 && d.said[0][1] > 2 ? `What you typed most in them: “${d.said[0][0]}”, ${num(d.said[0][1])} times.` : null, columns(d.lives.map(l => l[0]), [["Lives", "var(--tiktok)", d.lives.map(l => l[1])]], { h: 220, pick: i => go("records", { source: "tiktok", kind: "live_watch", ...month(d.lives[i][0]) }) })),
    beside(d.beside, "tiktok", "TikTok")];
}

const none = name => [head(name, `No ${name} export yet. The Connect page says how to get one.`)];

async function assistant(source, title, extra = () => null) {
  const d = await get(source); if (!d.n) return none(title); const paint = `var(--${source})`;
  const name = s => ({ google: "Gemini", x: "Grok", chatgpt: "ChatGPT", claude: "Claude" })[s] ?? s;
  return [say(d.told, `${num(d.n)} messages to ${title}`),
    stats([[num(d.n), `messages in ${num(d.chats)} chats, ${date(d.from)} to ${date(d.to)}`, read({ source, kind: "ai_prompt" })], [num(d.days), "days you used it"], [num(Math.round(d.n / d.days)), "messages on a day you use it"], [num(Math.round(d.length)), "characters in a typical message"], [pct(d.night), "between midnight and 05:00", read({ source, night: 1 })], d.voice > 0 && [num(d.voice), "voice chats"]].filter(Boolean)), written(d, title), d.hours && asking(d.hours), also(d.told.slice(0, 5)),
    d.lean.length > 0 && part(`What ${title} gets that the others don't`, "Share of your messages to it, next to your searches and other assistants in the same years. Only gaps too big for luck.", twin(d.lean.map(([t, , a, b]) => [t, [a, b], t]), { names: [title, "Everywhere else"], colours: [paint, "var(--rest)"], unit: "percent", pick: topic => about({ topic }) })),
    part("Every month", "Messages you sent.", columns(d.months.map(m => m[0]), [["Messages", paint, d.months.map(m => m[1])]], { pick: i => go("records", { source, from: `${d.months[i][0]}-01`, to: `${d.months[i][0]}-31` }) })),
    el("div", { class: "two" }, part(`Your week on ${title}`, "Midnight at the top. Each ring is a day, Monday inside. Click an hour to read it.", dial(d.heat, { source, kind: "ai_prompt" })),
      el("div", {}, part("Busiest days", null, bars(d.busiest.map(([day, n]) => [date(day), [n], day]), { names: ["messages"], pick: openDay })))),
    extra(d),
    d.assistants.length > 1 && part("Which assistant you ask", "Messages each year, from the exports in the folder.", columns(d.years, d.assistants.map(([s, n]) => [name(s), stain(s), n]))),
    el("div", { class: "two" }, part("What you ask about", "A message can count for more than one topic, and many fit none.", bars(d.topics.map(([t, n]) => [t, [n]]), { names: ["messages"], pick: topic => about({ topic }) })),
      part("Longest chats", null, bars(d.longest.map(([who, n]) => [who, [n]]), { names: ["messages"], pick: who => about({ who }) }))),
    d.models.length > 0 && part("Models that answered you", "In the order you first got them.", table(["Model", "Replies", "First in the export"], d.models.map(([m, n, since]) => [m, n, when(since)]))),
    part("The first things you asked", null, quotes(d.first.map(([day, , text]) => el("blockquote", {}, el("p", { text: text.slice(0, 300) }), el("small", { class: "dim" }, when(day)))))),
    d.groups > 0 && note(`${num(d.groups)} group chat${d.groups === 1 ? " is" : "s are"} left out, because the export doesn't say who wrote what.`), beside(d.beside, source, title)];
}

export const chatgpt = () => assistant("chatgpt", "ChatGPT");
export const claude = () => assistant("claude", "Claude", ({ time: t }) => t && el("div", { class: "two" }, part(`${num(Math.round(t.hours))} hours in the app`, `On ${num(t.days)} days since ${date(t.from)}, when Claude started counting.`, columns(t.months.map(m => m[0]), [["Hours", "var(--claude)", t.months.map(m => m[1])]], { h: 240, pick: i => go("records", { source: "claude", ...month(t.months[i][0]) }) })),
  part("Longest days", null, bars(t.top.map(([day, m]) => [date(day), [Math.round(m)], day]), { names: ["minutes"], pick: openDay }))));

const wait = m => m == null ? "" : m < 1.5 ? `${Math.round(m * 60)} s` : m < 90 ? `${Math.round(m)} min` : `${one(m / 60)} h`, SIDES = c => ({ names: ["You", "Them"], colours: [c, "var(--rest)"], pick: who => about({ who }) });
function chatting(d, source, title) {   // the part every chat service shares
  const paint = `var(--${source})`, run = [...d.pairs].sort((a, b) => b.streak[0] - a.streak[0])[0];
  return [part("Messages by month", null, columns(d.months.map(m => m[0]), [["You sent", paint, d.months.map(m => m[1])], ["You received", "var(--rest)", d.months.map(m => m[2])]], { pick: i => go("records", { source, from: `${d.months[i][0]}-01`, to: `${d.months[i][0]}-31` }) })),
    el("div", { class: "two" }, part("When you write", "Midnight at the top. Each ring is a day, Monday inside. Click an hour to read it.", dial(d.heat, { source, kind: "dm_sent" })),
      el("div", {}, part("Biggest chats", null, bars(d.people.slice(0, 8).map(p => [p.who, [p.sent, p.got], p.who]), SIDES(paint))), part("Busiest days", null, bars(d.busiest.slice(0, 4).map(([day, n]) => [date(day), [n], day]), { names: ["messages"], pick: openDay })))),
    d.pairs.length > 0 && el("div", { class: "two" }, part("Who writes first", "The first message after six quiet hours.", bars(d.pairs.map(p => [p.who, p.opened, p.who]), SIDES(paint))),
      part("Time to answer", `The middle answer, within one conversation.${run?.streak[0] > 2 ? ` Your longest run is with ${run.who}: ${run.streak[0]} days in a row with messages from both, ending ${date(run.streak[1])}.` : ""}`, table(["Chat", "You take", "They take"], d.pairs.map(p => [link(p.who, () => about({ who: p.who })), wait(p.you), wait(p.they)])))),
    d.faces.length > 0 && part("How you react", "Reactions you left on messages.", bars(d.faces.map(([f, n]) => [f, [n]]), { names: ["reactions"], colours: [paint], pick: q => go("records", { source, kind: "reaction", q }) }))];
}

export async function messenger() {
  const d = await get("messenger"); if (!d.n) return none("Messenger");
  return [say(d.told, `${num(d.n)} messages in ${num(d.chats)} chats`),
    stats([[num(d.sent), "you sent", read({ source: "messenger", kind: "dm_sent" })], [num(d.got), "you received", read({ source: "messenger", kind: "dm_received" })], [num(d.days), "days with messages"], [num(d.media), "photos, videos and voice notes", read({ source: "messenger", q: "[media]" })], [num(Math.round(d.length)), "characters in a typical message"], d.notes > 0 && [num(d.notes), "notes to yourself", () => about({ who: "Notes to self" })]].filter(Boolean)), d.stream && stream(d.stream, "messenger"), also(d.told.slice(0, 5)), chatting(d, "messenger", "Messenger"),
    d.calls.length > 0 && part("Calls", "Outside of groups. Missed means nobody picked up.", table(["Person", "Calls", "Minutes", "You missed", "They missed"], d.calls.map(([w, ...n]) => [link(w, () => about({ who: w })), ...n]))),
    d.call_years.length > 1 && part("Calls each year", null, columns(d.call_years.map(y => y[0]), [["Answered", "var(--messenger)", d.call_years.map(y => y[1])], ["You missed", "var(--instagram)", d.call_years.map(y => y[2])], ["They missed", "var(--rest)", d.call_years.map(y => y[3])]], { h: 240, pick: i => go("records", { source: "messenger", kind: "call", ...whole(d.call_years[i][0]) }) })),
    d.unsent.length > 0 && part("Taken back", `${num(d.taken_back)} messages were unsent. The export doesn't say by whom.`, bars(d.unsent.map(([w, n]) => [w, [n], w]), { names: ["messages"], colours: ["var(--messenger)"], pick: who => about({ who }) })),
    beside(d.beside, "messenger", "Messenger")];
}

export async function instagram() {
  const d = await get("instagram"); if (!d.n) return none("Instagram"); const c = d.count, open = who => about({ who });
  return [say(d.told, `${num(c.post_like)} likes, ${num(c.comment)} comments`),
    stats([[num(d.following), `accounts you follow, ${num(d.mutual)} follow you back`, read({ source: "instagram", kind: "follow" })], [num(c.post_like), "likes", read({ source: "instagram", kind: "post_like" })], [num(c.comment), "comments", read({ source: "instagram", kind: "comment" })], [num(c.story_like), "story likes", read({ source: "instagram", kind: "story_like" })], [num(c.post_saved), "posts saved", read({ source: "instagram", kind: "post_saved" })], [num(c.story_post), "stories you still have up or archived"], [num(d.streak[0]), `days in a row with a like${d.streak[1] ? `, to ${date(d.streak[1])}` : ""}`]]), lens(d), also(d.told.slice(0, 5)),
    d.likes.length > 0 && part("Likes by month", null, columns(d.likes.map(l => l[0]), [["Likes", "var(--instagram)", d.likes.map(l => l[1])]], { pick: i => go("records", { source: "instagram", kind: "post_like", from: `${d.likes[i][0]}-01`, to: `${d.likes[i][0]}-31` }) })),
    el("div", { class: "two" }, part("Accounts you like most", null, bars(d.creators.map(([w, n]) => [w, [n], w]), { names: ["likes"], pick: open })), part("Whose stories you like", null, bars(d.stories.map(([w, n]) => [w, [n], w]), { names: ["likes"], pick: open }))),
    d.strange.length > 0 && el("div", { class: "two" }, part("Liked, not followed", "Not on the list of accounts you follow today. An account that changed its name also lands here.", bars(d.strange.map(([w, n]) => [w, [n], w]), { names: ["likes"], colours: ["var(--instagram)"], pick: open })), d.instants.length > 0 && part("Whose Instants you react to", null, bars(d.instants.map(([w, n]) => [w, [n], w]), { names: ["reactions"], colours: ["var(--instagram)"], pick: open }))),
    d.most.length > 0 && part("Days you liked the most", null, bars(d.most.map(([day, n]) => [date(day), [n], day]), { names: ["likes"], pick: openDay })),
    d.talk.n > 0 && [part(`${num(d.talk.n)} messages`, `${num(d.talk.sent)} from you, in ${num(d.talk.chats)} chats, ${num(d.talk.groups)} of them groups.`), chatting(d.talk, "instagram", "Instagram")],
    d.calls.length > 0 && part("Calls", null, bars(d.calls.map(([w, n]) => [w, [n], w]), { names: ["calls"], pick: open })),
    d.changes.length > 0 && part("Changes to your profile", null, table(["Day", "What", "To"], d.changes.map(([day, what, to]) => [when(day), what, to]))),
    d.comments.length > 0 && part("Your first comments", null, quotes(d.comments.map(([day, who, text]) => el("blockquote", {}, el("p", { text }), el("small", { class: "dim" }, who && [link(who, () => about({ who })), ", "], when(day)))))),
    beside(d.beside, "instagram", "Instagram")];
}

export async function google() {
  const d = await get("google"); if (!d.n) return none("Google"); const c = d.count, span = (a, b) => a === b ? String(a) : `${a} to ${b}`, said = rows => quotes(rows.map(([day, , text]) => el("blockquote", {}, el("p", { text }), el("small", { class: "dim" }, when(day)))));
  const yearly = (name, values, kind) => columns(d.years, [[name, "var(--google)", values]], { h: 240, pick: i => go("records", { source: "google", kind, from: `${d.years[i]}-01-01`, to: `${d.years[i]}-12-31` }) });
  return [say(d.told, `${num(c.search)} searches, ${num(c.watch)} videos`),
    stats([...[["search", "searches"], ["watch", "videos opened"], ["image_view", "images opened"], ["visit", "pages opened"], ["video_ad", "YouTube ads"], ["vote", "YouTube polls answered"], ["song", "tries to name a song"]].map(([kind, text]) => [num(c[kind]), text, read({ source: "google", kind })]).filter(s => s[0] !== "0")]), d.box && box(d.box), also(d.told.slice(0, 5)), note(`What Google kept from ${date(d.from)} to ${date(d.to)}. Years with very few entries are mostly missing data.`),
    el("div", { class: "two" }, part("Searches each year", null, yearly("Searches", d.searches, "search")), part("YouTube videos each year", null, yearly("Videos", d.videos, "watch"))),
    el("div", { class: "two" }, part("What you search again and again", "Different days you searched it.", bars(d.often.map(([q, n, a, b]) => [`${q}, ${span(a, b)}`, [n], q]), { names: ["days"], pick: q => go("records", { source: "google", kind: "search", q }) })),
      el("div", {}, part("When you search", "Midnight at the top. Each ring is a day, Monday inside.", dial(d.heat, { source: "google", kind: "search" })))),
    part("Likes and dislikes on YouTube", null, columns(d.years, [["Liked", "var(--google)", d.likes], ["Disliked", "var(--rest)", d.dislikes]], { h: 260, pick: i => go("records", { source: "google", kind: d.likes[i] >= d.dislikes[i] ? "video_like" : "video_dislike", ...whole(d.years[i]) }) })),
    el("div", { class: "two" }, part("Channels you watch most", null, bars(d.channels.map(([w, n]) => [w, [n], w]), { names: ["videos"], logos: "channel", pick: who => about({ who }) })),
      d.again.length > 0 && part("Videos you came back to", "On how many different days you opened them.", table(["Video", "Channel", "Days", "Years"], d.again.map(([t, w, n, a, b]) => [link(t, () => about({ q: t })), link(w, () => about({ who: w })), n, span(a, b)])))),
    el("div", { class: "two" }, d.sites.length > 0 && part("Sites you open from search", null, bars(d.sites.map(([s, n]) => [s, [n]]), { names: ["visits"], logos: "site", pick: s => go("records", { source: "google", kind: "visit", url: s }) })), d.games.length > 0 && part("Games Google saw you play", null, bars(d.games.map(([g, n]) => [g, [n]]), { names: ["sessions"], logos: "game", pick: q => about({ q }) }))),
    el("div", { class: "two" }, part("Your first searches", null, said(d.first)), d.said.length > 0 && part("The first things you said to the Assistant", `${num(c.assistant)} in all.`, said(d.said))),
    part("Days you searched the most", null, bars(d.busiest.map(([day, n]) => [date(day), [n], day]), { names: ["searches"], pick: openDay })),
    el("div", { class: "two" }, d.votes.length > 0 && part("Whose polls you answer", null, bars(d.votes.map(([w, n]) => [w, [n], w]), { names: ["votes"], pick: who => about({ who }) })), d.lists.length > 0 && part("Your YouTube playlists", null, table(["Playlist", "Videos", "First added", "Last added"], d.lists.map(([w, n, a, b]) => [link(w, () => go("records", { source: "google", kind: "playlist_add", who: w })), n, when(a), when(b)])))),
    el("div", { class: "two" }, d.routes.length > 0 && part("Where you asked the way to", "Different days you asked for directions.", bars(d.routes.map(([w, n]) => [w, [n], w]), { names: ["days"], pick: who => go("records", { source: "google", kind: "directions", who }) })), d.comments.some(Boolean) && part("YouTube comments each year", d.chat > 0 ? `Not counting ${num(d.chat)} lines in live chats.` : null, yearly("Comments", d.comments, "comment"))),
    beside(d.beside, "google", "Google")];
}

export async function x() {
  const d = await get("x"); if (!d.n) return [head("X", "No X export yet. The Connect page says how to get one.")];
  const line = ([day, , text]) => el("blockquote", {}, el("p", { text }), el("small", { class: "dim" }, when(day))), written = d.posts.length;
  return [say(d.told, written ? `${num(written)} post${written === 1 ? "" : "s"}, ${num(d.likes.reduce((s, l) => s + l[1], 0))} likes` : "X"), stats([[num(d.following), "accounts you follow"], [num(d.followers), "follow you"], ...(d.opens[0] > 0 ? [[num(d.opens[0]), "visits logged", read({ source: "x", kind: "device_access" })], [num(Math.round(d.opens[0] / d.opens[1])), "times on a day you use it"], [num(d.opens[1]), `active days, ${date(d.opens[2])} to ${date(d.opens[3])}`]] : [])]), guesses(d), also(d.told.slice(0, 5)),
    d.posts.length + d.reposts.length > 0 && part("Everything you posted", null, quotes([...d.posts, ...d.reposts].sort((a, b) => a[0] < b[0] ? -1 : 1).map(line))),
    d.likes.length > 0 && part("Likes by year", "By the year of the post. X doesn't say when you liked it.", columns(d.likes.map(l => l[0]), [["Likes", "var(--x)", d.likes.map(l => l[1])]], { h: 240, pick: i => go("records", { source: "x", kind: "x_like", from: `${d.likes[i][0]}-01-01`, to: `${d.likes[i][0]}-12-31` }) })),
    d.liked.length > 0 && el("div", { class: "two" }, part("First posts you liked", null, quotes(d.liked.slice(0, 5).map(line))), part("Latest posts you liked", null, quotes(d.liked.slice(-5).reverse().map(line)))),
    d.chats.length > 0 && part("Messages", null, bars(d.chats.map(([w, n]) => [w, [n], w]), { names: ["messages"], colours: ["var(--x)"], pick: who => about({ who }) })),
    d.names.length > 0 && part("Changes to your account", null, table(["Day", "What", "To"], d.names.map(([day, what, to]) => [when(day), what, to]))),
    (d.grok.length > 0 || d.left_out > 0) && part("Asked Grok", d.left_out > 0 ? `${num(d.left_out)} chats that edited photos of people are left out, with their pictures.` : null, quotes(d.grok.slice(-8).reverse().map(line))),
    d.labels.length > 0 && part(`${num(d.labels.length)} interests X gave you`, "Its own guesses, used for ads and for what it shows you. Click one with a trace to see where it comes from.", chips(d.traced.slice(0, 40).map(t => [t]), ([q]) => about({ q: q.replace(/ \(.*\)$/, "") })), d.untraced.length > 0 && el("details", {}, el("summary", { text: `${num(d.untraced.length)} without a trace in your data` }), el("p", { class: "dim", text: d.untraced.join(", ") })), d.advertisers.length > 0 && note(`Advertisers who had you on a list: ${d.advertisers.join(", ")}.`)),
    beside(d.beside, "x", "X")];
}

// The picture at the top of a page: real numbers you can move through. Each one is drawn once, then answers to a drag, a press and the arrow keys.
const still = () => document.hidden || document.documentElement.classList.contains("calm") || matchMedia("(prefers-reduced-motion: reduce)").matches;
const times = (n, one, many = one + "s") => `${num(n)} ${n === 1 ? one : many}`, clip = (v, a, b) => Math.max(a, Math.min(b, v));

// art: the drawing. at: where a pointer is, as a number from 0 to n - 1; null changes nothing yet, undefined leaves the press to what is under it. show: moves the drawing. say: [words for the page, words for a screen reader].
export function opening(kind, art, { n, start = 0, name, text, at, show, say }) {
  const said = el("div", { class: "said" }), pick = el("input", { type: "range", min: 0, max: n - 1, "aria-label": name, hidden: n < 2 ? "" : null, oninput: () => put(+pick.value) }); let now = -1;
  function put(i) { if (i == null || (i = clip(Math.round(i), 0, n - 1)) === now) return; const was = now; now = i; show(i, was); const [nodes, plain] = say(i); said.replaceChildren(...nodes.filter(Boolean)); pick.value = i; pick.setAttribute("aria-valuetext", plain); }
  art.addEventListener("pointerdown", e => { if (e.button) return; const to = at(e, true, now); if (to === undefined) return; put(to); art.setPointerCapture(e.pointerId); }); art.addEventListener("pointermove", e => { if (e.buttons && art.hasPointerCapture(e.pointerId)) put(at(e, false, now)); });
  put(start); return el("section", { class: `opening ${kind}` }, reveal(art), el("div", {}, said, pick, note(text)));
}
export const inside = (art, e) => { const m = (art.querySelector(".origin") ?? art).getScreenCTM(); return [(e.clientX - m.e) / m.a, (e.clientY - m.f) / m.d]; };
export const closest = (points, x, y) => { let best = 0, far = Infinity; points.forEach((p, i) => { const d = (p[0] - x) ** 2 + (p[1] - y) ** 2; if (d < far) { far = d; best = i; } }); return best; };

// X: its guesses about you, laid out as its own letter. One stroke is what your records mention, the other is what they don't.
export function guesses(d) {
  const all = d.guesses ?? []; if (all.length < 12) return null;
  const yes = all.filter(g => g[1]), no = all.filter(g => !g[1]), gap = clip(150 / Math.sqrt(all.length), 5.5, 16), most = Math.max(1, ...yes.map(g => g[1]));
  const band = (rows, turn) => {   // both strokes are equally long, so the wider one holds more guesses
    const wide = Math.max(1, Math.round(rows.length * gap / 250)), deep = Math.ceil(rows.length / wide), step = 250 / Math.max(1, deep - 1);
    return rows.map((_, i) => { const a = Math.floor(i / wide) * step - 125, b = (i % wide - (wide - 1) / 2) * gap; return [(a * turn - b) * Math.SQRT1_2, (a + b * turn) * Math.SQRT1_2]; });
  };
  const spots = [...band(yes, 1), ...band(no, -1)], size = i => i < yes.length ? gap * (.2 + .38 * (all[i][1] / most) ** .3) : gap * .2, dots = spots.map(([x, y], i) => svg("circle", { class: i < yes.length ? "yes" : null, cx: x, cy: y, r: size(i), style: { "--d": (y + 130) / 260 } }));
  const ring = svg("circle", { class: "ring", r: gap * .95 }), art = svg("svg", { viewBox: "-118 -118 236 236", "aria-hidden": "true" }, dots.slice(yes.length), dots.slice(0, yes.length), ring);
  return opening("letter", art, { n: all.length, name: "Guess", text: `${num(all.length)} interests X gave you. One stroke holds the ${num(yes.length)} found by name in what you searched, watched, liked or asked. A bigger dot turned up more often. The other holds the ${num(no.length)} that weren't found.`,
    at: e => closest(spots, ...inside(art, e)), show: (i, was) => { dots[was]?.classList.remove("on"); dots[i].classList.add("on"); ring.style.transform = `translate(${spots[i][0]}px,${spots[i][1]}px)`; },
    say: i => { const [t, n] = all[i], q = t.replace(/ \(.*\)$/, ""), words = n ? `Turns up ${times(n, "time")} in your records.` : "Not found by name in your records."; return [[el("h2", { dir: "auto" }, n ? link(t, () => about({ q }), "bare") : t), el("p", { text: words })], `${t}. ${words}`]; } });
}

// Claude: everything you wrote to it, as one handwritten page. A long message is a long stroke.
export function written(d, title) {
  const { unit, rows } = d.written ?? { rows: [] }; if (rows.length < 5) return null;
  const top = Math.sqrt(Math.max(...rows.map(r => r[1]))), marks = rows.map((r, i) => el("i", { style: { "--w": 4 + 60 * Math.sqrt(r[1]) / top + "px", "--d": i / rows.length } })), months = [];
  rows.forEach((r, i) => { const m = r[0].slice(0, 7); if (months.at(-1)?.[0] !== m) months.push([m, []]); months.at(-1)[1].push(marks[i]); });
  let year = ""; const art = el("div", { class: `sheet${rows.reduce((s, r) => s + 9 + 60 * Math.sqrt(r[1]) / top, months.length * 300) > 30000 ? " tight" : ""}`, "aria-hidden": "true" }, months.map(([m, kids]) => { const y = m.slice(0, 4), fresh = y !== year; year = y; return el("p", {}, fresh && el("b", { text: y }), kids); }));
  const at = e => { const hit = marks.indexOf(document.elementFromPoint(e.clientX, e.clientY)); if (hit >= 0) return hit; const b = marks.map(m => m.getBoundingClientRect()); let best = 0, far = Infinity; b.forEach((r, i) => { const x = Math.max(r.left - e.clientX, 0, e.clientX - r.right), y = 3 * Math.max(r.top - e.clientY, 0, e.clientY - r.bottom); if (x * x + y * y < far) { far = x * x + y * y; best = i; } }); return best; };   // staying on the line matters more than the nearest stroke
  return opening("hand", art, { n: rows.length, start: rows.indexOf(rows.reduce((a, b) => b[1] > a[1] ? b : a)), name: { message: "Message", day: "Day", week: "Week" }[unit], text: `Every stroke is ${unit === "message" ? "one message" : `one ${unit} of messages`} to ${title}, and a longer one has more characters. Every month starts a new line.`,
    at, show: (i, was) => { marks[was]?.classList.remove("on"); marks[i].classList.add("on"); },
    say: i => { const [on, chars, n, cut, text, chat] = rows[i], more = text.length >= 160 ? "…" : "", long = `${cut ? "at least " : ""}${times(chars, "character")}`, size = unit === "message" ? long[0].toUpperCase() + long.slice(1) : `${times(n, "message")}, ${long}`;
      return [[el("blockquote", { dir: "auto", text: text.trim() + more }), el("p", {}, unit === "week" ? "The week of " : null, when(on), chat && unit === "message" ? [", in ", link(chat, () => about({ who: chat }))] : null), el("p", { class: "dim", text: unit === "message" ? size : `${size}. This is how the longest one starts.` })], `${date(on)}, ${size}`]; } });
}

// Instagram: a lens. Turn its ring to a month, and it opens as wide as you liked.
export function lens(d) {
  const all = d.lens ?? [], total = all.reduce((s, m) => s + m[1], 0); if (all.length < 3 || total < 20) return null;
  const n = all.length, step = Math.min(12, 360 / n), most = Math.max(...all.map(m => m[1])), T = Math.tan(Math.PI / 8), put = (a, r) => [r * Math.sin(a * Math.PI / 180), -r * Math.cos(a * Math.PI / 180)];
  const blades = [...Array(8).keys()].map(i => svg("g", { transform: `rotate(${i * 45})` }, svg("rect", { class: "blade", x: 0, y: -160, width: 160, height: 320 }))), edges = [...Array(8).keys()].map(i => svg("g", { transform: `rotate(${i * 45})` }, svg("line", { class: "edge", y2: 160 })));
  const ring = svg("g", { class: "focus" }, svg("circle", { r: 99 }), all.map(([m, k], i) => { const a = i * step, [x, y] = put(a, 78), [u, v] = put(a, 78 + 2 + 13 * Math.sqrt(k / most)); return svg("line", { x1: x, y1: y, x2: u, y2: v }); }), all.map(([m], i) => i === 0 && (13 - m.slice(5)) * step < 24 && n > 13 - m.slice(5) ? null : (i === 0 || m.endsWith("-01")) && svg("text", { transform: `rotate(${i * step}) translate(0 -101)`, "text-anchor": "middle", text: m.slice(0, 4) })));
  const id = "iris", art = svg("svg", { viewBox: "-116 -122 232 238", "aria-hidden": "true" }, svg("clipPath", { id }, svg("circle", { r: 70 })), svg("radialGradient", { id: "glass", cx: .36, cy: .32, r: .75 }, svg("stop", { offset: 0, class: "lit" }), svg("stop", { offset: 1, class: "deep" })), svg("circle", { class: "glass", r: 70 }), svg("g", { "clip-path": `url(#${id})` }, blades, edges), svg("circle", { class: "rim", r: 70 }), ring, svg("path", { class: "index", d: "M-4-121h8l-4 7z" }));
  let turned = 0, from = null;
  const angle = e => { const [x, y] = inside(art, e); return Math.atan2(x, -y) * 180 / Math.PI; };
  return opening("lens", art, { n, start: all.findIndex(m => m[1] === most), name: "Month", text: `Turn the ring to a month. The hole grows with your likes, and is widest for ${num(most)}. The marks on the ring are the same numbers.`,
    at: (e, first, now) => { const a = angle(e); if (first) { from = { a, i: now }; const [x, y] = inside(art, e), i = Math.round(((a + now * step) % 360 + 360) % 360 / step); if (Math.hypot(x, y) > 72 && i < n) { from.i = i; return i; } return null; } from.i -= ((a - from.a) % 360 + 540) % 360 / step - 180 / step; from.a = a; from.i = clip(from.i, 0, n - 1); return from.i; },   // pressing a mark goes there, dragging turns the ring with your finger
    show: i => { const r = 54 * Math.sqrt(all[i][1] / most); for (const b of blades) b.firstChild.style.transform = `translate(${r}px,0)`; for (const g of edges) g.firstChild.style.transform = `translate(${r}px,${-r * T}px)`; turned = -i * step; ring.style.transform = `rotate(${turned}deg)`; },
    say: i => { const [m, k, who, w, on, c] = all[i], words = k ? times(k, "like") : "No likes in the export"; return [[el("h2", {}, k ? link(date(m), () => go("records", { source: "instagram", kind: "post_like", ...month(m) }), "bare") : date(m)), el("p", { class: "much", text: words }), who && el("p", {}, w === k ? "All of them for " : `${num(w)} for `, link(who, () => about({ who })), w === k ? "." : ", more than for anyone else."), k > 1 && on && el("p", {}, "Most on ", when(on), `, ${num(c)}.`)], `${date(m)}, ${words}${who ? `, most for ${who}` : ""}`]; } });
}

// Body and time: every measured day end to end, as one path up a hill. A big day is a long stretch.
export function trail(metrics) {
  const able = metrics.filter(m => m.series.filter(s => s[1] > 0).length >= 5).sort((a, b) => b.series.reduce((s, x) => s + x[1], 0) - a.series.reduce((s, x) => s + x[1], 0)); if (!able.length) return null;   // the finest unit first: steps before minutes
  const box = el("div", { class: "keep" }), names = able.map(m => el("button", { type: "button", class: "chip", text: m.name[0].toUpperCase() + m.name.slice(1), onclick: () => draw(m) }));
  function draw(m) { names.forEach((b, i) => b.setAttribute("aria-pressed", able[i] === m)); const made = path(m); box.replaceChildren(made); if (able.length > 1) made.lastChild.prepend(el("div", { class: "which", role: "group", "aria-label": "What to walk through" }, names)); }
  draw(able[0]); return box;
}
function path(m) {
  const rows = m.series.filter(s => s[1] > 0), n = rows.length, ends = []; let total = 0; for (const [, v] of rows) ends.push(total += v);
  const turns = clip(Math.round(Math.sqrt(n) / 1.6), 3, 9), W = 600, H = 400, P = [...Array(turns + 1).keys()].map(i => { const up = i / turns, half = 285 * (1 - up * .76); return [W / 2 + (i % 2 ? 1 : -1) * half + 30 * up, H - 22 - up * (H - 50)]; });
  let shape = `M${P[0]}`; for (let i = 1; i < P.length; i++) { const [a, b, c] = [P[i - 1], P[i], P[i + 1]]; if (!c) { shape += `L${b}`; break; } const near = (q, t) => [b[0] + (q[0] - b[0]) * t, b[1] + (q[1] - b[1]) * t]; shape += `L${near(a, .07)}Q${b} ${near(c, .07)}`; }
  const way = (c, more) => svg("path", { class: c, d: shape, ...more }), base = way("base ink", { pathLength: 1 }), done = way("done"), here = way("here"), L = base.getTotalLength(), spot = f => { const p = base.getPointAtLength(f * L); return [p.x, p.y]; }, fine = [...Array(901).keys()].map(i => spot(i / 900));
  const years = rows.map(([d], i) => [d.slice(0, 4), i ? ends[i - 1] / total : 0]).filter(([y], i, all) => !i || all[i - 1][0] !== y), posts = years.map(([y, f], i) => { const [x, v] = spot(f), right = x > W / 2; return svg("g", { class: "post", transform: `translate(${x},${v})` }, svg("circle", { r: 4 }), (!i || f - years[i - 1][1] > .06) && svg("text", { x: right ? -9 : 9, y: -11, "text-anchor": right ? "end" : "start", text: y })); });
  const walker = svg("circle", { class: "walker", r: 9 }), art = svg("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, base, done, here, posts, walker); let where = 0, frame = 0;
  const stand = f => { where = f; const [x, y] = spot(f); walker.setAttribute("cx", x); walker.setAttribute("cy", y); done.setAttribute("stroke-dasharray", `${f * L} ${L * 2}`); };
  const best = rows.reduce((a, b) => b[1] > a[1] ? b : a), what = v => m.name.startsWith("minutes") ? `${num(Math.round(v))} ${m.name}` : `${num(v < 10 ? v : Math.round(v))} ${m.name}`;
  return opening("trail", art, { n, start: rows.indexOf(best), name: "Day", text: `${what(total)} over ${times(n, "measured day")}, end to end from the bottom up. A longer stretch is a day with more.${n < (Date.parse(rows[n - 1][0]) - Date.parse(rows[0][0])) / 864e5 ? " Days without a measurement are left out." : ""}`,
    at: e => { const f = closest(fine, ...inside(art, e)) / 900 * total, i = ends.findIndex(v => v >= f); return i < 0 ? n - 1 : i; },
    show: i => {
      const a = i ? ends[i - 1] / total : 0, b = ends[i] / total; here.setAttribute("stroke-dasharray", `0 ${a * L} ${Math.max(1, (b - a) * L)} ${L * 2}`); cancelAnimationFrame(frame);
      if (still() || !art.isConnected) return stand(b); const from = where, t0 = performance.now(), go = now => { const t = clip((now - t0) / 420, 0, 1); stand(from + (b - from) * (1 - (1 - t) ** 3)); if (t < 1) frame = requestAnimationFrame(go); }; frame = requestAnimationFrame(go);   // the walker follows the path instead of cutting across the hill
    },
    say: i => { const [d, v] = rows[i], share = ends[i] / total; return [[el("h2", {}, link(long(d), () => openDay(d), "bare")), el("p", { class: "much", text: what(v) }), el("p", { text: rows[i] === best ? `Your longest stretch${v >= 1.5 * m.typical && m.typical ? `, ${(v / m.typical).toFixed(1).replace(".0", "")} times a usual day` : ""}.` : `${what(ends[i])} so far, ${share < .01 ? "under 1" : Math.round(share * 100)}% of the way.` })], `${date(d)}, ${what(v)}`]; } });
}

// Chats: a pair of scales. Your messages lie on one side and theirs on the other, one weight for each year.
export function scales(d, colours) {
  const all = d.rows.filter(r => r.sent + r.received >= 20 && r.by).slice(0, 12); if (!all.length) return null;
  const n = all.length, L = 92, most = Math.max(...all.map(r => r.sent + r.received)), seats = all.map((_, i) => [(i - (n - 1) / 2) * Math.min(24, 250 / n), 104]);
  let who = null; const heavy = (y, k, side) => { const open = () => go("records", { who: who.who, ...whole(y) }), w = svg("rect", { class: "weight", width: 60, x: -30, rx: 1.5, onclick: open, onpointermove: e => tip(e, `${who.who}, ${y}`, [[num(who.by[k][side]), side ? "from them" : "from you", colours[side]]]), onpointerleave: untip }); return w; };
  const pan = side => { const weights = d.years.map((y, k) => heavy(y, k, side)), hang = svg("g", { class: "hang" }, svg("path", { class: "string", d: "M0 0L-36 92M0 0L36 92" }), weights, svg("path", { class: "plate", d: "M-40 92H40Q34 100 0 100T-40 92Z" })); weights.forEach(w => w.style.setProperty("fill", colours[side])); return { side, weights, hang, arm: svg("g", { transform: `translate(${side ? L : -L})` }, hang) }; };
  const pans = [pan(0), pan(1)], beam = svg("g", { class: "beam" }, svg("line", { x1: -L, x2: L }), pans.map(p => p.arm)), dots = all.map((r, i) => svg("circle", { class: "seat", cx: seats[i][0], cy: seats[i][1], r: 2.5 + 5 * Math.sqrt((r.sent + r.received) / most) }));
  const art = svg("svg", { viewBox: "-142 -96 284 212", "aria-hidden": "true" }, svg("path", { class: "stand", d: "M0-68V84M-26 84H26" }), svg("g", { class: "origin" }), svg("g", { transform: "translate(0 -68)" }, beam, svg("circle", { class: "pin", r: 5 })), dots);
  return opening("scales", art, { n, name: "Chat", text: `The side with more messages goes down. Every weight is one year, the oldest at the bottom, sized within that chat. The dots are your ${n === 1 ? "chat" : `${n} biggest chats`}.`,
    at: (e, first) => { const [x, y] = inside(art, e); return first && y < 86 ? undefined : closest(seats.map(s => [s[0], 0]), x, 0); },
    show: (i, was) => {
      const r = who = all[i], tilt = 17 * Math.tanh(1.4 * Math.log((r.received + 1) / (r.sent + 1))), high = Math.max(r.sent, r.received); dots[was]?.classList.remove("on"); dots[i].classList.add("on"); beam.style.transform = `rotate(${tilt}deg)`;
      for (const p of pans) { p.hang.style.transform = `rotate(${-tilt}deg)`; let y = 92; p.weights.forEach((w, k) => { const v = r.by[k][p.side], h = v / high * 62; y -= h; w.style.setProperty("y", y + "px"); w.style.setProperty("height", Math.max(0, h - (h > 2 ? .8 : 0)) + "px"); w.style.setProperty("--k", k); }); }
    },
    say: i => { const r = all[i], a = r.sent, b = r.received, even = Math.max(a, b) < 1.1 * Math.min(a, b), k = r.years.indexOf(Math.max(...r.years)), words = even ? "Close to even." : a > b ? (b ? `You write ${(a / b).toFixed(1)} for each one of theirs.` : "Nothing came back.") : a ? `They write ${(b / a).toFixed(1)} for each one of yours.` : "You never wrote back.";
      return [[el("h2", { dir: "auto" }, link(r.who, () => about({ who: r.who }), "bare")), el("p", { class: "much", text: words }), el("p", {}, `${num(a)} from you and ${num(b)} from them. The most in `, link(d.years[k], () => go("records", { who: r.who, ...whole(d.years[k]) })), `, ${num(r.years[k])}.`)], `${r.who}. ${words} ${num(a)} from you, ${num(b)} from them`]; } });
}

const lasted = m => { m = Math.round(m); return m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${String(m % 60).padStart(2, "0")}` : ""}`; };
// Every evening with a call: one column each, 06:00 at the top. The rows are [evening, [[hour after 06:00, hours, who]], [[game, minutes]]].
function evenings(d) {
  const N = d.nights, n = N.length, W = 900, H = 520, X = 54, w = (W - X) / n, y = h => Math.min(24, h) / 24 * (H - 30) + 8, bar = (i, [at, long]) => `M${(X + (i + .5) * w).toFixed(1)} ${y(at).toFixed(1)}V${Math.max(y(at) + 1.5, y(at + long)).toFixed(1)}`, clockAt = h => { const m = Math.round((h + 6) * 60) % 1440; return `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`; };
  const all = svg("path", { d: N.map((x, i) => x[1].map(v => bar(i, v)).join("")).join(""), stroke: "var(--discord)", "stroke-width": Math.max(1, Math.min(9, w * .8)), fill: "none", opacity: .55 }), on = svg("path", { stroke: "var(--ink)", "stroke-width": Math.max(5, Math.min(12, w)), "stroke-linecap": "round", fill: "none" }), line = svg("line", { y1: 0, y2: H - 22, stroke: "var(--ink)", "stroke-opacity": .28 });
  const marks = N.flatMap((x, i) => !i || x[0].slice(0, 4) !== N[i - 1][0].slice(0, 4) ? [[i, x[0].slice(0, 4)]] : []).filter(([i], k, a) => !k || (i - a[k - 1][0]) * w > 46), longest = N.reduce((b, x, i) => { const s = x[1].reduce((q, v) => q + v[1], 0); return s > b[0] ? [s, i] : b; }, [0, 0])[1];
  const art = svg("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, [6, 12, 18, 24].map(h => svg("text", { x: 0, y: y(h - 6) + (h === 6 ? 14 : 5), style: { "font-size": "17px" }, text: `${String(h % 24).padStart(2, "0")}:00` })), marks.map(([i, t]) => svg("text", { x: X + i * w, y: H - 2, style: { "font-size": "17px" }, text: t })), line, all, on);
  return opening("evenings", art, { n, start: longest, name: "Evening", text: `${times(n, "evening")} with a call, each one a column. Every mark runs from when you joined to when you left. It starts on ${date(d.voice_from)}, because Discord kept no lengths before that.`,
    at: e => { const r = art.getBoundingClientRect(); return ((e.clientX - r.left) / r.width * W - X) / w - .5; },
    show: i => { const x = X + (i + .5) * w; line.setAttribute("x1", x); line.setAttribute("x2", x); on.setAttribute("d", N[i][1].map(v => bar(i, v)).join("")); },
    say: i => { const [day, calls, games] = N[i], sum = calls.reduce((s, v) => s + v[1], 0), with_ = [...new Set(calls.map(v => v[2]))].filter(x => x !== "Unknown Discord user"), many = lasted(sum * 60); return [[el("h2", {}, when(day)), el("p", { class: "big", text: `${many} in voice` }), el("p", {}, `${clockAt(calls[0][0])} to ${clockAt(Math.max(...calls.map(v => v[0] + v[1])))}`, with_.length > 0 && [", in ", with_.slice(0, 3).flatMap((x, k) => [k ? ", " : "", link(x, () => about({ who: x }))])]), games.length > 0 && el("p", { class: "dim" }, "Meanwhile you played ", games.flatMap(([g, m], k) => [k ? ", " : "", link(g, () => about({ who: g })), ` for ${lasted(m)}`]), ".")], `${date(day)}, ${many} in voice`]; } });
}

export async function discord() {
  const d = await get("discord"); if (!d.n) return none("Discord"); const open = who => about({ who }), rate = r => r[1] / (r[1] + r[2]);
  const places = (title, text, list, first) => list.length > 0 && part(title, text, table([first, "Messages", "Hours in voice", "Calls and visits", "First message", "Last message"], list.map(([w, n, h, v, a, b]) => [link(w, () => open(w)), n, h, v, a ? when(a) : "", b ? when(b) : ""])));
  return [say(d.told, `${num(d.written)} messages and ${num(d.voice)} hours in voice`),
    stats([[num(d.written), "messages you wrote", read({ source: "discord" })], d.voice > 0 && [num(d.voice), `hours in voice since ${date(d.voice_from)}`], d.played > 0 && [num(d.played), "hours of games", read({ source: "discord", kind: "game" })], d.games > 0 && [num(d.games), "different games", () => go("games")], d.in_servers > 0 && [num(d.in_servers), "servers you are in"], d.friends > 0 && [num(d.friends), "friends"]].filter(Boolean)),
    d.nights.length > 5 && evenings(d), also(d.told.slice(0, 5)),
    d.both.length > 1 && part("Played with company, or alone", `Hours in a game while you were in a call, against hours without one. Counted since ${date(d.voice_from)}, for games with 10 hours or more. Being in a call doesn't mean the others played too.`, bars(d.both.map(r => [`${r[0]}, ${pct(rate(r))} in a call`, [r[1], r[2]], r[0]]), { names: ["hours in a call", "hours without"], logos: "game", colours: ["var(--discord)", "var(--rest)"], pick: open })),
    d.top.length > 1 && part("Where the hours went", "As far as Discord saw the game running, on this account.", bars(d.top.map(([g, h]) => [g, [Math.round(h)], g]), { names: ["hours"], logos: "game", colours: ["var(--discord)"], pick: open })),
    d.years.length > 1 && part("Typing, talking and playing", "Three measures that don't share a scale, so each has its own.", el("div", { class: "three-up" }, [["Messages", 1, "var(--discord)"], ["Hours in voice", 2, "var(--messenger)"], ["Hours of games", 3, "var(--google)"]].filter(([, k]) => d.years.some(y => y[k])).map(([t, k, c]) => el("div", {}, el("h3", { text: t }), columns(d.years.map(y => y[0]), [[t, c, d.years.map(y => y[k])]], { h: 200, pick: i => go("records", { source: "discord", ...whole(d.years[i][0]) }) }))))),
    places("Servers", "What you wrote and how long you stayed in their voice rooms.", d.servers, "Server"), places("People and groups", "The package only holds your own side of a chat, so there is nothing here about answers.", d.people, "Chat"),
    el("div", { class: "two" }, part("When you write here", "Midnight at the top. Each ring is a day, Monday inside. Click an hour to read it.", dial(d.heat, { source: "discord" })), d.said.length > 2 && part("What you typed most", "Whole messages that were exactly the same.", bars(d.said.map(([t, n]) => [t, [n]]), { names: ["times"], colours: ["var(--discord)"], pick: q => go("records", { source: "discord", q }) }))),
    d.orders > 20 && part(`${num(d.orders)} orders to bots`, "Messages that open the way a bot is called, found by how often the same few orders come back.", bars(d.bots.map(([t, n]) => [t, [n]]), { names: ["times"], colours: ["var(--discord)"], pick: q => go("records", { source: "discord", kind: "bot_command", q }) })),
    d.labels.length > 0 && part(`${num(d.labels.length)} interests Discord gave you`, `Its own guesses, used for ads.${d.guess ? ` It also puts you in the age group ${d.guess}.` : ""}`, chips(d.labels.map(t => [t]), ([q]) => about({ q }))),
    beside(d.beside, "discord", "Discord")];
}

// TikTok: one sitting as a wound-up reel. The way along it is time, so a video that was swiped away is a sliver and one that kept you is a long arc.
function reel({ day, rows }) {
  const S = 640, C = S / 2, all = rows.reduce((s, r) => s + r[0], 0), turns = Math.max(3, Math.min(9, Math.round(all / 1500))), inner = 70, outer = C - 14, wide = (outer - inner) / turns, edge = []; let sum = 0;
  const place = f => { const r = Math.sqrt(inner ** 2 + (outer ** 2 - inner ** 2) * f) - wide / 2 * 0, a = (r - inner) / (outer - inner) * turns * 2 * Math.PI - Math.PI / 2; return [C + r * Math.cos(a), C + r * Math.sin(a)]; };
  const arc = (a, b) => { const k = Math.max(1, Math.ceil((b - a) * turns * 40)); return "M" + Array.from({ length: k + 1 }, (_, i) => place(a + (b - a) * i / k).map(v => v.toFixed(1)).join(" ")).join("L"); };
  for (const [s] of rows) { edge.push([sum / all, (sum + s) / all]); sum += s; }
  const long = rows.map(([s], i) => [s, i]).filter(([s]) => s >= 3), on = svg("path", { fill: "none", stroke: "var(--ink)", "stroke-width": wide * .9 }), draw = (list, o) => svg("path", { d: list.map(i => arc(edge[i][0], Math.max(edge[i][0] + .0002, edge[i][1] - .0006))).join(""), fill: "none", stroke: "var(--tiktok)", "stroke-width": wide * .62, opacity: o });
  const art = svg("svg", { viewBox: `0 0 ${S} ${S}`, "aria-hidden": "true" }, draw(long.filter(([, i]) => i % 2 === 0).map(x => x[1]), .85), draw(long.filter(([, i]) => i % 2).map(x => x[1]), .5), draw(rows.map((r, i) => r[0] < 3 ? i : -1).filter(i => i >= 0), .25), on), most = rows.reduce((b, r, i) => r[0] > rows[b][0] ? i : b, 0);
  const time = m => `${String(Math.floor(m / 60)).padStart(2, "0")}:${String(m % 60).padStart(2, "0")}`, kept = s => s < 90 ? times(s, "second") : `${Math.floor(s / 60)} min ${s % 60} s`, age = a => a == null ? null : a < 1 ? "It was posted less than a day before." : a < 60 ? `It was posted ${times(Math.round(a), "day")} before.` : `It was posted ${one(a / 365.25)} years before.`;
  return opening("reel", art, { n: rows.length, start: most, name: "Video", text: `Your longest sitting: ${times(rows.length, "video")} in ${lasted(all / 60)}. It winds from the middle outwards, and a longer piece kept you longer.`,
    at: e => { const b = art.getBoundingClientRect(), x = (e.clientX - b.left) / b.width * S, y = (e.clientY - b.top) / b.height * S; let best = null, far = wide ** 2; edge.forEach(([a, z], i) => { const [px, py] = place((a + z) / 2), q = Math.max(1, Math.ceil((z - a) * turns * 8)); for (let k = 0; k <= q; k++) { const [u, v] = k ? place(a + (z - a) * k / q) : [px, py], m = (u - x) ** 2 + (v - y) ** 2; if (m < far) { far = m; best = i; } } }); return best; },
    show: i => on.setAttribute("d", arc(...edge[i])),
    say: i => { const [s, a, m] = rows[i]; return [[el("h2", { text: s < 3 ? "Swiped away" : kept(s) }), el("p", { class: "much" }, `Video ${num(i + 1)} at ${time(m)}, `, when(day)), el("p", { text: [s < 3 ? `Gone after ${times(s, "second")}.` : "", age(a)].filter(Boolean).join(" ") })], `Video ${i + 1}, ${kept(s)}`]; } });
}

// ChatGPT: the day as a clock face. How far an hour reaches out is how much you asked in it.
function asking(rows) {
  const S = 640, C = S / 2, most = Math.max(...rows.map(r => r[0])), wedge = (h, r, q = 92) => { const a = (h - .46) / 24 * 2 * Math.PI, b = (h + .46) / 24 * 2 * Math.PI, p = (t, d) => `${(C + d * Math.sin(t)).toFixed(1)} ${(C - d * Math.cos(t)).toFixed(1)}`; return `M${p(a, q)}L${p(a, r)}A${r} ${r} 0 0 1 ${p(b, r)}L${p(b, q)}A${q} ${q} 0 0 0 ${p(a, q)}Z`; }, far = n => 96 + 180 * n / most;
  const parts = rows.map((r, h) => svg("path", { d: wedge(h, far(r[0])), fill: "var(--chatgpt)", opacity: .45 })), hand = svg("line", { x1: C, y1: C, x2: C, y2: C - 80, stroke: "var(--ink)", "stroke-width": 5, "stroke-linecap": "round" });
  const art = svg("svg", { viewBox: `0 0 ${S} ${S}`, "aria-hidden": "true" }, parts, [0, 6, 12, 18].map(h => svg("text", { x: C + 298 * Math.sin(h / 12 * Math.PI), y: C - 298 * Math.cos(h / 12 * Math.PI) + 7, "text-anchor": "middle", style: { "font-size": "20px" }, text: String(h).padStart(2, "0") })), svg("circle", { cx: C, cy: C, r: 9, fill: "var(--ink)" }), hand); let turn = 0;
  return opening("face", art, { n: 24, start: rows.findIndex(r => r[0] === most), name: "Hour", text: "Turn the hand. An hour that reaches further out had more of your messages in it.",
    at: e => { const b = art.getBoundingClientRect(), a = Math.atan2(e.clientX - b.left - b.width / 2, b.top + b.height / 2 - e.clientY); return Math.round((a + 2 * Math.PI) / (2 * Math.PI) * 24) % 24; },
    show: (h, was) => { if (was >= 0) parts[was].setAttribute("opacity", .45); parts[h].setAttribute("opacity", 1); turn += ((h * 15 - turn) % 360 + 540) % 360 - 180; hand.style.transform = `rotate(${turn}deg)`; },
    say: h => { const [n, topic, lift, text, day] = rows[h], hour = `${String(h).padStart(2, "0")}:00`; return [[el("h2", {}, link(hour, read({ source: "chatgpt", kind: "ai_prompt", hour: h }))), el("p", { class: "much", text: n ? `${times(n, "message")} in this hour` : "You never asked anything in this hour." }), topic && el("p", {}, link(topic, () => about({ topic })), ` comes up ${one(lift)} times as often as in the rest of the day.`), text && el("blockquote", { text }), text && el("p", { class: "dim" }, when(day))], `${hour}, ${times(n, "message")}`]; } });
}

// Messenger: the people you talked to most as one stream. A band is as wide as the messages of that month.
function stream({ months, people }, source) {
  const n = months.length, W = 900, H = 520, x = i => i / (n - 1) * W, sums = months.map((_, i) => people.reduce((s, p) => s + p[1][i], 0)), most = Math.max(...sums), tall = v => v / most * (H - 60), low = sums.map(s => (H - 30 - tall(s)) / 2);
  const bands = people.map(([, v]) => { const top = months.map((_, i) => [x(i), low[i]]), end = months.map((_, i) => [x(i), low[i] += tall(v[i])]), line = p => p.map(([a, b], i) => i ? `C${((p[i - 1][0] + a) / 2).toFixed(1)} ${p[i - 1][1].toFixed(1)} ${((p[i - 1][0] + a) / 2).toFixed(1)} ${b.toFixed(1)} ${a.toFixed(1)} ${b.toFixed(1)}` : "").join(""), back = [...end].reverse(); return `M0 ${top[0][1].toFixed(1)}${line(top)}L${back[0].map(q => q.toFixed(1)).join(" ")}${line(back)}Z`; });
  const paths = bands.map((d, k) => svg("path", { d, fill: "var(--messenger)", opacity: .9 - k * .08, stroke: "var(--bg)", "stroke-width": 1.5 })), mark = svg("line", { y1: 0, y2: H - 30, stroke: "var(--ink)", "stroke-width": 2, "stroke-opacity": .6 }), first = months.map((m, i) => [i, m]).filter(([i, m]) => m.endsWith("-01") || !i).filter(([i], k, a) => !k || x(i) - x(a[k - 1][0]) > 60);
  const art = svg("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, paths, mark, first.map(([i, m]) => svg("text", { x: x(i), y: H - 4, style: { "font-size": "18px" }, text: m.slice(0, 4) }))), lead = i => people.map(([w, v], k) => [w, v[i], k]).filter(p => p[1]).sort((a, b) => b[1] - a[1]);
  return opening("stream", art, { n, start: sums.indexOf(most), name: "Month", text: `The ${people.length} people you wrote with most, one band each. A band is as wide as the messages that went both ways that month. Groups are left out.`,
    at: e => { const b = art.getBoundingClientRect(); return (e.clientX - b.left) / b.width * (n - 1); },
    show: i => { mark.setAttribute("x1", x(i)); mark.setAttribute("x2", x(i)); const top = lead(i)[0]?.[2]; paths.forEach((p, k) => p.setAttribute("fill", k === top ? "var(--ink)" : `var(--${source})`)); },
    say: i => { const list = lead(i), day = months[i]; return [[el("h2", {}, link(date(day), read({ source, ...month(day) }))), list.length ? el("p", { class: "much" }, link(list[0][0], () => about({ who: list[0][0] })), `, ${times(list[0][1], "message")}`) : el("p", { text: "Nothing with any of them." }), ...list.slice(1, 4).map(([w, k]) => el("p", {}, link(w, () => about({ who: w })), `, ${num(k)}`))], `${date(day)}, ${list.length ? `${list[0][0]} with ${times(list[0][1], "message")}` : "nothing"}`]; } });
}

// Google: a search box that fills with what each month was about.
function box(rows) {
  const W = 760, H = 420, n = rows.length, most = Math.max(...rows.map(r => r[1])), w = W / n, short = q => [...q].length > 34 ? [...q].slice(0, 33).join("") + "…" : q; let run = 0;
  const typed = svg("text", { x: 92, y: 101, style: { "font-size": "30px", fill: "var(--ink)" } }), bars = rows.map((r, i) => svg("rect", { x: i * w, width: Math.max(1, w * .78), y: H - 34 - r[1] / most * 200, height: Math.max(r[1] ? 2 : 0, r[1] / most * 200), fill: "var(--google)", opacity: .5 }));
  const art = svg("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, svg("rect", { x: 2, y: 50, width: W - 4, height: 80, rx: 40, fill: "none", stroke: "var(--ink)", "stroke-opacity": .55, "stroke-width": 2 }), svg("circle", { cx: 50, cy: 86, r: 12, fill: "none", stroke: "var(--google)", "stroke-width": 4 }), svg("line", { x1: 59, y1: 95, x2: 68, y2: 104, stroke: "var(--google)", "stroke-width": 4, "stroke-linecap": "round" }), typed, bars, rows.map((r, i) => [i, r[0]]).filter(([i, m]) => m.endsWith("-01") || !i).filter(([i], k, a) => !k || (i - a[k - 1][0]) * w > 54).map(([i, m]) => svg("text", { x: i * w, y: H - 8, style: { "font-size": "18px" }, text: m.slice(0, 4) })));
  const type = q => { const all = [...short(q)], mine = ++run, from = performance.now(), step = now => { if (mine !== run) return; const k = Math.min(all.length, Math.ceil((now - from) / 350 * all.length)); typed.textContent = all.slice(0, k).join(""); if (k < all.length) requestAnimationFrame(step); }; if (still()) typed.textContent = all.join(""); else requestAnimationFrame(step); };
  return opening("box", art, { n, start: rows.reduce((b, r, i) => r[3] > rows[b][3] ? i : b, 0), name: "Month", text: "Drag through the months. Each one shows the search that belonged to it most: searched on many of its days, and little in the rest of your years.",
    at: e => { const b = art.getBoundingClientRect(); return (e.clientX - b.left) / b.width * n - .5; },
    show: (i, was) => { if (was >= 0) bars[was].setAttribute("opacity", .5); bars[i].setAttribute("opacity", 1); type(rows[i][2]); },
    say: i => { const [m, k, q, d, top, much] = rows[i]; return [[el("h2", {}, link(date(m), read({ source: "google", kind: "search", ...month(m) }))), q ? el("p", { class: "much" }, link(q, () => about({ q })), d > 1 ? `, on ${times(d, "day")}` : "") : el("p", { text: "No searches kept from this month." }), k > 0 && el("p", {}, `${times(k, "search", "searches")} in all, ${num(much)} of them on `, when(top), ".")], `${date(m)}, ${q || "nothing"}`]; } });
}
