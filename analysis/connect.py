"""What sits behind every click. Give it anything (a topic, person, word, place, day...) and it finds what that connects to.
It only uses the shared columns of rec, so a new service in sources/ is included without changing anything here."""
import re
import geo
from collections import Counter, defaultdict
from .common import DONE, filters, local, rows
from .interests import STOP

LINK = 2 * 3600   # two things about the same topic within this many seconds count as one trail


def topics_of(db, ids):
    out = defaultdict(list)
    for i in range(0, len(ids), 900):
        part = ids[i:i + 900]
        for r, t in db.execute(f"select rec, topic from topic where rec in ({','.join('?' * len(part))})", part): out[r].append(t)
    return out


def lift(near, usual, near_total, total, least=3):
    """Names that turn up more on these days than on an ordinary day, with how many times more."""
    out = []
    for k, n in near.items():
        rate = usual[k] / total if total else 0
        if n >= least and rate: out.append([k, n, round(n / near_total / rate, 1)])
    return sorted((x for x in out if x[2] >= 1.3), key=lambda x: -x[1] * min(x[2], 6))


def area(db, a):
    """What the spot that was clicked is called, the same way the map calls it."""
    if not (a.get("lat") and a.get("lng")): return None
    from .story import home
    at = home(db); return geo.spot(round(float(a["lat"]), 2), round(float(a["lng"]), 2), at and at["country"])


def connect(db, a):
    """One subject across every service: when, with whom, what else, where, and what led to what."""
    w, p = filters(a); base = f"from rec where {w} and kind in {DONE}"
    n, days, first, last = rows(db, f"select count(*), count(distinct day), min(day), max(day) {base}", *p)[0]
    if not n: return {"n": 0}
    mine = f"(select distinct day {base})"; every = rows(db, f"select count(distinct day) from rec where kind in {DONE}")[0][0]
    count = lambda col, where: Counter(dict(rows(db, f"select {col}, count(distinct day) from rec {where} group by 1")))
    near = lambda col, join, where: Counter(dict(rows(db, f"select {col}, count(distinct day) from rec {join} where day in {mine} and {where} group by 1", *p)))
    people = lift(near("who", "", "kind='dm_sent' and who not in ('','Notes to self')"), count("who", "where kind='dm_sent'"), days, every)
    channels = lift(near("who", "", "kind='watch' and who<>''"), count("who", "where kind='watch' and who<>''"), days, every)
    artists = lift(near("who", "", "kind='listen' and who<>''"), count("who", "where kind='listen' and who<>''"), days, every)
    subjects = lift(near("topic", "join topic on topic.rec=rec.id", f"kind in {DONE}"), count("topic", f"join topic on topic.rec=rec.id where kind in {DONE}"), days, every)
    skip = {a.get("topic"), a.get("who")}; clean = lambda x, k: [r for r in x if r[0] not in skip][:k]
    words, usual = Counter(), Counter()
    for t, in db.execute(f"select lower(text) {base} and kind in ('search','ai_prompt','ai_search','watch','video_search') order by ts desc limit 20000", p): words.update({x for x in re.findall(r"[^\W\d_][\w']{2,}", t[:300])} - STOP)
    asked = set(re.findall(r"\w+", (a.get("q") or "").lower()))
    return {"near": area(db, a), "n": n, "got": rows(db, f"select count(*) from rec where {w} and kind='dm_received'", *p)[0][0], "days": days, "first": first, "last": last,
            "sources": [r[0] for r in rows(db, f"select source {base} group by 1 order by count(*) desc", *p)],
            "months": rows(db, f"select month, source, count(*) {base} group by 1,2 order by 1", *p), "hours": rows(db, f"select hour, count(*) {base} group by 1", *p),
            "kinds": rows(db, f"select kind, source, count(*) {base} group by 1,2 order by 3 desc", *p),
            "people": clean(people, 8), "channels": clean(channels, 8), "artists": clean(artists, 8), "topics": clean(subjects, 8), "words": [[k, c] for k, c in words.most_common(40) if k not in asked][:24],
            "peaks": rows(db, f"select day, count(*) {base} group by 1 order by 2 desc limit 6", *p),
            "places": rows(db, f"select round(lat,2), round(lng,2), max(how), count(*) from place join rec on rec.id=rec where {w} group by 1,2 order by 4 desc limit 60", *p),
            "photos": [r[0] for r in rows(db, f"select media.rowid from media join rec on rec.id=media.rec where {w} order by ts desc limit 24", *p)], "trails": trails(db, a, 6)}


def trails(db, a, limit=20):
    """Chains of different things about one topic, close together: a search, then a video, then a question to an AI."""
    w, p = filters(a); steps = "('search','watch','ai_prompt','ai_search','image_search','map_search','store_search','install','post_like','post_saved','comment','visit')"
    one = " and topic.topic=?" if a.get("topic") else ""
    data = rows(db, f"select topic.topic, rec.id, ts, source, kind, who, substr(text,1,140) from rec join topic on topic.rec=rec.id where {w} and text<>'' and kind in {steps}{one} order by topic.topic, ts", *p, *([a["topic"]] if one else []))
    out, run = [], []

    def close():
        kinds = {r[4] for r in run}
        if len(kinds) < 2: return
        seen, best = set(), []
        for r in run:   # the first time each kind shows up, then what else fits
            if r[6].lower() not in seen: seen.add(r[6].lower()); best.append(r)
        turns = sum(x[4] != y[4] for x, y in zip(best, best[1:]))
        firsts = {r[4]: r for r in reversed(best)}; show = sorted(set(firsts.values()) | set(best[:3]) | set(best[-2:]), key=lambda r: r[2])[:8]
        out.append((len(kinds) * 4 + len({r[3] for r in run}) * 3 + min(turns, 8) + min(len(best), 12) / 4, run[0][0], len(run), show))
    for r in data:
        if run and (r[0] != run[-1][0] or r[2] - run[-1][2] > LINK): close(); run = []
        run.append(r)
    if run: close()
    picked, used = [], Counter()
    for score, topic, size, show in sorted(out, key=lambda x: -x[0]):
        day = local(show[0][2]) // 86400
        if used[topic] >= (limit if one else 2) or used[day]: continue
        used[topic] += 1; used[day] += 1; picked.append({"topic": topic, "size": size, "steps": [list(r[2:]) for r in show]})
        if len(picked) == limit: break
    return picked
