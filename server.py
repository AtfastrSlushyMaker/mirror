"""Private site for this computer only. The database is opened read-only."""
import json, re, signal
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
import geo
import logofind
import logos
import sqlpage
from analysis import PAGES
from analysis.common import offset
from analysis.frame import frame
from config import DOCKER, zone
from importer import Importer
from saved import Answers
from store import PHOTOS, Writer, photo
from sources import discover
from topics import topics
from store import read as open_db

PORT, WEB = 8738, Path(__file__).with_name("web")
TYPES = {".js": "text/javascript", ".css": "text/css", ".json": "application/json", ".svg": "image/svg+xml"}
FILES = {"/": ("index.html", "text/html"), **{"/" + p.name: (p.name, TYPES[p.suffix]) for p in WEB.iterdir() if p.suffix in TYPES}}
HEADERS = {"Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", "Referrer-Policy": "no-referrer",
           "Content-Security-Policy": "default-src 'self'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"}


SLOW = ("home", "life", "chapters", "reflexes", "kinds", "meanwhile", "passed", "places", "trails", "evolution", "days", "relations", "graph", "people", "profile", "drift", "eras", "curious", "links", "rhythm", "sleep", "attention", "scrolling", "body", "algorithm", "wrapped", "spotify", "google", "instagram", "messenger", "tiktok", "chatgpt", "claude", "health", "x", "options", "asking", "taste", "games", "channels", "songs", "groups", "facebook", "discord", "travel", "companies", "photos", "frame")


