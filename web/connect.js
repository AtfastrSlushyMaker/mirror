// The Connect page: every service with its own import button, and the window behind it where someone picks the files that service gave them.
import { logo } from "./icons.js";
import { date, el, head, nice, note, num, part, stain } from "./ui.js";

const LONG = { x: "X" }, name = s => LONG[s] ?? { tiktok: "TikTok", chatgpt: "ChatGPT" }[s] ?? nice(s), some = (n, w) => `${num(n)} ${w}${n === 1 ? "" : "s"}`;
const size = b => b >= 1e9 ? `${(b / 1e9).toFixed(1)} GB` : b >= 1e6 ? `${Math.round(b / 1e6)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`, day = s => new Date(s * 1000).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
const time = s => s < 1 ? "less than a second" : s < 60 ? `${Math.round(s)} s` : `${Math.floor(s / 60)} min ${Math.round(s % 60)} s`, list = a => a.length < 2 ? a.join("") : `${a.slice(0, -1).join(", ")} and ${a.at(-1)}`;
const ask = async (path = "/api/services", body) => {
  const r = await fetch(path, body ? { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) } : {}), d = await r.json().catch(() => ({}));
  if (!r.ok) throw Error(d.error ?? "Mirror didn't answer. Check that it's still running, then reload."); return d;
};
const button = (text, onclick, look = "chip") => el("button", { type: "button", class: look, text, onclick }), ORDER = ["problem", "gone", "waiting", "new", "in"];
const away = how => el("a", { class: "chip", href: how.link, target: "_blank", rel: "noopener noreferrer", text: `Open ${new URL(how.link).hostname.replace("www.", "")}` });
const steps_ = how => [el("ol", { class: "how" }, how.steps.map(t => el("li", { text: t }))), away(how)], ready = how => `Ready in: ${how.wait[0].toLowerCase() + how.wait.slice(1)}`;
const guide = how => el("details", {}, el("summary", { text: "How to ask for it" }), steps_(how));

// Redraws a part only when what it shows has changed, so open guides and the keyboard's place survive a refresh.
function keep(box, data, make) {
  const key = JSON.stringify(data); if (box.shows === key) return; box.shows = key;
  const open = !!box.querySelector("details")?.open, at = [...box.querySelectorAll("button, a, summary")].indexOf(document.activeElement); box.replaceChildren(...[make()].flat(9).filter(Boolean));
  if (open && box.querySelector("details")) box.querySelector("details").open = true; if (at >= 0) box.querySelectorAll("button, a, summary")[at]?.focus({ preventScroll: true });
}

// Imports that were started here. They belong to the site and not to the page, so they go on while someone looks around.
const JOBS = new Map(), heard = new Set(); let line = Promise.resolve(), queued = 0; const changed = () => heard.forEach(f => f());
const give = (service, f, tell) => new Promise((ok, no) => {
  const x = new XMLHttpRequest(), sad = Error("It couldn't be read. Check that it's still there and finished downloading."); x.open("POST", `/api/add?${new URLSearchParams({ service, name: f.name, made: f.lastModified || "" })}`);
  x.upload.onprogress = e => tell(e.loaded); x.onerror = () => no(sad); x.onload = () => { let a = {}; try { a = JSON.parse(x.responseText); } catch {} x.status === 200 ? ok(a.name) : no(a.error ? Error(a.error) : sad); }; x.send(f);
});
const rest = ms => new Promise(r => setTimeout(r, ms));

