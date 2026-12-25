"""What the owner is into and how it changes."""
import math, re
from collections import Counter, defaultdict
from .common import rows
from .once import once

STOP = set("the and for you your with that this from are was were have has had how what why when who where which can does did will should not all but out get one its les des est dans pour que qui une sur com www https http site youtube shorts video new vs".split())
INTO = "('search','video_search','ai_search','store_search','watch','ai_prompt','post_like','comment','page_like','group_visit','vote','live_chat','x_like')"   # looked up, watched, liked or written, on any service


def fair(cells, topics):
    """{topic: {year: how many of every 1,000 things}} as if every service had been there every year.
    cells is {(service, year): things}, topics is {topic: {(service, year): things about it}}. A topic has its own usual share on each service, and one number per year that raises or lowers them all;
    both are fitted together, so a new service that is full of one topic doesn't look like a new interest."""
    size = Counter(); [size.update({c: n}) for (c, _), n in cells.items()]; total = sum(size.values()) or 1; years = {y for _, y in cells}; out = {}
    for t, hit in topics.items():
        factor = dict.fromkeys(years, 1.0); got, when = Counter(), Counter()
        for (c, y), n in hit.items(): got[c] += n; when[y] += n
        for _ in range(60):
            need = Counter(); [need.update({c: n * factor[y]}) for (c, y), n in cells.items()]; usual = {c: got[c] / need[c] if need[c] else 0 for c in size}
            want = Counter(); [want.update({y: n * usual[c]}) for (c, y), n in cells.items()]; factor = {y: when[y] / want[y] if want[y] > 1e-9 else 0 for y in years}
        base = sum(usual[c] * n for c, n in size.items()) / total; out[t] = {y: 1000 * base * f for y, f in factor.items()}
    return out


def counted(db, least=100):
    """Things per service and year, and how many of them are about each topic."""
    app = "case when source='google' then source||kind else source end"; total = dict(rows(db, f"select year, count(*) from rec where kind in {INTO} group by 1 having count(*)>={least}")); cells, topics = {}, defaultdict(dict)
    for c, y, n in db.execute(f"select {app}, year, count(*) from rec where kind in {INTO} group by 1,2"):
        if y in total: cells[c, y] = n
    for t, c, y, n in db.execute(f"select topic, {app}, year, count(*) from topic join rec on rec.id=rec where kind in {INTO} group by 1,2,3"):
        if y in total: topics[t][c, y] = n
    return cells, topics, sorted(total)


@once
def drift(db, a):
    """How many of every 1,000 things are about each topic, per year, and the subjects that took hold, let go and came back."""
    from .arcs import arcs
    cells, topics, years = counted(db); level = fair(cells, topics); out = [{"topic": t, "n": sum(topics[t].values()), "years": [round(v[y], 1) for y in years]} for t, v in level.items()]
    starts = [[k, d] for k in ("search", "watch", "post_like", "ai_prompt") for d, in [db.execute("select day from rec where kind=? order by ts limit 1 offset (select count(*)/200 from rec where kind=?)", (k, k)).fetchone() or (None,)] if d]   # past the first stray entries
    found = arcs(db); held = [s for s in found["subjects"] if s["holds"]]
    return {"starts": starts, "years": years, "rows": sorted(out, key=lambda r: -r["n"]), "arcs": held[:18], "typical": found["typical"], "holds": found.get("runs", 0), "path": found["start"], "told": drift_told(db, out, years, found)}


