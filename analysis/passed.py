"""Links and words that travelled: sent to the owner and opened, seen and sent on, or typed on more than one service. Posts are matched by the code inside the link, so a shortened or shared address still counts."""
import re, statistics as st
from collections import Counter, defaultdict
from .common import NOBODY, rows
from .phrases import enough
from .watched import ranked

CODES = {"youtube": re.compile(r"(?:youtube\.com/(?:watch\?(?:\S*?&)?v=|shorts/|live/|embed/)|youtu\.be/)([\w-]{11})"), "instagram": re.compile(r"instagram\.com/(?:[\w.]+/)?(?:reels?|p|tv)/([\w-]{6,})"),
         "tiktok": re.compile(r"tiktok(?:v)?\.com/\S*?video/(\d{15,})"), "facebook": re.compile(r"facebook\.com/(?:watch/?\?(?:\S*?&)?v=|reel/|[\w.]+/videos/(?:[\w.-]+/)?)(\d{8,})"), "x": re.compile(r"(?:twitter|x)\.com/\w+/(?:web/)?status/(\d{8,})"), "spotify": re.compile(r"open\.spotify\.com/(?:intl-\w+/)?(?:track|episode)/([A-Za-z0-9]{22})")}
SITE = {"youtube": "YouTube", "instagram": "Instagram", "tiktok": "TikTok", "facebook": "Facebook", "x": "X", "spotify": "Spotify"}
SHORT = re.compile(r"(?:vm|vt)\.tiktok\.com/|fb\.watch/")   # the code is hidden, so these can't be matched
SAW, LIKED = ("watch", "tiktok_watch", "visit", "reel_shown", "video_shown", "post_shown", "listen", "podcast"), ("post_like", "video_like", "post_saved", "x_like", "playlist_add", "repost")
ASK = "('search','video_search','store_search','map_search','ai_search','ai_prompt','profile_search')"


def codes(text): return {(s, c) for s, p in CODES.items() for c in p.findall(text)} if "http" in text or ".com/" in text or "youtu.be" in text else set()


def gather(db):
    """Every link in a chat, and every time the owner saw or liked something, by code."""
    seen, liked, about, blind = defaultdict(list), {}, {}, 0
    for t, k, u, who, text in db.execute(f"select ts, kind, url, who, substr(text,1,140) from rec where kind in {SAW + LIKED} and url<>'' order by ts"):
        for c in codes(u):
            if k in SAW: seen[c].append(t)
            else: liked.setdefault(c, t)
            if (who or text) and (k in ("watch", "post_like", "listen") or c not in about) and not text.startswith("http"): about[c] = (who, text)
    links, had = [], set()
    for t, day, mine, who, name, text, u in db.execute("select ts, day, kind='dm_sent', who, coalesce(voice.name,''), text, url from rec left join voice on voice.rec=rec.id where kind in ('dm_sent','dm_received') and (url<>'' or text like '%http%') order by ts, id"):
        both = f"{text} {u}"; blind += bool(SHORT.search(both))
        for c in codes(both):
            if (c, who, t) not in had: had.add((c, who, t)); links.append((t, day, bool(mine), who, name or who if who.endswith("(group)") else who, c))
    return links, seen, liked, about, blind


