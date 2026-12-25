"""Pictures and videos that came with the exports: what one of them belongs to, and all of them in order."""
import math, re
import statistics as st
from collections import Counter
from .common import BEEN, NOBODY, rows

WAY = "case kind when 'dm_sent' then 'sent' when 'dm_received' then 'received' else 'posted' end"
FROM = "from media join rec on rec.id=media.rec"
HOLDER = re.compile(r"\[[\w ]+\]")   # what an importer writes when a message had no words, such as [media]
MOST = 60   # captions in one answer


def pictures(db, a):
    """When, where from, who and with which words, for the numbers asked for. Numbers that may not be shown are simply missing."""
    ids = list(dict.fromkeys(int(x) for x in str(a.get("ids") or "").split(",") if x.isascii() and x.isdigit() and len(x) < 16))[:MOST]
    marks = lambda x: ",".join("?" * len(x)); found = {r[0]: r[1:] for r in rows(db, f"select media.rowid, media.rec, day, ts, source, kind, who, substr(text,1,600), {WAY}, lower(path) like '%.mp4', lower(substr(path,-5)) {FROM} and media.rowid in ({marks(ids)})", *ids)}
    days, recs = {r[1] for r in found.values()}, {r[0] for r in found.values()}
    by = dict(rows(db, f"select rec, max(name) from voice where name<>'' and rec in ({marks(recs)}) group by 1", *recs))
    known = {w for w, in rows(db, f"select distinct who from rec where who in ({marks(set(by.values()))})", *set(by.values()))}
    spots = rows(db, f"select ts, lat, lng, how, rec, day from rec join place on place.rec=rec.id where day in ({marks(days)}) and how in {BEEN}", *days) if days else []
    out = []
    for i in ids:
        if i not in found: continue
        rec, day, ts, source, kind, who, text, way, video, end = found[i]
        # The phone's place says something about a picture only when the owner sent it, and only close in time.
        near = min((s for s in spots if s[4] == rec or way != "received" and s[5] == day and abs(s[0] - ts) <= 3600), key=lambda s: (s[4] != rec, abs(s[0] - ts)), default=None)
        sender = by.get(rec) if way == "received" and who.endswith(" (group)") else None
        out.append({"id": i, "day": day, "ts": ts, "source": source, "kind": kind, "way": way, "who": "" if who == "Notes to self" else who, "self": who == "Notes to self", "by": sender, "known": sender in known, "text": "" if HOLDER.fullmatch(text.strip()) else text,
                    "video": bool(video), "type": end[end.rfind(".") + 1:], "place": near and [round(near[1], 2), round(near[2], 2), near[3], near[4] == rec]})
    return {"pictures": out}


FIELDS = {"source": 1, "way": 2, "who": 3, "year": 4}


def photos(db, a):
    """Every picture, newest first: only numbers, so tens of thousands stay light. Each filter's counts follow the other filters."""
    data = rows(db, f"select media.rowid, source, {WAY}, who, year, month, day, hour, lower(path) like '%.mp4' {FROM} order by ts desc, media.rowid desc"); want = {i: str(a[k]) for k, i in FIELDS.items() if a.get(k)}
    miss = [[i for i, v in want.items() if str(r[i]) != v] for r in data] if want else [()] * len(data)
    count = lambda i: Counter(r[i] for r, m in zip(data, miss) if not m or m == [i]); mine = [r for r, m in zip(data, miss) if not m]
    return {"total": len(data), "ids": [r[0] for r in mine], "videos": [r[0] for r in mine if r[8]], "months": list(Counter(r[5] for r in mine).items()),
            "filters": {k: sorted(count(i).items(), reverse=True) if k == "year" else [x for x in count(i).most_common(300) if x[0]] for k, i in FIELDS.items()}, "told": [] if want else told(db, data)}


def told(db, data):
    """What stands out, strongest first. How many it takes grows with the number of pictures, so a few never make a claim."""
    out, floor = [], max(12, len(data) // 100); say = lambda much, title, text, page=None, **to: out.append((much, {"title": title, "text": text, "open": page and [page, to]}))
    if len(data) < 2 * floor: return []
    alone = [r for r in data if r[3] and not r[3].endswith(" (group)") and r[3] not in NOBODY]; sent, got = (Counter(r[3] for r in alone if r[2] == w) for w in ("sent", "received")); s, g = sum(sent.values()), sum(got.values())
    top = (sent + got).most_common(2)
    if len(top) > 1 and top[0][1] >= floor and top[0][1] >= 1.3 * top[1][1]:
        who, n = top[0]; say(n / top[1][1], f"{n:,} pictures between you and {who}", f"More than with anyone else in a private chat. {got[who]:,} came to you and {sent[who]:,} went out.", "about", who=who)
    if s >= floor and g >= floor:
        r = g / s
        if r >= 1.5: say(r, f"You get {r:.1f} pictures for every one you send", f"In private chats: {g:,} received and {s:,} sent.")
        elif r <= 1 / 1.5: say(1 / r, f"You send {1 / r:.1f} pictures for every one you get", f"In private chats: {s:,} sent and {g:,} received.")
    uneven = [(max(got[w], sent[w]) / max(1, min(got[w], sent[w])), w) for w in sent.keys() | got.keys() if got[w] + sent[w] >= floor]
    if uneven and (best := max(uneven))[0] >= 4:
        w = best[1]; more = got[w] > sent[w]; say(min(best[0], 12) / 2, f"{w} sent you {got[w]:,} pictures and got {sent[w]:,} back" if more else f"You sent {w} {sent[w]:,} pictures and got {got[w]:,} back", "The least even private chat, counted in pictures.", "about", who=w)
    for i, name, least in ((5, "month", 3), (6, "day", 6)):
        c = Counter(r[i] for r in data); usual = st.median(c.values()); (k, n), = c.most_common(1)
        if len(c) >= 6 and n >= floor / (1 if i == 5 else 2) and n >= least * usual:
            say(n / usual / (1 if i == 5 else 3), f"{n:,} pictures in one {name}", f"{{{k}}} had the most. The middle {name} with any had {usual:g}.", *(("day",) if i == 6 else ("photos",)), **({"day": k} if i == 6 else {"at": k}))
    kinds = sorted({r[1] for r in data if r[2] == "sent"}); wrote = Counter(dict(rows(db, f"select hour, count(*) from rec where kind='dm_sent' and source in ({','.join('?' * len(kinds))}) group by 1", *kinds))) if kinds else Counter()
    shot = Counter(dict(rows(db, f"select hour, count(distinct rec.id) {FROM} and kind='dm_sent' group by 1"))); all_shot, all_wrote = sum(shot.values()), sum(wrote.values())
    hours = []
    for h in range(24):
        span = [(h + j) % 24 for j in range(3)]; p, q = sum(shot[x] for x in span), sum(wrote[x] for x in span)
        if p >= floor and all_wrote > q and all_shot > p: hours.append(((p / q) / ((all_shot - p) / (all_wrote - q)), h))
    if hours and (best := max(hours))[0] >= 1.3: say(best[0], f"You send pictures most between {best[1]:02}:00 and {(best[1] + 3) % 24:02}:00", f"A message you wrote then was {best[0]:.1f} times as likely to be a picture as at other hours.")
    return [x for _, x in sorted(out, key=lambda x: -x[0])[:5]]
