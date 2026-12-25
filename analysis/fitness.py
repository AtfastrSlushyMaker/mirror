"""Fitness: steps, distance, activity rings and workouts, from Apple Health, Google Fit or both, and what else happened on the days with a lot or very little of it."""
import json, math, re, statistics as st
from bisect import bisect_left
from collections import Counter, defaultdict
from datetime import date, timedelta
import geo
from .common import DAYS, local, rows
from .frame import DO
from .signs import EPOCH, long, minutes
from .story import home, km
from .watched import ranked

FULL = ("Mondays", "Tuesdays", "Wednesdays", "Thursdays", "Fridays", "Saturdays", "Sundays")
number = lambda s: (date.fromisoformat(s) - EPOCH).days
iso = lambda d: str(EPOCH + timedelta(d))


def daily(db, name):
    """{day: value}. Two services that measured the same day saw the same walk, so the higher one counts and they are never added up."""
    return dict(rows(db, "select day, max(value) from metric where name=? group by 1 order by 1", name))


def sessions(db):
    """[{day, ts, kind, minutes, km}] from the workout records."""
    out = []
    for ts, d, who, text in db.execute("select ts, day, who, text from rec where kind='workout' order by ts"):
        m, far = re.match(r"(\d+) min", text), re.search(r"([\d.]+) km", text); out.append({"day": d, "ts": ts, "kind": who, "minutes": int(m[1]) if m else 0, "km": float(far[1]) if far else 0})
    return out


def closed(r): return [bool(r[i + 1] and r[i] >= r[i + 1]) for i in (1, 3, 5)]


def streak(days):
    """(length, first day) of the longest run of days in a row."""
    best, run, before = (0, None), 0, None
    for d in sorted(days): run = run + 1 if before is not None and d == before + 1 else 1; before = d; best = max(best, (run, iso(d - run + 1)), key=lambda x: x[0])
    return best


def apart(steps, hours):
    """What they did more of on their stillest days than on their most active ones. Each day is held against the same weekday in the weeks around it, so holidays, school years and weekends don't decide it."""
    at = sorted(steps); by = defaultdict(list); ratio = {}
    for d in at: by[d % 7].append(d)
    for d in at:
        line = by[d % 7]; i = bisect_left(line, d); near = [steps[x] for x in line[max(0, i - 4):i + 5] if x != d and abs(x - d) <= 42]
        if len(near) >= 4 and (mid := st.median(near)): ratio[d] = steps[d] / mid
    if len(ratio) < 90: return []
    order = sorted(ratio, key=ratio.get); k = len(order) // 4; still, active, out = order[:k], order[-k:], []
    for what, seen in hours.items():
        lo, hi = min(seen), max(seen); a, b = [[seen.get(d, 0) for d in x if lo <= d <= hi] for x in (still, active)]
        if min(len(a), len(b)) < 25 or not st.fmean(a) + st.fmean(b): continue
        wide = math.sqrt(st.variance(a) / len(a) + st.variance(b) / len(b)); gap = st.fmean(a) - st.fmean(b)
        out.append({"what": what, "still": round(st.fmean(a), 2), "active": round(st.fmean(b), 2), "sure": bool(wide and abs(gap) > 3 * wide)})   # 3 standard errors, because several things are tried
    return sorted(out, key=lambda x: -abs(x["still"] - x["active"]))


def nights(db, days):
    """How much later the phone goes quiet on the evening of a workout, against the same weekday in the weeks around it."""
    from .rest import quiet
    all_ = quiet(minutes(db, "source<>'health'")); gaps = []
    for d in days & set(all_):
        near = [all_[y][1] for k in (1, 2, 3, 4) for y in (d - 7 * k, d + 7 * k) if y in all_ and y not in days]
        if len(near) >= 2: gaps.append(all_[d][1] - st.median(near))
    if len(gaps) < 20: return None
    return {"n": len(gaps), "shift": round(st.median(gaps), 2), "sure": abs(st.fmean(gaps)) > 3 * st.stdev(gaps) / math.sqrt(len(gaps)) and abs(st.median(gaps)) >= .25}


