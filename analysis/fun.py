"""The lighter pages: a year as slides, how far the owner scrolled, and what the algorithm shows them against what they like."""
import re, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from math import sqrt
from .body import measured
from .signs import EPOCH
from .common import DONE, NOBODY, clock, filters, local, rows
from .once import once
from .habits import nights
from .interests import eras
from .watched import LAUNCHER, ranked

SCREEN_M = 0.154                        # one swipe moves one screen: 2796 px at 460 ppi
FEED = ("reel_shown", "video_shown", "thread_shown", "post_shown", "tiktok_watch")   # things a feed showed one screen at a time. A new feed goes here.
GAP = 300                               # seconds without anything new that end a scrolling session
LIKED = ("post_like", "video_like", "story_like", "post_saved")


def moved(db, y):
    """The year on foot. None unless it was measured on enough days to call it a year."""
    m, year = measured(db), lambda v: {str(EPOCH + timedelta(d)): x for d, x in v.items() if (EPOCH + timedelta(d)).year == y}
    steps, metres = year(m.get("steps", {})), year(m.get("metres walked", {})); done = rows(db, "select who, count(*) from rec where year=? and kind='workout' group by 1 order by 2 desc", y); days = max(len(steps), len(metres))
    if days < 30 and sum(n for _, n in done) < 5: return None
    if days < 30: steps, metres, days = {}, {}, 0
    best = max(steps or metres, key=(steps or metres).get, default=None)
    return {"metres": round(sum(metres.values())), "steps": round(sum(steps.values())), "days": days, "best": best and [best, round((steps or metres)[best])], "workouts": done[:4], "trained": sum(n for _, n in done)}


def asked(db, y):
    """Questions to any AI in the year, by service."""
    per = rows(db, "select source, count(*) from rec where year=? and kind='ai_prompt' group by 1 order by 2 desc", y); n = sum(k for _, k in per)
    if n < 20: return None
    return {"n": n, "per": per, "days": rows(db, "select count(distinct day) from rec where year=? and kind='ai_prompt'", y)[0][0], "month": rows(db, "select month, count(*) from rec where year=? and kind='ai_prompt' group by 1 order by 2 desc, 1 limit 1", y)[0]}


def hung(db, y):
    """Discord in the year: hours in voice, and where the owner wrote. Commands to bots aren't conversation."""
    voice = rows(db, "select sum(value), count(*) from metric where source='discord' and name='minutes in voice' and value>0 and substr(day,1,4)=?", str(y))[0]
    rooms = rows(db, "select who, count(*) from rec where year=? and source='discord' and kind='server_message' and who not in ('', 'A server you left') group by 1 order by 2 desc limit 5", y); hours = round((voice[0] or 0) / 60)
    return {"hours": hours, "evenings": voice[1], "servers": rooms} if hours >= 2 or rooms and rooms[0][1] >= 20 else None


