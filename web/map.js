// The map: real land and borders on a canvas, with the places on top. Nothing is asked from a map company, so it works offline.
import { columns } from "./charts.js";
import { photos } from "./icons.js";
import { chips, long, openDay } from "./life.js";
import { bars } from "./shapes.js";
import { room, sharp, stage } from "./stage.js";
import { date, el, get, go, args, head, link, note, num, part, stats, tip, untip } from "./ui.js";
import { also, title } from "./watched.js";

const KINDS = { been: ["You were here", "--instagram"], looked: ["Opened on Maps", "--google"], saved: ["Saved or reviewed", "--messenger"], guess: ["Google's guess of where you were", "--rest"] }, RAD = Math.PI / 180, calm = matchMedia("(prefers-reduced-motion: reduce)");
const up = lat => -Math.log(Math.tan(Math.PI / 4 + Math.max(-84, Math.min(84, lat)) * RAD / 2)) / RAD, down = y => (2 * Math.atan(Math.exp(-y * RAD)) - Math.PI / 2) / RAD, about = a => go("about", a), days = n => `${num(n)} ${n === 1 ? "day" : "days"}`;
let world;   // { shapes: [{ name, box, rings }], cities }, in degrees across and the same scale down
async function land() {
  if (world) return world;
  const [t, cities] = await Promise.all(["/world.json", "/cities.json"].map(u => fetch(u).then(r => r.json()))), { scale: [sx, sy], translate: [tx, ty] } = t.transform;
  const arcs = t.arcs.map(a => { let x = 0, y = 0; const o = new Float32Array(a.length * 2); a.forEach(([dx, dy], i) => { o[2 * i] = (x += dx) * sx + tx; o[2 * i + 1] = up((y += dy) * sy + ty); }); return o; });
  const ring = ids => { const o = []; for (const i of ids) { const a = arcs[i < 0 ? ~i : i], n = a.length / 2; for (let j = 0; j < n; j++) { const k = i < 0 ? n - 1 - j : j; o.push(a[2 * k], a[2 * k + 1]); } } for (let i = 2; i < o.length; i += 2) o[i] -= 360 * Math.round((o[i] - o[i - 2]) / 360); return o; };   // the last step keeps shapes whole across the date line
  const shapes = t.objects.countries.geometries.flatMap(g => (g.type === "MultiPolygon" ? g.arcs : g.arcs ? [g.arcs] : []).map(p => { const rings = p.map(ring), r = rings[0], b = [1e9, 1e9, -1e9, -1e9]; for (let i = 0; i < r.length; i += 2) { b[0] = Math.min(b[0], r[i]); b[1] = Math.min(b[1], r[i + 1]); b[2] = Math.max(b[2], r[i]); b[3] = Math.max(b[3], r[i + 1]); } return { name: g.properties.name, box: b, size: (b[2] - b[0]) * (b[3] - b[1]), rings }; }));
  const main = {}; for (const s of shapes) if (s.size > (main[s.name]?.size ?? 0)) main[s.name] = s;
  return world = { shapes, main, named: Object.values(main).sort((a, b) => b.size - a.size), cities: cities.map(([name, lat, lng]) => ({ name, x: lng, y: up(lat) })) };
}

function ground(g, s, css) {
  const [L, T, R, B] = [s.wx(0), s.wy(0), s.wx(s.W), s.wy(s.H)]; g.fillStyle = css("--land"); g.strokeStyle = css("--border"); g.lineWidth = 1; g.lineJoin = "round";
  for (const { box: b, rings } of world.shapes) {
    if (b[0] > R || b[2] < L || b[1] > B || b[3] < T || (b[2] - b[0]) * s.k < .7 && (b[3] - b[1]) * s.k < .7) continue;
    g.beginPath();
    for (const p of rings) { let px = 1e9, py = 1e9; for (let i = 0; i < p.length; i += 2) { const x = s.sx(p[i]), y = s.sy(p[i + 1]); if (i && Math.abs(x - px) + Math.abs(y - py) < 1.4 && i < p.length - 2) continue; i ? g.lineTo(x, y) : g.moveTo(x, y); px = x; py = y; } g.closePath(); }
    g.fill("evenodd"); g.stroke();
  }
}

