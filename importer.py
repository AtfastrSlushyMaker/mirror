"""Runs the same import as cli.py from the Connect page, one at a time, and reports what is in the folder and how it is going."""
import filecmp, json, os, re, shutil, subprocess, sys, threading, time
from pathlib import Path
import sources
from cli import before, stamp
from config import DATA, DB, DOCKER, remember, zone
from sources.later import LATER, NICE, look, unzipped
from store import read as open_db

QUIET = getattr(subprocess, "CREATE_NO_WINDOW", 0); SCAN = 2   # seconds a look at the folder stays good
ASK = "import tkinter as t; from tkinter import filedialog as f; r=t.Tk(); r.withdraw(); r.attributes('-topmost', True); import sys; sys.stdout.reconfigure(encoding='utf-8'); print(f.askdirectory(parent=r, title='Choose the folder with your exports', mustexist=True))"


def allowed(said):
    """A folder somebody chose, checked. Gives (folder, None) or (None, what is wrong with it)."""
    said = str(said).strip().strip('"')
    if not said: return None, "Type or paste the full path of a folder."
    if said.startswith(("\\\\", "//")): return None, "Folders on a network address can't be used. Give the network folder a drive letter, or copy your exports to this computer."
    p = Path(said).expanduser()
    if not p.is_absolute(): return None, "That isn't a full path. It should start with a drive or a slash, like the address at the top of a file window."
    if not p.is_dir(): return None, "There is no folder there. Check the spelling, or create it first."
    p = p.resolve(); home = Path.home().resolve(); system = [Path(os.environ[k]).resolve() for k in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)") if os.environ.get(k)]
    if p == Path(p.anchor) or p == home or p in home.parents or any(p == s or s in p.parents for s in system): return None, "That holds much more than exports. Make a folder just for them and choose that one."
    if len(sources.walk(p)) > sources.MANY: return None, f"There are more than {sources.MANY:,} files in there. Choose a folder that only holds your exports."
    return p, None


def free(folder, name):
    """A place for a new file that never replaces one that is there."""
    at, n = folder / name, 1
    while at.exists(): at = folder / f"{Path(name).stem} ({n}){Path(name).suffix}"; n += 1
    return at


