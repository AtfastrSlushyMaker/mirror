"""One service next to all the others: how much of your days it takes, what goes with it, when it is used, and what you stopped doing there."""
import json, math, re
from collections import Counter, defaultdict
from datetime import date
from .bonds import odds, sure
from .common import AWAKE, rows
from .graph import together
from .watched import apart, gap, ranked

NAMES = {"google": "Google", "instagram": "Instagram", "messenger": "Messenger", "facebook": "Facebook", "discord": "Discord", "tiktok": "TikTok", "x": "X", "chatgpt": "ChatGPT", "claude": "Claude", "health": "Apple Health", "spotify": "Spotify"}
DOING = {"search": "searching", "image_search": "searching for images", "image_view": "opening images", "ai_prompt": "asking", "assistant": "talking to the Assistant", "map_search": "searching on Maps", "store_search": "searching the app store", "lens": "using Lens", "visit": "opening results", "watch": "watching videos", "game": "playing games", "directions": "asking for directions",
         "install": "installing apps", "dm_sent": "writing messages", "chat_sent": "writing in chats", "server_message": "writing in servers", "bot_command": "giving orders to bots", "voice_chat": "sitting in voice rooms", "call": "calling", "reaction": "reacting to messages", "comment": "commenting", "live_chat": "chatting in live streams", "comment_like": "liking comments", "post_like": "liking posts", "post_saved": "saving posts", "story_like": "liking stories", "instant": "reacting to instants", "video_like": "liking videos", "video_dislike": "disliking videos",
         "vote": "voting in polls", "subscribe": "subscribing", "playlist_add": "adding to playlists", "follow": "following accounts", "post": "posting", "live_watch": "watching lives", "listen": "playing music", "podcast": "playing podcasts"}   # how to say each kind of action
name = lambda s: NAMES.get(s, s.replace("_", " ").capitalize())


