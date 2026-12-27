"""The front page: the whole history as one line with two sides, this day in earlier years, and what went quiet."""
import math, re, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
import geo
from .common import AWAKE, BEEN, DAYS, NOBODY, rows
from .watched import apart, gap

# What others and the services themselves sent. Everything in AWAKE is what the owner did. Records in neither, such as logins, stay out of the picture.
CAME = ("dm_received", "reaction_got", "call_missed", "reel_shown", "post_shown", "video_shown", "thread_shown", "ad_shown", "video_ad", "feed_cards", "follower", "friend_request", "poke", "recommend")


def home(db, a):
    if a.get("today"): return {"today": today(db, a["today"])}
    if a.get("days"): return {"days": {d: moment(db, d) for d in a["days"].split(",")[:16] if re.fullmatch(r"\d{4}-\d\d-\d\d", d)}}   # the small things shown while moving over the picture
    data = rows(db, f"select day, source, kind in {CAME}, count(*) from rec where (kind in {AWAKE} or kind in {CAME}) group by 1,2,3")
    if not data: return {"n": 0, "measured": rows(db, "select count(distinct day) from metric")[0][0]}
    wrote, about = rows(db, "select day, who, count(*) from rec where kind='dm_sent' group by 1,2"), rows(db, "select day, topic, count(*) from topic join rec on rec.id=rec group by 1,2")
    seen, drawn = quiet(db, wrote), line(data, wrote, about)
    from .frame import title
    return {**drawn, "title": title(db, drawn["start"]), "moments": moments(db, data, drawn["start"]), "hours": hours(db), "sources": [[s, n] for s, n in tally(data, 1).most_common()], "lost": lost(db, seen, max(d for d, *_ in data)), "find": find(db, wrote, about)}


def tally(data, i):
    c = Counter()
    for r in data: c[r[i]] += r[3]
    return c


def line(data, wrote, about):
    """Both sides of every week, or of every day when there is less than about a year. A few stray early records don't stretch it."""
    per = Counter()
    for d, _, _, n in data: per[d] += n
    total, so, begin = sum(per.values()), 0, min(per)
    for d in sorted(per):
        so += per[d]
        if so >= total * .0002: begin = d; break
    start, end = date.fromisoformat(begin), date.fromisoformat(max(per)); span = (end - start).days + 1; step = 7 if span > 400 else 1
    if step == 7: start -= timedelta(start.weekday())
    at = lambda d: (date.fromisoformat(d) - start).days // step
    names = [s for s, _ in tally(data, 1).most_common()]; size = at(max(per)) + 1; sides = [[[0] * size for _ in names] for _ in (0, 1)]; best = [None] * size
    for d, s, got, n in data:
        if d >= begin: sides[got][names.index(s)][at(d)] += n
    for d, n in per.items():
        if d >= begin and (best[at(d)] is None or n > per[best[at(d)]]): best[at(d)] = d
    who, what, usual = defaultdict(Counter), defaultdict(Counter), Counter()
    for d, w, n in wrote:
        if d >= begin and w not in NOBODY: who[at(d)][w] += n
    for d, t, n in about:
        if d >= begin: what[at(d)][t] += n; usual[t] += n
    every = sum(usual.values()); said = []
    for i in range(size):   # the person written to most, and the subject furthest above its usual share
        p = who[i].most_common(1); n = sum(what[i].values()); up = [((k / n) / (usual[t] / every) * math.sqrt(k), t) for t, k in what[i].items() if k >= 4 and k / n > 1.5 * usual[t] / every]
        said.append([p[0][0].removesuffix(" (group)") if p and p[0][1] >= 3 else None, max(up)[1] if up else None, p[0][0] if p else None])
    came = sum(map(sum, sides[1]))
    return {"n": total, "days": len(per), "start": str(start), "step": step, "names": names, "out": sides[0], "came": sides[1], "back": came / total, "best": best, "said": said}


