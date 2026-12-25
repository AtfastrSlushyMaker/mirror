"""Keeps the pages Mirror has already worked out, so each one is only worked out once per import.
They sit next to the database in their own file, and are thrown away when the database, the code or the private settings change."""
import json, sqlite3, threading, time
from pathlib import Path
import store

HERE = Path(__file__).parent
LIVE = {"records"}   # quick, and different every time


class Answers:
    def __init__(self, path, pages, keep=False):
        self.path, self.pages, self.file = Path(path), pages, Path(path).with_name(Path(path).stem + "-pages.db") if keep else None
        self.lock, self.busy, self.done, self.stamp, self.code = threading.Lock(), {}, {}, None, max((f.stat().st_mtime_ns for d in (HERE, HERE / "analysis", HERE / "local") if d.is_dir() for f in d.iterdir() if f.suffix in (".py", ".json")), default=0)

    def fresh(self):
        """Forget everything when what it was made from has changed. Called with the lock held."""
        stamp = f"{self.path.stat().st_mtime_ns} {self.code}"
        if stamp == self.stamp: return
        self.stamp, self.done = stamp, {}
        if not self.file: return
        try:
            db = sqlite3.connect(self.file)
            try:
                db.execute("create table if not exists page(name text primary key, body blob not null)"); old = db.execute("select body from page where name='stamp'").fetchone()
                if old and old[0] == stamp: self.done = {k: v for k, v in db.execute("select name, body from page where name<>'stamp'")}
                else: db.execute("delete from page"); db.execute("insert into page values('stamp', ?)", (stamp,)); db.commit()
            finally: db.close()
        except sqlite3.Error: self.file = None   # the pages still work, they are just not kept

    def save(self, key, body):
        try:
            db = sqlite3.connect(self.file)
            try: db.execute("insert or replace into page values(?,?)", (key, body)); db.commit()
            finally: db.close()
        except sqlite3.Error: pass

    def get(self, name, args):
        key = json.dumps([name, sorted(args.items())])
        with self.lock:
            self.fresh(); stamp = self.stamp
            if key in self.done: return self.done[key]
            turn = self.busy.setdefault(key, threading.Lock())   # two visits to the same page share one answer, other pages don't wait
        with turn:
            with self.lock:
                if key in self.done: return self.done[key]
            start = time.time(); db = store.read(self.path)
            try: body = json.dumps(self.pages[name](db, args), ensure_ascii=False).encode()
            finally: db.close()
            with self.lock:
                self.busy.pop(key, None)
                if name not in LIVE and stamp == self.stamp:
                    if len(self.done) > 300: self.done = {}
                    self.done[key] = body
                    if self.file and time.time() - start > .15 and not args: self.save(key, body)   # only whole pages, not every person or word looked up
            return body

    def warm(self, names):
        """Work the slow pages out in the background, one at a time."""
        def run():
            for n in names:
                try: self.get(n, {})
                except Exception: pass   # the page itself shows what went wrong when it is opened
                time.sleep(.05)
        threading.Thread(target=run, daemon=True).start()