def beside(db, s):
    """{told, share, with, stopped}. Only records of things done count, not things shown or received."""
    days, night, kinds = defaultdict(set), defaultdict(lambda: [0, 0]), defaultdict(set)
    for q, k, d, late, n in db.execute(f"select source, kind, day, sum(hour<5), count(*) from rec where kind in {AWAKE} group by 1,2,3"):
        days[q].add(d); x = night[q, d[:7]]; x[0] += late; x[1] += n
        if q == s: kinds[k].add(d)
    told, title = [], name(s); mine = days.get(s)
    if not mine: return {"told": [], "share": [], "with": [], "stopped": []}
    every, end = set().union(*days.values()), max(max(d) for d in days.values()); year = Counter(d[:4] for d in every); own = Counter(d[:4] for d in mine)
    share = [[int(y), round(own[y] / year[y], 4), own[y]] for y in sorted(year) if y >= min(mine)[:4] and year[y] >= 30]
    if len(share) > 1 and len(days) > 1:
        now, top = share[-1], max(share, key=lambda x: x[1]); low = min((x for x in share if x[0] < now[0]), key=lambda x: x[1])
        if now[1] >= .15 and now[1] - low[1] > .2: told.append((.1 + (now[1] - low[1]) / 4, f"{title} is part of nearly every day" if now[1] >= .97 else f"{title} is part of {now[1]:.0%} of your days", f"You used it on {now[2]:,} different days in {now[0]}. In {low[0]} it was {low[1]:.0%} of them."))
        elif top[1] - now[1] > .2 and top[1] >= .15: told.append((.1 + (top[1] - now[1]) / 4, f"{title} had more of you in {top[0]}", f"You used it on {top[1]:.0%} of your days that year, and on {now[1]:.0%} in {now[0]}."))
    # late hours, against everything else in the same months
    a = n = want = spread = 0
    for (q, m), (late, k) in night.items():
        if q != s: continue
        l = sum(v[0] for (o, x), v in night.items() if x == m and o != s); t = sum(v[1] for (o, x), v in night.items() if x == m and o != s)
        if t < 50: continue
        p = (late + l) / (k + t); a += late; n += k; want += k * l / t; spread += k * p * (1 - p) * (1 + k / t)
    if n >= 200 and spread and abs(a - want) / math.sqrt(spread) > 5:   # things come in bursts, so the bar is higher than usual
        r = a / max(want, 1e-9)
        if r >= 1.4: told.append((.3 + min(.35, (r - 1) / 6), f"{title} gets your late hours", f"{a / n:.0%} of what you do there happens between midnight and 05:00. In the same months, it's {want / n:.0%} everywhere else."))
        elif r <= .6: told.append((.2 + min(.25, (1 - r) / 3), f"{title} is a daytime thing", f"{a / n:.0%} of what you do there happens between midnight and 05:00. In the same months, it's {want / n:.0%} everywhere else."))
    month = lambda ds: (lambda o: [o[d[:7]].add(d) for d in ds] and o)(defaultdict(set)); per = Counter(d[:7] for d in every); tests, pair = [], {}
    for o, ds in days.items():
        if o == s or len(ds) < 20: continue
        both, usual, z = together(month(mine), month(ds), per)
        if both >= 8: tests.append((2 * odds(abs(z)), o)); pair[o] = both, usual, z
    near = sorted(([o, name(o), pair[o][0], round(pair[o][1])] for o in sure(tests)), key=lambda x: -x[2] / max(1, x[3]))
    if near and near[0][2] / max(1, near[0][3]) >= 1.15: o, label, both, usual = near[0]; told.append((.2 + min(.3, both / max(1, usual) - 1), f"{title} and {label} come together", f"You used both on {both:,} days. If they had nothing to do with each other, it would be about {usual:,}."))
    stopped = []
    for k, ds in kinds.items():
        if len(ds) < 20 or k not in DOING: continue
        quiet, (old, *_) = apart(max(ds), max(mine)), gap(ds)
        if quiet >= 60 and quiet > 2 * old: stopped.append([k, DOING[k], max(ds), quiet, old, len(ds)])
    stopped.sort(key=lambda x: -x[5])
    if stopped: k, doing, last, quiet, old, n_ = stopped[0]; told.append((.25 + min(.35, n_ / 1200), f"You stopped {doing}" + ("" if k in ("assistant", "store_search", "map_search") else f" on {title}"), f"The last sign is from {{{last}}}, after {n_:,} days of it. Your longest break before that was {old:,} days. {title} may also have stopped keeping it."))
    return {"told": told, "share": share if len(share) > 1 else [], "with": near[:5], "stopped": stopped[:6]}


def spoken(db):
    """Every search, title, prompt and like as one long string of plain words, to look names up in."""
    return " " + " ".join(re.sub(r"[\W_]+", " ", t) for t, in db.execute("select distinct lower(substr(text,1,200)) from rec where kind in ('search','watch','ai_prompt','ai_search','video_like','post_like','image_search','video_search','game','store_search','profile_search','x_like') and text<>''")) + " "


def traced(db, labels):
    """Which of a company's guesses about you have any trace in what you searched, watched, liked or asked."""
    big = spoken(db); plain = lambda t: re.sub(r"[\W_]+", " ", re.sub(r"\(.*?\)", "", t.lower())).strip()
    yes = [t for t in labels if (p := plain(t)) and f" {p} " in big]; return yes, [t for t in labels if t not in set(yes)]


def advertisers(db):
    """{service: companies that had the owner on a list}"""
    return {k.removesuffix("_advertisers"): set(json.loads(v)) for k, v in rows(db, "select key, value from info where key like '%\\_advertisers' escape '\\'")}


def finish(db, s, d, told):
    """Adds the shared part to one service's page and ranks every finding."""
    b = beside(db, s); return {**d, "told": ranked(told + b.pop("told")), "beside": b}
