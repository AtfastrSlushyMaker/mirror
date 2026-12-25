// Group chats, and what Facebook holds besides them. Titles are findings the server ranked for this person.
import { columns } from "./charts.js";
import { openDay } from "./life.js";
import { few, jumps } from "./nav.js";
import { bars } from "./shapes.js";
import { also as fit, date, el, go, get, head, link, more, note, num, part, pct, stats, svg, table, whole } from "./ui.js";
import { beside, chips, twin } from "./people.js";
import { opening } from "./services.js";
import { also, lives, title } from "./watched.js";

const about = a => go("about", a), who = w => about({ who: w }), day = d => link(date(d), () => openDay(d)), person = w => w === "You" || !w ? w || "Someone" : link(w, () => who(w));

export async function groups() {
  const d = await get("groups"); if (!d.n) return [head("Groups", "This needs a Facebook, Messenger, Instagram or TikTok export with group chats.")];
  const top = [title(d.told, "Groups"), stats([[num(d.n), "group chats"], [num(d.total), "messages in them"], [pct(d.sent / d.total), "written by you"], d.nick > 0 && [num(d.nick), "nicknames given"]].filter(Boolean)), also(d.told)], body = [
    d.rings.length > 0 && part("The same people, a new chat", "Chats where mostly the same people talk about as much. Click one to open it.", few(d.rings, list => list.map(r => el("div", { class: "passers" }, r.map((g, i) => [i > 0 && el("span", { class: "dim", "aria-hidden": "true", text: "then" }), el("button", { type: "button", class: "hop", onclick: () => who(g.who) }, el("b", { class: "name", text: g.name }), el("span", { class: "dim", text: `${date(g.first.slice(0, 7))} to ${date(g.last.slice(0, 7))}` }), el("span", {}, el("b", { class: "tick", text: num(g.n) }), " messages"))]))))),
    d.rows.length > 0 && part("How long each group lived", "Your biggest groups, oldest first. The number is every message in it.", lives(d.rows, r => who(r.who), "messages")),
    d.roles.length > 0 && part("Who does what", "What someone does more than the others in the same groups, after counting how much everyone talks there.", few(d.roles, list => el("ul", { class: "roles" }, list.map(([t, text, w, n, x]) => el("li", {}, note(t), el("b", {}, person(w)), el("p", { class: "dim", text: `${num(n)} times, ${x} times what you'd expect: ${text}.` })))), 4)),
    d.fun.length > 0 && part("Who laughs at whom", "Laughing reactions for every 100 messages, so talking a lot doesn't win by itself. Only your messages while they were in the chat count.", twin(d.fun.map(f => [f.who, [f.they, f.you], f.who]), { names: ["They laugh at you", "You laugh at them"], pick: who })),
    d.best.length > 0 && part("What made the most people laugh", "Your own messages, by how many different people laughed.", few(d.best, list => fit(list.map(([x, g, text, n]) => el("article", {}, el("h3", { dir: "auto", text }), el("p", { class: "dim" }, `${num(n)} people, ${g}, `, day(x))))))),
    d.quick.length > 0 && part("Who answers you", "The first to speak within five minutes of you, against how much they talk anyway. Above 1 means they answer you more than chance.", table(["Person", "Answered you", "Times the expected"], d.quick.map(([w, n, x]) => [person(w), n, x]))),
    d.carry.length > 0 && part("Who carries each group", null, table(["Group", "Messages", "People talking", "You", "Loudest besides you", "Their share"], d.carry.map(([g, w, n, k, me, top, x]) => [link(g, () => who(w)), n, k, pct(me), person(top), pct(x)]))),
    d.yours.length > 0 && part("Names they gave you", "Newest first.", few(d.yours, list => fit(list.map(([x, name, by, g]) => el("article", {}, el("h3", { dir: "auto", text: name }), el("p", { class: "dim" }, by === "You" ? "Your own choice" : person(by), `, ${g}, `, day(x))))))),
    d.given.length > 0 && part("Most renamed", "The latest nicknames of the people whose name changed most.", few(d.given, list => fit(list.map(([w, n, v]) => el("article", {}, el("h3", {}, person(w)), el("p", { class: "dim", text: `${num(n)} nicknames` }), few(v, list => list.map(([, name]) => el("p", { dir: "auto", text: name }))))))))];
  return [top, jumps(body), body];
}

