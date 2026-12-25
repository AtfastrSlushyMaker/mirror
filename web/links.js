// Pages that read two services side by side: where questions go, and what friends send against what you like.
import { columns } from "./charts.js";
import { logo } from "./icons.js";
import { openDay } from "./life.js";
import { bars } from "./shapes.js";
import { date, el, get, go, head, hot, link, nice, num, part, pct, reveal, stats, table, whole } from "./ui.js";
import { app } from "./watched.js";

const about = a => go("about", a), wait = s => s < 90 ? `${Math.round(s)} seconds` : `${Math.round(s / 60)} minutes`, NAMES = { chatgpt: "ChatGPT", claude: "Claude", x: "Grok" }, WAYS = { watch: "watched", video_like: "liked", post_like: "liked", dm_sent: "sent to", dm_received: "from", ai_prompt: "asked about", visit: "opened", search: "searched", post: "posted", playlist_add: "saved", comment: "commented" };
const mark = a => logo({ youtube: "google", "google ai": "google", "play store": "google", maps: "google" }[a] ?? a, 18, a === "youtube" ? "watch" : undefined);

// What each search box is for, and what was typed into several of them.
const jobs = d => [d.jobs && part("Every box has its own job", `What you take to one app clearly more than to the others, from ${date(d.jobs.from)} on, when all of them already had data.`, el("div", { class: "jobs" }, d.jobs.apps.filter(x => x.topics.length).map(x => el("div", {}, el("h3", {}, mark(x.app), " ", app(x.app)), el("ul", {}, x.topics.map(([t, n, more]) => el("li", {}, link(t, () => about({ topic: t })), el("small", { class: "dim", text: `${more} times as much` })))), el("small", { class: "dim", text: `Out of ${num(x.n)} with a clear topic` }))))),
  d.everywhere.length > 0 && part("Typed into more than one", "The same words, letter for letter.", table(["You typed", "Into", "Days", "First", "Last"], d.everywhere.map(([t, apps, a, b, n]) => [link(t, () => about({ q: t })), apps.map(app).join(", "), n, link(date(a), () => openDay(a)), link(date(b), () => openDay(b))])))];

// One line per subject, from only searching on the left to only asking an AI on the right. The dot travels from the first year to the last.
function crossing(topics, years) {
  return el("div", {}, el("div", { class: "cross ends", "aria-hidden": "true" }, el("span"), el("div", {}, el("small", { text: "All Google" }), el("small", { text: "All AI" })), el("span")),
    reveal(el("div", { class: "crossing" }, topics.map((t, i) => hot(el("button", { type: "button", class: "cross", style: { "--a": t.share[0], "--b": t.share.at(-1), "--i": Math.min(i, 14) } }, el("span", { class: "name", text: t.topic }),
      el("div", { class: "way" }, el("i", { class: "path" }), t.share.slice(0, -1).map(s => s != null && el("i", { class: "was", style: { "--s": s } })), el("i", { class: "now" })), el("span", { class: "n", text: pct(t.share.at(-1)) })), t.topic, years.map((y, j) => [t.share[j] == null ? "too few" : pct(t.share[j]), String(y)]), () => about({ topic: t.topic }))))));
}

export async function asking() {
  const d = await get("asking"), t = d.topics; if (!t.length) return [head(d.jobs ? "Every box has its own job" : "Where you ask", "How your questions moved from searching to an AI needs both kinds of export, over more than one year."), jobs(d)];
  const up = t.find(x => x.days >= 100) ?? t[0], stay = [...t].sort((a, b) => a.share.at(-1) - b.share.at(-1))[0], w = d.twice, last = d.years.at(-1);
  return [head(`${up.topic}: ${pct(up.share[0])} to ${pct(up.share.at(-1))}`, `That is how much of it you took to an AI instead of a search box, in ${d.years[0]} and in ${last}. ${stay.topic} is still at ${pct(stay.share.at(-1))}.`),
    part("Every subject, on its way across", `Out of the days you looked something up about it. The big dot is ${last}, the small ones are the years before. A subject with few days can jump around.`, crossing(t, d.years)), jobs(d),
    w.n > 0 && [part("Asked twice", `You searched Google, then put the same question to an AI within half an hour. The usual wait was ${wait(w.wait)}. Matched by shared words, so a question you reworded is missed.`,
      stats([[num(w.n), "times, Google first"], [num(w.back), "times, the AI first"]]), w.years.length > 1 && columns(w.years.map(y => y[0]), [["Prompts that followed a search", "var(--data)", w.years.map(y => y[2])]], { unit: "percent", h: 220, pick: i => go("records", { kind: "ai_prompt", ...whole(w.years[i][0]) }) })),
      part("What that looked like", null, el("div", { class: "pairs" }, w.shown.map(s => el("article", {}, el("div", {}, el("small", {}, logo("google", 15), " Google"), el("p", {}, link(s.asked, () => about({ q: s.asked })))), el("button", { type: "button", class: "gap", text: wait(s.wait), title: "Open that day", onclick: () => openDay(s.day) }), el("div", {}, el("small", {}, logo(s.source, 15), ` ${NAMES[s.source] ?? s.source}, ${date(s.day)}`), el("p", { text: s.prompt }))))))]];
}

