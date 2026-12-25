"""Pages that only exist because two services can be read side by side. Every link here was checked against the data; none of them says one thing caused the other."""
import re, statistics as st
from collections import Counter, defaultdict
from datetime import date
from .common import NOBODY, rows
from .interests import STOP
from .phrases import COMMON

POST = re.compile(r"/(?:reels?|p|tv)/([\w-]{6,})"); VIDEO = re.compile(r"(\d{15,})")
SOON = 30 * 60   # a question asked again somewhere else within this long


def asking(db, a):
    """Which subjects moved from searching to asking an AI, counted in days so one long chat weighs as much as one search."""
    c = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for t, y, ai, n in db.execute("select topic, year, kind<>'search', count(distinct day) from topic join rec on rec.id=rec where ((kind='search' and source='google') or kind in ('ai_prompt','ai_search')) group by 1,2,3"): c[t][y][ai] += n
    began = rows(db, "select min(year), max(year) from rec where kind='ai_prompt' and source<>'google'")[0]
    if began[0] is None or not rows(db, "select 1 from rec where kind='search' and source='google' limit 1"): return {"years": [], "topics": [], "twice": {"n": 0}, **jobs(db)}
    years = list(range(began[0], began[1] + 1)); topics = []
    for t, v in c.items():
        share = [round(v[y][1] / sum(v[y]), 3) if sum(v[y]) >= 12 else None for y in years]
        if share[0] is not None and share[-1] is not None: topics.append({"topic": t, "share": share, "days": sum(v[years[-1]])})
    topics.sort(key=lambda t: t["share"][0] - t["share"][-1])
    return {"years": years, "topics": topics, "twice": twice(db), **jobs(db)}


APP = "case when source='google' and (kind='video_search' or url like '%youtube.com/%') then 'youtube' when kind='ai_search' then 'google ai' when kind='store_search' then 'play store' when kind='map_search' then 'maps' else source end"
TYPED = "('search','video_search','ai_search','store_search','map_search','ai_prompt')"


def jobs(db):
    """What each search box is used for. Only the days on which all of them already had data are compared, so an app that arrived late isn't blamed for the years before it."""
    every = rows(db, f"select {APP}, day, count(*) from rec where kind in {TYPED} and text<>'' group by 1,2"); by = defaultdict(list); [by[a].append((d, n)) for a, d, n in every]
    if not by: return {"jobs": None, "everywhere": []}
    end = max(d for _, d, _ in every); live = {}
    for a, v in by.items():
        v.sort(); total = sum(n for _, n in v); run = 0
        for d, n in v:
            run += n
            if run > total * .01: break
        if total >= 40 and (date.fromisoformat(end) - date.fromisoformat(v[-1][0])).days <= 90 and (date.fromisoformat(end) - date.fromisoformat(d)).days >= 60: live[a] = d
    asked = defaultdict(set)
    for a, t, d in db.execute(f"select {APP}, lower(trim(text)), day from rec where kind in {TYPED} and length(text) between 3 and 80 and text not like 'http%' and text not like '%@%'"): asked[t].add((a, d))
    same = sorted(([t, sorted({a for a, _ in v}), min(d for _, d in v), max(d for _, d in v), len({d for _, d in v})] for t, v in asked.items() if len({a for a, _ in v}) >= 2 and set(t.split()) - COMMON and (" " in t or len({a for a, _ in v} - {"chatgpt", "claude"}) >= 2)), key=lambda r: (-len(r[1]), -r[4]))[:12]
    if len(live) < 2: return {"jobs": None, "everywhere": same}
    start = max(live.values()); size, cell, topic = Counter(), Counter(), Counter()
    for a, t, n in db.execute(f"select {APP}, topic, count(distinct day || lower(text)) from topic join rec on rec.id=rec where kind in {TYPED} and day>=? group by 1,2", (start,)):
        if a in live: cell[a, t] = n; size[a] += n; topic[t] += n
    total = sum(size.values()); out = []
    if not total: return {"jobs": None, "everywhere": same}
    for a in sorted(size, key=lambda a: -size[a]):
        good = []
        for t in topic:
            want = size[a] * topic[t] / total; z = (cell[a, t] - want) / ((want * (1 - size[a] / total) * (1 - topic[t] / total)) ** .5 or 1)
            if cell[a, t] >= 5 and z > 3: good.append([t, cell[a, t], round(cell[a, t] / want, 1)])
        if size[a] >= 20: out.append({"app": a, "n": size[a], "topics": sorted(good, key=lambda g: -g[1] * (g[2] - 1))[:4]})
    return {"jobs": {"from": start, "to": end, "apps": out} if sum(bool(o["topics"]) for o in out) >= 2 else None, "everywhere": same}


