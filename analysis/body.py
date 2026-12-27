"""Body and time: every daily measurement a service kept, and how they go together with each other, with the nights around them and with what else the day held."""
import math, statistics as st
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, timedelta
from operator import mul
from .common import DAYS, rows
from .frame import DO
from .habits import linked
from .signs import EPOCH, long, minutes, sure
from .watched import ranked

FULL = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")
MOVING = ("steps", "metres walked", "floors climbed", "minutes of exercise", "move minutes")   # counted by a phone or a watch. A day without any of them wasn't measured, and a day with only some had none of the others
PART = {"minutes in voice": "talking", "minutes playing": "playing", "minutes with Claude": "asking an AI", "minutes of music": "listening to music"}   # what the importers' own measurements are a part of, so that neither is held against the other
CALL = {"steps": ("Steps", "steps"), "metres walked": ("Distance on foot", "distance on foot"), "floors climbed": ("Floors climbed", "floors climbed"), "minutes of exercise": ("Exercise", "exercise"), "move minutes": ("Time moving", "time moving"), "minutes of music": ("Music", "music"), "minutes of podcasts": ("Podcasts", "podcasts")}
LEAST, WEAK = 90, .1   # days a comparison needs, and the smallest link worth a mention
number = lambda s: (date.fromisoformat(s) - EPOCH).days
iso = lambda d: str(EPOCH + timedelta(d))


def happens(name): return name.startswith("minutes") and name not in MOVING   # time spent on something: no entry means none, not unknown


def measured(db):
    """{name: {day number: value}}. Two services that measured the same day saw the same thing, so the higher one counts."""
    out = defaultdict(dict)
    for name, d, v in db.execute("select name, day, max(value) from metric group by 1,2 order by 2"): out[name][number(d)] = v
    return dict(out)


def twins(db, m):
    """{measurement: the activity it is the minutes of}, found by their days: a service that writes down both a thing and its minutes does so on the same days. The same thing measured in two ways says nothing new about itself."""
    act = {k: what for what, ks in DO.items() for k in ks}; days, out = defaultdict(set), {}
    for s, k, d in db.execute(f"select distinct source, kind, day from rec where kind in ({','.join('?' * len(act))})", list(act)): days[s, k].add(number(d))
    for name, s in db.execute("select distinct name, source from metric").fetchall():
        if name not in m or not happens(name): continue
        mine = m[name].keys(); near = max(((min(sum(d in v or d + 1 in v for d in mine) / len(mine), sum(d in mine or d - 1 in mine for d in v) / len(v)), act[k]) for (q, k), v in days.items() if q == s), default=(0, None))   # what starts after midnight can count for the evening before
        if near[0] >= .8: out[name] = near[1]
    return out


def whole(m):
    """The same, with a zero on the days that are known to have had none."""
    seen, out = sorted(set().union(*(m[k] for k in MOVING if k in m))), {}
    for k, v in m.items():
        lo, hi = min(v), max(v); days = range(lo, hi + 1) if happens(k) else [d for d in seen if lo <= d <= hi] if k in ("floors climbed", "minutes of exercise") else v; out[k] = {d: v.get(d, 0) for d in days}
    return out


def beyond(v):
    """{day: how far it is from the same weekday in the six weeks before and after}, so that seasons, school years and weekends don't make a link."""
    by, out = defaultdict(list), {}
    for d in sorted(v): by[d % 7].append(d)
    for line in by.values():
        for i, d in enumerate(line):
            near = [v[x] for x in line[max(0, i - 6):i + 7] if x != d and abs(x - d) <= 42]
            if len(near) >= 4: out[d] = v[d] - st.fmean(near)
    return out


def ranks(v):
    """Places instead of sizes, so one extreme day can't make a link. Equal values share their place."""
    order = sorted(v); first = {}; n = Counter(v)
    for i, x in enumerate(order): first.setdefault(x, i)
    return [first[x] + (n[x] - 1) / 2 for x in v]


