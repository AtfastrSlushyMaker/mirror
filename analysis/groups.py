"""Group chats: who carries them, who answers you, who laughs at what, and when the same people move to a new chat. Everything is counted from the messages."""
import re
from bisect import bisect_left, bisect_right
from collections import Counter, defaultdict
from math import sqrt
from .bonds import odds, sure
from .common import NOBODY, rows
from .phrases import enough
from .watched import gap, months, ranked

LAUGH = "('😆','😂','🤣','😹','😅')"
SOON = 300   # someone speaking within this many seconds after you counts as an answer
NICK = re.compile(r"(?:set|changed) (?:the nickname for (.+?)|(your)(?: own)? nickname|(?:his|her|their) own nickname) to (.+?)\.?$", re.S)
short = lambda g: g.removesuffix(" (group)")
brief = lambda g: g if len(g := short(g)) <= 44 else g[:42].rstrip() + "…"   # for sentences


def alike(a, b):
    """How much two chats are the same people talking the same amount, from 0 to 1."""
    return sum(n * b[k] for k, n in a.items()) / (sqrt(sum(n * n for n in a.values())) * sqrt(sum(n * n for n in b.values())) or 1)


def moves(talk, first, last):
    """Chats that are one circle of friends under different names, oldest first."""
    todo, out = sorted(talk, key=lambda g: first[g]), []
    while todo:
        ring = [todo.pop(0)]
        for g in list(todo):
            if any(alike(talk[g], talk[x]) >= .75 for x in ring): ring.append(g); todo.remove(g)
        if len(ring) > 1: out.append(ring)
    return sorted(out, key=lambda r: -sum(sum(talk[g].values()) for g in r))


ROLES = (("opens", "Gets it going", "first to speak after six quiet hours"), ("ends", "Has the last word", "the last message before six quiet hours"), ("night", "Up at night", "messages between midnight and 05:00"), ("shows", "Brings the pictures", "photos, videos and voice notes"), ("links", "Drops the links", "messages with a link"), ("long", "Writes at length", "messages over 120 characters"))
QUIET = 6 * 3600


def roles(db):
    """What each person does more than the others in the same chats. What to expect comes from how much everyone talks there, and only gaps too big for luck are kept."""
    seen, did, before = defaultdict(Counter), defaultdict(lambda: defaultdict(Counter)), None
    for g, t, h, own, name, text, long in db.execute("select rec.who, ts, hour, kind='dm_sent', coalesce(name,''), substr(text,1,8), length(text) from rec left join voice on voice.rec=rec.id where kind in ('dm_sent','dm_received') and rec.who like '%(group)' order by rec.who, ts, rec.id"):
        w = "You" if own else name; new = before is None or before[0] != g
        if not new and t - before[1] > QUIET: did[g]["ends"][before[2]] += 1; did[g]["opens"][w] += 1
        before = g, t, w; seen[g][w] += 1; link = text.startswith("http")
        for k, x in (("night", h < 5), ("shows", text.startswith("[")), ("links", link), ("long", long > 120 and not link)):
            if x: did[g][k][w] += 1
    n = Counter(); [n.update(c) for c in seen.values()]; least = enough(sum(n.values()), .005, 50); tests, found = [], {}
    for k, *_ in ROLES:
        got, want, spread = Counter(), Counter(), Counter()
        for g, c in seen.items():
            all_, hits = sum(c.values()), sum(did[g][k].values())
            if not hits or len(c) < 2: continue
            for w, m in c.items(): p = m / all_; got[w] += did[g][k][w]; want[w] += hits * p; spread[w] += hits * p * (1 - p)
        for w in got:
            if w in NOBODY or n[w] < least or got[w] < 10 or not spread[w]: continue
            z = (got[w] - want[w]) / sqrt(spread[w]); tests.append((odds(z), (k, w))); found[k, w] = z, got[w], got[w] / want[w]
    out, used = {}, set()
    for z, n_, x, k, w in sorted(((*found[i], *i) for i in sure(tests)), reverse=True):
        if x >= 1.2 and k not in out and w not in used: out[k] = w, n_, round(x, 1); used.add(w)   # one role each
    return [[title, text, *out[k]] for k, title, text in ROLES if k in out]