def passed(db, a):
    links, seen, liked, about, blind = gather(db); got, sent = [l for l in links if not l[2]], [l for l in links if l[2]]
    since, until = {}, {}
    for (s, _), v in seen.items(): since[s] = min(since.get(s, v[0]), v[0]); until[s] = max(until.get(s, 0), v[-1])
    title = lambda c: about.get(c, ("", ""))
    from .joined import lower, wait
    out = {"n": len(links), "blind": blind, "twice": typed(db)}; told = []
    # What came in. Only where the export says what was watched, and only from the day it starts saying so. Instagram never lists every post seen, so a like stands in for it.
    fate = lambda l: "after" if any(t >= l[0] for t in seen.get(l[5], ())) or liked.get(l[5], 0) >= l[0] else "before" if l[5] in seen or l[5] in liked else "not"
    first, flow = {}, defaultdict(Counter)
    for l in got:
        s = l[5][0]; known = s in ("youtube", "tiktok", "spotify") and l[0] >= since.get(s, 1e18) and l[0] <= until[s] or s == "instagram" and liked
        if known and l[4] not in NOBODY and (l[4], l[5]) not in first: first[l[4], l[5]] = l; flow[l[4]][s, fate(l)] += 1
    people = []
    for w, c in flow.items(): n = sum(c.values()); ways = {k: sum(v for (_, f), v in c.items() if f == k) for k in ("after", "before", "not")}; people.append({"who": w, "n": n, **ways, "low": lower(ways["after"], n)})
    people.sort(key=lambda p: -p["n"]); n = sum(p["n"] for p in people); opened = sum(p["after"] for p in people); least = enough(n, .005, 10); out.update(got=n, opened=opened, people=people[:14], rest={k: sum(p[k] for p in people[14:]) for k in ("n", "after", "before", "not")}, others=max(0, len(people) - 14))
    ok = [p for p in people if p["n"] >= least]
    if len(ok) >= 2 and opened:
        best = max(ok, key=lambda p: p["low"]); others = (opened - best["after"]) / max(1, n - best["n"])
        if best["low"] > others: told.append((.6 + min(.35, best["low"] - others), f"{best['who'].removesuffix(' (group)')} sends what you open", f"You watched or liked {best['after']:,} of the {best['n']:,} links {'from that group' if best['who'].endswith('(group)') else 'they sent'}, after they arrived. For everyone else it's {others:.0%}."))
    speed = [min([t for t in seen.get(l[5], ()) if t >= l[0]] + [t for t in (liked.get(l[5], 0),) if t >= l[0]]) - l[0] for l in first.values() if fate(l) == "after"]
    out["speed"] = st.median(speed) if len(speed) >= 10 else None
    # What went out.
    waits, by, fav = [], defaultdict(list), 0; mine = {}
    for l in sent: mine.setdefault(l[5], l)
    for c, l in mine.items():
        fav += c in liked and liked[c] <= l[0]
        if w := [l[0] - t for t in seen.get(c, ()) if t <= l[0]]: waits.append(min(w)); by[c[0]].append(min(w))
    out.update(sent=len(mine), wait=st.median(waits) if len(waits) >= 10 else None, waits=[[SITE[s], len(v), st.median(v)] for s, v in sorted(by.items(), key=lambda x: -len(x[1])) if len(v) >= 5], spread=spread(waits), liked=fav)
    if out["wait"] is not None: told.append((.45, f"You pass it on after {wait(out['wait'])}", f"That is the usual time between watching something and sending it to someone, over {len(waits):,} links."))
    # What went through, and what came round again.
    came = defaultdict(list); relay = []; routes, back = Counter(), []
    for l in links:
        c = l[5]
        if l[2]:
            if earlier := [g for g in came[c] if not g[2] and g[3] != l[3] and g[0] <= l[0]]: relay.append((earlier[-1], l)); routes[earlier[-1][4], l[3]] += 1
        elif earlier := [g for g in came[c] if g[2] and g[3] != l[3]]: back.append((earlier[0], l))
        came[c].append(l)

    def steps(ls):
        """Each time a link moved. The same thing sent to several chats within a minute is one step."""
        out = []
        for l in ls:
            who, last = l[3] if l[2] else l[4], out[-1] if out else None
            if last and last["you"] == bool(l[2]) and l[0] - last["ts"] <= 60: last["who"] += [who] * (who not in last["who"])
            else: out.append({"you": bool(l[2]), "who": [who], "ts": l[0], "day": l[1]})
        return out
    tale = lambda c, ls: {"site": SITE[c[0]], "by": title(c)[0], "text": title(c)[1], "code": c[1], "steps": ls}
    out["relay"] = {"n": len({l[1][5] for l in relay}), "wait": st.median(l[0] - g[0] for g, l in relay) if relay else None, "routes": [[a, b, k] for (a, b), k in routes.most_common(8) if k > 1 and a not in NOBODY and b not in NOBODY]}
    out["back"] = {"n": len({l[5] for _, l in back})}
    many = sorted(((len({l[4] for l in v if not l[2] and l[4] not in NOBODY}), c) for c, v in came.items()), reverse=True); out["several"] = sum(k > 1 for k, _ in many)
    if back: told.append((.5, f"{out['back']['n']:,} links came back to you", "You sent them to someone, and later somebody else sent you the same one."))
    if relay: told.append((.4, f"{out['relay']['n']:,} links went through you", f"Someone sent them to you and you sent them to someone else, usually {wait(out['relay']['wait'])} later."))
    named = lambda c: title(c)[1] or title(c)[0]; tales, used = [], set()
    for c in [l[5] for _, l in sorted(back, key=lambda p: (not named(p[1][5]), -p[1][0]))][:6] + [c for k, c in many[:12] if k > 2] + [l[5] for _, l in sorted(relay, key=lambda p: (not named(p[1][5]), -p[1][0]))]:
        path = steps([l for l in came[c] if l[2] or l[4] not in NOBODY])
        if c in used or len(path) < 2: continue
        used.add(c); tales.append(tale(c, path[:7]))
        if len(tales) == 9: break
    out["tales"] = tales
    makers = {side: Counter() for side in ("got", "sent")}
    for side, ls in (("got", got), ("sent", sent)):
        for c in {l[5] for l in ls}:
            if title(c)[0]: makers[side][title(c)[0]] += 1
    out["makers"] = [[w, makers["got"][w], makers["sent"][w]] for w in sorted(set(makers["got"]) | set(makers["sent"]), key=lambda w: -makers["got"][w] - makers["sent"][w])[:12] if makers["got"][w] + makers["sent"][w] >= 3]
    both = [[w, g, s] for w, g, s in out["makers"] if g >= 3 and s >= 3]
    if both: w, g, s = both[0]; told.append((.3, f"{w} goes both ways", f"{g:,} of their posts reached you in a chat, and you sent {s:,} of them yourself."))
    if (t := out["twice"])["n"] >= 5 and t["ways"]: x, y, k = t["ways"][0]; told.append((.35, f"From {x} to {y}", f"You typed the same words in both on the same day {k:,} times, {x} first."))
    out["told"] = ranked(told); return out


