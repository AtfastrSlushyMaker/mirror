// Settings: how Mirror looks and moves, what it shows, and where the data is. Every choice stays in this browser.
import { chosen, hasPicture, refresh, sample, SCENES, setPicture, wear } from "./backdrop.js";
import { $, date, el, go, head, nice, num, part } from "./ui.js";

// Every look: its name, and what it is. The colors themselves are in themes.css.
const LOOKS = { cinema: ["Cinema", "Black, with one warm light"], graphite: ["Graphite", "Soft dark gray"], cyanotype: ["Cyanotype", "The deep blue of early photographs"], darkroom: ["Darkroom", "The red lamp photographers work by"], verdigris: ["Verdigris", "Weathered copper"], daylight: ["Daylight", "White and blue"], stain: ["Pink stain", "Rose paper and dark wine"], silver: ["Silver", "The gray of an old mirror"], auto: ["Same as the computer", "Dark or light, when it changes"] };
const HUES = ["google", "messenger", "instagram", "claude", "fifth", "tiktok", "x", "chatgpt", "facebook", "discord"], CHOICES = ["theme", "dark", "light", "scene", "strength", "move", "hue", "color", "motion", "start", "recent", "logos"];
const keep = (k, v) => { try { v == null ? localStorage.removeItem(k) : localStorage.setItem(k, v); } catch { /* a private window forgets, the choice still works until it closes */ } }, kept = k => { try { return localStorage.getItem(k); } catch { return null; } };

// A row of choices where exactly one is on. Arrow keys move between them, as in any group of radio buttons.
function choose(name, list, now, pick, show = (v, text) => el("span", { text }), kind = "pills") {
  return el("div", { class: kind, role: "radiogroup", "aria-label": name }, list.map(([v, ...rest]) => el("label", {}, el("input", { type: "radio", name, value: v, checked: v === now ? "" : null, onchange: () => pick(v) }), show(v, ...rest))));
}
const row = (title, text, ...kids) => el("div", { class: "setting" }, el("div", {}, el("h3", { text: title }), text && el("p", { class: "dim", text })), el("div", {}, kids));

// The themes, each as a small page in its own colors, and the pair to use when the computer decides.
function themes() {
  const face = v => [el("span", { class: "menubar" }, el("u"), el("s"), el("s"), el("s")), el("strong", { text: "Mirror" }), el("em"), el("span", { class: "hues" }, HUES.map((h, i) => el("i", { style: { background: `var(--${h})`, "--h": [46, 78, 60, 92, 38, 70, 54, 84, 64][i] + "%" } })))];
  const pair = () => ["dark", "light"].map(k => { const list = dress[k.toUpperCase()]; return list.find(t => t === kept(k)) ?? list[0]; }), halves = () => pair().map(t => el("span", { class: "half", "data-theme": t }, face(t))), both = el("span", { class: "look", "aria-hidden": "true" }, halves());
  const now = LOOKS[kept("theme")] ? kept("theme") : "cinema", pick = (k, i, title) => row(title, null, el("select", { "aria-label": title, onchange: e => { keep(k, e.target.value); both.replaceChildren(...halves()); wear("auto"); } }, dress[k.toUpperCase()].map(t => el("option", { value: t, text: LOOKS[t][0], selected: t === pair()[i] ? "" : null }))));
  const pairs = el("div", { class: "settings", hidden: now === "auto" ? null : "" }, pick("dark", 0, "When the computer is dark"), pick("light", 1, "When the computer is light"));
  return [choose("Colors", Object.entries(LOOKS).map(([v, l]) => [v, ...l]), now, v => { keep("theme", v); pairs.hidden = v !== "auto"; wear(v); }, (v, name, text) => [v === "auto" ? both : el("span", { class: "look", "data-theme": v, "aria-hidden": "true" }, face(v)), el("b", { text: name }), el("small", { text })], "looks"), pairs];
}

