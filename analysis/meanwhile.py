"""What happens on the other apps while a call, a game or music is going on, against the same hours in the weeks around it, and how the night goes after it."""
import bisect, math, statistics as st
from collections import Counter, defaultdict
from .common import AWAKE, HAND, NOBODY, local, rows
from .discord import merged
from .phrases import private
from .reflexes import action, app
from .signs import EPOCH, iso, long, minutes
from .watched import ranked

SLOT, WEEK, LONGEST = 300, 2016, 12 * 3600   # five minutes; a week of those; a longer record was left on by mistake
NEAR, HOURS = 36, 20   # three hours around, in fives, count as being up; an activity needs this many hours
TALK = ("call", "voice_chat")


def spans(db):
    """{what: [(start, end)]} for everything that was timed: all calls, all games, and each game or person with enough hours. The length is the number of minutes the record begins with."""
    calls, games, one = [], [], defaultdict(list)
    for t, x, w, k in db.execute("select ts, text, who, kind from rec where kind in ('call','voice_chat','game') and text glob '[0-9]* min*' order by ts"):
        s = (t, t + min(LONGEST, int(x.split(" ")[0]) * 60))
        if s[1] - t < SLOT: continue
        (games if k == "game" else calls).append(s)
        if w not in NOBODY: one[k == "game", w].append(s)
    music = [(t, t + s) for t, s in db.execute("select ts, seconds from play join rec on rec.id=play.rec order by ts")]
    size = lambda v: sum(b - a for a, b in v) / 3600; out = {}
    for name, v in (("calls", calls), ("games", games), ("music", music)):
        if size(v := merged(v)) >= HOURS: out[name, None] = v
    for game in (True, False):
        for w, v in sorted(((w, merged(v)) for (g, w), v in one.items() if g == game), key=lambda x: -size(x[1]))[:6]:
            if size(v) >= HOURS: out["game" if game else "with", w] = v
    return out


