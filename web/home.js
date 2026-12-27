// The front page. Your whole history as one line with two sides: what you did above it, what came back below it.
import { photos } from "./icons.js";
import { long, openDay } from "./life.js";
import { date, el, get, go, head, link, month, nice, note, num, stain, whole } from "./ui.js";

const calm = matchMedia("(prefers-reduced-motion: reduce)"), still = () => calm.matches || document.documentElement.classList.contains("calm"), clamp = (v, a, b) => Math.max(a, Math.min(b, v)), about = a => go("about", a), iso = d => d.toLocaleDateString("en-CA"), MONTHS = ["january", "february", "march", "april", "may", "june", "july", "august", "september", "october", "november", "december"];
const plain = s => s.normalize("NFD").replace(/\p{M}/gu, "").toLowerCase().trim();
// Pages that tell something about you: the page, what it calls itself, and the data behind it when that has another name. A page without findings is skipped.
const TELL = [["travel", "Travel"], ["places", "Places"], ["chapters", "Chapters"], ["evolution", "Year by year"], ["relations", "Relationships"], ["groups", "Groups"], ["graph", "Graph"], ["people", "Chats"], ["passed", "Passed on"], ["taste", "Shared taste"], ["profile", "Findings"], ["interests", "Interests", "drift"], ["asking", "Where you ask"], ["curious", "Rabbit holes"], ["patterns", "Patterns", "links"],
  ["rhythm", "Rhythm"], ["sleep", "Sleep"], ["kinds", "Kinds of days"], ["reflexes", "What follows what"], ["meanwhile", "At the same time"], ["fitness", "Fitness"], ["attention", "Attention"], ["scrolling", "Scrolling"], ["algorithm", "The algorithm"], ["channels", "Channels"], ["games", "Games"], ["songs", "Songs"], ["spotify", "Spotify"], ["companies", "Companies"], ["facebook", "Facebook"], ["discord", "Discord"], ["messenger", "Messenger"], ["instagram", "Instagram"], ["google", "Google"], ["tiktok", "TikTok"], ["chatgpt", "ChatGPT"], ["claude", "Claude"], ["x", "X"]];
const OTHER = [["life", "Your life"], ["wrapped", "Wrapped"], ["day", "One day"], ["photos", "Photos"], ["settings", "Settings"], ["body", "Body and time"], ["connect", "Connect"], ["explore", "Explore"], ["records", "Records"], ["sql", "SQL"]];

// A service whose color name is taken by something else on the page (a percentage) gets the quiet text color.
const tone = s => /%$/.test(getComputedStyle(document.documentElement).getPropertyValue(stain(s).slice(4, -1)).trim()) ? "var(--dim)" : stain(s);

// The same day always deals the same order, and the next day another one.
function deal(list, seed) { let h = 2166136261; for (const c of seed) h = Math.imul(h ^ c.charCodeAt(0), 16777619); const roll = () => { h = Math.imul(h ^ h >>> 15, 2246822507) ^ h >>> 13; return (h >>> 0) / 4294967296; }, out = [...list]; for (let i = out.length - 1; i > 0; i--) { const j = Math.floor(roll() * (i + 1)); [out[i], out[j]] = [out[j], out[i]]; } return out; }
const things = (n, b = num(n)) => [b, n === 1 ? " thing" : " things"];
const dated = t => String(t).split(/(\{[\d-]+\})/).map(x => /^\{\d{4}-\d\d-\d\d\}$/.test(x) ? link(date(x.slice(1, -1)), () => openDay(x.slice(1, -1)), "link") : x.replace(/[{}]/g, ""));

// What moves by itself: the picture while it is on screen, otherwise the findings, never both. One choice pauses all of it and is remembered in this browser.
let paused = false, watching = []; try { paused = localStorage.getItem("home-still") === "yes"; } catch { /* not kept */ }
const wake = () => { watching = watching.filter(f => f() !== false); };
document.addEventListener("visibilitychange", wake); calm.addEventListener("change", wake); new MutationObserver(wake).observe(document.documentElement, { attributeFilter: ["class"] });
const pause = on => { paused = on; try { localStorage.setItem("home-still", on ? "yes" : "no"); } catch { /* not kept */ } wake(); };

// A number runs from what it says to what it should say.
function roll(b, to, ms = 260) {
  cancelAnimationFrame(b.frame); clearTimeout(b.late); const from = b.shown ?? to, put = v => { b.shown = v; b.textContent = num(Math.round(v)); }; if (from === to || still() || document.hidden) return put(to);
  const start = performance.now(), step = now => { const t = clamp((now - start) / ms, 0, 1); put(from + (to - from) * (1 - (1 - t) ** 3)); if (t < 1) b.frame = requestAnimationFrame(step); }; b.frame = requestAnimationFrame(step); b.late = setTimeout(() => { cancelAnimationFrame(b.frame); put(to); }, ms + 120);
}

// Days the picture stops at by itself. They only name services, counts, channels, games and places, because someone else may be looking.
const MOMENT = {
  first: m => [`${nice(m.source)} starts here`, `The first thing from it in your data is from ${date(m.day)}.`],
  busy: m => [`Your busiest day on ${nice(m.source)}`, `${num(m.n)} things on ${date(m.day)}. A usual day there has ${num(m.usual)}.`],
  back: m => ["The day the most came back", `${num(m.n)} things from people and apps on ${date(m.day)}. A usual day has ${num(m.usual)}.`],
  gap: m => [`${num(m.n)} days with nothing`, `The longest gap in your data, between ${date(m.after)} and ${date(m.day)}.`],
  watch: m => [`${num(m.n)} videos from ${m.name}`, `In the week of ${date(m.day)}. That is the most from one channel in a week.`],
  listen: m => [`${num(m.n)} songs by ${m.name} in a week`, `In the week of ${date(m.day)}. That is the most from one artist in a week.`],
  game: m => [`${m.name}, ${num(m.n)} times in a week`, `In the week of ${date(m.day)}. That is the most for any game.`],
  far: m => [`${num(m.n)} km from your usual area`, `The furthest place in your data is ${/^near/.test(m.name) ? "" : "in "}${m.name}. You were there on ${date(m.day)}.`],
};
const TURN = { who: "who you wrote to", what: "what you looked up", when: "the hours you kept", much: "how much you did" }, both = l => l.length > 1 ? `${l.slice(0, -1).join(", ")} and ${l.at(-1)}` : l[0];

