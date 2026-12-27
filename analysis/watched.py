"""Games, channels and songs. Every name, limit and sentence comes from the data of whoever is looking."""
import json, re, statistics as st
from collections import Counter, defaultdict
from datetime import date
from .common import local, rows
from .once import once
from .phrases import SEARCHES, distinct, enough, leads, phrases, private

fold = lambda s: "".join(x for x in s.lower() if x.isalnum())
LAUNCHER = "Google Play Games"   # listed among the games, but not one
apart = lambda a, b: (date.fromisoformat(b) - date.fromisoformat(a)).days


class Told(tuple):
    """A finding as (title, text) that still knows how much it stands out, so another page can compare it with its own."""
    size = 0.0


def ranked(told):
    """The finding that stands out most becomes the title, the others follow."""
    out = []
    for t in sorted(told, key=lambda t: -t[0]): x = Told(t[1:]); x.size = min(1, t[0]); out.append(x)
    return out


def gap(days):
    """The longest break between two days, as (length, last day before it, first day after it)."""
    d = sorted(days); return max(((apart(a, b), a, b) for a, b in zip(d, d[1:])), default=(0, d[0], d[0]))


def months(days): return dict(Counter(d[:7] for d in days))


def played(db):
    """[(start, seconds, game, year)] for every sitting that was timed. The length is the number of minutes the record begins with."""
    return [(t, int(x.split(" ")[0]) * 60, g, y) for t, x, g, y in db.execute("select ts, text, who, year from rec where kind='game' and text glob '[0-9]* min*' order by ts")]


def playtime(db):
    """{game: hours}. Discord's own total also covers sittings that are no longer in its logs, so the larger of the two counts."""
    total = defaultdict(float)
    for _, s, g, _ in played(db): total[g] += s / 3600
    for g, h, _ in json.loads((rows(db, "select value from info where key='discord_games'") or [["[]"]])[0][0]): total[g] = max(total[g], h)
    return dict(total)


def seasons(db):
    """The game each year went to: [year, game, its hours, all hours]. A year needs 20 timed hours."""
    by = defaultdict(Counter)
    for _, s, g, y in played(db): by[y][g] += s / 3600
    return [[y, *(lambda g, h: (g, round(h)))(*c.most_common(1)[0]), round(sum(c.values()))] for y, c in sorted(by.items()) if sum(c.values()) >= 20]


@once
def games(db, a):
    opened = defaultdict(set)
    for w, d in db.execute("select who, day from rec where kind='game' and who<>''"): opened[w].add(d)
    opened.pop(LAUNCHER, None)
    found = {}
    for name, x, y, won in json.loads((rows(db, "select value from info where key='google_games'") or [["[]"]])[0][0]):
        if name != LAUNCHER: found[fold(name) or name] = {"name": name, "first": x, "last": y, "days": set(), "won": won}
    for w, d in opened.items():
        g = found.setdefault(fold(w) or w, {"name": w, "first": min(d), "last": max(d), "days": set(), "won": 0}); g["name"] = w; g["days"] |= d; g["first"], g["last"] = min(g["first"], min(d)), max(g["last"], max(d))
    out = sorted(found.values(), key=lambda g: g["first"]); told, all_days = [], sum(len(g["days"]) for g in out); once = [g for g in out if g["first"] == g["last"]]
    hours, years = playtime(db), seasons(db); spent = sum(hours.values())
    phone = "" if db.execute("select 1 from rec where kind='game' and source<>'google' limit 1").fetchone() else "phone "
    if out:
        if len(out) >= 5: told.append((len(once) / len(out), f"{len(once)} of your {len(out)} {phone}games lasted one day", f"You opened {once[-1]['name']} on {{{once[-1]['first']}}} and never again." if once else ""))
        best = max(out, key=lambda g: len(g["days"])); n = len(best["days"])
        if n > 4: told.append((n / all_days + min(.3, n / 1000), f"{best['name']}, on {n} different days", f"That is {n / all_days:.0%} of all the days you opened one, from {{{best['first']}}} to {{{best['last']}}}."))
        back = [(gap(g["days"]), g) for g in out if len(g["days"]) > 4]; back = [(x, g) for x, g in back if sum(d >= x[2] for d in g["days"]) >= 3]
        if back: (n, x, y), g = max(back, key=lambda b: b[0][0]); told.append((min(1, n / 2000), f"You came back to {g['name']} after {n} days", f"You stopped on {{{x}}} and opened it again on {{{y}}}."))
    if spent >= 50:
        top = max(hours, key=hours.get); told.append((.35 + min(.4, hours[top] / spent), f"{hours[top]:,.0f} hours of {top}", f"Out of {spent:,.0f} timed hours over {len(hours):,} games. That is {spent / 24:,.0f} full days."))
        late = sum(s for t, s, *_ in played(db) if local(t) % 86400 < 5 * 3600) / 3600; timed = sum(s for _, s, *_ in played(db)) / 3600
        if timed and .15 <= late / timed: told.append((.2 + late / timed / 2, f"{late / timed:.0%} of your play time began after midnight", f"{late:,.0f} hours came from sittings that started between 00:00 and 05:00."))
        crowns = Counter(y[1] for y in years).most_common(1)
        if len(years) >= 3 and crowns[0][1] == 1: told.append((.4, f"{len(years)} years, {len(years)} favourites", f"No game stayed on top for a second year, from {years[0][1]} in {years[0][0]} to {years[-1][1]} in {years[-1][0]}."))
        elif len(years) >= 3: told.append((.3 + crowns[0][1] / len(years) / 4, f"{crowns[0][0]} was your game of the year {crowns[0][1]} times", f"Counted by hours, over the {len(years)} years with enough of them."))
    starts = Counter(g["first"][:7] for g in out).most_common(1)
    play = sorted(out, key=lambda g: (-len(g["days"]), -apart(g["first"], g["last"])))[:22]
    return {"n": len(out), "once": len(once), "won": sum(g["won"] for g in out), "spent": round(spent), "years": years, "hours": [[g, round(h, 1)] for g, h in sorted(hours.items(), key=lambda x: -x[1])[:12] if h >= 1], "month": starts[0] if starts else None, "told": ranked(told),
            "rows": [{"name": g["name"], "first": g["first"], "last": g["last"], "n": len(g["days"]), "months": months(g["days"]), "open": g["name"] in opened} for g in sorted(play, key=lambda g: g["first"])], "looked": looked(db), "bought": bought(db, out)}


