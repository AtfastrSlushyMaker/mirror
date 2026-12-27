"""The SQL page: one read-only question at a time, with plain help when it goes wrong, and ready questions made from what is loaded."""
import json, re, secrets, sqlite3, time
from difflib import get_close_matches
from functools import lru_cache
from pathlib import Path

ROWS, SECONDS, ROOM, CELL, AT_ONCE = 500, 10, 8_000_000, 100_000, 4   # most rows, longest run, most text in one answer, longest cell, questions running together
TABLES = {
    "rec": ("Everything that happened, one row per record.", {
        "id": ("number", "The number of the record. Other tables point to it as rec."), "source": ("text", "The service it came from."), "kind": ("text", "What happened, such as search or dm_sent."),
        "ts": ("number", "The exact moment, in seconds since 1970."), "day": ("date", "The day, as 2024-05-08."), "month": ("date", "The month, as 2024-05."), "year": ("number", "The year."),
        "hour": ("number", "The hour on this computer's clock, 0 to 23."), "wd": ("number", "The weekday. 0 is Monday, 6 is Sunday."), "who": ("text", "The person, group, channel or artist. Empty when there is none."),
        "text": ("text", "The words: a message, a search, a title."), "url": ("text", "The link, when there is one.")}),
    "topic": ("The topics a record is about. One record can have several.", {"rec": ("number", "The record, same as rec.id."), "topic": ("text", "The name of the topic.")}),
    "metric": ("Measurements for a day, such as steps.", {"source": ("text", "The service it came from."), "day": ("date", "The day, as 2024-05-08."), "name": ("text", "What was measured."), "value": ("number", "How much.")}),
    "place": ("Where a record happened, or the place it is about.", {"rec": ("number", "The record, same as rec.id."), "lat": ("number", "Latitude."), "lng": ("number", "Longitude."),
        "how": ("text", "device, home, work and guess are places you were at. looked and saved are places on a map."), "name": ("text", "The name of the place, when known.")}),
    "media": ("Photos and videos that belong to a record.", {"rec": ("number", "The record, same as rec.id."), "path": ("text", "The file in your export.")}),
    "voice": ("Who is behind a record when rec.who is a whole group.", {"rec": ("number", "The record, same as rec.id."), "name": ("text", "The person."), "about": ("number", "For a reaction, the message it was given to. Otherwise 0.")}),
    "play": ("How a song or an episode was played on Spotify.", {"rec": ("number", "The record, same as rec.id."), "seconds": ("number", "How long it played."), "album": ("text", "The album."), "picked": ("number", "1 when a tap started it, 0 when it came by itself."), "finished": ("number", "1 when it played to the end."), "shuffle": ("number", "1 when shuffle was on."),
        "device": ("text", "What it played on."), "country": ("text", "The country of the connection, as two letters.")}),
    "info": ("Lists and labels the import kept.", {"key": ("text", "The name of the list."), "value": ("text", "What is in it, often as JSON.")})}
WRITES = {"insert", "update", "delete", "replace", "create", "drop", "alter", "attach", "detach", "pragma", "vacuum", "reindex", "analyze", "begin", "commit", "end", "rollback", "savepoint", "release"}
ALIKE = {"date": "day", "time": "ts", "timestamp": "ts", "weekday": "wd", "person": "who", "sender": "who", "contact": "who", "channel": "who", "service": "source", "app": "source", "type": "kind", "message": "text", "content": "text", "title": "text", "link": "url",
         "record": "rec", "records": "rec", "messages": "rec", "topics": "topic", "places": "place", "photos": "media", "metrics": "metric", "steps": "metric", "plays": "play", "songs": "play"}
FUNCTIONS = "abs avg coalesce count date datetime group_concat instr julianday lag lead length lower ltrim max min nullif printf rank replace round row_number rtrim strftime substr sum total trim upper".split()
WORDS = re.compile(r"""(?P<skip>\s+|--[^\n]*|/\*.*?(?:\*/|\Z))|(?P<quote>'(?:[^']|'')*'?|"(?:[^"]|"")*"?|`[^`]*`?|\[[^\]]*\]?)|(?P<word>[^\W\d]\w*)|(?P<number>\d[\w.]*)|(?P<end>;)|(?P<other>.)""", re.S)
NAMES = {"chatgpt": "ChatGPT", "tiktok": "TikTok", "health": "Apple Health"}
RUNNING = {}   # the id the page gave its question: set to True when Stop is pressed