// The picture. Move over it to open up any week, click to open the busiest day of it. Arrow keys do the same.
// The whole of it is drawn once and kept. While something moves only the part around the light is drawn again, and nothing is drawn while it is at rest.
function mirror(d, seed, arrive) {
  const canvas = el("canvas", { "aria-hidden": "true" }), slit = el("i", { class: "slit", "aria-hidden": "true" }), size = d.best.length, FOOT = 26;
  const box = el("div", { class: "halves", role: "slider", tabindex: 0, "aria-label": "Your history, left to right", "aria-valuemin": 0, "aria-valuemax": size - 1 }, canvas, slit), title = el("h2"), line = el("p", { class: "did" }), small = el("div", { class: "bits" }), pic = el("div", { class: "shot" }), open = el("button", { type: "button", class: "chip" }), says = el("div", { class: "says" }, el("div", {}, title, line, small, open), pic);
  const at = i => { const t = new Date(d.start + "T12:00Z"); t.setUTCDate(t.getUTCDate() + i * d.step); return t.toISOString().slice(0, 10); }, where = day => clamp(Math.floor(Math.round((new Date(day) - new Date(d.start)) / 864e5) / d.step), 0, size - 1), sum = (side, i) => side.reduce((n, s) => n + s[i], 0), soft = s => s.map((v, i) => (2 * v + (s[i - 1] ?? v) + (s[i + 1] ?? v)) / 4), two = d.back > .02;
  const sides = [d.out, d.came].map(side => side.map(soft)), totals = sides.map(side => Array.from({ length: size }, (_, i) => sum(side, i))), order = [...totals[0], ...totals[1]].sort((a, b) => a - b), high = Math.sqrt(order[Math.floor(order.length * .997)] || 1), sofar = []; for (let i = 0, n = 0; i < size; i++) sofar.push(n += sum(d.out, i) + sum(d.came, i));
  const flat = document.createElement("canvas"), xs = new Float32Array(size), up = new Float32Array(size), off = new Float32Array(size), moments = deal(d.moments ?? [], seed).map(m => ({ ...m, i: where(m.day) })), asked = new Map();
  let now = d.best.reduce((b, _, i) => sum(d.out, i) + sum(d.came, i) > sum(d.out, b) + sum(d.came, b) ? i : b, 0), only = null, tops = [], colors = [], W = 0, H = 0, r = 1, mid = 0, gap = 0, R = 0, room = 0, wide = 0;
  let x = 0, goal = 0, lens = 0, lensTo = 0, pull = 0, fast = 0, pullTo = 0, veil = 0, veilTo = 0, grown = 0, held = false, frame = 0, last = 0, timer = 0, later = 0, turn = 0, mode = "rest", over = false, visible = false, stopAt = 0, speed = 1, turns = null, wait = 0;
  const X = i => size > 1 ? i * gap : W / 2, glow = s => s ? tone(s) : "var(--ink)";

  function layers(g, a, b) {   // both sides between two weeks, at the places in xs, up and off
    for (const k of [0, 1]) for (let j = 0, under = null; j < tops[k].length; j++) {
      const top = tops[k][j], s = k ? 1 : -1, y = (t, i) => mid + off[i] + s * ((t ? t[i] * up[i] : 0) + 1.5); if (!top) continue;
      g.globalAlpha = (only == null || only === j ? 1 : .1) * (k ? .72 : 1); g.fillStyle = colors[j]; g.beginPath();
      if (size === 1) g.rect(W * .3, y(top, 0), W * .4, y(under, 0) - y(top, 0));
      else { g.moveTo(xs[a], y(under, a)); g.lineTo(xs[a], y(top, a)); for (let i = a + 1; i <= b; i++) g.quadraticCurveTo(xs[i - 1], y(top, i - 1), (xs[i - 1] + xs[i]) / 2, (y(top, i - 1) + y(top, i)) / 2); g.lineTo(xs[b], y(top, b)); g.lineTo(xs[b], y(under, b)); g.lineTo((xs[b - 1] + xs[b]) / 2, (y(under, b - 1) + y(under, b)) / 2); for (let i = b - 1; i > a; i--) g.quadraticCurveTo(xs[i], y(under, i), (xs[i - 1] + xs[i]) / 2, (y(under, i - 1) + y(under, i)) / 2); }
      g.fill(); under = top;
    }
    g.globalAlpha = 1;
  }
  function measure() {   // everything that only changes with the size, the colors or the chosen service
    const css = getComputedStyle(box); W = box.clientWidth; H = box.clientHeight; if (!W) return false; r = devicePixelRatio || 1; gap = size > 1 ? W / (size - 1) : 0; R = Math.min(190, W * .34); mid = (H - FOOT) * (two ? .54 : .88); wide = says.offsetWidth; colors = d.names.map(s => css.getPropertyValue(tone(s).slice(4, -1)));
    tops = sides.map((side, k) => { room = (k ? H - FOOT - mid - 6 : mid - 8) / 1.14; let under = new Float32Array(size); return side.map(s => { if (!s.some(Boolean)) return null; under = under.map((v, i) => totals[k][i] ? v + s[i] * Math.min(1, Math.sqrt(totals[k][i]) / high) * room / totals[k][i] : 0); return under; }); });
    for (const c of [canvas, flat]) { c.width = Math.round(W * r); c.height = Math.round(H * r); }
    for (let i = 0; i < size; i++) { xs[i] = X(i); up[i] = 1; off[i] = 0; }
    const g = flat.getContext("2d"); g.setTransform(r, 0, 0, r, 0, 0); layers(g, 0, size - 1); g.fillStyle = css.getPropertyValue("--dim"); g.font = `14px ${css.getPropertyValue("--body")}`; g.textBaseline = "bottom";   // names under the picture, as many as fit
    let free = -9, before = ""; for (let i = 0; i < size; i++) { const t = at(i), name = d.step === 7 ? t.slice(0, 4) : date(t.slice(0, 7)); if (name === before) continue; const first = !before; before = name; const w = g.measureText(name).width, px = size > 1 ? X(i) : 0; if (first && d.step === 7 && +t.slice(5, 7) > 10) continue; if (px > free && px + w < W) { g.fillText(name, px, H); free = px + w + 18; } }
    return true;
  }
  function draw() {
    const g = canvas.getContext("2d"), C = canvas.width, low = Math.round((H - FOOT) * r), zone = W * .35, edge = grown * (W + zone), growing = grown < 1, few = gap > 8 || size === 1; let a = 0, b = 0;
    if (growing) [a, b] = few ? [0, W] : [edge - zone, edge]; else if (lens > .004 || Math.abs(pull) > .1) [a, b] = few ? [0, W] : [x - R, x + R];
    a = clamp(a, 0, W); b = clamp(b, 0, W); const A = Math.round(a * r), B = Math.round(b * r); g.setTransform(1, 0, 0, 1, 0, 0); g.clearRect(0, 0, C, canvas.height);
    if (A > 0) g.drawImage(flat, 0, 0, A, low, 0, 0, A, low); if (B < C && !growing) g.drawImage(flat, B, 0, C - B, low, B, 0, C - B, low); g.drawImage(flat, 0, low, C, canvas.height - low, 0, low, C, canvas.height - low);
    if (B > A) {
      const i0 = size > 1 ? clamp(Math.floor(a / gap) - 1, 0, size - 1) : 0, i1 = size > 1 ? clamp(Math.ceil(b / gap) + 1, 0, size - 1) : 0, k = 3.2 * lens;
      for (let i = i0; i <= i1; i++) { const p = X(i); if (growing) { xs[i] = p; up[i] = 1 - (1 - clamp((edge - p) / zone, 0, 1)) ** 3; off[i] = 0; continue; } const s = Math.min(1, Math.abs(p - x) / R), to = (k + 1) * s / (k * s + 1), q = (1 - to * to) ** 2; xs[i] = s < 1 && size > 1 ? x + Math.sign(p - x) * to * R : p; up[i] = 1 + .14 * lens * q; off[i] = pull * q; }   // weeks close to the light spread out, the ones at the rim give way
      g.save(); g.beginPath(); g.rect(A, 0, B - A, low); g.clip(); g.setTransform(r, 0, 0, r, 0, 0); layers(g, i0, i1); g.restore();
    }
    if (veil > .01) { g.save(); g.beginPath(); g.rect(Math.round(x * r), 0, C, low); g.clip(); g.globalCompositeOperation = "destination-in"; g.fillStyle = `rgba(0,0,0,${1 - .84 * veil})`; g.fillRect(0, 0, C, low); g.restore(); }
    says.classList.toggle("unborn", growing); const to = growing ? Math.min(edge, W) : x; slit.style.transform = `translateX(${to}px)`; says.style.transform = W > 760 ? `translateX(${clamp((growing ? goal : x) - 24, 0, Math.max(0, W - wide))}px)` : "";
  }
  const ease = (v, to, k, dt) => Math.abs(to - v) < .002 ? to : v + (to - v) * (1 - Math.exp(-k * dt));
  function step(t) {
    frame = 0; if (!box.isConnected) return; const dt = clamp((t - last) / 1000, .001, .04); last = t;
    if (grown < 1) { grown = Math.min(1, grown + dt / 1.7); if (grown === 1) { x = W; rest(4500); } }
    else {
      if (mode === "play" && !wait) travel(dt);
      const far = Math.abs(goal - x); x = held || far < .3 ? goal : x + (goal - x) * (1 - Math.exp(-5 * dt)); lens = ease(lens, !held && far > R * .4 ? Math.min(lensTo, .15) : lensTo, 9, dt); veil = ease(veil, veilTo, 7, dt);
      fast += (-240 * (pull - pullTo) - 13 * fast) * dt; pull += fast * dt; if (Math.abs(pull - pullTo) < .08 && Math.abs(fast) < 1.5) { pull = pullTo; fast = 0; }
    }
    draw(); if (grown < 1 || x !== goal || lens !== lensTo || pull !== pullTo || veil !== veilTo || (mode === "play" && !wait)) frame = requestAnimationFrame(step);
  }
  const settle = () => { cancelAnimationFrame(frame); frame = 0; grown = 1; x = goal; lens = lensTo; pull = pullTo; veil = veilTo; fast = 0; if (W) draw(); }, run = () => { if (still() || document.hidden) return settle(); if (!frame) { last = performance.now(); frame = requestAnimationFrame(step); } };

  const nOut = el("b", { class: "roll" }), nCame = el("b", { class: "roll" }), put = (n, ...kids) => n.replaceChildren(...kids.flat(9).filter(k => k || k === 0)); let opens = null; open.addEventListener("click", () => opens?.());
  const say = (h, text, label, go, week = false) => { says.classList.toggle("week", week); title.textContent = h; put(line, text); small.replaceChildren(); pic.replaceChildren(); clearTimeout(later); opens = go; open.hidden = !go; open.textContent = label ?? ""; };
  function mark(i) { now = clamp(i, 0, size - 1); goal = X(now); box.setAttribute("aria-valuenow", now); const from = at(now); box.setAttribute("aria-valuetext", `${d.step === 7 ? `Week of ${date(from)}` : long(from)}, ${things(sum(d.out, now)).join("")} you did, ${num(sum(d.came, now))} came back`); }
  function tell(i, quiet) {   // one week. Names of people only when somebody asked for this week
    mark(i); const from = at(now), out = sum(d.out, now), came = sum(d.came, now), by = d.names.map((s, j) => [d.out[j][now] + d.came[j][now], s]).sort((a, b) => b[0] - a[0])[0], [who, what, name] = d.said[now], best = d.best[now]; slit.style.setProperty("--c", out + came ? glow(by[1]) : "var(--ink)"); roll(nOut, out); roll(nCame, came);
    say(d.step === 7 ? `Week of ${date(from)}` : long(from), out + came ? ["You did ", things(out, nOut), two && [" and ", nCame, " came back"], `, mostly on ${nice(by[1])}.`, !quiet && who && [" You wrote to ", link(who, () => about({ who: name }), "link"), " most."], !quiet && what && [" ", link(what, () => about({ topic: what }), "link"), " came up more than usual."]] : "Nothing recorded.", d.step === 7 ? `Open ${date(best)}, its busiest day` : "Open this day", best && (() => openDay(best)), !quiet);
    if (!quiet && best) { const mine = ++turn; later = setTimeout(async () => { const x = await pieces(now).catch(() => null); if (mine !== turn || !x || !small.isConnected) return; put(small, x.bits.filter(b => b[0] !== "person").slice(0, 2).map(([k, t, , o]) => el("p", {}, el("span", { text: BIT[k][0] }), link(t, () => about(o), "link soft")))); const p = x.photos.length && photos(x.photos.slice(0, 1)); if (p) pic.append(p); if (!still()) for (const n of [small, pic]) n.animate([{ opacity: 0, transform: "translateY(10px)" }, { opacity: 1, transform: "none" }], { duration: 320, easing: "cubic-bezier(.16,1,.3,1)" }); }, 170); }
  }
  function pieces(i) {   // small things from the busiest day of a week, read a quarter of a year at a time
    const k = Math.floor(i / 13); if (!asked.has(k)) { const days = d.best.slice(k * 13, k * 13 + 13).filter(Boolean); asked.set(k, get("home", { days: days.join() }).then(x => x.days).catch(e => { asked.delete(k); throw e; })); } return asked.get(k).then(x => x[d.best[i]]);
  }
  function show(m) { turn++; mark(m.i); slit.style.setProperty("--c", glow(m.source)); const [h, t] = MOMENT[m.what](m); say(h, t, "Open this day", () => openDay(m.day)); }
  const hop = () => { const m = moments[stopAt++ % moments.length]; held = false; lensTo = still() ? 0 : 1; pullTo = 0; show(m); run(); };

  // At rest it goes from one moment to the next, unless a hand, the keyboard or the Pause button holds it.
  const free = () => box.isConnected && visible && !document.hidden && !paused && !still() && mode === "rest" && moments.length > 1 && !over && !box.contains(document.activeElement) && !says.contains(document.activeElement);
  function rest(ms = 5000) { clearTimeout(timer); if (free()) timer = setTimeout(() => { if (free()) { hop(); rest(7500); } }, ms); }
  function hand(i, y) { clearTimeout(timer); if (mode === "stopped") { mode = "rest"; veilTo = 0; dress(); } grown = 1; lensTo = still() ? 0 : 1; pullTo = y == null || still() ? 0 : clamp((y - mid) * .13, -15, 15); if (i !== now || !says.classList.contains("week")) tell(i); }
  function leave() { held = false; lensTo = pullTo = 0; run(); rest(); }

  // Playing travels through all of it and waits where one chapter ends and the next begins.
  function travel(dt) {
    const from = travelled, takes = clamp(size * .07, 8, 44); travelled = Math.min(size - 1, travelled + dt * speed * (size - 1) / takes); const t = turns?.find(t => t.i > from && t.i <= travelled); if (t) travelled = t.i;
    mark(Math.floor(travelled)); goal = x = travelled * gap; if (t) { lensTo = 1; say(`A new chapter, ${date(t.from.slice(0, 7))}`, t.text, "See all chapters", () => go("chapters")); wait = setTimeout(() => { wait = 0; if (mode === "play") { lensTo = 0; run(); } }, 4200 / Math.sqrt(speed)); return; }
    if (travelled >= size - 1) { mode = "rest"; veilTo = 0; over = false; say(`Up to ${date(at(size - 1).slice(0, 7))}`, `${things(d.n).join("")} in all.`); dress(); return rest(7000); }
    const name = date(at(now).slice(0, d.step === 7 ? 7 : 10)); if (title.textContent !== name) say(name, things(sofar[now], nOut).concat(" so far")); nOut.shown = sofar[now]; nOut.textContent = num(sofar[now]);
  }
  let travelled = 0;
  function play() {
    if (mode === "play") return stop(); clearTimeout(timer); cancelAnimationFrame(nOut.frame); clearTimeout(nOut.late); turn++; if (mode === "rest") travelled = 0; mode = "play"; held = false; grown = 1; veilTo = 1; lensTo = pullTo = 0; title.textContent = ""; slit.style.setProperty("--c", "var(--ink)"); goal = x = travelled * gap; dress(); run();
    turns ??= []; if (!turns.asked) { turns.asked = true; get("chapters").then(c => { turns.push(...c.chapters.slice(1).map(c => { const what = [...new Set(c.change.map(x => TURN[x[1]]))]; return { i: where(c.from), from: c.from, text: what.length ? `What changed most and stayed changed: ${both(what)}.` : "Several things changed here at once, and stayed changed." }; })); }).catch(() => {}); }
  }
  function stop() { if (mode !== "play") return; mode = "stopped"; clearTimeout(wait); wait = 0; lensTo = 0; dress(); run(); }

  const pointed = e => { const b = box.getBoundingClientRect(); return [clamp(e.clientX - b.x, 0, b.width), e.clientY - b.y]; }; let slid = false;
  const reach = e => { const [px, y] = pointed(e); if (mode === "play") { if (e.buttons || e.type === "pointerdown") { travelled = size > 1 ? px / gap : 0; clearTimeout(wait); wait = 0; lensTo = 0; run(); } return; } held = true; hand(size > 1 ? Math.round(px / gap) : 0, y); goal = size > 1 ? px : W / 2; run(); };
  box.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") over = true; }); box.addEventListener("pointermove", e => { if (e.pointerType === "mouse" || e.buttons) { if (e.buttons) slid = true; reach(e); } }); box.addEventListener("pointerdown", e => { slid = false; if (e.pointerType !== "mouse" || mode === "play") reach(e); });
  box.addEventListener("pointerleave", () => { over = false; if (mode !== "play") leave(); }); box.addEventListener("pointercancel", () => { if (mode !== "play") leave(); }); says.addEventListener("pointerenter", e => { if (e.pointerType === "mouse") over = true; }); says.addEventListener("pointerleave", () => { over = false; rest(); });
  for (const n of [box, says]) { n.addEventListener("focusin", () => clearTimeout(timer)); n.addEventListener("focusout", () => setTimeout(() => { if (n === box && mode !== "play" && !over) leave(); else rest(); })); }
  box.addEventListener("click", e => { if (e.pointerType === "mouse" && !slid && mode !== "play" && d.best[now]) openDay(d.best[now]); });
  box.addEventListener("keydown", e => { const by = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -13, PageUp: 13 }[e.key], to = by ? now + by : e.key === "Home" ? 0 : e.key === "End" ? size - 1 : null; if (to != null) { stop(); held = false; hand(clamp(to, 0, size - 1)); goal = X(now); run(); } else if (e.key === "Enter" && d.best[now]) openDay(d.best[now]); else if (e.key === " " && !starts.hidden) play(); else return; e.preventDefault(); });

  const starts = el("button", { type: "button", class: "chip", onclick: play }), holds = el("button", { type: "button", class: "chip", onclick: () => { if (still()) return hop(); pause(!paused); if (!paused) { hop(); rest(7500); } } }), speeds = el("span", { class: "speeds", role: "group", "aria-label": "Speed" }, [1, 2, 4].map(n => el("button", { type: "button", "aria-pressed": n === 1, text: `${n}×`, onclick: e => { speed = n; for (const b of speeds.children) b.setAttribute("aria-pressed", b === e.currentTarget); } })));
  function dress() { const on = mode !== "rest"; starts.hidden = still() || size < 14; starts.textContent = mode === "play" ? "Pause" : on ? "Keep playing" : "Play the years"; if (d.step === 1 && !on) starts.textContent = "Play the days"; speeds.hidden = !on; holds.hidden = on || moments.length < 2; holds.textContent = still() ? "Show another moment" : paused ? "Resume replay" : "Pause replay"; }
  const look = new IntersectionObserver(([e]) => { visible = e.isIntersecting; if (!visible) stop(); if (!box.isConnected) look.disconnect(); wake(); }, { threshold: .4 }); look.observe(box);
  watching.push(() => { if (W && !box.isConnected) return false; dress(); if (document.hidden || still()) { stop(); clearTimeout(timer); if (W) settle(); } else if (grown === 1) rest(); front = visible && !document.hidden && box.isConnected; });
  new ResizeObserver(() => { const first = !W; if (!box.isConnected || !measure()) return; if (!first) { goal = mode === "rest" ? X(now) : travelled * gap; x = goal; return draw(); } goal = X(now); if (still() || document.hidden) return settle(); arrive?.(); run(); setTimeout(() => { if (grown < 1) { settle(); rest(4500); } }, 2600); }).observe(box);   // drawn anyway when the browser holds back the frames
  if (moments.length) show(moments[stopAt++]); else tell(now, true); dress();
  const keys = el("div", { class: "threads", role: "group", "aria-label": "Show one service" }, d.names.map((s, j) => el("button", { type: "button", "aria-pressed": "false", style: { "--c": tone(s) }, text: nice(s), onclick: e => { only = only === j ? null : j; for (const b of e.currentTarget.parentNode.children) b.setAttribute("aria-pressed", b === e.currentTarget && only != null); measure(); draw(); } })));
  return [box, says, el("div", { class: "below" }, d.names.length > 1 ? keys : el("i"), el("div", { class: "row" }, speeds, starts, holds))];
}
let front = false;   // the picture is on screen, so the findings keep still

