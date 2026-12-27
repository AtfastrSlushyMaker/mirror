"""What the owner opens right after something else, on any service, against what chance would give."""
import math, statistics as st
from collections import Counter, defaultdict
from .common import DONE, HAND, NOBODY, rows
from .phrases import enough
from .watched import ranked

SOON, REST, NIGHT = 300, 1800, 5 * 3600   # moving on, the end of a sitting, and a pause long enough to be a night
TALK = ("dm_sent", "call", "reaction", "story_answer", "instant")
NAMES = {("google", "watch"): "YouTube", ("google", "live_chat"): "YouTube", ("google", "comment"): "YouTube", ("google", "video_like"): "YouTube", ("google", "video_dislike"): "YouTube", ("google", "vote"): "YouTube", ("google", "subscribe"): "YouTube", ("google", "playlist_add"): "YouTube", ("google", "video_search"): "YouTube",
         ("google", "map_search"): "Maps", ("google", "directions"): "Maps", ("google", "store_search"): "Play Store", ("google", "install"): "Play Store", ("google", "purchase"): "Play Store", ("google", "game"): "Games", ("facebook", "game"): "Games", ("discord", "game"): "Games", ("google", "ai_prompt"): "Gemini"}


SITES = (("youtube.com", "YouTube"), ("play.google.com", "Play Store"), ("google.com/maps", "Maps"), ("maps.google", "Maps"), ("facebook.com", "Facebook"), ("instagram.com", "Instagram"), ("tiktok.com", "TikTok"))


def action(source, kind, url=""):
    """The place a record happened, split into talking and looking where one app does both."""
    from .joined import service
    if n := NAMES.get((source, kind)): return n
    if kind in ("visit", "search") and url:   # a page opened from Google belongs to the site it is on
        for part, n in SITES:
            if part in url: return n
    if source in ("instagram", "tiktok", "facebook", "x") and kind in TALK: return f"{service(source)} chats"
    return service(source)


def app(x): return x.removesuffix(" chats")   # going from an app to its own chats is no surprise


def runs(db):
    """Everything the owner did, with things of the same sort in a row as one run: [action, from, to, day, count]. Google's own likes and votes happen while a video plays, so they stay inside it."""
    out, memo = [], {}
    for t, s, k, d, u in db.execute(f"select ts, source, kind, day, case when kind in ('visit','search') then substr(url,1,60) else '' end from rec where kind in {DONE + ('tiktok_watch',)} and {HAND} order by ts, id"):
        x = action(s, k, u) if u else memo.get((s, k)) or memo.setdefault((s, k), action(s, k))
        if out and out[-1][0] == x and t - out[-1][2] <= REST: out[-1][2] = t; out[-1][4] += 1
        else: out.append([x, t, t, d, 1])
    return out


