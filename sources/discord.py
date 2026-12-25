"""Discord package, read straight from the zip. It only holds what you wrote yourself, so your chats are kept as "chat_sent" and never compared with an answer.
From the activity logs: games, calls, voice rooms and servers. Not used: IP addresses, places guessed from them, email, phone, payments, sign-ins, ads and device details."""
import json, re, unicodedata
from collections import Counter, defaultdict
from datetime import datetime
from . import Box, exports

LABEL = "discord"
HOW = {"get": "One zip called package.", "link": "https://support.discord.com/hc/en-us/articles/360004027692", "wait": "Up to 30 days", "steps": ["In Discord, open User Settings.", "Open Data & Privacy and press Request all of my Data.", "Keep every box ticked, and wait for the email with the link. Leave the zip closed."]}
USED = {"application_closed", "launch_game", "overlay_usage_stats", "leave_voice_channel", "voice_disconnect", "start_listening", "guild_joined", "leave_guild"}
TYPE = re.compile(rb'"event_type":"(\w+)"')
NAMED = re.compile(rb'"(application_id|application_name|game_id|game_name|game|guild_id|guild_name)":"((?:[^"\\]|\\.)+)"')
TAG = re.compile(r"<(?:a?(:\w+:)\d+|@[!&]?(\d+)|#(\d+)|t:\d+(?::\w)?)>")
SIGN = re.compile(r"([!?.$%&;+=~^/>*-]{1,2}|[a-z][!.?$])[a-z]{1,14}(?: |$)", re.I)   # !play, $w, -skip, t!daily
LONGEST, TOUCH = 24 * 3600, 300   # a longer session was a computer left on; pieces of one call this close belong together
SITTING = 3600   # older logs only say when you were in a voice room, so an hour without a sign starts a new visit
STRANGER, GONE = "Unknown Discord user", "A server you left"


def find(folder):
    return exports(folder, r"messages/index\.json$")


def stamp(s):   # every time in the package is UTC, whether it says so or not
    s = str(s).strip('"').replace(" UTC", "").replace("Z", "").replace(" ", "T", 1)[:19]
    return int(datetime.fromisoformat(s + "+00:00").timestamp())


def tidy(name): return " ".join(unicodedata.normalize("NFKC", re.sub("[™®©\ufffd]", "", str(name or ""))).split())   # decorated letters become plain ones, so a name can be searched


def usual(c):
    """The spelling used most, but never one in which a sign turned into a question mark when there is a clean one."""
    return min(c, key=lambda n: ("?" in n and n.replace("?", "") in c, -c[n]))


def number(x):
    try: return float(x or 0)
    except (TypeError, ValueError): return 0


def company(known, n):
    """A group without a name is called after who is in it."""
    more = n - len(known[:3]); return ", ".join(known[:3]) + (f" and {more} more" if more else "") if known else f"Discord group of {n + 1}"


def joined(spans, gap=TOUCH):
    """Overlapping or touching (from, to) pairs as one."""
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + gap: out[-1][1] = max(out[-1][1], b)
        else: out.append([a, b])
    return out


def load(path, w):
    with Box(path) as z:
        at, base = {n.lower(): n for n in z.where}, ""
        def read(rel, other):
            try: return json.loads(z.read(at[base + rel]))
            except (KeyError, ValueError): return other   # not in every package
        user = read("account/user.json", {}); w.step(1, 100)
        rooms, servers = messages(z, at, base, read, user, w); w.step(15, 100)
        logs, apps = events(z, [n for k, n in at.items() if k.startswith(base + "activity/") and k.endswith(".json")], servers, w); known, traits = read("servers/index.json", {}), read("ads/traits.json", {})
    games(logs, apps, user, w); voice(logs, rooms, servers, w)
    for kind, what in (("guild_joined", "server_join"), ("leave_guild", "server_leave")):
        for g, t in sorted({(str(e.get("guild_id")), stamp(e["timestamp"])) for e in logs[kind]}, key=lambda x: x[1]): w.add(LABEL, what, t, servers.get(g, ""))
    w.note("discord_servers", json.dumps(sorted({tidy(v) for v in known.values()}), ensure_ascii=False)); w.note("discord_friends", sum(r.get("type") in ("FRIEND", 1) for r in user.get("relationships") or []))
    labels = {x.split(" > ")[1] for k, v in traits.items() if k.endswith("_genre_names") and isinstance(v, list) for x in v if " > " in str(x)}
    w.note("discord_labels", json.dumps(sorted(labels), ensure_ascii=False)); w.note("discord_guess", traits.get("age_group") or "")