def bought(db, games):
    """Games that cost money: what was bought in a store, matched to a game by its name."""
    names = sorted((g["name"] for g in games if len(fold(g["name"])) >= 4), key=len, reverse=True); out = {}
    for d, x, price in db.execute("select day, text, who from rec where kind='purchase' and text<>'' order by ts"):
        n = next((n for n in names if fold(n) in fold(x)), None)
        if n: g = out.setdefault(n, {"name": n, "n": 0, "first": d, "last": d, "items": []}); g["n"] += 1; g["last"] = d; g["items"].append([d, x[:80], price])
    return sorted(({**g, "items": g["items"][-6:]} for g in out.values()), key=lambda g: -g["n"])


def looked(db):
    """Which games get looked up, wherever they are played. The names are found in the searches and not kept in a list."""
    data = rows(db, "select day, substr(text,1,200) from topic join rec on rec.id=rec where topic='Games' and kind='search'")
    if not data: return []
    every = rows(db, SEARCHES); least = enough(len({d for d, _ in data}), .004, 3); found, whole, lead, hide = phrases(data, least), phrases(every, least), leads(every), private(db)
    c = {p: v for p, v in found.items() if len(v) >= .6 * len(whole.get(p, v)) and lead(p) >= .4 and not hide(p) and not {"game", "games", "gaming"} & set(p.split())}   # the words of the subject itself name nothing
    return [{"name": p, "first": min(found[p]), "last": max(found[p]), "n": len(found[p]), "months": months(found[p]), "open": True} for p in sorted(distinct(c, lambda p: len(c[p]), 16), key=lambda p: min(found[p]))]


