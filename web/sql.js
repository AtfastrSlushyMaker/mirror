// The SQL page: ready questions, a builder that writes SQL, an editor that helps, and answers you can click. sqlpage.py answers.
import { columns, lines } from "./charts.js";
import { bars } from "./shapes.js";
import { args, date, el, get, go, head, link, nice, note, num, SERIES, stain, table, tally, untip } from "./ui.js";

const kept = k => { try { return JSON.parse(localStorage.getItem(k)) ?? []; } catch { return []; } }, keep = (k, v) => { try { localStorage.setItem(k, JSON.stringify(v)); } catch { /* a private window forgets, the page still works */ } };
const KEYWORDS = "select from where group by order having limit offset join left inner cross on as and or not in like between is null case when then else end distinct with recursive union all except intersect asc desc exists over partition escape cast filter materialized values glob using".split(" "), AFTER = new Set(["from", "join"]);
const WORD = /(\s+|--[^\n]*|\/\*[\s\S]*?(?:\*\/|$))|('(?:[^']|'')*'?|"(?:[^"]|"")*"?|`[^`]*`?|\[[^\]]*\]?)|([\p{L}_][\p{L}\p{N}_]*)|(\d[\w.]*)|([\s\S])/gu;   // the same rules as sqlpage.py
const FULL = /^\d{4}-\d\d-\d\d$/, MONTH = /^\d{4}-\d\d$/, DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], WEEKDAY = "substr('MonTueWedThuFriSatSun', wd * 3 + 1, 3)";
const lit = s => "'" + String(s).replaceAll("'", "''") + "'", same = (a, b) => a.trim() === b.trim(), clip = (s, n) => s.length > n ? s.slice(0, n - 1) + "…" : s;
let facts, last = null, serial = 0;   // last: the newest answer, so coming back from a day or a person shows it again

