"""The few shapes the owner's days take. Days are grouped by what they had more of than the weeks around them and by when it happened, so a service that starts or stops doesn't make a new kind of day."""
import math, random, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from .common import DONE, rows
from .watched import ranked

# What each group of kinds is about. A new kind of record that isn't here still counts for the hours and the size of a day.
SORTS = {"messages": ("dm_sent", "chat_sent", "server_message", "call", "voice_chat", "reaction", "instant", "story_answer"), "videos": ("watch", "tiktok_watch", "live_watch", "series_watch"), "searches": ("search", "image_search", "image_view", "visit", "lens", "store_search", "video_search", "ai_search", "map_search", "directions"),
         "AI": ("ai_prompt", "assistant"), "likes": ("post_like", "video_like", "story_like", "comment_like", "video_dislike", "vote", "post_saved"), "games": ("game",), "music": ("listen",)}
PARTS = ("after midnight", "in the morning", "in the afternoon", "in the evening")   # 00 to 06, 06 to 12, and so on; a day here runs from 06:00 to 06:00
SEED, SAMPLE = 7, 700
CLOCK = .6   # the four parts of a day always add up to one, so together they count like the others


def days(db):
    """{day: (24 hourly counts, count per sort)}. The hours after midnight belong to the evening before."""
    sort = {k: s for s, ks in SORTS.items() for k in ks}; out = {}
    for d, h, k, n in db.execute(f"select case when hour<6 then date(day,'-1 day') else day end, hour, kind, count(*) from rec where kind in {DONE + ('tiktok_watch',)} group by 1,2,3"):
        x = out.setdefault(d, ([0] * 24, Counter())); x[0][h] += n; x[1][sort.get(k, "other")] += n
    return out


def table(data):
    """One row of numbers per day: how each sort and the whole day compare with the four weeks around them, and the share of each part of the day."""
    lo, hi = date.fromisoformat(min(data)), date.fromisoformat(max(data)); every = [(lo + timedelta(i)).isoformat() for i in range((hi - lo).days + 1)]; cols = {}
    for s in [*SORTS, "all"]:
        v = [math.log1p((sum(data[d][0]) if s == "all" else data[d][1][s]) if d in data else 0) for d in every]; a, b = [0], [0]
        for x in v: a.append(a[-1] + x); b.append(b[-1] + x * x)
        z = {}
        for i, d in enumerate(every):
            if d not in data: continue
            p, q = max(0, i - 14), min(len(v), i + 15); n = q - p; m = (a[q] - a[p]) / n; sd = math.sqrt(max(0, (b[q] - b[p]) / n - m * m)); z[d] = max(-2.5, min(2.5, (v[i] - m) / sd)) if sd > .2 else 0   # nothing there in those weeks: neither more nor less
        cols[s] = z
    part = {d: [sum(h[i:i + 6]) / sum(h) for i in (0, 6, 12, 18)] for d, (h, _) in data.items()}; spread = [st.pstdev(p[i] for p in part.values()) or 1 for i in range(4)]; mean = [st.mean(p[i] for p in part.values()) for i in range(4)]
    names = [*SORTS, "all", *PARTS]; used = [s for s in SORTS if any(cols[s].values())]
    return names, {d: tuple([cols[s][d] * (1 if s in used else 0) for s in SORTS] + [cols["all"][d]] + [(part[d][i] - mean[i]) / spread[i] * CLOCK for i in range(4)]) for d in data}


def middle(rows): n = len(rows); return tuple(sum(c) / n for c in zip(*rows))


def cluster(points, k, rnd, turns=25):
    """k-means with well spread first guesses. The same data always gives the same groups."""
    best = None
    for _ in range(3):
        c = [rnd.choice(points)]
        while len(c) < k: far = [min(math.dist(p, q) for q in c) ** 2 for p in points]; c.append(rnd.choices(points, far)[0] if sum(far) else rnd.choice(points))
        for _ in range(turns):
            own = [[] for _ in c]
            for p in points: own[min(range(k), key=lambda i: math.dist(p, c[i]))].append(p)
            new = [middle(o) if o else c[i] for i, o in enumerate(own)]
            if new == c: break
            c = new
        cost = sum(min(math.dist(p, q) for q in c) ** 2 for p in points)
        if best is None or cost < best[0]: best = (cost, c)
    return best[1]