// What this hour usually holds, with the whole day beside it. Only when the data is recent and clear enough to say it.
function hour(h, today) {
  if (!h || new Date(today) - new Date(h.end) > 45 * 864e5) return null; const node = el("div", { class: "hour" }); let shown = -1;
  const fill = () => {
    if (shown >= 0 && !node.isConnected) return false; const t = new Date().getHours(); if (t === shown) return; shown = t; const top = h.top[t], any = h.any[t], high = Math.max(...h.any, 1), name = `${String(t).padStart(2, "0")}:00`, days = n => `${num(n)} of the last ${num(h.of)} days with data`;
    const text = top ? [`After ${name} you're ${top[1] >= h.of / 2 ? "usually" : "often"} on `, link(nice(top[0]), () => go(top[0]), "link"), `, on ${days(top[1])}.`] : any <= h.of * .1 ? [`After ${name} you rarely do anything, only on ${days(any)}.`] : null; node.hidden = !text;
    if (text) node.replaceChildren(el("div", { class: "clock", "aria-hidden": "true" }, h.any.map((n, i) => el("i", { class: i === t ? "on" : null, style: { "--h": n / high, "--c": top ? tone(top[0]) : "var(--ink)" } }))), el("p", {}, ...text));
  }; fill(); watching.push(fill); return node;
}