function bring(service, files) {
  const old = JOBS.get(service), job = old && old.stage !== "done" ? old : { files: [] }; job.live = true; job.text = null; JOBS.set(service, job);
  const mine = files.map(f => ({ f, name: f.name, size: f.size, part: 0, state: "wait" })); job.files.push(...mine); job.stage = job.stage === "reading" ? "reading" : "copying"; queued++; changed();
  line = line.then(async () => {
    for (const x of mine) { x.state = "copying"; changed(); try { x.saved = await give(service, x.f, n => { x.part = n / (x.size || 1); changed(); }); x.state = "in"; x.part = 1; } catch (e) { x.state = "bad"; x.text = e.message; } x.f = null; changed(); }
    job.stage = "checking"; changed(); queued--;
    try {
      const said = await ask("/api/check", { service, files: job.files.filter(x => x.saved).map(x => x.saved) }); for (const x of job.files) if (said[x.saved]) [x.service, x.is, x.text] = said[x.saved];
      const d = await ask(), all = new Set(job.files.filter(x => x.is === "ok").map(x => x.service)), got = d.services.find(s => s.name === service);
      if (!all.size) { job.stage = "stuck"; job.live = false; job.text = mine.some(x => x.state === "bad" || ["partly", "format", "broken"].includes(x.is)) ? null : got?.found ? "Nothing new in these files." : `Your ${name(service)} data isn't in ${mine.length === 1 ? "this file" : "these files"}. Choose every file you got from ${name(service)}.`; return changed(); }
      job.into = [...all]; if (queued) { job.stage = "queued"; return changed(); }   // one import reads everything that was picked meanwhile
      await read();
    } catch (e) { job.stage = "stuck"; job.live = false; job.text = e.message; changed(); }
  });
}

async function read(without) {
  const jobs = [...JOBS.values()].filter(j => j.live && j.into); for (const j of jobs) j.stage = "reading"; changed();
  let d = await ask(); while (d.state === "running") { await rest(700); d = await ask(); }
  d = await ask("/api/services", without ? { without } : {}); while (d.state === "running") { for (const j of jobs) j.run = d.run; changed(); await rest(400); d = await ask(); }
  const r = d.state === "done" && d.run?.result, lost = d.state === "failed" ? d.run?.lost : null;
  if (r) dispatchEvent(new Event("imported"));
  for (const j of jobs) {
    const bad = r && j.into.find(s => r.failed[s]); j.live = false; j.run = d.run; j.stage = r && !bad ? "done" : "stuck"; j.lost = lost; const gave = new Map(); for (const s of r ? j.into : []) for (const [k, n] of Object.entries(r.readers[s]?.gave ?? {})) gave.set(k, (gave.get(k) ?? 0) + n); j.n = [...gave].sort((a, b) => b[1] - a[1]);
    j.text = r ? bad && r.failed[bad] : lost ? null : d.state === "stopped" ? "Stopped. Nothing was changed." : `The import stopped, and nothing was changed. ${d.lines.at(-1) ?? ""}`;
  }
  changed();
}
addEventListener("beforeunload", e => { if ([...JOBS.values()].some(j => j.live && j.stage !== "reading")) e.preventDefault(); });

const SAY = { wait: "Waiting", copying: "Adding", in: "Added", bad: "" };
const see = page => { location.hash = page; location.reload(); };

