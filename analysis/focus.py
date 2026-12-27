"""Attention: how long one thing holds, how often they change apps, and what pulls them away."""
import bisect, math, statistics as st
from collections import Counter, defaultdict
from .common import HAND, NOBODY, local, rows
from .signs import SIGNS, app, called, chain, iso, long, minutes, moved
from .phrases import enough
from .watched import ranked

BREAK, STAY = 15, 5   # minutes without anything that end a sitting, and a stay in one app
WATCHED = (("youtube", "source='google' and kind='watch'"), ("tiktok", "kind='tiktok_watch'"))


def sittings(marks):
    """Stretches without a break of 15 minutes, as lists of (minute, app)."""
    out = []
    for m, s, k in marks:
        if out and m - out[-1][-1][0] <= BREAK: out[-1].append((m, app(s, k)))
        else: out.append([(m, app(s, k))])
    return out


def switches(sit):
    """How often the app changes from one busy minute to the next. Apps used within the same minute count as one change."""
    n, before = 0, None
    for m, s in sit:
        if before is None or before[0] != m: n += before is not None and s not in before[1]; before = (m, {s})
        else: before[1].add(s)
    return n


def restless(marks):
    """[(busy minutes, changes of app per hour)] for each day with an hour or more of sittings."""
    day = defaultdict(lambda: [0, 0, 0])
    for s in sittings(marks):
        if s[-1][0] - s[0][0] >= 10: d = day[s[0][0] // 1440]; d[0] += len({m for m, _ in s}); d[1] += switches(s); d[2] += (s[-1][0] - s[0][0]) / 60
    return [(n, c / h) for n, c, h in day.values() if h >= 1]


def stays(marks):
    """The longest stretches in one app, never five minutes without it and nothing else in between."""
    out, run = [], []
    for m, s, k in marks:
        s = app(s, k)
        if run and (s != run[-1][1] or m - run[-1][0] > STAY): out.append((run[-1][0] - run[0][0], run[0][1], iso(run[0][0] // 1440), len(run))); run = []
        run.append((m, s))
    if run: out.append((run[-1][0] - run[0][0], run[0][1], iso(run[0][0] // 1440), len(run)))
    seen, top = set(), []
    for m, s, d, n in sorted(out, reverse=True):
        if m >= 20 and d not in seen: seen.add(d); top.append([d, called(s), m, s])
        if len(top) == 10: break
    return top


def pulled(db):
    """What happens when a message comes in while they are busy with something else: how often that chat gets an answer within two minutes."""
    own = rows(db, f"select ts, source, kind, who from rec where kind in {SIGNS} and {HAND} order by ts"); at = [x[0] for x in own]; sent = defaultdict(list); last, out, year = {}, defaultdict(lambda: [0, 0]), defaultdict(lambda: [0, 0])
    for t, s, k, w in own:
        if k == "dm_sent": sent[w].append(t)
    busy, write = [], None   # for every sign, when they last wrote to anyone
    for t, s, k, w in own:
        if k in ("dm_sent", "reaction"): write = t
        busy.append(write)
    for t, w, y in db.execute(f"select ts, who, year from rec where kind='dm_received' and who not like '%(group)' and who not in {NOBODY} order by ts"):
        fresh = t - last.get(w, 0) > 600; last[w] = t
        i = bisect.bisect_left(at, t) - 1
        if not fresh or i < 0 or t - at[i] > 180 or own[i][2] in ("dm_sent", "reaction") or (busy[i] and t - busy[i] < 600): continue
        s = sent.get(w, ()); j = bisect.bisect_right(s, t); hit = j < len(s) and s[j] - t <= 120; x = app(own[i][1], own[i][2])
        for c in (out[x], year[y]): c[0] += 1; c[1] += hit
    n = sum(c[0] for c in out.values())
    return {"n": n, "hit": sum(c[1] for c in out.values()), "apps": sorted(([called(k), a, h / a, k] for k, (a, h) in out.items() if a >= enough(n, .02, 30)), key=lambda r: -r[2]), "years": [[y, a, h / a] for y, (a, h) in sorted(year.items()) if a >= 30]}


def attention(db, a):
    pace, runs = [], []
    for name, where in WATCHED:
        w = rows(db, f"select ts, year from rec where {where} order by ts, id"); gaps = defaultdict(list); run = w[:1]
        for x, y in zip(w, w[1:]):
            g = y[0] - x[0]
            if 0 < g < 1800: gaps[x[1]].append(g)
            if g > 300: runs.append((len(run), run, name)); run = []
            run.append(y)
        if run: runs.append((len(run), run, name))
        every = [g for v in gaps.values() for g in v]
        if len(every) >= 200: pace.append({"source": name, "name": called(name), "gap": st.median(every), "fast": sum(g < 60 for g in every) / len(every), "flick": sum(g <= 3 for g in every) / len(every), "n": len(every), "years": [{"year": y, "gap": st.median(g), "fast": sum(x < 60 for x in g) / len(g), "n": len(g)} for y, g in sorted(gaps.items()) if len(g) >= 200]})
    seen, top = set(), []
    for n, r, name in sorted((r for r in runs if r[0] > 1), key=lambda r: -r[0]):
        d = iso(local(r[0][0]) // 86400)
        if d not in seen: seen.add(d); top.append([d, n, round((r[-1][0] - r[0][0]) / 60), called(name)])
        if len(top) == 10: break
    marks = minutes(db); by, parts = defaultdict(list), defaultdict(list)
    for x in marks: parts[int(iso(x[0] // 1440)[:4])].append(x)
    for y, v in parts.items(): by[y] = restless(v)
    sit = sorted(((round((s[-1][0] - s[0][0]) / 60, 1), iso(s[0][0] // 1440), len(s)) for s in sittings(marks) if s[-1][0] - s[0][0] >= 30), reverse=True)
    shape = {"pace": pace, "years": next((p["years"] for p in pace if p["source"] == "youtube"), []), "runs": top, "sittings": [[d, h, n] for h, d, n in sit[:10]], "stays": stays(marks), "pulled": pulled(db),
             "switch": [{"year": y, "rate": round(st.median(x for _, x in v), 1), "days": len(v)} for y, v in sorted(by.items()) if len(v) >= 60], "fair": chain(parts, restless), "votes": rows(db, "select year, sum(kind='video_like'), sum(kind='video_dislike') from rec where source='google' and kind in ('video_like','video_dislike') group by 1")}
    return {**shape, "told": told(shape)}


def told(d):
    out = []
    for p in d["pace"]:
        out.append((.4 + (.15 if p["gap"] < 60 else 0), f"{round(p['gap'])} seconds, then the next {p['name']} video" if p["gap"] < 90 else f"{p['gap'] / 60:.0f} minutes, then the next {p['name']} video", f"The middle value over {p['n']:,} videos followed by another within half an hour. {p['fast']:.0%} were left within a minute" + (f", {p['flick']:.0%} within three seconds." if p["flick"] >= .02 else ".")))
        y = [r for r in p["years"] if r["n"] >= enough(p["n"], .05, 200)]
        if len(y) >= 3:
            a, b = min(y, key=lambda r: r["gap"]), max(y, key=lambda r: r["gap"])
            if b["gap"] > 1.5 * a["gap"]: out.append((.4 + min(.35, a["n"] / 1e5 + b["gap"] / a["gap"] / 20), f"In {a['year']} a {p['name']} video held you {round(a['gap'])} seconds", f"In {b['year']} it was {round(b['gap'])}. Both are middle values, from {a['n']:,} and {b['n']:,} videos. A video left open and a video that ended look the same here."))
    if d["switch"]:
        now = d["switch"][-1]; out.append((.35, f"You change apps {now['rate']:g} times an hour", f"On a usual day in {now['year']}, while you're at it. Only services in your data count, so the real number is higher."))
        if m := moved(d["fair"], max(.5, .15 * now["rate"])): x = -m["shift"]; out.append((.45 + min(.3, abs(x) / max(now["rate"], 1) / 2), f"You jump between apps {'more' if x > 0 else 'less'} than in {m['year']}", f"{abs(x):.1f} changes an hour {'more' if x > 0 else 'fewer'} by now, compared only through the services that cover both years and on days that were about as busy."))
    p = d["pulled"]
    if p["n"] >= 100:
        out.append((.4 + min(.35, p["hit"] / p["n"]), f"{p['hit'] / p['n']:.0%} of messages pull you out", f"When someone wrote while you were busy with something else, that is how often they had an answer within two minutes, out of {p['n']:,} times. Groups are left out."))
        if len(p["apps"]) > 1:
            x, y = p["apps"][0], p["apps"][-1]; se = math.sqrt(x[2] * (1 - x[2]) / x[1] + y[2] * (1 - y[2]) / y[1])
            if x[2] - y[2] > 3.5 * se and x[2] > 1.25 * y[2]: out.append((.45 + min(.3, x[2] - y[2]), f"{x[0]} is easier to leave than {y[0]}", f"A message got an answer within two minutes {x[2]:.0%} of the time when you were on {x[0]}, and {y[2]:.0%} on {y[0]}."))
    if d["stays"]: s = d["stays"][0]; out.append((.35 + min(.25, s[2] / 2000), f"{long(s[2] / 60)} in {s[1]}, nothing else", f"On {{{s[0]}}}, without touching any other service and never five minutes apart. Videos that play on by themselves count."))
    likes, no = sum(v[1] for v in d["votes"]), sum(v[2] for v in d["votes"])
    if likes + no >= 50 and no > .4 * (likes + no): out.append((.3 + min(.3, no / (likes + no) / 2), f"{no:,} dislikes, {likes:,} likes", "On YouTube, over every year in your data." + (" You vote against videos about as often as for them." if no < 1.3 * likes else " You vote against videos more than for them.")))
    return ranked(out)
