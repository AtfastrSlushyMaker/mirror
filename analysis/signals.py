"""Things nobody told them: likely sleep, attention, rabbit holes and firsts, and how companies label them."""
import json, re, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from .common import AWAKE, DONE, clock, local, rows
from .once import once
from .focus import attention
from .interests import STOP
from .phrases import COMMON, enough, firsts
from .rest import sleep
from .watched import ranked
from topics import find


@once
def curious(db, a):
    back = rows(db, "select lower(trim(text)), count(distinct day), min(day), max(day) from rec where kind='search' and length(text)>5 group by 1 having count(distinct day)>=8 order by 2 desc limit 20")
    seen, text = defaultdict(Counter), defaultdict(set)
    for d, t in db.execute("select day, lower(trim(text)) from rec where kind='search'"):
        if t in text[d]: continue
        text[d].add(t)
        for x in {x for x in re.findall(r"[^\W\d_]{4,}", t)} - STOP: seen[x][d] += 1
    holes, used = [], set()
    for x, c in seen.items():
        d, n = c.most_common(1)[0]
        if n >= 7 and n / sum(c.values()) >= .5: holes.append((n, x, d))
    out = []
    for n, x, d in sorted(holes, reverse=True):
        if d in used: continue
        used.add(d); out.append({"word": x, "day": d, "n": n, "asked": sorted((t for t in text[d] if x in t), key=len, reverse=True)[:4]})
        if len(out) == 15: break
    from .arcs import arcs
    found = arcs(db); new = firsts(db); held = [s for s in found["subjects"] if s["holds"]]
    return {"told": curious_told(new, out, found), "dives": found["dives"], "back": back, "holes": out, "firsts": new, "held": sorted(({"name": s["name"], "q": s["q"], "from": h[0], "to": h[1], "days": h[3], "active": h[2], "time": i + 1, "of": len(s["holds"])} for s in held for i, h in enumerate(s["holds"])), key=lambda h: -h["active"])[:12], "again": rows(db, "select text, max(who), count(distinct day) from rec where kind='watch' and text<>'' and text not like 'http%' group by text having count(distinct who)=1 order by 3 desc limit 12")}


def curious_told(new, holes, found):
    told = []
    if new: p, a, b, n = max(new, key=lambda f: f[3]); told.append((.35 + min(.5, n / 200), f"{p} came in {{{a[:7]}}} and stayed", f"You came back to it on {n:,} different days, more than to anything else that was new."))
    if found["dives"]: d = found["dives"][0]; told.append((.3 + min(.45, d["minutes"] / 400), f"{d['minutes']:,} minutes down one hole", f"On {{{d['day']}}} you looked up {d['n']} things about {d['name']} with no break of half an hour, using {' and '.join(map(app_name, d['apps'][:3]))}."))
    if holes: h = holes[0]; told.append((.3 + min(.4, h["n"] / 60), f"{h['n']} searches about {h['word']} in one day", f"That was {{{h['day']}}}. It makes up most of the times you ever searched the word."))
    late = max(((*x, s["name"]) for s in found["subjects"] for x in s["silent"]), default=None, key=lambda x: x[0])
    if late and late[0] >= 90: n, x, y, again, name = late; told.append((.3 + min(.4, n / 1000), f"{name} came back after {n:,} days", f"There is no sign of it between {{{x}}} and {{{y}}}. It had a hold on you before that, and again from {{{again}}}."))
    return ranked([(z, re.sub(r"\{(\d{4}-\d\d)\}", lambda m: date.fromisoformat(m[1] + "-01").strftime("%B %Y"), t), x) for z, t, x in told])


def app_name(s): return {"chatgpt": "ChatGPT", "youtube": "YouTube", "tiktok": "TikTok", "x": "X", "health": "Apple Health"}.get(s, s.capitalize())


