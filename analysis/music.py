"""What was played on Spotify, by itself and next to everything else. No artist, style or taste is known beforehand: every name and every link comes from the plays and the other services of whoever is looking."""
import math, re, statistics as st
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict, namedtuple
from datetime import date, timedelta
from .bonds import odds, sure
from .common import NOBODY, local, rows
from .once import once
from .phrases import enough
from .signs import long
from .watched import apart, fold, gap, months, ranked

Play = namedtuple("Play", "ts day who song url seconds album picked finished shuffle device country")
PAUSE, WEEK, AWAY = 600, 7, 180   # seconds without music that end a sitting, days an obsession is counted over, and days of silence before something counts as left
ENDS = re.compile(r"(?:\s*-\s*topic|vevo|\s*official(?:\s+(?:channel|music))?|\s*tv)$", re.I)   # what YouTube and labels hang on an artist's name
bare = lambda x: re.sub(r"\(.*?\)|\[.*?\]|\s-\s.*|\b(?:feat|ft)\b.*", "", x, flags=re.I).strip()   # a song without its version and its guests


@once
def plays(db, a=None):
    """Every song that was really heard, oldest first."""
    return [Play(*r) for r in db.execute("select ts, day, who, text, url, coalesce(seconds,0), coalesce(album,''), picked, finished, shuffle, coalesce(device,''), coalesce(country,'') from rec left join play on play.rec=rec.id where kind='listen' and who<>'' order by ts, id")]


def by(items, key, value=lambda p: 1):
    c = Counter()
    for p in items: c[key(p)] += value(p)
    return c


def sittings(ps):
    """Music without a pause of ten minutes, as [from, to, plays]."""
    out = []
    for p in ps:
        if out and p.ts - out[-1][1] <= PAUSE: out[-1][1] = max(out[-1][1], p.ts + p.seconds); out[-1][2].append(p)
        else: out.append([p.ts, p.ts + p.seconds, [p]])
    return out


def stuck(ps):
    """The week each song was played the most, for the songs that had such a week: [song, artist, first day, times, all times, last day]."""
    at, out = defaultdict(list), []
    for p in ps: at[p.who, p.song].append(p)
    for (who, song), v in at.items():
        if len(v) < 8: continue
        t = [p.ts for p in v]; n, i = max((bisect_left(t, x + WEEK * 86400) - i, -i) for i, x in enumerate(t)); i = -i
        if n >= 8: out.append([song, who, v[i].day, n, len(v), v[-1].day])
    return sorted(out, key=lambda r: (-r[3], -r[4]))


def left(days, end):
    """Artists that were a habit and have been silent at least twice as long as ever before."""
    out = []; floor = max(8, sorted(map(len, days.values()), reverse=True)[:40][-1])
    for w, v in days.items():
        if len(v) < floor: continue
        quiet, before = apart(max(v), end), gap(v)[0]
        if quiet >= AWAY and quiet >= 2 * before: out.append({"name": w, "first": min(v), "last": max(v), "n": len(v), "months": months(v), "quiet": quiet, "before": before})
    return sorted(out, key=lambda r: -r["n"])


def night(days, late):
    """[(how sure, artist, days, days after midnight, expected)] for the artists heard between midnight and 05:00 more than the others. A day counts once however many songs it had."""
    p = sum(map(len, late.values())) / max(1, sum(map(len, days.values()))); tests = []
    if not 0 < p < 1: return []
    for w, v in days.items():
        if len(v) >= 20: z = (len(late.get(w, ())) - len(v) * p) / math.sqrt(len(v) * p * (1 - p)); tests.append((odds(z), (w, len(v), len(late.get(w, ())), round(len(v) * p), z)))
    return [t for t in sure(tests) if t[2] >= 1.3 * t[3] and t[2] >= 8]


