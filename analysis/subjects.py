"""Subjects found in the owner's own words, in any language and with no list of topics. Words that keep turning up together form a subject."""
import math, re
from collections import Counter, defaultdict
from itertools import combinations
from .cluster import communities
from .interests import STOP
from .phrases import COMMON, enough
from .relations import own_names
from .watched import months, ranked

ASKED = "('search','video_search','ai_search','store_search','image_search','map_search','ai_prompt','watch','video_like','post_like')"
VOCAB, TIE = 2500, .3   # words looked at, and how much more than chance two of them must share a line (0 is chance, 1 is always)


def lines(db):
    """Every different thing looked up or watched: its days, its words, and whether the fixed topics already cover it."""
    out = {}
    for d, t, known in db.execute(f"select day, lower(substr(text,1,160)), id in (select rec from topic) from rec where kind in {ASKED} and text<>'' and text not like 'http%'"):
        out.setdefault(t, [set(), known])[0].add(d)
    skip = STOP | COMMON | own_names(db)
    return [(days, {w for w in re.findall(r"[^\W\d_][^\W_]{2,}", t) if w not in skip}, known) for t, (days, known) in out.items()]


def subjects(db, a=None):
    data = lines(db); n = len(data); seen = Counter(w for _, ws, _ in data for w in ws); spread = defaultdict(set)
    for days, ws, _ in data:
        for w in ws: spread[w] |= days
    floor = enough(n, .0002, 4); words = {w for w, c in seen.most_common(VOCAB) if c >= floor and len(spread[w]) >= 3}; pairs = Counter()
    for _, ws, _ in data: pairs.update(combinations(sorted(ws & words)[:14], 2))
    tie = lambda x, y, c: math.log(c * n / (seen[x] * seen[y])) / -math.log(c / n) if c < n else 0
    edges = {(x, y): t for (x, y), c in pairs.items() if c >= max(3, floor / 2) and (t := tie(x, y, c)) >= TIE}
    where = {}; groups = [g for g in communities(edges, 2.5) if len(g) >= 3]; strong = Counter()
    for (x, y), t in edges.items(): strong[x] += t * math.sqrt(pairs[x, y]); strong[y] += t * math.sqrt(pairs[x, y])
    for i, g in enumerate(groups):
        for w in g: where[w] = i
    found = defaultdict(lambda: {"days": set(), "n": 0, "new": 0})
    for days, ws, known in data:
        for i, c in Counter(where[w] for w in ws if w in where).items():
            if c >= 2: f = found[i]; f["days"] |= days; f["n"] += 1; f["new"] += not known   # one word alone can mean anything
    out = []; least = enough(len(set().union(*(d for d, _, _ in data))), .002, 3)
    for i, f in found.items():
        top = sorted(groups[i], key=lambda w: -strong[w]); days = sorted(f["days"]); core = list(combinations(sorted(top[:5]), 2))
        if sum(p in edges for p in core) < len(core) * .6: continue   # words that are only strung together, not one subject
        if len(days) >= least: out.append({"name": " ".join(top[:3]), "words": top[:12], "n": len(days), "lines": f["n"], "tight": round(sum(edges.get(p, 0) for p in core) / len(core), 2), "new": round(f["new"] / f["n"], 2), "first": days[0], "last": days[-1], "months": months(days), "on": days})
    return {"n": n, "words": len(words), "found": sorted(out, key=lambda s: -s["n"])}