export async function places() {
  const a = args(), [d, w] = await Promise.all([get("places"), land()]);
  if (!d.home) return [head("Places", "No locations in your data yet. Google Takeout has them if location was on when you searched.")];
  const spots = d.spots.map((s, i) => ({ ...s, i, x: s.lng, y: up(s.lat) })), kinds = Object.keys(KINDS).filter(k => spots.some(s => s.how === k)), show = new Set(kinds.length > 1 ? kinds.filter(k => k !== "guess") : kinds), years = [...new Set(spots.flatMap(s => Object.keys(s.years)))].sort();
  const canvas = el("canvas", { "aria-hidden": "true" }), side = el("aside", { class: "over" }), rule = el("div", { class: "rule", "aria-hidden": "true" }, el("span")), view = el("div", { class: "view", role: "group", "aria-label": "Map. Every area is also a button in the list beside it." }, canvas, rule), frame = el("div", { class: "stage land" }, view, side);
  let year = "", picked = null, over = null, level = null, groups = [], born = new Map(), playing = 0;

  // Spots that would sit on top of each other at this zoom become one ring, split by kind. The groups stay put while the map moves.
  function group(s) {
    const z = Math.ceil(Math.log2(s.k) * 2) / 2, key = `${z} ${year} ${[...show]}`; if (key === level) return; level = key;
    const wide = 46 / 2 ** z, near = new Map(), old = born, now = performance.now(); groups = []; born = new Map();
    const list = spots.filter(p => show.has(p.how) && (!year || p.years[year])).sort((p, q) => q.days - p.days || p.i - q.i);
    for (const p of list) {
      const cx = Math.floor(p.x / wide), cy = Math.floor(p.y / wide); let best = null, far = wide;
      for (let i = -1; i < 2; i++) for (let j = -1; j < 2; j++) for (const g of near.get(`${cx + i} ${cy + j}`) ?? []) { const r = Math.hypot(g.x - p.x, g.y - p.y); if (r < far) { far = r; best = g; } }
      if (best) best.own.push(p); else { const g = { x: p.x, y: p.y, own: [p] }, k = `${cx} ${cy}`; near.set(k, [...near.get(k) ?? [], g]); groups.push(g); }
    }
    for (const g of groups) { g.r = g.own.length > 1 ? 11 + Math.min(10, Math.log2(g.own.length) * 1.3) : 6 + Math.min(4, Math.sqrt(g.own[0].days) * .5); const id = `${g.own[0].i} ${g.own.length}`; born.set(id, old.get(id) ?? now); g.born = born.get(id); }
  }

  function paint(s) {
    group(s); const g = sharp(canvas, s), look = getComputedStyle(frame), memo = {}, css = c => memo[c] ??= look.getPropertyValue(c), ink = css("--ink"), now = performance.now(); ground(g, s, css);
    const free = room(s), font = css("--display"), seen = groups.map(p => ({ p, x: s.sx(p.x), y: s.sy(p.y) })).filter(({ x, y }) => x > -30 && y > -30 && x < s.W + 30 && y < s.H + 30); let moving = false;
    for (const { p, x, y } of seen) {
      const t = calm.matches ? 1 : Math.max(0, Math.min(1, (now - p.born) / 260)), r = Math.max(3, p.r * (1 - (1 - t) ** 3)), one = p.own.length === 1, lit = p === over || p.own.includes(picked); moving ||= t < 1; free(x, y, r * 1.8, r * 1.8, true);
      if (one) { g.globalAlpha = p.own[0].how === "guess" ? .75 : 1; g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = css(KINDS[p.own[0].how][1]); g.fill(); g.lineWidth = 2; g.strokeStyle = css("--field"); g.stroke(); }
      else {
        g.beginPath(); g.arc(x, y, r, 0, 7); g.fillStyle = css("--field"); g.fill(); g.lineWidth = 4.5; let from = -Math.PI / 2;
        for (const k of kinds) { const n = p.own.filter(q => q.how === k).length; if (!n) continue; const to = from + n / p.own.length * Math.PI * 2; g.beginPath(); g.arc(x, y, r - 2.2, from, to); g.strokeStyle = css(KINDS[k][1]); g.stroke(); from = to; }
        if (t > .6) { g.fillStyle = ink; g.textAlign = "center"; g.textBaseline = "middle"; g.font = `600 ${p.own.length > 999 ? 10 : p.own.length > 99 ? 11 : 12}px ${font}`; g.fillText(p.own.length, x, y + .5); }
      }
      g.globalAlpha = 1; if (lit) { g.beginPath(); g.arc(x, y, r + 4, 0, 7); g.lineWidth = 2; g.strokeStyle = ink; g.stroke(); }
    }
    const words = room(s), write = (text, x, y, size, color, weight = 600, over) => { g.font = `${weight} ${size}px ${font}`; const wide = g.measureText(text).width; if (!(over || free(x, y, wide + 8, size + 5)) || !words(x, y, wide + 8, size + 5)) return false; g.textAlign = "center"; g.textBaseline = "middle"; g.lineJoin = "round"; g.lineWidth = 4; g.strokeStyle = css("--field"); g.strokeText(text, x, y); g.fillStyle = color; g.fillText(text, x, y); return true; };
    const on = (x, y) => x > 0 && y > 0 && x < s.W && y < s.H, hx = s.sx(d.home.lng), hy = s.sy(up(d.home.lat));
    const mark = (text, x, y, size, weight) => { const spots = [[0, -13], [0, 14], [0, -28], [0, 28]]; return spots.some(([i, j]) => write(text, x + i, y + j, size, ink, weight)) || write(text, x, y - 26, size, ink, weight, true); };   // names of towns stay readable even in a crowd of dots
    if (s.k > 60 && on(hx, hy)) mark("Home", hx, hy, 15, 700);
    if (s.k > 14) for (const c of w.cities) { const x = s.sx(c.x), y = s.sy(c.y); if (on(x, y) && mark(c.name, x, y, 14, 600) && !seen.some(q => Math.hypot(q.x - x, q.y - y) < q.p.r + 4)) { g.beginPath(); g.arc(x, y, 2.4, 0, 7); g.fillStyle = ink; g.fill(); } }
    if (s.k > 1200) for (const { p, x, y } of seen) if (p.own.length === 1 && p.own[0].names[0] && !p.own[0].typed) { const n = short(p.own[0].names[0]); write(n, x, y + p.r + 10, 13, css("--dim")); }
    if (s.k < 400) for (const c of w.named) { const [x0, y0, x1, y1] = c.box, x = s.sx((x0 + x1) / 2), y = s.sy((y0 + y1) / 2); if (on(x, y) && (x1 - x0) * s.k > c.name.length * 7) write(c.name, x, y, 15, css("--dim")); }
    const km = 111.32 * Math.cos(down(s.y) * RAD) / s.k * 110, size = 10 ** Math.floor(Math.log10(km)), n = [5, 2, 1].find(k => k * size <= km) * size; rule.style.width = n / km * 110 + "px"; rule.firstChild.textContent = n >= 1 ? `${num(n)} km` : `${num(Math.round(n * 1000))} m`;
    if (moving) s.soon();
  }
  const short = n => { const s = n.split(",")[0].trim() || n; return s.length > 30 ? s.slice(0, 29) + "…" : s; }, whole = [-168, up(74), 180, up(-54)], nation = w.main[d.home.country];
  // The first view holds three quarters of the days, so it fits someone who stays in one street and someone who crosses a country.
  const usual = (() => { const near = spots.filter(p => p.how !== "guess" || kinds.length === 1).map(p => [Math.max(Math.abs(p.x - d.home.lng), Math.abs(p.y - up(d.home.lat))), p.days]).sort((p, q) => p[0] - q[0]), all = near.reduce((n, p) => n + p[1], 0); let sum = 0; const r = Math.max(.08, Math.min(3, near.find(p => (sum += p[1]) >= all * .75)?.[0] ?? .3)), y = up(d.home.lat); return [d.home.lng - r, y - r, d.home.lng + r, y + r]; })();
  const s = stage(view, { paint, min: innerWidth > 900 ? 2 : .9, max: 4000, bounds: () => [-180, up(82), 180, up(-60)], ready: () => { panel(); if (a.lat && a.lng) { const x = +a.lng, y = up(+a.lat); s.fly(x, y, 600, 0); const p = spots.filter(p => show.has(p.how)).map(p => [Math.hypot(p.x - x, p.y - y), p]).sort((p, q) => p[0] - q[0])[0]; if (p?.[0] < .05) pick(p[1], false); } else s.fit(usual, 0, 10); },
    tap: e => { const g = find(e); if (!g) return clear(); if (g.own.length === 1) pick(g.own[0], false); else { open(g.own, null); spread(g.own); } } });
  const panel = () => { s.right = frame.clientWidth > 900 ? side.offsetWidth + 16 : 0; s.soon(); };
  const find = e => { const [x, y] = s.at(e); return groups.map(g => [Math.hypot(s.sx(g.x) - x, s.sy(g.y) - y) - g.r, g]).filter(([r]) => r < 7).sort((p, q) => p[0] - q[0])[0]?.[1]; };
  const spread = (own, least = .006) => { const xs = own.map(p => p.x), ys = own.map(p => p.y), x = (Math.min(...xs) + Math.max(...xs)) / 2, y = (Math.min(...ys) + Math.max(...ys)) / 2, r = Math.max(least, (Math.max(...xs) - Math.min(...xs)) / 2), v = Math.max(least, (Math.max(...ys) - Math.min(...ys)) / 2); s.fit([x - r, y - v, x + r, y + v]); };
  view.addEventListener("pointermove", e => { if (view.classList.contains("moving") || e.pointerType === "touch") return; const g = e.target.closest(".over") ? null : find(e) ?? null; if (g) { const own = g.own, n = own.find(p => p.names[0]); tip(e, own.length > 1 ? `${num(own.length)} places` : n ? short(n.names[0]) : KINDS[own[0].how][0], own.length > 1 ? kinds.map(k => [num(own.filter(p => p.how === k).length), KINDS[k][0], `var(${KINDS[k][1]})`]).filter(r => r[0] !== "0") : [[days(own[0].days), KINDS[own[0].how][0], `var(${KINDS[own[0].how][1]})`]]); } else untip(); if (g !== over) { over = g; canvas.style.cursor = g ? "pointer" : ""; s.soon(); } });
  view.addEventListener("pointerleave", () => { untip(); over = null; s.soon(); }); frame.addEventListener("keydown", e => { if (e.key === "Escape" && picked !== null) clear(); });

  const swatch = k => el("i", { class: "dot", style: { "--c": `var(${KINDS[k][1]})` } }), span = p => p.first === p.last ? link(date(p.first), () => openDay(p.first)) : [link(date(p.first), () => openDay(p.first)), " to ", link(date(p.last), () => openDay(p.last))], put = (...kids) => { const held = side.contains(document.activeElement); side.scrollTop = 0; side.replaceChildren(...kids.flat(9).filter(Boolean)); if (held) { side.firstChild.tabIndex = -1; side.firstChild.focus({ preventScroll: true }); } }, back = () => el("button", { type: "button", class: "chip", text: "All areas", onclick: clear });
  const row = (text, small, onclick, k) => el("li", {}, el("button", { type: "button", class: "link soft", onclick }, k && swatch(k), text), small && el("small", { text: small }));
  const called = p => p.names[0] ? short(p.names[0]) : `${KINDS[p.how][0]}, no name`;
  function pick(p, fly = true) {
    picked = p; if (!show.has(p.how)) toggle(p.how); if (fly) s.fly(p.x, p.y, Math.max(s.k, 900)); s.soon();
    put(el("h3", { text: called(p) }), el("p", { class: "dim" }, swatch(p.how), `${KINDS[p.how][0]} on ${days(p.days)}`), el("p", {}, span(p)), p.names.length > 1 && note(`Also ${p.names.slice(1).map(short).join(" and ")}.`), p.how === "been" && note("Only good to about a kilometre."),
      el("div", { class: "row" }, el("button", { type: "button", class: "go", text: "See everything about it", onclick: () => about({ lat: p.lat, lng: p.lng, reach: p.how === "been" || p.how === "guess" ? .006 : .0012 }) }), back()));
  }
  function open(own, r) {   // a crowded ring or one of the areas
    picked = own[0]; const list = [...own].sort((p, q) => !!q.names[0] - !!p.names[0] || q.days - p.days), top = [...new Map(list.filter(p => p.names[0]).reverse().map(p => [called(p).toLowerCase(), p])).values()].reverse().slice(0, 12), bare = own.filter(p => !p.names[0]).length;
    put(el("h3", { text: r?.name ?? `${num(own.length)} places` }), r ? [note([r.been && `Your phone was there on ${days(r.been)}`, r.looked && `${r.been ? "you" : "You"} opened it on Maps on ${days(r.looked)}`].filter(Boolean).join(", and ") + "."), el("p", {}, span(r)),
        el("div", { class: "row" }, el("button", { type: "button", class: "go", text: "See everything from here", onclick: () => about({ lat: ((r.box[1] + r.box[3]) / 2).toFixed(3), lng: ((r.box[0] + r.box[2]) / 2).toFixed(3), reach: (Math.max(.005, (r.box[2] - r.box[0]) / 2, (r.box[3] - r.box[1]) / 2) + .001).toFixed(3) }) }), back()),
        r.people?.length > 0 && [el("h4", { text: "Who you wrote to on those days" }), el("div", { class: "row" }, chips(r.people, who => about({ who })))], r.photos?.length > 0 && [el("h4", { text: "Photos you sent on those days" }), photos(r.photos)], r.on?.length > 0 && [el("h4", { text: "Latest days there" }), el("div", { class: "row" }, r.on.map(x => el("button", { type: "button", class: "chip", text: date(x), onclick: () => openDay(x) })))]] : el("div", { class: "row" }, back()),
      top.length > 0 && [el("h4", { text: "Places in it" }), el("ul", {}, top.map(p => row(called(p), days(p.days), () => pick(p), p.how)))], bare > 0 && note(`${num(bare)} ${bare === 1 ? "place has" : "places have"} no name.`)); s.soon();
  }
  function clear() {
    picked = null; s.soon(); put(el("h3", { text: `${d.areas.length === 40 ? "Your top 40" : num(d.areas.length)} ${d.areas.length === 1 ? "area" : "areas"}` }), note("Worked out from how close the places are to each other. Pick one to go there."),
      el("ul", {}, d.areas.map(r => row(r.name, [r.been && `there on ${days(r.been)}`, r.looked && `opened on ${days(r.looked)}`].filter(Boolean).join(", "), () => visit(r), r.been >= r.looked ? "been" : "looked"))));
  }
  const visit = r => { const [x0, y0, x1, y1] = r.box, own = spots.filter(p => p.how !== "guess" && p.lng >= x0 && p.lng <= x1 && p.lat >= y0 && p.lat <= y1); open(own, r); spread(own, .02); };

  const buttons = {}, toggle = k => { show.has(k) ? show.delete(k) : show.add(k); buttons[k].setAttribute("aria-pressed", show.has(k)); s.soon(); }; for (const k of kinds) buttons[k] = el("button", { type: "button", class: "toggle", "aria-pressed": show.has(k), style: { "--c": `var(${KINDS[k][1]})` }, text: KINDS[k][0], onclick: () => toggle(k) });
  // The years under the map. Taller means more places. Play goes through them one by one.
  const count = y => spots.filter(p => p.how !== "guess" && p.years[y]).length, tall = Math.max(1, ...years.map(count)), marks = new Map(["", ...years].map(y => [y, el("button", { type: "button", "aria-pressed": y === year, "aria-label": y ? `${y}, ${num(count(y))} places` : "All years", class: y ? null : "all", onclick: () => { stop(); set(y); } }, y && el("i", { style: { height: `${3 + 33 * Math.sqrt(count(y) / tall)}px` } }), el("span", { text: y || "All years" }))]));
  const set = y => { marks.get(year).setAttribute("aria-pressed", "false"); year = y; marks.get(y).setAttribute("aria-pressed", "true"); s.soon(); }, play = el("button", { type: "button", class: "chip", text: "Play the years", onclick: () => playing ? stop() : start() }), stop = () => { clearTimeout(playing); playing = 0; play.textContent = "Play the years"; };
  const start = () => { play.textContent = "Stop"; let i = 0; const step = () => { if (!frame.isConnected) return stop(); if (i === years.length) { stop(); return set(""); } set(years[i++]); playing = setTimeout(step, 1300); }; step(); };
  const jump = (text, box, label) => el("button", { type: "button", class: "fit", text, "aria-label": label, onclick: () => s.fit(box, 900, 10) });
  clear(); view.append(s.buttons(jump("Home", usual, "Go to your usual area"), nation && jump(nation.name.length > 14 ? "Country" : nation.name, nation.box, `Show all of ${nation.name}`), jump("World", whole, "Show the whole world"))); new ResizeObserver(panel).observe(frame);
  const been = d.areas.filter(r => r.been).length, known = d.span.reduce((n, r) => n + r[1], 0);
  return [title(d.told, "Places"), el("div", { class: "bar kinds" }, Object.values(buttons)), frame, years.length > 1 && el("div", { class: `years${years.length > 12 ? " many" : ""}`, role: "group", "aria-label": "Year" }, play, marks.get(""), el("div", { class: "strip" }, years.map(y => marks.get(y)))), stats([known > 0 && [num(known), "days your phone's place is known", () => go("travel")], been > 0 && [num(been), been === 1 ? "area you were in" : "areas you were in"], [num(spots.filter(p => p.how === "looked").length), "places opened on Maps"], d.trips.length > 0 && [num(d.trips.length), "times away from home"]].filter(Boolean)),
    note("Your own position is only good to about a kilometre and only exists for the days a search saved it. For directions, Google keeps the middle of the map you had open, so those dots can sit beside the real address."), also(d.told),
    d.often.length > 0 && part("Places you keep opening", "The same name on Maps, by the number of different days.", bars(d.often.map(o => [o.name.slice(0, 60), [o.days]]), { names: ["days"], pick: q => about({ q }) })),
    d.outings && part("When you ask for directions", d.outings.sure ? null : "Days with at least one route, by weekday. The differences are small enough to be chance.", columns(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"], [["Days", "var(--data)", d.outings.days]], { h: 220, pick: wd => go("records", { kind: "directions", wd }) })),
    d.trips.length > 0 && part("Away from home", "Days your phone was more than about 40 km from its usual place.", el("div", { class: "cards" }, d.trips.map(t => el("button", { type: "button", onclick: () => t.days > 1 ? about({ from: t.from, to: t.to }) : openDay(t.from) }, el("h3", { text: t.name.replace(/^near /, "Near ") }), note(`${long(t.from)}${t.days > 1 ? `, seen on ${t.days} days until ${date(t.to)}` : ""}`)))))];
}
