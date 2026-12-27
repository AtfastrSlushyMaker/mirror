"""Findings: the strongest claims from many pages, the numbers behind each one, and how far to trust it.
Order: how big the difference is (0 to 1) times how sure it is, with at most two claims per area. Nothing here is on a fixed list of things to say."""
import statistics as st
from .common import rows
from .habits import links, rhythm
from .interests import drift

SURE = {"High": 1, "Medium": .7, "Low": .4}


# Every claim is (area, claim, why, trust, page to open, size, chart).
def nights(db):
    r = [y for y in rhythm(db, {})["years"] if y["nights"] >= 60]
    if len(r) < 2: return
    now, late, early = r[-1], max(r, key=lambda y: y["hour"]), min(r, key=lambda y: y["hour"])
    yield "Nights", f"In {now['year']}, the last thing you typed was usually around {now['typical']}", f"Earliest year: {early['typical']} in {early['year']}. Latest: {late['typical']} in {late['year']}. {now['after3']:.0%} of nights in {now['year']} went past 03:00.", "High. It counts things you typed, not autoplay.", "rhythm", min(1, (late["hour"] - early["hour"]) / 4), {"type": "line", "labels": [y["year"] for y in r], "values": [y["hour"] for y in r], "unit": "clock"}


def youtube(db):
    w = rows(db, "select year, count(*), count(distinct day) from rec where kind='watch' group by 1 order by 2 desc")
    if len(w) > 1 and w[0][1] >= 100: yield "Attention", f"{w[0][0]} was your heaviest year of videos", f"{w[0][1]:,} videos, about {w[0][1] / w[0][2]:.0f} per active day. {max(w)[0]} has {max(w)[1]:,}.", "High for the count. A video counts even if you skipped it after a second.", "channels", min(1, (w[0][1] / st.median(x[1] for x in w) - 1) / 4), {"type": "columns", "labels": [x[0] for x in sorted(w)], "values": [x[1] for x in sorted(w)]}
    c = sorted((n for _, n in rows(db, "select who, count(*) from rec where kind='watch' and who<>'' group by 1")), reverse=True)
    if sum(c) >= 100: yield "Attention", f"Your videos are spread over {len(c):,} channels", f"You watched {c.count(1) / len(c):.0%} of them once. The top 10 make up {sum(c[:10]) / sum(c):.1%} of views.", "High", "channels", c.count(1) / len(c) * .8, {"type": "split", "parts": [["Watched once", c.count(1)], ["2 to 9 times", sum(1 < n < 10 for n in c)], ["10 or more", sum(n > 9 for n in c)]]}


def interests(db):
    d = drift(db, {})
    for t in d["told"][:2]:
        names = [r for r in d["rows"] if r["topic"] in t[0]]; yield "Interests", *t, "Medium. Services that begin or end are corrected for, but not perfectly.", "interests", t.size, {"type": "lines", "labels": d["years"], "series": [[r["topic"], r["years"]] for r in names]} if names and len(d["years"]) > 1 else None


def contacts(db):
    p = rows(db, "select who, sum(kind='dm_sent'), count(*) from rec where kind in ('dm_sent','dm_received') and who<>'' group by 1 order by 2 desc"); sent = sum(x[1] for x in p); top = sum(x[1] for x in p[:5]) / max(1, sent)
    if len(p) > 5 and sent >= 50: yield "People", f"{top:.0%} of your messages went to five chats", f"There are {len(p):,} chats in here. You wrote most in {p[0][0]}.", "High for the chats in the exports. Chats from services you haven't connected are missing.", "people", top * .8, {"type": "bars", "rows": [[x[0], x[1]] for x in p[:5]]}