def drift_told(db, out, years, found):
    from .watched import ranked
    told = []; days = defaultdict(Counter)
    for t, y, n in db.execute(f"select topic, year, count(distinct day) from topic join rec on rec.id=rec where kind in {INTO} group by 1,2"): days[t][y] += n
    if len(years) >= 4:
        k = max(1, len(years) // 3); early, late = years[:k], years[-k:]; moved = []
        for r in out:
            a, b = sum(r["years"][:k]) / k, sum(r["years"][-k:]) / k; m, n = sum(days[r["topic"]][y] for y in early), sum(days[r["topic"]][y] for y in late); wobble = math.sqrt(a * a / max(1, m) + b * b / max(1, n))   # how far luck alone could move it, going by the days it came up
            if m + n >= 20 and abs(b - a) > 3 * wobble: moved.append((b - a, a, b, r["topic"]))
        early_, late_ = (f"{ys[0]}" if len(ys) == 1 else f"{ys[0]} to {ys[-1]}" for ys in (early, late))
        if moved:
            d, a, b, t = max(moved); lost = min(moved)
            if d > 0 and lost[0] < 0: told.append((.6 + min(.3, abs(d) / 300), f"More {t}, less {lost[3]}", f"Of every 1,000 things you looked up, watched or liked, {a:.0f} were about {t} in {early_}, and {b:.0f} in {late_}. {lost[3]} went from {lost[1]:.0f} to {lost[2]:.0f}."))
            else: told.append((.5, f"{t} {'grew' if d > 0 else 'shrank'}", f"Of every 1,000 things, {a:.0f} were about it in {early_}, and {b:.0f} in {late_}."))
    back = [s for s in found["subjects"] if len(s["holds"]) >= 3]
    if back:
        s = max(back, key=lambda s: len(s["holds"])); told.append((.45 + min(.35, len(s["holds"]) / 40), f"{s['name']} came back {len(s['holds']) - 1} times", f"It took hold of you {len(s['holds'])} times between {{{s['holds'][0][0]}}} and {{{s['holds'][-1][1]}}}, for {max(h[3] for h in s['holds']):,} days at the longest."))
    if found["typical"]: told.append((.5, f"A subject usually holds you for {found['typical']:.0f} days", f"The middle value of {found['runs']:,} times that something came up far more often than it normally does for you."))
    p = found["start"]
    if p.get("n", 0) >= 10:
        a, n = p["first"][0]; usual = p["share"].get(a, 0); rate = n / p["n"]; z = (rate - usual) / math.sqrt(max(1e-9, usual * (1 - usual) / p["n"]))
        for b, m in p["first"]:
            u = p["share"].get(b, 0); y = (m / p["n"] - u) / math.sqrt(max(1e-9, u * (1 - u) / p["n"]))
            if m >= 5 and y > z: a, n, usual, rate, z = b, m, u, m / p["n"], y
        if z > 2.5: told.append((.4 + min(.3, z / 20), f"{NAMES.get(a, a.title())} is where things start for you", f"{rate:.0%} of the {p['n']} times something new took hold, the first sign was there. It holds {usual:.0%} of everything you look up."))
    return ranked(told)


NAMES = {"youtube": "YouTube", "chatgpt": "ChatGPT", "tiktok": "TikTok", "google": "Google"}


def eras(db, a):
    """Words that set one year's searches apart from the other years (log-odds with a prior)."""
    from .phrases import COMMON, TOKEN
    own = {w for _, v in rows(db, "select key, value from info where key like '%_me'") for w in TOKEN.findall(v.lower())}; c = defaultdict(Counter); hide = STOP | COMMON | own
    for y, t in db.execute("select distinct year, lower(trim(text)) from rec where kind in ('search','image_search','video_search','store_search') and text not like 'http%'"): c[y].update({x for x in re.findall(r"[^\W\d_][\w']{2,}", t)} - hide)   # the same search twice in a year counts once
    every = sum(c.values(), Counter()); N = sum(every.values()); out = []
    for y in sorted(c):
        n = sum(c[y].values()); rest, found = N - n, []
        if n < 150 or rest <= 0: continue
        for w, k in c[y].items():
            if k < max(4, min(12, n / 300)): continue
            prior, other = every[w] / N * 500, every[w] - k
            here, there = math.log((k + prior) / max(1, n + 500 - k - prior)), math.log((other + prior) / max(1, rest + 500 - other - prior))
            found.append(((here - there) / math.sqrt(1 / (k + prior) + 1 / (other + prior)), w, k))
        out.append({"year": y, "words": [[w, k] for z, w, k in sorted(found, reverse=True)[:14] if z > 2]})
    return {"eras": out}
