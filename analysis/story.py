"""A life in order: one day as it happened, the chapters of each year, and where it happened."""
import json, math, re
import statistics as st
import zipfile
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path
import geo, store
from .phrases import enough
from .common import BEEN, DONE, NOBODY, filters, rows
from .watched import LAUNCHER, fold

GAP = 45 * 60   # a pause this long starts a new sitting


def day(db, a):
    """One day as a story: each sitting with what was done, who was written to, what it was about, where, and the photos."""
    d = a.get("day") or (rows(db, "select day from rec where kind not in ('device_access','auto_search') order by day desc limit 1") or [[None]])[0][0]; w, p = filters({})
    data = rows(db, f"select id, ts, source, kind, who, substr(text,1,240), url from rec where {w} and day=? and kind not in ('device_access','auto_search','song_skipped') order by ts, id", *p, d)
    tags, pics, spots = defaultdict(list), defaultdict(list), {}
    for r, t in db.execute("select rec, topic from topic join rec on rec.id=rec where day=?", (d,)): tags[r].append(t)
    for m, r in db.execute("select media.rowid, rec from media join rec on rec.id=rec where day=?", (d,)): pics[r].append(m)
    for r, y, x, h in db.execute(f"select rec, lat, lng, how from place join rec on rec.id=rec where day=? and how in {BEEN}", (d,)): spots[r] = [round(y, 2), round(x, 2), h]
    out = []
    for r in data:
        if not out or r[1] - out[-1]["to"] > GAP: out.append({"from": r[1], "to": r[1], "rows": []})
        out[-1]["to"] = r[1]; out[-1]["rows"].append(r)
    for s in out:
        x = s.pop("rows"); s["n"] = len(x); s["kinds"] = Counter(r[3] for r in x).most_common(6); s["people"] = Counter(r[4] for r in x if r[3] in ("dm_sent", "dm_received", "chat_sent", "call", "voice_chat") and r[4] not in NOBODY).most_common(4)
        s["topics"] = Counter(t for r in x for t in tags[r[0]]).most_common(4); s["photos"] = [m for r in x for m in pics[r[0]]][:12]; s["place"] = next((spots[r[0]] for r in x if r[0] in spots), None)
        s["items"] = [[r[1], r[2], r[3], r[4], r[5]] for r in x if r[3] not in ("dm_received", "reaction", "bot_command") and r[5]][:60]
    near = lambda sign, order: (rows(db, f"select day from rec where day{sign}? order by day {order} limit 1", d) or [[None]])[0][0]
    usual = [n for n, in db.execute(f"select count(*) from rec where year=? and kind in {DONE} group by day", (int(d[:4]),))] if d else []; mine = rows(db, f"select count(*) from rec where day=? and kind in {DONE}", d)[0][0]; new = []
    for kind, kinds in (("person", ("dm_sent", "dm_received")), ("channel", ("watch", "watch")), ("artist", ("listen", "listen"))):   # everyone of that day at once: one look through the records, not one each
        names = json.dumps(sorted({r[4] for r in data if r[4] and r[3] in kinds}))
        if names != "[]": new += [[who, kind, days] for who, first, days in db.execute(f"select who, min(day), count(distinct day) from rec where kind in {kinds} and who in (select value from json_each(?)) group by 1", (names,)) if first == d and days >= 10]
    ends = rows(db, "select min(day), max(day) from rec")[0]; others = [f"{y}{d[4:]}" for y in range(int(ends[0][:4]), int(ends[1][:4]) + 1) if y != int(d[:4])] if d else []   # named one by one, so the index on days finds them
    same = rows(db, f"select day, count(*) from rec where {w} and day in (select value from json_each(?)) and kind in {DONE} group by 1 order by 1 desc", *p, json.dumps(others))
    return {"usual": {"n": mine, "typical": st.median(usual), "above": round(sum(x < mine for x in usual) / len(usual), 3), "days": len(usual)} if len(usual) >= 30 and mine else None, "new": sorted(new, key=lambda x: -x[2])[:5], "same": same[:12],
            "day": d, "n": len(data), "before": near("<", "desc"), "after": near(">", "asc"), "sittings": out}