def messages(z, at, base, read, user, w):
    """What you wrote. Returns who or which server each channel belongs to, and the names of servers."""
    mine, people, chans, servers = str(user.get("id")), {str(r.get("id") or r["user"].get("id")): r["user"]["username"] for r in user.get("relationships") or [] if (r.get("user") or {}).get("username")}, [], {k: tidy(v) for k, v in read("servers/index.json", {}).items()}
    titles = read("messages/index.json", {})
    for n in at:
        if n.startswith(base + "messages/") and n.endswith("/channel.json"):
            c = read(n[len(base):], {}); chans.append((n, c)); g = c.get("guild") or {}
            if g.get("id"): servers.setdefault(str(g["id"]), tidy(g.get("name")))
            said = re.fullmatch(r"Direct Message with (.+?)(?:#\d+)?", str(titles.get(str(c.get("id"))) or "")); other = [str(r) for r in c.get("recipients") or [] if str(r) != mine]
            if said and len(other) == 1 and said[1] != "Unknown Participant": people.setdefault(other[0], said[1])
    rooms, said = {}, []
    for i, (n, c) in enumerate(chans):
        g = c.get("guild") or {}; kind = "server_message" if g or str(c.get("type")).startswith(("GUILD", "PUBLIC", "PRIVATE")) else "chat_sent"; other = [str(r) for r in c.get("recipients") or [] if str(r) != mine]
        who = servers.get(str(g.get("id"))) or GONE if kind == "server_message" else f"{c.get('name') or company([people[r] for r in other if r in people], len(other))} (group)" if "GROUP" in str(c.get("type")) else people.get(other[0], STRANGER) if other else STRANGER
        rooms[str(c.get("id"))] = who, kind == "server_message"
        for m in sorted(read(n[len(base):].replace("channel.json", "messages.json"), []), key=lambda m: m["Timestamp"]):
            text = TAG.sub(lambda x: x[1] or (f"@{people.get(x[2], 'someone')}" if x[2] else "#channel" if x[3] else ""), m.get("Contents") or "").strip()
            said.append((kind, stamp(m["Timestamp"]), who, text or ("[file]" if m.get("Attachments") else "[sticker]")))
        if not i % 20: w.step(1 + 14 * i / len(chans), 100)
    signs, firsts = orders([t for k, _, _, t in said if k == "server_message"])
    for kind, t, who, text in said:
        m = SIGN.match(text); bot = kind == "server_message" and (m and m[1] in signs or text.casefold().split(" ")[0] in firsts); w.add(LABEL, "bot_command" if bot else kind, t, who, text)
    return rooms, servers


def events(z, files, servers, w):
    """The useful lines of the activity logs. The same event is often written in two or three files."""
    logs, seen, apps, total, done = defaultdict(list), set(), defaultdict(Counter), sum(z.size(n) for n in files) or 1, 0
    for n in files:
        for i, line in enumerate(z.open(n)):
            done += len(line)
            if not i % 20000: w.step(15 + 80 * done / total, 100)
            if b"_name" in line or b'"game":' in line:
                d = {k.decode(): json.loads(b'"' + v + b'"') for k, v in NAMED.findall(line)}
                for a, b in (("application_id", "application_name"), ("game_id", "game_name"), ("game_id", "game"), ("application_id", "game_name")):
                    if d.get(a) and d.get(b, "null") not in ("null", "None"): apps[d[a]][tidy(d[b])] += 1
                if d.get("guild_id") and d.get("guild_name"): servers.setdefault(d["guild_id"], tidy(d["guild_name"]))
            m = TYPE.search(line)
            if not m or m[1].decode() not in USED: continue
            try: e = json.loads(line)
            except ValueError: continue   # a line that was cut off
            if e.get("event_id") in seen or not e.get("timestamp"): continue
            seen.add(e.get("event_id")); logs[m[1].decode()].append(e)
    return logs, apps


def orders(texts):
    """How this person calls bots: the signs and first words that open the same few orders again and again, such as "!play" or "pls fish"."""
    signs, firsts = Counter(), defaultdict(Counter)
    for t in texts:
        if m := SIGN.match(t): signs[m[1]] += 1
        else:
            word, _, rest = t.casefold().partition(" ")
            if word.isalpha() and rest: firsts[word][rest.split()[0]] += 1
    # A word people simply like to start with is followed by many different words. A bot only knows a few.
    return {s for s, n in signs.items() if n >= 10}, {w for w, c in firsts.items() if sum(c.values()) >= 100 and sum(n for _, n in c.most_common(25)) >= .8 * sum(c.values()) and c.most_common(1)[0][1] < .6 * sum(c.values()) and len(w) < 8}


