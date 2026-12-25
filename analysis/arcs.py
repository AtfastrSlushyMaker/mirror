"""How the owner's subjects rise, peak, fade and come back, on which app they start, and the longest dives into one of them.
The subjects come from subjects.py, so nobody has to list any. Every step corrects for how much there is in the data on that day."""
import math, re, statistics as st
from collections import Counter, defaultdict
from datetime import date
from .common import rows
from .once import once
from .phrases import TOKEN, private
from .subjects import ASKED, subjects

TYPED = ("search", "video_search", "ai_search", "store_search", "image_search", "map_search", "ai_prompt")
HOT = 6            # a subject has a hold on someone while it comes up this many times more often than it usually does
BREAK = 30         # days without a single sign of it that end a hold
SITTING = 30 * 60  # a pause this long ends a dive
apart = lambda a, b: (date.fromisoformat(b) - date.fromisoformat(a)).days
app = lambda source, kind: "youtube" if source == "google" and kind in ("watch", "video_like") else source


def holds(hits, load):
    """The runs of days in which a subject had a hold, by the cheapest of two explanations for every day: the usual rate, or HOT times that rate (Kleinberg's burst model).
    hits is a set of days, load is [(day, things done that day)], so a day with ten times as much on it is expected to show it more."""
    low, high = 0.0, 1.0; want = len(hits)
    for _ in range(40):   # the rate per thing that would give exactly this many days
        q = (low + high) / 2
        if sum(1 - (1 - q) ** n for _, n in load) < want: low = q
        else: high = q
    q = (low + high) / 2; up = min(.9, HOT * q)
    if up <= q: return []
    enter = 2 * math.log(max(3, len(load)));   # high enough that days which only fell close together by luck almost never start a hold
    calm, hot, way = 0.0, enter, []
    for d, n in load:
        a, b = (1 - q) ** n, (1 - up) ** n; ca, cb = (-math.log(1 - a), -math.log(1 - b)) if d in hits else (-n * math.log(1 - q), -n * math.log(1 - up))
        way.append((hot < calm, hot <= calm + enter)); calm, hot = min(calm, hot) + ca, min(hot, calm + enter) + cb
    on, runs, state, open_run = [], [], hot < calm, False
    for (d, _), (down, stay) in zip(reversed(load), reversed(way)): on.append((d, state)); state = stay if state else down
    for d, yes in reversed(on):
        if yes and d in hits:
            if runs and open_run and apart(runs[-1][-1], d) <= BREAK: runs[-1].append(d)
            else: runs.append([d])
            open_run = True
        elif not yes: open_run = False
    spot = {d: i for i, (d, _) in enumerate(load)}
    return [(r[0], r[-1], len(r)) for r in runs if len(r) >= 5 and spot[r[-1]] - spot[r[0]] >= .5 * apart(r[0], r[-1])]   # with something on fewer than half of the days, nobody can say when it began or stopped


def silence(on, a, b, load):
    """The longest stretch between two holds without a single sign, as (days, last sign, next sign, start of the next hold). Only when at least half of its days have data, or nobody could tell."""
    signs = sorted(d for d in on if a <= d <= b); n, x, y = max(((apart(p, q), p, q) for p, q in zip(signs, signs[1:])), default=(0, a, b))
    return (n, x, y, b) if n and sum(x < d < y for d, _ in load) >= .5 * (n - 1) else None


