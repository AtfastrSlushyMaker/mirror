"""One person across every service: how it began, who waits for whom, who was closest when, and who went quiet. Private chats only, everything counted from the records."""
import math, re, statistics as st, unicodedata
from collections import Counter, defaultdict
from datetime import date, timedelta
from statistics import NormalDist
from .common import NOBODY, local, rows
from .phrases import COMMON, enough
from .watched import apart, months, ranked

HOLE = f"not in ({','.join('?' * len(NOBODY))})"
DAY = 86400
day_of = lambda t: local(t) // DAY
iso = lambda d: str(date(1970, 1, 1) + timedelta(d))


def sure(tests, level=.05):
    """The Benjamini-Hochberg method: from [(chance, item)], the items that stay believable after testing this many at once."""
    tests = sorted(tests, key=lambda t: t[0]); last = max((i for i, (p, _) in enumerate(tests, 1) if p <= level * i / len(tests)), default=0)
    return [x for _, x in tests[:last]]


def odds(z): return 1 - NormalDist().cdf(z)


def chats(db):
    """{person: [(time, mine)]} in order, {service: last message} and {person: services}."""
    out, last, uses = defaultdict(list), defaultdict(int), defaultdict(set)
    for w, t, m, s in db.execute(f"select who, ts, kind='dm_sent', source from rec where kind in ('dm_sent','dm_received') and who not like '%(group)' and who {HOLE} order by who, ts, id", NOBODY):
        out[w].append((t, m)); uses[w].add(s)
        if t > last[s]: last[s] = t
    return out, last, uses


def middle(waits):
    """The middle wait, where some waits never got an answer. (seconds, answered) pairs; an unanswered one still counts for as long as it lasted (Kaplan-Meier)."""
    if sum(a for _, a in waits) < 10: return None
    left, stay = len(waits), 1.0
    for t, answered in sorted(waits, key=lambda w: (w[0], not w[1])):
        if answered: stay *= 1 - 1 / left
        left -= 1
        if stay <= .5: return t
    return None


def waits(talk, end):
    """How long each side waited: ([they waited for you], [you waited for them]). Several messages in a row are one turn. Writing again after six silent hours means the first turn never got an answer."""
    out = [], []
    for (t, m), (u, k) in zip(talk, talk[1:]):
        if m != k or u - t > 6 * 3600: out[m].append((u - t, m != k))
    out[talk[-1][1]].append((max(0, end - talk[-1][0]), False)); return out


def silence(days, end):
    """The quiet since the last day, against this chat's own breaks: (days quiet, longest break before, usual break, chance of a break this long)."""
    gaps = [b - a for a, b in zip(days, days[1:])]; now = end - days[-1]
    return now, max(gaps), st.median(gaps), (1 + sum(g >= now for g in gaps)) / (1 + len(gaps))


def quiet_now(days, end): return end - days[-1] > 14   # shorter than this is an ordinary pause


def reigns(both):
    """Who you talked with on the most days, month by month over three months at a time, joined into stretches. both is {person: days on which both wrote}."""
    month = defaultdict(Counter)
    for w, ds in both.items():
        for d in ds: y, m = iso(d)[:7].split("-"); month[int(y) * 12 + int(m) - 1][w] += 1
    if not month: return []
    top = []
    for m in range(min(month), max(month) + 1):
        c = month[m - 1] + month[m] + month[m + 1] if m in month else Counter(); best = sorted(c.items(), key=lambda x: (-x[1], x[0]))[:1]; top.append((m, best[0][0] if best and best[0][1] >= 6 else None))
    for i in range(1, len(top) - 1):   # one month in between doesn't end a stretch
        if top[i - 1][1] == top[i + 1][1] != top[i][1]: top[i] = top[i][0], top[i - 1][1]
    out = []
    for m, w in top:
        if out and out[-1][0] == w: out[-1][2] = m
        elif w: out.append([w, m, m])
        else: out.append([None, m, m])
    name = lambda m: f"{m // 12}-{m % 12 + 1:02}"
    return [{"who": w, "from": name(a), "to": name(b), "months": b - a + 1, "days": sum(name(a) <= iso(d)[:7] <= name(b) for d in both[w])} for w, a, b in out if w]