def words(t): return {w for w in re.findall(r"[^\W_]{3,}", t.lower())} - STOP


def twice(db):
    """A search on Google, and then the same question to an AI."""
    data = rows(db, "select ts, kind='search', source, substr(text,1,400), day, year, who from rec where text<>'' and ((kind='search' and source='google') or (kind='ai_prompt' and source<>'google')) order by ts, id"); near, hits, after = [], [], 0
    for r in data:
        w = words(r[3]); near = [n for n in near if r[0] - n[0][0] <= SOON]
        best = max(((len(w & m) / len(m if n[1] else w), n) for n, m in near if n[1] != r[1] and len(w & m) >= 2 and len(w & m) >= .6 * len(m if n[1] else w)), key=lambda x: (x[0], x[1][0]), default=None)
        if best and r[1]: after += 1
        elif best: hits.append((best[1], r)); near = [n for n in near if n[0] is not best[1]]
        near.append((r, w))
    if not hits: return {"n": 0}
    prompts = Counter(r[5] for r in data if not r[1]); by = Counter(r[5] for _, r in hits); shown, used = [], set()
    for s, p in sorted(hits, key=lambda h: (len(h[1][3]) > 160, -h[1][0])):   # the short, recent ones read best
        if p[4] in used or len(p[3]) > 160 or "@" in s[3] + p[3]: continue   # no addresses on the page
        used.add(p[4]); shown.append({"day": p[4], "asked": s[3], "wait": p[0] - s[0], "source": p[2], "prompt": p[3]})
        if len(shown) == 8: break
    return {"n": len(hits), "back": after, "wait": st.median(p[0] - s[0] for s, p in hits), "years": [[y, by[y], round(by[y] / prompts[y], 4)] for y in sorted(prompts) if prompts[y] >= 100], "shown": shown}


def taste(db, a):
    """What friends send, against what ends up liked. Posts are matched by the code in their link."""
    liked, about = {}, {}
    for t, u, who, text in db.execute("select ts, url, who, substr(text,1,140) from rec where source='instagram' and kind='post_like' order by ts"):
        if m := POST.search(u): liked.setdefault(m[1], t); about[m[1]] = (who, text)
    got, sent, first = defaultdict(set), defaultdict(set), {}
    for who, t, kind, u, day in db.execute("select who, ts, kind, url, day from rec where kind in ('dm_sent','dm_received') and url like '%instagram.com/%' order by ts"):
        if m := POST.search(u): (got if kind == "dm_received" else sent)[who].add(m[1]); first.setdefault((kind, m[1]), (t, who, day))
    every = set().union(*got.values()) if got else set(); both = every & set(liked); mine = set().union(*sent.values()) if sent else set()
    shown = {m[1]: d for u, d in db.execute("select url, day from rec where kind='reel_shown'") if (m := POST.search(u))}; feed = None
    if shown:
        lo, hi = min(shown.values()), max(shown.values()); month = {k for k in every if lo <= first["dm_received", k][2] <= hi}
        feed = {"from": lo, "to": hi, "shown": len(shown), "shown_liked": len(set(shown) & set(liked)), "sent": len(month), "sent_liked": len(month & set(liked))}
    recent = sorted((first["dm_received", k] + (k,) for k in both if first["dm_received", k][0] <= liked[k]), reverse=True)[:6]
    chat = dict(rows(db, "select who, count(*) from rec where kind in ('dm_sent','dm_received') group by 1")); stories = [[w, n, chat[w]] for w, n in rows(db, f"select who, count(*) from rec where kind='story_like' and who not in {NOBODY} group by 1 order by 2 desc") if w in chat]
    return {"n": len(every), "liked": len(both), "after": sum(liked[k] >= first["dm_received", k][0] for k in both), "chats": sorted(([w, len(v & set(liked)), len(v)] for w, v in got.items() if len(v) >= 50 and w not in NOBODY), key=lambda x: -x[1] / x[2]),
            "sent": len(mine), "sent_liked": len(mine & set(liked)), "several": sum(n > 1 for n in Counter(k for v in sent.values() for k in v).values()), "feed": feed, "stories": stories[:12],
            "crossed": crossed(db), "recent": [{"who": w, "day": d, "url": f"https://www.instagram.com/p/{k}/", "by": about[k][0], "text": about[k][1]} for _, w, d, k in recent], "tiktok": passed_on(db)}