def wrapped(db, a):
    per = dict(rows(db, f"select year, count(*) from rec where kind in {DONE} group by 1 having count(*)>=300")); years = sorted(per)
    if not years: return {"years": []}
    y = int(a["year"]) if str(a.get("year", "")).isdigit() and int(a["year"]) in per else years[-1]
    top = lambda kinds, col="who", n=5: rows(db, f"select {col}, count(*) from rec where year=? and kind in ({','.join('?' * len(kinds))}) and {col}<>'' and {col} not in ('Notes to self','Facebook user','Instagram User','{LAUNCHER}') and {col} not in (select value from info where key like '%\\_me' escape '\\') group by 1 order by 2 desc limit {n}", y, *kinds)
    day = rows(db, f"select day, count(*) from rec where year=? and kind in {DONE} group by 1 order by 2 desc limit 1", y)[0]
    active = [date.fromisoformat(d) for d, in db.execute(f"select distinct day from rec where year=? and kind in {DONE} order by 1", (y,))]; run = best = 1
    for p, q in zip(active, active[1:]): run = run + 1 if (q - p).days == 1 else 1; best = max(best, run)
    from .arcs import arcs
    found = arcs(db); held = max(((h[3], h[2], s["name"], s["q"], h[0], h[1]) for s in found["subjects"] for h in s["holds"] if h[0][:4] <= str(y) <= h[1][:4] and max(h[0], f"{y}-01-01")[:4] == str(y)), default=None, key=lambda h: h[1]); dive = found["deepest"].get(str(y))
    new = rows(db, f"select who, count(*) n, min(day) from rec where kind in ('dm_sent','dm_received') and who not like '%(group)' and who not in {NOBODY} group by 1 having substr(min(day),1,4)=? and n>=50 order by sum(year={y}) desc limit 1", str(y)) if len(years) > 1 and y > years[0] else []
    late = max(((h, d) for d, h in nights(db).items() if d.year == y), default=None); feed = rows(db, f"select count(*) from rec where year=? and (kind in {FEED} or kind='watch')", y)[0][0]
    return {"moved": moved(db, y), "asked": asked(db, y), "discord": hung(db, y), "held": held, "dive": dive, "new": new[0] if new else None, "year": y, "years": years, "total": per[y], "before": per.get(y - 1), "days": len(active), "streak": best, "busiest": day, "late": [str(late[1]), clock(late[0])] if late else None,
            "topics": rows(db, "select topic, count(*) from topic join rec on rec.id=rec where year=? group by 1 order by 2 desc limit 5", y), "words": next((e["words"][:5] for e in eras(db, a)["eras"] if e["year"] == y), []),
            "people": top(("dm_sent", "dm_received")), "channels": top(("watch",)), "creators": top(("post_like",)), "games": top(("game",)), "artists": top(("listen",)), "songs": rows(db, "select text, who, count(*) from rec where year=? and kind='listen' group by 1,2 order by 3 desc limit 5", y), "music": round((rows(db, "select sum(value) from metric where name='minutes of music' and substr(day,1,4)=?", str(y))[0][0] or 0) / 60), "sent": rows(db, "select count(*) from rec where year=? and kind='dm_sent'", y)[0][0],
            "searches": rows(db, "select count(*) from rec where year=? and kind='search'", y)[0][0], "feed": feed, "metres": round(feed * SCREEN_M),
            "first": (rows(db, "select text, day, source from rec where year=? and kind='search' order by ts limit 1", y) or [None])[0]}


def sessions(times, gap):
    out = []
    for t in times:
        if out and t - out[-1][-1] <= gap: out[-1].append(t)
        else: out.append([t])
    return out