def key(name):
    """What stays of a name without accents, fancy letters, order, repeated letters, digits and signs."""
    t = "".join(c for c in unicodedata.normalize("NFKD", name).casefold() if not unicodedata.combining(c)); parts = [re.sub(r"(.)\1+", r"\1", p) for p in re.findall(r"[^\W\d_]+", t)]
    return "".join(parts), tuple(sorted(parts))


def same(db):
    """Two names that are likely one person: the same letters once signs, accents and order are gone, long enough not to be luck, and never two people talking on one service at the same time."""
    span = defaultdict(dict); n = Counter()
    for w, s, k, a, b in db.execute(f"select who, source, count(*), min(day), max(day) from rec where who {HOLE} and who not like '%(group)' and source in ('facebook','messenger','instagram','tiktok','x','discord') and kind in ('dm_sent','dm_received','chat_sent','friend','follow','follower','story_like','instant','post_like','comment_like','call') group by 1,2", NOBODY): span[w][s] = a, b; n[w] += k
    by = defaultdict(set)
    for w in span:
        flat, parts = key(w)
        if len(flat) >= 8: by[flat].add(w); by[" ".join(parts)].add(w)
    talked = {w for w, in db.execute("select distinct who from rec where kind in ('dm_sent','dm_received')")}; out = {}
    for names in by.values():
        for a in names:
            for b in names:
                if n[a] < n[b] or (n[a] == n[b] and a >= b) or a not in talked: continue
                if any(span[a][s][0] <= span[b][s][1] and span[b][s][0] <= span[a][s][1] and {a, b} <= talked for s in span[a].keys() & span[b].keys()): continue
                out[a, b] = "the same letters" if key(a)[0] == key(b)[0] else "the same names in another order"
    seen = Counter(b for _, b in out); return [{"who": a, "as": b, "on": sorted(span[b]), "n": n[b], "why": w} for (a, b), w in sorted(out.items(), key=lambda x: -n[x[0][1]]) if seen[b] == 1]   # a name that fits two people says nothing


FIRSTS = (("friend", "Facebook friends", "source='facebook' and kind='friend'"), ("follow", "You followed them", "source in ('instagram','tiktok') and kind='follow'"), ("follower", "They followed you", "source in ('instagram','tiktok') and kind='follower'"),
          ("message", "First private message", "kind in ('dm_sent','dm_received')"), ("call", "First call", "kind in ('call','call_missed')"), ("story", "First story you liked", "kind='story_like'"), ("poke", "First poke", "kind in ('poke','poke_sent')"))


def firsts(db, talk):
    """{person: {event: day}} for everything that marks a beginning, on any service."""
    out = defaultdict(dict)
    for w, t in talk.items(): out[w]["message"] = iso(day_of(t[0][0]))
    for k, _, where in FIRSTS:
        if k == "message": continue
        for w, d in db.execute(f"select who, min(day) from rec where {where} and who {HOLE} group by 1", NOBODY): out[w][k] = d
    for w, d in db.execute("select name, min(day) from voice join rec on rec.id=voice.rec where kind='dm_received' and rec.who like '%(group)' and name<>'' group by 1"): out[w]["group"] = d
    return out


def began(db, first):
    """Which came first, being Facebook friends or talking."""
    data = [(w, f["friend"], f["message"], apart(f["friend"], f["message"])) for w, f in first.items() if "friend" in f and "message" in f]
    if len(data) < 10: return None
    after = sorted(x[3] for x in data if x[3] >= 0); return {"n": len(data), "before": len(data) - len(after), "same": sum(x == 0 for x in after), "middle": st.median(after) if after else None, "slow": [list(x) for x in sorted(data, key=lambda x: -x[3])[:8] if x[3] > 30]}