class Importer:
    def __init__(self, path, folder=None):
        self.path = Path(path).resolve(); self.real = self.path == DB.resolve(); self.folder = Path(folder or (DATA if self.real else self.path.parent)).resolve()
        self.lock, self.look_lock, self.lines, self.state, self.job, self.after = threading.Lock(), threading.Lock(), [], "idle", None, None
        self.run, self.kept, self.seen, self.asking = {}, (None, None), (0, None, None), threading.Lock(); self.taken = set()

    def start(self, demo=False, without=()):
        with self.lock:
            if self.state == "running": return False
            without = [m.LABEL for m in sources.discover() if m.LABEL in without]
            self.state, self.lines, self.run = "running", [], {"started": time.time(), "demo": demo, "services": {}, "weights": {}, "known": False}
            self.job = subprocess.Popen([sys.executable, "-X", "utf8", "-u", str(Path(__file__).with_name("cli.py")), "--db", str(self.path), *(["demo"] if demo else ["import", str(self.folder), "--events", *(["--without", *without] if without else [])])],
                                        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace", creationflags=QUIET)
            threading.Thread(target=self.follow, args=(self.job,), daemon=True).start(); return True

    def stop(self):
        """Stops the import. The old database is only ever replaced at the very end, so nothing is lost."""
        with self.lock:
            if self.state != "running": return
            self.run["stopped"] = True; self.job.terminate()

    def follow(self, job):
        for line in job.stdout:
            if line.startswith("@{"): self.heard(json.loads(line[1:]))
            else: self.lines.append(line.rstrip())
        failed = job.wait(); self.run["seconds"] = round(time.time() - self.run["started"], 1); self.seen = (0, None, None)
        if failed: self.path.with_name(self.path.name + ".new").unlink(missing_ok=True)
        self.state = "stopped" if failed and self.run.get("stopped") else "failed" if failed else "done"
        if self.state == "done" and self.after: self.after()

    def heard(self, e):
        r, s = self.run, e.get("service"); mine = r["services"].setdefault(s, {}) if s else {}; what = e.pop("what")
        if what == "plan": r["weights"], r["known"], r["finish"] = dict(e["services"]), e["known"], e["finish"]
        elif what == "reading": r["now"] = s; mine.update(state="reading", part=0, records=0, started=time.time(), file=e["file"])
        elif what == "part": mine.update(part=e["part"], records=e["records"])
        elif what == "read": mine.update(state="read", part=1, records=e["records"], seconds=e["seconds"])
        elif what == "problem": mine.update(state="failed", part=1, text=e["text"])
        elif what == "finishing": r["now"], r["finishing"] = None, time.time()
        elif what == "stopped": r["lost"] = e["lost"]
        elif what == "done": r["result"] = e

    def going(self):
        """How far a running import is, and the time left when the last import showed how long each service takes."""
        r = self.run
        if not r: return None
        w = r["weights"]; total = sum(w.values()); end = r.get("finish") or (total * .08 if total else 0); done = sum(n * r["services"].get(s, {}).get("part", 0) for s, n in w.items()); spent = time.time() - r["started"]
        if r.get("finishing"): done += end * min(.95, (time.time() - r["finishing"]) / max(1, r.get("finish") or 4))
        part = done / (total + end) if total else 0; left = None
        if r["known"] and self.state == "running": left = round(max(1, (total + end) - done) * (max(.5, min(3, spent / done)) if done > 3 else 1))
        return {**{k: r.get(k) for k in ("now", "services", "lost", "result", "demo")}, "part": round(min(.99, part) if self.state == "running" else 1, 3), "elapsed": round(r.get("seconds", spent), 1), "left": left, "finishing": bool(r.get("finishing"))}

    def holds(self):
        """What the database has, worked out once per import."""
        stat = self.path.stat(); key = stat.st_mtime_ns, stat.st_size
        if self.kept[0] != key:
            db = open_db(self.path)   # a phone that only counted steps has no records, and still isn't empty
            try: have = {r[0]: tuple(r)[1:] for q in ("select source, count(*), min(day), max(day), count(distinct name) from metric group by 1", "select source, count(*), min(day), max(day), count(distinct kind) from rec group by 1") for r in db.execute(q)}; made_up = bool(db.execute("select 1 from info where key='demo'").fetchone())
            finally: db.close()
            self.kept = key, (have, made_up, before(self.path)[1], stat.st_mtime)
        return self.kept[1]

    def inside(self):
        """What is in the folder: the exports of each service, and the files nobody can read."""
        with self.look_lock, sources.held():
            at, folder, out = self.seen
            if out and folder == self.folder and time.time() - at < SCAN: return out
            all, claimed, found = sources.walk(self.folder), set(), {}
            for m in sources.discover():
                try: places = m.find(self.folder); found[m.LABEL] = [{"name": p.name, "made": p.made, "note": m.check(p) if hasattr(m, "check") else None, "at": [str(x) for x in p.parts], **stamp(p)} for p in reversed(places)]
                except OSError: found[m.LABEL] = []; continue   # a file went away meanwhile. The next look is seconds away.
                claimed |= {f for e in places for p in e.parts for f in ([p] if p.is_file() or p != self.folder else e.files())}
            inner = tuple(str(c) + os.sep for c in claimed if c.is_dir())
            other = [{"file": p.name, "service": x[0], "what": x[1], "text": x[2]} for p in all if p.suffix != ".json" and p not in claimed and not str(p).startswith(inner) and (x := look(p))]
            for zipped in [o for o in other if o["what"] in ("unknown", "partly") and (self.folder / o["file"]).with_suffix("") in claimed]: other.remove(zipped)
            loose = [{"file": at.name, "service": s, "what": what, "text": text} for at, s, what, text in unzipped(all) if at not in claimed]
            self.seen = time.time(), self.folder, (found, other + loose); return self.seen[2]

    def status(self):
        """Everything the Connect page shows. While an import runs, the folder isn't looked at again."""
        have, made_up, last, changed = self.holds(); found, other = self.seen[2] if self.state == "running" and self.seen[2] else self.inside(); out = []; readers = last.get("readers", {})
        for m in sources.discover():
            s = m.LABEL; n, a, b, kinds = have.get(s, (0, None, None, 0)); exports = found.get(s, []); top = exports[0] if exports else None; bad = [o for o in other if o["service"] == s]; ways = [x.LABEL for x in sources.discover() if s in getattr(x, "ALSO", ())]
            if not top: state = "problem" if any(o["what"] in ("format", "broken", "partly", "unzipped") for o in bad) else "waiting" if any(o["what"] == "wait" for o in bad) else "none" if made_up or not n else "in" if any(found.get(w) for w in ways) else "gone"
            elif made_up: state = "new"
            elif s in readers: state = "in" if readers[s].get("sig") == top["sig"] else "new"
            else: state = "in" if n and max(top["made"], top["saved"]) <= changed else "new"   # imported before Mirror kept a note of it
            out.append({"name": s, "found": bool(top), "state": state, "export": top, "copies": len(exports), "trouble": bad, "through": next((w for w in ways if found.get(w)), None) if not top else None, "records": n, "first": a, "last": b, "kinds": kinds, "how": m.HOW, "changed": None if last.get("first") else last.get("changes", {}).get(s, [0, None])[1], "failed": last.get("failed", {}).get(s), "missed": readers.get(s, {}).get("missed", 0)})
        known = {s["name"] for s in out}
        return {"demo": made_up, "empty": not have, "folder": str(self.folder), "there": self.folder.is_dir(), "docker": DOCKER, "zone": zone(), "updated": changed, "took": last.get("seconds"), "state": self.state, "lines": self.lines[-60:], "run": self.going(), "services": out,
                "other": [o for o in other if o["service"] not in known], "later": [{"name": s, "how": h, "found": any(o["service"] == s and o["what"] == "later" for o in other)} for s, h in LATER.items() if s not in known]}

    def choose(self, said=None):
        """Use another folder. Without a path, the computer's own window for choosing a folder opens. Gives an error, or None."""
        if self.state == "running": return "Wait until the import is finished, then choose another folder."
        if said is None:
            if not self.asking.acquire(blocking=False): return "The window for choosing a folder is already open. It may be behind this one."
            try: r = subprocess.run([sys.executable, "-X", "utf8", "-c", ASK], capture_output=True, text=True, encoding="utf-8", timeout=600, creationflags=QUIET)
            except (OSError, subprocess.TimeoutExpired): return "The window for choosing a folder didn't open. Paste the folder's path instead."
            finally: self.asking.release()
            if r.returncode: return "The window for choosing a folder didn't open. Paste the folder's path instead."
            said = r.stdout.strip()
            if not said: return None   # closed without choosing
        folder, wrong = allowed(said)
        if wrong: return wrong
        self.folder = folder
        if self.real: remember(data=str(folder), db=str(self.path))   # the database stays where it is
        return None

    def take(self, service, name, size, made, read):
        """One file picked in a service's window, written as it comes in to that service's own place. Gives (the name it got, None) or (None, what is wrong)."""
        if service not in {m.LABEL for m in sources.discover()}: return None, "Mirror doesn't know this service."
        name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", Path(str(name).replace("\\", "/")).name).strip(". ")[-180:]
        if Path(name).suffix.lower() not in (".zip", ".json"): return None, "Not a zip. Choose the file just as it was downloaded."
        at = self.folder / service
        try:
            at.mkdir(parents=True, exist_ok=True)
            if shutil.disk_usage(at).free < size + 2 ** 28: return None, "There isn't enough room on this disk for it."
            part, left = at / f"{name}.{threading.get_ident()}.mirror", size
            try:
                with open(part, "xb") as f:
                    while left:
                        x = read(min(left, 2 ** 20))
                        if not x: raise ConnectionError
                        f.write(x); left -= len(x)
                if made: os.utime(part, (made, made))
                twin = next((p for p in at.iterdir() if p.is_file() and p.suffix == Path(name).suffix and p.stat().st_size == size and filecmp.cmp(p, part, shallow=False)), None)   # picked before
                if twin: return twin.name, None
                to = free(at, name); part.rename(to); self.taken.add(to); return to.name, None
            finally: part.unlink(missing_ok=True); self.seen = (0, None, None)
        except ConnectionError: return None, "It didn't arrive in full. Choose it again."
        except OSError: return None, "It couldn't be saved. Check that the disk isn't full."

    def check(self, service, files):
        """What the picked files turned out to be: {name: (service it belongs to, what it is, a sentence)}. Copies nobody can use are thrown away again. Only copies Mirror made itself, never a file somebody put there."""
        self.seen = (0, None, None); at, out = self.folder / service, {}; found, _ = self.inside(); whose = {x: s for s, es in found.items() for e in es for x in e["at"]}
        for name in files:
            p = at / Path(str(name)).name
            if not p.is_file(): continue
            if s := whose.get(str(p)): out[p.name] = s, "ok", "" if s == service else f"This one is from {NICE[s]}, so it's added there."; continue
            s, what, text = look(p) or (service, "unknown", ""); out[p.name] = s or service, what, "Mirror doesn't need this one." if what in ("unknown", "copy") or not text else text
            if what != "partly" and p in self.taken: p.unlink(missing_ok=True); self.taken.discard(p)
            elif what == "partly" and s not in ("facebook", "instagram") and p in self.taken: p.unlink(missing_ok=True); self.taken.discard(p)
        self.seen = (0, None, None); return out

    def open(self):
        """Show the folder in the computer's own file window. Only ever this folder."""
        if not self.folder.is_dir(): return "The folder isn't there any more. Choose another one."
        try: os.startfile(self.folder) if sys.platform == "win32" else subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(self.folder)])
        except OSError: return "The folder couldn't be opened. Find it with the path shown here."