// ---- The editor: a see-through textarea over a colored copy of its text, so typing, undo, selection and screen readers are the browser's own.
function tokens(q) {
  const out = []; let m, prior = ""; WORD.lastIndex = 0;
  while ((m = WORD.exec(q))) {
    const w = m[0].toLowerCase(), next = q.slice(WORD.lastIndex);
    out.push([m[0], m[1] ? /^\s/.test(m[1]) ? "" : "note" : m[2] ? "text" : m[3] ? KEYWORDS.includes(w) ? "word" : /^\s*\(/.test(next.slice(0, 20)) ? "does" : w in facts.columns && (AFTER.has(prior) || q[WORD.lastIndex] === ".") ? "table" : "" : m[4] ? "num" : "", m.index]); if (!m[1]) prior = w;
  }
  return out;
}

function editor(run, changed) {
  let wrong = null, free = false, list = [], pick = 0, from = 0;
  const box = el("textarea", { wrap: "off", spellcheck: "false", autocapitalize: "off", autocomplete: "off", "aria-label": "Your question in SQL", "aria-describedby": "sqlkeys", "aria-autocomplete": "list", "aria-controls": "sqlwords" });
  const layer = el("pre", { "aria-hidden": "true" }), rule = el("span", { class: "measure", "aria-hidden": "true" }), rows = el("pre", { class: "rows", "aria-hidden": "true" }), popup = el("div", { id: "sqlwords", role: "listbox", "aria-label": "Suggestions", hidden: "" });
  const put = (text, a = box.selectionStart, b = box.selectionEnd) => { box.focus(); box.setSelectionRange(a, b); if (!document.execCommand(text ? "insertText" : "delete", false, text)) { box.setRangeText(text, a, b, "end"); box.dispatchEvent(new Event("input")); } };   // this way Ctrl+Z still works
  const paint = () => {
    const q = box.value, bad = wrong ? q.slice(0, wrong[0]).split("\n").length : 0;
    layer.replaceChildren(...tokens(q).flatMap(([t, kind, at]) => {
      const cuts = wrong ? [0, ...wrong.map(x => Math.max(0, Math.min(t.length, x - at))), t.length] : [0, t.length];
      return cuts.slice(1).map((b, i) => b > cuts[i] && el("span", { class: [kind, wrong && i === 1 && "wrong"].filter(Boolean).join(" ") || null, text: t.slice(cuts[i], b) })).filter(Boolean);
    }), "\n");
    const n = q.split("\n").length; rows.replaceChildren(...Array.from({ length: n }, (_, i) => el("span", { class: i + 1 === bad ? "bad" : null, text: `${i + 1}\n` }))); box.style.height = `calc(${Math.max(5, n)} * var(--row) + 34px)`;
  };
  const place = () => { popup.style.left = Math.max(0, Math.min(8 + rule.offsetWidth - box.scrollLeft, box.clientWidth - popup.offsetWidth)) + "px"; };   // under the word being typed, also when the line has scrolled
  const close = () => { list = []; popup.hidden = true; box.removeAttribute("aria-activedescendant"); };
  const choose = i => { pick = (i + list.length) % list.length; [...popup.children].forEach((o, k) => o.setAttribute("aria-selected", k === pick)); popup.children[pick].scrollIntoView({ block: "nearest" }); box.setAttribute("aria-activedescendant", popup.children[pick].id); };
  const accept = i => { const [text] = list[i], end = box.selectionStart; close(); put(text, from, end); close(); };
  // What could come next: values inside quotes, tables after FROM, columns after "table.", and otherwise anything that fits.
  function suggest(asked) {
    const at = box.selectionStart, all = tokens(box.value), now = all.findIndex(([t, , i]) => i < at && i + t.length >= at), here = all[now]; close();
    if (at !== box.selectionEnd || here?.[1] === "note") return;
    const before = all.slice(0, Math.max(0, here && (here[1] || /\w/.test(here[0])) ? now : now + 1)).filter(([t, k]) => t.trim() && k !== "note").map(x => x[0].toLowerCase()), used = all.filter((x, i) => x[1] === "table" && all.slice(0, i).findLast(y => y[0].trim())?.[0].toLowerCase().match(/^(from|join|,)$/)).map(x => x[0].toLowerCase());
    let typed = "", options = [];
    if (here?.[1] === "text" && here[0][0] === "'") {
      if (at === here[2] + here[0].length && here[0].length > 1 && here[0].endsWith("'")) return;   // the quote is already closed
      const about = before.findLast(w => w in facts.values); typed = box.value.slice(here[2] + 1, at); from = here[2] + 1; const shut = box.value[at] === "'" ? "" : "'";
      options = (facts.values[about] ?? []).map(([v, n]) => [String(v).replaceAll("'", "''") + shut, num(n), String(v)]);
    } else {
      typed = /[\p{L}_][\p{L}\p{N}_]*$/u.exec(box.value.slice(0, at))?.[0] ?? ""; from = at - typed.length; if (!typed && !asked && box.value[at - 1] !== ".") return;
      const cols = t => Object.entries(facts.columns[t] ?? {}).map(([c, [, about]]) => [c, about, c]), tables = facts.tables.map(t => [t.name, t.text, t.name]), prior = before.at(-1);
      if (prior === ".") options = cols(before.at(-2)); else if (AFTER.has(prior)) options = tables;
      else { const mine = (used.length ? [...new Set(used)] : ["rec"]).flatMap(cols); options = [...mine, ...tables, ...KEYWORDS.map(k => [k, "", k]), ...facts.functions.map(f => [f, "function", f])]; }
    }
    const t = typed.toLowerCase(), low = o => o[2].toLowerCase(), seen = new Set(); if (options.some(o => low(o) === t) && !asked) return;
    list = [...options.filter(o => low(o).startsWith(t)), ...(t.length > 1 ? options.filter(o => !low(o).startsWith(t) && low(o).includes(t)) : [])].filter(o => !seen.has(o[2]) && seen.add(o[2])).slice(0, 40); if (!list.length) return;
    popup.replaceChildren(...list.map(([, about, v], i) => el("div", { id: `sqlword${i}`, role: "option", onpointerdown: e => { e.preventDefault(); accept(i); } }, el("b", { text: v }), el("span", { text: about }))));
    rule.textContent = box.value.slice(from ? box.value.lastIndexOf("\n", from - 1) + 1 : 0, from); popup.hidden = false; place(); popup.style.top = `calc(${box.value.slice(0, from).split("\n").length} * var(--row) + 18px)`; choose(0);
  }
  function indent(back) {
    const a = box.selectionStart, b = box.selectionEnd, v = box.value; if (!back && !v.slice(a, b).includes("\n")) return put("  ");
    const start = v.lastIndexOf("\n", a - 1) + 1, old = v.slice(start, b), text = old.replace(back ? /^ {1,2}/gm : /^/gm, back ? "" : "  "); if (text === old) return;
    put(text, start, b); box.setSelectionRange(a === b ? Math.max(start, a + text.length - old.length) : start, start + text.length);
  }
  box.addEventListener("input", () => { wrong = null; paint(); changed(); suggest(); }); box.addEventListener("scroll", () => { layer.style.transform = `translateX(${-box.scrollLeft}px)`; if (list.length) place(); });
  box.addEventListener("blur", () => { close(); free = false; }); box.addEventListener("pointerdown", close);
  box.addEventListener("keydown", e => {
    if (e.isComposing) return;
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) { e.preventDefault(); close(); return run(); }
    if (e.key === " " && e.ctrlKey) { e.preventDefault(); return suggest(true); }
    if (list.length) {
      const move = { ArrowDown: 1, ArrowUp: -1 }[e.key]; if (move) { e.preventDefault(); return choose(pick + move); }
      if (e.key === "Enter" || e.key === "Tab" && !e.shiftKey) { e.preventDefault(); return accept(pick); }
      if (e.key === "Escape") { e.preventDefault(); return close(); }
      if (["ArrowLeft", "ArrowRight", "Home", "End"].includes(e.key)) close();
    } else if (e.key === "Escape") { free = true; return; }   // the next Tab leaves the editor
    if (e.key === "Tab" && !free && !e.ctrlKey && !e.altKey) { e.preventDefault(); return indent(e.shiftKey); }
    if (e.key === "Enter" && !e.shiftKey) { const room = /^ */.exec(box.value.slice(box.value.lastIndexOf("\n", box.selectionStart - 1) + 1, box.selectionStart))[0]; if (room) { e.preventDefault(); put("\n" + room); close(); } }
    if (!["Tab", "Shift"].includes(e.key)) free = false;
  });
  return {
    node: el("div", { class: "code" }, rows, el("div", { class: "pane" }, el("div", { class: "paint" }, layer, rule), box, popup)), box, paint,
    set: q => { wrong = null; box.value = q; box.scrollLeft = 0; close(); paint(); }, mark: at => { wrong = at; paint(); }, fix: (at, text) => { put(text, at[0], at[1]); close(); },
    insert: text => { const a = box.selectionStart, v = box.value, gap = /[\w'"]$/.test(v.slice(0, a)) && /^[\w']/.test(text) ? " " : ""; put(gap + text + (/^[\w']/.test(v.slice(box.selectionEnd)) ? " " : "")); close(); },
  };
}

// ---- The builder. It only ever writes into the editor, so what you see there is what runs.
const TIME = { year: "Year", month: "Month", day: "Day", weekday: "Weekday", hour: "Hour" }, BY = { ...TIME, who: "Person or channel", topic: "Topic", kind: "Kind", source: "Service", text: "Exact words" };
function write(a) {
  const [what, name] = a.what.split(":"), measured = name != null, where = [], time = a.by in TIME, words = a.by === "text", tagged = a.by === "topic" || a.split === "topic";
  const by = { weekday: measured ? "substr('SunMonTueWedThuFriSat', strftime('%w', day) * 3 + 1, 3)" : WEEKDAY, year: measured ? "substr(day, 1, 4)" : "year", month: measured ? "substr(day, 1, 7)" : "month" }[a.by] ?? a.by, first = by === a.by ? by : `${by} as ${a.by}`;
  const split = !measured && time && a.split ? a.split : "", value = { records: ["count(*)", "records"], days: ["count(distinct day)", "days"], people: ["count(distinct who)", "people"], avg: ["round(avg(value), 1)", "a_day"], sum: ["round(sum(value), 1)", "total"] }[what];
  if (measured) where.push(`name = ${lit(name)}`);
  else {
    if (a.source) where.push(`source = ${lit(a.source)}`); if (a.kind) where.push(`kind = ${lit(a.kind)}`);
    if (a.topic) where.push(`rec.id in (select rec from topic where topic = ${lit(a.topic)})`);
    if (a.q) where.push(`text like ${lit("%" + a.q.replace(/[\\%_]/g, "\\$&") + "%")}${/[\\%_]/.test(a.q) ? " escape '\\'" : ""}`);
    if (a.by === "who" || what === "people") where.push("who <> ''"); if (words) where.push("text <> ''");
  }
  if (a.from) where.push(`day >= ${lit(a.from)}`); if (a.to) where.push(`day <= ${lit(a.to)}`);
  const order = a.by === "weekday" ? measured ? "(strftime('%w', day) + 6) % 7" : "wd" : time ? a.by : `${value[1]} desc`;
  return [`select ${[first, split, `${value[0]} as ${value[1]}`].filter(Boolean).join(", ")}`, `from ${measured ? "metric" : "rec"}`, tagged && "join topic on topic.rec = rec.id", where.length && "where " + where.join("\n  and "), `group by ${a.by === "weekday" && !measured ? "wd" : a.by}${split ? ", " + split : ""}`, `order by ${order}`, !time && `limit ${a.top}`].filter(Boolean).join("\n");
}
function builder(ask) {
  const v = facts.values, choice = (name, label, list, value = "") => el("label", {}, label, el("select", { name }, list.map(([k, t]) => el("option", { value: k, text: t, selected: k === value ? "" : null })))), any = (list, word = "Any") => [["", word], ...list.map(([k]) => [k, nice(k)])];
  const day = (name, label) => el("label", {}, label, el("input", { type: "date", name, min: facts.span[0], max: facts.span[1] })), kinds = s => any(s ? facts.coverage.filter(r => r[0] === s).map(r => [r[1]]) : v.kind);
  const shown = el("pre", { class: "preview", tabindex: 0, "aria-label": "The SQL this writes" }), read = () => Object.fromEntries(new FormData(f));
  const f = el("form", { onsubmit: e => { e.preventDefault(); ask(write(read())); }, oninput: e => sync(e.target.name) },
    choice("what", "Count", [["records", "Records"], ["days", "Different days"], ["people", "Different people"], ...v.name.flatMap(([n]) => [[`avg:${n}`, `Usual day of ${n}`], [`sum:${n}`, `Total ${n}`]])], "records"), choice("by", "For each", Object.entries(BY), "year"),
    choice("split", "Split by", [["", "Nothing"], ["source", "Service"], ["kind", "Kind"], ...(v.topic.length ? [["topic", "Topic"]] : [])]), choice("source", "Service", any(v.source)), choice("kind", "Kind", kinds()), v.topic.length > 0 && choice("topic", "Topic", any(v.topic)), el("label", {}, "Contains", el("input", { name: "q", type: "search" })), day("from", "From"), day("to", "To"),
    choice("top", "Show", [["10", "10 biggest"], ["20", "20 biggest"], ["50", "50 biggest"], ["500", "All of them"]], "20"), el("button", { class: "go", text: "Write and run" }));
  function sync(name) {
    const e = f.elements, metric = e.what.value.includes(":"); if (name === "source") { const old = e.kind.value, list = kinds(e.source.value); e.kind.replaceChildren(...list.map(([k, t]) => el("option", { value: k, text: t }))); e.kind.value = list.some(([k]) => k === old) ? old : ""; }
    for (const o of e.by.options) o.disabled = metric && (!(o.value in TIME) || o.value === "hour"); if (e.by.selectedOptions[0].disabled) e.by.value = "month";
    const time = e.by.value in TIME; for (const n of ["source", "kind", "topic", "q"]) if (e[n]) e[n].disabled = metric; e.split.disabled = metric || !time; e.top.disabled = time;
    shown.textContent = write({ split: "", source: "", kind: "", topic: "", q: "", top: "20", ...read() });
  }
  sync(); return el("div", { class: "build" }, f, shown);
}

// ---- The answer
const isYear = (name, v) => /year/i.test(name) && Number.isInteger(v) && v > 1900 && v < 2200, PLAIN = /^(id|rec|ts|lat|lng|about|wd)$/i;
const typed = (d, i) => { const all = d.rows.map(r => r[i]).filter(v => v != null), name = d.columns[i]; if (!all.length) return "text"; if (all.every(v => typeof v === "number")) return all.every(v => isYear(name, v)) ? "year" : PLAIN.test(name) ? "plain" : "number"; return all.every(v => FULL.test(v)) ? "day" : all.every(v => MONTH.test(v)) ? "month" : all.every(v => /^\d{4}$/.test(v)) ? "year" : "text"; };
const KIND = { year: "year", plain: "number", number: "number", day: "date", month: "month", text: "text" };

// Where a value leads. The service and kind on the same row come along, so the page that opens shows the same records.
function leads(d, types, row, i) {
  const v = row[i], name = d.columns[i].toLowerCase(), side = Object.fromEntries(["source", "kind"].map(k => [k, row[d.columns.indexOf(k)]]).filter(([, x]) => x)); if (v == null || v === "") return null;
  if (types[i] === "day") return () => go("day", { day: v }); if (types[i] === "month") return () => go("records", { ...side, from: v + "-01", to: v + "-31" }); if (types[i] === "year") return () => go("records", { ...side, from: v + "-01-01", to: v + "-12-31" });
  if (name === "who") return () => go("about", { who: v }); if (name === "source" || name === "kind") return () => go("records", { ...side, [name]: v }); if (name === "topic") return () => go("about", { topic: v });
  if (name === "hour" && v >= 0 && v < 24) return () => go("records", { ...side, hour: v }); if (name === "weekday" && DAYS.includes(v)) return () => go("records", { ...side, wd: DAYS.indexOf(v) });
  return ["text", "search"].includes(name) && typeof v === "string" && v.length <= 160 && !v.startsWith("[") ? () => go("about", { q: v }) : null;
}
const show = (v, type) => v == null ? "" : type === "number" && typeof v === "number" ? num(v) : ["day", "month"].includes(type) ? date(v) : String(v);

function grid(d, types) {
  let by = -1, down = false; const body = el("tbody"), heads = d.columns.map((c, i) => el("th", { scope: "col", class: ["number", "plain"].includes(types[i]) ? "n" : null, "aria-sort": "none" }, el("button", { type: "button", onclick: () => sort(i) }, el("span", { text: c }), el("small", { text: KIND[types[i]] }))));
  const cell = (r, i) => {
    const v = r[i], text = show(v, types[i]), open = leads(d, types, r, i), long = text.length > 280, short = el("span", { text: long ? text.slice(0, 260) + "… " : text });
    return el("td", { class: ["number", "plain"].includes(types[i]) ? "n" : types[i] === "text" ? "t" : "d" }, v == null ? el("i", { class: "dim", text: "empty" }) : open ? link(text, open) : [short, long && el("button", { type: "button", class: "link", text: "Show all", onclick: e => { short.textContent = text; e.target.remove(); } })]);
  };
  const fill = rows => body.replaceChildren(...rows.map(r => el("tr", {}, r.map((_, i) => cell(r, i)))));
  function sort(i) {
    down = by === i ? !down : ["number", "plain"].includes(types[i]); by = i; heads.forEach((h, k) => h.setAttribute("aria-sort", k === i ? down ? "descending" : "ascending" : "none"));
    const s = down ? -1 : 1; fill([...d.rows].sort((a, b) => { const [x, y] = [a[i], b[i]]; return x == null || y == null ? (x == null) - (y == null) : typeof x === "number" && typeof y === "number" ? (x - y) * s : String(x).localeCompare(String(y), undefined, { numeric: true }) * s; }));
  }
  fill(d.rows); return el("div", { class: "scroll grid500", tabindex: 0, role: "region", "aria-label": "Answer" }, el("table", {}, el("thead", {}, el("tr", {}, heads)), body));
}

const every = (from, to) => { const out = []; for (let x = from; x <= to && out.length < 1500;) { out.push(x); if (x.length === 4) x = String(+x + 1); else if (x.length === 7) { const [y, m] = x.split("-"); x = m === "12" ? `${+y + 1}-01` : `${y}-${String(+m + 1).padStart(2, "0")}`; } else { const t = new Date(x + "T12:00:00Z"); t.setUTCDate(t.getUTCDate() + 1); x = t.toISOString().slice(0, 10); } } return out; };
// Which graphs an answer can be: one thing to name each point, then numbers, or two names and one number.
function graphs(d, types, q) {
  if (d.rows.length < 2) return null; const cols = d.columns.map((c, i) => i), name = i => d.columns[i].toLowerCase(), hour = i => name(i) === "hour" && types[i] === "number" && d.rows.every(r => r[i] >= 0 && r[i] < 24);
  const label = i => hour(i) || ["day", "month", "year", "text"].includes(types[i]), x = 0; if (!label(x) || d.rows.some(r => r[x] == null)) return null;
  let nums = cols.filter(i => i !== x && types[i] === "number" && !hour(i)); if (!nums.length) return null;
  const second = cols.find(i => i !== x && types[i] === "text" && ["source", "kind", "topic", "name", "how"].includes(name(i))), split = second != null && nums.length === 1 && new Set(d.rows.map(r => r[x])).size < d.rows.length, keys = d.rows.map(r => String(r[x]));
  if (!split && new Set(keys).size < keys.length) return null;   // the same name twice would be two bars that look like one thing
  const say = hour(x) ? k => k.padStart(2, "0") + ":00" : k => k, span = ["day", "month", "year"].includes(types[x]), order = [...new Set(keys)], up = order.every((k, i) => !i || order[i - 1] < k), falls = order.every((k, i) => !i || order[i - 1] > k), time = span && (up || falls), clock = hour(x) && order.every((k, i) => !i || +order[i - 1] < +k) || name(x) === "weekday";
  if (time && falls) order.reverse(); let series, told = "";
  if (split) {
    const total = {}, at = {}; d.rows.forEach(r => { total[r[second]] = (total[r[second]] ?? 0) + (r[nums[0]] ?? 0); (at[r[x]] ??= {})[r[second]] = (at[r[x]]?.[r[second]] ?? 0) + (r[nums[0]] ?? 0); });
    const big = Object.keys(total).sort((a, b) => total[b] - total[a]), top = big.slice(0, big.length > 6 ? 5 : 6), adds = /\bcount\s*\(|\bsum\s*\(/i.test(q); if (big.length > top.length && !adds) return null;   // averages can't be added up into "Other"
    series = top.map((n, i) => [nice(n), name(second) === "source" ? stain(n) : SERIES[i], k => at[k]?.[n] ?? 0]); if (big.length > top.length) series.push(["Other", "var(--rest)", k => big.slice(5).reduce((s, n) => s + (at[k]?.[n] ?? 0), 0)]);
  } else {
    const row = Object.fromEntries(d.rows.map(r => [String(r[x]), r])), most = i => Math.max(...d.rows.map(r => Math.abs(r[i] ?? 0))); nums = nums.slice(0, 6); if (nums.some(i => most(i) > 50 * most(nums[0]) || most(i) * 50 < most(nums[0]))) nums = nums.slice(0, 1);   // very different sizes don't share an axis
    series = nums.map((i, k) => [d.columns[i].replaceAll("_", " "), nums.length > 1 ? SERIES[k] : "var(--data)", key => row[key]?.[i] ?? 0]);
  }
  if (time) {
    const full = every(order[0], order.at(-1)), missing = full.length - order.length, unit = types[x], whole = /\b(count|sum)\s*\(/i.test(q) && !/\b(having|limit|over|avg|min|max)\b/i.test(q) && !d.cut;
    if (missing > 0 && full.at(-1) === order.at(-1)) { if (whole) order.splice(0, order.length, ...full); told = whole ? `${num(missing)} ${unit}${missing === 1 ? "" : "s"} without records count as 0.` : `${num(missing)} ${unit}${missing === 1 ? "" : "s"} missing from the answer ${missing === 1 ? "is" : "are"} left out here.`; }
  }
  const values = series.map(([n, c, f]) => [n, c, order.map(f)]), below = values.some(s => s[2].some(v => v < 0)), flat = time || clock, i0 = k => d.rows.findIndex(r => String(r[x]) === k), open = k => { const r = i0(k); if (r >= 0) leads(d, types, split ? d.rows[r].map((v, i) => i === x ? v : null) : d.rows[r], x)?.(); }, can = !!leads(d, types, d.rows[0], x);
  const out = {}; if (time && order.length > 2) out.line = ["Line", () => lines(order.map(say), values, { h: 320, zero: !below, pick: can ? i => open(order[i]) : null, label: "Answer" })];
  if (!below && (!flat || order.length <= 150)) out.bars = ["Bars", () => flat ? columns(order.map(say), values, { h: 320, pick: can ? i => open(order[i]) : null, label: "Answer" }) : bars(order.slice(0, 40).map(k => [span ? date(k) : ["kind", "source"].includes(name(x)) ? nice(k) : say(k) || "(empty)", values.map(s => s[2][order.indexOf(k)]), k]), { names: values.map(s => s[0]), colours: values.map(s => s[1]), pick: can ? open : null })];
  if (!flat && order.length > 40) told = "The first 40 are drawn. The table has the rest."; return Object.keys(out).length ? { views: out, told, first: time && order.length > 14 && out.line ? "line" : out.bars ? "bars" : "line" } : null;
}

const unsafe = /^\s*[=+\-@\uff1d\uff0b\uff0d\uff20]|^[\t\r\n]/;   // a spreadsheet would run a cell that starts like this as a formula
export const csv = d => [d.columns, ...d.rows].map(r => r.map(v => { const s = v == null ? "" : typeof v === "string" && unsafe.test(v) ? "'" + v : String(v); return /[",\r\n]/.test(s) ? `"${s.replaceAll('"', '""')}"` : s; }).join(",")).join("\r\n");
export const json = d => { const names = []; for (const c of d.columns) { let n = c, k = 2; while (names.includes(n)) n = `${c}_${k++}`; names.push(n); } return JSON.stringify(d.rows.map(r => Object.fromEntries(r.map((v, i) => [names[i], v]))), null, 2); };

function answer(d, q, title, say) {
  const types = d.columns.map((_, i) => typed(d, i)), cut = d.cut ? ` These are the first ${num(facts.limits[0])}. Group, filter or add a LIMIT to get the ones you want.` : "", meta = el("p", { class: "dim", text: `${num(d.rows.length)} ${d.rows.length === 1 ? "row" : "rows"} in ${d.ms < 1000 ? `${d.ms} ms` : `${(d.ms / 1000).toFixed(1)} s`}.${cut}` }), name = title && el("h2", { text: title });
  if (!d.rows.length) return [name, el("div", { class: "none" }, el("h3", { text: "Nothing matches" }), note(/'/.test(q) ? "It ran fine and found no rows. Check the words between quotes: capital letters count with =, and like '%word%' finds a word anywhere." : "It ran fine and found no rows."))];
  if (d.rows.length === 1 && d.columns.length === 1 && d.rows[0][0] != null && String(d.rows[0][0]).length < 24) return [name, el("div", { class: "alone" }, el("b", { class: "big", text: show(d.rows[0][0], types[0]) }), el("span", { class: "dim", text: d.columns[0] })), meta];
  const copy = async (text, what) => { try { await navigator.clipboard.writeText(text); say(`${what} copied.`); } catch { say("The browser didn't allow copying. Download it instead."); } }, save = (text, type, end) => { const url = URL.createObjectURL(new Blob([text], { type })); el("a", { href: url, download: `mirror-${new Date().toLocaleDateString("en-CA")}.${end}` }).click(); setTimeout(() => URL.revokeObjectURL(url), 5000); };
  const g = graphs(d, types, q), stage = el("div"), sheet = grid(d, types), draw = v => { untip(); stage.replaceChildren(...(v === "table" ? [sheet] : [g.views[v][1](), g.told && note(g.told)].filter(Boolean))); };
  const views = g && el("div", { class: "pills", role: "radiogroup", "aria-label": "Show as" }, [...Object.entries(g.views).map(([k, [t]]) => [k, t]), ["table", "Table"]].map(([k, t]) => el("label", {}, el("input", { type: "radio", name: "view", value: k, checked: k === g.first ? "" : null, onchange: () => draw(k) }), el("span", { text: t }))));
  draw(g ? g.first : "table");
  return [name, el("div", { class: "meta" }, meta, views), stage, el("div", { class: "takes" }, link("Copy as CSV", () => copy(csv(d), "CSV")), link("Copy as JSON", () => copy(json(d), "JSON")), link("Download CSV", () => save("\ufeff" + csv(d), "text/csv", "csv")), link("Download JSON", () => save(json(d), "application/json", "json")))];
}

// ---- Everything on the page
export async function sql() {
  const d = await get("sql", { about: 1 }); facts = { ...d, columns: Object.fromEntries(d.tables.map(t => [t.name, Object.fromEntries(t.columns.map(([c, ...x]) => [c, x]))])) };
  const asked = args().q, back = last && (asked == null || same(asked, last.q)) ? last : null, first = facts.questions[0]; let title = back?.title ?? "", running = null, seen = false;
  const status = el("p", { class: "say dim", role: "status" }), out = el("div", { class: "answer" }), warn = el("p", { class: "came", hidden: "" }), say = (...x) => status.replaceChildren(...x);
  const button = el("button", { type: "button", class: "go", text: "Run", onclick: () => running ? stop() : run() }), ed = editor(() => run(), () => { title = ""; });
  const stop = () => { if (running) get("sql", { stop: running }).catch(() => {}); };

  async function run() {
    const q = ed.box.value, id = `${Date.now().toString(36)}-${++serial}`, start = performance.now(), mine = title; if (running) return; running = id; warn.hidden = true; button.textContent = "Stop"; button.classList.add("stop"); out.classList.add("old"); ed.mark(null); say("");
    const timer = setInterval(() => { if (button.isConnected) seen = true; else if (seen) return stop(), clearInterval(timer); const s = (performance.now() - start) / 1000; if (s > .5) say(`Running, ${s.toFixed(1)} s`); }, 100); let r;
    try { r = await get("sql", { q, id }); } catch { r = { error: "Mirror didn't answer", help: q.length > 15000 ? "The question may be too long." : "Check that it is still running, then try again." }; }
    clearInterval(timer); running = null; button.textContent = "Run"; button.classList.remove("stop"); out.classList.remove("old"); if (seen && !button.isConnected) return; say("");
    if (r.error) {
      const still = same(q, ed.box.value); if (r.at && still) ed.mark(r.at); if (!r.stopped) last = null;
      const line = r.at && q.slice(0, r.at[0]).split("\n").length, trouble = el("div", { class: "trouble" }, el("h3", { text: r.error }), r.help && el("p", { text: r.help }), r.at && still && el("div", { class: "bar" }, r.fix && el("button", { type: "button", class: "chip", text: `Change it to ${r.fix}`, onclick: () => { ed.fix(r.at, r.fix); run(); } }), link(`Go to line ${line}`, () => { ed.box.focus(); ed.box.setSelectionRange(...r.at); }, "link")));
      out.replaceChildren(trouble); return say(el("span", { class: "unseen", text: `${r.error}. ${r.help ?? ""}` }));
    }
    last = { q, title: mine, d: r }; keep("sql-recent", [{ q, title: mine }, ...kept("sql-recent").filter(x => !same(x.q, q))].slice(0, 30)); if (button.isConnected || !seen) address(q); put(); say(el("span", { class: "unseen", text: `${r.rows.length} rows` })); if (tab === "saved") pages.saved();
  }
  const put = () => { out.replaceChildren(...answer(last.d, last.q, last.title, say).filter(Boolean)); tally(out); }, address = q => { if (location.hash.slice(1).split("?")[0] === "sql") history.replaceState(null, "", "#sql?" + new URLSearchParams({ q })); };
  const load = (q, name = "") => { if (running) return say("Stop the running question first."); ed.set(q); title = name; run(); };

  // Tabs over the editor: ready questions by theme, the builder, and what was asked before.
  const groups = [...new Set(facts.questions.map(x => x[0]))], panel = el("div", { class: "panel", role: "tabpanel", id: "sqlpanel", "aria-labelledby": "sqltab" }); let tab;
  const ready = name => () => panel.replaceChildren(el("ul", { class: "ready" }, facts.questions.filter(x => x[0] === name).map(([, text, q]) => el("li", {}, link(text, () => load(q, text))))));
  const pages = Object.fromEntries(groups.map(g => [g, ready(g)])); if (facts.span) pages.build = () => panel.replaceChildren(builder(q => load(q)));
  pages.saved = () => {
    const drop = (k, x) => { const old = kept(k); keep(k, old.filter(y => JSON.stringify(y) !== JSON.stringify(x))); pages.saved(); say("Deleted. ", link("Undo", () => { keep(k, old); pages.saved(); say(""); }, "link")); }, row = (k, x) => el("li", {}, link(clip(x.name || x.title || x.q.replace(/\s+/g, " ").trim(), 90), () => load(x.q, x.name || x.title)), el("button", { type: "button", class: "bare dim", text: "Delete", "aria-label": `Delete ${clip(x.name || x.title || x.q, 60)}`, onclick: () => drop(k, x) }));
    const s = kept("sql-saved"), r = kept("sql-recent"); panel.replaceChildren(el("div", { class: "past" }, el("div", {}, el("h3", { text: "Saved" }), s.length ? el("ul", {}, s.map(x => row("sql-saved", x))) : note("Press Save under the editor to keep a question here.")), el("div", {}, el("h3", { text: "Recent" }), r.length ? [el("ul", {}, r.map(x => row("sql-recent", x))), link("Clear recent", () => { keep("sql-recent", []); pages.saved(); say("Cleared. ", link("Undo", () => { keep("sql-recent", r); pages.saved(); say(""); }, "link")); }, "link")] : note("Questions you run show up here."))));
  };
  const names = { build: "Build one", saved: "Saved" }, tabs = el("div", { class: "tabs", role: "tablist", "aria-label": "Ways to ask" }, Object.keys(pages).map(k => el("button", { type: "button", role: "tab", "aria-controls": "sqlpanel", "data-tab": k, text: names[k] ?? k, onclick: () => open(k) })));
  tabs.addEventListener("keydown", e => { const all = [...tabs.children], i = all.indexOf(document.activeElement), to = { ArrowRight: i + 1, ArrowLeft: i - 1, Home: 0, End: all.length - 1 }[e.key]; if (to == null) return; e.preventDefault(); const b = all[(to + all.length) % all.length]; open(b.dataset.tab); b.focus(); });
  function open(k) { tab = k; for (const b of tabs.children) { const on = b.dataset.tab === k; b.setAttribute("aria-selected", on); b.tabIndex = on ? 0 : -1; b.id = on ? "sqltab" : ""; if (on && tabs.isConnected) tabs.scrollTo({ left: b.offsetLeft - tabs.clientWidth / 2 + b.offsetWidth / 2 }); } pages[k](); }
  open(Object.keys(pages)[0]);

  const name = el("input", { type: "text", maxlength: 80, required: "", "aria-label": "Name for this question", placeholder: "Name" }), saver = el("form", { class: "saver", hidden: "", onsubmit: e => { e.preventDefault(); const n = name.value.trim(); if (!n) return; const old = kept("sql-saved"); keep("sql-saved", [{ name: n, q: ed.box.value }, ...old.filter(x => x.name !== n)]); saver.hidden = true; save.focus(); say(old.some(x => x.name === n) ? `Replaced ${n}.` : `Saved as ${n}.`); if (tab === "saved") pages.saved(); }, onkeydown: e => { if (e.key === "Escape") { saver.hidden = true; save.focus(); } } }, name, el("button", { class: "go", text: "Save" }));
  const save = link("Save", () => { if (!ed.box.value.trim()) return say("There's nothing to save yet."); saver.hidden = !saver.hidden; if (!saver.hidden) { name.value = title; name.focus(); name.select(); } }), share = link("Copy link", async () => { const url = `${location.origin}${location.pathname}#sql?${new URLSearchParams({ q: ed.box.value })}`; try { await navigator.clipboard.writeText(url); say("Link copied. It opens in Mirror on this computer."); } catch { say("The browser didn't allow copying."); } });

  const value = (col, v) => el("button", { type: "button", class: "bare", title: "Put it in the question", text: v, onclick: () => ed.insert(lit(v)) }), some = (t, c) => { const all = (c === "source" && t !== "rec" ? null : facts.values[c]) ?? []; if (!all.length) return null; const box = el("div", { class: "some" }), fill = n => box.replaceChildren(...all.slice(0, n).map(([v]) => value(c, v)), ...(all.length > n ? [link(`all ${all.length}`, () => fill(999), "link")] : [])); fill(6); return box; };
  const side = el("aside", { "aria-label": "Tables" }, el("h2", { text: "Tables" }), note("Click a name to put it in the question."), facts.tables.map((t, i) => el("details", { open: i === 0 && innerWidth > 1000 ? "" : null }, el("summary", {}, el("b", { text: t.name }), el("span", { text: `${num(t.rows)} ${t.rows === 1 ? "row" : "rows"}` })), el("p", { class: "dim" }, `${t.text} `, link(`Insert ${t.name}`, () => ed.insert(t.name), "link")), el("dl", {}, t.columns.map(([c, type, about]) => el("div", {}, el("dt", {}, el("button", { type: "button", class: "bare", text: c, "aria-label": `Insert ${c}`, onclick: () => ed.insert(c) }), el("small", { text: type })), el("dd", {}, about, some(t.name, c))))))));

  ed.set(back?.q ?? asked ?? first?.[2] ?? "select *\nfrom rec\nlimit 20");
  if (back) put(); else if (asked != null) { warn.hidden = false; warn.textContent = "This question came with the address and hasn't run. Read it, then press Run."; }
  else if (first) { title = first[1]; run(); } else out.append(note("There's no data yet. Connect a service and questions about it appear here."));
  const cover = facts.coverage.length > 0 && el("details", { class: "cover" }, el("summary", { text: "Everything that is in here" }), table(["Service", "Kind", "Records", "From", "To"], facts.coverage.map(([s, k, n, a, b]) => [link(nice(s), () => go("records", { source: s })), link(nice(k), () => go("records", { source: s, kind: k })), n, link(date(a), () => go("day", { day: a })), link(date(b), () => go("day", { day: b }))])));
  return [head("SQL", `Ask your data anything. Pick a question, build one, or write your own. This page can only read, and stops after ${facts.limits[1]} seconds.`, "tool"),
    el("div", { class: "sql" }, el("div", { class: "work" }, tabs, panel, warn, el("div", { class: "desk" }, ed.node, el("div", { class: "acts" }, button, save, share, el("small", { id: "sqlkeys", text: "Ctrl+Enter runs. Tab indents. Press Esc, then Tab, to leave the editor." }))), saver, status, out, cover), side)];
}