def fit(points, c):
    """How clearly the points belong to their own group instead of the next one, from -1 to 1 (the silhouette, measured to the middle of each group)."""
    out = 0
    for p in points: a, b = sorted(math.dist(p, q) for q in c)[:2]; out += (b - a) / b if b else 0
    return out / len(points)


def groups(points):
    """The number of groups comes from the data: the one that stands out most from the same numbers shuffled, where no groups exist."""
    rnd = random.Random(SEED); some = rnd.sample(points, SAMPLE) if len(points) > SAMPLE else points; cols = [list(c) for c in zip(*some)]; fake = []
    for _ in range(2):
        for c in cols: rnd.shuffle(c)
        fake.append(list(zip(*cols)))
    best = (0, None)
    for k in range(3, 8):
        if len(some) < 12 * k: break
        c = cluster(some, k, rnd); size = Counter(min(range(k), key=lambda i: math.dist(p, c[i])) for p in some)
        if min(size.values()) < .04 * len(some) or len(size) < k: continue
        gain = fit(some, c) - st.mean(fit(f, cluster(f, k, rnd)) for f in fake)
        if gain > best[0] + .002: best = (gain, c)
    return best[1]


def kinds(db, a):
    from .joined import listed, sure
    data = {d: v for d, v in days(db).items() if sum(v[0]) >= 5}
    if len(data) < 60: return {"n": len(data), "kinds": []}
    names, table_ = table(data); order = sorted(data); c = groups([table_[d] for d in order])
    if not c: return {"n": len(data), "kinds": []}
    k = len(c)
    for _ in range(8):   # the groups were found on a sample; now every day takes part
        own = defaultdict(list)
        for d in order: own[min(range(k), key=lambda i: math.dist(table_[d], c[i]))].append(d)
        c = [middle([table_[d] for d in own[i]]) if own[i] else c[i] for i in range(k)]
    of = {d: min(range(k), key=lambda i: math.dist(table_[d], c[i])) for d in order}; size = Counter(of.values()); rank = [i for i, _ in size.most_common()]; to = {i: j for j, i in enumerate(rank)}; of = {d: to[i] for d, i in of.items()}; c = [c[i] for i in rank]; k = len(c)
    said = naming(names, c); out = []; wd = {d: (date.fromisoformat(d)).weekday() for d in order}; alld, allm = Counter(wd.values()), Counter(d[5:7] for d in order); tests = []
    for i in range(k):
        mine = [d for d in order if of[d] == i]; n = len(mine); far = {d: math.dist(table_[d], c[i]) for d in mine}; w = Counter(wd[d] for d in mine); share = n / len(order); hours = [sum(data[d][0][h] / sum(data[d][0]) for d in mine) / n for h in range(24)]
        for x in range(7):
            e = alld[x] * share
            if e >= 5: tests.append(((w[x] - e) / math.sqrt(e * (1 - share)), i, x, w[x] / alld[x], share))
        out.append({"name": said[i][0], "more": said[i][1], "less": said[i][2], "n": n, "share": round(share, 4), "week": [round(w[x] / alld[x], 3) if alld[x] else 0 for x in range(7)], "hours": [round(h, 4) for h in hours], "things": round(st.median(sum(data[d][0]) for d in mine)), "typical": min(far, key=far.get), "strange": max(far, key=far.get), "run": run(mine)})
    after = Counter((of[x], of[y]) for x, y in zip(order, order[1:]) if y == (date.fromisoformat(x) + timedelta(1)).isoformat()); lead = Counter(); [lead.update({x: n}) for (x, _), n in after.items()]; follow = Counter(); [follow.update({y: n}) for (_, y), n in after.items()]; m = sum(after.values()) or 1
    steps = [((n - lead[x] * follow[y] / m) / math.sqrt(lead[x] * follow[y] / m * (1 - follow[y] / m) or 1), x, y, n / lead[x], follow[y] / m) for (x, y), n in after.items() if lead[x] * follow[y] / m >= 5]; real = [s for s in sure(steps) if s[3] > 1.15 * s[4]]
    years = sorted({d[:4] for d in order}); by = Counter((d[:4], i) for d, i in of.items()); had = Counter(d[:4] for d in order); told = []
    top = out[0]; told.append((.5, f"Your days come in {k} kinds", f"The most common is “{top['name'].lower()}”, {top['share']:.0%} of the {len(order):,} days with enough in them. Nobody chose these: they are the groups your days fall into."))
    if week := [t for t in sure(tests) if t[3] > 1.3 * t[4]]:
        _, i, x, p, q = max(week, key=lambda t: t[3] - t[4]); told.append((.55 + min(.3, p - q), f"{WEEK[x]} is for {out[i]['name'].lower()}", f"{p:.0%} of your {WEEK[x]}s are that kind of day, against {q:.0%} of all days."))
    if real:
        s = max((s for s in real if s[1] != s[2]), key=lambda s: s[3] - s[4], default=None)
        if s: told.append((.4, f"After {out[s[1]]['name'].lower()}: {out[s[2]]['name'].lower()}", f"That is the next day {s[3]:.0%} of the time. On an ordinary day it's {s[4]:.0%}."))
        same = max((s for s in real if s[1] == s[2]), key=lambda s: s[3] - s[4], default=None)
        if same: r = out[same[1]]["run"]; told.append((.35, f"{out[same[1]]['name']} come in rows", f"One is followed by another {same[3]:.0%} of the time, against {same[4]:.0%} by chance. The longest row is {r[2]} days, from {{{r[0]}}} to {{{r[1]}}}." if r[2] > 2 else f"One is followed by another {same[3]:.0%} of the time, against {same[4]:.0%} by chance."))
    odd = max(order, key=lambda d: math.dist(table_[d], c[of[d]]))
    return {"n": len(order), "kinds": out, "days": {y: "".join(str(of[d]) if d in of else "." for d in year(y)) for y in years}, "years": [[y, [round(by[y, i] / had[y], 3) for i in range(k)]] for y in years if had[y] >= 30], "next": [[x, y, round(p, 3), round(q, 3)] for _, x, y, p, q in real], "odd": [odd, reasons(names, table_[odd])], "told": ranked(told)}


