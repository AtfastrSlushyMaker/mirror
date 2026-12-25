"""One page per service, with what only that service can tell."""
import json, re, statistics as st
from collections import Counter, defaultdict
from datetime import date, timedelta
from .openings import box, hours, reel, stream
from .beside import advertisers, finish, spoken, traced
from .bonds import key, odds, sure
from .groups import calls
from .common import NOBODY, clock, local, rows
from .fun import GAP, sessions
from .phrases import enough

SKIP = 3   # seconds: a video that made way for the next one this fast was skipped


def born(url):
    """When a TikTok was posted: its number starts with the time."""
    n = url.rstrip("/").rsplit("/", 1)[-1]
    return int(n) >> 32 if n.isdigit() else 0


def iso(t): return str(date(1970, 1, 1) + timedelta(local(t) // 86400))


def streak(days):
    """The longest run of days in a row, as (length, last day)."""
    best, run, last = (0, None), 0, None
    for d in sorted(days):
        run = run + 1 if last and (d - last).days == 1 else 1; last = d; best = max(best, (run, str(d)))
    return best


def tiktok(db, a):
    seen = rows(db, "select ts, url from rec where source='tiktok' and kind='tiktok_watch' order by ts, id")
    if not seen: return {"n": 0}
    t = [x for x, _ in seen]; runs = sessions(t, GAP); days = Counter(iso(x) for x in t); every = (date.fromisoformat(max(days)) - date.fromisoformat(min(days))).days + 1
    gaps = [y - x for x, y in zip(t, t[1:]) if y - x <= GAP]; age = [(x - born(u)) / 86400 for x, u in seen if born(u)]; again = Counter(u for _, u in seen)
    liked = {u for u, in db.execute("select url from rec where source='tiktok' and kind='video_like'")}; first = rows(db, "select min(ts) from rec where source='tiktok' and kind='video_like'")[0][0]
    since = {u for x, u in seen if first and x >= first}   # the export keeps fewer months of likes than of videos
    hours, months = Counter(), Counter(d[:7] for d in days.elements())
    for r in runs: hours[iso(r[0])[:7]] += (r[-1] - r[0]) / 3600
    opens = rows(db, "select month, count(*), count(distinct day) from rec where source='tiktok' and kind='device_access' group by 1 order by 1"); per_day = [n for n, in db.execute("select count(*) from rec where source='tiktok' and kind='device_access' group by day")]
    heat = Counter((((local(x) // 86400) + 3) % 7, local(x) % 86400 // 3600) for x in t)
    old = min((born(u), u) for _, u in seen if born(u)) if age else None
    told, usual, top, open_usual, skip = [], st.median(days.values()), days.most_common(1)[0], st.median(per_day) if per_day else 0, sum(g < SKIP for g in gaps) / max(1, len(gaps)); fresh = sum(x < 7 for x in age) / len(age) if age else 0
    if open_usual >= 5: told.append((.3 + min(.35, open_usual / 120), f"You open TikTok {open_usual:.0f} times on a usual day", f"Counted from {sum(per_day):,} visits on {len(per_day):,} days."))
    if len(days) >= 20 and top[1] >= 3 * usual: told.append((.25 + min(.35, top[1] / usual / 25), f"One day you watched {top[1]:,} TikToks", f"That was {{{top[0]}}}. A usual day has {usual:,.0f}."))
    if len(gaps) >= 200 and skip >= .25: told.append((.2 + skip / 2, f"{skip:.0%} are gone within {SKIP} seconds", f"Out of {len(gaps):,} videos that made way for another one. Half are gone within {st.median(gaps):.0f} seconds."))
    if len(age) >= 200 and (fresh >= .6 or fresh <= .25): told.append((.2 + abs(fresh - .4) / 2, f"{fresh:.0%} of your videos were less than a week old" if fresh >= .6 else f"Only {fresh:.0%} of your videos were less than a week old", "Worked out from the number in each link, which holds the time it was posted."))
    return finish(db, "tiktok", {"reel": reel(seen, GAP, born), "n": len(seen), "different": len(again), "from": min(days), "to": max(days), "days": len(days), "every": every, "hours": round(sum(hours.values()), 1), "sittings": len(runs), "usual": st.median(days.values()), "busiest": days.most_common(1)[0],
            "night": sum(local(x) % 86400 < 5 * 3600 for x in t) / len(t), "skipped": sum(g < SKIP for g in gaps) / max(1, len(gaps)), "stay": st.median(gaps) if gaps else 0,
            "months": [[m, n, round(hours[m], 1)] for m, n in sorted(months.items())], "heat": [[w, h, n] for (w, h), n in sorted(heat.items())],
            "longest": [[iso(r[0]), clock(local(r[0]) % 86400 / 3600), round((r[-1] - r[0]) / 60), len(r)] for r in sorted(runs, key=lambda r: r[0] - r[-1])[:6]],
            "age": [[name, sum(lo <= x < hi for x in age)] for name, lo, hi in (("The same day", -1, 1), ("The same week", 1, 7), ("The same month", 7, 30), ("The same year", 30, 365), ("Older", 365, 1e9))],
            "oldest": [iso(old[0]), old[1]] if old else None, "again": [[u, n, iso(born(u)) if born(u) else None] for u, n in again.most_common(5) if n > 2],
            "likes": len(liked), "liked": len(liked & since) / len(since) if since else 0, "opens": opens, "open_usual": st.median(per_day) if per_day else 0, "lives": rows(db, "select month, count(*) from rec where source='tiktok' and kind='live_watch' group by 1 order by 1"),
            "said": rows(db, "select text, count(*) from rec where source='tiktok' and kind='live_chat' group by lower(text) order by 2 desc limit 5"),
            "searches": rows(db, "select count(*), count(distinct lower(text)) from rec where source='tiktok' and kind='search'")[0],
            "topics": rows(db, "select topic, count(*) from topic join rec on rec.id=rec where source='tiktok' and kind='search' group by 1 order by 2 desc limit 10"),
            "back": rows(db, "select lower(text), count(distinct day), min(day), max(day) from rec where source='tiktok' and kind='search' group by 1 having count(distinct day)>1 order by 2 desc, 4 desc limit 10"), "people": people(db)}, told)


def people(db):
    """Who the videos go to and come from, and the longest run of days on which both sides wrote."""
    c = defaultdict(lambda: {"sent": 0, "got": 0, "videos_sent": 0, "videos_got": 0, "days": (set(), set())})
    for who, mine, day, text in db.execute("select who, kind='dm_sent', day, text from rec where source='tiktok' and kind in ('dm_sent','dm_received')"):
        p = c[who]; p["sent" if mine else "got"] += 1; p["days"][mine].add(date.fromisoformat(day))
        if text == "[video]": p["videos_sent" if mine else "videos_got"] += 1
    out = [{"who": w, **{k: v for k, v in p.items() if k != "days"}, "streak": streak(p["days"][0] & p["days"][1])} for w, p in c.items()]
    return sorted(out, key=lambda p: -p["sent"] - p["got"])


def leaning(db, s):
    """Topics this assistant gets more or less often than your searches and your other assistants do, in the time you had it. (topic, prompts, share here, share elsewhere)"""
    start = rows(db, "select min(ts) from rec where source=? and kind='ai_prompt'", s)[0][0]; here, there = Counter(), Counter(); kinds = "('search','ai_prompt','ai_search')"
    n, m = rows(db, f"select sum(source=? and kind='ai_prompt'), sum(not (source=? and kind='ai_prompt')) from rec where kind in {kinds} and ts>=?", s, s, start)[0]
    if not n or not m or min(n, m) < 100: return []
    for t, own, k in db.execute(f"select topic, source=? and kind='ai_prompt', count(*) from topic join rec on rec.id=rec where kind in {kinds} and ts>=? group by 1,2", (s, start)): (here if own else there)[t] += k
    tests = []
    for t in here.keys() | there.keys():
        a, b = here[t], there[t]; p = (a + b) / (n + m)
        if a + b >= enough(n, .005, 10): tests.append((2 * odds(abs(a / n - b / m) / (p * (1 - p) * (1 / n + 1 / m)) ** .5), t))
    return sorted(([t, here[t], round(here[t] / n, 4), round(there[t] / m, 4)] for t in sure(tests, .01)), key=lambda x: x[3] - x[2])


def ai(db, s):
    """An assistant: how much, when and about what."""
    mine = f"from rec where source='{s}' and kind='ai_prompt'"; n, days, first, last, usual = rows(db, f"select count(*), count(distinct day), min(day), max(day), 0 {mine}")[0]
    if not n: return {"n": 0}
    info = dict(rows(db, "select key, value from info where key like ?", s + "%")); months = json.loads(info.get(f"{s}_models", "{}")); total, since = Counter(), {}
    for m in sorted(months):
        for f, k in months[m].items(): total[f] += k; since.setdefault(f, m)
    size = [k for k, in db.execute(f"select length(text) {mine} and text<>''")]; years = [r[0] for r in rows(db, "select distinct year from rec where kind='ai_prompt' order by 1")]
    each = {(q, y): k for q, y, k in db.execute("select source, year, count(*) from rec where kind='ai_prompt' group by 1,2")}; who = sorted({q for q, _ in each}, key=lambda q: -sum(k for (o, _), k in each.items() if o == q))
    title, told, lean = {"chatgpt": "ChatGPT", "claude": "Claude"}.get(s, s), [], leaning(db, s); peak = rows(db, f"select month, count(*), count(distinct day) {mine} group by 1 order by 2 desc limit 1")[0]; day = rows(db, f"select day, count(*) c {mine} group by 1 order by 2 desc limit 1")[0]
    if lean and lean[0][2] > 1.3 * max(lean[0][3], .002): t, k, a, b = lean[0]; told.append((.35 + min(.35, a - b), f"{t} goes to {title}", f"{a:.0%} of what you ask it is about that, against {b:.0%} of your searches and questions elsewhere since {{{first}}}."))
    long = {y: st.median(v) for y, v in _by(db.execute(f"select year, length(text) {mine} and text<>''")).items() if len(v) >= 50}
    if len(long) > 1:
        (y, x), (z, w) = min(long.items()), max(long.items())
        if max(x, w) >= 1.5 * min(x, w) > 0: told.append((.25 + min(.35, max(x, w) / min(x, w) / 12), f"Your messages to {title} got {'longer' if w > x else 'shorter'}", f"Half of them had more than {x:.0f} characters in {y}, and more than {w:.0f} in {z}."))
    if n >= 200 and peak[1] / n >= .12: told.append((.2 + min(.4, peak[1] / n), f"{peak[1]:,} messages in one month", f"That was {{{peak[0]}}}, {peak[1] / n:.0%} of everything you ever asked {title}."))
    if days >= 20 and day[1] >= 4 * n / days: told.append((.2 + min(.35, day[1] / (n / days) / 40), f"{day[1]:,} messages to {title} in one day", f"On {{{day[0]}}}. A day with {title} usually has {n / days:.0f}."))
    return finish(db, s, {"lean": lean[:4] + [x for x in lean[4:][-4:] if x[2] < x[3]], "n": n, "days": days, "from": first, "to": last, "chats": int(info.get(f"{s}_chats", 0)) or rows(db, f"select count(distinct who) {mine}")[0][0], "voice": int(info.get(f"{s}_voice", 0)), "groups": int(info.get(f"{s}_groups_left_out", 0)),
            "length": st.median(size) if size else 0, "night": rows(db, f"select avg(hour<5) {mine}")[0][0], "months": rows(db, f"select month, count(*) {mine} group by 1 order by 1"), "heat": rows(db, f"select wd, hour, count(*) {mine} group by 1,2"),
            "busiest": rows(db, f"select day, count(*) {mine} group by 1 order by 2 desc limit 6"), "models": [[f, k, since[f]] for f, k in sorted(total.items(), key=lambda x: since[x[0]])],
            "longest": rows(db, f"select who, count(*), min(day) {mine} and who not in ('New chat','Untitled') group by 1 order by 2 desc limit 10"),
            "topics": rows(db, "select topic, count(*) from topic join rec on rec.id=rec where source=? and kind='ai_prompt' group by 1 order by 2 desc limit 12", s),
            "first": rows(db, f"select day, who, text {mine} and text<>'' and text not like '%```%' order by ts, id limit 6"), "years": years, "assistants": [[q, [each.get((q, y), 0) for y in years]] for q in who]}, told)


def _by(pairs):
    out = defaultdict(list)
    for k, v in pairs: out[k].append(v)
    return out


def chatgpt(db, a): d = ai(db, "chatgpt"); return {**d, "hours": hours(db, "chatgpt")} if d["n"] else d


def strokes(db, s, most=1000):
    """Everything you wrote to an assistant, oldest first, as (day, characters, messages, 1 if a text was cut at 4,000 characters, how the longest one starts, chat). One entry is a message, or a day or a week of them when there are too many to draw."""
    said = rows(db, "select day, length(text), 1, length(text)>=4000, substr(text,1,160), who from rec where source=? and kind='ai_prompt' and text<>'' order by ts, id", s)
    for unit, of in (("day", lambda d: d), ("week", lambda d: str(date.fromisoformat(d) - timedelta(date.fromisoformat(d).weekday())))):
        if len(said) <= most: break
        each = defaultdict(list)
        for x in said: each[of(x[0])].append(x)
        said = [[d, sum(x[1] for x in v), sum(x[2] for x in v), max(x[3] for x in v), *max(v, key=lambda x: x[1])[4:]] for d, v in each.items()]
    else: return {"unit": "week", "rows": said}
    return {"unit": {"day": "message", "week": "day"}[unit], "rows": said}


def claude(db, a):
    time = rows(db, "select day, value from metric where source='claude' and name='minutes with Claude' and value>0 order by day"); month = Counter()
    for d, m in time: month[d[:7]] += m
    return {**ai(db, "claude"), "written": strokes(db, "claude"), "time": {"hours": round(sum(month.values()) / 60, 1), "days": len(time), "from": time[0][0], "top": sorted(time, key=lambda x: -x[1])[:6], "months": [[m, round(v / 60, 1)] for m, v in sorted(month.items())]} if time else None}


QUIET = 6 * 3600   # after this long without a message, the next one opens a new conversation


def talk(db, s):
    """A chat service: who opens, how fast each side answers, and what they react with. Group chats are counted, but not timed."""
    data = rows(db, "select who, ts, kind='dm_sent', day, text from rec where source=? and kind in ('dm_sent','dm_received') order by who, ts, id", s)
    if not data: return {"n": 0}
    months, heat, days, people = defaultdict(lambda: [0, 0]), Counter(), Counter(), defaultdict(lambda: {"sent": 0, "got": 0, "opened": [0, 0], "wait": ([], []), "days": (set(), set())}); before = None
    for who, ts, mine, day, text in data:
        p = people[who]; p["sent" if mine else "got"] += 1; months[day[:7]][not mine] += 1; days[day] += 1; p["days"][mine].add(date.fromisoformat(day))
        if mine: heat[(local(ts) // 86400 + 3) % 7, local(ts) % 86400 // 3600] += 1
        if before is None or before[0] != who or ts - before[1] > QUIET: p["opened"][not mine] += 1
        elif before[2] != mine: p["wait"][not mine].append(ts - before[1])
        before = who, ts, mine
    alone = lambda w: not w.endswith("(group)") and w not in ("Notes to self", "Facebook user", "Instagram User"); mid = lambda x: round(st.median(x) / 60, 2) if len(x) >= 20 else None
    out = [{"who": w, "sent": p["sent"], "got": p["got"], "opened": p["opened"], "you": mid(p["wait"][0]), "they": mid(p["wait"][1]), "streak": streak(p["days"][0] & p["days"][1])} for w, p in people.items()]; out.sort(key=lambda p: -p["sent"] - p["got"]); named = [p for p in out if p["who"] not in NOBODY]
    faces = Counter()
    for r, n in db.execute("select text, count(*) from rec where source=? and kind='reaction' group by 1", (s,)): faces[r.replace("\ufe0f", "")] += n
    sent = sum(p["sent"] for p in out); first = min(data, key=lambda r: r[1]); notes = people.get("Notes to self")
    return {"n": len(data), "sent": sent, "got": len(data) - sent, "chats": len(out), "groups": sum(not alone(p["who"]) and p["who"].endswith("(group)") for p in out), "from": first[3], "to": max(days), "days": len(days), "busiest": days.most_common(6), "months": [[m, *v] for m, v in sorted(months.items())],
            "heat": [[w, h, n] for (w, h), n in sorted(heat.items())], "people": named[:12], "pairs": [p for p in out if alone(p["who"]) and p["sent"] + p["got"] >= 200][:10], "faces": faces.most_common(8), "media": sum(r[4] == "[media]" for r in data),
            "length": st.median([len(r[4]) for r in data if r[2] and not r[4].startswith("[")] or [0]), "notes": notes["sent"] + notes["got"] if notes else 0}


def talked(d, title):
    """Findings any chat service can have."""
    if d["n"] < 200: return []
    told = []; year = Counter(); day, k = d["busiest"][0]; usual = d["n"] / d["days"]
    for m, a, b in d["months"]: year[m[:4]] += a + b
    (y, n), = year.most_common(1)
    if len(year) > 2 and n / d["n"] >= 1.8 / len(year): told.append((.2 + n / d["n"] / 2, f"{y} was your loudest year on {title}", f"{n:,} messages, {n / d['n']:.0%} of everything in {len(year)} years."))
    if k >= 5 * usual: told.append((.2 + min(.35, k / usual / 60), f"{k:,} messages in one day", f"On {{{day}}}. A day with messages usually has {usual:.0f}."))
    one = max(d["people"], key=lambda p: p["sent"] + p["got"], default=None)
    if one and len(d["people"]) > 3 and (s := (one["sent"] + one["got"]) / d["n"]) >= .25: told.append((.25 + s / 2, f"{s:.0%} of your {title} is {one['who'].removesuffix(' (group)')}", f"{one['sent'] + one['got']:,} of {d['n']:,} messages are in that one chat, out of {d['chats']}."))
    return told


def messenger(db, a):
    d = talk(db, "messenger")
    if not d["n"]: return d
    told, called = talked(d, "Messenger"), calls(db); gone = rows(db, "select who, count(*) from rec where source='messenger' and kind='unsent' group by 1 order by 2 desc limit 8"); years = {y: v for y, *v in rows(db, "select year, sum(kind='call'), sum(kind='call_missed' and text like 'You%'), sum(kind='call_missed' and text not like 'You%') from rec where source='messenger' and kind in ('call','call_missed') group by 1")}
    missed = [c for c in called if c[3] + c[4] >= 20]
    if missed:
        w, _, _, you, they = max(missed, key=lambda c: abs(c[3] - c[4]) / (c[3] + c[4]) ** .5)
        if max(you, they) >= 1.5 * max(1, min(you, they)): told.append((.3 + min(.3, max(you, they) / 800), f"You missed {you:,} calls from {w}" if you > they else f"{w} missed {they:,} of your calls", f"The other way around it was {min(you, they):,}."))
    return finish(db, "messenger", {**d, "stream": stream(db, "messenger"), "calls": called, "unsent": [[w, n] for w, n in gone if w not in NOBODY], "taken_back": rows(db, "select count(*) from rec where source='messenger' and kind='unsent'")[0][0], "call_years": [[y, *years.get(y, (0, 0, 0))] for y in range(min(years), max(years) + 1)] if years else []}, told)


def by_month(db):
    """[month, likes, whose posts got the most, how many, the day with the most, how many that day], with the empty months in between."""
    whose, days = defaultdict(Counter), defaultdict(Counter)
    for m, d, w, n in db.execute("select month, day, who, count(*) from rec where source='instagram' and kind='post_like' group by 1,2,3 order by 2,3"): whose[m][w] += n; days[m][d] += n
    if not days: return []
    (y, k), last, out = map(int, min(days).split("-")), max(days), []
    while (m := f"{y}-{k:02}") <= last:
        top = next(((w, n) for w, n in whose[m].most_common(2) if w), ("", 0)); out.append([m, sum(days[m].values()), *top, *(days[m].most_common(1) or [("", 0)])[0]]); y, k = (y, k + 1) if k < 12 else (y + 1, 1)
    return out


def instagram(db, a):
    n = rows(db, "select count(*) from rec where source='instagram'")[0][0]
    if not n: return {"n": 0}
    top = lambda kind, k=10: rows(db, "select who, count(*) from rec where source='instagram' and kind=? and who<>'' group by 1 order by 2 desc limit ?", kind, k)
    likes = rows(db, "select month, count(*) from rec where source='instagram' and kind='post_like' group by 1 order by 1"); days = rows(db, "select distinct day from rec where source='instagram' and kind='post_like'"); names = lambda kind: {w for w, in db.execute("select who from rec where source='instagram' and kind=? and who<>''", (kind,))}
    out, back = names("follow"), names("follower"); count = dict(rows(db, "select kind, count(*) from rec where source='instagram' group by 1"))
    chat, told = talk(db, "instagram"), []; liked = rows(db, "select who, count(*) from rec where source='instagram' and kind='post_like' and who<>'' group by 1 order by 2 desc"); known = {key(w)[0] or w for w in out}; total = sum(k for _, k in liked)
    strange = [[w, k] for w, k in liked[:30] if (key(w)[0] or w) not in known]; share = sum(k for w, k in liked if (key(w)[0] or w) not in known) / total if total else 0
    if out and total >= 200 and share >= .3: told.append((.3 + share / 3, f"{share:.0%} of your likes go to accounts you don't follow", f"{total:,} likes over {len(liked):,} accounts, and you follow {len(out):,} today." + (f" {strange[0][0]} leads with {strange[0][1]:,}." if strange else "")))
    if liked and total >= 200 and liked[0][1] / total >= .05: told.append((.25 + liked[0][1] / total, f"{liked[0][0]} has your likes", f"{liked[0][1]:,} of {total:,}, {liked[0][1] / total:.0%} of them all."))
    top_month = max(likes, key=lambda x: x[1], default=None)
    if top_month and len(likes) > 12 and top_month[1] >= 5 * st.median(x[1] for x in likes): told.append((.2 + min(.3, top_month[1] / total), f"{top_month[1]:,} likes in one month", f"That was {{{top_month[0]}}}. Half of your months have fewer than {st.median(x[1] for x in likes):,.0f}."))
    hearts = rows(db, "select who, count(*) from rec where source='instagram' and kind='instant' and who<>'' group by 1 order by 2 desc limit 6")
    return finish(db, "instagram", {"n": n, "talk": chat, "lens": by_month(db), "strange": strange[:8], "unfollowed": round(share, 3), "instants": hearts, "likes": likes, "like_days": len(days), "streak": streak(date.fromisoformat(d) for d, in days), "most": rows(db, "select day, count(*) from rec where source='instagram' and kind='post_like' group by 1 order by 2 desc limit 6"), "creators": top("post_like"), "stories": top("story_like"),
            "following": len(out), "followers": len(back), "mutual": len(out & back), "count": {k: count.get(k, 0) for k in ("post_like", "story_like", "comment", "story_post", "post_saved")},
            "changes": rows(db, "select day, who, text from rec where source='instagram' and kind='profile_change' order by ts"), "calls": top("call", 6),
            "comments": rows(db, "select day, who, text from rec where source='instagram' and kind='comment' and text<>'' order by ts limit 6")}, told + [(s * .9, *t) for s, *t in (talked(chat, "Instagram messages") if chat["n"] else [])])


def google(db, a):
    n, first, last = rows(db, "select count(*), min(day), max(day) from rec where source='google'")[0]
    if not n: return {"n": 0}
    each = {(k, y): c for k, y, c in db.execute("select kind, year, count(*) from rec where source='google' group by 1,2")}; years = list(range(min(y for _, y in each), max(y for _, y in each) + 1)); of = lambda k: [each.get((k, y), 0) for y in years]; total = lambda k: sum(of(k))
    top = lambda kind, col, k=10, more="": rows(db, f"select {col}, count(*) c from rec where source='google' and kind=? and {col}<>'' {more} group by lower({col}) order by c desc limit ?", kind, k); sites = Counter()
    for u, in db.execute("select url from rec where source='google' and kind='visit'"):
        u = u.split("/url?q=", 1)[-1]; host = u.split("//", 1)[-1].split("/")[0].split("?")[0].lower().removeprefix("www.")
        if "." in host and not re.search(r"(^|\.)google\.[a-z]{2,3}(\.[a-z]{2})?$", host): sites[host] += 1
    told, votes, lists = [], top("vote", "who", 8), rows(db, "select who, count(*), min(day), max(day) from rec where source='google' and kind='playlist_add' and who<>'' group by 1 order by 2 desc limit 8"); day = rows(db, "select day, count(*) from rec where source='google' and kind='search' group by 1 order by 2 desc limit 1"); dirs = [r for r in rows(db, "select who, count(distinct day), min(day), max(day) from rec where source='google' and kind='directions' and who<>'' group by lower(who) order by 2 desc limit 20") if any(c.isalpha() for c in r[0]) and r[0] not in ("Current Location", "Your location")][:8]
    if total("vote") >= 30 and votes: told.append((.3 + min(.3, votes[0][1] / total("vote")), f"You voted in {total('vote'):,} YouTube polls", f"{votes[0][1]:,} of them were from {votes[0][0]}."))
    if total("search") >= 200: d_ = rows(db, "select count(distinct day) from rec where source='google' and kind='search'")[0][0]; k = day[0][1]; u = total("search") / d_; told += [(.2 + min(.35, k / u / 40), f"{k:,} searches in one day", f"On {{{day[0][0]}}}. A day with searches usually has {u:.0f}.")] if k >= 4 * u else []
    ups, downs = total("video_like"), total("video_dislike")
    if ups + downs >= 100 and downs >= .4 * (ups + downs): told.append((.3 + downs / (ups + downs) / 3, f"{downs:,} dislikes next to {ups:,} likes", f"On YouTube you vote a video down {downs / (ups + downs):.0%} of the time you vote at all."))
    if total("comment") >= 50: y, k = max(zip(years, of("comment")), key=lambda x: x[1]); told.append((.2 + k / total("comment") / 3, f"{y} was your year of YouTube comments", f"{k:,} of the {total('comment'):,} you ever wrote."))
    return finish(db, "google", {"box": box(db), "votes": votes, "lists": lists, "routes": dirs, "comments": of("comment"), "chat": total("live_chat"), "n": n, "from": first, "to": last, "years": years, "count": {k: total(k) for k in ("search", "watch", "image_search", "image_view", "visit", "assistant", "install", "video_ad", "song", "subscribe", "vote", "directions")}, "searches": of("search"), "videos": of("watch"), "likes": of("video_like"), "dislikes": of("video_dislike"),
            "heat": rows(db, "select wd, hour, count(*) from rec where source='google' and kind='search' group by 1,2"), "often": rows(db, "select lower(trim(text)), count(distinct day), min(year), max(year) from rec where source='google' and kind='search' group by 1 order by 2 desc limit 12"),
            "first": rows(db, "select day, who, text from rec where source='google' and kind='search' order by ts, id limit 5"), "channels": top("watch", "who"),
            "again": rows(db, "select text, who, count(distinct day) c, min(year), max(year) from rec where source='google' and kind='watch' and url<>'' group by url having c>2 order by c desc limit 8"),
            "said": rows(db, "select day, who, text from rec where source='google' and kind='assistant' order by ts, id limit 5"), "sites": sites.most_common(10), "games": top("game", "who", 8), "busiest": rows(db, "select day, count(*) from rec where source='google' and kind='search' group by 1 order by 2 desc limit 6")}, told)


plain = lambda t: re.sub(r"[\W_]+", " ", re.sub(r"\(.*?\)", "", t.lower())).strip()   # the same words traced() looks for


def x(db, a):
    n = rows(db, "select count(*) from rec where source='x'")[0][0]
    if not n: return {"n": 0}
    info = dict(rows(db, "select key, value from info where key like 'x\\_%' escape '\\'")); listed = lambda k: json.loads(info.get(k, "[]"))
    get = lambda kind, extra="": rows(db, f"select day, who, text from rec where source='x' and kind=? {extra} order by ts", kind)
    likes = dict(rows(db, "select year, count(*) from rec where source='x' and kind='x_like' group by 1"))
    opens = rows(db, "select count(*), count(distinct day), min(day), max(day) from rec where source='x' and kind='device_access'")[0]
    labels, told = listed("x_labels"), []; yes, no = traced(db, labels) if labels else ([], []); posts = rows(db, "select count(*) from rec where source='x' and kind='post'")[0][0]; liked = sum(likes.values())
    if len(labels) >= 20: told.append((.35 + abs(len(no) / len(labels) - .5) / 2, f"X guessed {len(labels):,} interests, and {len(yes) / len(labels):.0%} left a trace", f"{len(yes):,} of them turn up by name in what you searched, watched, liked or asked anywhere. The other {len(no):,} don't, though a name can be worded differently."))
    if opens[0] >= 50: told.append((.25 + min(.2, opens[0] / opens[1] / 80), f"{opens[0]:,} visits, {posts + sum(1 for _ in get('repost')):,} posts", f"X logged you on {opens[1]:,} days from {{{opens[2]}}} to {{{opens[3]}}}, about {opens[0] / opens[1]:.0f} times a day. The posts are from all your years there."))
    big = spoken(db) if yes else ""; again = {t: big.count(f" {plain(t)} ") for t in yes}   # how often each guess turns up
    return finish(db, "x", {"guesses": sorted(([t, again.get(t, 0)] for t in dict.fromkeys(labels)), key=lambda g: -g[1]), "traced": yes, "untraced": no, "n": n, "posts": get("post"), "reposts": get("repost"), "names": get("profile_change"), "likes": [[y, likes.get(y, 0)] for y in range(min(likes), max(likes) + 1)] if likes else [], "liked": get("x_like", "and text<>''"),
            "chats": rows(db, "select who, count(*), min(day), max(day) from rec where source='x' and kind in ('dm_sent','dm_received') group by 1 order by 2 desc"), "grok": get("ai_prompt"), "left_out": int(info.get("x_grok_left_out", 0)),
            "following": int(info.get("x_following", 0)), "followers": int(info.get("x_follower", 0)), "opens": opens, "labels": labels, "advertisers": listed("x_advertisers")}, told)