def spotify(db, a):
    from .beside import finish
    ps = plays(db); talk = rows(db, "select who, count(*), count(distinct day), sum(coalesce(seconds,0)) from rec left join play on play.rec=rec.id where kind='podcast' and who<>'' group by 1 order by 4 desc limit 8")
    if not ps: return finish(db, "spotify", {"n": 0, "podcasts": [[w, n, d, round(s / 3600, 1)] for w, n, d, s in talk]}, [])
    end, begin, hours, days, late, songs = ps[-1].day, ps[0].day, by(ps, lambda p: p.who, lambda p: p.seconds / 3600), defaultdict(set), defaultdict(set), Counter((p.song, p.who) for p in ps); told = []; spent = sum(hours.values())
    for p in ps:
        days[p.who].add(p.day)
        if local(p.ts) % 86400 < 5 * 3600: late[p.who].add(p.day)
    first = {}
    for p in ps: first.setdefault(p.who, p.day)
    line = defaultdict(Counter)
    for p in ps: line[p.day[:7]][p.who] += p.seconds / 3600
    a_, b_ = (int(x[:4]) * 12 + int(x[5:7]) - 1 for x in (begin, end)); span_ = [f"{m // 12}-{m % 12 + 1:02}" for m in range(a_, b_ + 1)]
    calendar = [[m, round(sum(line[m].values()), 2), [[w, round(h, 2)] for w, h in line[m].most_common(3)]] for m in span_]
    years = []
    for y in sorted({p.day[:4] for p in ps}):
        own = [p for p in ps if p.day[:4] == y]; h = by(own, lambda p: p.who, lambda p: p.seconds / 3600)
        if sum(h.values()) < 5: continue
        (w, n), song = h.most_common(1)[0], Counter((p.song, p.who) for p in own).most_common(1)[0]; new = sum(v for x, v in h.items() if first[x][:4] == y)
        years.append({"year": int(y), "who": w, "hours": round(n, 1), "all": round(sum(h.values()), 1), "song": [*song[0], song[1]], "new": round(new / sum(h.values()), 3), "artists": len(h)})
    on, gone, dark = stuck(ps), left(days, end), night(days, late); skipped = by(db.execute("select who from rec where kind='song_skipped'"), lambda r: r[0]); heard = by(ps, lambda p: p.who); cut, kept = sum(skipped.values()), len(ps)
    w, n = hours.most_common(1)[0]; many = sum(x == w for _, x in songs)
    if n >= 5 and len(days[w]) > 1: told.append((.4 + min(.35, n / spent * 2), f"{n:,.0f} hours of {w}", f"That is {n / spent:.0%} of the {spent:,.0f} hours of music you played, spread over {len(days[w]):,} days and " + (f"{many:,} different songs." if many > 1 else "a single song.")))
    if on: s = on[0]; told.append((.45 + min(.4, s[3] / 150), f"{s[0]}, {s[3]} times in a week", f"By {s[1]}, in the week from {{{s[2]}}}. " + (f"You played it {s[4]:,} times in all, the last one on {{{s[5]}}}." if s[4] > s[3] else "Then you never played it again.")))
    if gone: g = gone[0]; told.append((.35 + min(.35, g["n"] / 400), f"{g['name']}: {g['n']} days of it, then nothing", f"The last one was on {{{g['last']}}}. Before that, the longest you went without was {g['before']} days."))
    fresh = [y for y in years[1:] if y["all"] >= 20]
    if len(fresh) >= 3 and (hi := max(fresh, key=lambda y: y["new"]))["new"] - fresh[-1]["new"] >= .2: told.append((.4 + (hi["new"] - fresh[-1]["new"]) / 3, f"In {fresh[-1]['year']} you mostly stayed with what you know", f"{fresh[-1]['new']:.0%} of your music came from artists you hadn't played before that year. In {hi['year']} it was {hi['new']:.0%}."))
    crown, k = Counter(y["who"] for y in years).most_common(1)[0] if years else ("", 0)
    if len(years) >= 3 and (k == 1 or k >= 3):
        told.append((.4 + (.2 if k == 1 else k / len(years) / 4), f"{len(years)} years, {len(years)} favourite artists" if k == 1 else f"{crown} was your artist of the year {k} times", f"Nobody stayed on top for a second year, from {years[0]['who']} in {years[0]['year']} to {years[-1]['who']} in {years[-1]['year']}." if k == 1 else f"Counted by hours, over the {len(years)} years with enough music in them."))
    if dark: w, n, k, want, _ = max(dark, key=lambda t: t[2] / t[3] * math.sqrt(t[2])); told.append((.35 + min(.4, k / want / 8), f"After midnight it's {w}", f"You played them on {n:,} days, and on {k} of those between midnight and 05:00. An artist you play that often would usually have {want}."))
    if cut and cut + kept >= 500: told.append((.25 + abs(cut / (cut + kept) - .3) / 1.5, f"You skip {cut / (cut + kept):.0%} of what comes on", f"{cut:,} songs were cut off within 30 seconds, next to {kept:,} that you heard for longer."))
    runs = sorted(sittings(ps), key=lambda s: s[0] - s[1])[:6]; marathon = [[s[2][0].day, round((s[1] - s[0]) / 3600, 1), len(s[2]), by(s[2], lambda p: p.who, lambda p: p.seconds).most_common(1)[0][0]] for s in runs]
    if marathon and marathon[0][1] >= 4: m = marathon[0]; told.append((.3 + min(.35, m[1] / 40), f"{m[1]:g} hours of music without a break", f"From {{{m[0]}}}: {m[2]} songs in a row, most of them by {m[3]}. It may have played on without you."))
    rate = lambda w: skipped[w] / (skipped[w] + heard[w]); often = [w for w in heard if heard[w] + skipped[w] >= enough(cut + kept, .003, 30)]; sort = sorted(often, key=rate); known = [p for p in ps if p.picked is not None]; ended = [p for p in ps if p.finished is not None]
    where = defaultdict(lambda: [set(), 0, Counter()])
    for p in ps:
        if p.country and p.country != "ZZ": x = where[p.country]; x[0].add(p.day); x[1] += p.seconds / 3600; x[2][p.who] += 1
    lands = sorted(([c, len(d), round(h, 1), w.most_common(1)[0][0], min(d), max(d)] for c, (d, h, w) in where.items() if len(d) >= 2), key=lambda x: -x[1]); tools = defaultdict(Counter)
    for p in ps: tools[p.device or "Other"][int(p.day[:4])] += p.seconds / 3600
    tools = dict(sorted(tools.items(), key=lambda x: -sum(x[1].values()))[:6]); span = sorted({y for c in tools.values() for y in c})
    faithful = sorted(({"name": w, "first": min(v), "last": max(v), "n": len(v), "months": months(v)} for w, v in days.items()), key=lambda r: -r["n"])[:16]
    return finish(db, "spotify", {"n": kept, "hours": round(spent), "artists": len(days), "songs": len(songs), "days": len({p.day for p in ps}), "from": begin, "to": end, "skips": cut, "picked": sum(p.picked for p in known) / len(known) if len(known) > kept / 2 else None, "finished": sum(p.finished for p in ended) / len(ended) if len(ended) > kept / 2 else None, "months": calendar, "mix": {k: v for k, v in (mix(db) or {}).items() if k != "told"} or None, "years": years,
        "top": [[w, round(h, 1), len(days[w])] for w, h in hours.most_common(14)], "tracks": [[s, w, n] for (s, w), n in songs.most_common(14)], "stuck": on[:12], "faithful": sorted(faithful, key=lambda r: r["first"]), "left": gone[:12], "night": [[w, k, want] for w, _, k, want, _ in sorted(dark, key=lambda t: -t[2] / t[3])[:8]],
        "skipped": {"most": [[w, round(rate(w), 3)] for w in sort[::-1][:6]], "least": [[w, round(rate(w), 3)] for w in sort[:6]], "all": round(cut / (cut + kept), 3)} if len(often) >= 12 and cut else None, "marathon": marathon, "lands": lands[1:7], "home": lands[0][0] if lands else None, "devices": {"years": span, "rows": [[n, [round(c[y], 1) for y in span]] for n, c in tools.items()]},
        "heat": rows(db, "select wd, hour, count(*) from rec where kind='listen' group by 1,2"), "podcasts": [[w, n, d, round(s / 3600, 1)] for w, n, d, s in talk]}, told)