def moments(db, data, begin):
    """Days worth stopping at while the picture replays itself. Someone else may be looking at the screen, so no people and no words they typed: only services, counts, channels, games and places."""
    did, back, out = defaultdict(Counter), Counter(), []
    for d, s, got, n in data:
        if d < begin: continue
        if got: back[d] += n
        else: did[s][d] += n
    every = sorted(set(back).union(*did.values()))
    if not every: return []

    def peak(what, by, **more):   # a day only stands out next to enough ordinary ones
        d = max(by, key=by.get); usual = round(st.median(by.values()))
        if len(by) >= 14 and by[d] >= max(20, 3 * usual): out.append({"what": what, "day": d, "n": by[d], "usual": usual, **more})
    for s, by in did.items():
        if apart(every[0], min(by)) >= 30: out.append({"what": "first", "day": min(by), "source": s})
        peak("busy", by, source=s)
    if back: peak("back", back)
    if len(every) > 60:
        long, a, b = gap(every)
        if long > 14: out.append({"what": "gap", "day": b, "n": long - 1, "after": a})
    for kind in ("watch", "game", "listen"):
        week, first = Counter(), {}
        for w, d, n in db.execute("select who, day, count(*) from rec where kind=? and who<>'' and day>=? group by 1,2 order by 2", (kind, begin)): k = w, (date.fromisoformat(d).toordinal() - 1) // 7; week[k] += n; first.setdefault(k, d)
        if week and (k := max(week, key=week.get)) and week[k] >= 10: out.append({"what": kind, "day": first[k], "n": week[k], "name": k[0]})
    spots = defaultdict(set)
    for d, y, x in db.execute(f"select distinct day, round(lat,1), round(lng,1) from place join rec on rec.id=rec where how in {BEEN} and how<>'guess' and day>=?", (begin,)): spots[y, x].add(d)
    if spots:
        base = max(spots, key=lambda p: len(spots[p])); km = lambda p: km_between(p, base); p = max(spots, key=km)
        if km(p) >= 100 and (name := geo.name(*p)): out.append({"what": "far", "day": min(spots[p]), "n": int(round(km(p), -1)), "name": name})
    return sorted(out, key=lambda m: m["day"])


def km_between(a, b):
    y, x, v, w = map(math.radians, (*a, *b)); return 12742 * math.asin(math.sqrt(min(1, math.sin((v - y) / 2) ** 2 + math.cos(y) * math.cos(v) * math.sin((w - x) / 2) ** 2)))


def hours(db):
    """What each hour of the day usually holds, over the last 90 days of data. It has to be true of both halves, so something that just started or stopped doesn't count."""
    end = rows(db, f"select max(day) from rec where kind in {AWAKE}")[0][0]
    if not end: return None
    middle, begin = (str(date.fromisoformat(end) - timedelta(k)) for k in (44, 89)); on, busy, every = defaultdict(set), defaultdict(set), set()
    for d, h, s in db.execute(f"select distinct day, hour, source from rec where kind in {AWAKE} and day>=?", (begin,)): on[h, s].add(d); busy[h].add(d); every.add(d)
    half = [sum(d < middle for d in every), sum(d >= middle for d in every)]
    if min(half) < 15: return None
    top = [None] * 24
    for (h, s), ds in on.items():
        low = min(sum(d < middle for d in ds) / half[0], sum(d >= middle for d in ds) / half[1])
        if len(ds) >= .3 * len(every) and low >= .2 and (not top[h] or len(ds) > top[h][1]): top[h] = [s, len(ds)]
    return {"end": end, "of": len(every), "any": [len(busy[h]) for h in range(24)], "top": top}


def quiet(db, wrote):
    """{kind: {name: days it happened on}} for things that can go quiet."""
    out = {k: defaultdict(set) for k in ("person", "channel", "video", "search", "game", "artist")}
    for d, w, _ in wrote:
        if w not in NOBODY and not w.endswith("(group)"): out["person"][w].add(d)
    for d, w, t in db.execute("select day, who, text from rec where kind='watch'"):
        if w: out["channel"][w].add(d)
        if t and not t.startswith("http"): out["video"][t].add(d)
    for d, t in db.execute("select distinct day, lower(trim(text)) from rec where kind='search' and length(text) between 5 and 80 and text not like 'http%'"): out["search"][t].add(d)
    for d, w in db.execute("select distinct day, who from rec where kind='game' and who<>''"): out["game"][w].add(d)
    for d, w in db.execute("select distinct day, who from rec where kind='listen' and who<>''"): out["artist"][w].add(d)
    return out


