"""Finds logos online for names the pack doesn't have. Only used when the person turns on "Look up logos online" in Settings.

Wikidata is asked what a name is and what its official website is. DuckDuckGo's icon service is asked for the icon of that website. Every answer, also "nothing", is kept next to the database, so a name is asked once.
Never sent: anyone the person has written to, called or befriended, accounts they follow that aren't a public page or channel, and anything long, private-looking or adult."""
import json, re, sqlite3, struct, threading, time, urllib.error, urllib.parse, urllib.request
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import store
from logos import KINDS, look, plain

AGENT = {"User-Agent": "mirror-logo-lookup/1.0 (open source app)"}
PEOPLE = ("dm_sent", "dm_received", "chat_sent", "chat_received", "friend", "friend_request", "friend_declined", "unfriend", "follow", "unfollow", "follower", "profile_visit", "profile_search", "call", "call_missed", "voice_chat", "poke", "poke_sent", "reaction_got", "story_answer", "story_like", "unsent", "instant")
CLOSE = PEOPLE[:8] + PEOPLE[13:17]   # people, not the public accounts someone follows
SHARED = re.compile(r"(^|\.)(facebook|twitter|x|instagram|youtube|tiktok|steampowered|steamcommunity|google|apple|archive|blogspot|wordpress|fandom|wikipedia|github|itch|linktr|myspace|tumblr|medium)\.\w+$")   # a page there has the logo of the site, not of the name
HOST = re.compile(r"(?=.{4,100}$)([a-z0-9]([a-z0-9-]*[a-z0-9])?\.)+[a-z][a-z0-9-]*[a-z0-9]")
PUBLIC = ("watch", "page_like")
KEEP, MOST, CLEAR, KNOWN = 90 * 86400, 120, 1.3, {"word": 30}   # how long "nothing" counts, names per request, how far ahead of the next meaning one has to be, and how well known (in languages of Wikipedia)


def fetch(url, data=None):
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=AGENT), timeout=20) as r: return r.read(400_001)


def spellings(n):
    small = {"a", "an", "and", "at", "de", "in", "la", "of", "on", "the", "to"}; words = n.lower().split()
    return {n, n.lower(), n[:1].upper() + n[1:], " ".join(w if i and w in small else w[:1].upper() + w[1:] for i, w in enumerate(words)), *([n.upper()] if len(n) <= 5 else [])}


def question(names):
    lit = lambda s: (lambda q: f"{q}@en {q}@mul")(json.dumps(s, ensure_ascii=False)); values = " ".join(sorted({lit(s) for n in names for s in spellings(n)}))
    # a town has people living in it (P1082), and its website has the logo of the council
    return "SELECT ?n ?i ?s ?w ?h ?g WHERE { VALUES ?n {" + values + "} ?i (rdfs:label|skos:altLabel) ?n; wikibase:sitelinks ?s. FILTER(?s>=5) OPTIONAL{?i wdt:P856 ?w. FILTER NOT EXISTS{?i wdt:P1082 []}} BIND(EXISTS{?i wdt:P31 wd:Q5} AS ?h) BIND(EXISTS{VALUES ?c {wd:Q7889 wd:Q7058673} ?i wdt:P31 ?c} AS ?g) }"


def choose(items, kind):
    """The official websites of what a name means, or none when it isn't clear. Each item: how well known, a person, a game, its addresses."""
    if kind == "game": items = [x for x in items if x[2]]
    items = sorted(items, key=lambda x: -x[0]); person = max([x[0] for x in items if x[1]], default=0)
    if kind == "brand": items = [x for x in items if x[3] and not x[1]]   # it is known to be a company
    if not items or items[0][1] or not items[0][3] or items[0][0] < max(person * CLEAR, KNOWN.get(kind, 0)): return []
    split = [urllib.parse.urlsplit(u) for u in items[0][3]]; hosts = lambda us: {(urllib.parse.urlsplit(u).hostname or "").removeprefix("www.") for u in us}; mine = hosts(items[0][3])
    if any(x[0] * CLEAR > items[0][0] and not hosts(x[3]) & mine for x in items[1:]): return []
    split.sort(key=lambda u: (len(u.path) > 1, len(u.hostname or ""))); out = []
    for u in split:
        h = (u.hostname or "").lower()
        if HOST.fullmatch(h) and not SHARED.search(h): out += [x for x in (h.removeprefix("www."), "www." + h.removeprefix("www.")) if x not in out]
    return out[:4]


def measure(b):
    """What kind of picture it is and how wide, or None when it isn't one."""
    if b[:8] == b"\x89PNG\r\n\x1a\n" and len(b) >= 24: return "image/png", struct.unpack(">I", b[16:20])[0]
    if b[:4] == b"\0\0\1\0" and len(b) >= 22: n = struct.unpack("<H", b[4:6])[0]; return "image/x-icon", max((b[6 + 16 * i] or 256 for i in range(min(n, 20)) if len(b) > 6 + 16 * i), default=0)
    if b[:6] in (b"GIF87a", b"GIF89a"): return "image/gif", struct.unpack("<H", b[6:8])[0]
    if b[:3] == b"\xff\xd8\xff": return "image/jpeg", 32