def groups(db, a):
    talk, mine, days, count, spoke, mark = defaultdict(Counter), defaultdict(list), defaultdict(set), Counter(), defaultdict(dict), defaultdict(Counter); answers, runs = Counter(), Counter(); wait = None
    for g, t, d, own, name in db.execute("select rec.who, ts, day, kind='dm_sent', coalesce(name,'') from rec left join voice on voice.rec=rec.id where kind in ('dm_sent','dm_received') and rec.who like '%(group)' order by rec.who, ts, rec.id"):
        count[g] += 1; days[g].add(d); mark[g][d[:7]] += 1
        if own: mine[g].append(t); wait = g, t; continue
        if name not in NOBODY:
            talk[g][name] += 1; s = spoke[g].setdefault(name, [t, t]); s[1] = t
            if wait and wait[0] == g and t - wait[1] <= SOON: answers[name] += 1; runs[g] += 1
        wait = None
    if not count: return {"n": 0}
    total, sent = sum(count.values()), sum(map(len, mine.values())); first, last = {g: min(d) for g, d in days.items()}, {g: max(d) for g, d in days.items()}; big = [g for g, n in count.most_common() if n >= enough(total, .002, 20)]; told = []
    said, expect = Counter(), Counter()
    for g, c in talk.items():
        said.update(c); all_ = sum(c.values())
        for w, n in c.items(): expect[w] += runs[g] * n / all_   # what they would get if everyone answered as often as they talk
    quick = sorted(([w, n, round(n / expect[w], 2)] for w, n in answers.items() if expect[w] >= enough(sum(answers.values()), .01, 10)), key=lambda x: -x[2])
    laugh = lambda kind: Counter({w: n for w, n in db.execute(f"select name, count(*) from voice join rec on rec.id=voice.rec where kind=? and text in {LAUGH} and rec.who like '%(group)' group by 1", (kind,)) if w not in NOBODY})
    got, gave, heard = laugh("reaction_got"), laugh("reaction"), Counter()
    for g, people in spoke.items():
        for w, (x, y) in people.items(): heard[w] += bisect_right(mine[g], y) - bisect_left(mine[g], x)   # your messages while they were around
    least = enough(sent, .01, 30); fun = [{"who": w, "got": got[w], "gave": gave[w], "they": round(100 * got[w] / heard[w], 1), "you": round(100 * gave[w] / said[w], 1)} for w in said if heard[w] >= least and said[w] >= least and got[w] + gave[w] >= 10]; fun.sort(key=lambda f: -f["they"])
    if len(fun) > 1:
        f = fun[0]; told.append((.5 + min(.4, f["they"] / max(.1, fun[1]["they"]) / 5), f"{f['who']} laughs at you the most", f"A laugh for {f['they']:g} of every 100 messages you send where they are around. {fun[1]['who']} is next with {fun[1]['they']:g}."))
        f = max(fun, key=lambda f: max(f["you"], .5) / max(f["they"], .5)); r = max(f["you"], .5) / max(f["they"], .5)
        if r >= 1.5: told.append((.35 + min(.4, r / 12), f"You laugh at {f['who']} {r:.1f} times as often as the other way around", f"You laughed at {f['you']:g} of every 100 of their messages. They laughed at {f['they']:g} of every 100 of yours."))
    rings = moves({g: talk[g] for g in big if len(talk[g]) >= 2}, first, last)
    if rings: r = rings[0]; told.append((.45 + min(.5, sum(count[g] for g in r) / total / 1.5), f"One circle, {len(r)} group chats", f"Mostly the same people, from {brief(r[0])} on {{{first[r[0]]}}} to {brief(r[-1])}. Together they hold {sum(count[g] for g in r) / total:.0%} of all your group messages."))
    if quick and quick[0][2] >= 1.25: w, n, x = quick[0]; told.append((.3 + min(.4, x / 6), f"{w} is the one who answers you", f"First to speak after you {n:,} times, {x:g} times what you'd expect from how much they talk."))
    loud = max(big, key=lambda g: len(mine[g]) / count[g] - 1 / (len(talk[g]) + 1)) if big else None
    if loud and (s := len(mine[loud]) / count[loud]) * (len(talk[loud]) + 1) >= 1.3: told.append((.2 + s / 2, f"You carry {brief(loud)}", f"{s:.0%} of its {count[loud]:,} messages are yours, in a chat where {len(talk[loud]) + 1} people talk."))
    away = max(((gap(days[g]), g) for g in big if len(days[g]) > 9), default=None)
    if away and away[0][0] >= 120: (n, x, y), g = away; told.append((min(.6, n / 1500), f"{brief(g)} woke up after {n} days", f"The last message was on {{{x}}}, the next one on {{{y}}}."))
    best = rows(db, f"select m.day, m.who, m.text, count(distinct voice.name) from voice join rec r on r.id=voice.rec join rec m on m.id=voice.about where r.kind='reaction_got' and r.text in {LAUGH} and m.text not like '[%' and m.text not like 'http%' and m.who like '%(group)' group by voice.about having count(distinct voice.name)>1 order by 4 desc, m.ts desc limit 12")
    return {"n": len(count), "total": total, "sent": sent, "told": ranked(told), "quick": quick[:10], "fun": fun[:12], "best": [[d, short(g), t[:220], n] for d, g, t, n in best], "roles": roles(db), "rings": [[{"name": short(g), "who": g, "first": first[g], "last": last[g], "n": count[g]} for g in r] for r in rings[:4]], **names(db),
            "rows": [{"name": short(g), "who": g, "first": first[g], "last": last[g], "n": count[g], "months": dict(mark[g])} for g in sorted(big[:22], key=lambda g: first[g])],
            "carry": [[short(g), g, count[g], len(talk[g]) + 1, round(len(mine[g]) / count[g], 3), *(lambda w, n: (w, round(n / count[g], 3)))(*talk[g].most_common(1)[0])] for g in big if talk[g]][:14]}


