"""What shapes the app around the person whose data it is: which pages have something to say, the order of the menu, the colors, and the line at the top of Home."""
from collections import Counter, defaultdict
from datetime import date
import geo
from .common import BEEN, rows

# When a page has something to show. The same tests the pages in web/ make before they say what is missing.
some = lambda *keys: lambda d: any(d.get(k) for k in keys)
FULL = {"life": some("years"), "wrapped": some("years"), "chapters": some("chapters"), "evolution": some("years"), "photos": some("total"), "places": some("home"), "travel": some("home", "trips", "talk"), "relations": some("people"), "groups": some("n"),
        "graph": some("links"), "people": some("rows"), "taste": some("n", "tiktok"), "passed": lambda d: d.get("n") or (d.get("twice") or {}).get("n"), "profile": some("findings"), "drift": some("rows", "arcs"), "asking": some("topics", "jobs"),
        "curious": some("firsts", "holes", "back", "again", "held", "dives"), "links": some("pairs", "spikes"), "rhythm": some("heat"), "sleep": some("years"), "kinds": some("kinds"), "reflexes": some("n"), "meanwhile": some("n"), "attention": some("told"), "scrolling": some("parts"),
        "body": some("metrics", "weight"), "fitness": some("n"), "algorithm": some("shown", "creators", "channels"), "channels": some("n"), "games": some("n", "looked"), "songs": some("n", "mix"), "companies": lambda d: any(d.get(k) for k in ("judged", "years", "companies", "advertisers"))}
NAME = {"drift": "interests", "links": "patterns"}   # pages whose data has another name than the page
DO = {"talking": ("dm_sent", "chat_sent", "server_message", "call", "voice_chat"), "watching": ("watch", "tiktok_watch", "live_watch"), "playing": ("game",), "searching": ("search", "video_search", "image_search", "map_search", "store_search", "visit"), "asking an AI": ("ai_prompt", "ai_search"),
      "liking posts": ("post_like", "story_like", "video_like", "x_like", "comment"), "listening to music": ("listen",)}
SECTION = {"talking": "People", "watching": "Watched", "playing": "Watched", "searching": "Mind", "asking an AI": "Mind", "liking posts": "Watched", "listening to music": "Watched"}


def busy(db):
    """{what they do: hours of their life with it in them}, the same per service, and the hours of the day. An hour counts once, so a hundred short messages don't outweigh a film."""
    kind = {k: d for d, ks in DO.items() for k in ks}; did, by, clock, week = defaultdict(set), defaultdict(set), defaultdict(set), defaultdict(set)
    for s, k, d, h, wd in db.execute(f"select distinct source, kind, day, hour, wd from rec where kind in ({','.join('?' * len(kind))})", list(kind)): did[kind[k]].add((d, h)); by[SECTION[kind[k]], s].add((d, h)); clock[h].add(d); week[wd].add((d, h))
    return Counter({k: len(v) for k, v in did.items()}), Counter({k: len(v) for k, v in by.items()}), {h: len(v) for h, v in clock.items()}, {w: len(v) for w, v in week.items()}


def title(db, start):
    """One plain line that says whose data this is, without names of people, because someone else may be looking."""
    did, _, clock, week = busy(db)
    if not did: return None
    a, b = start, rows(db, "select max(day) from rec")[0][0]; span = (date.fromisoformat(b) - date.fromisoformat(a)).days + 1
    long = f"{round(span / 182.625) / 2:g} years" if span >= 640 else f"{round(span / 30.4)} months" if span >= 75 else f"{span} day{'s' * (span != 1)}"
    (x, n), *more = did.most_common(2); what = f"{x} and {more[0][0]}" if more and more[0][1] >= .55 * n else x; every = sum(clock.values()); share = lambda hs: sum(clock.get(h, 0) for h in hs) / every; out = []
    out.append((share((22, 23, 0, 1, 2, 3, 4)) / .3, "mostly after dark" if share((22, 23, 0, 1, 2, 3, 4)) > .5 else "often late at night"))   # against an even spread over the hours, so 1 is nothing special
    out.append((share((5, 6, 7, 8)) / (4 / 24), "starting early")); out.append((sum(week.get(w, 0) for w in (5, 6)) / sum(week.values()) / (2 / 7), "mostly at weekends")); out.append((sum(week.get(w, 0) for w in range(5)) / sum(week.values()) / (5 / 7), "mostly on weekdays"))
    if did["playing"] >= .2 * n:
        g = rows(db, "select who, count(distinct day) from rec where kind='game' and who<>'' group by 1 order by 2 desc limit 2"); all_ = rows(db, "select count(distinct day) from rec where kind='game'")[0][0]
        if g and g[0][1] >= .3 * all_: out.append((1.3 + g[0][1] / all_, f"with a lot of {g[0][0]}"))
    seen = defaultdict(set)
    for d, y, x_ in db.execute(f"select distinct day, round(lat,1), round(lng,1) from place join rec on rec.id=rec where how in {BEEN} and how<>'guess'"):
        if c := geo.country(y, x_): seen[c].add(d)
    lands = sum(len(v) >= 2 for v in seen.values())
    if lands >= 2: out.append((1 + .25 * lands, f"in {lands} countries"))
    best = max(out); return f"{long} of {what}" + (f", {best[1]}" if best[0] >= 1.25 else "")


def frame(db, read):
    """read(page) gives the answer of another page, which is kept, so nothing is worked out twice."""
    if not rows(db, "select 1 from (select 1 from rec limit 1) union all select 1 from (select 1 from metric limit 1)"): return {"pages": None}
    pages = [NAME.get(p, p) for p, full in FULL.items() if full(read(p))]; did, by, _, _ = busy(db); n = Counter(); [n.update({s: k}) for (_, s), k in by.items()]
    has = [s for s, in rows(db, "select source from (select source, count(*) n from rec group by 1 union all select 'health', 0 from metric where source='health') group by 1 order by max(n) desc")]; size = Counter(); [size.update({SECTION[k]: v}) for k, v in did.items()]
    main = lambda sec: next((s for (x, s), _ in by.most_common() if x == sec), None); top = [s for s, _ in n.most_common()] or has
    return {"pages": pages, "services": sorted(has, key=lambda s: -n[s]), "order": sorted(("People", "Mind", "Watched"), key=lambda s: -size[s]),
            "tint": {k: v for k, v in {"Home": top[0], "Life": top[0], "Habits": top[min(1, len(top) - 1)], "Services": top[0], **{s: main(s) for s in ("People", "Mind", "Watched")}}.items() if v}}