class Finder:
    def __init__(self, path):
        self.path, self.file = Path(path), Path(path).with_name(Path(path).stem + "-logos.db"); self.lock, self.wait, self.stamp, self.people = threading.Lock(), 0, None, (set(), set(), set())

    def open(self):
        db = sqlite3.connect(self.file); db.execute("create table if not exists name(kind text, name text, host text, at integer, primary key(kind, name))"); db.execute("create table if not exists icon(host text primary key, type text, wide integer, body blob, at integer)"); return db

    def known(self):
        """The names of everyone in the data: whole names, the parts of the names of people written to, and the names that are public pages or channels."""
        stamp = self.path.stat().st_mtime_ns
        if stamp != self.stamp:
            db = store.read(self.path); q = lambda ks: {r[0] for r in db.execute(f"select distinct who from rec where kind in ({','.join('?' * len(ks))})", ks)}
            try:
                voices = {r[0] for r in db.execute("select distinct name from voice")}
                close = q(CLOSE) | voices; both = lambda xs: {y for x in xs for y in (plain(x), plain(x).replace(" ", ""))}   # a username is often the name without spaces
                public = both(q(PUBLIC)) - both(close); whole = both(q(PEOPLE) | close) - public
            finally: db.close()
            self.people = whole, {w for x in close for w in plain(x).split() if len(w) > 2}, public; self.stamp = stamp
        return self.people

    def allowed(self, name, kind):
        whole, parts, public = self.known(); n = plain(name)
        if kind == "site": return bool(HOST.fullmatch(name.lower())) and not name.lower().endswith((".local", ".lan", ".home", ".internal", ".test", ".localhost", ".arpa")) and not store.ADULT.search(name)
        if len(n) < 2 or len(name) > 60 or n in whole or n.replace(" ", "") in whole or re.search(r"[@/\\|]", name) or sum(c.isdigit() for c in name) > 6 or store.ADULT.search(name) or store.mask(name) != name: return False
        return kind in ("game", "channel") or n in public or kind == "brand" and n not in parts or len(n.split()) <= 4 and not set(n.split()) & parts

    def icon(self, hosts):
        """(address, type, width, picture) of the first address that has a logo."""
        for h in hosts:
            try: b = fetch(f"https://icons.duckduckgo.com/ip3/{h}.ico")
            except urllib.error.HTTPError as e:
                if e.code == 404: continue
                raise
            m = measure(b)
            if m and m[1] >= 16 and len(b) <= 400_000: return h, *m, b

    def ask(self, wanted):
        """Look up [(kind, name)] and keep what comes back."""
        hosts = {(k, n): [n.lower().removeprefix("www."), n.lower()] for k, n in wanted if k == "site"}; named = [x for x in wanted if x[0] != "site"]
        for i in range(0, len(named), 40):
            some = named[i:i + 40]; got = defaultdict(dict); rows = json.loads(fetch("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": question({n for _, n in some}), "format": "json"}).encode()))["results"]["bindings"]
            for r in rows: v = got[plain(r["n"]["value"])].setdefault(r["i"]["value"], [int(r["s"]["value"]), r["h"]["value"] == "true", r["g"]["value"] == "true", set()]); "w" in r and v[3].add(r["w"]["value"])
            for k, n in some: hosts[k, n] = choose(list(got[plain(n)].values()), k)
        def one(x):
            try: return x, self.icon(hosts[x]), None
            except (OSError, ValueError) as e: return x, None, e
        with ThreadPoolExecutor(4) as pool: done = list(pool.map(one, hosts))
        db, now = self.open(), int(time.time())
        try:
            for (k, n), found, wrong in done:
                if wrong: continue
                if found: db.execute("insert or replace into icon values(?,?,?,?,?)", (*found, now))
                db.execute("insert or replace into name values(?,?,?,?)", (k, n, found and found[0], now))
            db.commit()
        finally: db.close()
        for _, _, wrong in done:
            if wrong: raise wrong

    def saved(self, wanted):
        db = self.open()
        try: return {(k, n): r for k, n in wanted if (r := db.execute("select name.host, wide, name.at from name left join icon using(host) where kind=? and name=?", (k, n)).fetchone())}
        finally: db.close()

    def answer(self, asked):
        """{kind: [names]} in, {kind: {name: [address, width]}} out."""
        wanted = list(dict.fromkeys((k, n) for k in KINDS for n in (asked.get(k) if isinstance(asked.get(k), list) else ())[:300] if isinstance(n, str) and look(n[:120], k) is None and self.allowed(n, k)))[:MOST]
        with self.lock:
            have, now = self.saved(wanted), time.time(); new = [x for x in wanted if x not in have or have[x][0] is None and now - have[x][2] > KEEP]
            if new and now >= self.wait:
                try: self.ask(new)
                except (OSError, ValueError, KeyError) as e:   # offline, or asked to slow down: what is saved still works
                    after = getattr(e, "headers", None) and e.headers.get("Retry-After") or ""; self.wait = now + max(600, int(after) if after.isdigit() else 0)
                have = self.saved(wanted)
        out = {}
        for (k, n), (host, wide, _) in have.items():
            if host and wide: out.setdefault(k, {})[n] = [host, wide]
        return out

    def picture(self, host):
        if not HOST.fullmatch(host) or not self.file.is_file(): return None
        db = self.open()
        try: return db.execute("select type, body from icon where host=?", (host,)).fetchone()
        finally: db.close()