WEEK = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def year(y): a = date(int(y), 1, 1); return [(a + timedelta(i)).isoformat() for i in range((date(int(y) + 1, 1, 1) - a).days)]


def run(ds):
    """The longest row of days without a gap: first, last, length."""
    best = cur = (ds[0], ds[0], 1)
    for x, y in zip(ds, ds[1:]): cur = (cur[0], y, cur[2] + 1) if (date.fromisoformat(y) - date.fromisoformat(x)).days == 1 else (y, y, 1); best = max(best, cur, key=lambda r: r[2])
    return best


SAY = {"messages": "chatting", "videos": "watching", "searches": "looking things up", "AI": "asking AI", "likes": "liking posts", "games": "playing", "music": "listening to music"}
WHEN = {"after midnight": "Late nights", "in the morning": "Early days", "in the afternoon": "Afternoon days", "in the evening": "Evening days"}


def reasons(names, row): return [("more " if v > 0 else "less ") + (n if n != "all" else "of everything") if n not in PARTS else ("more " if v > 0 else "less ") + n for v, n in sorted(zip(row, names), key=lambda x: -abs(x[0]))[:3] if abs(v) > .8]


def naming(names, c):
    """A name from what sets each group apart: when it happens, and what there is more or less of."""
    out, taken = [], set()
    for row in c:
        z = dict(zip(names, row)); when = max(PARTS, key=z.get); what = sorted(SAY, key=z.get, reverse=True); size = z["all"]; up = [w for w in what if z[w] > .35 and z[w] > size * .6]
        first = "Quiet days" if size < -.6 else WHEN[when] if z[when] > .5 * CLOCK else "Busy days" if size > .6 else None
        base = first or ("Days" if up else "Ordinary days"); tries = [base] if first and not up else []
        tries += [f"{base} {'spent ' if base == 'Days' else ''}{SAY[w]}" for w in up] + ([f"{base}, {WHEN[when].lower()}"] if WHEN[when] != base else []) + [f"{base} {SAY[w]}" for w in what] + [f"{base} {i}" for i in range(2, 9)]
        name = next(t for t in tries if t not in taken); taken.add(name); near = lambda n: "activity in total" if n == "all" else f"activity {n}" if n in PARTS else n
        out.append((name, [near(n) for n in sorted(names, key=z.get, reverse=True) if z[n] > .25][:4], [near(n) for n in sorted(names, key=z.get) if z[n] < -.25][:4]))
    return out