def curiosity(db):
    starts = " or ".join(f"lower(text) glob '{x} *'" for x in "how why what who when where which is are can does do comment pourquoi quoi qui quand quel quelle combien como por que donde cuando quien wie warum was wer wann wo onde quem quando kif 3lech chnowa win".split()) + " or text like '%?' or text like '%؟'"
    n, q, u = rows(db, f"select count(*), sum({starts}), count(distinct lower(text)) from rec where kind='search'")[0]
    if n >= 50: yield "Curiosity", f"{u:,} different searches out of {n:,}", f"{q / n:.0%} are worded as a question.", "Medium. It knows question words in six languages.", "asking", max(.1, abs(u / n - .5)), {"type": "split", "parts": [["Questions", q], ["Everything else", n - q]]}


def tools(db):
    count = lambda kinds: dict(rows(db, f"select year, count(*) from rec where kind in ({kinds}) group by 1")); ai, se = count("'ai_prompt','ai_search'"), count("'search'")
    if ai and se:   # without one of them there is nothing to hold it against
        y = max(ai); years = sorted(se.keys() | ai.keys()); a, b = (ai.get(k, 0) / max(1, ai.get(k, 0) + se.get(k, 0)) for k in (y, y - 1))
        yield "Tools", f"{ai[y]:,} AI prompts next to {se.get(y, 0):,} searches in {y}", f"In {y - 1} it was {ai.get(y - 1, 0):,} next to {se.get(y - 1, 0):,}." if y - 1 in years else "", "Medium. Lower if you also use an assistant that isn't connected.", "asking", min(1, .2 + abs(a - b) * 2), {"type": "lines", "labels": years, "series": [["Searches", [se.get(k, 0) for k in years]], ["AI prompts", [ai.get(k, 0) for k in years]]]}


def patterns(db):
    for x in links(db, {})["pairs"]:
        if abs(x["r"]) > 2 * x["noise"] and not {x["a"], x["b"]} <= {"Messages sent", "Messages received", "Reactions", "Calls"}:   # two sides of the same chats
            size = "weak" if abs(x["r"]) < .3 else "moderate" if abs(x["r"]) < .5 else "strong"
            yield "Patterns", f"{x['a']} and {x['b'] if x['b'][:2] in ('AI', 'In') else x['b'].lower()} {'rise together' if x['r'] > 0 else 'trade places'}", f"Correlation {x['r']:+.2f} over {x['days']:,} days, with long trends removed. Chance alone would mostly stay within ±{x['noise']}.", f"High that the link exists. It is {size}, and it does not show a cause.", "patterns", abs(x["r"]), None
            return


def told(area, page, function, trust):
    """The two strongest findings of another page, in its own words."""
    def claims(db):
        for t in function(db, {}).get("told", [])[:2]: yield area, *t, trust, page, t.size, None
    return claims


def others():
    from .fun import algorithm
    from .signals import companies, curious
    from .music import spotify
    from .watched import channels, games, songs
    return [told("Rabbit holes", "curious", curious, "Medium. Subjects are groups of words that turn up together, found by counting."), told("Games", "games", games, "High for what the store kept."), told("Channels", "channels", channels, "High for the count. Autoplay counts too."),
            told("Songs", "songs", songs, "Medium. Songs you played in an app that isn't connected are missing."), told("Music", "spotify", spotify, "High. It is Spotify's own list of what played."), told("Companies", "companies", companies, "Medium. It can only compare words, so a label with no match may still fit you."), told("The algorithm", "algorithm", algorithm, "Medium. Only the views and likes the services kept.")]


def profile(db, a):
    parts = [nights, youtube, interests, contacts, curiosity, tools, patterns, *others()] ; out, used = [], {}
    found = [dict(zip(("area", "claim", "why", "trust", "page", "size", "chart"), x)) for f in parts for x in f(db)]
    for f in sorted(found, key=lambda f: -f["size"] * SURE.get(f["trust"].split()[0].strip("."), .4)):
        used[f["area"]] = used.get(f["area"], 0) + 1
        if used[f["area"]] <= 2: out.append(f)
    return {"findings": out, "looked": len(found), "areas": len(used)}