def judged(db, lists):
    """Every label a company keeps, against what the owner did: the days its words turn up together in a search, a video, a like, a prompt or a page they follow. No match is not proof that the label is wrong."""
    root = lambda w: w[:-1] if len(w) > 4 and w.endswith("s") else w; token = lambda t: [root(w) for w in re.findall(r"[^\W_]{2,}", t.lower())]
    want = {}
    for s, v in lists.items():
        for x in v:
            ws = {w for w in token(re.sub(r"\(.*?\)", "", x)) if w not in COMMON}
            if ws: want[s, x] = ws
    if not want: return None
    alone = {root(t) for t, in db.execute("select distinct lower(trim(text)) from rec where kind in ('search','video_search','store_search') and text not like '% %'")}; needed = set().union(*want.values()); at, days = defaultdict(set), []
    for d, t in db.execute("select day, group_concat(t, ' ; ') from (select distinct day, lower(substr(text,1,160)) || ' ' || lower(who) t from rec where kind in ('search','video_search','image_search','store_search','ai_search','ai_prompt','watch','post_like','video_like','page_like','follow','subscribe','game','group_visit','install','map_search') and text not like 'http%') group by day"):
        for line in t.split(" ; "):
            for w in needed.intersection(token(line)): at[w].add(len(days))
            days.append(d)
    out, floor = defaultdict(list), enough(len(set(days)), .003, 3)
    for (s, x), ws in want.items():
        hit = set.intersection(*(at[w] for w in ws)) if all(w in at for w in ws) else set(); n = len({days[i] for i in hit}); vague = "(" in x and len(ws) == 1 and not ws & alone; out[s].append([x, min(n, floor - 1) if vague else n])   # "Now (channel)" is a name that is also a plain word, so it takes a search for just that word
    known = {w for ws in want.values() for w in ws} | {"".join(w[0] for w in re.findall(r"[^\W_]+", x.lower())) for _, x in want}   # GTA is Grand Theft Auto
    covered = {t for _, x in want for t in find(x.lower())}   # a label about cars covers driving, without sharing a word
    from .arcs import arcs
    missed = [[s["name"], s["q"], s["n"]] for s in arcs(db)["subjects"] if s["holds"] and not known & {root(w) for w in s["words"][:4]} and not covered & set(find(" ".join(s["words"][:4])))]
    return {"floor": floor, "services": [{"name": s, "n": len(v), "fits": sum(n >= floor for _, n in v), "none": sum(not n for _, n in v), "best": sorted((r for r in v if r[1] >= floor), key=lambda r: -r[1])[:14], "odd": [r[0] for r in v if not r[1]][:40]} for s, v in out.items()], "missed": sorted(missed, key=lambda m: -m[2])[:10]}


def known_firms(db, firms):
    """Advertisers whose name the owner typed, visited, installed or bought from."""
    said, alone = defaultdict(set), set(); split = lambda t: re.findall(r"[^\W_]+", t.lower())
    for d, t in db.execute("select day, substr(text,1,120) from rec where kind in ('search','store_search','visit','install','purchase','map_search','shared_with_facebook') and text<>'' and text not like 'http%'"):
        ws = split(t); alone.add(" ".join(ws))
        for i in range(len(ws)):
            for n in (1, 2, 3):
                if i + n <= len(ws): said[" ".join(ws[i:i + n])].add(d)
    out, done = {}, set()
    for x in sorted({x for v in firms.values() for x in v}, key=lambda x: (x.lower(), x)):
        k = " ".join(split(x))
        if len(k) >= 4 and k in alone and k in said and k not in done: done.add(k); out[x] = len(said[k])   # a name that is also a plain word has to have been typed by itself
    return sorted(out.items(), key=lambda r: (-r[1], r[0]))


@once
def companies(db, a):
    """Lists that a service keeps about the owner. Any source can add them with w.note('<service>_labels', json) and w.note('<service>_advertisers', json)."""
    lists = {k: defaultdict(list) for k in ("labels", "interests", "advertisers", "places")}
    for k, v in rows(db, "select key, value from info"):
        s, _, what = k.rpartition("_")
        if what in lists: lists[what][s] = json.loads(v)
    ads = "kind in ('ad_shown','ad_click','video_ad')"; marks = {s: v for s, v in lists["labels"].items()}; [marks.setdefault(s, []).extend(v) for s, v in lists.pop("interests").items()]
    whole = {}
    for s, v in marks.items():   # two services of one company often share a list
        k = frozenset(v) - set().union(*(set(x) for x in whole.values())) if whole else frozenset(v)
        if k: whole[s] = sorted(k)
    check, met = judged(db, whole), known_firms(db, lists["advertisers"]); firms = {s: set(v) for s, v in lists["advertisers"].items()}; every = set().union(*firms.values()) if firms else set(); told = []
    if every: told.append((.5 if len(met) < len(every) / 10 else .3, f"{len(every):,} advertisers have you on a list", f"You ever looked up, visited or installed {len(met):,} of them by name." if len(every) >= 20 else ""))
    if check:
        big = [s for s in check["services"] if s["n"] >= 20]
        if big: s = max(big, key=lambda s: s["none"] / s["n"]); told.append((.3 + s["none"] / s["n"] / 2, f"{s['none'] / s['n']:.0%} of what {app_name(s['name'])} says you like leaves no trace", f"Of {s['n']} labels, {s['none']} have words that never come up together in anything you searched, watched, liked or asked. {s['fits']} fit well."))
        if check["missed"]: m = check["missed"][0]; told.append((.42, f"No label mentions {m[0]}", f"It comes up on {m[2]:,} of your days. A label in other words could still cover it."))
    return {**lists, "told": ranked(told), "judged": check, "met": met[:24], "met_n": len(met), "every": len(every), "both": sum(n > 1 for n in Counter(x for v in firms.values() for x in v).values()), "shown": rows(db, "select who, count(*) from rec where kind='ad_shown' and who<>'' group by 1 order by 2 desc limit 15"), "clicked": rows(db, "select day, who, substr(text,1,120) from rec where kind='ad_click' order by ts desc"),
            "topics": rows(db, f"select topic, count(*) from topic join rec on rec.id=rec where {ads} group by 1 order by 2 desc limit 12"), "years": rows(db, f"select year, count(*) from rec where {ads} group by 1")}
