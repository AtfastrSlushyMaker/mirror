"""Discord: what you wrote, the evenings in voice, and what was being played meanwhile. The package leaves out what others wrote, so nothing here is about answers."""
import json
from collections import Counter, defaultdict
from datetime import date, timedelta
from .beside import finish, traced
from .common import NOBODY, clock, local, rows
from .watched import playtime

EVENING = 6 * 3600   # a day runs from 06:00 to 06:00, so an evening isn't cut at midnight
HOUR, SOCIAL = 3600, 10   # hours of a game before its company says something


def length(text):
    head = (text or "").split(" ")[0]; return int(head) * 60 if head.isdigit() else 0


def merged(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1]: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out


def overlap(a, b, spans, start=0):
    """Seconds of a to b inside sorted spans that don't touch, and where to start looking next time."""
    n, i = 0, start
    while i < len(spans) and spans[i][1] <= a: i += 1
    k = i
    while k < len(spans) and spans[k][0] < b: n += min(b, spans[k][1]) - max(a, spans[k][0]); k += 1
    return n, i


def evening(ts): return str(date(1970, 1, 1) + timedelta((local(ts) - EVENING) // 86400))


def discord(db, a):
    n, first, last, days = rows(db, "select count(*), min(day), max(day), count(distinct day) from rec where source='discord'")[0]
    if not n: return {"n": 0}
    talk = [(t, t + length(x), w, k == "voice_chat") for t, x, w, k in db.execute("select ts, text, who, kind from rec where source='discord' and kind in ('call','voice_chat') order by ts")]; timed = [v for v in talk if v[1] > v[0]]
    play = [(t, t + length(x), w) for t, x, w in db.execute("select ts, text, who from rec where source='discord' and kind='game' order by ts")]; info = dict(rows(db, "select key, value from info where key like 'discord_%'"))
    wrote = rows(db, "select kind, who, count(*), min(day), max(day) from rec where source='discord' and kind in ('chat_sent','server_message') group by 1,2 order by 3 desc"); written = sum(r[2] for r in wrote)
    busy = merged((x, y) for x, y, *_ in timed); voice = sum(y - x for x, y in busy) / HOUR; told = []
    # Company while playing. Only the time from the first timed call to the last counts, because before it nobody can tell.
    lo, hi = (busy[0][0], busy[-1][1]) if busy else (0, 0); alone, shared, i = Counter(), Counter(), 0
    for x, y, g in play:
        if y > x >= lo and y <= hi: s, i = overlap(x, y, busy, i); shared[g] += s; alone[g] += y - x - s
    hours = playtime(db)
    top = sorted(((g, h) for g, h in hours.items() if h >= 1), key=lambda x: -x[1]); played = sum(hours.values())
    both = [[g, round(shared[g] / HOUR, 1), round(alone[g] / HOUR, 1)] for g in sorted(shared.keys() | alone.keys(), key=lambda g: -shared[g] - alone[g]) if shared[g] + alone[g] >= SOCIAL * HOUR]
    if len(both) >= 4:
        rate = lambda r: r[1] / (r[1] + r[2]); most, least = max(both, key=rate), min(both, key=rate); usual = sum(shared.values()) / max(1, sum(shared.values()) + sum(alone.values()))
        if rate(most) - rate(least) >= .3: told.append((.35 + (rate(most) - rate(least)) / 2, f"{most[0]} is for company, {least[0]} is for yourself", f"You were in a call for {rate(most):.0%} of your time in the first and {rate(least):.0%} in the second. Over all games it is {usual:.0%}, counted since {{{str(evening(lo))}}}."))
    if top and played >= 50: told.append((.3 + min(.4, top[0][1] / played), f"{top[0][1]:,.0f} hours of {top[0][0]}", f"That is {top[0][1] / played:.0%} of the {played:,.0f} hours Discord saw you play, over {len(hours):,} games."))
    night = defaultdict(list)
    for x, y, w, s in timed: night[evening(x)].append([round((local(x) - EVENING) % 86400 / HOUR, 2), round((y - x) / HOUR, 2), w])
    beside = defaultdict(Counter); i = 0
    for x, y, g in play:
        s, i = overlap(x, y, busy, i)
        if s >= 300: beside[evening(x)][g] += s
    nights = [[d, v, [[g, round(s / 60)] for g, s in beside[d].most_common(3)]] for d, v in sorted(night.items())]
    if timed:
        x, y, w, _ = max(timed, key=lambda v: v[1] - v[0]); m = (y - x) // 60
        if m >= 180: told.append((.25 + min(.35, m / 2400), f"One call went on for {m // 60} hours{f' and {m % 60} minutes' if m % 60 else ''}", f"It started on {{{str(date(1970, 1, 1) + timedelta(local(x) // 86400))}}} at {clock(local(x) % 86400 / HOUR)}{'' if w in NOBODY else f', in {w}'}."))
    per = defaultdict(lambda: [0, 0, 0])
    for y, k in db.execute("select year, count(*) from rec where source='discord' and kind in ('chat_sent','server_message') group by 1"): per[y][0] = k
    for name, at in (("minutes in voice", 1), ("minutes playing", 2)):
        for y, v in db.execute("select cast(substr(day,1,4) as int), sum(value) from metric where source='discord' and name=? group by 1", (name,)): per[y][at] = round(v / 60)
    years = [[y, *per[y]] for y in range(min(per), max(per) + 1)] if per else []
    if len(years) > 2:
        peak = max(years, key=lambda r: r[1]); now = years[-2]   # the year before the last one, since the last may not be over
        if peak[1] >= 500 and now[1] < peak[1] / 4 and peak[0] < now[0]: told.append((.3 + min(.3, peak[1] / 60000), f"You typed {peak[1]:,} messages here in {peak[0]}, and {now[1]:,} in {now[0]}", f"In the same two years you spent {peak[2]:,} and {now[2]:,} hours in calls." if peak[2] and now[2] else "Counted over every chat and server."))
    room, visits = Counter(), Counter()
    for x, y, w, s in talk: room[w, s] += y - x; visits[w, s] += 1
    spot = defaultdict(lambda: [0, None, None])
    for k, w, c, x, y in wrote: spot[w, k == "server_message"] = [c, x, y]
    def places(server): return sorted(([w, spot[w, s][0], round(room[w, s] / HOUR, 1), visits[w, s], spot[w, s][1], spot[w, s][2]] for w, s in spot.keys() | room.keys() if s == server and w not in NOBODY), key=lambda r: -(r[1] / max(1, written) + r[2] / max(1, voice)))
    servers, people = places(True), places(False)
    if servers and written >= 500 and servers[0][1] / written >= .4: told.append((.2 + servers[0][1] / written / 2, f"{servers[0][1] / written:.0%} of what you wrote went to one server", f"{servers[0][0]}, with {servers[0][1]:,} messages{f' and {servers[0][2]:,.0f} hours in its voice rooms' if servers[0][2] >= 1 else ''}."))
    bots = rows(db, "select min(text), count(*), min(day), max(day) from rec where source='discord' and kind='bot_command' group by lower(text) order by 2 desc"); orders = sum(b[1] for b in bots)
    if orders >= 300 and bots[0][1] >= 30: told.append((.3 + min(.4, orders / (orders + written)), f"You gave bots {orders:,} orders", f"The favourite was “{bots[0][0]}”, {bots[0][1]:,} times from {{{bots[0][2]}}} to {{{bots[0][3]}}}. They are not counted as messages here."))
    labels = json.loads(info.get("discord_labels", "[]")); yes, no = traced(db, labels) if labels else ([], [])
    joined = dict(rows(db, "select kind, count(*) from rec where source='discord' and kind in ('server_join','server_leave') group by 1"))
    return finish(db, "discord", {"n": n, "from": first, "to": last, "days": days, "written": written, "voice": round(voice), "voice_from": evening(lo) if busy else None, "played": round(played), "games": len(hours), "in_servers": len(json.loads(info.get("discord_servers", "[]"))), "friends": int(info.get("discord_friends", 0)),
            "joined": joined.get("server_join", 0), "left": joined.get("server_leave", 0), "nights": nights, "top": [[g, round(h, 1)] for g, h in top[:15]], "both": both[:14], "years": years, "servers": servers[:12], "people": [p for p in people if p[1] + p[3] >= 3][:14],
            "heat": rows(db, "select wd, hour, count(*) from rec where source='discord' and kind in ('chat_sent','server_message') group by 1,2"),
            "said": rows(db, "select min(text), count(*), count(distinct year) from rec where source='discord' and kind in ('chat_sent','server_message') and text not like '[%' and text not like '%http%' and length(text) between 2 and 40 group by lower(text) having count(*)>4 order by 2 desc limit 12"),
            "labels": labels, "traced": yes, "untraced": no, "orders": orders, "bots": [[t, k] for t, k, _, _ in bots[:12]], "bot_years": rows(db, "select year, count(*) from rec where source='discord' and kind='bot_command' group by 1"), "guess": info.get("discord_guess", "")}, told)