export async function facebook() {
  const d = await get("facebook"); if (!d.n) return [head("Facebook", "Nothing from Facebook yet. The Connect page says how to ask for your export.")];
  const list = (rows, unit) => bars(rows.map(([w, n]) => [w, [n], w]), { names: [unit], pick: who }), both = (...x) => el("div", { class: "two" }, ...x);
  return [title(d.told, "Facebook"), stats([[num(d.friends), "friends"], [num(d.never), "never messaged"], [num(d.count.post_like ?? 0), "reactions to posts", () => go("records", { source: "facebook", kind: "post_like" })], [num(d.advertisers), "advertisers with your details"]]), d.rings && rings(d.rings), also(d.told.slice(0, 5)),
    d.years.length > 1 && part("When you became friends", "Only people who are still friends today.", columns(d.years.map(x => x[0]), [["New friends", "var(--data)", d.years.map(x => x[1])]], { h: 240, pick: i => go("records", { source: "facebook", kind: "friend", ...whole(d.years[i][0]) }) })),
    d.old.length > 0 && part("Oldest friends you still write to", null, table(["Friend", "Friends since", "First message"], d.old.map(([w, x, y]) => [person(w), day(x), y ? day(y) : ""]))),
    both(d.likes.length > 0 && part("Whose posts you react to", null, list(d.likes, "reactions")), d.comments.length > 0 && part("Whose posts you comment on", null, list(d.comments, "comments"))),
    d.apps.length > 1 && part("Apps you logged into with Facebook", "By the year you added them.", columns(d.apps.map(x => x[0]), [["Apps added", "var(--data)", d.apps.map(x => x[1])]], { h: 220, pick: i => go("records", { source: "facebook", kind: "app_login", ...whole(d.apps[i][0]) }) })),
    both(d.groups.length > 0 && part("Groups and events you open", null, list(d.groups, "visits")), d.app_posts.length > 0 && part("Games and apps that posted for you", null, list(d.app_posts, "posts"))),
    both(d.poked.length > 0 && part("Pokes", null, bars(d.poked.map(([w, a, b]) => [w, [a, b], w]), { names: ["You poked", "They poked"], colours: ["var(--messenger)", "var(--rest)"], pick: who })), d.tellers.length > 0 && part("Who told Facebook about you", "Companies and apps that reported something you did outside Facebook.", table(["Company", "Reports", "Last"], d.tellers.map(([w, n, x]) => [person(w), n, day(x)])))),
    d.page_likes.length > 1 && part("Pages you liked", null, columns(d.page_likes.map(x => x[0]), [["Pages", "var(--data)", d.page_likes.map(x => x[1])]], { h: 220, pick: i => go("records", { source: "facebook", kind: "page_like", ...whole(d.page_likes[i][0]) }) })),
    d.cities.length > 0 && part("Where Facebook thought you were", "Worked out by Facebook from the internet connection, so it is often the next city over.", table(["City", "Days", "First", "Last"], d.cities.map(([c, n, x, y]) => [c, n, day(x), day(y)]))),
    d.interests.length > 0 && part("What it tells advertisers you like", "Click one with a trace to see where it comes from.", chips(d.traced.slice(0, 40).map(t => [t]), ([q]) => go("about", { q: q.replace(/ \(.*\)$/, "") })), d.untraced.length > 0 && el("details", {}, el("summary", { text: `${num(d.untraced.length)} without a trace in your data` }), el("p", { class: "dim", text: d.untraced.join(", ") }))),
    beside(d.beside, "facebook", "Facebook"),
    d.contacts.length > 0 && part("Your contacts", `${num(d.contacts.length)} people from your address book that Instagram passed on to Facebook.`, more(["Name", "Contact"], d.contacts))];
}

// Everyone you are friends with, as rings of a tree: the first ones in the middle, a circle for every year. A bigger dot had more messages, an empty one never had any.
function rings(rows) {
  const S = 640, C = S / 2, at = d => +d.slice(0, 4) + (+d.slice(5, 7) - 1) / 12 + +d.slice(8) / 372, from = Math.floor(at(rows[0][1])), to = at(rows.at(-1)[1]), far = t => 34 + (C - 52) * (t - from) / Math.max(1, to - from), most = Math.max(1, ...rows.map(r => r[2])), dots = rows.map(([, d, n], i) => { const a = i * 2.39996, r = far(at(d)); return [C + r * Math.cos(a), C + r * Math.sin(a), n ? 4 + 13 * Math.sqrt(n / most) : 3.2]; });
  const years = Array.from({ length: Math.floor(to) - from + 1 }, (_, i) => from + i), every = Math.ceil(years.length / 6), on = svg("circle", { fill: "none", stroke: "var(--ink)", "stroke-width": 3 });
  const art = svg("svg", { viewBox: `0 0 ${S} ${S}`, "aria-hidden": "true" }, years.map(y => svg("circle", { cx: C, cy: C, r: far(y), fill: "none", stroke: "var(--ink)", "stroke-opacity": .12 })), dots.map(([x, y, r], i) => svg("circle", { cx: x, cy: y, r, ...(rows[i][2] ? { fill: "var(--facebook)", opacity: .75 } : { fill: "none", stroke: "var(--facebook)", "stroke-opacity": .7 }) })), years.filter((_, i) => i % every === 0).map(y => svg("text", { x: C, y: C - far(y) + 5, "text-anchor": "middle", style: { "font-size": "16px", "paint-order": "stroke", stroke: "var(--bg)", "stroke-width": 5 }, text: y })), on);
  const never = rows.filter(r => !r[2]).length; return opening("rings", art, { n: rows.length, start: rows.reduce((b, r, i) => r[2] > rows[b][2] ? i : b, 0), name: "Friend", text: `${num(rows.length)} friends in the order you added them, the first in the middle and one circle for each year. A bigger dot had more private messages, on any service in here. ${never ? `The ${num(never)} empty ones had none, though you may have met in a group.` : ""}`,
    at: e => { const b = art.getBoundingClientRect(), x = (e.clientX - b.left) / b.width * S, y = (e.clientY - b.top) / b.height * S; let best = null, m = 40 ** 2; dots.forEach(([a, z], i) => { const q = (a - x) ** 2 + (z - y) ** 2; if (q < m) { m = q; best = i; } }); return best; },
    show: i => { const [x, y, r] = dots[i]; on.setAttribute("cx", x); on.setAttribute("cy", y); on.setAttribute("r", r + 5); },
    say: i => { const [w, d, n] = rows[i]; return [[el("h2", {}, person(w)), el("p", { class: "much" }, `Friend ${num(i + 1)}, since `, day(d)), el("p", { text: n ? `${num(n)} ${n === 1 ? "private message" : "private messages"} between you.` : "No private messages in here." })], `${w}, friends since ${date(d)}`]; } });
}