export async function taste() {
  const d = await get("taste"), t = d.tiktok, open = who => about({ who }); if (!d.n && !t) return [head("Shared taste", "This needs an Instagram or TikTok export with messages.")];
  const best = d.chats[0], f = d.feed;
  return [head(best ? `${best[0].replace(" (group)", "")} knows what you like` : "Shared taste", best ? `You liked ${num(best[1])} of the ${num(best[2])} posts from that chat. Across all your chats it's ${pct(d.liked / d.n)}.` : null),
    stats([[num(d.n), "Instagram posts sent to you"], [num(d.liked), "of them you liked"], [pct(d.after / Math.max(1, d.liked)), "of those after they arrived"], [num(d.several), "posts you sent to more than one chat"]]),
    d.chats.length > 0 && part("Whose posts you end up liking", "Chats with at least 50 posts. A like isn't the only sign that you enjoyed something.", bars(d.chats.map(([w, n, of]) => [`${w}, ${num(n)} of ${num(of)}`, [n / of], w]), { unit: "percent", names: ["liked"], pick: open })),
    f && part("Friends against the feed", `The same weeks, ${date(f.from)} to ${date(f.to)}. ${f.sent < 300 ? "Friends sent only a few posts then, so read it as a hint." : ""}`, bars([[`Instagram's picks, ${num(f.shown_liked)} of ${num(f.shown)}`, [f.shown_liked / Math.max(1, f.shown)], "feed"], [`Friends' posts, ${num(f.sent_liked)} of ${num(f.sent)}`, [f.sent_liked / Math.max(1, f.sent)], "sent"]], { unit: "percent", names: ["liked"], pick: k => k === "feed" ? go("algorithm") : go("records", { source: "instagram", kind: "dm_received", from: f.from, to: f.to }) })),
    d.crossed && part("The same thing, in two places", `${num(d.crossed.n)} videos and posts turned up in more than one of your services. ${d.crossed.came ? `${num(d.crossed.came)} reached you in a chat before you watched or liked them. ` : ""}${d.crossed.passed ? `You passed on ${num(d.crossed.passed)} after seeing them.` : ""}`,
      el("div", { class: "crossed" }, d.crossed.rows.map(r => el("article", {}, el("h3", {}, link(r.title, () => about({ q: r.title }), "link")), el("ol", {}, r.steps.map(([day, s, k, who]) => el("li", {}, logo(s, 18, k), el("span", {}, `${WAYS[k] ?? nice(k).toLowerCase()} `, k.startsWith("dm_") && link(who, () => open(who))), link(date(day), () => openDay(day)))))))),
      d.crossed.people.length > 1 && [el("h3", { text: "Who got there first" }), bars(d.crossed.people.map(([w, n]) => [w, [n], w]), { names: ["things you saw after they sent them"], pick: open })]),
    d.recent.length > 0 && part("The latest ones that landed", null, el("div", { class: "quotes" }, d.recent.map(r => el("blockquote", {}, el("p", { text: r.text || "No caption" }), el("small", { class: "dim" }, "From ", link(r.who, () => open(r.who)), r.by && [", posted by ", link(r.by, () => open(r.by))], ", ", link(date(r.day), () => openDay(r.day)), ", ", el("a", { class: "link soft", href: r.url, target: "_blank", rel: "noopener noreferrer", text: "open the post" })))))),
    d.stories.length > 0 && part("Whose stories you like, and how much you talk", "The same people, matched from username to chat.", table(["Person", "Story likes", "Messages"], d.stories.map(([w, n, m]) => [link(w, () => open(w)), n, m]))),
    t && part("TikToks passed on", `${t.wait == null ? "" : `You send one on ${wait(t.wait)} after watching it. `}You opened ${num(t.opened)} of the ${num(t.got)} your friends sent.`, t.people.length > 0 && bars(t.people.map(([w, n, of]) => [`${w}, ${num(n)} of ${num(of)}`, [n / of], w]), { unit: "percent", names: ["opened"], pick: open, max: 1 }))];
}
