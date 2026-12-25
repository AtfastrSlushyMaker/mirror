"""When the owner is active, and which habits move together."""
import math, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from .common import DAYS, DONE, clock, offset, rows
from .phrases import enough
from .signs import EPOCH, SIGNS, TUBE, app, by_year, called, chain, iso, long, minutes, moved, sure
from .watched import ranked

TYPED = "('search','image_search','video_search','other_search','profile_search','ai_search','store_search','map_search','dm_sent','chat_sent','server_message','bot_command','ai_prompt','assistant','comment','live_chat','story_answer','reaction')"   # things that need them awake and at the keys
MINE = ("dm_sent", "dm_received", "call", "reaction", "reaction_got")
# What the Patterns page compares. The second part is a family: two things from one family belong together anyway.
SERIES = {"YouTube videos": ("source='google' and kind='watch'", "youtube"), "TikTok videos": ("kind='tiktok_watch'", "tiktok"), "Searches": ("source='google' and kind in ('search','video_search')", "look"), "Image searches": ("kind='image_search'", "look"), "Websites": ("kind='visit'", "look"),
          "Messages sent": ("kind='dm_sent'", "talk"), "Messages received": ("kind='dm_received'", "talk"), "Reactions": ("kind='reaction'", "talk"), "Calls": ("kind='call'", "talk"), "Discord messages": ("kind in ('chat_sent','server_message')", "talk"), "Voice rooms": ("kind='voice_chat'", "talk"), "Instagram likes": ("source='instagram' and kind='post_like'", "gram"), "Stories liked": ("kind='story_like'", "gram"),
          "AI prompts": ("kind in ('ai_prompt','ai_search')", "ai"), "Games": ("kind='game'", "game"), "Maps": ("kind in ('map_search','directions','map_view')", "map"), "Comments": ("source='google' and kind in ('comment','live_chat')", "youtube")}
ACTS = {"Search": ("search", "video_search"), "Look at pictures": ("image_search", "image_view"), "Write messages": ("dm_sent", "chat_sent", "server_message"), "React": ("reaction",), "Call": ("call", "voice_chat"), "Watch YouTube": ("watch",), "Watch TikTok": ("tiktok_watch",), "Like on Instagram": ("post_like", "story_like"), "Ask an AI": ("ai_prompt", "ai_search"), "Play": ("game",), "Use the map": ("map_search", "directions", "map_view")}


