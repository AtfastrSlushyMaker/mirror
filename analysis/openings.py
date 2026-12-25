"""What the pictures at the top of the service pages show. Each returns plain rows, or nothing when there is too little to draw."""
from collections import Counter, defaultdict
from datetime import date
from .common import NOBODY, local, rows


def months(first, last):
    (y, m), out = map(int, first.split("-")), []
    while (k := f"{y}-{m:02}") <= last: out.append(k); y, m = (y, m + 1) if m < 12 else (y + 1, 1)
    return out


def reel(seen, gap, born, most=1500):
    """TikTok: the sitting that lasted longest, as [seconds until the next video, days since it was posted, minute of the day] per video. seen: (ts, url), oldest first."""
    runs, now = [], []
    for t, u in seen:
        if now and t - now[-1][0] > gap: runs.append(now); now = []
        now.append((t, u))
    best = max([*runs, now], key=lambda r: (r[-1][0] - r[0][0], len(r)))[:most + 1]
    if len(best) < 12: return None
    return {"day": str(date.fromordinal(719163 + local(best[0][0]) // 86400)), "rows": [[b[0] - a[0], round((a[0] - born(a[1])) / 86400, 1) if born(a[1]) else None, local(a[0]) % 86400 // 60] for a, b in zip(best, best[1:])]}


def hours(db, s):
    """An assistant: for each hour of the day how much you asked, what you asked about more than at other hours, and one short question from it."""
    n = Counter(); by, all_ = defaultdict(Counter), Counter()
    for h, k in db.execute("select hour, count(*) from rec where source=? and kind='ai_prompt' group by 1", (s,)): n[h] = k
    if sum(n.values()) < 100: return None
    for h, t, k in db.execute("select hour, topic, count(*) from topic join rec on rec.id=rec where source=? and kind='ai_prompt' group by 1,2", (s,)): by[h][t] = k; all_[t] += k
    total, out = sum(n.values()), []
    for h in range(24):
        lift = [((k / n[h]) / (all_[t] / total), t, k) for t, k in by[h].items() if k >= 5 and k / n[h] >= .03]; x, t, _ = max(lift, default=(0, "", 0)); t = t if x >= 1.2 else ""
        want, more = ([s, h, t], "and id in (select rec from topic where topic=?)") if t else ([s, h], ""); text = rows(db, f"select text, day from rec where source=? and hour=? {more} and kind='ai_prompt' and length(text) between 20 and 110 and instr(text, char(10))=0 and text not like '%http%' order by ts desc limit 1", *want)
        out.append([n[h], t, round(x, 1), *(text[0] if text else ("", ""))])
    return out


def stream(db, s, most=8):
    """A chat service: messages per month with the people you talked to most, both ways together. Groups are left out."""
    each = defaultdict(Counter)
    for w, m, k in db.execute(f"select who, month, count(*) from rec where source=? and kind in ('dm_sent','dm_received') and who not like '%(group)' and who not in {NOBODY} group by 1,2", (s,)): each[w][m] = k
    top = sorted(each, key=lambda w: -sum(each[w].values()))[:most]; used = [m for w in top for m in each[w]]
    if len(top) < 2 or len(set(used)) < 4: return None
    span = months(min(used), max(used)); return {"months": span, "people": [[w, [each[w][m] for m in span]] for w in top]}


def rings(db):
    """Facebook: everyone you are friends with, in the order you met there, with the messages you ever exchanged on any service."""
    wrote = dict(rows(db, "select who, count(*) from rec where kind in ('dm_sent','dm_received','chat_sent') group by 1"))
    out = [[w, d, wrote.get(w, 0)] for w, d in rows(db, "select who, min(day) from rec where source='facebook' and kind='friend' group by 1 order by 2, 1") if w not in NOBODY]; return out if len(out) >= 5 else None


def box(db):
    """Google: for each month the search that was most its own, by the different days it was searched on, against how often it was searched in all."""
    n, days, big = Counter(), defaultdict(lambda: defaultdict(set)), defaultdict(Counter); total = Counter()
    for m, d, q in db.execute("select month, day, lower(trim(text)) from rec where source='google' and kind='search' and text<>''"):
        n[m] += 1; big[m][d] += 1
        if len(q) <= 80 and d not in days[m][q]: days[m][q].add(d); total[q] += 1
    if len(n) < 6: return None
    out = []
    for m in months(min(n), max(n)):
        q, d = max(((q, len(d)) for q, d in days[m].items()), key=lambda x: (x[1] ** 2 / total[x[0]], x[1], x[0]), default=("", 0)); out.append([m, n[m], q, d, *(big[m].most_common(1) or [("", 0)])[0]])
    return out