def scrolling(db, a):
    """A feed logs in small batches, so time is the length of each session and not a sum per reel."""
    data = rows(db, f"select ts, source, kind, year from rec where kind in {FEED + ('watch',)} order by ts"); by, parts = defaultdict(list), []
    for t, s, k, y in data: by[s, k == "watch"].append(t)
    names = {("instagram", False): "Reels, posts and threads", ("tiktok", False): "TikTok videos", ("google", True): "YouTube videos", ("facebook", True): "Facebook videos"}; iso = lambda n: str(date(1970, 1, 1) + timedelta(n)); day_of = lambda x: local(x) // 86400
    for (s, tube), t in by.items():
        if len(t) < max(20, .005 * len(data)): continue
        ways = {g: sessions(t, g) for g in (180, GAP, 600)}; hours = [round(sum(x[-1] - x[0] for x in v) / 3600, 1) for v in ways.values()]; long = sorted(ways[GAP], key=lambda x: x[0] - x[-1])[:6]; first, last = day_of(t[0]), day_of(t[-1]); spent = defaultdict(float); hours_of = Counter(local(x) % 86400 // 3600 for x in t)
        for x in ways[GAP]: spent[day_of(x[0])] += (x[-1] - x[0]) / 60
        line = [round(spent.get(d, 0), 1) for d in range(first, last + 1)]; week = defaultdict(list)
        for i, m in enumerate(line): week[(first + i + 3) % 7].append(m)
        parts.append({"source": s, "name": names.get((s, tube), s.capitalize() + " videos"), "n": len(t), "from": iso(first), "to": iso(last), "days": len(line), "used": len({day_of(x) for x in t}), "hours": hours, "metres": 0 if tube else round(len(t) * SCREEN_M), "night": sum(hours_of[h] for h in range(5)) / len(t), "sessions": len(ways[GAP]),
                      "clock": [hours_of[h] for h in range(24)], "minutes": line[-370:], "minutes_from": iso(last - len(line[-370:]) + 1), "usual": round(st.fmean(line)), "trend": trend(line), "week": [round(st.fmean(week[d])) if week[d] else 0 for d in range(7)],
                      "longest": [[iso(day_of(x[0])), clock(local(x[0]) % 86400 / 3600), round((x[-1] - x[0]) / 60), len(x)] for x in long]})
    parts.sort(key=lambda p: -p["n"]); y = Counter(r[3] for r in data if r[2] != "watch"); shown = sum(y.values())
    return {"parts": parts, "metres": round(shown * SCREEN_M), "screens": shown, "n": len(data), "years": sorted((k, v, round(v * SCREEN_M)) for k, v in y.items()), "told": scroll_told(db, parts, shown)}


def trend(line):
    """Minutes a day in the first and the last third of the days, when weeks in between keep going the same way. Otherwise None."""
    w = [st.fmean(line[i:i + 7]) for i in range(0, len(line) - 6, 7)]
    if len(w) < 9: return None
    n, k = len(w), len(w) // 3; s = sum((b > a) - (b < a) for i, a in enumerate(w) for b in w[i + 1:]); z = s / sqrt(n * (n - 1) * (2 * n + 5) / 18); a, b = st.fmean(w[:k]), st.fmean(w[-k:])   # Mann-Kendall
    return [round(a), round(b)] if abs(z) > 2.8 and abs(b - a) >= max(5, .2 * max(a, b)) else None


def scroll_told(db, parts, shown):
    from .rest import quiet
    from .signs import EPOCH, minutes
    from .watched import ranked
    out, rest = [], None; time = lambda m: f"{m} minutes" if m < 90 else f"{m // 60} h {m % 60:02}"
    if shown * SCREEN_M >= 1000: out.append((.45, f"Your thumb has gone {shown * SCREEN_M / 1000:,.1f} km", f"Roughly, counting one phone screen for each of {shown:,} reels, posts and videos that a feed showed you. YouTube isn't in it, since you open those one by one."))
    for p in parts:
        if p["days"] < 28 or p["usual"] < 5: continue
        if rest is None: rest = {d: v[0] for d, v in quiet(minutes(db)).items()}
        lo = (date.fromisoformat(p["from"]) - EPOCH).days; h = [rest[d] for d in range(lo, lo + p["days"]) if d in rest]; up = f" That is {p['usual'] / 60 / (24 - st.median(h)):.0%} of the time you're likely awake." if len(h) >= 28 else ""
        out.append((.4 + min(.4, p["usual"] / 400), f"{time(p['usual'])} a day on {p['name']}", f"The average of every day from {{{p['from']}}} to {{{p['to']}}}, counting the days without any.{up}"))
        if p["trend"]: a, b = p["trend"]; out.append((.45 + min(.35, abs(b - a) / max(a, b, 1) / 2), f"{p['name']}: {'up' if b > a else 'down'} from {time(a)} to {time(b)} a day", f"The first third of the days in your data against the last third, with most weeks in between going the same way."))
        if p["night"] >= .3: out.append((.3 + min(.4, p["night"] / 2), f"{p['night']:.0%} of your {p['name']} play after midnight", "Between 00:00 and 05:00. Videos that play on by themselves count."))
    return ranked(out)


def code(url): m = re.search(r"/(?:p|reel|tv|reels)/([\w-]+)", url or ""); return m[1] if m else url


def margin(k, n, z=1.96):
    p, d = k / n, 1 + z * z / n; mid, half = (p + z * z / (2 * n)) / d, z * sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return mid - half, mid + half


def rates(db, shown, liked):
    """How often something on screen got a like, per service. Only the time in which a service kept both is counted, and only likes on things that were on screen."""
    out = [["Instagram reels", len(shown), len(liked)]] if len(shown) >= 100 else []; key = lambda u: (re.search(r"[?&]v=([\w-]{11})|(\d{15,})", u) or [""])[0].lstrip("?&")
    for name, source, view in (("YouTube", "google", "watch"), ("TikTok", "tiktok", "tiktok_watch")):
        ends = rows(db, "select kind, min(ts), max(ts) from rec where source=? and kind in (?,'video_like') and url<>'' group by 1", source, view)
        if len(ends) < 2: continue
        a, b = max(x[1] for x in ends), min(x[2] for x in ends); get = lambda k: {key(u) for u, in db.execute("select url from rec where source=? and kind=? and url<>'' and ts between ? and ?", (source, k, a, b))} - {""}; seen = get(view)
        if len(seen) >= 100: out.append([name, len(seen), len(seen & get("video_like"))])
    out = [{"name": s, "n": n, "liked": k, "rate": k / n, "low": margin(k, n)[0], "high": margin(k, n)[1]} for s, n, k in out if k >= 5]
    return sorted(out, key=lambda r: -r["rate"])


@once
def algorithm(db, a):
    """Reels a feed showed, matched by address with the liked ones."""
    shown = {code(u): (i, t) for i, t, u in db.execute("select id, ts, url from rec where kind='reel_shown' and url<>''")}; start = min((t for _, t in shown.values()), default=0)
    liked = {code(u) for u, in db.execute("select url from rec where kind='post_like' and ts>=?", (start,))} & set(shown); of = defaultdict(list)
    for r, t in db.execute("select rec, topic from topic join rec on rec.id=rec where kind='reel_shown'"): of[r].append(t)
    seen, hit = Counter(), Counter()
    for c, (i, _) in shown.items():
        for t in of[i]: seen[t] += 1; hit[t] += c in liked
    base = len(liked) / len(shown) if shown else 0; topics = []
    for t, n in seen.most_common():
        lo, hi = margin(hit[t], n); topics.append({"topic": t, "shown": n, "liked": hit[t], "rate": hit[t] / n, "verdict": "few" if n < 30 else "more" if lo > base else "less" if hi < base else "same"})
    day = lambda f: rows(db, f"select {f}(day) from rec where kind='reel_shown'")[0][0]; apps = rates(db, shown, liked); told = []
    if len(apps) > 1:
        best, worst = apps[0], apps[-1]
        if best["low"] > worst["high"]: told.append((.6, f"{best['name']} gets a like {best['rate'] / worst['rate']:.{0 if best['rate'] > 10 * worst['rate'] else 1}f} times as often as {worst['name']}", f"{best['liked']:,} of {best['n']:,} against {worst['liked']:,} of {worst['n']:,}, each in the time that both the views and the likes were kept."))
    sure = [t for t in topics if t["verdict"] == "more"]
    if sure: t = max(sure, key=lambda t: t["rate"]); told.append((.3 + min(.6, t["rate"] / base / 10), f"{t['topic']} is what it gets right", f"You liked {t['rate']:.0%} of the reels about it and {base:.0%} of all of them."))
    if shown: told.append((.3, f"{len(shown):,} reels shown, {len(liked):,} liked", f"That is {base:.1%} of what Instagram picked for you between {{{day('min')}}} and {{{day('max')}}}."))
    return {"told": ranked(told), "apps": apps, "shown": len(shown), "liked": len(liked), "rate": base, "from": day("min"), "to": day("max"), "topics": topics, "stream": "".join("1" if c in liked else "0" for c, _ in sorted(shown.items(), key=lambda x: x[1][1])),
            "creators": rows(db, "select who, count(*), min(year), max(year) from rec where kind='post_like' and who<>'' and who not in (select value from info where key like '%\\_me' escape '\\') group by 1 order by 2 desc limit 20"), "channels": rows(db, "select who, count(*), min(year), max(year) from rec where kind='watch' and who<>'' group by 1 order by 2 desc limit 20")}
