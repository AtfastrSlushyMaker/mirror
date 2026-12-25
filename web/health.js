// Apple Health: one beat for every week. Up is how much you walked, down is how much you exercised.
import { lines } from "./charts.js";
import { openDay } from "./life.js";
import { opening } from "./services.js";
import { bars, dial } from "./shapes.js";
import { date, el, get, go, head, link, month, nice, num, part, pct, stats, svg, table } from "./ui.js";
import { also, title } from "./watched.js";

const RINGS = [["Move", "var(--messenger)"], ["Exercise", "var(--tiktok)"], ["Stand", "var(--instagram)"]];
const time = m => m < 60 ? `${num(m)} min` : `${num(Math.floor(m / 60))} h${m % 60 ? ` ${Math.round(m % 60)} min` : ""}`, many = (n, one) => `${num(n)} ${one}${n === 1 ? "" : "s"}`;

function pulse(d) {
  const W = 900, H = 420, mid = 285, n = d.weeks.length, step = W / n, up = Math.max(...d.weeks.map(w => w[2])) || 1, down = Math.max(...d.weeks.map(w => w[5])) || 1, x = i => (i + .5) * step;
  const beat = ([, , walked, , , moved], i) => { const c = x(i), s = step; return `L${c - s * .3} ${mid}L${c - s * .08} ${mid - walked / up * 255}L${c + s * .16} ${mid + moved / down * 85}L${c + s * .34} ${mid}`; };
  const all = `M0 ${mid}${d.weeks.map(beat).join("")}L${W} ${mid}`, now = svg("path", { class: "now" }), hand = svg("line", { class: "hand", y1: 10, y2: H - 40 }), years = d.weeks.map((w, i) => [i, w[0].slice(0, 4)]).filter(([, y], i, a) => !i || y !== a[i - 1][1]).filter(([i], k, a) => k + 1 === a.length || x(a[k + 1][0]) - x(i) > 60);
  const art = svg("svg", { viewBox: `0 0 ${W} ${H}`, "aria-hidden": "true" }, svg("rect", { width: W, height: H, fill: "transparent" }), svg("path", { class: "trace", d: all, pathLength: 1 }), hand, now, years.map(([i, y]) => svg("text", { x: Math.min(W - 44, x(i)), y: H - 8, text: y }))), unit = d.beat === "steps" ? "steps" : "metres";
  return opening("pulse", art, { n, start: d.weeks.reduce((a, w, i) => w[2] > d.weeks[a][2] ? i : a, 0), name: "Week", text: `One beat for every week, not your heart rate. It rises with your ${unit} a day${d.weeks.some(w => w[5]) ? " and dips with your minutes of exercise" : ""}. A flat line means nothing was measured.`,
    at: e => { const b = art.getBoundingClientRect(); return Math.floor((e.clientX - b.left) / b.width * n); },
    show: i => { hand.setAttribute("x1", x(i)); hand.setAttribute("x2", x(i)); now.setAttribute("d", `M${x(i) - step / 2} ${mid}${beat(d.weeks[i], i)}`); },
    say: i => { const [day, seen, walked, km, floors, moved, sport, full] = d.weeks[i], more = [km && `${num(km)} km on foot`, floors && many(floors, "floor"), moved && `${time(moved)} of exercise`, sport && many(sport, "workout"), full && `every ring closed on ${many(full, "day")}`].filter(Boolean);
      return [[el("h2", {}, link(`Week of ${date(day)}`, () => openDay(day), "bare")), el("p", { class: "much", text: seen ? `${num(walked)} ${unit} a day` : "No walking measured" }), ...more.map(text => el("p", { text }))], `Week of ${date(day)}, ${seen ? `${num(walked)} ${unit} a day` : "nothing measured"}`]; } });
}

export async function health() {
  const d = await get("health"); if (!d.n) return [head("Apple Health", "No Apple Health export yet. The Connect page says how to get one.")]; const r = d.rings;
  return [title(d.told, `${num(d.n)} days in Apple Health`), stats([d.steps > 0 && [num(d.steps), "steps"], d.km > 0 && [`${num(d.km)} km`, "on foot"], d.floors > 0 && [num(d.floors), "floors climbed"], d.workouts > 0 && [num(d.workouts), "workouts", () => go("records", { source: "health", kind: "workout" })], r && [num(r.days), "days with the Watch", () => go("fitness")]].filter(Boolean)),
    d.weeks.length > 3 && pulse(d), also(d.told),
    r?.months.length > 2 && part("How often each ring closed", `The share of days with the Watch, month by month. Over all ${num(r.days)} days it was ${RINGS.map(([k], i) => `${pct(r.share[i])} for ${k}`).join(", ")}.`, lines(r.months.map(m => m[0]), RINGS.map(([k, c], i) => [k, c, r.months.map(m => m[i + 1])]), { unit: "percent", pick: i => go("records", { source: "health", ...month(r.months[i][0]) }) }), r.goals.length > 0 && el("p", { class: "dim", text: `Your goals changed: ${r.goals.map(([k, day, v]) => `${k} ${num(v)} from ${date(day)}`).join(", ")}.` })),
    el("div", { class: "two" }, r && part("Longest run of each ring", "Days in a row with it closed.", bars(RINGS.map(([k], i) => [k, [r.streak[i][0]]]), { names: ["days"] })), d.workouts > 9 && part("When you work out", "Midnight at the top. Each ring is a day, Monday inside. Click an hour to read it.", dial(d.heat, { source: "health" }))),
    d.held.length > 0 && part("What the export holds", "Mirror only takes movement, workouts and sleep times. Heart rate, medication and medical records stay in the file, unread.", table(["Measurement", "Days", "First", "Last", "Record"], d.held.map(([k, n, a, b, , day, top]) => [nice(k), n, date(a), date(b), link(`${num(Math.round(top))} on ${date(day)}`, () => openDay(day))]))),
    el("p", {}, link("Rings day by day, and your workouts", () => go("fitness"))), el("p", {}, link("What goes together with your days", () => go("body")))];
}
