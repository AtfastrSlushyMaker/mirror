// Travel: trips abroad, what you looked at on the map, and the places you wrote about.
import { columns } from "./charts.js";
import { photos } from "./icons.js";
import { chips, openDay } from "./life.js";
import { bars } from "./shapes.js";
import { date, el, get, go, head, link, note, num, part, stats } from "./ui.js";
import { also, lives, title } from "./watched.js";

const about = a => go("about", a), day = d => link(date(d), () => openDay(d));

export async function travel() {
  const d = await get("travel"); if (!d.home && !d.trips.length && !d.talk.length) return [head("Travel", "This needs a Google export with Maps activity, or a Facebook export with logins.")];
  const trip = t => el("article", { class: "journey" }, el("h3", {}, link([...t.cities, t.country].join(", "), () => about({ from: t.from, to: t.to }), "link")), el("p", {}, day(t.from), t.to !== t.from && [" to ", day(t.to)]),
    el("p", { class: "dim" }, "Last sign of you at home before it: ", t.left ? day(t.left) : "none", ". First one after: ", t.back ? day(t.back) : "none", ". The trip fits somewhere in between."), t.map.length > 0 && el("p", {}, "Open on your map around then: ", t.map.join("; ")),
    t.pace != null && note(`On those days you did ${num(t.pace)} times your usual amount across every service.`), t.photos.length > 0 && photos(t.photos),
    t.people.length > 0 && [el("p", { class: "dim", text: "Who you wrote to" }), el("div", { class: "row" }, chips(t.people.map(p => [p[0]]), who => about({ who })))], t.searches.length > 0 && [el("p", { class: "dim", text: "What you searched" }), el("div", { class: "row" }, chips(t.searches.map(q => [q]), q => about({ q })))]);
  return [title(d.told, "Travel"), stats([[num(d.been.length), "countries with a sign of you"], [num(d.countries), "countries opened on Maps"], d.trips.length > 0 && [num(d.trips.length), "trips abroad found"], d.near.length > 0 && [num(d.near.length), "times away from home, on the map", () => go("places")]].filter(Boolean)), also(d.told),
    d.trips.length > 0 && part("Abroad", "From your phone's position in Google searches and the country your account was opened in. A trip with neither is missing here, and a VPN can look like a trip.", d.trips.map(trip)),
    d.dream.length > 0 && part("Countries you open on the map", "By the number of different days, leaving out where you live. A check mark means there is a sign you were there.", bars(d.dream.map(([c, n]) => [d.been.includes(c) ? `${c} ✓` : c, [n], c]), { names: ["days"], pick: q => about({ q }) })),
    d.reach.length > 1 && part("How far you look", "The share of your Maps lookups more than 100 km from home, by year.", columns(d.reach.map(r => r[0]), [["Further than 100 km", "var(--data)", d.reach.map(r => r[2])]], { unit: "percent", h: 240, pick: i => go("records", { kind: "map_search", from: `${d.reach[i][0]}-01-01`, to: `${d.reach[i][0]}-12-31` }) })),
    d.talk.length > 0 && part("Places on your mind", "Cities and countries in your own messages, searches and prompts. The number is the days you wrote the name. A team or a shop with the same name counts too.", lives(d.talk, r => about({ q: r.name }), "days")),
    d.jumps[0] >= 20 && d.jumps[1] / d.jumps[0] > .1 && note(`Facebook also guesses a city for every login. Those are left out here: of ${num(d.jumps[0])} pairs of logins less than half an hour apart, ${num(d.jumps[1])} were in two different cities.`)];
}
