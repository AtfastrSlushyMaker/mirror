"""Every module here with LABEL, HOW, find(folder) and load(path, w) is a source. Add a file to add a service.
HOW is the guide on the Connect page: link, steps, wait for how long the service takes, and get for what arrives. Most of them only say what their files look like and leave the finding to exports()."""
import importlib, json, os, pkgutil, re, zipfile
from contextlib import contextmanager
from datetime import datetime, timezone
from functools import lru_cache
from pathlib import Path

DEEP, MANY = 6, 40000   # how far down a folder is searched, and when it is too big to be a folder of exports
SKIP = {"node_modules", "$recycle.bin", "system volume information", "__pycache__"}


def discover():
    return [m for m in (importlib.import_module(f"{__name__}.{x.name}") for x in pkgutil.iter_modules(__path__)) if hasattr(m, "find")]


def when(s):
    return int(datetime.fromisoformat(s.strip().replace(" UTC", "+00:00").replace("Z", "+00:00").replace(" ", "T", 1)).timestamp())


HELD = {}   # listings kept while one look at the folder lasts, see held()


@contextmanager
def held():
    """Inside this, every folder is listed once however many services ask."""
    HELD["on"] = True
    try: yield
    finally: HELD.clear()


def walk(folder):
    """Every file in a folder and the folders in it, in order."""
    if str(folder) in HELD: return HELD[str(folder)]
    out, todo = [], [(str(folder), 0)]
    while todo:
        at, deep = todo.pop()
        try: inside = sorted(os.scandir(at), key=lambda e: e.name.lower())
        except OSError: continue
        for e in inside:
            try:
                if e.is_dir(follow_symlinks=False):
                    if deep < DEEP and not e.name.startswith(".") and e.name.lower() not in SKIP: todo.append((e.path, deep + 1))
                elif e.is_file(): out.append(e.path)
            except OSError: continue
        if len(out) > MANY: break
    out = [Path(p) for p in sorted(out)]
    if "on" in HELD: HELD[str(folder)] = out
    return out


@lru_cache(500)
def listed(path, size, changed):
    try:
        with zipfile.ZipFile(path) as z: return tuple(z.namelist())
    except (zipfile.BadZipFile, OSError): return None


def names(path):
    """The files inside a zip, or None when it is damaged or not finished downloading."""
    try: s = os.stat(path)
    except OSError: return None
    return listed(str(path), s.st_size, s.st_mtime_ns)


def made(path):
    """When an export was made: the date in its name, or else the file's own date."""
    path = Path(path); said = [path.name] + ([p.name for p in sorted(path.iterdir())[:200]] if path.is_dir() else [])
    for n in said:
        try:
            if m := re.search(r"takeout-(\d{8})T(\d{6})Z", n): return datetime.strptime(m[1] + m[2], "%Y%m%d%H%M%S").replace(tzinfo=timezone.utc).timestamp()
            if m := re.search(r"TikTok_Data_(\d{10})\b", n): return float(m[1])
            if m := re.search(r"(20\d\d)-(\d\d)-(\d\d)", n): return datetime(*map(int, m.groups())).timestamp()
        except ValueError: continue
    return path.stat().st_mtime


SERIES = re.compile(r"((?:facebook|instagram)-.+-\d{4}-\d\d-\d\d)-\w+")   # a big export comes in several zips with the same start
AGAIN = re.compile(r" ?\(\d+\)$")   # what a browser adds to a file it already has


class Export:
    """One download of a service, however it came: a closed zip, several of them, unzipped folders, or a mix."""
    def __init__(self, parts, bases, inside, folder):
        self.parts = sorted(parts, key=lambda p: (made(p), str(p).lower())); self.bases, self.inside, self.made = bases, inside, max(made(p) for p in parts); self.path = self.parts[0]
        n = len(parts) - 1; self.name = (self.path.name if self.path != Path(folder) else "Unzipped files") + (f" and {n} more" if n else "")

    def files(self):
        """Every file it is made of."""
        return [f for p in self.parts for f in ([x for x in walk(p) if x.suffix not in (".db", ".zip", ".new")] if p.is_dir() else [p])]

    def heavy(self):
        """How much text it holds. Photos and videos take no time."""
        n, text = 0, (".json", ".csv", ".js", ".xml")
        for p in self.parts:
            if p.is_dir(): n += sum(x.stat().st_size for x in walk(p) if x.suffix in text)
            else:
                with zipfile.ZipFile(p) as z: n += sum(i.file_size for i in z.infolist() if i.filename.endswith(text))
        return max(n, 1)