// The window of one service: how to ask for the files, a place to put them, and what happened to each.
function room(s) {
  const pick = el("input", { type: "file", multiple: "", accept: ".zip,.json", hidden: "", onchange: () => { const f = [...pick.files]; pick.value = ""; f.length && bring(s.name, f); } }), bar = el("i"), gauge = el("div", { class: "gauge whole", role: "progressbar", "aria-label": `${name(s.name)} import`, "aria-valuemin": 0, "aria-valuemax": 100 }, bar);
  const drop = el("div"), list_ = el("ul", { class: "files" }), live = el("div", { class: "live", "aria-live": "polite" }), foot = el("div", { class: "act" }), over = on => root.classList.toggle("over", on);
  const help = el("div", { class: "ask" }, s.records ? el("details", {}, el("summary", { text: `How to ask ${name(s.name)} for newer files` }), steps_(s.how)) : [el("h3", { text: "Don't have them yet?" }), note(`${name(s.name)} has to make them for you. ${ready(s.how)}.`), steps_(s.how)]);
  const root = el("dialog", { class: "room", "aria-labelledby": "room", style: { "--c": stain(s.name) }, onclick: e => e.target === root && root.close(), ondragover: e => { e.preventDefault(); over(true); }, ondragleave: e => !root.contains(e.relatedTarget) && over(false), ondrop: e => { e.preventDefault(); over(false); const f = [...e.dataTransfer.files]; f.length && bring(s.name, f); } },
    el("div", { class: "top" }, logo(s.name, 26), el("h2", { id: "room", text: name(s.name) }), el("button", { type: "button", text: "Close", onclick: () => root.close() })), el("div", { class: "in" }, live, gauge, drop, pick, list_, foot, help));
  const draw = () => {
    const j = JOBS.get(s.name), busy = j?.live, reading = j?.stage === "reading", of = j?.files.reduce((n, x) => n + x.size, 0) || 1, fine = j?.into || j?.stage === "done";
    help.hidden = !!j; drop.className = j ? "drop more" : "drop";
    keep(drop, [!!j, busy, j?.stage], () => reading || j?.stage === "done" ? [] : [el("b", { text: j ? "Something missing?" : `Pick your ${name(s.name)} files` }), note(j ? "Add the other parts and Mirror puts them together." : `${s.how.get ?? ""} Select all of them at once, just as they were downloaded.`.trim()), button(j ? "Add files" : "Choose files", () => pick.click(), j ? "chip" : "go")]);
    keep(list_, j?.files.map(x => [x.name, x.state, x.is, x.text, fine, x.state === "copying" && Math.round(x.part * 100)]) ?? [], () => (j?.files ?? []).map(x => { const quiet = x.is && x.is !== "ok" && fine; return el("li", { style: { "--p": x.is ? 0 : x.part }, class: x.state === "bad" || x.is && x.is !== "ok" && !quiet ? "off" : x.is === "ok" ? "good" : null }, el("b", { text: x.name }), el("span", { text: x.state === "copying" ? `${Math.round(x.part * 100)}%` : x.is === "ok" ? "Ready" : x.is ? quiet ? "Not needed" : "" : SAY[x.state] }), el("small", { class: "dim", text: size(x.size) }), x.text && !quiet && note(x.text)); }));
    keep(live, [j?.stage, j?.text, j?.run?.now, j?.run?.finishing, j?.lost, j?.n], () => !j ? [] : j.stage === "copying" ? note("Mirror copies them to its own place on this computer. You can delete your downloads afterwards.") : j.stage === "checking" ? el("p", { text: "Checking what's inside." }) : j.stage === "queued" ? el("p", { text: "Waiting for the other files you picked." })
      : reading ? [el("p", { text: j.run?.finishing ? "Putting everything together." : j.run?.now ? j.into.includes(j.run.now) ? `Reading ${name(j.run.now)}.` : `Reading ${name(j.run.now)} again, so everything fits together.` : "Starting." }), note("You can close this window and look around. It goes on.")]
      : j.stage === "done" ? j.n.map(([k, n]) => el("p", { class: "count" }, el("strong", { text: num(n) }), ` ${n === 1 ? "record" : "records"} from ${name(k)}`)) : [j.lost && [el("p", { text: "Nothing was changed, because this would have removed something you already have." }), j.lost.map(x => note(x.text))], j.text && el("p", { class: "error", role: "alert", text: j.text })]);
    gauge.hidden = !busy || j.stage === "queued"; const p = reading ? j.run?.part ?? 0 : j ? j.files.reduce((n, x) => n + x.size * x.part, 0) / of : 0; bar.style.setProperty("--p", p); gauge.setAttribute("aria-valuenow", Math.round(p * 100));
    keep(foot, [j?.stage, j?.lost], () => j?.stage === "done" ? [button(`See your ${name((j.n[0] ?? j.into)[0])} page`, () => see((j.n[0] ?? j.into)[0]), "go"), button("Import something else", () => root.close())] : j?.lost ? [button(`Import without ${list(j.lost.map(x => name(x.service)))}`, () => { const out = j.lost.map(x => x.service); j.live = true; j.lost = null; read(out).catch(e => { j.live = false; j.stage = "stuck"; j.text = e.message; changed(); }); })] : reading ? button("Stop", () => ask("/api/stop", {})) : []);
  };
  heard.add(draw); root.addEventListener("close", () => { heard.delete(draw); if (!JOBS.get(s.name)?.live) JOBS.delete(s.name); root.remove(); changed(); }); draw(); document.body.append(root); root.showModal();
}