// One box for everything: a name, a subject, a place, a date or a page. Anything else becomes a search through your own words.
function finder(find, seed) {
  const all = [...[...TELL, ...OTHER].map(([p, t]) => [t, "Page", () => go(p)]), ...Object.entries(find).flatMap(([kind, list]) => list.map(t => [t.replace(/ \(group\)$/, ""), kind, () => about(kind === "Subject" ? { topic: t } : ["Person", "Channel", "Artist"].includes(kind) ? { who: t } : { q: t })]))].map(([t, kind, open]) => ({ t, kind, open, p: plain(t) }));
  const list = el("ul", { id: "found", role: "listbox", "aria-label": "Suggestions", hidden: "" }), box = el("input", { type: "search", role: "combobox", "aria-expanded": "false", "aria-controls": "found", "aria-autocomplete": "list", "aria-label": "Find a person, place, subject, date or page", placeholder: "A person, place, subject, date or page", autocomplete: "off", spellcheck: "false" }); let on = -1, hits = [];
  const ideas = Object.keys(find).map(k => deal(all.filter(x => x.kind === k).slice(0, 40), seed)[0]).filter(Boolean);   // an empty box offers one real thing of each kind
  const pad = n => String(n).padStart(2, "0"), real = d => !isNaN(new Date(d + "T12:00Z")) && new Date(d + "T12:00Z").toISOString().slice(0, 10) === d;
  function when(q) {
    let m; if (m = /^(\d{4})-(\d\d?)-(\d\d?)$/.exec(q)) { const d = `${m[1]}-${pad(m[2])}-${pad(m[3])}`; return real(d) ? [long(d), () => openDay(d)] : null; }
    if (/^(19|20)\d\d$/.test(q)) return [`All of ${q}`, () => about(whole(q))];
    const w = q.split(/[\s,]+/), i = w.map(x => x.length > 2 ? MONTHS.findIndex(n => n.startsWith(x)) : -1), k = i.findIndex(x => x >= 0), y = w.find(x => /^(19|20)\d\d$/.test(x)), day = w.find(x => /^\d\d?(st|nd|rd|th)?$/.test(x)); if (k < 0 || !y || w.length > 3) return null;
    const mo = `${y}-${pad(i[k] + 1)}`, d = day && `${mo}-${pad(parseInt(day))}`; return d ? real(d) ? [long(d), () => openDay(d)] : null : [date(mo), () => about(month(mo))];
  }
  function look() {
    const q = plain(box.value); on = -1; if (!q) hits = ideas; else {
      const d = when(q), score = x => x.p === q ? 0 : x.p.startsWith(q) ? 1 : x.p.includes(" " + q) ? 2 : q.length > 2 && x.p.includes(q) ? 3 : 9; hits = all.map((x, i) => [score(x), i, x]).filter(x => x[0] < 9).sort((a, b) => a[0] - b[0] || a[1] - b[1]).slice(0, 6).map(x => x[2]);
      if (d) hits.unshift({ t: d[0], kind: "Date", open: d[1] }); hits.push({ t: `Everything with “${box.value.trim()}”`, kind: "", open: () => about({ q: box.value.trim() }) });
    }
    list.hidden = !hits.length; box.setAttribute("aria-expanded", hits.length > 0); list.replaceChildren(...hits.map((h, i) => el("li", { id: "f" + i, role: "option", "aria-selected": "false", onpointerdown: e => { e.preventDefault(); }, onclick: h.open }, el("span", { text: h.t }), el("small", { text: h.kind })))); move(q ? 0 : -1);
  }
  const move = i => { on = i; [...list.children].forEach((li, j) => li.setAttribute("aria-selected", j === i)); i < 0 ? box.removeAttribute("aria-activedescendant") : box.setAttribute("aria-activedescendant", "f" + i); };
  box.addEventListener("input", look); box.addEventListener("focus", look); box.addEventListener("click", () => list.hidden && look()); box.addEventListener("blur", () => { list.hidden = true; box.setAttribute("aria-expanded", "false"); });
  box.addEventListener("keydown", e => { if (e.key === "ArrowDown" || e.key === "ArrowUp") { if (hits.length) { e.preventDefault(); move(on < 0 ? e.key === "ArrowDown" ? 0 : hits.length - 1 : (on + (e.key === "ArrowDown" ? 1 : -1) + hits.length) % hits.length); } } else if (e.key === "Enter") hits[on]?.open(); else if (e.key === "Escape") { list.hidden = true; box.setAttribute("aria-expanded", "false"); } });
  return el("div", { class: "finder" }, box, list);
}

