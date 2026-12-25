"""Places across every service: trips abroad, what you looked at on the map, and the places you wrote about.
Cities guessed from an internet connection jump around too much to be used, so only the country is taken from logins."""
import math, re, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
import geo
from .common import DONE, NOBODY, rows
from .phrases import COMMON, enough
from .story import home, km, trips
from .watched import apart, months, ranked

NEAR_TRIP = 60   # days before a trip in which looking it up counts as getting ready
OWN = "('search','map_search','video_search','ai_search','ai_prompt','store_search','dm_sent')"   # the owner's own words


def abroad(db):
    """Runs of days with a sign of being in another country: the phone's own position, or the country a login came from. The nearest days with a sign of home are the outer limits."""
    seen = {(d, geo.code(c), "" if c == "" else city, "login") for d, c, city in rows(db, "select day, text, who from rec where kind='device_access' and length(text)=2")}
    for d, y, x in rows(db, "select distinct day, round(lat,1), round(lng,1) from place join rec on rec.id=rec where how='device'"):
        if said := geo.name(y, x): m = re.match(r"near (.+), (.+)", said); seen.add((d, m[2] if m else said, m[1] if m else "", "phone"))   # the name still works on a coast or a strait
    if not seen: return set(), set(), [], []
    base, moves = usual(seen); out = []; before = None
    for d, c, city, how in sorted(seen):
        if c == base[d]:
            if out and not out[-1]["back"]: out[-1]["back"] = d
            before = d; continue
        t = out[-1] if out else None
        if not (t and not t["back"] and t["country"] == c and apart(t["to"], d) <= 14): t = {"country": c, "from": d, "to": d, "left": before, "back": None, "cities": Counter(), "how": set()}; out.append(t)
        t["to"] = d; t["cities"][city] += 1; t["how"].add(how)
    return set(base.values()), {c for _, c, *_ in seen}, out, moves


def usual(seen, around=90, settled=45):
    """{day: the country the owner lived in then}, from the days around it, so that moving abroad isn't read as one long trip. A country only counts as lived in when its days nearby span more than a holiday; otherwise it is the most common country of all."""
    pairs = sorted({(d, c) for d, c, *_ in seen}); main = Counter(c for _, c in pairs).most_common(1)[0][0]; at = [date.fromisoformat(d).toordinal() for d, _ in pairs]; near, a, b, out = Counter(), 0, 0, {}
    for i, (d, _) in enumerate(pairs):
        while b < len(pairs) and at[b] <= at[i] + around: near[pairs[b][1]] += 1; b += 1
        while at[a] < at[i] - around: near[pairs[a][1]] -= 1; a += 1
        c = max(near, key=lambda c: (near[c], c == main)); there = [at[k] for k in range(a, b) if pairs[k][1] == c]; out[d] = c if there[-1] - there[0] >= settled else main
    runs = []
    for d, c in sorted(out.items()): runs[-1].__setitem__(2, d) if runs and runs[-1][0] == c else runs.append([c, d, d])
    runs = [r for r in runs if apart(r[1], r[2]) >= around]; return out, [(p[0], q[0], q[1]) for p, q in zip(runs, runs[1:]) if p[0] != q[0]]


def names(db):
    """{lower-case name: written name} for big cities, countries and cities the logins mention. Short or everyday words are left out."""
    found = {c[0] for c in geo.cities()} | {n for n, _, _ in geo.countries()} | set(geo.codes().values())
    return {n.lower(): n for n in found if len(n) > 4 and n.lower() not in COMMON}