SAME = re.compile(r"(?:youtu\.be/|youtube\.com/(?:watch\?(?:[^\s]*&)?v=|shorts/|live/))([\w-]{11})|tiktok\w*\.com/(?:@[^/\s]*/video|share/video|v)/(\d{15,})|instagram\.com/(?:[\w.]+/)?(?:p|reels?|tv)/([\w-]{8,14})|facebook\.com/(?:watch/?\?v=|reel/|[^/\s]+/videos/)(\d{8,})")


def crossed(db):
    """The same video or post in more than one service, found by the code in its link: who brought it, and whether it was opened afterwards."""
    at = defaultdict(list)
    for t, d, s, k, w, u, x in db.execute("select ts, day, source, kind, who, url, case when kind in ('watch','post_like','video_like','reel_shown') then '' else substr(text,1,600) end from rec where (url like '%youtu%' or url like '%tiktok%' or url like '%instagram.com%' or url like '%facebook.com%' or text like '%http%') order by ts"):
        for m in SAME.finditer(u + " " + x): at[next(g for g in m.groups() if g)].append((t, d, s, k, w, u))
    many = {c: v for c, v in at.items() if len({x[2] for x in v}) > 1}; ways, people, rows_ = Counter(), Counter(), []
    if not many: return None
    title = {}
    for u, x in db.execute("select url, text from rec where kind in ('watch','video_like','post_like') and text<>'' and text not like 'http%'"):
        if (m := SAME.search(u)) and (c := next(g for g in m.groups() if g)) in many: title.setdefault(c, x[:120])
    for c, v in many.items():
        seen = next((x for x in v if x[3] in ("watch", "video_like", "post_like")), None); came = next((x for x in v if x[3] == "dm_received"), None); gave = next((x for x in v if x[3] == "dm_sent"), None)
        if came and seen: ways["came first" if came[0] <= seen[0] else "seen first"] += 1; people[came[4]] += came[0] <= seen[0]
        if gave and seen and gave[0] >= seen[0]: ways["passed on"] += 1
        rows_.append({"title": title.get(c), "url": next((x[5] for x in v if x[5].startswith("http")), None), "steps": [[x[1], x[2], x[3], x[4]] for x in {(y[2], y[3]): y for y in reversed(v)}.values()][::-1][:4], "n": len({x[2] for x in v})})
    rows_ = [r for r in rows_ if r["title"]]
    return {"n": len(many), "came": ways["came first"], "seen": ways["seen first"], "passed": ways["passed on"], "people": [[w, n] for w, n in people.most_common(5) if n > 1 and w not in NOBODY], "rows": sorted(rows_, key=lambda r: (-r["n"], -len(r["steps"]), r["steps"][0][0]))[:6]}


def passed_on(db):
    """TikToks sent on after watching, and how many of the received ones were opened."""
    seen = defaultdict(list)
    for t, u in db.execute("select ts, url from rec where kind='tiktok_watch' order by ts"):
        if m := VIDEO.search(u): seen[m[1]].append(t)
    if not seen: return None
    start = min(v[0] for v in seen.values()); waits, people = [], defaultdict(lambda: [0, 0])
    for who, t, kind, u in db.execute("select who, ts, kind, url from rec where source='tiktok' and kind in ('dm_sent','dm_received') and ts>=? and url<>''", (start,)):
        m = VIDEO.search(u)
        if not m: continue
        if kind == "dm_sent": waits += [t - max(x for x in seen[m[1]] if x <= t)] if m[1] in seen and seen[m[1]][0] <= t else []
        else: people[who][0] += m[1] in seen; people[who][1] += 1
    n = sum(v[1] for v in people.values())
    return {"sent": len(waits), "wait": st.median(waits) if waits else None, "got": n, "opened": sum(v[0] for v in people.values()), "people": sorted(([w, *v] for w, v in people.items() if v[1] >= 10), key=lambda x: -x[2])}