def games(logs, apps, user, w):
    """One record per sitting with a game, with its minutes when Discord timed it."""
    best = {a: usual(c) for a, c in apps.items()}; also = {}
    for a, c in apps.items():
        for n, k in c.items(): also.setdefault(n.casefold(), Counter())[best[a]] += k
    call = lambda n: also[tidy(n).casefold()].most_common(1)[0][0] if tidy(n).casefold() in also else tidy(n)
    best = {a: call(n) for a, n in best.items()}; tools = {call(e["game_name"]) for e in logs["overlay_usage_stats"] if str(e.get("game_is_launcher")).lower() == "true" and e.get("game_name")}
    spans, unnamed = defaultdict(list), 0
    def add(name, end, seconds):
        if name and name not in tools and 0 < seconds <= LONGEST: spans[name].append((end - int(seconds), end))
    for e in logs["application_closed"]:
        name = best.get(str(e.get("application_id"))); unnamed += not name; add(name, stamp(e["timestamp"]), number(e.get("activity_duration_s")))
    for e in logs["overlay_usage_stats"]:
        if e.get("game_name"): add(call(e["game_name"]), stamp(e["timestamp"]), number(e.get("game_duration")) / 1000)
    timed = {n: joined(v) for n, v in spans.items()}; opened = defaultdict(list)
    for e in logs["launch_game"]:
        if e.get("game") and call(e["game"]) not in tools: opened[call(e["game"])].append(stamp(e["timestamp"]))
    day = Counter(); every = [(a, b, n) for n, v in timed.items() for a, b in v]
    for n, ts in opened.items():
        for a, _ in joined([(t, t) for t in ts], SITTING):
            if not any(x - TOUCH <= a <= y + TOUCH for x, y in timed.get(n, ())): every.append((a, a, n))
    for a, b, n in sorted(every): w.add(LABEL, "game", a, n, f"{max(1, round((b - a) / 60))} min" if b > a else "")
    for a, b in joined([(a, b) for a, b, _ in every if b > a], 0): spread(day, a, b)
    for d, m in sorted(day.items()): w.measure(LABEL, d, "minutes playing", round(m, 1))
    life = [[best[str(g["application_id"])], round(g["total_duration"] / 3600, 1), str(g.get("last_played_at") or "")[:10]] for g in user.get("user_activity_application_statistics") or [] if str(g.get("application_id")) in best and g.get("total_duration")]
    w.note("discord_games", json.dumps(sorted((g for g in life if g[0] not in tools), key=lambda g: -g[1]), ensure_ascii=False)); w.note("discord_games_unnamed", unnamed)


def spread(day, a, b):
    """Minutes per day of this computer's clock, for something that may run past midnight."""
    while a < b:
        t = datetime.fromtimestamp(a); left = 86400 - t.hour * 3600 - t.minute * 60 - t.second; to = min(b, a + left); day[t.date().isoformat()] += (to - a) / 60; a = to


def voice(logs, rooms, servers, w):
    """Calls with a person or group, and visits to a server's voice rooms. Watching someone's stream happens inside one, so it isn't counted again."""
    spans, seen, most = defaultdict(list), defaultdict(list), defaultdict(int)
    def place(e):
        c = str(e.get("channel_id") or e.get("channel")); g = e.get("guild_id") or e.get("guild") or e.get("server")
        if c in rooms: return rooms[c]
        return (servers.get(str(g)) or GONE, True) if g or str(e.get("channel_type")) in ("2", "13") else (STRANGER, False)
    for kind in ("leave_voice_channel", "voice_disconnect"):
        for e in logs[kind]:
            s = number(e.get("duration")) / 1000
            if e.get("context", "default") in ("default", None) and 0 < s <= LONGEST: end = stamp(e["timestamp"]); p = place(e); spans[p].append((end - int(s), end)); most[p, end] = max(most[p, end], int(number(e.get("max_voice_state_count"))))
    timed = {p: joined(v) for p, v in spans.items()}; first = min((a for v in timed.values() for a, _ in v), default=float("inf"))
    for e in logs["start_listening"]:
        t = stamp(e["timestamp"])
        if t < first: seen[place(e)].append((t, t))
    every = [(a, b, p) for p, v in timed.items() for a, b in v] + [(a, a, p) for p, v in seen.items() for a, _ in joined(v, SITTING)]; day = Counter()
    for a, b, (who, server) in sorted(every):
        crowd = max((n for (p, end), n in most.items() if p == (who, server) and a <= end <= b), default=0) if b > a else 0
        w.add(LABEL, "voice_chat" if server else "call", a, who, (f"{max(1, round((b - a) / 60))} min" + (f", up to {crowd} people" if crowd > 1 else "")) if b > a else "")
    for a, b in joined([(a, b) for a, b, _ in every if b > a], 0): spread(day, a, b)
    for d, m in sorted(day.items()): w.measure(LABEL, d, "minutes in voice", round(m, 1))