function says(s) {
  const e = s.export, made = e && `Downloaded data from ${day(e.made)}${e.parts > 1 ? `, in ${num(e.parts)} parts` : ""}`;
  if (s.state === "new") return [s.records ? "Newer files are waiting" : "Added, not imported yet", made];
  if (s.state === "in") return [null, e ? made : s.through && `Came with your ${name(s.through)} files`];
  if (s.state === "gone") return ["Its files are gone", "Mirror still has the records. Import the files again before you import anything else."];
  return s.state === "waiting" ? ["Still downloading", null] : s.state === "problem" ? ["Needs another download", null] : [null, null];
}

function row(s, run) {
  const j = JOBS.get(s.name), now = run?.services[s.name], [state, detail] = says(s), busy = j?.live || now?.state === "reading", warn = [...s.trouble.map(t => t.text), s.export?.note, s.state === "new" && s.failed, now?.text, s.state === "in" && s.missed > 20 && `${num(s.missed)} photos or videos it mentions aren't in these files. If ${name(s.name)} gave you more zips, import them too.`].filter(Boolean);
  return [logo(s.name, 34), el("div", { class: "what" }, el("h3", { text: name(s.name) }), busy ? el("p", { class: "state", text: now?.state === "reading" || j?.stage === "reading" ? "Importing" : "Adding your files" }) : [state && el("p", { class: `state ${s.state}`, text: state }), s.records > 0 ? note(`${num(s.records)} records, ${s.first === s.last ? date(s.first) : `${date(s.first)} to ${date(s.last)}`}`) : s.state !== "in" && !state && note(ready(s.how)), detail && note(detail)],
      !busy && [...new Set(warn)].map(t => el("p", { class: "error", text: t }))),
    button(busy ? "Show" : s.records || s.state === "in" ? "Update" : "Import", () => room(s), s.records || busy || s.state === "in" ? "chip" : "go"),
    now && el("div", { class: "gauge", role: "progressbar", "aria-label": `${name(s.name)} import`, "aria-valuemin": 0, "aria-valuemax": 100, "aria-valuenow": Math.round((now.part ?? 0) * 100) }, el("i", { style: { "--p": now.part ?? 0 } }))];
}