def life(db, a):
    """The moments that changed something: people, interests and games arriving, taking over or going quiet, and days that stand out."""
    if not rows(db, "select 1 from rec limit 1"): return {"years": []}
    w, p = filters({}); found = []
    say = lambda d, kind, text, size, **to: found.append({"day": d, "kind": kind, "text": text, "size": size, "open": to})

    def arrivals(kind, sql, what, least, floor):
        c = defaultdict(Counter)
        for k, m, n in db.execute(sql): c[k][m] += n
        for k, m in c.items():
            total = sum(m.values())
            if total < least: continue
            months = sorted(m); top = max(m, key=m.get); start = next(x for x in months if m[x] >= max(floor, total * .02)); last = [x for x in months if m[x] >= max(floor, total * .02)][-1]
            yield k, total, start, top, m[top], last
    size = lambda kinds: rows(db, f"select count(*) from rec where kind in ({kinds})")[0][0]; talk, seen = size("'dm_sent','dm_received'"), size("'watch'"); typical = st.median([n for n, in db.execute(f"select count(*) from rec where kind in {DONE} group by day")] or [0])
    chats = f"select who, month, count(*) from rec where kind in ('dm_sent','dm_received') and who not in {NOBODY} group by 1,2"
    end = rows(db, "select max(month) from rec")[0][0]; ago = lambda x: (int(end[:4]) - int(x[:4])) * 12 + int(end[5:]) - int(x[5:])
    for k, total, start, top, n, last in arrivals("person", chats, "", enough(talk, .005, 40), 5):
        say(start + "-01", "person", f"You and {k} start talking", total, who=k)
        if n > enough(talk, .002, 25): say(top + "-15", "person", f"{k}: {n:,} messages in one month, the most ever", n, who=k)
        if ago(last) > 8: say(last + "-28", "quiet", f"The chat with {k} goes quiet", total, who=k)
    since = {fold(name): first[:7] for name, first, *_ in json.loads((rows(db, "select value from info where key='google_games'") or [["[]"]])[0][0]) if first}   # the store often knows an earlier start than the records do
    for k, total, start, top, n, last in arrivals("game", "select who, month, count(*) from rec where kind='game' and who<>'' group by 1,2", "", 8, 2):
        if k != LAUNCHER: say(min(start, since.get(fold(k), start)) + "-01", "game", f"You start playing {k}", total * 40, q=k)
    for k, total, start, top, n, last in arrivals("channel", "select who, month, count(*) from rec where kind='watch' and who<>'' group by 1,2", "", enough(seen, .0015, 12), 3): say(top + "-10", "watch", f"{k}: {n} videos in one month", n * 12, who=k)
    heard = size("'listen'")
    for k, total, start, top, n, last in arrivals("artist", "select who, month, count(*) from rec where kind='listen' and who<>'' group by 1,2", "", enough(heard, .003, 20), 4): say(top + "-12", "listen", f"{k}: {n} songs in one month", n * 12, who=k)
    month = dict(rows(db, f"select month, count(*) from rec where {w} and kind in ('search','ai_prompt','ai_search','watch') group by 1", *p)); share = defaultdict(dict); quiet = max(20, .25 * st.median(month.values())) if month else 0
    for t, m, n in db.execute("select topic, month, count(*) from topic join rec on rec.id=rec where kind in ('search','ai_prompt','ai_search','watch') group by 1,2"):
        if month.get(m, 0) >= quiet: share[t][m] = n / month[m]
    for t, m in share.items():
        ms = sorted(m); best = max(ms, key=m.get); usual = st.median(m.values())
        if len(ms) > 12 and m[best] > .05 and m[best] > usual * 2.5: say(best + "-05", "topic", f"{t} takes over: {m[best]:.0%} of what you looked up that month, usually {f'{usual:.0%}' if usual >= .01 else 'under 1%'}", m[best] * 9000, topic=t)
    from .arcs import arcs
    for s in arcs(db)["subjects"]:
        for i, h in enumerate(s["holds"]): say(h[0], "subject", f"{s['name']} {'takes hold' if not i else 'comes back'} for {h[3]} days", h[2], q=s["q"])
    for y, in rows(db, "select distinct year from rec order by 1"):
        for d, n in rows(db, f"select day, count(*) from rec where year=? and kind in {DONE} group by 1 order by 2 desc limit 1", y):
            if n > 2 * typical: say(d, "day", f"Your busiest day of {y}: {n:,} things", n * 4, day=d)
    for t in trips(db): say(t["from"], "trip", f"Away from home: {t['days']} day{'s' if t['days'] > 1 else ''} {'' if t['name'].startswith(('near ', 'around ')) else 'in '}{t['name']}", 1500, lat=t["lat"], lng=t["lng"], day=t["from"])
    for d, n in rows(db, "select day, text from rec where kind='device' order by day"): say(d, "device", f"New phone: {n}", 2500, day=d)
    years = defaultdict(list)
    for e in found: years[e["day"][:4]].append(e)
    pics, sizes = stills(db), defaultdict(list)
    for e in found: sizes[e["kind"]].append(e["size"])
    for e in found: v = sizes[e["kind"]]; e["size"] = round((sum(x < e["size"] for x in v) + .5 * v.count(e["size"])) / len(v), 3)   # how it compares with others of its own kind, since a message and a trip have no common size
    def chosen(v):
        kinds, out = Counter(), []
        for e in sorted(v, key=lambda e: -e["size"]):
            kinds[e["kind"]] += 1
            if kinds[e["kind"]] <= 3 and len(out) < 12: out.append(e)
        return sorted(out, key=lambda e: e["day"])
    return {"years": [{"year": int(y), "photos": pics.get(int(y), []), "events": chosen(v)} for y, v in sorted(years.items(), reverse=True)]}


