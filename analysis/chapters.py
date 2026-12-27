"""Where one period of a life ended and the next began, found in the data. No dates are given to it: it looks for the weeks where who, what and when all shift and stay shifted."""
import math, re, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from operator import mul
import geo
from .common import BEEN, DONE, NOBODY, rows
from .habits import nights
from .phrases import COMMON, enough, private
from .relations import own_names
from .watched import ranked

WEEK, SHORT = 7, 8   # a chapter lasts eight weeks or more
STRICT = 3            # weeks next to each other are alike, so a cut has to earn more than it would with separate weeks
CAP = 3               # one thing that jumps, like a group chat replaced by a new one, can't make a chapter alone
HOURS = ("after midnight", "in the morning", "in the afternoon", "in the evening"); STREAMS = ("dm_sent", "search", "watch", "ai_prompt", "post_like", "tiktok_watch", "game", "listen")
LOOKS = "('search','image_search','video_search','ai_search','ai_prompt','watch','post_like','game','store_search')"
Monday = lambda d: (date.fromisoformat(d).toordinal() - 1) // WEEK


def features(db):
    """One row per week. Every number is a share within its own service, measured from that service's usual share, so a service that begins or ends changes nothing by itself."""
    span = rows(db, f"select min(day), max(day) from rec where kind in {DONE}")[0]
    if not span[0]: return None
    active = [d for d, in db.execute(f"select distinct day from rec where kind in {DONE} order by 1")]; lo, hi = Monday(active[len(active) // 200]), Monday(active[-1]); n = hi - lo + 1
    if n < 3 * SHORT: return None
    talk, looks, hours = defaultdict(Counter), defaultdict(lambda: defaultdict(Counter)), defaultdict(lambda: defaultdict(Counter)); total = defaultdict(Counter)
    for w, d, k in db.execute(f"select who, day, count(*) from rec where kind='dm_sent' and who not in {NOBODY} group by 1,2"): talk[Monday(d) - lo][w] += k
    for t, s, d, k in db.execute(f"select topic, kind, day, count(*) from topic join rec on rec.id=rec where kind in {LOOKS} group by 1,2,3"): looks[s][Monday(d) - lo][t] += k
    for s, d, h, k in db.execute(f"select kind, day, hour/6, count(*) from rec where kind in {STREAMS} group by 1,2,3"): i = Monday(d) - lo; hours[s][i][HOURS[h]] += k; total[s][i] += k
    cols, kind, begin = {}, {}, {}   # begin: the first week each service has records

    def shares(name, by, keep, group, weight):
        """Shares of each week in one service, less their usual level. A week with too little in it says nothing."""
        full = {i for i, c in by.items() if 0 <= i < n and sum(c.values()) >= 8}
        if len(full) < 2 * SHORT: return
        for x in keep:
            v = {i: math.sqrt(by[i][x] / sum(by[i].values())) for i in full}; m = st.mean(v.values()); key = (group, x)
            for i, y in v.items(): cols.setdefault(key, defaultdict(list))[i].append((y - m, math.sqrt(sum(by[i].values()))))
            kind[key] = weight
    often = Counter(); [often.update({w: math.sqrt(k)}) for c in talk.values() for w, k in c.items()]; shares("talk", talk, [w for w, _ in often.most_common(24)], "who", 1)
    themes = Counter(); [themes.update(c) for s in looks.values() for c in s.values()]; themes = [t for t, _ in themes.most_common(16)]
    for s, by in looks.items():
        for i in by: by[i]["…"] = max(0, total[s][i] - sum(by[i].values()))
        shares(s, by, themes, "what", .8)
    for s, by in hours.items(): shares(s, by, HOURS, "when", 1)
    for s, c in total.items():
        on = sorted(i for i in c if 0 <= i < n and c[i])
        if len(on) < 2 * SHORT: continue
        a = on[len(on) // 50]; v = {i: math.log1p(c[i]) for i in range(a, on[-1] + 1)}; m = st.mean(v.values()); begin[s] = a; cols["much", s] = defaultdict(list, {i: [(y - m, 1)] for i, y in v.items()}); kind["much", s] = .6
    table = {}
    for key, by in cols.items():
        v = [sum(y * w for y, w in by[i]) / sum(w for _, w in by[i]) if i in by else None for i in range(n)]; first = 0 if key[0] == "much" else next((x for x in v if x is not None), 0); hold = []
        for x in v: hold.append(x if x is not None else hold[-1] if hold else first)   # a week without data repeats the one before
        s = noise(hold)
        if s: table[key] = [max(-CAP, min(CAP, x / s)) * kind[key] for x in hold]
    return lo, n, table, begin


def noise(v):
    """How much a number wobbles when nothing changes, counting slow wobbles too: from the difference between one eight-week stretch and the next."""
    m = [st.mean(v[i:i + SHORT]) for i in range(0, len(v) - SHORT + 1, SHORT)]; d = sorted(abs(a - b) for a, b in zip(m, m[1:])); slow = d[len(d) * 2 // 3] / .967 / math.sqrt(2) * math.sqrt(SHORT) if d else 0
    fast = st.pstdev(b - a for a, b in zip(v, v[1:])) / math.sqrt(2) if len(v) > 2 else 0; return max(slow, fast)


def cuts(table, n):
    """The best places to cut, all chosen together. Each extra cut has to earn more than chance would give over this many numbers and weeks (the Bayesian information criterion)."""
    cols = list(table.values()); one = [[0.0] * len(cols)]
    for i in range(n): one.append([a + c[i] for a, c in zip(one[-1], cols)])
    two = [0.0]
    for i in range(n): two.append(two[-1] + sum(c[i] ** 2 for c in cols))
    price = (len(cols) * .5 + 1) * math.log(n) * STRICT; best, back = [-price] + [1e18] * n, [0] * (n + 1)

    def cost(i, j): d = [b - a for a, b in zip(one[i], one[j])]; return two[j] - two[i] - sum(map(mul, d, d)) / (j - i)
    for j in range(SHORT, n + 1):
        for i in [0, *range(SHORT, j - SHORT + 1)]:
            c = best[i] + price
            if c < best[j] and (c := c + cost(i, j)) < best[j]: best[j], back[j] = c, i
    out, j = [], n
    while j: out.append(j); j = back[j]
    ends = out[::-1]; starts = [0, *ends[:-1]]; gain = [cost(a, e) - cost(a, b) - cost(b, e) - price for a, b, e in zip(starts, ends, ends[1:])]
    return list(zip(starts, ends)), gain, price


def chapters(db, a):
    found = features(db)
    if not found or not found[2]: return {"chapters": []}
    lo, n, table, begin = found; parts, gain, price = cuts(table, n); day = lambda w: (date.fromordinal((lo + w) * WEEK + 1)).isoformat(); end = lambda w: (date.fromordinal((lo + w) * WEEK)).isoformat(); last = rows(db, "select max(day) from rec")[0][0]
    span = [(day(i), min(last, end(j))) for i, j in parts]; mean = [{k: sum(v[i:j]) / (j - i) for k, v in table.items()} for i, j in parts]; which = lambda d: next((x for x, (s, e) in enumerate(span) if s <= d <= e), None)
    who, wrote = defaultdict(Counter), Counter()
    for w, d, k in db.execute(f"select who, day, count(*) from rec where kind in ('dm_sent','dm_received') and who not in {NOBODY} group by 1,2"):
        if (i := which(d)) is not None: who[i][w] += k; wrote[i] += k
    words = says(db, which, len(span)); late = defaultdict(list)
    for d, h in nights(db).items():
        if (i := which(d.isoformat())) is not None: late[i].append(h)
    base, spots = None, defaultdict(lambda: defaultdict(set)); every = defaultdict(set)
    for d, y, x in db.execute(f"select distinct day, round(lat,1), round(lng,1) from place join rec on rec.id=rec where how in {BEEN} and how<>'guess'"):
        if (i := which(d)) is not None: spots[i][y, x].add(d); every[y, x].add(d)
    if every: base = max(every, key=lambda p: len(every[p]))
    pics = defaultdict(lambda: ([], []))   # what they posted, and what they only sent
    for r, d, own in db.execute("select media.rowid, day, kind<>'dm_sent' from media join rec on rec.id=rec where kind in ('dm_sent','story_post','post') and (path like '%.jpg' or path like '%.jpeg') order by ts"):
        if (i := which(d)) is not None: pics[i][not own].append(r)
    busy = Counter(); had = Counter()
    for d, k in db.execute(f"select day, count(*) from rec where kind in {DONE} group by 1"):
        if (i := which(d)) is not None: busy[i] += k; had[i] += 1
    out, taken = [], set()
    for i, (s, e) in enumerate(span):
        apart = stands(mean, parts, i); name = naming(apart, words[i], taken); far = []
        for p, ds in sorted(spots[i].items(), key=lambda x: -len(x[1])):
            if base and math.hypot(p[0] - base[0], (p[1] - base[1]) * math.cos(math.radians(base[0]))) > .5 and (g := geo.name(*p)) and g not in far: far.append(g)
        out.append({"name": name, "from": s, "to": e, "weeks": parts[i][1] - parts[i][0], "who": [[w, round(k / wrote[i], 3)] for w, k in who[i].most_common(4) if k >= max(10, .03 * wrote[i])], "what": [x for g, x, z in apart if g == "what" and z > .25][:4], "words": words[i][:8], "night": round(st.median(late[i]), 2) if len(late[i]) >= 14 else None, "places": far[:3], "photo": (lambda p, own: [p[len(p) // 2], own] if p else None)(pics[i][0] or pics[i][1], bool(pics[i][0])), "day": round(busy[i] / max(1, had[i])),
                    "change": shift(mean[i - 1], mean[i], {s for s, w in begin.items() if w > sum(parts[i - 1]) / 2}) if i else [], "clear": round(gain[i - 1] / price, 2) if i else None})
    told = []
    if len(out) > 1:
        long = max(out, key=lambda c: c["weeks"]); told.append((.4, f"Your longest chapter lasted {length(long['weeks'])}", f"“{long['name']}”, from {{{long['from']}}} to {{{long['to']}}}."))
        turn = max(range(1, len(out)), key=lambda i: out[i]["clear"]); told.append((.6, f"The biggest turn came in {month(out[turn]['from'])}", f"That is where the most changed at once{': ' + spoken(out[turn]['change']) if out[turn]['change'] else ''}. “{out[turn - 1]['name']}” ended and “{out[turn]['name']}” began."))
        told.append((.5, f"Your data falls into {len(out)} chapters", f"Each one begins where who you write to, what you look up and the hours you keep changed together and stayed changed for at least {SHORT} weeks."))
    return {"chapters": out, "told": ranked(told)}


def month(d): return date.fromisoformat(d).strftime("%B %Y")
def length(w): return f"{w} weeks" if w < 17 else f"{round(w / 4.35)} months" if w < 104 else f"{w / 52.18:.1f} years".replace(".0 ", " ")


def stands(mean, parts, i):
    """What sets one chapter apart from the others: [(group, name, how far)], strongest first."""
    rest = [(m, b - a) for j, (m, (a, b)) in enumerate(zip(mean, parts)) if j != i]; total = sum(w for _, w in rest) or 1
    return sorted(((g, x, v - (sum(m[g, x] * w for m, w in rest) / total if rest else 0)) for (g, x), v in mean[i].items()), key=lambda t: -abs(t[2]))


NIGHT = {"after midnight": "late nights", "in the morning": "mornings", "in the afternoon": "afternoons", "in the evening": "evenings"}; MUCH = {"dm_sent": "messages", "search": "Google searches", "watch": "YouTube videos", "ai_prompt": "AI prompts", "post_like": "likes", "tiktok_watch": "TikToks", "game": "games", "listen": "songs"}


def naming(apart, words, taken):
    """One person and one subject where both stand out, or whatever does."""
    glue = lambda x, y: ", " if " and " in x + y else " and "; up = lambda g: [x for h, x, z in apart if h == g and z > .4]; fresh = lambda xs: sorted(xs, key=lambda x: any(x in t for t in taken)); first = lambda w: w if len(w) < 28 else w.split(",")[0] if "," in w[:28] else w[:28].rsplit(" ", 1)[0] + "…"
    who, what, when = [first(w.removesuffix(" (group)")) for w in up("who")], up("what"), [NIGHT[x] for x in up("when")]; a = fresh(who[:3]); b = fresh(what[:3] + [w[0] for w in words[:2]] + when[:1])   # what an earlier chapter already used comes last
    tries = [f"{x}{glue(x, y)}{y}" for x in a for y in b] + a + [f"{x[0].upper() + x[1:]}{glue(x, y)}{y}" for x in b for y in b if x != y] + [x[0].upper() + x[1:] for x in b] + ["An ordinary stretch"]
    name = next((t for t in tries if t not in taken), tries[-1]); taken.add(name); return name


def shift(a, b, new):
    """What changed most between two chapters: more or less, of what sort, and which. A service whose records only began there can't be compared."""
    out = []
    for (g, x), z in sorted(((k, b[k] - a[k]) for k in b), key=lambda t: -abs(t[1])):
        if abs(z) < .35 or len(out) == 4: break
        if g == "much" and (x not in MUCH or x in new): continue
        out.append([z > 0, g, MUCH[x] if g == "much" else x])
    return out


def spoken(change):
    from .joined import listed
    say = {"who": lambda x: "with " + x.removesuffix(" (group)"), "what": lambda x: "about " + x, "when": lambda x: x, "much": lambda x: "in " + x}
    return "; ".join(f"more {listed(up)}" if more else f"less {listed(up)}" for more in (True, False) if (up := [say[g](x) for m, g, x in change[:4] if m == more]))


def says(db, which, k):
    """The words that set each chapter's searches apart from the others (log-odds with a prior), used on several days."""
    c, days, own = [Counter() for _ in range(k)], defaultdict(set), own_names(db) | COMMON; hide = private(db)
    for d, t in db.execute("select distinct day, lower(substr(text,1,160)) from rec where kind in ('search','video_search','ai_search') and text not like 'http%'"):
        if (i := which(d)) is None: continue
        for w in {w for w in re.findall(r"[^\W\d_][^\W_]{3,}", t) if w not in own}: c[i][w] += 1; days[i, w].add(d)
    every = sum(c, Counter()); total = sum(every.values()); out = []
    for i in range(k):
        n, found = sum(c[i].values()), []
        for w, x in c[i].items():
            if len(days[i, w]) < enough(n, .0004, 3) or total == n: continue
            p, o = every[w] / total * 500, every[w] - x; z = (math.log((x + p) / (n + 500 - x - p)) - math.log((o + p) / (total - n + 500 - o - p))) / math.sqrt(1 / (x + p) + 1 / (o + p))
            if z > 2.5 and not hide(w): found.append((z, w, len(days[i, w])))
        out.append([[w, d] for _, w, d in sorted(found, reverse=True)[:10]])
    return out
