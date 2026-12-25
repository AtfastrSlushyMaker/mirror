// Counting, reading and asking: Explore, Body and time, Records, SQL.
import { columns, lines } from "./charts.js";
import { logo } from "./icons.js";
import { bars } from "./shapes.js";
import { args, count, date, el, get, go, head, link, nice, note, num, part, pct, SERIES, stain, stats, table, words, whole } from "./ui.js";

const DAYS = ["Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays"];
const BY = ["year", "month", "weekday", "hour", "topic", "kind", "source", "who", "text"], TIME = ["year", "month", "weekday", "hour"], LABEL = { source: "Service", who: "Person or channel", text: "Exact text" };
let opts; const options = async () => opts ??= await get("options");

function filterForm(extra, run) {
  const any = ["", "Any"], had = args();
  const field = (name, label, choices, value) => {
    if (!choices) { const i = el("input", { name, type: name === "q" ? "search" : "date" }); i.value = had[name] ?? ""; return el("label", {}, label, i); }
    return el("label", {}, label, el("select", { name }, choices.map(c => { const [v, t] = Array.isArray(c) ? c : [c, LABEL[c] ?? nice(c)], o = el("option", { value: v, text: t }); o.selected = v === (had[name] ?? value); return o; })));
  };
  const f = el("form", { class: "sift", onsubmit: e => { e.preventDefault(); run(); }, onchange: () => run() }, extra.map(x => field(...x)), field("source", "Service", [any, ...opts.sources]), field("kind", "Kind", [any, ...opts.kinds]), field("topic", "Topic", [any, ...opts.topics]),
    field("q", "Contains"), field("from", "From"), field("to", "To"), el("button", { class: "go", text: "Apply" }));
  // What a click brought along and the form has no field for: a person, an hour, a day, a place. Each shows as a chip that can be taken off.
  const kept = Object.fromEntries(Object.entries(had).filter(([k]) => !f.elements[k])), told = { who: v => v, day: date, hour: v => `${String(v).padStart(2, "0")}:00`, wd: v => DAYS[v], night: () => "Midnight to 05:00", url: v => v, lat: () => "This place" };
  const chips = el("div", { class: "bar" }, Object.keys(kept).filter(k => told[k]).map(k => el("button", { type: "button", class: "chip", title: "Remove this filter", text: `${told[k](kept[k])} ×`, onclick: e => { delete kept[k]; if (k === "lat") delete kept.lng; e.target.remove(); run(); } })));
  return [el("div", {}, chips, f), () => ({ ...kept, ...Object.fromEntries([...new FormData(f)].filter(([, v]) => v)) })];
}

export async function explore() {
  await options(); const out = el("div"); let turn = 0;
  const [form, chosen] = filterForm([["by", "Count by", BY, "year"], ["split", "Split by", [["", "Nothing"], ...BY.slice(0, 7)], "source"]], run);
  async function run() {
    const t = ++turn, a = chosen(), d = await get("explore", a); if (t !== turn) return;
    const { by, split, ...rest } = a, names = d.split.length ? d.split : ["records"], colour = (n, i) => split === "source" ? stain(n) : names.length > 1 ? SERIES[i] : "var(--data)", label = k => ["kind", "source"].includes(by) ? nice(k) : k;
    const open = k => { const span = by === "year" ? { from: `${k}-01-01`, to: `${k}-12-31` } : by === "month" ? { from: `${k}-01`, to: `${k}-31` } : null; if (span) go("records", { ...rest, ...span }); else if (["kind", "source"].includes(by)) go("records", { ...rest, [by]: k }); else go("about", { ...rest, [by === "text" ? "q" : by]: k }); };
    const series = names.map((n, i) => [nice(n), colour(n, i), d.rows.map(r => d.split.length ? r.parts[i] : r.n)]);
    out.replaceChildren(stats([[num(d.total), "records"], [num(d.groups), d.groups === d.rows.length ? "groups" : `groups, ${d.rows.length} biggest shown`]]), !d.rows.length ? note("Nothing matches. Try fewer filters.")
      : TIME.includes(by) ? columns(d.rows.map(r => r.key), series, { h: 380, pick: ["year", "month"].includes(by) ? i => open(d.rows[i].key) : i => go("records", { ...rest, [by === "hour" ? "hour" : "wd"]: by === "hour" ? +d.rows[i].key.slice(0, 2) : ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"].indexOf(d.rows[i].key) }) })
      : bars(d.rows.map(r => [label(r.key), d.split.length ? r.parts : [r.n], r.key]), { names: series.map(s => s[0]), colours: series.map(s => s[1]), pick: open }));
  }
  await run();
  return [head("Explore", "Count anything by anything. A record with two topics counts under both.", "tool"), form, out];
}

// The same thing many times in a row is one line that opens.
const fold = rows => rows.reduce((out, r) => { const last = out.at(-1), same = last && r.slice(1).every((v, i) => v === last[0][i + 1]); same ? last.push(r) : out.push([r]); return out; }, []).flatMap(run => run.length > 2 ? [run] : run.map(r => [r]));

export async function records() {
  await options(); const out = el("div", { role: "region", "aria-label": "Records", tabindex: -1 }), PAGE = 50; let starts = [0], turn = 0;   // where this page and each newer one began
  const [form, chosen] = filterForm([], () => { starts = [0]; return run(); }), at = when => link(when.slice(0, 16), () => go("day", { day: when.slice(0, 10) }));
  const row = run => { const [when, s, k, who, text, url] = run[0]; return el("article", {}, el("time", {}, at(when)), el("div", {}, el("small", {}, logo(s, 16, k), " ", nice(k), who && [", ", link(who, () => go("about", { who }))], /^https?:/.test(url) && [", ", el("a", { class: "link soft", href: url, target: "_blank", rel: "noopener noreferrer", text: "open the original" })]), words(k, text),
    run.length > 1 && el("details", { class: "again" }, el("summary", { text: `${num(run.length)} times in a row, since ${run.at(-1)[0].slice(0, 16)}` }), el("p", {}, run.map(r => el("time", {}, at(r[0]))))))); };
  async function run(moved) {
    const t = ++turn, a = chosen(); let next = starts.at(-1), total = 0, rows = [], runs = [];
    do { const d = await get("records", { ...a, page: next }); if (t !== turn) return; total = d.total; rows = rows.concat(d.rows); runs = fold(rows); next++; } while (runs.length < PAGE / 2 && next * PAGE < total && next - starts.at(-1) < 10);   // a run of hundreds shouldn't fill page after page
    const step = (text, move) => el("button", { type: "button", class: "go", text, onclick: () => { move(); run(true); } });
    out.replaceChildren(note(`${num(total)} records, newest first.`), runs.length ? el("div", { class: "log" }, runs.map(row)) : note("Nothing matches. Try fewer filters."),
      el("div", { class: "more" }, starts.length > 1 && step("Newer", () => starts.pop()), next * PAGE < total && step("Older", () => starts.push(next))));
    if (moved) { scrollTo(0, 0); out.focus({ preventScroll: true }); }
  }
  await run();
  return [head("Records", "Read and search everything, one record at a time.", "tool"), form, out];
}

export { body } from "./habits.js";