def slots(v): return {s for a, b in v for s in range(a // SLOT, (b - 1) // SLOT + 1)}


def meanwhile(db, a):
    from .joined import sure
    every = spans(db)
    if not every: return {"n": 0}
    used, up, memo, src = defaultdict(set), set(), {}, defaultdict(Counter)
    for t, s, k, u, own in db.execute(f"select distinct ts/{SLOT}, source, kind, case when kind in ('visit','search') then substr(url,1,60) else '' end, {HAND} from rec where kind in {AWAKE}"):
        if own: up.add(t)
        if k in (*TALK, "game", "listen", "podcast"): src["game" if k == "game" else "music" if k in ("listen", "podcast") else "call"][s] += 1; continue
        x = app(action(s, k, u) if u else memo.get((s, k)) or memo.setdefault((s, k), action(s, k))); used[x].add(t)
    first, last = {x: min(v) for x, v in used.items()}, {x: max(v) for x, v in used.items()}; inside = {k: slots(v) for k, v in every.items()}
    for v in inside.values(): up |= v
    line = sorted(up); awake = lambda t: (i := bisect.bisect_left(line, t - NEAR)) < len(line) and line[i] <= t + NEAR
    known = {}; out, tests = {}, []
    for key, busy in inside.items():
        both = inside.get(({"game": "games", "with": "calls"}.get(key[0], key[0]), None), busy); pairs = []
        for t in busy:   # the same weekday and hour, up to four weeks before and after, when they were up but not doing this
            c = [y for k in (1, 2, 3, 4) for y in (t - k * WEEK, t + k * WEEK) if y not in both and (known[y] if y in known else known.setdefault(y, awake(y)))]
            if len(c) >= 2: pairs.append((t, c))
        if len(pairs) * SLOT < HOURS * 3600 / 2: continue
        whole = sum(b - a for a, b in every[key]) / 3600; out[key] = {"hours": round(whole), "compared": round(whole * len(pairs) / len(busy)), "rows": []}
        for x, v in used.items():
            day, hit, want, n = defaultdict(float), 0, 0, 0
            for t, c in pairs:
                if not first[x] <= t <= last[x]: continue   # before the app was there it can't be missed
                h, w = t in v, sum(y in v for y in c) / len(c); hit += h; want += w; n += 1; day[(t * SLOT) // 86400] += h - w
            if hit + want >= 20 and len(day) >= 10 and (s := math.sqrt(sum(d * d for d in day.values()))): tests.append((abs(hit - want) / s, (key, x, hit, want, n)))
    for _, (key, x, hit, want, n) in sure(tests):
        r = (hit + 1) / (want + 1)
        if r >= 1.2 or r <= .8: out[key]["rows"].append([x, round(r, 2), round(hit / n * 12, 2), round(want / n * 12, 2)])
    subjects = about(db, inside); nights = after(db, every); told, kinds = [], []
    for (what, who), d in out.items():
        d["rows"].sort(key=lambda r: -r[1]); d["subjects"] = subjects.get((what, who), [])
        on = src["game" if what in ("games", "game") else "music" if what == "music" else "call"]   # the app that keeps the calls or the games is open anyway
        here = {app(action(s, "chat_sent" if s == "discord" else "dm_sent")) for s, n in on.items() if n >= .3 * sum(on.values())}; d["rows"] = [r for r in d["rows"] if r[0] not in here]
        if d["rows"] or d["subjects"]: kinds.append({"what": what, "who": who, **d})
    during = {"music": "while music plays", "calls": "while you're in a call", "games": "while you play", "game": "while you play {}", "with": "while you're in a call with {}"}
    for k in kinds:
        when = during[k["what"]].format(k["who"]); whole = k["who"] is None
        if k["rows"]:
            rate = lambda r: min(1, max(r[2], r[3]) / .2); up_ = max(k["rows"], key=lambda r: (r[1] - 1) * rate(r)); down = max(k["rows"], key=lambda r: (1 - r[1]) * rate(r)); a_, b_ = rate(up_), rate(down)   # something used once in five hours is no headline
            if up_[1] >= 1.3 and a_ > .4: told.append((.25 * whole + a_ * min(.5, (up_[1] - 1) / 4), f"You use {up_[0]} {times(up_[1])} as much {when}", f"Compared with the same hours on the same weekday in the weeks around it, over {k['compared']:,} hours."))
            if down[1] <= .7 and b_ > .4: told.append((.2 * whole + b_ * min(.45, (1 - down[1]) / 2), f"{down[0]} goes quiet {when}", f"You use it {1 - down[1]:.0%} less than at the same hours in the weeks around it."))
    for n in nights: told.append((.3 + min(.4, abs(n["shift"]) / 4), f"After an evening {'of games' if n['what'] == 'games' else 'in calls'} you go quiet {long(n['shift'])} {'later' if n['shift'] > 0 else 'earlier'}", f"Over {n['n']:,} evenings with at least an hour of it, against other evenings of the same weekday in the weeks around them." + (f" You're back {long(n['wake'])} {'later' if n['wake'] > 0 else 'earlier'} the next day." if n["wake"] else "")))
    return {"n": len(kinds) + len(nights), "kinds": kinds, "nights": nights, "told": best(told)}


def times(r): return "twice" if 1.9 <= r <= 2.1 else f"{r:.1f} times"


def best(told, most=7):
    """The strongest ones, without telling the same thing about one app again and again."""
    out, seen = [], Counter()
    for t in ranked(told):
        k = t[0].split(" while ")[0].split(" as much")[0]; k = " ".join(w for w in k.split() if not w[:1].isdigit() and w not in ("twice", "times"))
        if seen[k] < 1: out.append(t); seen[k] += 1
    return out[:most]


def about(db, inside):
    """Words typed into a search during it far more often than at other times, on several days."""
    from .joined import sure
    from .phrases import TOKEN
    hush, said = private(db), []
    for t, x in db.execute(f"select ts/{SLOT}, lower(substr(text,1,120)) from rec where kind in ('search','video_search') and text<>'' and text not like 'http%'"): said.append((t, {w for w in TOKEN.findall(x) if len(w) > 2}))
    total = Counter(w for _, ws in said for w in ws); out = {}
    for key, busy in inside.items():
        mine = [(t, ws) for t, ws in said if t in busy]
        if len(mine) < 30: continue
        n, days = Counter(w for _, ws in mine for w in ws), defaultdict(set); share = len(mine) / len(said)
        for t, ws in mine:
            for w in ws: days[w].add(t // 288)
        tests = [((k - total[w] * share) / math.sqrt(total[w] * share * (1 - share)), w) for w, k in n.items() if len(days[w]) >= 4]
        out[key] = [[w, n[w], round(n[w] / total[w], 2)] for z, w in sure(tests, .01) if z > 4 and n[w] >= 5 and not hush(w)][:8]
    return out


def after(db, every):
    """How much later the longest quiet stretch of the night begins, and ends, after an evening with at least an hour of it."""
    from .rest import quiet
    marks = minutes(db)   # someone in a call is up, whatever their phone says
    marks = sorted(set(marks) | {(local(t) // 60, "span", "span") for k in (("calls", None), ("games", None)) for a, b in every.get(k, ()) for t in range(a, b + 1, 1800)} | {(local(b) // 60, "span", "span") for k in (("calls", None), ("games", None)) for _, b in every.get(k, ())}); nights = quiet(marks); out = []
    for what in ("calls", "games"):
        had = Counter()
        for a, b in every.get((what, None), ()):
            for t in range(a, b, 600):
                m = local(t) // 60; h = m % 1440 // 60
                if h >= 19 or h < 5: had[(m - 720) // 1440] += 10
        with_ = [d for d in nights if had[d] >= 60]
        if len(with_) < 20: continue
        later, wake = [], []
        for d in with_:
            near = [nights[y] for k in (1, 2, 3, 4) for y in (d - 7 * k, d + 7 * k) if y in nights and had[y] < 10]
            if len(near) >= 2: later.append(nights[d][1] - st.median(n[1] for n in near)); wake.append(nights[d][2] - st.median(n[2] for n in near))
        hold = lambda v: len(v) >= 20 and abs(st.fmean(v)) > 3.3 * st.stdev(v) / math.sqrt(len(v)) and abs(st.median(v)) >= .25
        if hold(later): out.append({"what": what, "n": len(later), "shift": round(st.median(later), 2), "wake": round(st.median(wake), 2) if hold(wake) else 0, "days": [iso(d) for d in with_[-1:]]})
    return out