def words(q): return [(m[0], m.start(), m.end(), m.lastgroup) for m in WORDS.finditer(q) if m.lastgroup != "skip"]
def lit(s): return "'" + str(s).replace("'", "''") + "'"


def guarded(path):
    """Only the views below, over a database file attached under a name nobody can guess. SQLite tells `allow` only what a read is
    called, and a query may call its own `with` table anything, so a known name such as main would be a way in."""
    key = "_" + secrets.token_hex(12)
    db = sqlite3.connect("file::memory:", uri=True); db.text_factory = lambda b: b.decode("utf-8", "replace")
    db.execute(f"attach ? as {key}", (Path(path).resolve().as_uri() + "?mode=ro",))
    for t in TABLES: db.execute(f"create temp view {t} as select * from {key}.{t}")

    def allow(act, a, b, name, inside):
        """Reading only, and only Mirror's own tables."""
        if act == sqlite3.SQLITE_READ: return sqlite3.SQLITE_DENY if a.startswith(("sqlite_", "pragma_", "dbstat", "apart")) else sqlite3.SQLITE_OK
        return sqlite3.SQLITE_OK if act in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, 33) else sqlite3.SQLITE_DENY   # 33 is a recursive select
    db.set_authorizer(allow); db.setlimit(sqlite3.SQLITE_LIMIT_LENGTH, ROOM); db.setlimit(sqlite3.SQLITE_LIMIT_ATTACHED, 0)
    return db


def cell(v):
    if isinstance(v, bytes): return f"[{len(v)} bytes]"
    if isinstance(v, str): return v if len(v) <= CELL else v[:CELL] + "…"
    return str(v) if isinstance(v, float) and v - v != 0 or isinstance(v, int) and abs(v) > 2 ** 53 else v   # infinity and very long numbers don't survive the trip as numbers