def nicknames(db):
    """{person: [[day, name, by, chat]]}, the owner's own names and how often each person gave one, from the lines Messenger writes."""
    given, yours, givers = defaultdict(list), [], Counter()
    for d, g, text, by in db.execute("select day, rec.who, text, coalesce(name,'') from rec left join voice on voice.rec=rec.id where kind='chat_event' and text like '%nickname%' order by ts"):
        if not (m := NICK.search(text)): continue
        you = text.startswith("You "); target = m[1] or ("You" if m[2] or you else by)
        if target in NOBODY or target in ("a participant", "a contact"): continue
        kept = yours if target == "You" else given[target]
        if kept and kept[-1][1].casefold() == m[3].casefold(): continue   # set again to the same name
        givers["You" if you else by] += 1; kept.append([d, m[3], "You" if you else by, short(g)])
    return given, yours, givers


def names(db):
    given, yours, givers = nicknames(db); return {"nick": sum(map(len, given.values())) + len(yours), "yours": yours[-14:][::-1], "given": [[w, len(v), v[-6:][::-1]] for w, v in sorted(given.items(), key=lambda x: -len(x[1]))[:9]], "givers": [[w, n] for w, n in givers.most_common(6) if w not in NOBODY]}


def calls(db):
    """Calls outside groups: who they are with, how long, and who misses whom."""
    c = defaultdict(lambda: [0, 0, 0, 0])
    for w, k, t in db.execute("select who, kind, text from rec where source='messenger' and kind in ('call','call_missed') and who not like '%(group)'"):
        p = c[w]
        if k == "call": p[0] += 1; p[1] += int(t.split()[0]) if t[:1].isdigit() else 0
        else: p[2 if t.startswith("You") else 3] += 1
    return sorted(([w, *v] for w, v in c.items() if w not in NOBODY), key=lambda x: (-x[2], -x[1]))[:12]