def luck(p, q):
    """How big a link gets when the days don't belong together: one side slides along the other, in many steps, and what is left is chance. Habits come in streaks that last for weeks, and this keeps every one of them."""
    n = len(p); a, b = st.fmean(p), st.fmean(q); p, q = [x - a for x in p], [x - b for x in q]; size = math.sqrt(sum(map(mul, p, p)) * sum(map(mul, q, q))) or 1
    return math.sqrt(st.fmean((sum(map(mul, p, q[k:] + q[:k])) / size) ** 2 for k in range(20, n - 20, max(1, (n - 40) // 60))))


def compare(a, b, x, y):
    """One pair on the days both are known. a and b are the values, x and y how far they are from normal. The quarter of days with the least of the first against the quarter with the most, or without against with when it mostly doesn't happen."""
    days = sorted(x.keys() & y.keys())
    if len(days) < LEAST: return None
    p, q = ranks([x[d] for d in days]), ranks([y[d] for d in days]); r, n = linked(p, q); half = len(days) // 2
    if st.pstdev(p[:half]) and st.pstdev(p[half:]) and st.pstdev(q[:half]) and st.pstdev(q[half:]): lasts = st.correlation(p[:half], q[:half]) * r > 0 and st.correlation(p[half:], q[half:]) * r > 0
    else: lasts = False
    split = sum(not a[d] for d in days) >= .4 * len(days); order = sorted(days, key=x.get); k = len(days) // 4
    low, high = ([d for d in days if not a[d]], [d for d in days if a[d]]) if split else (order[:k], order[-k:])
    if min(len(low), len(high)) < 20: return None
    level, mid = st.fmean(b[d] for d in days), st.fmean(y[d] for d in days); at = lambda g: max(0, level + st.fmean(y[d] for d in g) - mid)
    lo, hi = at(low), at(high); best = max(high, key=lambda d: y[d] * (1 if r > 0 else -1))
    return {"r": round(r, 3), "z": r / max(1 / math.sqrt(n), luck(p, q)), "n": len(days), "low": round(lo, 2), "high": round(hi, 2), "split": split, "lasts": lasts and (hi - lo) * r > 0, "day": best}


def together(db, m):
    """Every measurement against the others, the hours of what they did, and the nights before and after. All of it is tested as one lot, so trying many pairs doesn't turn luck into a finding."""
    from .rest import quiet
    if not m: return []
    same = twins(db, m); part = PART | same; data = whole(m); have = {k for k, v in data.items() if len(v) >= LEAST}; kind = {k: d for d, ks in DO.items() for k in ks}; hours = defaultdict(Counter)
    for what, d in {(kind[k], d, h): (kind[k], d) for k, d, h in db.execute(f"select distinct kind, day, hour from rec where kind in ({','.join('?' * len(kind))})", list(kind))}.values(): hours[what][number(d)] += 1
    does = {k: {d: v.get(d, 0) for d in range(min(v), max(v) + 1)} for k, v in hours.items() if len(v) >= LEAST}
    rest = quiet(minutes(db)); start, long_ = {d: v[1] for d, v in rest.items()}, {d: v[0] for d, v in rest.items()}; far = {k: beyond(data[k]) for k in have}; also = {k: beyond(v) for k, v in does.items()}
    group = lambda k: "moving" if k in MOVING else part.get(k, k); shift = lambda v, n: {d + n: x for d, x in v.items()}; todo = []; names = sorted(have, key=lambda k: (k not in MOVING, k))
    for i, a in enumerate(names):
        todo += [("day", a, b, data[a], data[b], far[a], far[b]) for b in names[i + 1:] if group(a) != group(b)]
        todo += [("day", a, b, data[a], does[b], far[a], also[b]) for b in does if group(a) != b and not any(same.get(k) == b for k in have)]   # minutes beat hours when both exist
    for what, v in (("start", start), ("length", long_)):
        if len(v) < LEAST: continue
        y = beyond(v); before, normal = shift(v, 1), shift(y, 1)
        todo += [("before", what, k, before, data[k], normal, far[k]) for k in names] + [("after", k, what, data[k], v, far[k], y) for k in names]
    found = [{"when": w, "a": a, "b": b, **c} for w, a, b, p, q, x, y in todo if (c := compare(p, q, x, y))]; good = sure([f["z"] for f in found]); out = []
    for i, f in enumerate(found):
        if i in good and f.pop("lasts") and abs(f["r"]) >= WEAK: f.pop("z"); f["day"] = iso(f["day"]); f["title"] = said(f); f["groups"] = [group(f["a"]), group(f["b"])]; out.append(f)
    return sorted(out, key=lambda f: -abs(f["r"]))


def call(k): return CALL.get(k) or ((f"Time {k.removeprefix('minutes ')}", f"time {k.removeprefix('minutes ')}") if k.startswith("minutes") else (k[:1].upper() + k[1:], k))


def with_(f):
    noun = call(f["a"])[1]; return f"days with more {noun}" if not f["split"] else f"days you spent {noun}" if happens(f["a"]) else f"days with {noun}"


def other(f): return "on days without" if f["split"] else "after the earliest nights" if f["a"] == "start" else "after the shortest nights" if f["a"] == "length" else "on the days with the least"


def said(f):
    up = f["r"] > 0; more = lambda k: "More" if up else "Fewer" if k in ("steps", "floors climbed") else "Less"
    if f["when"] == "after": return f"{('Later' if up else 'Earlier') if f['b'] == 'start' else ('Longer' if up else 'Shorter')} nights after {with_(f)}"
    if f["when"] == "before": return f"{more(f['b'])} {call(f['b'])[1]} after a {'late' if f['a'] == 'start' else 'long'} night"
    return f"{more(f['b'])} {call(f['b'])[1]} on {with_(f)}"


def shown(k, v):
    """A value the way people say it."""
    if k == "start": h = round(v * 60) % 1440; return f"{h // 60:02}:{h % 60:02}"
    if k == "length" or k in DO: return long(v)
    if k.startswith("minutes") or k == "move minutes": return long(v / 60)
    return f"{v / 1000:.1f} km" if k == "metres walked" else f"{v:,.0f}" if v >= 10 else f"{v:.1f}"


def stride(m):
    """Metres per step, from the days with enough of both for one missed walk not to matter."""
    if "steps" not in m or "metres walked" not in m: return None
    v = [m["metres walked"][d] / s for d, s in m["steps"].items() if s >= 1500 and d in m["metres walked"]]
    return {"cm": round(st.median(v) * 100), "days": len(v)} if len(v) >= 30 and .3 < st.median(v) < 1.3 else None


def body(db, a):
    m, out, shape = measured(db), [], []; weight = sorted(m.pop("weight", {}).items())
    for k, v in m.items():
        line = sorted(v.items()); best, week = max(line, key=lambda x: x[1]), defaultdict(list); typical = round(st.median(v.values()), 1); say = f"{best[1]:,.0f} {k}" if not k.startswith("minutes") else f"{long(best[1] / 60)} {k.removeprefix('minutes ')}"; every = whole(m)[k] if happens(k) else v; month = defaultdict(list)
        for d, x in v.items(): week[(EPOCH + timedelta(d)).weekday()].append(x)
        for d, x in every.items(): month[iso(d)[:7]].append(x)
        shape.append({"name": k, "label": call(k)[0], "from": iso(line[0][0]), "to": iso(line[-1][0]), "days": len(v), "typical": typical, "best": [iso(best[0]), round(best[1], 1)], "series": [[iso(d), round(x, 1)] for d, x in line], "months": [[k_, round(st.fmean(x), 1)] for k_, x in sorted(month.items())], "every": happens(k), "week": [[DAYS[w], round(st.median(x), 1)] for w, x in sorted(week.items())] if len(v) >= 56 and len(week) == 7 else []})
        if len(v) >= 14 and typical and not any(iso(best[0]) in t for _, _, t in out): out.append((.35 + min(.4, best[1] / typical / 25), f"{say} in one day", f"Your record, on {{{iso(best[0])}}}. That's {best[1] / typical:.0f} times your usual day, out of {len(v):,} {'days with any' if happens(k) else 'measured days'}."))
        if len(v) >= 56 and len(week) == 7:
            logs = {w: [math.log1p(x) for x in xs] for w, xs in week.items()}; all_ = [x for xs in logs.values() for x in xs]; z = {w: (st.fmean(x) - st.fmean(all_)) / (st.stdev(all_) / math.sqrt(len(x))) for w, x in logs.items() if len(x) >= 5 and st.stdev(all_)}
            w = max(z, key=lambda w: abs(z[w]), default=None)
            if w is not None and abs(z[w]) > 2.9: out.append((.5, f"{FULL[w]} is your {'highest' if z[w] > 0 else 'lowest'} day for {call(k)[1]}", f"Usually {shown(k, st.median(week[w]))}, against {shown(k, typical)} over the whole week."))
    pairs, seen = together(db, m), set()
    for f in pairs:   # the clearest one of each kind: steps and distance would say the same thing twice
        f["other"] = other(f); f["words"] = [shown(f["b"], f["low"]), shown(f["b"], f["high"])]
        if (key := (f["when"], *f["groups"])) in seen: f["again"] = True; continue
        seen.add(key)
        if len(seen) <= 3: out.append((.6 + abs(f["r"]) / 2, f["title"], f"{f['words'][1]} on average, against {f['words'][0]} {other(f)}. Over {f['n']:,} days, each compared with the same weekday in the weeks around it. It doesn't show which one leads to the other."))
    if s := stride(m): out.append((.32, f"Your steps are about {s['cm']} cm long", f"Your distance divided by your steps, over {s['days']:,} days with at least 1,500 of them."))
    return {"weight": [[iso(d), x] for d, x in weight], "metrics": shape, "pairs": pairs, "stride": s, "told": ranked(out)}
