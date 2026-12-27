"""Signs of being awake, from every service, and fair ways to compare one year with another.
Services start and stop, so a year is only ever compared with the next one through the services that cover both."""
import math, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import NormalDist
from .common import AWAKE, HAND, local, offset

# Left out: installs and purchases, which also happen on their own, and likes on X, which carry the date of the post.
SIGNS = tuple(k for k in AWAKE if k not in ("install", "purchase")) + ("map_view", "other_search", "page_like", "group_visit", "group_join", "group_leave", "profile_visit", "market_view", "friend_request", "friend_declined", "unfriend", "poke_sent", "unsent", "song_skipped")
TUBE = ("watch", "video_like", "video_dislike", "comment", "live_chat", "comment_like", "subscribe", "playlist_add", "vote")
EPOCH = date(1970, 1, 1)


def app(source, kind): return "youtube" if source == "google" and kind in TUBE else source


def called(s): return {"youtube": "YouTube", "tiktok": "TikTok", "chatgpt": "ChatGPT", "google": "Google", "health": "Apple Health"}.get(s, s[:1].upper() + s[1:])


def iso(d): return str(EPOCH + timedelta(d))


def minutes(db, more="1=1"):
    """[(minute on this computer's clock, source, kind)], every busy minute once per kind, in order."""
    return sorted((m + offset(m // 15) // 60, s, k) for m, s, k in db.execute(f"select ts/60, source, kind from rec where kind in {SIGNS} and {HAND} and {more} group by 1,2,3"))


def by_year(marks):
    out = defaultdict(list)
    for x in marks: out[(EPOCH + timedelta(x[0] // 1440)).year].append(x)
    return out


def spread(v): return 1.2533 * st.stdev(v) / math.sqrt(len(v)) if len(v) > 1 else 9e9   # standard error of a middle value


def covers(marks):
    """{year: the (source, kind) pairs there in at least four of every five months that hold anything}."""
    seen, full = defaultdict(set), {}
    for m, s, k in marks: seen[s, k].add(m // 1440)
    months = {p: {iso(d)[:7] for d in v} for p, v in seen.items()}; every = Counter(m[:4] for m in set().union(*months.values())) if months else {}
    for p, v in months.items():
        for y, n in Counter(m[:4] for m in v).items():
            if n >= .8 * every[y]: full.setdefault(int(y), set()).add(p)
    return full


def step(a, b):
    """How much a value moved between two sets of (how busy the day was, value), comparing only days that were about as busy. Gives (shift, error) or None."""
    x, y = defaultdict(list), defaultdict(list)
    for side, data in ((x, a), (y, b)):
        for n, v in data: side[int(math.log2(max(n, 1)))].append(v)
    both = [(x[k], y[k]) for k in x.keys() & y.keys() if min(len(x[k]), len(y[k])) >= 8]; weight = [min(len(p), len(q)) for p, q in both]
    if sum(weight) < 40: return None
    error = math.sqrt(sum(w * w * 2 * (st.variance(p) / len(p) + st.variance(q) / len(q)) for w, (p, q) in zip(weight, both))) / sum(weight)   # doubled: one night is like the next, so they count for less
    return sum(w * (st.fmean(q) - st.fmean(p)) for w, (p, q) in zip(weight, both)) / sum(weight), error


def chain(years, measure):
    """Joins the fair steps from year to year. measure(marks) gives [(how busy, value)]. The latest year is 0, and the chain stops where two years share no service."""
    full = covers([x for v in years.values() for x in v]); out, at, var = [], 0, 0
    for y in sorted(years, reverse=True):
        if not out: out.append({"year": y, "shift": 0, "error": 0}); continue
        later = out[-1]["year"]; same = full.get(y, set()) & full.get(later, set()); keep = lambda v: [x for x in v if x[1:3] in same]
        got = step(measure(keep(years[y])), measure(keep(years[later]))) if later == y + 1 and same else None
        if not got: break
        at -= got[0]; var += got[1] ** 2; out.append({"year": y, "shift": round(at, 3), "error": round(math.sqrt(var), 3)})
    return out[::-1] if len(out) > 1 else []


def moved(line, least):
    """The year that differs most surely from the latest one, when it is clearly more than chance and at least `least`."""
    sure = [r for r in line[:-1] if abs(r["shift"]) >= least and abs(r["shift"]) > 3 * r["error"]]
    return max(sure, key=lambda r: abs(r["shift"]), default=None)


def apart_days(groups):
    """Splits weekdays in two where one side is clearly later. groups is {weekday: values}. Gives (the late days, hours between them) or None."""
    if len(groups) < 7 or min(map(len, groups.values())) < 12: return None
    mid = {d: st.median(v) for d, v in groups.items()}; order = sorted(mid, key=lambda d: -mid[d]); best = None
    for k in (1, 2, 3):
        late, rest = [x for d in order[:k] for x in groups[d]], [x for d in order[k:] for x in groups[d]]; jump = mid[order[k - 1]] - mid[order[k]]; z = (st.median(late) - st.median(rest)) / math.hypot(spread(late), spread(rest))
        if z > 3.5 and (not best or jump > best[0]): best = (jump, order[:k], st.median(late) - st.median(rest))
    return (sorted(best[1]), best[2]) if best else None


def sure(scores, doubt=.05):
    """Which of many z scores hold up together (Benjamini-Hochberg). Gives the positions."""
    p = sorted((2 * (1 - NormalDist().cdf(abs(z))), i) for i, z in enumerate(scores)); last = max((k for k, (x, _) in enumerate(p, 1) if x <= doubt * k / len(p)), default=0)
    return {i for _, i in p[:last]}


def long(h):
    m = round(abs(h) * 60); return f"{m} minutes" if m < 60 else f"{m // 60} h" + (f" {m % 60:02}" if m % 60 else "")