export async function connect() {
  let d = await ask(), wrong = null, changing = false, waiting = false, again = false;
  const top = head("Connect"), title = top[0].querySelector("h1"), steps = el("ol", { class: "three" }), act = el("div", { class: "act" }), live = el("div", { class: "live", "aria-live": "polite" }), hub = el("div", { class: "hub" }), folder = el("div", { class: "folder" }), clock = el("p", { class: "dim took" });
  const bar = el("i"), meter = el("div", { class: "gauge whole", role: "progressbar", "aria-label": "Whole import", "aria-valuemin": 0, "aria-valuemax": 100 }, bar), mine = el("ul", { class: "exports" }), open = el("ul", { class: "exports" }), later = el("ul", { class: "exports" }), other = el("ul", { class: "files" }), rows = new Map(); hub.append(live, meter, act);
  const have = part("Your services", null, mine), missing = part("Not imported yet", null, open), soon = part("Coming later", "Mirror can't read this yet. It can take weeks to arrive, so it's worth asking now.", later), place = el("section", {}, el("details", { class: "place" }, el("summary", { text: "Where Mirror keeps your files" }), folder, other, clock)), all = [have, missing, soon, place]; all.forEach(s => s.classList.add("column"));
  const send = async (path, body = {}) => { wrong = null; waiting = true; draw(); try { d = await ask(path, body); if (path === "/api/folder") changing = false; } catch (e) { wrong = e.message; } waiting = false; draw(); if (d.state === "running") tick(); };
  const start = without => { again = true; send("/api/services", without ? { without } : {}); };

  function draw() {
    const run = d.state === "running" ? d.run : null, found = d.services.filter(s => s.found), jobs = [...JOBS.values()].some(j => j.live), fresh = found.filter(s => s.state === "new" && !JOBS.get(s.name)?.live), real = !d.empty && !d.demo, total = d.services.reduce((n, s) => n + s.records, 0), lost = d.state === "failed" && !JOBS.size && d.run?.lost;
    title.textContent = real ? `${num(total)} records from ${some(d.services.filter(s => s.records).length, "service")}` : "Bring your data in"; title.className = "long"; steps.hidden = real;
    keep(steps, [0], () => [["Ask a service for your data", "Press Import next to it. The window shows where to click and what you get."], ["Pick the files", "Select everything that service gave you, even if it came in ten parts."], ["That's it", "Mirror reads them on this computer and sends nothing anywhere."]].map(([t, x]) => el("li", {}, el("b", { text: t }), note(x))));
    const result = again && d.state === "done" && d.run?.result, failed = Object.keys(result?.failed ?? {});
    keep(act, [d.state, fresh.length, d.demo, d.empty, waiting, lost, jobs, !!result], () => run ? button("Stop", () => send("/api/stop")) : lost ? [button("Try again", () => start(), "go"), button(`Import without ${list(lost.map(x => name(x.service)))}`, () => start(lost.map(x => x.service)))]
      : result ? button(d.demo ? "See the made-up life" : "See your pages", () => see("home"), "go") : [fresh.length > 0 && !jobs && button("Import them now", () => start(), "go"), d.empty && !jobs && !fresh.length && button("Try it with made-up data", () => { again = true; send("/api/demo"); })]);
    for (const b of act.querySelectorAll("button")) b.disabled = waiting;
    keep(live, [wrong, d.state, run?.now, run?.finishing, lost, fresh.map(s => s.name), d.demo, d.empty, jobs, d.state === "failed" && d.lines.at(-1), result?.at], () => wrong ? el("p", { class: "error", role: "alert", text: wrong })
      : run ? el("p", { text: run.demo ? "Making up a life. It takes a few seconds." : run.finishing ? "Putting everything together. Your old data is replaced at the very end." : run.now ? `Reading ${name(run.now)}. You can keep using the other pages.` : "Starting." })
      : lost ? [el("p", { text: "Nothing was changed, because this import would have removed something you have." }), lost.map(x => el("p", { class: "error", text: x.text }))]
      : d.state === "failed" && !JOBS.size ? el("p", { class: "error", text: `The import stopped, and nothing was changed. ${d.lines.at(-1) ?? ""}` }) : d.state === "stopped" && !JOBS.size ? el("p", { text: "Stopped. Nothing was changed." })
      : result ? [el("p", { text: `Imported ${num(Object.values(result.changes).reduce((n, [x]) => n + x, 0))} records in ${time(result.seconds)}.` }), failed.map(s => el("p", { class: "error", text: result.failed[s] }))]
      : fresh.length ? el("p", { text: `New files from ${list(fresh.map(s => name(s.name)))}.${d.demo ? " Importing replaces the made-up data." : ""}` }) : d.demo ? el("p", { text: "You're looking at made-up data. Your first import replaces it." }) : d.empty && !jobs ? el("p", { text: "Just want to look around first?" }) : []);
    meter.hidden = !run || run.demo; hub.hidden = !live.children.length && !act.children.length; hub.classList.toggle("quiet", !run && !fresh.length && !result && !wrong && !lost && d.empty);
    if (run) { bar.style.setProperty("--p", run.part); meter.setAttribute("aria-valuenow", Math.round(run.part * 100)); }
    clock.textContent = d.took && real ? `Last import: ${new Date(d.updated * 1000).toLocaleString("en-GB", { dateStyle: "medium", timeStyle: "short" })}, took ${time(d.took)}` : ""; clock.hidden = !clock.textContent;
    keep(folder, [d.folder, d.there, changing, !!run], () => {
      const put = el("input", { type: "text", value: d.folder, "aria-label": "Path of the folder", spellcheck: "false", autocomplete: "off", onkeydown: e => { if (e.key === "Enter") send("/api/folder", { folder: put.value }); if (e.key === "Escape") { changing = false; draw(); } } });
      if (d.docker) return [el("p", { class: "where" }, el("b", { text: "In Docker" }), note("Files you pick are copied into the volume Mirror was started with. They stay there when you update Mirror."))];
      return [el("p", { class: "where" }, el("b", { text: d.folder }), note("Files you pick are copied here. You can also put them here yourself, zipped or not, and this page will notice.")), !run && el("div", { class: "doing" }, d.there && button("Open", () => send("/api/open")), button(changing ? "Keep this one" : "Change", () => { changing = !changing; draw(); folder.querySelector("input")?.select(); })),
        changing && !run && el("div", { class: "pick-one" }, button("Browse", () => send("/api/folder")), put, button("Use this path", () => send("/api/folder", { folder: put.value })))];
    });
    const li_ = (key, data, make) => { const li = rows.get(key) ?? rows.set(key, el("li", { style: { "--c": stain(key) } })).get(key); keep(li, data, make); return li; }, lay = (ul, kids) => { if (kids.length !== ul.children.length || kids.some((k, i) => k !== ul.children[i])) ul.replaceChildren(...kids); }, job = s => { const j = JOBS.get(s.name); return j && [j.live, j.stage]; };
    const one = s => li_(s.name, [s, job(s), run?.services[s.name]], () => row(s, run)), in_ = s => real && (s.records > 0 || s.state === "in") || ["gone", "new"].includes(s.state);
    lay(mine, d.services.filter(in_).sort((a, b) => ORDER.indexOf(a.state) - ORDER.indexOf(b.state) || b.records - a.records).map(one)); lay(open, d.services.filter(s => !in_(s)).map(s => d.demo ? { ...s, records: 0 } : s).map(one));
    lay(later, d.later.map(s => li_(s.name, [s.how, s.found], () => [logo(s.name, 34), el("div", { class: "what" }, el("h3", { text: name(s.name) }), s.found && note("Your files are here, ready for when Mirror can read them."), guide(s.how))])));
    const strange = d.other.filter(o => !d.later.some(s => s.name === o.service && s.found)); keep(other, strange, () => strange.map(o => el("li", {}, el("b", { text: o.file }), note(o.text)))); have.hidden = !mine.children.length; missing.hidden = !open.children.length; soon.hidden = !later.children.length;
  }

  let timer = 0, shown = false; const left = () => { shown ||= title.isConnected; return shown && !title.isConnected; }, stop = () => { removeEventListener("focus", tick); heard.delete(news); }; let last = "";
  async function tick() { clearTimeout(timer); if (left()) return stop(); if (!waiting && !document.hidden) try { d = await ask(); if (!waiting) draw(); } catch (e) { wrong = "Mirror stopped answering. Check that it's still running."; draw(); wrong = null; } clearTimeout(timer); timer = setTimeout(tick, d.state === "running" ? 500 : 5000); }
  function news() { if (left()) return stop(); const now = JSON.stringify([...JOBS].map(([s, j]) => [s, j.live, j.stage])); if (now !== last) { last = now; draw(); tick(); } }
  heard.add(news); draw(); setTimeout(tick, d.state === "running" ? 700 : 5000); addEventListener("focus", tick);
  return [top, el("section", { class: "start column" }, steps, hub), ...all];
}