def spread(waits):
    """How the waiting times fall, from under a minute to over a week."""
    steps = [(60, "under a minute"), (600, "1 to 10 minutes"), (3600, "10 minutes to an hour"), (86400, "1 to 24 hours"), (604800, "1 to 7 days"), (1e18, "over a week")]; c = Counter(next(n for m, n in steps if w < m) for w in waits)
    return [[n, c[n]] for _, n in steps] if len(waits) >= 10 else []


def where(kind, source, url):   # Google writes one question down as a search and as AI Mode, so both are Google
    if kind == "ai_prompt": return {"chatgpt": "ChatGPT", "claude": "Claude", "google": "Gemini", "x": "Grok"}.get(source, source)
    if source == "google": return "Google" if kind == "ai_search" else "YouTube" if "youtube.com" in url or kind == "video_search" else {"store_search": "the Play Store", "map_search": "Maps"}.get(kind, "Google")
    return SITE.get(source, source)


def typed(db):
    """The same words typed on different services on the same day."""
    days = defaultdict(dict)
    for t, d, k, s, x, u in db.execute(f"select ts, day, kind, source, lower(trim(substr(text,1,120))), substr(url,1,40) from rec where kind in {ASK} and length(text) between 4 and 90 and text not like 'http%' order by ts"): days[d, " ".join(x.split())].setdefault(where(k, s, u), t)
    ways, shown = Counter(), []
    for (d, x), v in days.items():
        if len(v) > 1: order = sorted(v, key=v.get); ways[order[0], order[1]] += 1; shown.append((len(v), d, x, [[p, v[p]] for p in order]))
    return {"n": len(shown), "ways": [[x, y, n] for (x, y), n in ways.most_common(8)], "shown": [[d, x, v] for _, d, x, v in sorted(shown, reverse=True)[:8]]}
