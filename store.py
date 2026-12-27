"""One database for every export. Only `cli.py import` writes to it; everything else opens it read-only."""
import json, re, sqlite3, zipfile
import time
from datetime import datetime
from functools import lru_cache
from pathlib import Path
from config import local
from topics import anywhere

PHOTOS = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".gif": "image/gif", ".webp": "image/webp", ".mp4": "video/mp4"}

# Days and hours follow the time zone set on this computer. After moving to another zone, import again.
SCHEMA = """
create table rec(id integer primary key, source text not null, kind text not null, ts integer not null, day text not null, month text not null,
  year integer not null, hour integer not null, wd integer not null, who text not null, text text not null, url text not null);
create table topic(rec integer not null, topic text not null);
create table metric(source text not null, day text not null, name text not null, value real not null);
create table place(rec integer not null, lat real not null, lng real not null, how text not null, name text not null);
create table media(rec integer not null, path text not null);
create table voice(rec integer not null, name text not null, about integer not null);
create table play(rec integer primary key, seconds integer not null, album text not null, picked integer, finished integer, shuffle integer, device text not null, country text not null);
create table apart(slot integer primary key);
create table info(key text primary key, value text not null);
"""
INDEXES = """
create index rec_kind on rec(kind, ts); create index rec_day on rec(day); create index rec_who on rec(who, kind);
create index topic_topic on topic(topic, rec); create index topic_rec on topic(rec); create index place_rec on place(rec); create index media_rec on media(rec); create index voice_rec on voice(rec); create index voice_name on voice(name); create index voice_about on voice(about); create index metric_name on metric(name, day);
"""
# Things the owner looked up or did, on any service. With an adult word in them they are never stored. What other people sent is not looked at.
LOOKUPS = {"search", "image_search", "image_view", "visit", "lens", "ai_search", "auto_search", "video_search", "profile_search", "store_search"}
DID = {"dm_sent", "chat_sent", "server_message", "ai_prompt", "assistant", "post_like", "post_saved", "story_like", "comment", "comment_like", "follow", "watch", "video_like", "video_dislike"}
ADULT = re.compile("|".join([r"porn|hentai|\bxxx\b|xvideos|xnxx|xhamster|chaturbate|onlyfans|\bnsfw\b|rule ?34|blowjob|\bmilf\b|\bnudes?\b|\bnaked\b|\bsex (video|tape|scene)|masturbat|\bfap\b", *local("hide.json")]), re.I)   # local/hide.json: more words to leave out, as a list
RUDE = anywhere(ADULT.pattern)
SECRETS = [re.compile(p) for p in (
    r"(?<=://)[^/\s:@]+:[^/\s@]+(?=@)", r"(?i)(?<=bearer) +[\w.-]{20,}", r"(?i)(?<=_pass)\s*[:=]\s*\S+", r"(?i)(?:secret|api[_-]?key|token)[\w-]*['\"]?\s*[:=]\s*['\"]?[\w-]{16,}",
    r"\b(?:gh[pousr]_|github_pat_|sk-|xox[abp]-|AIza|AKIA|glpat-)[\w-]{12,}", r"\beyJ[\w-]{10,}\.[\w-]{10,}\.[\w-]+",
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]*?(?:-----END [A-Z ]*PRIVATE KEY-----|\Z)",
    r"(?i)(?<=\b(?:pass|pswd))\s*[:=]\s*\S+", r"(?i)(?<=password)(?:\s+is|\s*[:=])\s*\S+", r"(?i)(?<=\bmot de passe)(?:\s+est|\s*[:=])\s*\S+", r"(?i)(?<=\bmdp)\s*[:=]?\s*\S+")]
TABLES = ("rec", "topic", "metric", "place", "media", "voice", "play")
HINT = anywhere(r"://[^/\s:@]+:|bearer|pass|pswd|mdp|secret|api|token|gh[pousr]_|github_pat_|sk-|xox[abp]-|glpat-|aiza|akia|eyj|-----begin")   # without one of these there is nothing to hide
PHRASE = re.compile(r"(?:\b(?:\d{1,2}[.):]?\s*)?[a-z]{3,8}\b[\s,]*){12,24}")