def nights(db):
    """Last thing typed each night. A day runs from 06:00 to 06:00, and needs 4 typed things to count."""
    last = defaultdict(list)
    for m, n in db.execute(f"select ts/60, count(*) from rec where kind in {TYPED} group by 1"): s = m + offset(m // 15) // 60 - 360; last[s // 1440] += [s % 1440 / 60 + 6] * min(n, 4)
    return {EPOCH + timedelta(d): max(v) for d, v in last.items() if len(v) >= 4}


def rhythm(db, a):
    by, wk, last = defaultdict(list), defaultdict(list), nights(db)
    for d, h in last.items(): by[d.year].append(h); wk[d.weekday()].append(h)
    line = lambda v: {"typical": clock(st.median(v)), "hour": round(st.median(v), 2), "after3": round(sum(h >= 27 for h in v) / len(v), 3), "nights": len(v)}
    marks = minutes(db); seen = {(m // 1440, m % 1440 // 60) for m, _, _ in marks}; days = sorted({d for d, _ in seen})
    if not days: return {"heat": [], "years": [], "weekdays": [], "hours": [], "clock": [], "acts": [], "runs": [], "told": []}
    # Every day counts once per hour, so one busy evening or one chatty service can't outweigh the rest.
    week, year, hours = Counter(), Counter(), Counter(h for _, h in seen); wide, tall = Counter((d + 3) % 7 for d in days), Counter(int(iso(d)[:4]) for d in days); of = {d: int(iso(d)[:4]) for d in days}
    for d, h in seen: week[(d + 3) % 7, h] += 1; year[of[d], h] += 1
    shape = {"heat": [[w, h, round(n / wide[w], 3)] for (w, h), n in sorted(week.items())], "hours": [round(hours[h] / len(days), 3) for h in range(24)],
             "clock": [{"year": y, "days": n, "hours": [round(year[y, h] / n, 3) for h in range(24)]} for y, n in sorted(tall.items()) if n >= 60],
             "years": [{"year": y, **line(v)} for y, v in sorted(by.items()) if len(v) >= 60], "weekdays": [{"day": DAYS[d], **line(v)} for d, v in sorted(wk.items())],
             "acts": acts(marks), "runs": runs(days), "busy": weekday(marks), "fair": chain(by_year(marks), middles)}
    return {**shape, "told": told(shape, len(days))}


def middles(marks):
    """[(busy minutes, the hour in the middle of the day's activity)], for days from 06:00 to 06:00."""
    by = defaultdict(set)
    for m, _, _ in marks: by[(m - 360) // 1440].add((m - 360) % 1440 / 60 + 6)
    return [(len(v), st.median(v)) for v in by.values() if len(v) >= 10]


def acts(marks):
    """The hours of each kind of thing: how its active days spread over the day, and its middle hour on a clock."""
    of = {k: n for n, ks in ACTS.items() for k in ks}; days = defaultdict(lambda: defaultdict(set))
    for m, s, k in marks:
        if k in of and (k != "watch" or s == "google"): days[of[k]][m // 1440].add(m % 1440 // 60)
    out = []
    for name, v in days.items():
        if len(v) < 40: continue
        c, x, y = [0.0] * 24, 0, 0; vec = []
        for hs in v.values():
            a = [math.tau * (h + .5) / 24 for h in hs]; p, q = sum(map(math.cos, a)) / len(a), sum(map(math.sin, a)) / len(a); vec.append((p, q)); x += p; y += q
            for h in hs: c[h] += 1 / len(hs)
        n = len(v); mid = math.atan2(y, x) % math.tau * 24 / math.tau; pull = math.hypot(x, y) / n; side = [(-p * math.sin(mid * math.tau / 24) + q * math.cos(mid * math.tau / 24)) / max(pull, .01) for p, q in vec]
        out.append({"name": name, "kinds": list(ACTS[name]), "days": n, "mid": round(mid, 2), "error": round(st.stdev(side) / math.sqrt(n) * 24 / math.tau, 2), "pull": round(pull, 2), "hours": [round(h / n, 3) for h in c]})
    return sorted(out, key=lambda r: (r["mid"] - 6) % 24)


def runs(days):
    """The longest stretches with something every day, and the longest without anything, once the data has really started."""
    on, start = [], days[0]
    for x, y in zip(days, [*days[1:], None]):
        if y != x + 1: on.append((x - start + 1, iso(start), iso(x))); start = y
    first = days[len(days) // 50]; off = [(y - x - 1, iso(x + 1), iso(y - 1)) for x, y in zip(days, days[1:]) if y - x > 1 and x >= first]
    return {"on": sorted(on, reverse=True)[:5], "off": sorted(off, reverse=True)[:5], "now": on[-1]}


def weekday(marks):
    """How busy each weekday is next to the rest of its own week, so that a new service or a busy year can't tilt it."""
    n = Counter(m // 1440 for m in dict.fromkeys(x[0] for x in marks)); weeks = defaultdict(lambda: [0] * 7); by = defaultdict(list)
    for d, k in n.items(): weeks[(d + 3) // 7][(d + 3) % 7] = k
    for v in weeks.values():
        if sum(v) >= 70 and sum(map(bool, v)) >= 5:
            for d, k in enumerate(v): by[d].append(k / sum(v) * 7)
    return [{"day": DAYS[d], "rate": round(st.fmean(v), 3), "error": round(st.stdev(v) / math.sqrt(len(v)), 3), "weeks": len(v)} for d, v in sorted(by.items()) if len(v) >= 12]


def told(d, days):
    out, h = [], d["hours"]; top = max(range(24), key=lambda i: h[i]); low = min(range(24), key=lambda i: h[i]); full = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    if days >= 14: out.append((.35, f"{top:02}:00 is your hour", f"You were active in it on {h[top]:.0%} of your days, more than in any other. The quietest is {low:02}:00, on {h[low]:.0%}."))
    if m := moved(d["fair"], .5): x = -m["shift"]; out.append((.45 + min(.35, abs(x) / 6), f"Your day moved {long(x)} {'later' if x > 0 else 'earlier'} since {m['year']}", "That is the middle of everything you do between one 06:00 and the next, compared year by year on days that were about as busy, using only the services that cover both years."))
    if len(d["busy"]) == 7:
        b = max(d["busy"], key=lambda r: abs(r["rate"] - 1) / r["error"] if r["error"] else 0)
        if b["error"] and abs(b["rate"] - 1) > 3 * b["error"] and abs(b["rate"] - 1) >= .06: out.append((.35 + min(.4, abs(b["rate"] - 1)), f"{full[DAYS.index(b['day'])]} is your {'busiest' if b['rate'] > 1 else 'quietest'} day", f"{abs(b['rate'] - 1):.0%} {'more' if b['rate'] > 1 else 'less'} than an average day of the same week, over {b['weeks']:,} weeks."))
    sharp = [r for r in d["acts"] if r["pull"] >= .2]; far = lambda a, b: abs((a["mid"] - b["mid"] + 12) % 24 - 12); pair = max(((x, y) for x in sharp for y in sharp if (x["mid"] - 6) % 24 < (y["mid"] - 6) % 24), key=lambda p: far(*p), default=None)
    if pair and far(*pair) > max(1.5, 4 * math.hypot(pair[0]["error"], pair[1]["error"])): x, y = pair; out.append((.4 + min(.35, far(x, y) / 12), f"You {small(x['name'])} around {clock(round(x['mid']))}, you {small(y['name'])} around {clock(round(y['mid']))}", "Those are the middles of each, with every day counted once. No other two things you do are further apart on the clock."))
    r = d["runs"]["on"][0]
    if r[0] >= 30: out.append((.3 + min(.4, r[0] / 1500), f"{r[0]:,} days in a row", f"From {{{r[1]}}} to {{{r[2]}}} there isn't a single day without something you did." + (" It's still going." if r == d["runs"]["now"] else "")))
    return ranked(out)


def small(name): return name[0].lower() + name[1:]


def around(v):
    """Each day against the four weeks around it and against its weekday, so long trends and weekends don't count."""
    s, out, n = [0], [], len(v)
    for x in v: s.append(s[-1] + x)
    for i, x in enumerate(v): a, b = max(0, i - 14), min(n, i + 15); out.append(x - (s[b] - s[a]) / (b - a))
    week = [st.fmean(out[i::7]) if out[i::7] else 0 for i in range(7)]; return [x - week[i % 7] for i, x in enumerate(out)]


def began(counts):
    """The day a series really starts: once 2% of it has happened, so a few stray early records don't stretch it."""
    seen, total = 0, sum(counts.values())
    for day in sorted(counts):
        seen += counts[day]
        if seen >= total * .02: return day


def follow(v, lags=7):
    """How much a series resembles itself some days later."""
    m = st.fmean(v); d = [x - m for x in v]; s = sum(x * x for x in d) or 1
    return [sum(map(float.__mul__, d, d[k:])) / s for k in range(1, lags + 1)]


def linked(p, q, lag=0):
    """(correlation, days that really count). Days in a row resemble each other, so there are fewer of them than it seems."""
    if lag: p, q = p[:-lag], q[lag:]
    if not st.pstdev(p) or not st.pstdev(q): return 0, 1
    n = len(p); return st.correlation(p, q), max(8, n / max(1, 1 + 2 * sum(x * y for x, y in zip(follow(p), follow(q)))))


def daily(db):
    """{name: {day number: value}} for everything the page compares, plus how late the night before went."""
    from .rest import quiet
    number = lambda s: (date.fromisoformat(s) - EPOCH).days; out = {k: {number(d): n for d, n in db.execute(f"select day, count(*) from rec where {w} group by 1")} for k, (w, _) in SERIES.items()}
    late = {d + 1: v[1] for d, v in quiet(minutes(db)).items()}; steps = {number(d): v for d, v in db.execute("select day, sum(value) from metric where name='steps' group by 1")}
    return {k: v for k, v in out.items() if len(v) >= 60}, late, steps


def links(db, a):
    data, late, steps = daily(db); names = sorted(data, key=lambda k: -len(data[k])); span = {k: (began(data[k]), max(data[k])) for k in names}; lines = {}
    for k in names: lo, hi = span[k]; lines[k] = around([math.log1p(data[k].get(d, 0)) for d in range(lo, hi + 1)])
    pairs, scores, cut = [], [], lambda k, lo, hi: lines[k][lo - span[k][0]:hi - span[k][0] + 1]
    for i, x in enumerate(names):
        for y in names[i + 1:]:
            lo, hi = max(span[x][0], span[y][0]), min(span[x][1], span[y][1])
            if hi - lo < 90: continue
            p, q = cut(x, lo, hi), cut(y, lo, hi); r, n = linked(p, q); pairs.append({"a": x, "b": y, "r": round(r, 3), "days": hi - lo + 1, "noise": round(2 / math.sqrt(n), 3), "same": SERIES[x][1] == SERIES[y][1]}); scores.append(r * math.sqrt(n))
    good = sure(scores)
    for i, p in enumerate(pairs): p["sure"] = i in good
    after, scores = [], []   # what the day after a late night looks like
    for k in names:
        lo, hi = span[k]; v = lines[k]; on = [(late[d], v[d - lo]) for d in range(lo, hi + 1) if d in late]
        if len(on) < 90: continue
        usual = {d: st.median(near) for d in range(lo, hi + 1) if d in late and len(near := [late[x] for x in range(d - 14, d + 15) if x in late]) >= 8}; on = [(late[d] - usual[d], v[d - lo]) for d in usual]
        hard, rest = [y for x, y in on if x >= 1.5], [y for x, y in on if abs(x) < 1]
        if min(len(hard), len(rest)) < 25: continue
        gap = st.fmean(hard) - st.fmean(rest); after.append({"what": k, "change": round(math.expm1(gap), 3), "nights": len(hard)}); scores.append(gap / math.sqrt(1.5 * (st.variance(hard) / len(hard) + st.variance(rest) / len(rest))))
    good = sure(scores); after = [r for i, r in enumerate(after) if i in good]
    walk = None
    if len(steps) >= 60:
        hits = []
        for k in names:
            on = [(math.log1p(s), lines[k][d - span[k][0]]) for d, s in steps.items() if span[k][0] <= d <= span[k][1]]
            if len(on) >= 60 and st.pstdev([y for _, y in on]): hits.append((st.correlation(*zip(*on)) * math.sqrt(len(on) / 1.5), k, len(on)))
        good = sure([h[0] for h in hits]); best = max((h for i, h in enumerate(hits) if i in good), key=lambda h: abs(h[0]), default=None); walk = best and {"what": best[1], "r": round(best[0] / math.sqrt(best[2] / 1.5), 2), "days": best[2]}
    spikes = odd(db, data, span, lines); return {"pairs": sorted(pairs, key=lambda r: (not r["sure"], -abs(r["r"]))), "after": sorted(after, key=lambda r: -abs(r["change"])), "walk": walk, "spikes": spikes, "told": patterns_told(pairs, after, walk, spikes)}


def odd(db, data, span, lines):
    """Days far outside what the weeks around them do, for each thing on its own scale, with the chat or channel that filled them."""
    out = []
    for k, v in lines.items():
        lo = span[k][0]; mid = st.median(v); wide = max(1.4826 * st.median(abs(x - mid) for x in v), st.pstdev(v)) or 1
        for i, x in enumerate(v):
            n = data[k].get(lo + i, 0); near = sorted(data[k].get(d, 0) for d in range(lo + i - 14, lo + i + 15) if d != lo + i); usual = near[len(near) // 2]
            if n >= 20 and (x - mid) / wide > 3 and n >= 3 * max(usual, 1): out.append(((x - mid) / wide * math.log(n), k, lo + i, n, usual))
    used, best, per = set(), [], Counter()
    for z, k, d, n, usual in sorted(out, reverse=True):
        if d in used or per[k] == 4: continue
        used.add(d); per[k] += 1; who = db.execute(f"select who, count(*) from rec where day=? and {SERIES[k][0]} and who<>'' group by 1 order by 2 desc limit 1", (iso(d),)).fetchone()
        best.append({"what": k, "day": iso(d), "n": n, "usual": usual, "times": round(n / max(usual, 1), 1), "who": who[0] if who and who[1] >= .4 * n and k != "AI prompts" else None})
        if len(best) == 12: break
    return best


def patterns_told(pairs, after, walk, spikes):
    out = []; low = lambda s: s if s[:2] in ("AI", "Yo", "Ti", "In") else small(s)
    for p in sorted((p for p in pairs if p["sure"] and not p["same"]), key=lambda p: -abs(p["r"]))[:2]:
        if abs(p["r"]) >= .1: size = "weak" if abs(p["r"]) < .3 else "moderate" if abs(p["r"]) < .5 else "strong"; out.append((.4 + abs(p["r"]), f"{p['a']} and {low(p['b'])} {'rise together' if p['r'] > 0 else 'trade places'}", f"Over {p['days']:,} days, each compared with the weeks around it. The link is {size} ({p['r']:+.2f}, where chance alone mostly stays within {p['noise']:.2f}). It doesn't show which one leads to the other."))
    apart = min((p for p in pairs if p["sure"] and not p["same"] and p["r"] < -.05), key=lambda p: p["r"], default=None)
    if apart and not any("trade places" in t[1] for t in out): out.append((.45 + abs(apart["r"]), f"More {low(apart['a'])}, fewer {low(apart['b'])}", f"On days with more of one there is less of the other than usual ({apart['r']:+.2f} over {apart['days']:,} days)."))
    if after: r = max(after, key=lambda r: abs(r["change"])); out.append((.4 + min(.4, abs(r["change"])), f"{abs(r['change']):.0%} {'more' if r['change'] > 0 else 'fewer'} {low(r['what'])} after a late night", f"From {r['nights']:,} days that followed a night at least an hour and a half later than usual. A late night also leaves less of the day to fill."))
    if walk: out.append((.4 + abs(walk["r"]) / 2, f"{'More' if walk['r'] > 0 else 'Fewer'} {low(walk['what'])} on days you walk more", f"From {walk['days']:,} days with a step count ({walk['r']:+.2f})."))
    if spikes: s = max(spikes, key=lambda s: math.log1p(s["times"]) * math.log1p(s["n"])); out.append((.45, f"{s['n']:,} {low(s['what'])} in one day", f"On {{{s['day']}}}, when {s['usual'] or 'none'} was normal for those weeks." + (f" Mostly {s['who']}." if s["who"] else "")))
    return ranked(out)