def facebook(db, a):
    """What Facebook holds besides the chats."""
    import json
    n, first, last = rows(db, "select count(*), min(day), max(day) from rec where source='facebook'")[0]
    if not n: return {"n": 0}
    top = lambda kind, k=10: [r for r in rows(db, "select who, count(*) from rec where source='facebook' and kind=? and who<>'' group by 1 order by 2 desc limit ?", kind, k + 1) if r[0] not in NOBODY][:k]; year = lambda kind: rows(db, "select year, count(*) from rec where source='facebook' and kind=? group by 1 order by 1", kind)
    note = lambda k: json.loads((rows(db, "select value from info where key=?", f"facebook_{k}") or [["[]"]])[0][0]); count = dict(rows(db, "select kind, count(*) from rec where source='facebook' group by 1")); told = []
    friends = dict(rows(db, "select who, min(day) from rec where source='facebook' and kind='friend' group by 1")); start = dict(rows(db, "select who, min(day) from rec where kind in ('dm_sent','dm_received') group by 1")); voices = {w for w, in db.execute("select distinct name from voice")}
    never = [w for w in friends if w not in start and w not in voices]; years = year("friend")
    if friends:
        if len(friends) >= 20 and never: told.append((len(never) / len(friends) + .1, f"{len(never)} of your {len(friends)} Facebook friends never got a message", "No private chat and no group you both spoke in, on any service in here."))
        wrote = dict(rows(db, "select who, max(day) from rec where kind='dm_sent' group by 1"))
        old = [w for w, d in sorted(friends.items(), key=lambda x: x[1]) if wrote.get(w, "") >= f"{int(last[:4]) - 1}{last[4:]}"][:8]
        if len(old) > 2: told.append((.3, f"{old[0]} is your oldest friend here you still write to", f"Friends since {{{friends[old[0]]}}}."))
    else: old = []
    apps, posts = year("app_login"), top("app_post", 6)
    if sum(x[1] for x in apps) >= 5: y, k = max(apps, key=lambda x: x[1]); told.append((.2 + k / sum(x[1] for x in apps), f"{len(note('apps')) or sum(x[1] for x in apps)} apps got your Facebook login", f"{k} of them in {y} alone."))
    if posts and posts[0][1] >= 5: w, k = posts[0]; told.append((.15 + k / count["app_post"] / 2, f"{w} posted for you {k} times", f"Games and apps wrote {count['app_post']} posts in your name."))
    likes = top("post_like")
    if likes and count["post_like"] >= 20: told.append((.2 + likes[0][1] / count["post_like"], f"{likes[0][0]} got the most reactions from you", f"{likes[0][1]} of the {count['post_like']} you gave on posts and photos."))
    from .beside import advertisers, finish, traced
    lists = advertisers(db); mine = lists.pop("facebook", set()); also = max(((len(mine & v), k) for k, v in lists.items()), default=(0, "")); likes_page = year("page_like"); guesses = note("interests"); yes, no = traced(db, guesses) if guesses else ([], [])
    if len(mine) >= 50 and also[0] >= .5 * len(mine): told.append((.25 + min(.2, len(mine) / 20000), f"{len(mine):,} companies have you on a list", f"{also[0]:,} of the same names are in your {also[1].capitalize()} export."))
    if len(guesses) >= 20: told.append((.25 + abs(len(yes) / len(guesses) - .5) / 2, f"{len(yes) / len(guesses):.0%} of what it thinks you like left a trace", f"{len(yes):,} of {len(guesses):,} interests turn up by name in what you searched, watched, liked or asked. The rest can be worded differently, or be wrong."))
    pokes = Counter({w: 0 for w, _ in top("poke", 20) + top("poke_sent", 20)}); got, sent = dict(top("poke", 20)), dict(top("poke_sent", 20)); told_ = rows(db, "select who, count(*), max(day) from rec where source='facebook' and kind='shared_with_facebook' group by 1 order by 2 desc, 3 desc limit 10")
    cities = rows(db, "select who, count(distinct day), min(day), max(day) from rec where source='facebook' and kind='device_access' and who<>'' group by 1 order by 2 desc limit 12")
    from .openings import rings
    return finish(db, "facebook", {"rings": rings(db), "poked": sorted(([w, sent.get(w, 0), got.get(w, 0)] for w in pokes), key=lambda x: -x[1] - x[2])[:8], "tellers": told_, "page_likes": likes_page, "traced": yes, "untraced": no, "n": n, "from": first, "to": last, "count": count, "friends": len(friends), "never": len(never), "years": years, "old": [[w, friends[w], start.get(w)] for w in old], "apps": apps, "app_posts": posts, "likes": likes, "comments": top("comment", 8), "groups": top("group_visit", 10), "profiles": top("profile_visit", 8), "cities": cities,
            "advertisers": len(note("advertisers")), "interests": note("interests"), "labels": note("labels"), "contacts": note("contacts"), "gone": rows(db, "select who, day from rec where source='facebook' and kind='unfriend' order by ts desc limit 8"), "changes": rows(db, "select day, text from rec where source='facebook' and kind='profile_change' order by ts limit 8")}, told)