def both_ways(db, talk):
    """Reactions each way for every 100 messages, from the day both directions are in the data, and calls."""
    start = {s: max(a, b) for s, a, b in db.execute("select source, min(case when kind='reaction' then ts end), min(case when kind='reaction_got' then ts end) from rec where kind in ('reaction','reaction_got') group by 1") if a and b}; c = defaultdict(lambda: [0, 0, 0, 0])
    if not start: return {}
    since = " or ".join(f"(source='{s}' and ts>={t})" for s, t in start.items() if s.isalnum())
    for w, k, n in db.execute(f"select who, kind, count(*) from rec where kind in ('dm_sent','dm_received','reaction','reaction_got') and ({since}) and who not like '%(group)' group by 1,2"): c[w][("reaction", "dm_received", "reaction_got", "dm_sent").index(k)] = n
    return {w: v for w, v in c.items() if w in talk}


def bonds(db):
    talk, last, uses = chats(db); total = sum(map(len, talk.values()))
    if not total: return {"told": []}
    floor = enough(total, .0005, 60); big = {w: t for w, t in talk.items() if len(t) >= floor and len({m for _, m in t}) == 2}; told = []
    end = {w: max(last[s] for s in uses[w]) for w in big}; days = {w: sorted({day_of(t) for t, _ in v}) for w, v in big.items()}; both = {w: {day_of(t) for t, m in v if m} & {day_of(t) for t, m in v if not m} for w, v in talk.items()}
    shared = both_ways(db, big)   # who waits for whom
    pace = {}
    for w, t in big.items(): theirs, mine = waits(t, end[w]); pace[w] = middle(theirs), middle(mine)
    timed = [(w, a, b) for w, (a, b) in pace.items() if a and b]
    # who went quiet, against the rhythm of that chat
    quiet = {w: silence(d, day_of(end[w])) for w, d in days.items() if len(d) >= 20 and quiet_now(d, day_of(end[w]))}; gone = sorted(((w, *quiet[w]) for w in sure([(q[3], w) for w, q in quiet.items()]) if quiet[w][0] > quiet[w][1]), key=lambda x: -len(days[x[0]]))
    back = []
    for w, d in days.items():
        g = [(b - a, a, b) for a, b in zip(d, d[1:])]
        if len(g) < 20: continue
        n, a, b = max(g); before, after = sum(x <= a for x in d), sum(x >= b for x in d)
        if n >= 60 and before >= 10 and after >= 10: back.append([w, n, iso(a), iso(b), after])
    back.sort(key=lambda x: -x[1]); eras = reigns(both); held = Counter()
    for r in eras: held[r["who"]] += r["months"]
    react = {w: [round(100 * v[0] / v[1], 1), round(100 * v[2] / v[3], 1), v[0] + v[2]] for w, v in shared.items() if min(v[1], v[3]) >= 100 and v[0] + v[2] >= 20}
    call = defaultdict(lambda: [0, 0, 0, 0])
    for w, k, t, n in db.execute(f"select who, kind, text, count(*) from rec where kind in ('call','call_missed') and who not like '%(group)' and who {HOLE} group by 1,2,3", NOBODY):
        p = call[w]
        if k == "call": p[0] += n; p[1] += n * int(t.split()[0]) if t[:1].isdigit() else 0
        else: p[2 if t.startswith("You") else 3] += n
    first = firsts(db, talk); start = began(db, first)
    if len(held) > 1:
        (w, n), (v, k) = held.most_common(2); now = eras[-1]
        told.append((.45 + min(.4, n / sum(held.values()) / 2), f"{w} was your closest chat for {n} months", f"More days with messages from both of you than anyone else, counted over three months at a time. {v} comes next with {k}." + (f" Lately it's {now['who']}." if now["who"] != w else "")))
    if gone: w, n, old, usual, _ = gone[0]; told.append((.4 + min(.35, len(days[w]) / 2000), f"{w} has never been this quiet", f"Nothing in your private chat for {n:,} days. In {len(days[w]):,} days of talking, your longest break before was {old:,}."))
    if back: w, n, a, b, k = back[0]; told.append((.35 + min(.4, n / 2500), f"You and {w} found each other again after {n:,} days" if n < 730 else f"You and {w} found each other again after {n // 365} years", f"Nothing between {{{a}}} and {{{b}}}, then messages on {k:,} different days."))
    if len(close := [x for x in timed if max(x[1:]) <= DAY]) >= 4:
        lean = sorted(((math.log(a / b), w, a, b) for w, a, b in close), key=lambda x: -abs(x[0])); r, w, a, b = lean[0]; x = math.exp(abs(r))
        if x >= 2: told.append((.3 + min(.35, x / 20), f"{w} waits longer for you" if r > 0 else f"You wait longer for {w}", f"The middle wait is {span_of(a if r > 0 else b)}, against {span_of(b if r > 0 else a)} the other way around. Messages that never got an answer are counted in."))
    tests = [(2 * odds(abs(z)), w) for w, v in shared.items() if w in react for z in [lean_of(v)]]; ok = [w for w in sure(tests) if react[w][0] and react[w][1]]
    if ok:
        w = max(ok, key=lambda w: abs(math.log(react[w][0] / react[w][1]))); a, b, _ = react[w]; x = max(a, b) / min(a, b)
        if x >= 1.5: told.append((.25 + min(.35, x / 25), f"{w} reacts to you {x:.1f} times as often" if b > a else f"You react to {w} {x:.1f} times as often as they do", f"{max(a, b):g} reactions for every 100 messages, against {min(a, b):g} the other way around."))
    if start and start["n"] >= 10 and start["before"] / start["n"] > .1: told.append((.2 + start["before"] / start["n"] / 2, f"{start['before']} friends you talked to before adding them", f"Out of {start['n']} Facebook friends you have a private chat with. The first message is older than the friendship."))
    known = {w: {**f, "days": len(both.get(w, ()))} for w, f in first.items() if w in big}
    return {"told": ranked(told), "eras": eras, "quiet": [[w, n, old, usual, iso(days[w][-1])] for w, n, old, usual, _ in gone[:10]], "back": back[:10], "pace": sorted(([w, a, b, len(big[w])] for w, a, b in timed), key=lambda x: -x[3]),
            "react": sorted(([w, *v] for w, v in react.items()), key=lambda x: -x[3])[:12], "calls": sorted(([w, *v] for w, v in call.items() if sum(v) and w in first), key=lambda x: (-x[2], -x[1], -x[3] - x[4]))[:12], "began": start, "same": same(db),
            "names": [w for w, _ in sorted(big.items(), key=lambda x: -len(both[x[0]]))][:60], "first": {w: known[w] for w in sorted(known, key=lambda w: -known[w]["days"])[:20]}}


