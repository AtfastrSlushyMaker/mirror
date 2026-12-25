"""Names and phrases found in the data itself, so nobody has to keep a list of games, brands or hobbies."""
import re
from collections import defaultdict
from difflib import SequenceMatcher
from .interests import STOP
from .words import SAY

TOKEN = re.compile(r"[^\W_]+(?:['’][^\W_]+)*")
COMMON = STOP | set("your you're i'm im i'll don't dont it's there their them they then than just like some any been being more most much very only also into about after before because really want need make made get got getting going know think use using used does did doing done could would i we us our me my he she his her him if or as at be by do go in is it no of on so to up an am way thing things good best better first last next still even every here now give tell explain please help find show avec sur dans mon mes ton est sont pas plus comment pourquoi quel quelle quoi sans mais tout tous une de la le du en et je tu il au aux ce ces".split())


COMMON |= {w.replace("'", "") for w in COMMON} | {w.replace("'", "’") for w in COMMON} | set("what's whats who's whos that's thats how's hows isn't isnt can't cant doesn't doesnt won't wont".split())


def plain(t): return t in COMMON or any(p.fullmatch(t) for p in SAY.values())


def enough(total, share, floor):
    """A minimum that grows with the data, so a small export still shows something and a big one isn't noise."""
    return max(floor, round(total * share))


def phrases(data, least):
    """data: (day, text) pairs. Returns {phrase: set of days} for one to three words in a row, used on at least `least` different days."""
    texts = {(d, t.lower()[:200]) for d, t in data}; seen = defaultdict(set); split = [(d, TOKEN.findall(t)) for d, t in texts]
    for d, ws in split:
        for w in ws: seen[w].add(d)
    keep = {w for w, v in seen.items() if len(v) >= least}; dull = {w for w in keep if plain(w)}; out = defaultdict(set)
    for d, ws in split:
        for i, w in enumerate(ws):
            if w not in keep or w in dull: continue
            for n in (1, 2, 3):
                part = ws[i:i + n]
                if len(part) < n or part[-1] not in keep: break
                if part[-1] in dull or (n == 1 and (len(w) < 3 or w.isdigit())): continue
                out[" ".join(part)].add(d)
    return {p: v for p, v in out.items() if len(v) >= least}


def distinct(found, score, top):
    """The best phrases with no word repeated. A longer phrase stands in for a word that mostly appears inside it."""
    longer = defaultdict(list); used, out = set(), []
    for p in found:
        ws = p.split()
        if len(ws) > 1:
            for w in {*ws, *(" ".join(ws[i:i + 2]) for i in range(len(ws) - 1))} - {p}: longer[w].append(p)
    for p in sorted(found, key=score, reverse=True):
        while up := max((q for q in longer.get(p, []) if len(found[q]) >= .6 * len(found[p])), key=lambda q: len(found[q]), default=None): p = up
        if used & set(p.split()): continue
        used |= set(p.split()); out.append(p)
        if len(out) == top: break
    return out


def leads(data):
    """How often a phrase opens the search it is in. Names open a search ("naruto filler list"), filler words sit in the middle."""
    every, front = defaultdict(set), defaultdict(set)
    for _, t in data:
        t = t.lower()[:200]; ws = TOKEN.findall(t)
        for i in range(len(ws)):
            for n in (1, 2, 3):
                if i + n > len(ws): break
                p = " ".join(ws[i:i + n]); every[p].add(t)
                if not i: front[p].add(t)
    return lambda p: len(front[p]) / max(1, len(every[p]))


def private(db):
    """Says whether a word mostly turns up beside searches the import left out, so it stays off the pages."""
    near = {t for t, in db.execute("select slot from apart")}; hit, n = defaultdict(int), defaultdict(int)
    if not near: return lambda p: False
    for t, text in db.execute("select ts, lower(substr(text,1,200)) from rec where kind='search'"):
        ws = TOKEN.findall(text)
        for p in {" ".join(ws[i:i + k]) for i in range(len(ws)) for k in (1, 2, 3) if i + k <= len(ws)}: n[p] += 1; hit[p] += t // 900 in near
    return lambda p: any(hit[w] > .3 * max(1, n[w]) for w in {p, *p.split()} if n[w] >= 3)


SEARCHES = "select day, substr(text,1,200) from rec where kind='search' and text<>'' and text not like 'http%'"


def firsts(db, each=6):
    """What entered the owner's searches each year and stayed: new names, ranked by how many different days they came back. A name has to have been the whole search at least once."""
    data = [tuple(r) for r in db.execute(SEARCHES)]
    if not data: return []
    alone = {" ".join(TOKEN.findall(t.lower())) for _, t in data}; own = {w for v, in db.execute("select value from info where key like '%_me'") for w in TOKEN.findall(v.lower())}; days = {d for d, _ in data}; begin = min(days); found = phrases(data, enough(len(days), .002, 3)); lead, hide = leads(data), private(db)
    ago = lambda a, b: (int(b[:4]) - int(a[:4])) * 12 + int(b[5:7]) - int(a[5:7])
    new = {p: v for p, v in found.items() if ago(begin, min(v)) >= 4 and p in alone and lead(p) >= .4 and not own & set(p.split()) and not hide(p)}; out, used = [], set()   # four months in, so "new" means new to them and not new to the export
    for y in sorted({min(v)[:4] for v in new.values()}):
        c = {p: v for p, v in new.items() if min(v)[:4] == y and not any(SequenceMatcher(None, w, u).ratio() > .8 for w in p.split() for u in used)}
        for p in distinct(c, lambda p: len(c[p]), each):
            if p in c: used |= set(p.split()); out.append([p, min(c[p]), max(c[p]), len(c[p])])
    return sorted(out, key=lambda r: r[1])
