// Fitness: activity rings on a dial of days, workouts, distance, and what else the still and the active days held.
import { columns } from "./charts.js";
import { long, openDay } from "./life.js";
import { closest, inside, opening } from "./services.js";
import { bars } from "./shapes.js";
import { clock, date, el, get, go, head, link, month, note, num, part, SERIES, stats, svg, table, whole } from "./ui.js";
import { also, title } from "./watched.js";

const DATA = "var(--data)", RINGS = [["Move", 1, "kcal", "var(--messenger)", 74], ["Exercise", 3, "min", "var(--tiktok)", 58], ["Stand", 5, "hours", "var(--instagram)", 42]];
const time = m => m < 60 ? `${m} min` : `${Math.floor(m / 60)} h${m % 60 ? ` ${m % 60} min` : ""}`, met = r => RINGS.filter(([, i]) => r[i + 1] && r[i] >= r[i + 1]).length;

// Every day with the Watch is a line around the edge, longer the more rings were closed. The rings inside belong to the day it points at.
function rings(d) {
  const days = d.days, n = days.length, spot = i => [Math.sin(i / n * 2 * Math.PI), -Math.cos(i / n * 2 * Math.PI)], line = i => { const [x, y] = spot(i), r = 91 + 2.6 * met(days[i]); return `M${x * 89} ${y * 89}L${x * r} ${y * r}`; };
  const ticks = [0, 1, 2, 3].map(k => svg("path", { class: `tick k${k}`, d: days.map((r, i) => met(r) === k ? line(i) : "").join("") })), hand = svg("path", { class: "hand" });
  const arcs = RINGS.map(([, , , c, r]) => svg("circle", { class: "arc", r, pathLength: 100, transform: "rotate(-90)", style: { stroke: c } })), art = svg("svg", { viewBox: "-104 -104 208 208", "aria-hidden": "true" }, ticks, RINGS.map(([, , , c, r]) => svg("circle", { class: "bed", r, style: { stroke: c } })), arcs, hand);
  const best = days.reduce((a, b, i) => b[1] > days[a][1] ? i : a, 0);
  return opening("dayrings", art, { n, start: best, name: "Day", text: "Each line around the edge is a day with the Watch, the first one at the top. It is longer the more rings you closed. Turn the dial to move through them.",
    at: e => { const [x, y] = inside(art, e); return Math.min(n - 1, Math.floor((Math.atan2(x, -y) / (2 * Math.PI) + 1) % 1 * n)); },
    show: i => { RINGS.forEach(([, k], j) => { const goal = days[i][k + 1], part = goal ? Math.min(1, days[i][k] / goal) : 0; arcs[j].style.strokeDasharray = `${part * 100} 100`; arcs[j].classList.toggle("none", !part); }); const [x, y] = spot(i); hand.setAttribute("d", `M${x * 84} ${y * 84}L${x * 102} ${y * 102}`); },
    say: i => { const r = days[i], k = met(r); return [[el("h2", {}, link(long(r[0]), () => openDay(r[0]), "bare")), el("div", { class: "goals" }, RINGS.map(([name, at, unit, c]) => el("p", {}, el("i", { style: { background: c } }), el("b", { text: `${num(r[at])}` }), ` of ${num(r[at + 1])} ${unit}`, el("span", { class: "dim", text: name })))), el("p", { text: k === 3 ? "All three rings closed." : k ? `${k} of 3 rings closed.` : "No ring closed." })], `${date(r[0])}, ${RINGS.map(([name, at, unit]) => `${name} ${r[at]} of ${r[at + 1]} ${unit}`).join(", ")}`]; } });
}

export async function fitness() {
  const d = await get("fitness"); if (!d.n) return [head("Fitness", "This needs steps or workouts, from Apple Health or a Google export with Fit in it. The Connect page says how to get them.")];
  const months = [...new Set(d.workouts.map(w => w.day.slice(0, 7)))].sort(), every = []; if (months.length) for (let [y, m] = months[0].split("-").map(Number); ;) { const k = `${y}-${String(m).padStart(2, "0")}`; every.push(k); if (k >= months.at(-1)) break; if (++m > 12) { m = 1; y++; } }
  const top = d.kinds.slice(0, d.kinds.length > 5 ? 4 : 5).map(k => k.kind), count = (m, fits) => d.workouts.filter(w => w.day.startsWith(m) && fits(w.kind)).length, series = top.map((k, i) => [k, SERIES[i], every.map(m => count(m, x => x === k))]); if (d.kinds.length > 5) series.push(["Others", SERIES[5], every.map(m => count(m, x => !top.includes(x)))]);
  const apart = d.beside.filter(x => x.sure).slice(0, 3), hours = h => time(Math.round(h * 60));
  return [title(d.told, "Fitness"), stats([d.km > 0 && [`${num(d.km)} km`, "walked and run"], d.best && [num(d.best[1]), "steps on your best day", () => openDay(d.best[0])], d.workouts.length > 0 && [num(d.workouts.length), "workouts", () => go("records", { kind: "workout" })], d.rings?.full > 0 && [num(d.rings.full), "days with every ring closed"]].filter(Boolean)), d.rings?.days.length > 1 && rings(d.rings), also(d.told),
    apart.length > 0 && part("Still days and active days", "The quarter of your days with the fewest steps next to the quarter with the most. Each day is compared with the same weekday in the weeks around it, and only clear differences are shown. An hour counts when anything of it happened in it.", el("div", { class: "three-up" }, apart.map(x => el("div", {}, el("h3", { text: x.what[0].toUpperCase() + x.what.slice(1) }), bars([["Still", [Math.round(x.still * 10) / 10]], ["Active", [Math.round(x.active * 10) / 10]]], { names: ["hours of the day"] }))))),
    d.workouts.length > 0 && part("Your workouts", null, every.length > 1 && columns(every, series, { pick: i => go("records", { kind: "workout", ...month(every[i]) }) }), table(["Workout", "Times", "In total", "Distance", "Longest"], d.kinds.map(k => [link(k.kind, () => go("records", { kind: "workout", q: k.kind })), k.n, time(k.minutes), k.km ? `${num(k.km)} km` : "", link(`${k.best.km ? `${k.best.km} km, ` : ""}${time(k.best.minutes)}`, () => openDay(k.best.day))]))),
    d.after && !d.after.sure && note(`There is no clear difference in when your phone goes quiet after a workout. ${num(d.after.n)} nights were compared.`),
    el("div", { class: "two" }, d.years.length > 1 && part("A usual day, year by year", "Steps on the middle day of each year. Days without a measurement are left out.", columns(d.years.map(y => y.year), [["Steps", DATA, d.years.map(y => y.typical)]], { pick: i => go("about", whole(d.years[i].year)) })), d.week.length > 0 && part("A usual week", "Steps on the middle day of each weekday.", bars(d.week.map(([k, v]) => [k, [v]]), { names: ["steps"] }))),
    d.nights && part("Nights on record", null, el("p", { text: `${num(d.nights.n)} nights were recorded as time in bed or asleep, usually ${time(d.nights.minutes)}, from ${clock(d.nights.from % 24)} to ${clock(d.nights.to % 24)}.` }), d.nights.both > 9 && note(`On ${num(d.nights.both)} of them the Sleep page has an estimate from your phone too. It starts ${Math.abs(d.nights.off) < 5 ? "at about the same time" : `${time(Math.abs(d.nights.off))} ${d.nights.off > 0 ? "later" : "earlier"}`}.`), link("Open the Sleep page", () => go("sleep"))),
    note("When two devices or services counted the same walk, only the higher count is used.")];
}
