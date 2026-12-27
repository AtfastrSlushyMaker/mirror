"""One chapter per year: interests that came and went, late nights, and real searches from that year. Topics are corrected for services that start or end."""
import statistics as st
from collections import Counter, defaultdict
from .common import clock, rows
from .habits import nights
from .interests import counted, eras, fair

INTO = "kind in ('search','watch','ai_prompt','ai_search','post_like','comment','game','store_search')"


def evolution(db, a):
    share, total = defaultdict(Counter), dict(rows(db, f"select year, count(*) from rec where {INTO} group by 1")); cells, topics, _ = counted(db)
    for t, v in fair(cells, topics).items():
        for y, n in v.items(): share[y][t] = n
    late, words = defaultdict(list), {e["year"]: e["words"] for e in eras(db, a)["eras"]}
    for d, h in nights(db).items(): late[d.year].append(h)
    out, years = [], sorted(y for y, n in total.items() if n >= 200)
    for y in years:
        prev = share.get(y - 1); moved = sorted((share[y][t] - prev[t], t) for t in set(share[y]) | set(prev)) if prev and y - 1 in years else []
        top = lambda kind, col, n: rows(db, f"select {col}, count(*) from rec where year=? and kind=? and {col}<>'' group by lower({col}) order by 2 desc, min(ts) limit {n}", y, kind)
        first = rows(db, "select text, day from rec where year=? and kind='search' order by ts limit 1", y)
        busiest = rows(db, "select day, count(*) from rec where year=? and kind not in ('device_access','auto_search','video_ad','dm_received','song_skipped') group by 1 order by 2 desc limit 1", y)
        out.append({"year": y, "topics": [[t, round(n, 1)] for t, n in share[y].most_common(6)], "up": [t for x, t in moved[::-1][:3] if x > 2], "down": [t for x, t in moved[:3] if x < -2],
                    "night": clock(st.median(late[y])) if len(late[y]) >= 60 else None, "words": words.get(y, []), "searches": top("search", "text", 8), "channels": top("watch", "who", 5), "games": top("game", "who", 4),
                    "first": first[0] if first else None, "busiest": busiest[0] if busiest else None,
                    "counts": dict(rows(db, "select kind, count(*) from rec where year=? and kind in ('search','watch','comment','dm_sent','ai_prompt','post_like') group by 1", y))})
    topics = sorted({t for y in years for t in share[y]}, key=lambda t: -max(share[y][t] for y in years))
    return {"years": years, "chapters": out, "topics": [{"topic": t, "years": [round(share[y][t], 1) for y in years]} for t in topics]}
