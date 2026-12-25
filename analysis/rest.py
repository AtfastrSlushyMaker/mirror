"""Likely sleep: the longest quiet stretch of each night, over every service."""
import bisect, math, statistics as st
from collections import Counter, defaultdict
from datetime import date
from .common import DAYS, NOBODY, clock, offset
from .phrases import enough
from .signs import EPOCH, app, apart_days, by_year, called, chain, iso, long, minutes, moved, spread
from .travel import abroad
from .watched import ranked

FULL = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def quiet(marks):
    """{evening: (hours, from, to, last app, first app, went back to quiet, busy minutes, last minute, first minute, minutes of video)}. Videos can play on by themselves, so a night starts at the last thing they touched, and the videos after it are counted apart. A night starts between 20:00 and 10:00, lasts 3 to 14 hours, and needs 10 busy minutes from noon to noon.
    Hours after midnight count on from 24 for the start, and `to` counts from the midnight inside or before the night."""
    played, marks = [x[0] for x in marks if x[2] == "watch"], [x for x in marks if x[2] != "watch"]; busy = Counter((m - 720) // 1440 for m in dict.fromkeys([x[0] for x in marks] + played)); out = {}; cuts = set(); before = None
    for x, y in zip(marks, marks[1:]):
        gap = (y[0] - x[0]) / 60
        if gap < 1.5: continue
        h = x[0] % 1440 / 60
        if gap <= 14 and (h >= 20 or h < 10):
            d = (x[0] - 720) // 1440
            if before and before[1] == d and x[0] - before[0] <= 45 and h < 10: cuts.add(d)   # a short look at the phone between two quiet stretches
            if gap >= 3 and busy[d] >= 10 and gap > out.get(d, (0,))[0]: out[d] = (gap, h if h >= 20 else h + 24, h + gap - (24 if h >= 20 else 0), app(*x[1:3]), app(*y[1:3]), False, busy[d], x[0], y[0])
            before = (y[0], d)
        else: before = None
    for d, (gap, h, to, last, first, _, n, s, e) in out.items():
        line = [s, *played[bisect.bisect_right(played, s):bisect.bisect_left(played, e)], e]; i = max(range(len(line) - 1), key=lambda i: line[i + 1] - line[i]); tail = line[i] - s   # what was opened after the longest break is the next morning
        out[d] = ((line[i + 1] - s) / 60, h, to - (e - line[i + 1]) / 60, "youtube" if tail >= 5 else last, first if line[i + 1] == e else "youtube", d in cuts, n, s, line[i + 1], tail)
    return out


def awake(marks):
    """Nights without three quiet hours in a row between 22:00 and 10:00, videos left out, as (evening, longest quiet stretch in hours)."""
    by = defaultdict(list); out = []
    for m in dict.fromkeys(x[0] for x in marks if x[2] != "watch"):
        if (m % 1440 - 1320) % 1440 <= 720: by[(m - 720) // 1440].append(m)
    for d, v in by.items():
        start = d * 1440 + 1320; line = [start, *v, start + 720]; gap = max(b - a for a, b in zip(line, line[1:]))
        if gap < 180: out.append((iso(d), round(gap / 60, 1)))
    return sorted(out, key=lambda x: x[1])


def flips(nights):
    """Stretches of a week or more when the night began much later or earlier than in the weeks around them."""
    d = sorted(nights); out, run = [], []

    def close():
        if len(run) >= 7: out.append({"from": iso(run[0][0]), "to": iso(run[-1][0]), "nights": len(run), "shift": round(st.median(s for _, s in run), 2)})
        run.clear()
    for i, x in enumerate(d):
        near = [nights[y][1] for y in d[max(0, i - 4):i + 5] if abs(y - x) <= 6]; wide = [nights[y][1] for y in d[max(0, i - 75):i + 76] if 6 < abs(y - x) <= 75]
        shift = st.median(near) - st.median(wide) if len(near) >= 5 and len(wide) >= 40 else 0; big = abs(shift) >= max(1.5, 3 * spread(near) if len(near) > 1 else 9)
        if run and (not big or x - run[-1][0] > 5 or (shift > 0) != (run[-1][1] > 0)): close()
        if big: run.append((x, shift))
    close(); return sorted(out, key=lambda r: -abs(r["shift"]) * math.sqrt(r["nights"]))


def season(years):
    """The calendar month whose nights start clearly later or earlier than the rest of their own year, in nearly every year."""
    off = defaultdict(list)
    for v in years.values():
        by = defaultdict(list); usual = st.median(x[1] for _, x in v)
        for d, x in v: by[int(iso(d)[5:7])].append(x[1])
        if len(by) >= 9:
            for m, h in by.items():
                if len(h) >= 10: off[m].append(st.median(h) - usual)
    best = max((m for m, v in off.items() if len(v) >= 4), key=lambda m: abs(st.fmean(off[m])) / (st.stdev(off[m]) / math.sqrt(len(off[m])) + .05), default=None)
    if not best: return None
    v = off[best]; mean = st.fmean(v)
    return (best, mean, len(v)) if abs(mean) >= .4 and abs(mean) > 4.5 * st.stdev(v) / math.sqrt(len(v)) and sum((x > 0) == (mean > 0) for x in v) >= .8 * len(v) else None


def persons(db, nights):
    """Who they wrote to last before each quiet stretch and first after it, within two hours, next to that chat's share of all messages."""
    sent, total = [], Counter()
    for m, w in db.execute(f"select ts/60, who from rec where kind='dm_sent' and who not in {NOBODY} order by ts"): sent.append((m + offset(m // 15) // 60, w)); total[w] += 1
    at, every, out = [m for m, _ in sent], sum(total.values()), {}
    for k in ("last", "first"):
        c = Counter()
        for v in nights.values():
            i = bisect.bisect_right(at, v[7]) - 1 if k == "last" else bisect.bisect_left(at, v[8])
            if 0 <= i < len(at) and abs(at[i] - v[7 if k == "last" else 8]) <= 120: c[sent[i][1]] += 1
        n = sum(c.values()); least = enough(n, .01, 5); out[k] = [[w, x, round(x / n / (total[w] / every), 1)] for w, x in c.most_common(8) if x >= least]; out[k + "_n"] = n
    return out


def sleep(db, a):
    marks = minutes(db); away = {x for t in abroad(db)[2] for x in range((date.fromisoformat(t["from"]) - EPOCH).days, (date.fromisoformat(t["to"]) - EPOCH).days + 1)}   # another clock may have applied there
    nights = {d: v for d, v in quiet(marks).items() if d not in away}; years, months, week = defaultdict(list), defaultdict(list), defaultdict(list)
    for d, v in nights.items(): day = iso(d); years[int(day[:4])].append((d, v)); months[day[:7]].append(v); week[(d + 3) % 7].append(v)
    full = [y for y in sorted(years) if len(years[y]) >= 60]; mid = lambda v, i: round(st.median(x[i] for x in v), 2)

    def row(k, v): return {"key": k, "nights": len(v), "hours": mid(v, 0), "from": mid(v, 1), "to": mid(v, 2), "short": sum(x[0] < 6 for x in v) / len(v), "cut": sum(x[5] for x in v) / len(v), "video": round(st.median(x[9] for x in v))}

    def swing(v):   # how much the middle of the night moves from one night to the next
        at = {d: x[1] + x[0] / 2 for d, x in v}; s = [abs(at[d + 1] - at[d]) for d in at if d + 1 in at]; return round(st.median(s), 2) if len(s) >= 40 else None
    def free(v):
        by = defaultdict(list)
        for d, x in v: by[(d + 4) % 7].append(x[2])   # the day they woke up on
        return apart_days(by)
    ends = lambda i: (lambda c: [[s, [int(1000 * c[y][s] / len(years[y])) / 1000 for y in full]] for s in sorted({s for y in full for s in c[y] if c[y][s] >= .02 * len(years[y])}, key=lambda s: -sum(c[y][s] for y in full))])({y: Counter(v[i] for _, v in years[y]) for y in full})
    parts = by_year(marks); fair = lambda i: chain(parts, lambda m: [(v[6], v[i]) for d, v in quiet(m).items() if d not in away]); begin = fair(1); wake = fair(2)
    now = years[full[-1]] if full else []; rest = free(now)
    shape = {"years": [{**row(y, [v for _, v in years[y]]), "swing": swing(years[y]), "free": (lambda f: round(f[1], 2) if f else 0)(free(years[y]))} for y in full], "months": [row(k, v) for k, v in sorted(months.items()) if len(v) >= 10], "week": [row(DAYS[k], v) for k, v in sorted(week.items())],
             "awake": awake(marks), "ends": {"years": full, "last": ends(3), "first": ends(4)}, "fair": [{"year": b["year"], "from": b["shift"], "from_error": b["error"], "to": w["shift"], "to_error": w["error"]} for b, w in zip(begin[::-1], wake[::-1])][::-1],
             "flips": flips(nights)[:8], "people": persons(db, nights), "free": {"days": [FULL[d] for d in rest[0]], "hours": round(rest[1], 2)} if rest else None, "away": len(away)}
    return {**shape, "told": told(shape, season({y: years[y] for y in full}), begin, wake)}


def told(d, month, begin, wake):
    if not d["years"]: return []
    out, now = [], d["years"][-1]; side = lambda x: "later" if x > 0 else "earlier"
    out.append((.3, f"Quiet from {clock(now['from'])} to {clock(now['to'])}", f"The usual night in {now['key']}: {now['hours']:.1f} hours without you touching anything on any service."))
    if now["video"] >= 10: out.append((.35 + min(.4, now["video"] / 120), f"Your nights begin with {now['video']} minutes of video", f"That is the middle value in {now['key']}, from the last thing you touched to the last video that started. You may have fallen asleep before it."))
    for line, what in ((begin, "go quiet"), (wake, "come back")):
        if m := moved(line, .4):
            x = -m["shift"]; out.append((.45 + min(.35, abs(x) / 6), f"You {what} {long(x)} {side(x)} than in {m['year']}", f"Worked out year by year from days that were about as busy, using only the services that cover both years, so a new app can't cause it. Videos that play on by themselves don't count. The difference is good to about {max(5, round(m['error'] * 120))} minutes."))
    if f := d["free"]: out.append((.4 + min(.35, f["hours"] / 5), f"You wake {long(f['hours'])} later on {' and '.join(f['days'])}" if len(f["days"]) < 3 else f"You wake {long(f['hours'])} later on three days", f"In {now['key']}, on {' and '.join(f['days'])}, compared with the other days. These are the days of the week that stand out in the data, whatever your weekend is."))
    if d["flips"] and abs(d["flips"][0]["shift"]) >= 2: r = d["flips"][0]; out.append((.4 + min(.35, abs(r["shift"]) / 16), f"For {r['nights']} nights your clock moved {long(r['shift'])}", f"Between {{{r['from']}}} and {{{r['to']}}} you went quiet that much {side(r['shift'])} than in the weeks around it."))
    if now["cut"] >= .1: out.append((.3 + min(.4, now["cut"]), f"{now['cut']:.0%} of your nights are cut in two", f"In {now['key']}, on that share of nights, you looked at something for less than 45 minutes and then went quiet again for at least an hour and a half."))
    if month: out.append((.45 + min(.3, abs(month[1]) / 4), f"In {date(2000, month[0], 1):%B} you go quiet {long(month[1])} {side(month[1])}", f"Compared with the rest of the same year, over {month[2]} years."))
    last = max(d["people"]["last"], key=lambda r: r[1] * min(r[2], 3), default=None)
    if last and last[2] >= 1.2: out.append((.35 + min(.4, last[1] / max(1, d["people"]["last_n"])), f"{last[0]} is often the last one you write to", f"They were the last chat you wrote to on {last[1]:,} of {d['people']['last_n']:,} nights, {last[2]:g} times what their share of your messages would give."))
    if len(d["awake"]) >= 5: y = Counter(x[0][:4] for x in d["awake"]).most_common(1)[0]; out.append((.3 + min(.3, len(d["awake"]) / sum(r["nights"] for r in d["years"]) * 4), f"{len(d['awake'])} nights with no real break", f"On those you never went three hours without touching something between 22:00 and 10:00. {y[1]} of them were in {y[0]}."))
    swung = [y for y in d["years"] if y["swing"] is not None]
    if swung and swung[-1] is d["years"][-1] and swung[-1]["swing"] >= 1: out.append((.3 + min(.3, swung[-1]["swing"] / 6), f"Your nights move {long(swung[-1]['swing'])} from one to the next", f"That is the middle value in {swung[-1]['key']}, for the middle of the night."))
    return ranked(out)