def reflexes(db, a):
    from .joined import sure, wait
    r = runs(db); total = Counter(x[0] for x in r); least = enough(len(r), .002, 20); keep = {x for x, n in total.most_common(14) if n >= least}; every = len({x[3] for x in r})
    if len(keep) < 2: return {"n": 0}
    steps = [(p, q) for p, q in zip(r, r[1:]) if p[0] != q[0] and q[1] - p[2] <= SOON and p[0] in keep and q[0] in keep]
    # Chance: moving on to anything else, as often as it was opened that month. A service that didn't exist yet then can't be missed.
    month = defaultdict(Counter)
    for x in r:
        if x[0] in keep: month[x[3][:7]][x[0]] += 1
    out, pair = Counter(), Counter(); day = defaultdict(lambda: defaultdict(float)); want = Counter(); left = Counter((p[0], p[3]) for p, _ in steps); seen = defaultdict(set)
    for p, q in steps: out[p[0]] += 1; pair[p[0], q[0]] += 1; day[p[0], q[0]][p[3]] += 1; seen[p[0], q[0]].add(p[3])
    for (x, d), n in left.items():
        m = month[d[:7]]; rest = sum(m.values()) - m[x]
        for y, c in m.items():
            if y != x: e = n * c / rest; want[x, y] += e; day[x, y][d] -= e
    tests = []
    for k, n in pair.items():   # each day is one witness, so one odd evening can't make a habit
        s = math.sqrt(sum(v * v for v in day[k].values()))
        if s and n >= 10 and len(seen[k]) >= 5: tests.append(((n - want[k]) / s, k))
    real = {k: z for z, k in sure(tests)}; links = [{"a": x, "b": y, "n": n, "share": round(n / out[x], 4), "want": round(want[x, y] / out[x], 4), "z": round(real.get((x, y), 0), 1), "days": len(seen[x, y])} for (x, y), n in pair.most_common()]
    strong = sorted((l for l in links if l["z"] and app(l["a"]) != app(l["b"]) and l["n"] >= max(10, least / 4) and l["share"] >= 1.15 * l["want"]), key=lambda l: -(l["share"] - l["want"]) * math.sqrt(l["n"])); gaps = defaultdict(list)
    for p, q in zip(r, r[1:]):
        if p[0] != q[0] and q[1] - p[2] <= REST: gaps[p[0]].append(q[1] - p[2])
    ends, starts, stops, last = Counter(), Counter(), Counter(), defaultdict(Counter); morning = defaultdict(Counter); nights = 0
    for p, q in zip(r, r[1:]):
        g = q[1] - p[2]
        if g > REST: ends[p[0]] += 1
        if g >= NIGHT: nights += 1; starts[q[0]] += 1; stops[p[0]] += 1; morning[q[3][:4]][q[0]] += 1; last[p[3][:4]][p[0]] += 1
    # A year with one service has nothing to compare.
    full = [y for y in sorted(morning) if sum(morning[y].values()) >= 60 and all(max(by[y].values(), default=0) < .95 * sum(by[y].values()) for by in (morning, last))]; now = full[-1] if full else None
    chains = triples(r, keep, pair, out); told = []
    nodes = [{"name": x, "n": total[x], "out": out[x], "end": round(ends[x] / total[x], 3), "gap": st.median(gaps[x]) if len(gaps[x]) >= 10 else None} for x in sorted(keep, key=lambda x: -total[x])]
    if strong:
        s = strong[0]; told.append((.7, f"{s['a']}, then {s['b']}", f"When you leave {s['a']} for something else within five minutes, it's {s['b']} {s['share']:.0%} of the time. Going by how much you use everything, it would be {s['want']:.0%}."))
        two = [(l, m) for l in strong for m in links if m["a"] == l["b"] and m["b"] == l["a"] and l["n"] > m["n"] and l["share"] > 2 * m["share"]]
        if two: l, m = two[0]; told.append((.4, f"{l['a']} to {l['b']}, rarely back", f"{l['share']:.0%} of the times you leave {l['a']} within five minutes, against {m['share']:.0%} the other way."))
    if now:
        m, n = morning[now].most_common(1)[0]; k = sum(morning[now].values()); told.append((.55, f"Your day opens with {m}", f"It was the first thing after a pause of five hours or more on {n / k:.0%} of {k:,} times in {now}."))
        e, n = last[now].most_common(1)[0]; k = sum(last[now].values())
        if e != m and k: told.append((.45, f"And closes with {e}", f"The last thing before a pause that long, {n / k:.0%} of the time in {now}."))
    if chains: c = chains[0]; told.append((.5, f"{c['path'][0]}, {c['path'][1]}, {c['path'][2]}", f"You went through these three in a row {c['n']:,} times, {c['lift']:.1f} times what the single steps would give."))
    end = [x for x in nodes if x["n"] >= 3 * least]; usual = sum(ends[x] for x in keep) / max(1, sum(total[x] for x in keep))
    if len(end) > 2 and (e := max(end, key=lambda x: x["end"]))["end"] > 1.25 * usual: told.append((.35, f"{e['name']} is where you stop", f"{e['end']:.0%} of the times you open it, nothing else follows for half an hour. Across everything it's {usual:.0%}." + (" Only the start of a video is recorded, so a long one looks like a stop too." if e["name"] in ("YouTube", "TikTok") else "")))
    pull = people(db)
    if pull: p = pull[0]; told.append((.6, f"You look things up after {p['who']} writes", f"In the ten minutes after a new message from them you searched or watched something {p['share']:.0%} of the time. After anyone else's in the same months it's {p['want']:.0%}. It doesn't say the message was the reason."))
    return {"n": len(steps), "days": every, "nodes": nodes, "links": links, "strong": strong[:12], "chains": chains, "years": changed(steps, strong, keep), "nights": nights, "first": {"years": full, "rows": shares(morning, full)}, "last": {"years": full, "rows": shares(last, full)}, "people": pull, "late": late(db), "told": ranked(told)}