def make(path, port=PORT, keep=False):
    answers, importer = Answers(path, {**PAGES, "frame": lambda db, a: frame(db, lambda name: json.loads(answers.get(name, {})))}, keep), Importer(path); answer, finder = answers.get, logofind.Finder(path)

    class Handler(BaseHTTPRequestHandler):
        def ours(self):
            """Asked for by this computer's own address, so no other website can reach it under a name of its own. Docker may give it another port."""
            p = r"\d{1,5}" if DOCKER else str(self.server.server_address[1]); return bool(re.fullmatch(rf"(127\.0\.0\.1|localhost):{p}", self.headers.get("Host") or ""))

        def do_GET(self):
            if not self.ours(): return self.reply(403, b"Forbidden", "text/plain")
            u = urlsplit(self.path); args = {k: v[0] for k, v in parse_qs(u.query).items()}; name = u.path.removeprefix("/api/")
            if u.path == "/cities.json": return self.reply(200, json.dumps(geo.cities(), ensure_ascii=False).encode(), "application/json")
            if u.path in FILES: f, kind = FILES[u.path]; return self.reply(200, (WEB / f).read_bytes(), kind)
            if u.path == "/api/sql": return self.reply(200, sqlpage.reply(path, args), "application/json")
            if u.path == "/api/services": return self.services()
            if u.path.startswith("/photo/"): return self.photo(u.path[7:])
            if u.path.startswith("/logo/"): pic = finder.picture(u.path[6:]); return self.reply(200, pic[1], pic[0]) if pic else self.reply(404, b"Not found", "text/plain")
            if u.path.startswith("/api/") and (name in PAGES or name == "frame"): return self.reply(200, answer(name, args), "application/json")
            self.reply(404, b"Not found", "text/plain")

        def do_POST(self):
            """The buttons on the Connect page. Only this site's own pages can press them."""
            host = self.headers.get("Host"); n = self.headers.get("Content-Length") or "0"; n = int(n) if n.isdigit() else 0; here = self.ours() and self.headers.get("Origin") == f"http://{host}"
            if here and self.path.startswith("/api/add?"):   # a whole export, which can be gigabytes, so it goes straight to the disk
                said = {k: v[0] for k, v in parse_qs(urlsplit(self.path).query).items()}; made = said.get("made", ""); name, wrong = importer.take(said.get("service"), said.get("name", ""), n, int(made) / 1000 if made.isdigit() and len(made) < 15 else None, self.rfile.read)
                if wrong: self.close_connection = True
                return self.reply(409 if wrong else 200, json.dumps({"error": wrong} if wrong else {"name": name}, ensure_ascii=False).encode(), "application/json")
            sent = self.rfile.read(min(n, 65536))   # read before any answer: Windows drops a connection that is closed with something unread
            if not here: return self.reply(403, b"Forbidden", "text/plain")
            try:
                said = json.loads(sent) if 0 < n <= 65536 else {}
                if n > 65536 or not isinstance(said, dict): raise ValueError
            except ValueError: return self.reply(400, b"Bad request", "text/plain")
            wrong = None
            if self.path == "/api/services": importer.start(without=[str(x) for x in said.get("without") or ()])
            elif self.path == "/api/demo":
                if importer.status()["empty"]: importer.start(demo=True)   # made-up data never replaces real data
            elif self.path == "/api/stop": importer.stop()
            elif self.path == "/api/check" and str(said.get("service")) in {m.LABEL for m in discover()}: return self.reply(200, json.dumps(importer.check(said["service"], [str(x) for x in said.get("files") or ()]), ensure_ascii=False).encode(), "application/json")
            elif self.path == "/api/logos": return self.reply(200, json.dumps(logos.answer(said), ensure_ascii=False, separators=(",", ":")).encode(), "application/json")
            elif self.path == "/api/logos/online": return self.reply(200, json.dumps(finder.answer(said), ensure_ascii=False).encode(), "application/json")   # only sent while the setting is on
            elif self.path == "/api/zone": zone(str(said.get("zone"))); offset.cache_clear()
            elif DOCKER and self.path in ("/api/open", "/api/folder"): wrong = "In Docker, Mirror keeps your files in its volume."
            elif self.path == "/api/open": wrong = importer.open()
            elif self.path == "/api/folder": wrong = importer.choose(said.get("folder"))
            else: return self.reply(404, b"Not found", "text/plain")
            if wrong: return self.reply(409, json.dumps({"error": wrong}, ensure_ascii=False).encode(), "application/json")
            self.services()

        def services(self): self.reply(200, json.dumps(importer.status(), ensure_ascii=False).encode(), "application/json")

        def photo(self, n):
            """Only files the import listed, by number, so no other file can be asked for."""
            db = open_db(path)
            try: r = n.isdigit() and db.execute("select path from media join rec on rec.id=media.rec where media.rowid=?", (int(n),)).fetchone()
            finally: db.close()
            data = photo(r[0]) if r else None
            if data is None: return self.reply(404, b"Not found", "text/plain")
            kind, part = PHOTOS[Path(r[0]).suffix.lower()], re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
            if not part: return self.reply(200, data, kind, {"Accept-Ranges": "bytes"})
            a, b = int(part[1]), min(int(part[2] or len(data)), len(data) - 1)   # a video can only be moved through when it can be asked for in parts
            if a > b: return self.reply(416, b"", kind, {"Content-Range": f"bytes */{len(data)}"})
            self.reply(206, data[a:b + 1], kind, {"Accept-Ranges": "bytes", "Content-Range": f"bytes {a}-{b}/{len(data)}"})

        def reply(self, code, body, kind, extra={}):
            self.send_response(code)
            for k, v in {**HEADERS, "Content-Type": kind + "; charset=utf-8", "Content-Length": str(len(body)), **extra}.items(): self.send_header(k, v)
            try: self.end_headers(); self.wfile.write(body)
            except ConnectionError: pass   # the browser moved on before the answer was ready

        def log_message(self, *a): pass
    class Server(ThreadingHTTPServer): request_queue_size = 128   # a page asks for many things at once, and five waiting is the default
    server = Server(("0.0.0.0" if DOCKER else "127.0.0.1", port), Handler); importer.after = lambda: answers.warm(SLOW)
    if keep: answers.warm(SLOW)
    return server


def run(path, port=PORT):
    zone(); signal.signal(signal.SIGTERM, signal.default_int_handler)   # docker stop asks this way
    if not Path(path).is_file():   # a first visit: an empty database, and the site opens on the Connect page
        Path(path).parent.mkdir(parents=True, exist_ok=True); Writer(path, topics).finish()
    print(f"Mirror is at http://127.0.0.1:{port} (Ctrl+C to stop)", flush=True)
    try: make(path, port, keep=True).serve_forever()
    except KeyboardInterrupt: pass
