"""Who people seem to be to the owner of the data, going only by how both of them write. Every label comes with its reasons, because it can be wrong."""
import json, re, statistics as st
from collections import Counter, defaultdict
from functools import lru_cache
from .common import NOBODY as MIXED, local, rows
from .words import KIN_NAME, SAY
from .words import language as spoken, tone as sound

PAUSE = 6 * 3600   # after this long without a message, the next one starts a new conversation
NEAR = 180         # a laugh within this many seconds, on either side, makes an insult a joke
LINK = re.compile(r"\S+\.\w+/\S*|\S+\.(?:com|net|org)\b")
ORDER = ("Best friends", "Family", "Rivals", "Tension", "Drifted apart", "Friends")


language, tone = lru_cache(200_000)(spoken), lru_cache(200_000)(sound)   # short messages repeat a lot


def own_names(db): return {v.lower().split()[-1] for k, v in rows(db, "select key, value from info where key like '%_me'") if v and len(v.split()) > 1}


def measure(db):
    """One row per person with everything the labels are based on."""
    hole = ",".join("?" * len(MIXED)); c, prev = {}, None
    recent = defaultdict(list)   # messages of one person, for the tone check
    for w, t, mine, text in db.execute(f"select who, ts, kind='dm_sent', substr(text,1,300) from rec where kind in ('dm_sent','dm_received') and who not like '%(group)' and who not in ({hole}) order by who, ts, id", MIXED):
        p = c.setdefault(w, {"who": w, "n": 0, "sent": 0, "me": [], "them": [], "talks": 0, "started": 0, "ended": 0, "late": 0, "months": set(), "first": t, "last": t})
        s = local(t); p["n"] += 1; p["sent"] += mine; p["late"] += s % 86400 < 5 * 3600; p["months"].add(s // 2629746); p["last"] = t
        if prev is None or prev[0] != w or t - prev[1] > PAUSE:
            p["talks"] += 1; p["started"] += mine
            if prev and prev[0] == w: p["ended"] += prev[2]
        elif mine != prev[2]: p["me" if mine else "them"].append(t - prev[1])
        prev = (w, t, mine)
        if found := tone(text): recent[w].append((t, mine, found))
    for w, p in c.items():
        marks, laughs, days = recent[w], [t for t, _, f in recent[w] if "laugh" in f], set(); k = Counter(); i = 0
        for t, mine, f in marks:
            for x in f - {"insult"}: k[x] += 1
            if "kin" in f and mine: k["called"] += 1
            if "insult" in f:
                while i < len(laughs) and laughs[i] < t - NEAR: i += 1
                if i < len(laughs) and laughs[i] <= t + NEAR: k["teasing"] += 1
                else: k["harsh"] += 1; days.add(t // 86400)
        p["tone"], p["harsh_days"] = k, len(days)
    return c


def label(p, end, busiest, surnames, dropped, usual):
    """usual is the owner's ordinary rate of each tone, so people are compared with everyone else in the same data. The label for one person, a closeness score and the reasons in plain words."""
    n, k, months, quiet = p["n"], p["tone"], len(p["months"]), (end - p["last"]) / 2629746; per = lambda x: 1000 * k[x] / n; tags = []
    even = min(p["sent"], n - p["sent"]) / max(1, max(p["sent"], n - p["sent"]))
    close = (n / busiest) ** .35 * (.4 + .6 * min(1, months / 24)) * (.5 + .5 * even) * (1 if quiet < 4 else .75 if quiet < 12 else .5); why = []
    if KIN_NAME.search(p["who"].lower()): tags.append("Family"); why.append("the chat is named after a family member")
    elif k["called"] >= 5 and 1000 * k["called"] / max(1, p["sent"]) >= 8: tags.append("Family"); why.append(f"you call them a family name ({k['called']:,} times)")
    elif surnames & set(re.findall(r"\w{3,}", p["who"].lower())): tags.append("Family"); why.append("you share a last name")
    harsh, contest = per("harsh") / usual["harsh"], (per("contest") + per("teasing")) / usual["play"]
    if p["harsh_days"] >= 4 and harsh >= 1.6 and k["harsh"] > 1.5 * k["teasing"] and per("harsh") > per("warm"): tags.append("Tension"); why.append(f"insults with no laugh nearby {harsh:.1f} times as often as in your other chats")
    if p["who"] in dropped: why.append("you unfollowed them"); tags += ["Tension"] if k["harsh"] and "Tension" not in tags else []
    if k["contest"] + k["teasing"] >= 10 and contest >= 1.5: tags.append("Rivals"); why.append(f"competing and teasing {contest:.1f} times as often as in your other chats")
    if quiet > 9 and n >= 500: tags.append("Drifted apart"); why.append(f"{n:,} messages, then quiet for {quiet:.0f} months")
    if per("warm") >= 15: why.append(f"kind words or hearts in {k['warm']:,} messages")
    if per("laugh") >= 60: why.append(f"laughing in {per('laugh') / 10:.0f}% of messages")
    if months >= 12: why.append(f"talking in {months} different months")
    if even > .8: why.append("you both write about as much")
    elif even < .5: why.append("you write most of it" if p["sent"] > n / 2 else "they write most of it")
    return tags, close, why


def everyone(db, least=100):
    c = {w: p for w, p in measure(db).items() if p["n"] >= least}
    if not c: return []
    end, busiest, surnames = max(p["last"] for p in c.values()), max(p["n"] for p in c.values()), own_names(db); dropped = {w for w, in rows(db, "select who from rec where kind='unfollow' and who<>''")}
    hearts = dict(rows(db, "select who, count(*) from rec where kind='reaction' group by 1")); mid = lambda v: st.median(v) if len(v) >= 10 else None; out = []
    big = [p for p in c.values() if p["n"] >= 300] or list(c.values()); rate = lambda *x: max(1, st.median(1000 * sum(p["tone"][y] for y in x) / p["n"] for p in big)); usual = {"harsh": rate("harsh"), "play": rate("contest", "teasing")}
    for w, p in c.items():
        tags, close, why = label(p, end, busiest, surnames, dropped, usual)
        out.append({"who": w, "n": p["n"], "talks": p["talks"], "sent": p["sent"] / p["n"], "me": mid(p["me"]), "them": mid(p["them"]), "started": p["started"] / p["talks"], "ended": p["ended"] / max(1, p["talks"] - 1), "late": p["late"] / p["n"],
                    "reactions": hearts.get(w, 0), "months": len(p["months"]), "close": round(close, 3), "tags": tags, "why": why, "tone": {x: round(1000 * p["tone"][x] / p["n"], 1) for x in ("warm", "laugh", "teasing", "harsh", "contest")}})
    out.sort(key=lambda p: -p["close"]); free = [p for p in out if not {"Family", "Drifted apart"} & set(p["tags"])]   # close people can argue a lot and still be close
    for p in free[:max(1, min(5, len(out) // 4))]:
        if p["close"] >= .35: p["tags"].insert(0, "Best friends")
    for p in out: p["group"] = next((g for g in ORDER if g in p["tags"]), "Friends")
    return out


def relations(db, a):
    from .bonds import bonds, friend
    if a.get("who"): return friend(db, a["who"])   # one friendship, when someone is picked on the page
    people = everyone(db); hole = ",".join("?" * len(MIXED)); circle = defaultdict(list)
    for y, w, n in rows(db, f"select year, who, count(*) from rec where kind in ('dm_sent','dm_received') and who not in ({hole}) group by 1,2 order by 3 desc", *MIXED): circle[y].append([w, n])
    return {"people": people[:40], "order": ORDER, "bonds": bonds(db), "circle": [{"year": y, "top": v[:5], "share": sum(n for _, n in v[:5]) / sum(n for _, n in v), "chats": len(v)} for y, v in sorted(circle.items()) if sum(n for _, n in v) >= 200],
            "emoji": rows(db, "select replace(text, char(65039), ''), count(*) from rec where kind='reaction' and text<>'' group by 1 order by 2 desc limit 8"), "languages": languages(db)}


def languages(db):
    out = []
    for kind, name in (("dm_sent", "Messages you sent"), ("search", "Searches"), ("ai_prompt", "AI prompts")):
        c, seen, tells = defaultdict(Counter), Counter(), defaultdict(Counter); size = dict(rows(db, "select year, count(*) from rec where kind=? group by 1", kind))
        for y, t in db.execute("select year, substr(text,1,400) from rec where kind=? and text not like '[%'", (kind,)):
            seen[y] += 1
            if seen[y] % max(1, size[y] // 800) == 0 and (k := language(t := LINK.sub(' ', t))): c[y][k] += 1; tells[k].update(SAY[k].findall(t.lower()))   # shares don't need every message
        years = [y for y in sorted(c) if sum(c[y].values()) >= 150]; every = Counter()
        for y in years: every.update(c[y])
        spoken = [k for k, n in every.most_common(5) if n >= .02 * sum(every.values()) and sum(tells[k].values()) ** 2 / sum(x * x for x in tells[k].values()) >= 3]   # one or two words that mean something else elsewhere aren't a language
        if years: out.append({"name": name, "years": years, "series": [[k, [round(c[y][k] / sum(c[y].values()), 3) for y in years]] for k in spoken]})
    return out