def lean_of(v):
    """How far apart two rates are, in standard errors: v is reactions given, messages they sent, reactions got, messages you sent."""
    a, n, b, m = v; p = (a + b) / (n + m); s = math.sqrt(p * (1 - p) * (1 / n + 1 / m)); return (a / n - b / m) / s if s else 0


def span_of(s): return f"{s:.0f} seconds" if s < 90 else f"{s / 60:.0f} minutes" if s < 5400 else f"{s / 3600:.0f} hours" if s < 2 * DAY else f"{s / DAY:.0f} days"


WORD = re.compile(r"[^\W\d_]{3,}")


def own_words(db, who):
    """Words that belong to this chat: used far more here than in the other chats, on several days. Log-odds with the other chats as the starting point, so rare words don't win by luck."""
    from store import ADULT
    from .relations import own_names
    here, days, rest = Counter(), defaultdict(set), Counter(); skip = COMMON | own_names(db) | {p for w in (who,) for p in re.findall(r"\w+", w.lower())}
    for d, m, t in db.execute("select day, kind='dm_sent', lower(substr(text,1,400)) from rec where who=? and kind in ('dm_sent','dm_received') and text not like '[%' and text not like '%http%'", (who,)):
        for w in set(WORD.findall(t)) - skip: here[w] += 1; days[w].add(d)
    for t, in db.execute("select lower(substr(text,1,400)) from rec where kind in ('dm_sent','dm_received') and who<>? and id % 6 = 0 and text not like '[%' and text not like '%http%'", (who,)): rest.update(set(WORD.findall(t)))
    least = enough(len(set().union(*days.values())), .01, 3) if days else 3; n, m = sum(here.values()), sum(rest.values()); every = here + rest; big = n + m; out = []
    if min(n, m) < 200: return []   # too few words to say which ones belong here
    for w, k in here.items():
        if len(days[w]) < least or ADULT.search(w): continue
        a = 500 * every[w] / big; x, y = (k + a) / (n + 500 - k - a), (rest[w] + a) / (m + 500 - rest[w] - a); z = math.log(x / y) / math.sqrt(1 / (k + a) + 1 / (rest[w] + a)); out.append((z, w, k))
    return [[w, k] for z, w, k in sorted(out, reverse=True)[:18] if z > 3]