// One thing at a time, with a way to the next. The old one leaves to the left as the new one comes in.
function deck(title, show, next, extra) {
  const stage = el("div", { class: "one", "aria-live": "polite" }), turn = async (fresh = false, self = false) => { const x = next(self); if (!x) return false; stage.setAttribute("aria-live", self ? "off" : "polite"); const quick = still() || document.hidden; if (!fresh && !quick) await stage.animate([{ opacity: 1 }, { opacity: 0, transform: "translateX(-24px)" }], { duration: 140, easing: "ease-in" }).finished.catch(() => {}); stage.replaceChildren(...show(x, () => turn()).flat(9).filter(Boolean)); if (!quick) stage.animate([{ opacity: 0, transform: "translateX(32px)" }, { opacity: 1, transform: "none" }], { duration: 420, easing: "cubic-bezier(.16,1,.3,1)" }); return true; };
  return { node: el("section", { class: "deck" }, el("div", { class: "top" }, el("h2", { text: title }), extra), stage), turn };
}

const PEOPLE = new Set(["relations", "groups", "graph", "people", "passed", "taste", "chapters", "messenger", "facebook", "discord", "instagram"]);   // their findings are about people, so they only show when asked for
function findings(seed, find) {
  const order = deal(TELL, seed), have = [], running = new Set(), seen = {}, names = (find.Person ?? []).flatMap(w => [w.replace(/ \(group\)$/, ""), ...w.endsWith("(group)") ? [] : [w.split(" ")[0]]]).filter(w => w.length > 2).map(plain); let i = 0, over = false, visible = false, timer = 0, length = 0;
  const safe = (page, x) => { const t = ` ${plain(x.join(" ")).replace(/[^\p{L}\p{N}]+/gu, " ")} `; return !PEOPLE.has(page) && !names.some(n => t.includes(` ${n.replace(/[^\p{L}\p{N}]+/gu, " ").trim()} `)); };
  const more = async () => { while (i < order.length) { const [page, name, from = page] = order[i++]; let d; try { d = await get(from); } catch { continue; } const told = (Array.isArray(d.told) ? d.told : []).filter(x => Array.isArray(x) && typeof x[0] === "string"); if (told.length) { have.push(...told.map(x => ({ page, name, t: x[0], text: x[1], n: 0, safe: safe(page, x.slice(0, 2).map(String)) }))); return true; } } return false; };
  const ahead = () => { while (i < order.length && running.size + new Set(have.filter(h => !seen[h.page]).map(h => h.page)).size < 2) { const p = more().finally(() => running.delete(p)); running.add(p); } };   // two pages are read in advance, so the next one is there when asked for
  const left = () => have.some(h => !h.n), next = self => { const from = self ? have.filter(h => h.safe) : have; if (!from.length || (self && from.length < 2)) return null; const x = from.reduce((a, b) => (b.n - a.n || (seen[b.page] ?? 0) - (seen[a.page] ?? 0)) < 0 ? b : a); x.n++; seen[x.page] = (seen[x.page] ?? 0) + 1; length = x.t.length + String(x.text ?? "").length; return x; };
  const holds = el("button", { type: "button", class: "chip", onclick: () => pause(!paused) }), it = deck("Something about you", ({ page, name, t, text }, again) => [el("p", { class: "told" }, link(t, () => go(page), "bare")), text && el("p", { class: "lead" }, dated(text)), el("div", { class: "row" }, el("button", { type: "button", class: "chip", text: `Open ${name}`, onclick: () => go(page) }), el("button", { type: "button", class: "chip", text: "Show me another", onclick: async e => { const b = e.currentTarget; if (b.ariaBusy === "true") return; b.ariaBusy = "true"; ahead(); if (!left() && running.size) { b.textContent = "Reading another page"; while (!left() && running.size) await Promise.race(running); } await again(); it.node.querySelector(".one .chip:last-child")?.focus({ preventScroll: true }); ahead(); } }))], next, holds);
  // It changes by itself, slowly, and never while it is being read with the pointer or the keyboard on it.
  const free = () => it.node.isConnected && visible && !front && !document.hidden && !paused && !still() && !over && !it.node.querySelector(".one").contains(document.activeElement), rest = () => { clearTimeout(timer); if (free()) timer = setTimeout(async () => { if (free()) { ahead(); await it.turn(false, true); rest(); } }, 9000 + 45 * length); };
  it.node.addEventListener("pointerenter", () => { over = true; clearTimeout(timer); }); it.node.addEventListener("pointerleave", () => { over = false; rest(); }); it.node.addEventListener("focusout", () => setTimeout(rest));
  let begun = false; const look = new IntersectionObserver(([e]) => { begun ||= it.node.isConnected; visible = e.isIntersecting; if (!it.node.isConnected) look.disconnect(); wake(); }, { threshold: .6 }); look.observe(it.node.querySelector(".one")); watching.push(() => { if (begun && !it.node.isConnected) return false; holds.hidden = still(); holds.textContent = paused ? "Resume" : "Pause"; holds.setAttribute("aria-label", paused ? "Resume changing by itself" : "Pause changing by itself"); rest(); });
  it.node.querySelector(".one").append(note("Looking through your pages")); (async () => { while (!have.some(h => h.safe) && await more()); if (have.length) { await it.turn(true, have.filter(h => h.safe).length > 1); if (!have.some(h => h.n)) await it.turn(true); ahead(); rest(); } else it.node.hidden = true; })(); return it.node;
}