# Long enough to mean one thing. In Chinese, Japanese and Korean two signs already make a name.
clear = lambda k: len(k) >= (2 if any(ord(c) > 0x2e80 for c in k) else 4)
MUSIC = re.compile(r"lyrics|paroles|letra|testo|liedtext|songtext|tekst|sözleri|текст|песн|كلمات|اغنية|أغنية|歌詞|歌词|가사|album|song|concert|tour\b|discography")   # what people add to a name when they mean the music


def artists(ps):
    """{folded name: the name}, for names long enough not to be found by accident."""
    out = {}
    for p in ps: out.setdefault(fold(p.who), p.who)
    return {k: w for k, w in out.items() if clear(k)}


def seen(db, ps):
    """[(ts, day, artist, how, words)] for every sign of an artist outside Spotify. Many artists are called after ordinary words, so a name alone isn't enough: a video has to be on their channel or start with 'name -', and a search has to be just the name, name a song of theirs too, or say it is about music."""
    known, songs, out = artists(ps), defaultdict(set), []; split = lambda t: re.findall(r"[^\W_]+", t.lower())
    for p in ps:
        if clear(x := fold(bare(p.song))): songs[p.who].add(x)
    first = defaultdict(list)
    for k, w in known.items():
        ws = split(w)
        if ws: first[ws[0]].append((ws, w))
    for t, d, who, text in db.execute("select ts, day, who, text from rec where kind='watch' order by ts"):
        w = known.get(fold(ENDS.sub("", who.strip()))) or (known.get(fold(re.split(r",|&|\bx\b|\bfeat\b|\bft\b", text.split(" - ", 1)[0], flags=re.I)[0])) if " - " in text else None)
        if w: out.append((t, d, w, "video", text))
    for t, d, k, who, text in db.execute("select ts, day, kind, who, substr(text,1,120) from rec where kind in ('search','video_search','song') and text not like 'http%' order by ts"):
        if k == "song":
            if w := known.get(fold(re.split(r",|&|\bfeat\b", who)[0])): out.append((t, d, w, "asked", text))
            continue
        ws = split(text); f = "".join(ws)
        for i, x in enumerate(ws):
            for name, w in first.get(x, ()):
                if ws[i:i + len(name)] != name: continue
                rest = f.replace("".join(name), "", 1)
                if not rest or any(s in rest for s in songs[w]) or MUSIC.search(rest): out.append((t, d, w, "search", text)); break
            else: continue
            break
    return out