// The backgrounds, painted by the real thing in the colors that are on. Pointing at one moves its camera.
async function backgrounds() {
  const now = chosen(), mine = await hasPicture(), calm = matchMedia("(prefers-reduced-motion: reduce)"), START = 5.8, small = {}, still = v => sample(small[v], v, START), press = v => { scenes.querySelector(`input[value=${v}]`).checked = true; };
  const swing = v => { const c = small[v]; let from = 0; const run = t => { from ||= t; const s = (t - from) / 1000; sample(c, v, START + 1.7 * Math.sin(s * .8), s); c.run = c.isConnected ? requestAnimationFrame(run) : 0; }; if (!calm.matches && !c.run && v !== "plain" && v !== "picture") c.run = requestAnimationFrame(run); };
  const said = el("p", { class: "dim", role: "status" }), file = el("input", { type: "file", accept: "image/*", hidden: "", onchange: async () => { const f = file.files[0]; file.value = ""; if (!f) return; try { await setPicture(f); said.textContent = ""; keep("scene", "picture"); press("picture"); forget.hidden = false; sync(); refresh(); } catch { said.textContent = "This file couldn't be opened as a picture. Try a JPEG or PNG."; } } });
  const scenes = choose("Background", Object.entries(SCENES).map(([v, l]) => [v, ...l]), now.scene, v => { keep("scene", v); sync(); refresh(); }, (v, name, text) => [el("span", { class: "scenery", "aria-hidden": "true" }, small[v] = el("canvas")), el("b", { text: name }), el("small", { text })], "looks wide");
  for (const [v, c] of Object.entries(small)) { const label = c.closest("label"); label.addEventListener("pointerenter", () => swing(v)); label.addEventListener("pointerleave", () => { cancelAnimationFrame(c.run); c.run = 0; still(v); }); still(v); }
  const again = () => { if (!scenes.isConnected) return removeEventListener("scene", again); for (const v in small) if (!small[v].run) still(v); }; addEventListener("scene", again);
  const forget = el("button", { type: "button", class: "chip", text: "Remove it", hidden: mine ? null : "", onclick: async () => { await setPicture(null); keep("scene", null); press("glass"); forget.hidden = true; sync(); refresh(); } });
  const level = el("output", { text: `${now.strength}%` }), color = el("input", { type: "color", value: now.color, "aria-label": "Your color", hidden: now.hue === "own" ? null : "", oninput: () => { keep("color", color.value); refresh(); } });
  const own = row("Your picture", "It's made smaller and kept in this browser. Nothing is uploaded.", el("div", { class: "pick2" }, el("button", { type: "button", class: "chip", text: "Choose a picture", onclick: () => file.click() }), forget, file), said);
  const strength = row("Strength", "Even at full strength, text on top stays readable.", el("div", { class: "range" }, el("input", { type: "range", min: 0, max: 100, step: 5, value: now.strength, "aria-label": "Strength", oninput: e => { keep("strength", e.target.value); level.textContent = `${e.target.value}%`; refresh(); } }), level));
  const move = row("Movement", "Every page has its own place in the background. Less motion, further down, turns this off.", choose("Movement", [["off", "Off"], ["tabs", "Between pages"], ["alive", "Always, slowly"]], now.move, v => { keep("move", v); refresh(); }));
  const hue = row("Color", "One for each section, one for the whole theme, or one you pick. Very strong colors are toned down behind text.", el("div", { class: "swatch" }, choose("Color", [["section", "Section"], ["theme", "Theme"], ["own", "Your own"]], now.hue, v => { keep("hue", v); color.hidden = v !== "own"; refresh(); }), color));
  const sync = () => { const v = chosen().scene; own.hidden = v !== "picture"; hue.hidden = v === "picture" || v === "plain"; strength.hidden = move.hidden = v === "plain"; }; sync();
  return [scenes, el("div", { class: "settings" }, own, strength, move, hue)];
}

export const settings = pages => async () => {
  const d = await fetch("/api/services").then(r => r.json()), services = d.services.filter(s => s.records), moved = Object.keys(JSON.parse(kept("people") ?? "{}")).length;
  const undo = el("button", { type: "button", class: "chip", text: `Undo ${num(moved)} ${moved === 1 ? "change" : "changes"}`, onclick: () => { keep("people", null); undo.replaceWith(el("p", { role: "status", text: "Undone. Everyone is back where Mirror put them." })); } });
  let sure = false; const reset = el("button", { type: "button", class: "chip", text: "Reset settings", onclick: () => { if (!sure) { sure = true; reset.textContent = "Press again to reset"; setTimeout(() => { sure = false; if (reset.isConnected) reset.textContent = "Reset settings"; }, 4000); return; } for (const k of CHOICES) keep(k, null); setPicture(null).catch(() => {}).then(() => location.reload()); } });
  return [head("Settings", null, "tool"),
    part("Colors", null, themes()),
    part("Background", "One wide view behind all pages. Changing page moves along it.", await backgrounds()),
    part("Behavior", null, el("div", { class: "settings" },
      row("Motion", "Less motion stops numbers counting up, pages sliding and pictures flying. Your computer's own setting is always followed.", choose("Motion", [["full", "Full"], ["less", "Less"]], kept("motion") === "less" ? "less" : "full", v => { keep("motion", v === "less" ? v : null); location.reload(); })),
      row("Opens on", "The page you see when you start Mirror.", el("select", { "aria-label": "Opens on", onchange: e => keep("start", e.target.value) }, Object.entries(pages()).map(([s, list]) => el("optgroup", { label: s }, Object.entries(list).map(([k, [text]]) => el("option", { value: k, text, selected: k === (kept("start") ?? "home") ? "" : null })))))),
      row("Look up logos online", "Off, Mirror only uses the logos it comes with. On, it asks Wikidata and DuckDuckGo for the missing ones, so they see the names of games, channels, companies, sites and subjects in your data. People you talk to, call or have as friends are never sent. Each logo is saved here and asked once.", choose("Look up logos online", [["off", "Off"], ["online", "On"]], kept("logos") === "online" ? "online" : "off", v => { keep("logos", v === "online" ? v : null); location.reload(); })),
      moved > 0 && row("Relationships", "You moved people to a different group by hand.", undo))),
    part("Your data", null, el("div", { class: "settings" },
      row(d.empty ? "Nothing imported yet" : `${num(services.reduce((n, s) => n + s.records, 0))} records`, d.empty ? "Connect a service, or try Mirror with made-up data." : `${d.demo ? "Made-up data" : services.map(s => nice(s.name)).join(", ")}. Imported ${date(new Date(d.updated * 1000).toLocaleDateString("en-CA"))}.`, el("button", { type: "button", class: "go", text: d.empty ? "Connect a service" : "Import and services", onclick: () => go("connect") })),
      row("Where it is", `Your exports and Mirror's database are both in this ${d.docker ? "Docker volume" : "folder"}.`, el("p", { class: "folder", text: d.docker ? "In Docker" : d.folder })),
      row("Who can see it", `${kept("logos") === "online" ? "Mirror runs on this computer. The only thing it sends out is names without a logo, while the online lookup is on." : "Mirror runs on this computer and sends nothing out."} The database isn't encrypted, so anyone who can open this ${d.docker ? "volume" : "folder"} can read it. A locked or encrypted disk protects it.`))),
    el("div", { class: "settings last" }, row("Start over", "Puts the choices on this page back to how they were. Your data isn't touched.", reset))];
};