def mask(text):
    """Hide passwords, tokens and anything shaped like a wallet recovery phrase."""
    if HINT(text):
        for p in SECRETS: text = p.sub(" [hidden]", text)
    if len(text) < 36: return text   # twelve words of three letters
    words = re.sub(r"\d+[.):]?|,", " ", text).split()
    if len(words) in (12, 15, 18, 21, 24) and PHRASE.fullmatch(text.strip()): return "[hidden: looks like a recovery phrase]"
    return text


@lru_cache(256)
def whole(path): return Path(path).resolve()


class Writer:
    def __init__(self, path, topics):
        self.path, self.new = Path(path), Path(str(path) + ".new")
        self.new.unlink(missing_ok=True)
        self.db, self.topics, self.rows, self.tags, self.n, self.counts, self.alias, self.seen, self.voices, self.tell = sqlite3.connect(self.new), topics, [], [], 0, {}, {}, set(), [], None   # alias: usernames a source could tie to a chat
        self.missed = 0   # photos an export names but doesn't hold
        self.db.executescript("pragma journal_mode=off; pragma synchronous=off;" + SCHEMA)

    def step(self, done, of):
        """A reader says how far it is. cli.py listens."""
        if self.tell and of: self.tell(min(1, done / of))

    def mark(self):
        """A point to go back to when an export turns out to be broken."""
        self.flush(); last = {t: self.db.execute(f"select coalesce(max(rowid),0) from {t}").fetchone()[0] for t in TABLES}
        return self.n, dict(self.counts), dict(self.alias), set(self.seen), last, self.db.execute("select key, value from info").fetchall()

    def undo(self, mark):
        self.n, self.counts, self.alias, self.seen, last, info = mark; self.rows, self.tags, self.voices = [], [], []
        for t, n in last.items(): self.db.execute(f"delete from {t} where rowid>?", (n,))
        self.db.execute("delete from info"); self.db.executemany("insert into info values(?,?)", info)

    def add(self, source, kind, ts, who="", text="", url="", tags=()):
        if not ts: return
        t = datetime.fromtimestamp(ts); who, text, url = who or "", text or "", url or ""
        if (kind in LOOKUPS or kind in DID) and (RUDE(text) or RUDE(url)):   # left out. Only the quarter of an hour is kept, so ordinary-looking words typed around it stay off the pages too
            self.db.executemany("insert or ignore into apart values(?)", [(int(ts) // 900 + i,) for i in (-1, 0, 1)]); return
        self.n += 1; self.counts[source, kind] = self.counts.get((source, kind), 0) + 1
        self.rows.append((self.n, source, kind, int(ts), f"{t.year}-{t.month:02}-{t.day:02}", f"{t.year}-{t.month:02}", t.year, t.hour, t.weekday(), who[:200], mask(text)[:4000], mask(url)[:500]))
        self.tags += [(self.n, x) for x in self.topics(kind, who, text, tags)]
        if len(self.rows) >= 20000: self.flush()
        return self.n

    def place(self, rec, lat, lng, how, name=""):
        """Where a record happened. how is device, home, work or guess for places the owner was at, looked or saved for places on a map."""
        if rec: self.db.execute("insert into place values(?,?,?,?,?)", (rec, float(lat), float(lng), how, name or ""))

    def once(self, *key):
        """False when another export already gave the same message."""
        k = hash(key); new = k not in self.seen; self.seen.add(k); return new

    def voice(self, rec, name, about=0):
        """The person behind a record when `who` is a whole group. For a reaction, about is the message it was given to."""
        if rec: self.voices.append((rec, name or "", about or 0))

    def play(self, rec, seconds, album="", picked=None, finished=None, shuffle=None, device="", country=""):
        """How a song or an episode was played: for how long, whether it took a tap to start, and whether it reached the end. None when the export doesn't say."""
        if rec: self.db.execute("insert into play values(?,?,?,?,?,?,?,?)", (rec, round(seconds), album or "", picked, finished, shuffle, device or "", country or ""))

    def picture(self, rec, path, inside=None):
        """A photo or video that belongs to a record: a file in the export folder, or a file inside a zip. Voice notes and documents are skipped."""
        if inside:
            if rec and Path(inside).suffix.lower() in PHOTOS: self.db.execute("insert into media values(?,?)", (rec, f"{whole(path)}|{inside}"))
            return
        if rec and Path(path).suffix.lower() in PHOTOS and Path(path).is_file(): self.db.execute("insert into media values(?,?)", (rec, str(Path(path).resolve())))

    def measure(self, source, day, name, value): self.db.execute("insert into metric values(?,?,?,?)", (source, day, name, float(value)))
    def note(self, key, value): self.db.execute("insert or replace into info values(?,?)", (key, str(value)))

    def flush(self):
        self.db.executemany("insert into rec values(?,?,?,?,?,?,?,?,?,?,?,?)", self.rows); self.db.executemany("insert into topic values(?,?)", self.tags)
        self.db.executemany("insert into voice values(?,?,?)", self.voices); self.rows, self.tags, self.voices = [], [], []

    def merge(self):
        """One person under one name. The same letters on two services count as the same person; local/people.json adds others: {"nickname": "Full name"}."""
        names, mine = {}, local("people.json"); alias = {a: mine.get(b, b) for a, b in self.alias.items()} | mine
        for who, s, n in self.db.execute("select who, source, count(*) from rec where kind in ('dm_sent','dm_received','chat_sent') and who<>'' and who not like '%(group)' group by 1,2 order by 3 desc").fetchall():
            key = "".join(x for x in who.lower() if x.isalpha()); first = names.setdefault(key, (who, s))
            if len(key) > 7 and first[0] != who and first[1] != s: alias.setdefault(who, first[0])
        self.db.execute("create temp table same(a text primary key, b text)"); self.db.executemany("insert into same values(?,?)", alias.items())   # one pass over the records, however many names there are
        self.db.execute("""update rec set who=(select b from same where a=who) where who in (select a from same) and kind in ('dm_sent','dm_received','chat_sent','call','call_missed','unsent','chat_event','reaction','reaction_got','reaction_sent','follow','unfollow','follower','story_like','instant','post_like','comment','comment_like',
            'friend','unfriend','friend_request','friend_declined','friend_asked','profile_visit','poke','poke_sent')""")
        self.db.execute("update voice set name=(select b from same where a=name) where name in (select a from same)")
        self.db.executemany("update rec set who=replace(who, ?, ?) where who like '%(group)' and instr(who, ?)", [(a, b, a) for a, b in mine.items()])
        for k, v in self.db.execute("select key, value from info where key like '%_groups'").fetchall():
            if v.startswith("{"): self.note(k, json.dumps({g: sorted({alias.get(m, m) for m in ms}) for g, ms in json.loads(v).items()}, ensure_ascii=False))

    def finish(self, last=lambda: None):
        """The new database replaces the old one only after everything worked."""
        self.flush(); self.merge(); from sorting import fill; fill(self.db); self.db.executescript(INDEXES + "analyze;"); last(); self.db.commit(); self.db.close()
        for left in range(40, -1, -1):   # Windows refuses while a page is reading the old one, so wait for it
            try: self.new.replace(self.path); break
            except PermissionError:
                if not left: raise
                time.sleep(.25)

    def abandon(self): self.db.close(); self.new.unlink(missing_ok=True)


@lru_cache(8)
def archive(path): return zipfile.ZipFile(path)


def opened(path): f, _, inside = path.partition("|"); return archive(f).open(inside) if inside else open(f, "rb")
def size(path): f, _, inside = path.partition("|"); return archive(f).getinfo(inside).file_size if inside else Path(f).stat().st_size


def photo(path):
    """The bytes of one listed photo or video, from a file or from inside a zip, or None when it is gone."""
    f, _, inside = path.partition("|")
    if Path(inside or f).suffix.lower() not in PHOTOS or not Path(f).is_file(): return None
    if not inside: return Path(f).read_bytes()
    with zipfile.ZipFile(f) as z: return z.read(inside) if inside in z.namelist() else None


def read(path):
    db = sqlite3.connect(Path(path).resolve().as_uri() + "?mode=ro", uri=True, check_same_thread=False); db.row_factory = sqlite3.Row
    db.execute("pragma mmap_size=268435456"); db.execute("pragma cache_size=-65536"); db.execute("pragma temp_store=memory")   # read the file in place instead of in small pieces
    if not db.execute("select 1 from sqlite_master where name='play'").fetchone(): db.execute("create temp table play(rec integer primary key, seconds, album, picked, finished, shuffle, device, country)")   # a database from before Mirror could read songs
    return db