def lost(db, seen, end):
    """Once a habit, now silent for at least twice as long as any break before. The more days it had, the more it counts."""
    out = []
    for kind, things in seen.items():
        most = max((len(v) for v in things.values()), default=0); floor = max(4, round(most * .08)); found = []
        for w, v in things.items():
            if len(v) < floor: continue
            last = max(v); silent, pause = apart(last, end), gap(v)[0]
            if silent >= 180 and silent >= 2 * pause: found.append((math.sqrt(len(v) / most) * math.log(silent / max(30, pause)), w, len(v), min(v), last, silent))
        found = sorted(found, reverse=True)[:12]
        if kind == "search" and found: found = [f for f in found if not beside(db, f[1])]
        out += [{"kind": kind, "name": w, "days": n, "first": x, "last": y, "silent": s} for _, w, n, x, y, s in found[:4]]
    return out


def beside(db, text):
    """Mostly typed within a quarter of an hour of something the import left out, so it stays off this page."""
    r = rows(db, "select exists(select 1 from apart where slot=a.ts/900) from rec a where kind='search' and lower(trim(text))=?", text)
    return sum(x for x, in r) > .3 * len(r)


def find(db, wrote, about):
    """Names the search box offers, busiest first."""
    c = Counter()
    for _, w, n in wrote: c[w] += n
    for w in NOBODY: c.pop(w, None)
    top = lambda kind, n: [r[0] for r in rows(db, f"select who, count(*) from rec where kind=? and who<>'' group by 1 order by 2 desc limit {n}", kind)]
    subjects = Counter()
    for _, t, n in about: subjects[t] += n
    places = [r[0] for r in rows(db, "select place.name, count(distinct day) from place join rec on rec.id=rec where place.name<>'' group by 1 order by 2 desc limit 150") if not re.fullmatch(r"[\d., -]+", r[0])]
    return {"Person": [w for w, _ in c.most_common(400)], "Subject": [t for t, _ in subjects.most_common()], "Channel": top("watch", 300), "Game": top("game", 60), "Artist": top("listen", 300), "Place": places}


def today(db, d):
    """The same date in earlier years, or the closest day within three when there is nothing on the date itself."""
    if not re.fullmatch(r"\d{4}-\d\d-\d\d", d): return None
    y, tail = int(d[:4]), d[4:]; low = rows(db, "select min(year) from rec")[0][0]
    if low is None: return None
    for reach in range(4):
        out = []
        for k in range(y - 1, low - 1, -1):
            try: base = date.fromisoformat(f"{k}{tail}")
            except ValueError: continue   # 29 February
            for day in dict.fromkeys(str(base + timedelta(s * reach)) for s in (1, -1)):
                if x := moment(db, day): out.append({"day": day, "wd": DAYS[date.fromisoformat(day).weekday()], **x}); break
        if out: return {"off": reach, "years": out}


def moment(db, day):
    """One day in a few pieces, at most one from each kind of thing."""
    base = f"from rec where day=? and kind in {AWAKE}"; n = rows(db, f"select count(*) {base}", day)[0][0]
    if n < 3: return None
    bits = []
    for w, k in rows(db, f"select who, count(*) {base} and kind='dm_sent' and who not in {NOBODY} group by 1 order by 2 desc limit 1", day):
        if k >= 2: bits.append(["person", w.removesuffix(" (group)"), k, {"who": w}])
    for kind in ("search", "ai_prompt", "watch", "listen", "song", "game", "post"):
        col = "who" if kind == "game" else "text"; short = "" if kind == "game" else "and length(text) between 8 and 90 and text not like 'http%' and instr(text, char(10))=0"
        if kind in ("search", "watch", "ai_prompt", "post"): r = rows(db, f"select text, 1 from rec a where day=? and kind=? {short} and not exists(select 1 from apart where slot=a.ts/900) order by text like '%?' desc, text glob '[$#<{{(/]*', length(text) desc limit 1", day, kind)
        else: r = rows(db, f"select {col}, count(*) from rec where day=? and kind=? and {col}<>'' group by 1 order by 2 desc limit 1", day, kind)
        for t, k in r: bits.append([kind, t, k, {"q": t}])
    pics = [r for r, in rows(db, "select media.rowid from media join rec on rec.id=media.rec where day=? and lower(path) not like '%.mp4' order by ts", day)]
    return {"n": n, "bits": bits[:4], "photos": [pics[len(pics) * k // 3] for k in range(3)] if len(pics) > 3 else pics}