def late(db):
    """Services whose main record starts long after the rest of them, so earlier years can't be compared."""
    kinds, out = defaultdict(list), []
    for s, k, n, d in db.execute(f"select source, kind, count(*), min(day) from rec where kind in {DONE + ('tiktok_watch',)} group by 1,2"): kinds[app(action(s, k))].append((n, d))
    every = sum(n for v in kinds.values() for n, _ in v)
    for x, v in kinds.items():
        n, d = max(v); begin = min(i[1] for i in v)
        if n >= .03 * every and n > .5 * sum(i[0] for i in v) and int(d[:4]) - int(begin[:4]) >= 1: out.append([x, d])
    return sorted(out, key=lambda r: r[1])


def shares(by, years):
    """What came first or last, as a share of each year."""
    top = Counter()
    for y in years:
        k = sum(by[y].values()) or 1
        for x, n in by[y].items(): top[x] = max(top[x], n / k)
    return [[x, [round(by[y][x] / (sum(by[y].values()) or 1), 3) for y in years]] for x, m in top.most_common(8) if m >= .05]


def triples(r, keep, pair, out):
    """Three different things in a row, against what the two single steps already explain."""
    from .joined import sure
    c, days = Counter(), defaultdict(set)
    for p, q, s in zip(r, r[1:], r[2:]):
        if len({p[0], q[0], s[0]}) == 3 and q[1] - p[2] <= SOON and s[1] - q[2] <= SOON and {p[0], q[0], s[0]} <= keep: c[p[0], q[0], s[0]] += 1; days[p[0], q[0], s[0]].add(p[3])
    mid = Counter()
    for (x, y, _), n in c.items(): mid[x, y] += n
    after = Counter(); [after.update({(y, z): n}) for (_, y, z), n in c.items()]; tests = []
    for (x, y, z), n in c.items():
        free = sum(k for (b, e), k in after.items() if b == y and e != x); e = mid[x, y] * after[y, z] / free if free else 0
        if len(days[x, y, z]) >= 8 and e: tests.append(((n - e) / math.sqrt(e), (x, y, z), n, n / e))
    return [{"path": k, "n": n, "days": len(days[k]), "lift": round(l, 2)} for _, k, n, l in sorted(sure(tests), key=lambda t: -(t[2] * math.log(max(1.0001, t[3])))) if l >= 1.15][:6]


def changed(steps, strong, keep):
    """The strongest habits, year by year."""
    out, by = Counter(), Counter()
    for p, q in steps: y = p[3][:4]; out[p[0], y] += 1; by[p[0], q[0], y] += 1
    years = sorted({y for _, y in out}); return {"years": years, "rows": [[l["a"], l["b"], [round(by[l["a"], l["b"], y] / out[l["a"], y], 3) if out[l["a"], y] >= 30 else None for y in years]] for l in strong[:5]]}


def people(db):
    """After whose messages a search or a video follows, compared with other people's messages in the same month. Only the first message after ten quiet minutes counts, and only one-to-one chats."""
    from .joined import sure
    looks = [t for t, in db.execute("select ts from rec where kind in ('search','video_search','ai_search','map_search','watch') order by ts")]
    if not looks: return []
    last, i, moments = {}, 0, []
    for t, w, d, mine in db.execute(f"select ts, who, day, kind='dm_sent' from rec where kind in ('dm_received','dm_sent') and who not like '%(group)' and who not in {NOBODY} order by ts, id"):
        fresh = not mine and t - last.get(w, 0) > 600; last[w] = t
        if fresh and looks[0] <= t <= looks[-1]:
            while i < len(looks) and looks[i] <= t: i += 1
            moments.append((w, d, i < len(looks) and looks[i] - t <= 600))
    month = defaultdict(lambda: [0, 0]); one = defaultdict(lambda: [0, 0])
    for w, d, hit in moments: m = d[:7]; month[m][0] += hit; month[m][1] += 1; one[w, m][0] += hit; one[w, m][1] += 1
    n, k, want, day = Counter(), Counter(), Counter(), defaultdict(lambda: defaultdict(float))
    for w, d, hit in moments:
        m = d[:7]; h, c = month[m][0] - one[w, m][0], month[m][1] - one[w, m][1]
        if c < 5: continue
        n[w] += 1; k[w] += hit; want[w] += h / c; day[w][d] += hit - h / c
    least = enough(len(moments), .003, 30); tests = [((k[w] - want[w]) / s, w) for w in n if n[w] >= least and (s := math.sqrt(sum(v * v for v in day[w].values())))]
    return [{"who": w, "n": n[w], "share": round(k[w] / n[w], 3), "want": round(want[w] / n[w], 3)} for _, w in sorted(sure(tests), key=lambda t: want[t[1]] / n[t[1]] - k[t[1]] / n[t[1]]) if k[w] / n[w] > 1.1 * want[w] / n[w]][:8]