@once
def channels(db, a):
    """Channels that were a habit and stopped, ones that took their place, and the same creators on other apps."""
    seen, count, end = defaultdict(set), Counter(), None
    for w, d, n in db.execute("select who, day, count(*) from rec where kind='watch' and who<>'' group by 1,2"): seen[w].add(d); count[w] += n
    if not seen: return {"n": 0}
    begin, end = min(min(v) for v in seen.values()), max(max(v) for v in seen.values()); total = sum(count.values()); usual = sorted((len(v) for v in seen.values()), reverse=True); floor = max(5, usual[min(len(usual) - 1, 150)])
    regular = [w for w, v in seen.items() if len(v) >= floor]; row = lambda w: {"name": w, "first": min(seen[w]), "last": max(seen[w]), "n": count[w], "months": months(seen[w]), "open": True}; left = []
    for w in regular:   # gone when the silence is at least twice as long as any break they took before
        quiet, before = apart(max(seen[w]), end), gap(seen[w])[0]
        if quiet >= 90 and quiet >= 2 * before: left.append({**row(w), "quiet": quiet, "before": before})
    left.sort(key=lambda r: -r["n"]); half = [w for w, v in seen.items() if len(v) >= 5 and apart(begin, min(seen[w])) > 120 and apart(min(seen[w]), end) <= 365]; told = []
    if left: b = left[0]; told.append((b["n"] / max(count.values()), f"{b['name']}: {b['n']} videos, then nothing", f"The last one was on {{{b['last']}}}. Before that, your longest break from the channel was {b['before']} days."))
    loyal = max(regular or seen, key=lambda w: len(months(seen[w]))); m, every = len(months(seen[loyal])), len({d[:7] for v in seen.values() for d in v}); told.append((m / max(1, every) * (.9 if every > 3 else .1), f"{loyal}, in {m} of {every} months", f"No other channel stayed with you as steadily. {count[loyal]} videos since {{{min(seen[loyal])}}}."))
    subs = {fold(t) for t, in db.execute("select text from rec where kind='subscribe' and text<>'' and text not like 'http%'")} - {""}; names = {fold(w) for w in seen}
    year = defaultdict(lambda: [0, 0])
    for w, y, n in db.execute("select who, year, count(*) from rec where kind='watch' and who<>'' group by 1,2"): year[y][0] += n * (fold(w) in subs); year[y][1] += n
    kept = turnover(db)
    if len(kept) >= 2:
        w = min(kept, key=lambda k: k[2] / k[1]); told.append((.35 + (1 - w[2] / w[1]) * .5, f"{w[1] - w[2]} of your top {w[1]} channels were gone a year later", f"The {w[1]} channels you watched most in {w[0]}, against the {w[1]} you watched most in {w[0] + 1}. No other pair of years changed as much."))
    return {"kept": kept, "n": len(seen), "from": begin, "to": end, "floor": floor, "told": ranked(told), "left": left[:16], "new": sorted((row(w) for w in half), key=lambda r: -r["n"])[:12], "subs": len(subs), "never": len(subs - names),
            "share": [[y, round(x / n, 4)] for y, (x, n) in sorted(year.items()) if n >= enough(total, .005, 20)] if subs else [], "everywhere": everywhere(db, count)}


def turnover(db, top=20):
    """[year, size of the top, how many of them are still in the next year's top]. Only years with data in at least nine months, so a year that began late isn't called a change."""
    by, full = defaultdict(list), dict(db.execute("select year, count(distinct month) from rec where kind='watch' and who<>'' group by 1"))
    for y, w, n in db.execute("select year, who, count(distinct day) n from rec where kind='watch' and who<>'' group by 1,2 having n>1 order by 1, 3 desc, count(*) desc, 2"): by[y].append(w)
    return [[y, top, len(set(by[y][:top]) & set(by[y + 1][:top]))] for y in sorted(by) if min(len(by[y]), len(by.get(y + 1, []))) >= top and min(full[y], full[y + 1]) >= 9]


def everywhere(db, count):
    """The same name on several apps. Watched a few times and followed or liked elsewhere, so a chance match or a friend's account rarely gets in."""
    tube, real = Counter(), {}
    for w, n in count.items(): tube[fold(w)] += n; real.setdefault(fold(w), w)
    likes, follow = Counter(), defaultdict(set)
    for w, n in db.execute("select who, count(*) from rec where source='instagram' and kind='post_like' and who<>'' group by 1"): likes[fold(w)] += n
    for s, w in db.execute("select distinct source, who from rec where kind='follow' and who<>''"): follow[fold(w)].add(s)
    out = [{"name": real[k], "watch": n, "likes": likes[k], "follow": sorted(follow[k])} for k, n in tube.items() if len(k) >= 5 and n >= 3 and (follow[k] or likes[k] >= 3)]
    return sorted(out, key=lambda r: (-(1 + bool(r["likes"]) + len(r["follow"])), -r["watch"] - r["likes"]))[:16]