def found(db, ps, marks):
    """Artists that became a habit and had left a trace somewhere else in the month before the first play. Those already there when Spotify's history begins can't be told."""
    first, days = {}, defaultdict(set); trace = defaultdict(list)
    for p in ps: first.setdefault(p.who, p); days[p.who].add(p.day)
    for m in marks: trace[m[2]].append(m)
    since = ps[0].ts + 60 * 86400; new = [w for w, p in first.items() if p.ts >= since and len(days[w]) >= 5]; out = []
    for w in new:
        before = [m for m in trace[w] if 0 <= first[w].ts - m[0] <= 30 * 86400]
        if before: m = before[0]; out.append({"who": w, "how": m[3], "text": m[4][:120], "day": m[1], "first": first[w].day, "song": first[w].song, "wait": first[w].ts - m[0], "days": len(days[w])})
    after = sum(any(0 < m[0] - first[w].ts <= 30 * 86400 for m in trace[w]) for w in new)
    return {"of": len(new), "n": len(out), "after": after, "ways": Counter(x["how"] for x in out).most_common(), "rows": sorted(out, key=lambda x: -x["days"])[:9]} if len(new) >= 10 else None


def pairs(db, ps):
    """Artists that turn up on the same days as a person, a game or a subject more than chance allows. Only days with music count, month by month, so that neither a musical summer nor a new friend makes a link by itself, and it has to hold in several months."""
    from .graph import together
    music = {p.day for p in ps}; days = defaultdict(set); month = lambda ds: (lambda o: [o[d[:7]].add(d) for d in ds] and o)(defaultdict(set)); every = Counter(d[:7] for d in music)
    for p in ps: days[p.who].add(p.day)
    mine = {w: v for w, v in sorted(days.items(), key=lambda x: -len(x[1]))[:40] if len(v) >= 20}; other = defaultdict(set)
    for k, w, d in db.execute(f"select distinct case kind when 'game' then 'game' else 'person' end, who, day from rec where kind in ('dm_sent','game') and who not in {NOBODY}"):
        if d in music: other[k, w].add(d)
    for t, d in db.execute("select topic, day from topic join rec on rec.id=rec where kind in ('search','ai_prompt','watch','video_search') and topic<>'Listening to music' group by 1,2 having count(*)>=3"):
        if d in music: other["topic", t].add(d)
    tests, keep = [], {k: [x for x, v in sorted(((x, v) for x, v in other.items() if x[0] == k and len(v) >= 20), key=lambda x: -len(x[1]))[:n]] for k, n in (("person", 20), ("game", 10), ("topic", 16))}; mm = {w: month(v) for w, v in mine.items()}; oo = {x: month(other[x]) for v in keep.values() for x in v}
    for w, m in mm.items():
        for x, o in oo.items():
            both, want, z = together(m, o, every)
            if both < 8: tests.append((1, None)); continue
            held = sum(len(m[k] & o[k]) > len(m[k]) * len(o[k]) / every[k] for k in m.keys() & o.keys()); tests.append((odds(z), (w, *x, both, round(want), held, z)))
    good = [t for t in sure(tests) if t and t[3] >= 1.25 * t[4] and t[5] >= 3]; out, used = [], Counter()
    for t in sorted(good, key=lambda t: -t[6]):
        if used[t[0]] < 2 and used[t[1:3]] < 2: used[t[0]] += 1; used[t[1:3]] += 1; out.append({"who": t[0], "kind": t[1], "with": t[2], "both": t[3], "want": t[4]})
    return {"rows": out[:10], "tried": len(tests)}