def friend(db, who):
    """One friendship: its firsts, its shape and its own words."""
    from .groups import nicknames
    talk = [(t, m) for t, m in db.execute("select ts, kind='dm_sent' from rec where who=? and kind in ('dm_sent','dm_received') order by ts, id", (who,))]
    if not talk: return {"n": 0}
    names = [who] + [s["as"] for s in same(db) if s["who"] == who]; marks = ",".join("?" * len(names)); firsts_ = []
    for k, text, where in FIRSTS:
        d = rows(db, f"select min(day), count(*) from rec where {where} and who in ({marks})", *names)[0]
        if d[0]: firsts_.append([d[0], text, d[1] if k in ("story", "poke") and d[1] > 1 else 0])
    rooms = rows(db, "select rec.who, count(distinct day), min(day), max(day) from voice join rec on rec.id=voice.rec where name=? and kind='dm_received' and rec.who like '%(group)' group by 1 order by 2 desc", who)
    if rooms: firsts_.append([min(r[2] for r in rooms), "First time in a group together", 0])
    face = rows(db, "select min(day), count(*) from rec where who=? and kind='reaction'", who)[0]
    if face[0]: firsts_.append([face[0], "First reaction you gave", 0])
    end = rows(db, "select max(ts) from rec where kind in ('dm_sent','dm_received') and source in (select distinct source from rec where who=? and kind in ('dm_sent','dm_received'))", who)[0][0]
    days, both = sorted({day_of(t) for t, _ in talk}), {day_of(t) for t, m in talk if m} & {day_of(t) for t, m in talk if not m}; theirs, mine = waits(talk, end); gaps = [(b - a, iso(a), iso(b)) for a, b in zip(days, days[1:])]
    night = sum(local(t) % DAY < 5 * 3600 for t, _ in talk) / len(talk); usual = rows(db, "select avg(hour<5) from rec where kind in ('dm_sent','dm_received') and who not like '%(group)' and who<>?", who)[0][0]
    call = rows(db, "select sum(kind='call'), sum(kind='call_missed' and text like 'You%'), sum(kind='call_missed' and text not like 'You%') from rec where who=? and kind in ('call','call_missed')", who)[0]
    v = both_ways(db, {who: 1}).get(who); nick = nicknames(db)[0].get(who, [])
    return {"n": len(talk), "sent": sum(m for _, m in talk) / len(talk), "days": len(days), "both": len(both), "firsts": sorted(firsts_), "months": dict(Counter(iso(d)[:7] for d in both)), "first": iso(days[0]), "last": iso(days[-1]), "me": middle(theirs), "them": middle(mine), "gap": max(gaps) if gaps else None, "calls": [x or 0 for x in call], "night": night, "usual_night": usual,
            "react": [round(100 * v[0] / max(1, v[1]), 1), round(100 * v[2] / max(1, v[3]), 1)] if v and v[0] + v[2] >= 10 else None, "words": own_words(db, who), "rooms": [[r[0].removesuffix(" (group)"), r[0], r[1]] for r in rooms[:6]], "nick": [[d, n] for d, n, *_ in nick[-6:][::-1]], "as": names[1:]}