def exports(folder, has, belongs=None, how="one", fits=lambda inside: True):
    """The downloads of one service, the newest last. They are known by what is inside, so a new name, another folder or unzipping makes no difference.
    has: a file only this service has and Mirror needs. fits: a last look at everything inside one part. belongs: any file of an export, for the parts that only hold photos. Both match from where the export starts.
    how: "one" when each zip is a whole export, "set" when zips with the same start or in the same folder are one, "all" when everything belongs together."""
    folder, has, belongs = Path(folder), re.compile(has, re.I), re.compile(belongs or has, re.I); base, inside, open_ = {}, {}, {}

    def start(names):
        at = [n[:m.start()] for n in names if (m := belongs.search(n)) and (not m.start() or n[m.start() - 1] == "/")]; return min(at, key=len) if at else None
    for p in walk(folder):
        if p.suffix.lower() == ".zip":
            ns = names(p)
            if ns and (b := start(ns)) is not None: base[p], inside[p] = b, [n[len(b):] for n in ns if n.startswith(b)]
        else:
            n = p.relative_to(folder).as_posix(); m = next((m for m in belongs.finditer(n) if not m.start() or n[m.start() - 1] == "/"), None)
            if m: open_.setdefault(folder / n[:m.start()], None)
    closed = {p.stem for p in base}
    for root in open_:   # a folder that came out of a zip that is also here adds nothing
        if not closed & {root.name, *root.relative_to(folder).parts}: base[root], inside[root] = "", [x.relative_to(root).as_posix() for x in walk(root)]
    same, groups = set(), {}
    for p in sorted(base, key=lambda p: (len(p.name), str(p).lower())):   # the same file downloaded twice
        if not fits(set(inside[p])): continue
        key = "" if how == "all" else p
        if how == "set": key = next((m[1] for x in (p.stem, *p.relative_to(folder).parts) if (m := SERIES.match(x))), p.parent if p.is_file() else p if p == folder else p.parent)
        k = key, (p.stat().st_size, tuple(inside[p]), AGAIN.sub("", p.stem)) if p.is_file() else p
        if k not in same: same.add(k); groups.setdefault(key, []).append(p)
    out = [Export(ps, base, {p: inside[p] for p in ps}, folder) for ps in groups.values() if any(has.match(n) for p in ps for n in inside[p])]
    return sorted(out, key=lambda e: (e.made, e.name.lower()))


class Box:
    """The files of one export under their own names, wherever they are. When a file is in two parts, the newer one counts."""
    def __init__(self, export):
        self.zips, self.where, self.every = [], {}, []
        for p in export.parts:
            z = None if p.is_dir() else zipfile.ZipFile(p); base = export.bases[p]
            if z: self.zips.append(z)
            for n in export.inside[p]: self.where[n] = at = (z, base + n) if z else (None, p / n); self.every.append((n, at))

    def __enter__(self): return self
    def __exit__(self, *e):
        for z in self.zips: z.close()

    def has(self, rel): return rel in self.where
    def read(self, rel): return self.bytes(self.where[rel])
    def bytes(self, at): z, at = at; return z.read(at) if z else at.read_bytes()
    def all(self, name): return [json.loads(self.bytes(at)) for n, at in reversed(self.every) if n.rsplit("/", 1)[-1] == name]   # every part's own copy, the newest first
    def open(self, rel): z, at = self.where[rel]; return z.open(at) if z else open(at, "rb")
    def size(self, rel): z, at = self.where[rel]; return z.getinfo(at).file_size if z else at.stat().st_size
    def json(self, rel): return json.loads(self.read(rel))

    def under(self, start, pattern):
        """The files below `start` whose own name fits, folder by folder."""
        fits = re.compile(pattern).fullmatch; return sorted((n for n in self.where if n.startswith(start) and fits(n.rsplit("/", 1)[-1])), key=lambda n: n.lower().split("/"))

    def picture(self, w, rec, rel):
        """Ties a photo or video to its record. One that isn't in any part is counted, because then a part is missing."""
        if rel not in self.where: w.missed += rec is not None; return
        z, at = self.where[rel]; w.picture(rec, z.filename, at) if z else w.picture(rec, at)