const LOST = { person: ["You wrote to them on", w => ({ who: w })], channel: ["You watched this channel on", w => ({ who: w })], artist: ["You played this artist on", w => ({ who: w })], video: ["You played this on", w => ({ q: w })], search: ["You searched for this on", w => ({ q: w })], game: ["You opened this game on", w => ({ q: w })] };
function gone(list, seed) {
  if (!list?.length) return null; const kinds = deal([...new Set(list.map(x => x.kind))], seed), rows = []; for (let r = 0; rows.length < list.length; r++) for (const k of kinds) { const own = deal(list.filter(x => x.kind === k), seed + k); if (own[r]) rows.push(own[r]); }
  let i = 0; const it = deck("Gone quiet", (x, again) => [el("p", { class: "told" }, link(x.name, () => about(LOST[x.kind][1](x.name)), "bare")), el("p", { class: "lead" }, `${LOST[x.kind][0]} ${num(x.days)} different days. The last was `, link(date(x.last), () => openDay(x.last), "link"), ", and there is nothing after it in your data."), rows.length > 1 && el("div", { class: "row" }, el("button", { type: "button", class: "chip", text: "Show me another", onclick: () => { again(); setTimeout(() => it.node.querySelector(".chip")?.focus({ preventScroll: true }), 190); } }))], () => rows[i++ % rows.length]);
  it.turn(true); return it.node;
}