def run(path, q, name=""):
    """The answer, or an error with help and the place in the query it is about."""
    say = lambda error, help="", at=None, fix=None, **more: {"error": error, "help": help, "at": at and [len(q[:i].encode("utf-16-le", "replace")) // 2 for i in at], "fix": fix, **more}   # a browser counts an emoji as two
    parts = words(q); stop = next((i for i, w in enumerate(parts) if w[3] == "end"), len(parts))
    if not parts[:stop]: return say("There's no question yet", "Write one, or pick a ready question.")
    if parts[stop + 1:]:
        extra = next((w for w in parts[stop:] if w[3] != "end"), None)
        if extra: return say("One question at a time", "Everything after the first semicolon is a second statement. Remove it or run it on its own.", (extra[1], parts[-1][2]))
    q = q[:parts[stop][1]] if stop < len(parts) else q; first = parts[0]
    if first[0].lower() in WRITES: return say("This page can only read", f"{first[0].upper()} would change something. Start with SELECT or WITH.", first[1:3])
    if len(RUNNING) >= AT_ONCE: return say("Too much is running", "Stop another question or wait a few seconds.")
    name = name or secrets.token_hex(8); RUNNING[name] = False; start = time.time(); db = guarded(path)
    db.set_progress_handler(lambda: RUNNING.get(name) or time.time() - start > SECONDS, 10000)
    try:
        c = db.execute(q); cols, rows, room, cut = [d[0] for d in c.description or []], [], ROOM, False
        for r in c:
            if len(rows) == ROWS or room < 0: cut = True; break
            rows.append([cell(v) for v in r]); room -= sum(len(v) if isinstance(v, str) else 9 for v in rows[-1])
        return {"columns": cols, "rows": rows, "cut": cut, "ms": round((time.time() - start) * 1000)}
    except (sqlite3.Error, sqlite3.Warning, ValueError, OverflowError, MemoryError) as e:
        if RUNNING.get(name): return say("Stopped", f"It ran for {time.time() - start:.1f} seconds.", stopped=True)
        db.set_progress_handler(None, 0); return explain(db, path, q, parts, str(e), say)
    finally: RUNNING.pop(name, None); db.close()


def explain(db, path, q, parts, e, say):
    """SQLite's message in plain words, with the nearest real name when one was mistyped."""
    find = lambda x: next(((a, b) for w, a, b, kind in parts if w.strip('"`[]').lower() == x.lower()), None)
    bare = lambda x: x.split(" - ")[0].strip('"').split(".")[-1]
    near = lambda x, names: ALIKE.get(x.lower()) if ALIKE.get(x.lower()) in names else next(iter(get_close_matches(x.lower(), names, 1, .6)), None)
    if e == "interrupted": return say("That took too long", f"It was stopped after {SECONDS} seconds. Look at one year or one kind, or group before you join.")
    if m := re.match(r"no such table: (.+)", e):
        i = next((i for i, w in enumerate(parts) if w[0].strip("'\"`[]").lower() == "main"), None)
        if m[1].lower().startswith("main.") and i is not None and i + 2 < len(parts): return say("Write the table name without main", "Some records are protected, and the plain name leaves them out.", (parts[i][1], parts[i + 2][2]), parts[i + 2][0])
        x = bare(m[1]); y = near(x, list(TABLES)); return say(f"There's no table called {x}", f"Did you mean {y}?" if y else f"The tables are {', '.join(TABLES)}.", find(x), y)
    if m := re.match(r"no such column: (.+)", e):
        x = bare(m[1]); used = [w[0].lower() for p, w in zip(parts, parts[1:]) if p[0].lower() in ("from", "join") and w[0].lower() in TABLES] or ["rec"]; y = near(x, [c for t in used for c in TABLES[t][1]])
        if x in {str(v) for k in ("source", "kind", "topic") for v, _ in facts(path)["values"][k]}: return say(f"{x} needs quotes", "Put words you are looking for between single quotes.", find(x), lit(x))
        home = next((t for t in TABLES if x.lower() in TABLES[t][1]), None)
        if not y and home and home not in used: return say(f"{x} isn't in {' or '.join(used)}", f"It is in the table {home}.", find(x))
        return say(f"There's no column called {x}", f"Did you mean {y}?" if y else f"{used[0]} has {', '.join(TABLES[used[0]][1])}.", find(x), y)
    if m := re.match(r"no such function: (.+)", e):
        y = next(iter(get_close_matches(m[1].lower(), FUNCTIONS, 1, .6)), None); return say(f"There's no function called {m[1]}", f"Did you mean {y}?" if y else "", find(m[1]), y)
    if m := re.match(r"ambiguous column name: (.+)", e): return say(f"{m[1]} is in more than one table", f"Say which one, such as rec.{bare(m[1])}.", find(bare(m[1])))
    if e == "incomplete input": return say("The question isn't finished", "Something is missing at the end, such as a closing bracket or a condition.", (max(0, parts[-1][1]), parts[-1][2]))
    if m := re.match(r'unrecognized token: "(.*)"$', e, re.S):
        i = q.find(m[1]); return say("A quote is never closed" if m[1][:1] in "'\"`[" else f"{m[1][:20]} doesn't belong here", "Add the missing quote. Inside a word, write a single quote twice." if m[1][:1] in "'\"`[" else "", (i, i + len(m[1])) if i >= 0 else None)
    if m := re.match(r'near "(.*)": syntax error', e, re.S): return say(f"Mirror can't read this from “{m[1]}” on", "Look just before it for a missing comma, a missing word or one too many.", broken(db, q, parts, m[1], e))
    if "prohibited" in e or "not authorized" in e or e.startswith("cannot modify"):
        return say("This page can only read", f"It reads these tables: {', '.join(TABLES)}.", next((w[1:3] for w in parts if w[0].lower() in ("insert", "update", "delete", "load_extension")), None))
    if "binding" in e.lower(): return say("A value is missing", "? and :name wait for a value. Write the value itself.", next((w[1:3] for w in parts if w[0] in "?:@$"), None))
    if "misuse of aggregate" in e or "misuse of window" in e: return say("A total can't be used there", "To filter on a total, put it after GROUP BY in a HAVING, such as having count(*) > 10.")
    if "too big" in e or "too large" in e: return say("One value is too long to show", "Take a piece of it with substr(text, 1, 200).")
    return say("That didn't work", f"SQLite says: {e}.")


def broken(db, q, parts, x, e):
    """Which of several equal words is the wrong one: the first where the question, cut off right after it, fails the same way. Nothing runs, it is only read."""
    lead = "" if parts[0][0].lower() == "explain" else "explain "
    for w, a, b, _ in parts:
        if w != x: continue
        try: db.execute(lead + q[:b])
        except (sqlite3.Error, sqlite3.Warning) as other:
            if str(other) == e: return a, b


@lru_cache(2)
def looked(path, stamp):
    db = guarded(path); ask = lambda s: [list(r) for r in db.execute(s)]
    try:
        held = ask("select source, kind, count(*), min(day), max(day) from rec group by 1, 2 order by 3 desc"); total = lambda i: sorted(((k, sum(r[2] for r in held if r[i] == k)) for k in {r[i] for r in held}), key=lambda x: (-x[1], x[0]))
        values = {"source": total(0), "kind": total(1), "topic": ask("select topic, count(*) from topic group by 1 order by 2 desc, 1"), "name": ask("select name, count(*) from metric group by 1 order by 2 desc, 1"), "how": ask("select how, count(*) from place group by 1 order by 2 desc, 1"), "key": [[r[0], 1] for r in ask("select key from info order by 1")]}
        tables = [{"name": t, "text": text, "rows": sum(r[2] for r in held) if t == "rec" else ask(f"select count(*) from {t}")[0][0], "columns": [[c, *x] for c, x in cols.items()]} for t, (text, cols) in TABLES.items()]
        span = [min(r[3] for r in held), max(r[4] for r in held)] if held else None
        return {"tables": tables, "values": values, "span": span, "coverage": [r[:5] for r in held], "questions": questions(ask, held, values, span), "functions": FUNCTIONS, "limits": [ROWS, SECONDS]}
    finally: db.close()


def facts(path): return looked(str(path), Path(path).stat().st_mtime_ns)


def questions(ask, held, values, span):
    """Ready questions as [group, words, SQL]. Each one needs data that is really there."""
    if not held: return []
    out, kinds = [], dict(values["kind"]); add = lambda group, text, sql: out.append([group, text, sql])
    top, first, last = values["source"][0][0], int(span[0][:4]), int(span[1][:4])
    WEEK = "substr('MonTueWedThuFriSatSun', wd * 3 + 1, 3)"
    if first < last: add("Over time", f"How much is there for each year, {first} to {last}?", "select year, count(*) as records\nfrom rec\ngroup by year\norder by year")
    add("Over time", "Which days were the busiest?", "select day, count(*) as records\nfrom rec\ngroup by day\norder by records desc\nlimit 20")
    add("Over time", f"What time of day is {NAMES.get(top, top.title())} busiest?", f"select hour, count(*) as records\nfrom rec\nwhere source = {lit(top)}\ngroup by hour\norder by hour")
    add("Over time", "Which weekday has the most?", f"select {WEEK} as weekday, count(*) as records\nfrom rec\ngroup by wd\norder by wd")
    if len(values["source"]) > 1: add("Over time", "How did each service grow and fade?", "select year, source, count(*) as records\nfrom rec\ngroup by year, source\norder by year")
    if {"dm_sent", "dm_received"} <= kinds.keys():
        chats = "kind in ('dm_sent', 'dm_received')\n  and who <> '' and who not like '%(group)'"
        add("People", "Who do you message the most?", f"select who,\n  sum(kind = 'dm_sent') as sent,\n  sum(kind = 'dm_received') as received\nfrom rec\nwhere {chats}\ngroup by who\norder by sent + received desc\nlimit 20")
        friend = ask("select who from rec where kind='dm_sent' and who<>'' and who not like '%(group)' group by 1 order by count(*) desc limit 1")
        if friend: add("People", f"How did messages with {friend[0][0]} change?", f"select month,\n  sum(kind = 'dm_sent') as sent,\n  sum(kind = 'dm_received') as received\nfrom rec\nwhere who = {lit(friend[0][0])}\n  and kind in ('dm_sent', 'dm_received')\ngroup by month\norder by month")
        if ask("select 1 from rec where kind='dm_sent' and hour<5 and who<>'' limit 1"): add("People", "Who do you write to after midnight?", "select who, count(*) as messages\nfrom rec\nwhere kind = 'dm_sent' and hour < 5\n  and who <> ''\ngroup by who\norder by messages desc\nlimit 20")
        add("People", "Who did you talk to over the most days?", f"select who, count(distinct day) as days,\n  min(day) as first_day, max(day) as last_day\nfrom rec\nwhere {chats}\ngroup by who\norder by days desc\nlimit 20")
    if "call" in kinds: add("People", "Who do you call the most?", "select who, count(*) as calls\nfrom rec\nwhere kind = 'call' and who <> ''\ngroup by who\norder by calls desc\nlimit 20")
    if "reaction" in kinds: add("People", "Which reactions do you use?", "select text as reaction, count(*) as times\nfrom rec\nwhere kind = 'reaction' and text <> ''\ngroup by text\norder by times desc\nlimit 20")
    if "search" in kinds:
        add("Searched and watched", "What did you search for again and again?", f"select lower(trim(text)) as search, count(*) as times\nfrom rec\nwhere kind = 'search' and text <> ''\ngroup by search\norder by times desc\nlimit 30")
        add("Searched and watched", "What were your first searches?", f"select day, text\nfrom rec\nwhere kind = 'search' and text <> ''\norder by ts\nlimit 30")
    if "watch" in kinds: add("Searched and watched", "Which channels do you watch the most?", "select who, count(*) as videos\nfrom rec\nwhere kind = 'watch' and who <> ''\ngroup by who\norder by videos desc\nlimit 30")
    if "song" in kinds: add("Searched and watched", "Which artists do you come back to?", "select who, count(*) as times\nfrom rec\nwhere kind = 'song' and who <> ''\ngroup by who\norder by times desc\nlimit 20")
    if "ai_prompt" in kinds: add("Searched and watched", "How often do you ask an AI?", "select month, source, count(*) as prompts\nfrom rec\nwhere kind = 'ai_prompt'\ngroup by month, source\norder by month")
    topics = [t for t, _ in values["topic"]]
    if topics:
        add("Topics", "What do you come back to?", "select topic, count(*) as records\nfrom topic\ngroup by topic\norder by records desc")
        add("Topics", f"When was {topics[0]} on your mind?", f"select year, count(*) as records\nfrom rec\njoin topic on topic.rec = rec.id\nwhere topic = {lit(topics[0])}\ngroup by year\norder by year")
    for name, _ in values["name"][:3]: add("Days and places", f"What is a usual day of {name}, month by month?", f"select substr(day, 1, 7) as month, round(avg(value), 1) as a_day\nfrom metric\nwhere name = {lit(name)}\ngroup by month\norder by month")
    if ask("select 1 from place where how in ('looked', 'saved') and name<>'' limit 1"): add("Days and places", "Which places do you look up?", "select name, count(*) as times\nfrom place\nwhere how in ('looked', 'saved') and name <> ''\ngroup by name\norder by times desc\nlimit 30")
    if ask("select 1 from media limit 1"): add("Days and places", "Which months have the most photos?", "select month, count(*) as photos\nfrom media\njoin rec on rec.id = media.rec\ngroup by month\norder by month")
    add("Days and places", "What happened on this date in other years?", f"select day, source, kind, substr(text, 1, 120) as text\nfrom rec\nwhere substr(day, 6) = strftime('%m-%d', 'now', 'localtime')\n  and text <> ''\norder by ts desc\nlimit 100")
    add("A step further", "What were the longest gaps with nothing recorded?", "with days as (select distinct day from rec),\ngaps as (\n  select lag(day) over (order by day) as last_day, day as next_day\n  from days\n)\nselect last_day, next_day,\n  cast(julianday(next_day) - julianday(last_day) as int) - 1 as empty_days\nfrom gaps\nwhere empty_days > 0\norder by empty_days desc\nlimit 20")
    add("A step further", "How does it add up over the months?", "with months as (\n  select month, count(*) as records\n  from rec\n  group by month\n)\nselect month, sum(records) over (order by month) as so_far\nfrom months\norder by month")
    add("A step further", "What is the most common thing each hour?", "with counted as (\n  select hour, kind, count(*) as records,\n    row_number() over (partition by hour order by count(*) desc) as place\n  from rec\n  group by hour, kind\n)\nselect hour, kind, records\nfrom counted\nwhere place = 1\norder by hour")
    return out


def reply(path, args):
    """?about=1 describes the data, ?stop=ID ends a running question, ?q=SQL&id=ID runs one."""
    if args.get("stop"):
        if args["stop"] in RUNNING: RUNNING[args["stop"]] = True
        d = {}
    else: d = facts(path) if args.get("about") else run(path, args.get("q", ""), args.get("id", ""))
    return json.dumps(d, ensure_ascii=False).encode("utf-8", "replace")