@once
def arcs(db, a=None):
    own = {w for _, v in rows(db, "select key, value from info where key like '%_me'") for w in TOKEN.findall(v.lower())}; found, hide = [], private(db)
    for s in subjects(db)["found"]:   # without the owner's own name, and without words that mostly turn up beside searches the import left out
        ws = [w for w in s["words"] if w not in own]
        if len(ws) >= 3 and sum(map(hide, ws[:3])) < 2: found.append({**s, "words": ws, "name": " ".join([w for i, w in enumerate(ws) if not any(w.startswith(v[:-1]) or v.startswith(w[:-1]) or v in w for v in ws[:i])][:3])})   # gta and gta5 say the same thing
    if not found: return {"subjects": [], "dives": [], "deepest": {}, "start": {}, "typical": None}
    where = {w: i for i, s in enumerate(found) for w in s["words"]}; data, load, touched, typed, sizes = [], defaultdict(set), defaultdict(list), defaultdict(set), defaultdict(list)
    for t, d, source, kind, text in db.execute(f"select ts, day, source, kind, lower(substr(text,1,160)) from rec where kind in {ASKED} and text<>'' and text not like 'http%' order by ts, id"):
        load[d].add(text); a = app(source, kind); sizes[a].append(d); hit = [i for i, c in Counter(where[w] for w in set(re.findall(r"[^\W\d_][^\W_]{2,}", text)) if w in where).items() if c >= 2]; data.append((t, d, a, hit))
        for i in hit:
            touched[i].append((t, d, a))
            if kind in TYPED: typed[i].add(d)
    load = sorted((d, len(v)) for d, v in load.items()); began = {a: v[len(v) // 200] for a, v in sizes.items()}; year = Counter(d[:4] for d, _ in load); out, firsts, share, runs, onward = [], Counter(), Counter(), [], Counter()
    for i, s in enumerate(found):
        if len(typed[i]) < 3: continue   # words that only ever sit in titles say more about titles than about the owner
        held = holds(set(s["on"]), load); by = Counter(d[:4] for d in s["on"]); full = [y for y in sorted(year) if year[y] >= 30]; apps = Counter(a for _, _, a in touched[i])
        steps = []
        for a, b, n in held:   # which app it began on, among the apps that already had data by then
            there = {x for x, d in began.items() if apart(d, a) >= 30}
            if len(there) < 2: continue
            order = list(dict.fromkeys(x for _, d, x in touched[i] if a <= d <= b and x in there))
            if order:
                firsts[order[0]] += 1; steps.append(order)
                if len(order) > 1: onward[order[0], order[1]] += 1
        runs += [apart(a, b) + 1 for a, b, _ in held]
        out.append({"name": s["name"], "words": s["words"], "q": s["words"][0], "n": s["n"], "first": s["first"], "last": s["last"], "months": s["months"], "new": s["new"], "holds": [[a, b, n, apart(a, b) + 1] for a, b, n in held],
                    "years": [[int(y), round(by[y] / year[y], 4)] for y in full], "apps": apps.most_common(), "path": steps[0] if steps else []})
        out[-1]["silent"] = [x for x in (silence(s["on"], a[1], b[0], load) for a, b in zip(held, held[1:])) if x]
    end = load[-1][0]
    for s in out:
        last = s["holds"][-1][1] if s["holds"] else None; s["now"] = bool(last) and apart(last, end) <= 30; s["quiet"] = apart(s["last"], end)
    covered = sum(firsts.values()); top, deepest = dives(data, [s["name"] for s in found], {s["name"] for s in out}); lines_of = Counter(a for _, _, a, _ in data if a in firsts); total = sum(lines_of.values())
    return {"subjects": out, "dives": top, "deepest": deepest, "typical": st.median(runs) if len(runs) >= 5 else None, "runs": len(runs),
            "start": {"n": covered, "first": firsts.most_common(), "share": {a: round(n / total, 4) for a, n in lines_of.items()}, "next": [[a, b, n] for (a, b), n in onward.most_common(8) if n >= 2]}, "began": began}


def dives(data, names, real):
    """Sittings, across every app, that stayed on one subject: at least half of what was looked up from the first to the last thing about it. Returns the deepest of all, and the deepest of each year."""
    best, i = [], 0
    while i < len(data):
        j = i + 1
        while j < len(data) and data[j][0] - data[j - 1][0] <= SITTING: j += 1
        spots = defaultdict(list)
        for k in range(i, j):
            for h in data[k][3]: spots[h].append(k)
        for h, ks in spots.items():
            if names[h] in real and len(ks) >= 5 and len(ks) >= .5 * (ks[-1] - ks[0] + 1): best.append({"name": names[h], "day": data[ks[0]][1], "n": len(ks), "minutes": round((data[ks[-1]][0] - data[ks[0]][0]) / 60), "apps": [a for a, _ in Counter(data[k][2] for k in ks).most_common()]})
        i = j
    best.sort(key=lambda b: -b["n"]); seen, out, year = Counter(), [], {}
    for b in best:
        year.setdefault(b["day"][:4], b)
        seen[b["name"]] += 1
        if seen[b["name"]] <= 2 and len(out) < 9: out.append(b)
    return out, year