def mind(db):
    """Which places the owner writes about, on how many days, and with whom."""
    known = names(db); find = re.compile(r"(?<!\w)(" + "|".join(re.escape(n) for n in sorted(known, key=len, reverse=True)) + r")(?!\w)"); seen = defaultdict(lambda: {"days": set(), "who": Counter(), "looked": set(), "beside": Counter()})
    for d, k, w, t in db.execute(f"select day, kind, who, lower(substr(text,1,400)) from rec where kind in {OWN} and text not like 'http%'"):
        for m in find.finditer(t):
            n = m[1]; p = seen[known[n]]; p["days"].add(d); p["beside"][(re.findall(r"\w+", t[:m.start()][-30:]) or [""])[-1]] += 1
            if k != "dm_sent": p["looked"].add(d)
            elif w not in NOBODY: p["who"][w] += 1
    def own(p): w, n = p["beside"].most_common(1)[0]; return w and w not in COMMON and n > .3 * p["beside"].total()   # nearly always after the same word, as in the name of a team
    return {n: p for n, p in seen.items() if not own(p)}


def travel(db, a):
    lived, visited, out, moves = abroad(db); at = home(db); wrote = mind(db); told = []; been = visited; looks = defaultdict(lambda: {"days": set(), "names": Counter(), "spots": set()}); year = defaultdict(list); far = None
    for d, y, x, name in rows(db, "select day, lat, lng, name from place join rec on rec.id=rec where how in ('looked','saved')"):
        c = geo.country(round(y, 2), round(x, 2)); away = km(y, x, at["lat"], at["lng"]) if at else 0; year[d[:4]].append(away)
        if c: k = looks[c]; k["days"].add(d); k["spots"].add((round(y, 1), round(x, 1))); name and k["names"].update([name])
        if geo.name(round(y, 1), round(x, 1)): far = max(far or (0,), (away, d, y, x))   # empty sea is a slip of the finger
    journeys = []
    for t in out:
        place = t["country"]; cities = [c for c, _ in t["cities"].most_common(3) if c]; words = {place, *cities}; ready = sorted(d for n in words for d in wrote.get(n, {"looked": ()})["looked"] if 0 < apart(d, t["from"]) <= NEAR_TRIP)
        x, y = t["from"], t["to"]; pair = (x, y); usual = rows(db, f"select count(*)*1.0/max(1,count(distinct day)) from rec where kind in {DONE} and day between ? and ?", (date.fromisoformat(x) - timedelta(90)).isoformat(), (date.fromisoformat(x) - timedelta(1)).isoformat())[0][0] or 0
        n = rows(db, f"select count(*) from rec where kind in {DONE} and day between ? and ?", *pair)[0][0]; days = apart(x, y) + 1
        journeys.append({"country": place, "how": sorted(t["how"]), "map": [n for n, in rows(db, "select name from place join rec on rec.id=rec where how in ('looked','saved') and name<>'' and day between ? and ? group by name order by min(ts) limit 60", (date.fromisoformat(x) - timedelta(10)).isoformat(), (date.fromisoformat(y) + timedelta(10)).isoformat()) if (r := rows(db, "select lat, lng from place where name=? limit 1", n)) and geo.country(round(r[0][0], 2), round(r[0][1], 2)) == place][:6], "cities": cities, "from": x, "to": y, "days": days, "left": t["left"], "back": t["back"], "ready": ready[0] if ready else None, "pace": round(n / days / usual, 2) if usual else None,
                         "people": rows(db, "select who, count(*) from rec where kind='dm_sent' and who not in ('Notes to self','Facebook user','') and day between ? and ? group by 1 order by 2 desc limit 4", *pair), "searches": [t for t, in rows(db, "select text from rec where kind='search' and text not like '%@%' and text not like 'http%' and day between ? and ? group by lower(text) order by min(ts) limit 8", *pair)],
                         "photos": [r[0] for r in rows(db, "select media.rowid from media join rec on rec.id=media.rec where kind in ('dm_sent','story_post') and day between ? and ? order by ts limit 12", *pair)]})
    for a, b, d in moves: told.append((1, f"From {a} to {b}", f"Your usual country changes around {{{d}}}."))
    if journeys:
        c, n = Counter(t["country"] for t in journeys).most_common(1)[0]; same = [t for t in journeys if t["country"] == c]; city = Counter(x for t in same for x in t["cities"]).most_common(1); w = city[0][0] if city else c; month = {t["from"][5:7] for t in same}; when = sorted({t["from"][:4] for t in same})
        if len(when) > 1: told.append((.95, f"{w} in {', '.join(when[:-1])} and {when[-1]}" + (f", always in {date(2000, int(min(month)), 1):%B}" if len(month) == 1 else ""), "Pieced together from " + " and ".join({"login": "where your account was opened", "phone": "your phone's own position"}[h] for h in sorted({h for t in same for h in t["how"]}, reverse=True)) + "."))
        else: t = same[0]; told.append((.8, f"{w}, {{{t['from']}}}", "The only trip abroad your data shows." if len(journeys) == 1 else f"One of {len(journeys)} trips abroad."))
    dream = sorted(((c, len(k["days"]), len(k["spots"]), [n for n, _ in k["names"].most_common(3)], min(k["days"]), max(k["days"])) for c, k in looks.items()), key=lambda r: -r[1]); unseen = [r for r in dream if r[0] not in been]
    if unseen and unseen[0][1] >= 3: told.append((.35 + min(.4, len(unseen) / 60), f"{len(dream)} countries on the map, traces of you in {len(been)}", f"{unseen[0][0]} is the one you open most without a sign of having been there: {unseen[0][1]} different days."))
    full = {y: (sum(k > 100 for k in v), len(v)) for y, v in year.items() if len(v) >= 20}
    if len(full) >= 3:
        y = max(full, key=lambda y: full[y][0] / full[y][1]); k, n = full[y]; m, o = (sum(v[i] for q, v in full.items() if q != y) for i in (0, 1)); share, rest = k / n, m / o; both = (k + m) / (n + o); z = (share - rest) / math.sqrt(both * (1 - both) * (1 / n + 1 / o)) if 0 < both < 1 else 0
        if z > st.NormalDist().inv_cdf(1 - .05 / len(full)) + 1 and share > rest + .1: told.append((.4 + min(.4, share - rest), f"In {y} you looked further away", f"{share:.0%} of what you opened on Maps that year was more than 100 km from home. In your other years it's {rest:.0%}."))
    if far and far[0] > 300: told.append((.25 + far[0] / 60000, f"The furthest you looked: {(geo.name(round(far[2], 1), round(far[3], 1)) ).removeprefix('near ')}", f"{far[0]:,.0f} km from home, on {{{far[1]}}}."))
    local = lived | {at and at["country"]} | ({n for n, y, x in geo.cities() if km(y, x, at["lat"], at["lng"]) < 40} if at else set()); floor = enough(sum(len(p["days"]) for p in wrote.values()), .002, 2); talk = sorted(({"name": n, "first": min(p["days"]), "last": max(p["days"]), "n": len(p["days"]), "months": months(p["days"]), "who": p["who"].most_common(1)[0][0] if p["who"] else None, "open": True} for n, p in wrote.items() if len(p["days"]) >= floor and n not in local), key=lambda p: -p["n"])
    if talk: p = talk[0]; told.append((.2 + min(.4, p["n"] / 400), f"{p['name']} comes up more than any other place", f"You wrote its name on {p['n']} days since {{{p['first']}}}" + (f", mostly to {p['who']}." if p["who"] else ".")))
    logins = rows(db, "select ts, who from rec where source='facebook' and kind='device_access' and who<>'' order by ts"); near = [(p, q) for p, q in zip(logins, logins[1:]) if q[0] - p[0] < 1800]
    return {"told": ranked(told), "home": at, "been": sorted(been), "trips": journeys, "moves": moves, "near": trips(db), "dream": [r for r in dream if r[0] not in lived][:24], "countries": len(dream),
            "talk": sorted(talk[:18], key=lambda p: p["first"]), "reach": [[y, round(sorted(v)[len(v) // 2], 1), round(sum(k > 100 for k in v) / len(v), 3), len(v)] for y, v in sorted(year.items()) if len(v) >= 10], "jumps": [len(near), sum(p[1] != q[1] for p, q in near)]}
