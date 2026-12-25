"""Count anything by anything, and read the records behind it."""
from collections import Counter, defaultdict
from .common import DAYS, GROUPS, filters, rows


def options(db, a):
    first = lambda sql: [r[0] for r in rows(db, sql)]
    return {"sources": first("select distinct source from rec"), "kinds": first("select kind from rec group by 1 order by count(*) desc"),
            "topics": first("select topic from topic group by 1 order by count(*) desc"),
            "coverage": rows(db, "select source, kind, count(*), min(day), max(day) from rec group by 1,2 order by 1, 3 desc")}


def explore(db, a):
    by, split = GROUPS.get(a.get("by"), "year"), GROUPS.get(a.get("split"))
    w, p = filters(a); everything = rows(db, f"select count(*) from rec where {w}", *p)[0][0]
    table = "rec join topic on topic.rec=rec.id" if "topic" in (by, split) else "rec"
    if by in ("who", GROUPS["text"]): w += f" and {by}<>''"
    data = rows(db, f"select {by}, {split or 1}, count(*) from {table} where {w} group by 1,2", *p)
    total, parts, cell = Counter(), Counter(), defaultdict(Counter)
    for k, s, n in data: total[k] += n; parts[s] += n
    top = [s for s, _ in parts.most_common(5)] if split else []
    for k, s, n in data: cell[k][s if s in top else "Other"] += n
    order = sorted(total) if by in ("year", "month", "hour", "wd") else [k for k, _ in total.most_common(40)]
    name = lambda col, v: DAYS[v] if col == "wd" else f"{v:02}:00" if col == "hour" else str(v)
    names = top + (["Other"] if split and len(parts) > 5 else [])
    return {"split": [s if s == "Other" else name(split, s) for s in names], "groups": len(total), "total": everything,
            "rows": [{"key": name(by, k), "n": total[k], "parts": [cell[k][s] for s in names]} for k in order]}


def days(db, a):
    """Every day, with how much each service recorded. Automatic records are left out."""
    w, p = filters(a); out = defaultdict(dict)
    for d, s, n in rows(db, f"select day, source, count(*) from rec where {w} and kind not in ('device_access','auto_search','video_ad') group by 1,2", *p): out[d][s] = n
    return {"sources": [r[0] for r in rows(db, "select source from rec group by 1 order by count(*) desc")], "days": sorted(out.items())}


def records(db, a):
    w, p = filters(a); page = max(int(a.get("page") or 0), 0)
    return {"total": rows(db, f"select count(*) from rec where {w}", *p)[0][0], "page": page,
            "rows": rows(db, f"select datetime(ts,'unixepoch','localtime'), source, kind, who, substr(text,1,400), url from rec where {w} order by ts desc limit 50 offset ?", *p, page * 50)}