// Photos of one day in a loose pile. They settle one after the other when they come into view, the ones behind from further away.
const settling = new IntersectionObserver(list => { for (const { target, isIntersecting } of list) if (isIntersecting) { settling.unobserve(target); target.classList.remove("far"); if (!still()) [...target.children].reverse().forEach((n, k, all) => { const deep = all.length - 1 - k; n.animate([{ opacity: 0, translate: `${40 + deep * 34}px ${26 + deep * 18}px`, scale: .82 - deep * .08 }, { opacity: 1, translate: "0 0", scale: 1 }], { duration: 760 + deep * 120, delay: k * 130, easing: "cubic-bezier(.16,1,.3,1)", fill: "backwards" }); }); } }, { rootMargin: "0px 0px -12% 0px" });
function pile(list) { if (!list?.length) return null; const p = photos(list); p.classList.add("pile"); [...p.children].forEach((n, i) => n.style.setProperty("--i", i)); if (!still()) p.classList.add("far"); settling.observe(p); return p; }

const BIT = { person: ["You sent", (t, n, o) => [`${num(n)} messages to `, link(t, () => about(o), "link soft")]], search: ["You searched"], ai_prompt: ["You asked an AI"], watch: ["You watched"], listen: ["You listened to"], song: ["You asked what was playing"], game: ["You played"], post: ["You posted"] };
async function before(today) {
  const { today: d } = await get("home", { today }); if (!d?.years?.length) return null; const name = new Date(today + "T12:00Z").toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
  const row = y => el("li", {}, link(y.day.slice(0, 4), () => openDay(y.day), "bare"), el("div", {}, d.off > 0 && el("p", { class: "dim", text: long(y.day) }), el("dl", {}, y.bits.map(([k, t, n, o]) => [el("dt", { text: BIT[k][0] }), el("dd", {}, BIT[k][1]?.(t, n, o) ?? link(t, () => about(o), "link soft"))])), link(`All ${num(y.n)} things you did`, () => openDay(y.day), "link soft dim")), pile(y.photos)), few = d.years.slice(0, 3), rest = d.years.slice(3), list = el("ol", {}, few.map(row));
  return el("section", { class: "before" }, el("h2", { text: d.off ? `Around ${name}, in earlier years` : `${name}, in earlier years` }), list, rest.length > 0 && el("button", { type: "button", class: "chip", text: `Show ${rest.length} more`, onclick: e => { e.currentTarget.remove(); const more = rest.map(row); list.append(...more); more[0].querySelector("button").focus(); } }));
}