def recorded(db):
    """Nights a phone or Watch wrote down, next to the estimate of the Sleep page for the same evenings."""
    from .rest import quiet
    note = rows(db, "select value from info where key='health_nights'"); all_ = json.loads(note[0][0]) if note else []
    if len(all_) < 14: return None
    hour = lambda t: (local(t) % 86400 / 3600 - 12) % 24 + 12; own = quiet(minutes(db, "source<>'health'")); off = [(own[e][1] - hour(a)) * 60 for a, b in all_ if (e := (local(a) // 60 - 720) // 1440) in own]   # hours count on after midnight
    return {"n": len(all_), "minutes": round(st.median(b - a for a, b in all_) / 60), "from": round(st.median(hour(a) for a, _ in all_), 2), "to": round(st.median(local(b) % 86400 / 3600 for _, b in all_), 2), "both": len(off), "off": round(st.median(off)) if off else 0}


def reach(db, metres):
    """The city whose distance from home comes closest to everything they walked."""
    if not (h := home(db)): return None
    far = [(km(h["lat"], h["lng"], c[1], c[2]), c[0]) for c in geo.cities()]; under = [c for c in far if 50 < c[0] <= metres / 1000]
    return {"city": max(under)[1], "km": round(max(under)[0])} if under else None


def fitness(db, a):
    steps, metres, done = daily(db, "steps"), daily(db, "metres walked"), sessions(db); note = rows(db, "select value from info where key='health_rings'"); rings = json.loads(note[0][0]) if note else []
    if len(steps) < 14 and not done and not rings: return {"n": 0, "told": []}
    told, num = [], {number(d): v for d, v in steps.items()}; total = sum(metres.values()); goal = reach(db, total) if total else None
    years = [{"year": y, "typical": round(st.median(v)), "days": len(v)} for y in sorted({d[:4] for d in steps}) if len(v := [x for d, x in steps.items() if d[:4] == y]) >= 30]
    if goal: told.append((.55, f"You walked far enough to reach {goal['city']}", f"{total / 1000:,.0f} km over {len(metres):,} measured days. {goal['city']} is about {goal['km']:,} km from home in a straight line."))
    if len(years) > 1:
        top, low = max(years, key=lambda r: r["typical"]), min(years, key=lambda r: r["typical"])
        if low["typical"] and top["typical"] >= 1.3 * low["typical"]: told.append((.5, f"{top['year']} was your most active year", f"A usual day had {top['typical']:,} steps, against {low['typical']:,} in {low['year']}. Only days with a measurement count."))
    week = [[DAYS[w], round(st.median(v))] for w in range(7) if len(v := [x for d, x in steps.items() if date.fromisoformat(d).weekday() == w]) >= 8]
    if len(week) == 7:
        hi, lo = max(range(7), key=lambda i: week[i][1]), min(range(7), key=lambda i: week[i][1])
        if week[lo][1] and week[hi][1] >= 1.25 * week[lo][1]: told.append((.4, f"You move most on {FULL[hi]}", f"Usually {week[hi][1]:,} steps. {FULL[lo]} are the quietest, with {week[lo][1]:,}."))
    kind = {k: d for d, ks in DO.items() for k in ks}; hours = defaultdict(Counter)
    for k, d, _ in {(kind[k], d, h) for k, d, h in db.execute(f"select distinct kind, day, hour from rec where kind in ({','.join('?' * len(kind))})", list(kind))}: hours[k][number(d)] += 1
    beside = apart(num, hours)
    for x in [x for x in beside if x["sure"]][:1]:
        more, less = ("still", "active") if x["still"] > x["active"] else ("active", "still"); word = {"still": "stillest", "active": "most active"}
        told.append((.65, f"More {x['what']} on your {word[more]} days", f"{long(x[more])} a day on average, against {long(x[less])} on your {word[less]} days. An hour counts when any of it happened in it. Each day is compared with the same weekday in the weeks around it."))
    ring = None
    if rings:
        all_ = [closed(r) for r in rings]; full = [number(r[0]) for r, c in zip(rings, all_) if all(c)]; run = streak(full); ring = {"days": rings, "full": len(full), "closed": [sum(c[i] for c in all_) for i in range(3)], "streak": run}
        if run[0] >= 3: told.append((.35 + min(.3, run[0] / 60), f"{run[0]} days in a row with every ring closed", f"It started on {{{run[1]}}}. You closed all three on {len(full):,} of {len(rings):,} days with the Watch."))
    kinds = []
    for k, n in Counter(x["kind"] for x in done).most_common():
        mine = [x for x in done if x["kind"] == k]; best = max(mine, key=lambda x: (x["km"], x["minutes"])); kinds.append({"kind": k, "n": n, "minutes": sum(x["minutes"] for x in mine), "km": round(sum(x["km"] for x in mine), 1), "best": best})
    after = nights(db, {number(x["day"]) for x in done})
    if after and after["sure"]: told.append((.6, f"You go quiet {'later' if after['shift'] > 0 else 'earlier'} after a workout", f"About {long(after['shift'])} {'later' if after['shift'] > 0 else 'earlier'} than on the same weekday in the weeks around it, over {after['n']} nights."))
    best = max(((d, round(v)) for d, v in steps.items()), key=lambda x: x[1]) if steps else None
    if best: told.append((.3, f"{best[1]:,.0f} steps in one day", f"Your record, on {{{best[0]}}}."))
    return {"n": len(steps) or len(done), "told": ranked(told), "steps": [[d, round(v)] for d, v in steps.items()], "km": round(total / 1000), "reach": goal, "years": years, "week": week if len(week) == 7 else [], "best": best, "rings": ring, "workouts": done, "kinds": kinds, "beside": beside, "after": after, "nights": recorded(db)}