@once
def songs(db, a):
    """Songs they stopped to name, and whether they went on to play them, on YouTube or Spotify. The week before is the check against luck."""
    from .music import mix, plays
    music = mix(db); extra = music.pop("told") if (music := dict(music) if music else None) else []; asked = rows(db, "select ts, day, hour, who, text from rec where kind='song' order by ts"); known = [r for r in asked if r[3]]
    saved = playlists(db)
    if not asked: return {"n": 0, "playlists": saved, "mix": music, "told": ranked(extra)}
    bare = lambda x: re.sub(r"\(.*?\)|\[.*?\]", "", x)
    played = [(t, d, fold(x), x, len(fold(bare(x)))) for t, d, x in db.execute("select ts, day, text from rec where kind in ('watch','search') and text<>'' order by ts")]; played = sorted(played + [(p.ts, p.day, (f := fold(p.who + bare(p.song))), f"{p.song} by {p.who}", len(f)) for p in plays(db)]); out, luck = [], 0
    for t, d, h, who, text in known:
        short = fold(re.sub(r"\(.*?\)|\[.*?\]|\s-\s.*|\bfeat\b.*", "", text)); band = fold(re.split(r",|&|\bfeat\b", who)[0])
        if len(short) < 4: continue
        hits = [(p[0], p[1], p[3]) for p in played if short in p[2] and (band and band in p[2] or len(short) >= 8 and len(short) >= .55 * p[4])]
        after = [p for p in hits if p[0] - t > 15]; luck += any(-7 * 86400 < p[0] - t < 0 for p in hits)   # Google itself opens a search within seconds
        out.append({"song": text, "who": who, "day": d, "hour": h, "soon": any(p[0] - t < 7 * 86400 for p in after), "days": len({p[1] for p in after} | {d}) - 1, "last": after[-1][1] if after else None, "as": after[0][2] if after else None})
    told = extra; stuck = sorted((s for s in out if s["days"]), key=lambda s: -s["days"]); times = Counter((s["song"], s["who"]) for s in out).most_common(1); hours = Counter(r[2] for r in asked); soon = sum(s["soon"] for s in out)
    if stuck: s = stuck[0]; told.append((min(1, s["days"] / 8), f"{s['song']} stuck", f"You asked what it was on {{{s['day']}}}, then came back to it on {s['days']} later days."))
    if times and times[0][1] > 1: (x, w), n = times[0]; told.append((min(1, n / 5), f"You asked for {x} {n} times", f"By {w}. No other song made you ask as often."))
    if asked: told.append((.2 + (1 - len(known) / len(asked)) / 2, f"{len(asked) - len(known)} songs Google couldn't name", f"You asked {len(asked)} times and got an answer {len(known)} times."))
    seen, best = set(), []
    for s in stuck + sorted((s for s in out if s["soon"] and not s["days"]), key=lambda s: s["day"], reverse=True):
        if (s["song"], s["who"]) not in seen: seen.add((s["song"], s["who"])); best.append(s)
    return {"mix": music, "heard": bool(plays(db)), "playlists": saved, "n": len(asked), "known": len(known), "checked": len(out), "soon": soon, "luck": luck, "told": ranked(told), "hours": [hours[h] for h in range(24)], "stuck": best[:14], "every": sorted(out, key=lambda s: s["day"])[-120:], "gone": [s for s in reversed(out) if not s["soon"] and not s["days"]][:12]}


def playlists(db):
    """How many saved videos were watched again after the day they were saved."""
    key = lambda u: (re.search(r"[?&]v=([\w-]{11})", u) or [None, None])[1]; watched, lists = defaultdict(set), defaultdict(dict)
    saved = [(w, key(u), d) for w, u, d in db.execute("select who, url, day from rec where kind='playlist_add' and url<>''") if key(u)]; want = {v for _, v, _ in saved}
    if not want: return None
    for u, d, t in db.execute("select url, day, text from rec where kind='watch' and url<>''"):
        if key(u) in want: watched[key(u)].add((d, t))
    begin = rows(db, "select min(day) from rec where kind='watch'")[0][0]
    for w, v, d in saved: lists[w][v] = d
    out = []
    for w, vs in lists.items():
        fair = {v: d for v, d in vs.items() if begin and d >= begin}   # a video saved before the history starts can't be checked
        again = {v for v, d in fair.items() if any(x > d for x, _ in watched[v])}; most = max(fair, key=lambda v: len(watched[v]), default=None)
        out.append({"name": w, "n": len(vs), "checked": len(fair), "again": len(again), "most": [next(iter(watched[most]))[1], len({d for d, _ in watched[most]})] if most and len(watched[most]) > 1 else None})
    return {"rows": sorted(out, key=lambda r: -r["n"])[:12], "n": sum(r["n"] for r in out), "checked": sum(r["checked"] for r in out), "again": sum(r["again"] for r in out)}


def met(db):
    """From following someone on Instagram to the first message in any app."""
    first = dict(rows(db, "select who, min(ts) from rec where kind in ('dm_sent','dm_received') group by 1")); out = [[w, d, (first[w] - t) / 86400] for w, t, d in rows(db, "select who, min(ts), min(day) from rec where source='instagram' and kind='follow' group by 1") if w in first]
    after = sorted((x for x in out if x[2] >= 0), key=lambda x: x[2]); return {"before": len(out) - len(after), "days": round(st.median(x[2] for x in after), 1) if after else None, "rows": [[w, d, round(n)] for w, d, n in after]}