def overlap(a, b):
    """Seconds two sorted lists of (from, to) have in common, and the parts of the second list that touch the first."""
    out, i = 0, 0
    for x, y in a:
        while i and b[i - 1][1] > x: i -= 1
        while i < len(b) and b[i][1] <= x: i += 1
        j = i
        while j < len(b) and b[j][0] < y: out += min(y, b[j][1]) - max(x, b[j][0]); j += 1
    return out


def during(db, ps):
    """How much of each game, and of the calls, had music on, and by whom."""
    from .discord import merged
    from .meanwhile import spans
    sound = merged([(p.ts, p.ts + p.seconds) for p in ps if p.seconds]); lo, hi = ps[0].ts, ps[-1].ts; out = []
    for (what, who), v in spans(db).items():
        v = [s for s in v if lo <= s[0] <= hi]; whole = sum(b - a for a, b in v)
        if whole < 20 * 3600 or what in ("with", "music"): continue
        t = [p.ts for p in ps]; c = Counter()
        for a, b in v:
            for p in ps[bisect_left(t, a):bisect_right(t, b)]: c[p.who] += p.seconds
        both = overlap(v, sound); out.append({"what": what, "who": who, "hours": round(whole / 3600), "music": round(both / whole, 3), "artist": c.most_common(1)[0][0] if c and both > 3600 else None})
    return sorted(out, key=lambda r: (r["who"] is not None, -r["hours"]))