// What arrived since the last time this page was open with fewer records. Only the counts are remembered, in this browser.
function fresh(sources) {
  const now = Object.fromEntries(sources); let old = null; try { old = JSON.parse(localStorage.getItem("home")); } catch { /* starts over */ }
  const same = old && JSON.stringify(old.now) === JSON.stringify(now), past = same ? old.past : old?.now ?? null, day = same ? old.day : iso(new Date()); try { localStorage.setItem("home", JSON.stringify({ now, past, day })); } catch { /* not kept */ }
  const more = past ? sources.map(([s, n]) => [s, n - (past[s] ?? 0)]).filter(x => x[1] > 0) : []; if (!more.length || Date.now() - new Date(day) > 7 * 864e5) return null;
  return el("p", { class: "new" }, "Newly added: ", more.map(([s, n], i) => [i > 0 && ", ", link(`${num(n)} from ${nice(s)}`, () => go(s), "link")]), ".");
}

export async function home() {
  const d = await get("home"), today = iso(new Date());
  const button = (text, page) => el("button", { type: "button", class: "go", text, onclick: () => go(page) });
  if (!d.n && d.measured) return [head(`${num(d.measured)} days measured`, "So far there are only daily measurements, such as steps. Home fills up with a service that keeps what you did, like Google or Instagram."), el("div", { class: "more center" }, button("Open Body and time", "body"), button("Connect a service", "connect"))];
  if (!d.n) return [head("Nothing to show yet", "Mirror draws this page from your own data. Connect a service first."), el("div", { class: "more center" }, button("Connect a service", "connect"))];
  const two = d.back > .02, days = el("div", { hidden: "" }); before(today).then(n => { if (n) { days.append(n); days.hidden = false; } }).catch(() => {});
  const count = n => { const b = el("b", { class: "roll", text: num(n) }); b.to = n; return b; }, all = count(d.n), on = count(d.days), arrive = () => { for (const b of [all, on]) { b.style.minWidth = b.offsetWidth + "px"; b.shown = 0; roll(b, b.to, 1700); } };   // the totals count up while the picture draws itself
  return [el("div", { class: "front" }, el("div", { class: "says-so" }, el("h1", { text: d.title ? d.title : two ? "What you did, and what came back" : `${num(d.days)} ${d.days === 1 ? "day" : "days"} in one line` }), el("div", { class: "beside" }, el("p", { class: "lead" }, ...two ? ["Above the line is what you did, below it what people and apps sent you. ", ...things(d.n, all), " on ", on, d.days === 1 ? " day." : " days."] : ["Taller means more happened. ", ...things(d.n, all), " in all."]), hour(d.hours, today))), mirror(d, today, arrive), fresh(d.sources), finder(d.find, today)), findings(today, d.find), days, gone(d.lost, today)];
}