@lru_cache(None)
def shape(path):
    """Width, height and file size of a JPEG, from its header."""
    try:
        with store.opened(path) as f:
            f.read(2)
            while (m := f.read(4)) and m[0] == 255:
                n = int.from_bytes(m[2:], "big")
                if m[1] in (0xC0, 0xC1, 0xC2): h = f.read(5); return int.from_bytes(h[3:5], "big"), int.from_bytes(h[1:3], "big"), store.size(path)
                f.seek(n - 2, 1)
    except (OSError, KeyError, zipfile.BadZipFile): pass
    return 0, 0, 0


def camera(path):
    """Camera photos are 4:3 and fairly large. Screenshots are long and thin, and memes are small or square."""
    w, h, size = shape(path); r = max(w, h) / max(1, min(w, h))
    return size if 1.3 <= r <= 1.36 and min(w, h) >= 700 else 0


def stills(db, each=5):
    """Up to five camera photos the owner sent or posted per year, spread over the year. The biggest file of each stretch is usually the sharpest."""
    found, out = defaultdict(list), {}
    for n, path, y in db.execute("select media.rowid, path, year from media join rec on rec.id=media.rec where kind in ('dm_sent','story_post') and path like '%.jpg' order by ts"):
        if size := camera(path): found[y].append((size, n))
    for y, v in found.items(): k = min(each, len(v)); out[y] = [max(v[len(v) * i // k:len(v) * (i + 1) // k])[1] for i in range(k)]
    return out


def trips(db):
    """Runs of days whose device location was more than about 40 km from the usual one."""
    data = rows(db, "select day, avg(lat), avg(lng) from place join rec on rec.id=rec where how='device' group by 1 order by 1")
    if not data: return []
    y0, x0 = st.median(r[1] for r in data), st.median(r[2] for r in data); out = []
    for d, y, x in data:
        if (y - y0) ** 2 + ((x - x0) * math.cos(math.radians(y0))) ** 2 < .36 ** 2: continue
        if out and abs(out[-1]["lat"] - y) < .6 and abs(out[-1]["lng"] - x) < .6 and d[:7] == out[-1]["to"][:7]: out[-1].update(to=d, days=out[-1]["days"] + 1)
        else: out.append({"from": d, "to": d, "days": 1, "lat": round(y, 1), "lng": round(x, 1)})
    for t in out: t["name"] = geo.name(t["lat"], t["lng"]) or f"around {t['lat']}, {t['lng']}"
    return out


def home(db):
    """The middle of what Google marks as home, or else the area with the most days. The map opens on it and distances start from it."""
    flat = rows(db, "select lat, lng from place where how='home'")
    if len(flat) >= 5: y, x = (round(st.median(r[i] for r in flat), 2) for i in (0, 1)); return {"lat": y, "lng": x, "country": geo.country(y, x)}
    r = rows(db, f"select round(lat,1), round(lng,1), count(distinct day) from place join rec on rec.id=rec where how in {BEEN} group by 1,2 order by 3 desc limit 1") or rows(db, "select round(lat,1), round(lng,1), count(*) from place group by 1,2 order by 3 desc limit 1")
    return {"lat": r[0][0], "lng": r[0][1], "country": geo.country(r[0][0], r[0][1])} if r else None


def km(a, b, c, d):
    """Distance over the globe."""
    a, b, c, d = map(math.radians, (a, b, c, d)); return 12742 * math.asin(min(1, math.sqrt(math.sin((c - a) / 2) ** 2 + math.cos(a) * math.cos(c) * math.sin((d - b) / 2) ** 2)))


def areas(spots, reach=4):
    """Spots that lie within `reach` km of one another, step by step, are one area. Nobody has to say where a town ends."""
    grid = defaultdict(list); high = reach / 111; wide = lambda lat: high / max(.05, math.cos(math.radians(lat))); cell = lambda s: (math.floor(s["lat"] / high), math.floor(s["lng"] / wide(math.floor(s["lat"] / high) * high)))
    for i, s in enumerate(spots): grid[cell(s)].append(i)
    left, out = set(range(len(spots))), []
    while left:
        group, todo = [], [left.pop()]
        while todo:
            i = todo.pop(); s = spots[i]; group.append(i); row = math.floor(s["lat"] / high)
            for y in (row - 1, row, row + 1):
                col = math.floor(s["lng"] / wide(y * high))
                for x in (col - 1, col, col + 1):
                    for j in grid.get((y, x), ()):
                        if j in left and km(s["lat"], s["lng"], spots[j]["lat"], spots[j]["lng"]) <= reach: left.remove(j); todo.append(j)
        out.append(group)
    return out


def short(name): return re.split(r"\s*,\s*|\s+-\s+(?=\d)", name)[0] or name


def called(name):
    """What a place is called, without the parts that aren't a name: coordinates, plus codes and searches such as 'cafes near me'."""
    n = re.sub(r"^[2-9CFGHJMPQRVWX]{4,8}\+[2-9CFGHJMPQRVWX]{2,3}[ ,]*", "", (name or "").strip())
    return "" if len(n) < 2 or re.match(r"[-\d.°'\"NSEW ]+,[-\d.°'\"NSEW ]+$", n) or re.search(r"\bnear\b|\bnearby\b|près de|current location|your location", n, re.I) else n[:60]


def parts(spots):
    """Areas, with a crowded one cut into its neighbourhoods at the widest distance that gives several with a real share of its days."""
    out, todo = [], areas(spots)
    while todo:
        g = todo.pop(); own = [spots[i] for i in g]; wide = km(min(s["lat"] for s in own), min(s["lng"] for s in own), max(s["lat"] for s in own), max(s["lng"] for s in own)); days = len(set().union(*(s["days"] for s in own)))
        for reach in (2, 1, .5) if wide > 6 and len(g) >= 20 else ():
            cut = areas(own, reach)
            if sum(len(set().union(*(own[i]["days"] for i in c))) >= enough(days, .02, 3) for c in cut) >= 3: out += [[g[i] for i in c] for c in cut]; break
        else: out.append(g)
    return out


def checked(spots, at):
    """The same place opened on Maps on different days. Directions only store the middle of the map that was open, so a name sits where it was opened on most days."""
    seen = {}
    for s in spots:
        if s["how"] not in ("looked", "saved") or not s["names"]: continue
        n = short(s["names"][0]); o = seen.setdefault(n.lower(), {"name": n, "days": set(), "most": 0}); o["days"] |= s["days"]
        if len(s["days"]) > o["most"]: o.update(most=len(s["days"]), lat=s["lat"], lng=s["lng"])
    least = enough(len(seen), .002, 3)
    return [{**o, "days": len(o["days"]), "first": min(o["days"]), "last": max(o["days"]), "km": round(km(at["lat"], at["lng"], o["lat"], o["lng"]), 1) if at else 0} for o in sorted(seen.values(), key=lambda o: -len(o["days"])) if len(o["days"]) >= least][:15]


def places(db, a):
    """Every located record. Where the owner was is kept to about a kilometre, and places looked at to about a hundred metres."""
    w, p = filters(a); spots = defaultdict(lambda: {"n": 0, "years": Counter(), "days": set(), "names": Counter()}); fine = "case when how in ('looked','saved') then 3 else 2 end"
    for y, x, how, name, d, yr, k in db.execute(f"select round(lat,{fine}), round(lng,{fine}), how, name, day, year, kind from place join rec on rec.id=rec where {w}", p):
        s = spots[y, x, "been" if how in ("device", "home", "work") else how]; s["n"] += 1; s["years"][yr] += 1; s["days"].add(d)
        if n := called(name): s["names"][n] += 1 if k == "map_search" else 100   # what Maps calls it goes before what was typed
    found = [{"lat": k[0], "lng": k[1], "how": k[2], "days": s["days"], "n": s["n"], "years": dict(s["years"]), "names": [n for n, _ in s["names"].most_common(3)], "typed": not s["names"] or max(s["names"].values()) < 100} for k, s in sorted(spots.items(), key=lambda t: -t[1]["n"])]
    at, sure, near = home(db), [s for s in found if s["how"] != "guess"], []; base = at and at["country"]
    for g in parts(sure):
        own = [sure[i] for i in g]; days = set().union(*(s["days"] for s in own)); been = set().union(*(s["days"] for s in own if s["how"] == "been")); lat, lng = (round(st.median(s[k] for s in own), 3) for k in ("lat", "lng")); said = Counter()
        for s in own: said.update({short(n): len(s["days"]) for n in s["names"][:1] if not s["typed"]})
        near.append({"lat": lat, "lng": lng, "box": [min(s["lng"] for s in own), min(s["lat"] for s in own), max(s["lng"] for s in own), max(s["lat"] for s in own)], "name": geo.spot(round(lat, 2), round(lng, 2), base) or "At sea", "country": geo.country(round(lat, 2), round(lng, 2)), "places": len(own), "days": len(days), "been": been, "looked": set().union(*(s["days"] for s in own if s["how"] != "been")), "first": min(days), "last": max(days), "top": said, "km": round(km(at["lat"], at["lng"], lat, lng)) if at else None})
    near = sorted((r for r in near if r["country"] or r["been"]), key=lambda r: (-r["days"], -r["places"])); every = Counter()   # open sea is a slip of the finger
    for r in near: every.update(r["top"])
    for r in near:   # a place names an area when most of the days it was opened belong there
        r["top"] = [n for n, k in r["top"].most_common(3) if k > every[n] / 2 and k >= 2 and n.lower() not in r["name"].lower()]
        if r["top"]: r["name"] += f", around {r['top'][0]}"
    same = Counter(r["name"] for r in near)
    for r in near:
        if same[r["name"]] > 1 and r["km"]: r["name"] += f", {r['km']:,} km from home"
    often = checked(found, at); going, tied = outings(db), together(db, near); told = places_told(db, sure, near, at, often, going, tied)
    for r in near[:40]: r.update(company(db, r) if r["been"] and r["km"] and r["km"] > 15 else {})
    return {"told": told, "areas": [{**r, "been": len(r["been"]), "looked": len(r["looked"])} for r in near[:40]], "often": often, "outings": going, "spots": [{**s, "days": len(s["days"]), "first": min(s["days"]), "last": max(s["days"])} for s in found],
            "home": at, "span": rows(db, f"select year, count(distinct day) from place join rec on rec.id=rec where {w} and how in {BEEN} and how<>'guess' group by 1 order by 1", *p), "trips": trips(db)}


def company(db, r):
    """Who was written to and which photos were sent on the days the phone was in an area. Only used away from home, where a day says something."""
    d = json.dumps(sorted(r["been"])); there = "day in (select value from json_each(?))"
    return {"people": rows(db, f"select who, count(distinct day) from rec where kind='dm_sent' and who not in {NOBODY} and {there} group by 1 order by 2 desc, count(*) desc limit 3", d), "on": sorted(r["been"], reverse=True)[:8],
            "photos": [i for i, in rows(db, f"select media.rowid from media join rec on rec.id=media.rec where kind in ('dm_sent','story_post') and {there} order by ts desc limit 6", d)]}


def outings(db):
    """The days directions were asked for, by weekday, against an even spread. A day only counts once."""
    n = Counter(d for d, in rows(db, "select wd from rec where kind='directions' group by day")); total = sum(n.values())
    if total < 30: return None
    top = max(n, key=n.get); z = (n[top] - total / 7) / math.sqrt(total * 6 / 49)
    return {"days": [n[i] for i in range(7)], "total": total, "top": top, "sure": 1 - st.NormalDist().cdf(z) < .05 / 7}


def together(db, near):
    """People written to more on the days the phone was in an area than on its other days that month. Every pair of a person and an area is a test, so the bar rises with their number (Benjamini-Hochberg)."""
    every = defaultdict(set)
    for r in near:
        for d in r["been"]: every[d[:7]].add(d)
    if not every: return []
    known = json.dumps(sorted(set().union(*every.values()))); wrote = defaultdict(set)
    for w, d in db.execute(f"select distinct who, day from rec where kind='dm_sent' and who not in {NOBODY} and day in (select value from json_each(?))", (known,)): wrote[w].add(d)
    tests = []
    for i, r in enumerate(near):
        if len(r["been"]) < 5: continue
        for w, days in wrote.items():
            both = want = spread = 0
            for m, all_ in every.items():
                n, p, q = len(all_), len(all_ & r["been"]), len(all_ & days); both += len(all_ & r["been"] & days); want += p * q / n
                if n > 1: spread += p * q * (n - p) * (n - q) / (n * n * (n - 1))
            if both >= 4 and spread: tests.append(((both - want) / math.sqrt(spread), i, w, both, want))
            elif spread: tests.append((0, i, w, both, want))
    tests.sort(reverse=True); luck = st.NormalDist(); sure = max((k for k, t in enumerate(tests, 1) if 1 - luck.cdf(t[0]) <= .05 * k / len(tests)), default=0)
    return tests[:sure]


def places_told(db, spots, near, at, often, going, tied):
    """What the map says about daily life. Countries, distances and trips abroad belong to the Travel page."""
    if not at: return []
    from .travel import abroad
    from .watched import ranked
    out, looked = [], [s for s in spots if s["how"] == "looked"]; days = set().union(*(s["days"] for s in looked)) if looked else set(); label = lambda r: r["name"][0].upper() + r["name"][1:]
    if len(looked) >= 20:
        d = sorted(km(at["lat"], at["lng"], s["lat"], s["lng"]) for s in looked); half = d[len(d) // 2]; close = sum(x <= 25 for x in d) / len(d)
        out.append((.3 + abs(close - .5) * .5, f"Half of what you look up is within {max(1, round(half)):,} km", f"{close:.0%} of the {len(looked):,} places you opened on Maps are less than 25 km from home."))
    spent = [r for r in near if r["been"]]
    if sum(len(r["been"]) for r in spent) >= 20:   # opened again and again, with no sign of ever being near it
        been = abroad(db)[1]; never = [r for r in near if not r["been"] and r["days"] >= enough(len(days), .01, 4) and r["country"] not in been - {at["country"]} and min(km(r["lat"], r["lng"], s["lat"], s["lng"]) for s in spent) > 30]
        if never: r = max(never, key=lambda r: r["days"]); out.append((.4 + min(.4, r["days"] / max(10, len(days)) * 6), f"{label(r)}, only on a screen", f"You opened places there on {r['days']:,} different days, and nothing in your data puts your phone within 30 km of it."))
    far = [s for s in often if s["km"] > 1]   # home itself says nothing
    if far: s = far[0]; out.append((.4 + min(.4, s["days"] / max(10, len(days)) * 2), f"You keep going back to {s['name']}", f"You opened it on Maps on {s['days']} different days, from {{{s['first']}}} to {{{s['last']}}}."))
    if tied: z, i, w, both, want = tied[0]; r = near[i]; out.append((.5 + min(.35, z / 20), f"{w} and {r['name']} go together", f"You wrote to them on {both} of the {len(r['been'])} days your phone was in that area. Your other days in the same months would give about {want:.0f}."))
    if going and going["sure"]: n = going["days"][going["top"]]; out.append((.4 + min(.35, n / going["total"] - 1 / 7), f"{('Monday', 'Tuesday', 'Wednesday', 'Thursday', 'Friday', 'Saturday', 'Sunday')[going['top']]} is when you go places", f"You asked for directions on {n} of them. An even week would give {going['total'] / 7:.0f}."))
    away = [r for r in spent if r["km"] > 15]; planned = [r for r in away if r["looked"] and min(r["looked"]) < min(r["been"])]
    if away and abs((k := len(planned) / len(away)) - .5) > 1 / math.sqrt(len(away)): out.append((.3 + abs(k - .5) * .6, "You look before you go" if k >= .5 else "You go first and look later", f"Of the {len(away)} areas more than 15 km from home where your phone has been, {len(planned)} were on your map before its first day there."))
    return ranked(out)