def asleep(db, ps):
    """Nights when the music played on after the last thing the owner touched."""
    from .rest import quiet
    from .signs import iso, minutes
    nights = quiet(minutes(db)); at = [local(p.ts) // 60 for p in ps]; out, who = [], Counter()
    for d, n in nights.items():
        s, e = n[7], n[8]; mine = []; last = s
        for p, t in zip(ps[bisect_right(at, s):bisect_left(at, e)], at[bisect_right(at, s):bisect_left(at, e)]):
            if t - last > PAUSE // 60: break
            mine.append(p); last = t + p.seconds // 60
        if mine and last - s >= 10: out.append((min(last, e) - s, iso(d), mine[0].who, mine[0].song)); who[mine[0].who] += 1
    if len(out) < 10: return None
    m = max(out); return {"n": len(out), "of": len(nights), "usual": round(st.median(x[0] for x in out)), "longest": [m[1], m[0], m[2], m[3]], "who": who.most_common(6)}


def places(marks, ps):
    """[year, music videos, songs on Spotify], for the years that have both histories."""
    tube, own = Counter(m[1][:4] for m in marks if m[3] == "video"), Counter(p.day[:4] for p in ps); ys = sorted(set(tube) | set(own)); return [[int(y), tube[y], own[y]] for y in ys] if len(ys) > 1 and sum(tube.values()) >= 50 else []


@once
def mix(db, a=None):
    """What the music has to do with the rest of the data."""
    ps = plays(db)
    if len(ps) < 50: return None
    marks = seen(db, ps); f, p, d, s, w = found(db, ps, marks), pairs(db, ps), during(db, ps), asleep(db, ps), places(marks, ps); told = []
    if not (f and f["n"] or p["tried"] or any(r["music"] for r in d) or s or w): return None   # nothing else is connected, or it never overlaps
    verb = {"person": "you wrote to them", "game": "you played it", "topic": "you looked it up"}
    if p["rows"]:
        for kind in ("person", "game", "topic"):
            if r := next((r for r in p["rows"] if r["kind"] == kind), None): other = r["with"].removesuffix(" (group)"); told.append((.5 + min(.35, (r["both"] / max(1, r["want"]) - 1) / 2) - (.1 if kind == "topic" else 0), f"{r['who']} and {other} go together", f"You played {r['who']} on {r['both']} of the days {verb[kind]}. Your other days with music in the same months would give about {r['want']}."))
    if f and f["n"] >= 10 and f["n"] >= 1.5 * f["after"]: x = f["rows"][0]; told.append((.4 + min(.3, f["n"] / f["of"]), f"{f['n']} of your artists left a trace before you played them", f"Of the {f['of']} artists that came later and stayed for five days or more, you had searched, watched or asked for these in the month before. {x['who']} came up on {{{x['day']}}}, and you first played them on {{{x['first']}}}."))
    games = [r for r in d if r["what"] == "game" and r["music"] > 0]
    if len(games) > 1:
        hi, lo = max(games, key=lambda r: r["music"]), min(games, key=lambda r: r["music"])
        if hi["music"] >= .15 and hi["music"] >= 1.5 * lo["music"]: told.append((.4 + min(.3, hi["music"] / 2), f"{hi['who']} is the game you play to music", f"Music was on for {hi['music']:.0%} of your {hi['hours']:,} timed hours" + (f", mostly {hi['artist']}" if hi["artist"] else "") + f". For {lo['who']} it was {lo['music']:.0%}."))
    if s and s["n"] >= enough(s["of"], .02, 10): told.append((.35 + min(.35, s["n"] / max(1, s["of"]) * 2), f"On {s['n']:,} nights the music outlasted you", f"It played on for {long(s['usual'] / 60)} or so after the last thing you touched. The longest was {long(s['longest'][1] / 60)}, on {{{s['longest'][0]}}}."))
    if len(w) > 2:
        tip = [y for y, t, o in w if t + o >= 100]; share = {y: o / (t + o) for y, t, o in w if t + o >= 100}
        if len(tip) > 2 and (rise := max(tip, key=share.get)) != (low := min(tip, key=share.get)) and share[rise] - share[low] > .3: told.append((.35 + (share[rise] - share[low]) / 4, f"Your music moved {'from YouTube to Spotify' if low < rise else 'from Spotify to YouTube'}", f"Of the songs and music videos you played in {low}, {share[low]:.0%} were on Spotify. In {rise} it was {share[rise]:.0%}."))
    return {"found": f, "pairs": p, "during": d, "asleep": s, "places": w, "told": told}
