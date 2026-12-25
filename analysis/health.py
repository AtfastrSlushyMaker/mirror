"""The Apple Health page: only what its own export holds. Fitness and Body and time put the same days next to other services."""
import json, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from .common import rows
from .fitness import closed, iso, number, sessions, streak
from .signs import long
from .watched import ranked

RINGS = ("Move", "Exercise", "Stand")
FLOOR = 3   # metres: Apple counts about this much climbing as one floor
monday = lambda d: number(d) - date.fromisoformat(d).weekday()


def health(db, a):
    m = defaultdict(dict)
    for name, d, v in db.execute("select name, day, value from metric where source='health' order by day"): m[name][d] = v
    done = sessions(db); note = rows(db, "select value from info where key='health_rings'"); rings = json.loads(note[0][0]) if note else []; days = sorted({d for v in m.values() for d in v} | {x["day"] for x in done} | {r[0] for r in rings})
    if not days: return {"n": 0, "told": []}
    steps, metres, floors, active = (m.get(k, {}) for k in ("steps", "metres walked", "floors climbed", "minutes of exercise")); beat = "steps" if steps else "metres walked"; told = []
    weeks = {w: {"steps": [], "km": 0, "floors": 0, "exercise": 0, "workouts": 0, "full": 0} for w in range(monday(days[0]), monday(days[-1]) + 1, 7)}
    for d, v in (steps or metres).items(): weeks[monday(d)]["steps"].append(v)
    for d, v in metres.items(): weeks[monday(d)]["km"] += v / 1000
    for d, v in floors.items(): weeks[monday(d)]["floors"] += v
    for d, v in active.items(): weeks[monday(d)]["exercise"] += v
    for x in done: weeks[monday(x["day"])]["workouts"] += 1
    for r in rings: weeks[monday(r[0])]["full"] += all(closed(r))
    line = [[iso(w), len(x["steps"]), round(st.fmean(x["steps"])) if x["steps"] else 0, round(x["km"], 1), round(x["floors"]), round(x["exercise"]), x["workouts"], x["full"]] for w, x in weeks.items()]
    solid = [w for w in line if w[1] >= 5]
    if len(solid) >= 8:
        top = max(solid, key=lambda w: w[2]); usual = st.median(w[2] for w in solid)
        if usual and top[2] >= 1.3 * usual: told.append((.4 + min(.3, top[2] / usual / 12), f"Your best week had {top[2]:,} {beat} a day", f"The one that began on {{{top[0]}}}. A usual week has {usual:,.0f} a day."))
    climbed = sum(floors.values())
    if climbed >= 100: told.append((.45, f"You climbed {climbed:,.0f} floors", f"At about {FLOOR} metres each, that is roughly {climbed * FLOOR:,.0f} metres up, over {sum(v > 0 for v in floors.values()):,} days."))
    ring = None
    if len(rings) >= 7:
        marks = [closed(r) for r in rings]; month = defaultdict(list); [month[r[0][:7]].append(c) for r, c in zip(rings, marks)]; share = [st.fmean(c[i] for c in marks) for i in range(3)]; goals = []
        for i, k in enumerate((2, 4, 6)):
            for r in rings:
                if r[k] and (not (mine := [g for g in goals if g[0] == RINGS[i]]) or mine[-1][2] != r[k]): goals.append([RINGS[i], r[0], r[k]])
        ring = {"days": len(rings), "share": [round(x, 3) for x in share], "months": [[k, *(round(st.fmean(c[i] for c in v), 3) for i in range(3))] for k, v in sorted(month.items()) if len(v) >= 7], "goals": [g for g in goals if sum(x[0] == g[0] for x in goals) > 1], "streak": [streak([number(r[0]) for r, c in zip(rings, marks) if c[i]]) for i in range(3)]}
        hi, lo = max(range(3), key=share.__getitem__), min(range(3), key=share.__getitem__)
        if len(rings) >= 30 and share[hi] - share[lo] >= .1: told.append((.45 + (share[hi] - share[lo]) / 3, f"{RINGS[lo]} is the ring you leave open", f"You closed it on {share[lo]:.0%} of {len(rings):,} days with the Watch, against {share[hi]:.0%} for {RINGS[hi]}."))
    heat = Counter(); [heat.update({(wd, h): n}) for wd, h, n in db.execute("select wd, hour, count(*) from rec where source='health' and kind='workout' group by 1,2")]
    if len(done) >= 15:
        spent = sum(x["minutes"] for x in done); at = [int(d) for d in sorted({number(x["day"]) for x in done})]; gaps = [(b - a, iso(a), iso(b)) for a, b in zip(at, at[1:])]; far = max(gaps, default=(0,)); told.append((.4, f"{long(spent / 60)} of workouts", f"{len(done):,} of them, a usual one {long(st.median(x['minutes'] for x in done) / 60)}."))
        if far[0] >= 21 and far[0] >= 4 * st.median(g[0] for g in gaps): told.append((.35, f"{far[0]} days between two workouts", f"The longest break, from {{{far[1]}}} to {{{far[2]}}}. Usually it's {round(st.median(g[0] for g in gaps))} days."))
    held = [[k, len(v), min(v), max(v), sum(v.values()), *max(v.items(), key=lambda x: x[1])] for k, v in m.items()]
    return {"n": len(days), "from": days[0], "to": days[-1], "beat": beat, "weeks": line, "steps": round(sum(steps.values())), "km": round(sum(metres.values()) / 1000), "floors": round(climbed), "workouts": len(done), "rings": ring, "heat": [[w, h, n] for (w, h), n in sorted(heat.items())], "held": held, "told": ranked(told)}
