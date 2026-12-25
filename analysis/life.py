"""People, and daily measurements."""
import re, statistics as st
from collections import Counter, defaultdict
from .common import NOBODY, rows


def people(db, a):
    c = {}
    for who, y, k, n in db.execute(f"select who, year, kind, count(*) from rec where kind in ('dm_sent','dm_received') and who not in {NOBODY} group by 1,2,3"):
        x = c.setdefault(who, {"who": who, "sent": 0, "received": 0, "years": Counter(), "by": {}}); x["by"].setdefault(y, [0, 0])[k != "dm_sent"] += n; x["sent" if k == "dm_sent" else "received"] += n; x["years"][y] += n
    years = sorted({y for x in c.values() for y in x["years"]}); top = sorted(c.values(), key=lambda x: -x["sent"] - x["received"])
    sent = sorted((x["sent"] for x in top), reverse=True); t = sum(sent) or 1
    apps = defaultdict(dict)
    for who, s, n in db.execute(f"select who, source, count(*) from rec where kind in ('dm_sent','dm_received') and who not in {NOBODY} group by 1,2"): apps[who][s] = n
    several = sorted(((w, v) for w, v in apps.items() if sum(n >= 20 for n in v.values()) > 1), key=lambda x: -sum(x[1].values()))[:12]
    from .watched import met, ranked
    told, wide, total = [], {}, sum(sent)
    for y in years:   # as if every chat got the same share: ten equal chats give 10, one big chat and nine tiny ones give little more than 1
        v = [x["years"][y] for x in top]; n = sum(v)
        if n >= 200: wide[y] = round(n * n / sum(k * k for k in v), 1)
    if total >= 200 and len(top) > 10: told.append((.3 + sum(sent[:5]) / t / 2, f"{sum(sent[:5]) / t:.0%} of your messages went to five chats", f"Out of {len(top):,} chats, groups included."))
    if len(wide) >= 3:
        now = max(wide); y = max(wide, key=wide.get); z = min(wide, key=wide.get)
        if wide[y] >= 1.5 * wide[z]: told.append((.35 + min(.4, wide[y] / wide[z] / 12), f"Your messages were spread widest in {y}" if y != now else f"Your messages have never been spread wider than in {y}", f"They went around as if you had {wide[y]:g} equal chats. In {z} it was {wide[z]:g}" + (f", and in {now} it's {wide[now]:g}." if now not in (y, z) else ".")))
    one = [x for x in top if not x["who"].endswith("(group)") and x["sent"] + x["received"] >= 300 and min(x["sent"], x["received"])]
    if len(one) >= 4:
        x = max(one, key=lambda x: max(x["sent"] / x["received"], x["received"] / x["sent"])); r = x["sent"] / x["received"]
        if max(r, 1 / r) >= 1.5: told.append((.25 + min(.35, max(r, 1 / r) / 15), f"You write {r:.1f} messages for each one from {x['who']}" if r > 1 else f"{x['who']} writes {1 / r:.1f} messages for each one of yours", f"{x['sent']:,} sent and {x['received']:,} received, the least even of your bigger chats."))
    return {"told": ranked(told), "wide": sorted(wide.items()), "met": met(db), "apps": several, "years": years, "chats": len(top), "top1": sum(sent[:1]) / t, "top5": sum(sent[:5]) / t, "rows": [{**x, "by": [x["by"].get(y, [0, 0]) for y in years], "years": [x["years"][y] for y in years]} for x in top[:30]]}


def body(db, a):
    """Daily measurements, whatever a service kept: their record, usual day, weekday and change over time."""
    import math
    from .common import DAYS
    from .signs import long
    from .watched import ranked
    from datetime import date
    m, out = defaultdict(list), []
    for name, d, v in db.execute("select name, day, max(value) from metric group by 1,2 order by day"): m[name].append([d, round(v, 1)])
    weight, shape = m.pop("weight", []), []
    for k, v in m.items():
        best, week = max(v, key=lambda x: x[1]), defaultdict(list); typical = round(st.median(x for _, x in v), 1); say = f"{best[1]:,.0f} {k}" if not k.startswith("minutes") else f"{long(best[1] / 60)} {k.removeprefix('minutes ')}"
        for d, x in v: week[date.fromisoformat(d).weekday()].append(x)
        shape.append({"name": k, "from": v[0][0], "to": v[-1][0], "days": len(v), "typical": typical, "best": best, "series": v, "week": [[DAYS[w], round(st.median(x), 1)] for w, x in sorted(week.items())] if len(v) >= 56 and len(week) == 7 else []})
        if len(v) >= 14 and typical and not any(best[0] in t for _, _, t in out): out.append((.35 + min(.4, best[1] / typical / 25), f"{say} in one day", f"Your record, on {{{best[0]}}}. That's {best[1] / typical:.0f} times your usual day, out of {len(v):,} measured days."))
        if len(v) >= 56 and len(week) == 7:
            logs = {w: [math.log1p(x) for x in xs] for w, xs in week.items()}; every = [x for xs in logs.values() for x in xs]; z = {w: (st.fmean(x) - st.fmean(every)) / (st.stdev(every) / math.sqrt(len(x))) for w, x in logs.items() if len(x) >= 5 and st.stdev(every)}
            w = max(z, key=lambda w: abs(z[w]), default=None)
            if w is not None and abs(z[w]) > 2.9: out.append((.5, f"{['Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday'][w]} is your {'highest' if z[w] > 0 else 'lowest'} day for {k}", f"Usually {st.median(week[w]):,.0f}, against {typical:,.0f} over the whole week."))
    return {"weight": weight, "metrics": shape, "told": ranked(out)}
