"""python cli.py import   builds the database from your exports.   python cli.py serve   opens Mirror.   python cli.py demo   fills an empty one with made-up data."""
import argparse, errno, json, sqlite3, sys, time, traceback, zipfile
from pathlib import Path
import sources
from config import DATA, DB
from sources.later import NICE
from store import Writer, read
from topics import topics

nice = lambda s: NICE.get(s, s.title())


def before(db):
    """What the database holds now: {service: (records, first day, last day)} and the notes of the last import. Made-up data doesn't count."""
    if not Path(db).is_file(): return {}, {}
    try:
        d = read(db)
        try:
            info = dict(d.execute("select key, value from info where key in ('demo', 'mirror_import')").fetchall())
            return ({} if "demo" in info else {s: (n, a, b) for s, n, a, b in d.execute("select source, count(*), min(day), max(day) from rec group by 1")}), json.loads(info.get("mirror_import", "{}"))
        finally: d.close()
    except (sqlite3.Error, ValueError): return {}, {}


def why(e, label):
    """An error in plain words, with what to do about it."""
    s = nice(label)
    if isinstance(e, zipfile.BadZipFile): return f"A zip in your {s} export can't be opened. The download was probably cut off, so download it again."
    if isinstance(e, MemoryError): return f"This computer ran out of memory while reading {s}. Close other programs and try again."
    if isinstance(e, FileNotFoundError): return f"A file in your {s} export disappeared while it was being read. Check that it's still in the folder."
    if isinstance(e, PermissionError): return f"Your {s} export is locked by another program. Close it, or wait until the copy is finished, then try again."
    if isinstance(e, OSError) and e.errno == errno.ENOSPC: return "The disk is full. Free some space and try again."
    if isinstance(e, sqlite3.Error): return "The new database couldn't be written. Check that the disk isn't full."
    return f"Something in your {s} export isn't the way Mirror knows it. {s} may have changed its format. Ask for a new export, or leave {s} out for now."


def stamp(e):
    """What tells one export from another: its files with their sizes and dates."""
    out = [(x.name, s.st_size, int(s.st_mtime)) for x in e.files() for s in [x.stat()]]; size, last = sum(x[1] for x in out), max((x[2] for x in out), default=0)
    return {"size": size, "files": len(out), "parts": len(e.parts), "saved": last, "sig": f"{len(out)}-{size}-{last}"}


def build(folder, db, without=(), tell=lambda what, **more: None):
    t, (old, last) = time.time(), before(db); found = [(m, m.find(folder)) for m in sources.discover() if m.LABEL not in without]; weight = {m.LABEL: places[-1].heavy() for m, places in found if places}
    pace = {s: r["seconds"] / r["weight"] for s, r in last.get("readers", {}).items() if r.get("weight") and r.get("seconds")}; known = bool(weight) and all(s in pace for s in weight)   # an export twice as big takes twice as long
    w, readers, failed = Writer(db, topics), {}, {}
    try:
        tell("plan", known=known, services=[[s, n * pace[s] if known else n] for s, n in weight.items()], finish=last["finish"] * sum(weight.values()) / sum(r["weight"] for r in last["readers"].values()) if known and last.get("finish") else None)
        also, lost = {m.LABEL: {m.LABEL, *getattr(m, "ALSO", ())} for m, _ in found}, {}; absent = lambda s: f"{nice(s)} has {old[s][0]:,} records in Mirror, but its export isn't in the folder."

        def stop():
            """Never drop what is already there without asking."""
            tell("stopped", lost=[{"service": s, "text": x} for s, x in lost.items()])
            raise SystemExit("\n".join(lost.values()) + f"\nNothing was changed. Put it right and import again, or leave it out: --without {' '.join(lost)}")
        coming = {x for m, places in found if places for x in also[m.LABEL]}; lost.update({m.LABEL: absent(m.LABEL) for m, _ in found if m.LABEL not in coming and old.get(m.LABEL, (0,))[0]})
        if lost and weight: stop()
        for m, places in found:
            s = m.LABEL
            if not places: print(f"{s:10} nothing found, skipped", flush=True)
            for p in reversed(places):   # each export holds the full history, so the newest one is enough. An older one is only used when that is broken.
                print(f"{s:10} reading {p.name}", flush=True); tell("reading", service=s, file=p.name); w.missed = 0; start, mark, was, said = time.time(), w.mark(), dict(w.counts), [0]

                def step(part):
                    if time.time() - said[0] > .2: said[0] = time.time(); tell("part", service=s, part=round(part, 3), records=w.n - mark[0])
                w.tell = step
                try: m.load(p, w)
                except Exception as e:
                    w.undo(mark); failed[s] = why(e, s); print(traceback.format_exc() + f"{s:10} {failed[s]}", flush=True); tell("problem", service=s, text=failed[s])
                    if isinstance(e, (MemoryError, sqlite3.Error)) or getattr(e, "errno", None) == errno.ENOSPC: raise SystemExit(failed[s])
                    continue
                w.flush(); gave = {}
                for (label, k), n in w.counts.items():
                    if n > was.get((label, k), 0): gave[label] = gave.get(label, 0) + n - was.get((label, k), 0)
                readers[s] = {"name": p.name, "made": p.made, "missed": w.missed, "seconds": round(time.time() - start, 2), "weight": weight[s], "gave": gave, **stamp(p), **({"instead": failed.pop(s)} if s in failed else {})}
                tell("read", service=s, records=w.n - mark[0], seconds=readers[s]["seconds"]); break
        if not w.n: raise SystemExit(next(iter(failed.values()), "No exports found there, so nothing was changed."))
        now = {}
        for (label, _), n in w.counts.items(): now[label] = now.get(label, 0) + n
        for m, _ in found:
            s = m.LABEL; had = sum(old.get(x, (0,))[0] for x in also[s])
            if s in failed and had: lost[s] = failed[s]
            elif old.get(s, (0,))[0] and not now.get(s): lost[s] = absent(s)
        if lost: stop()
        tell("finishing", records=w.n); start, counts = time.time(), dict(w.counts); result = {"at": int(time.time()), "readers": readers, "failed": failed, "left_out": sorted(without), "finish": last.get("finish"), "changes": {s: [n, n - old.get(s, (0,))[0]] for s, n in sorted(now.items())}, "first": not old, "seconds": round(time.time() - t, 1)}

        def last_note(): result.update(finish=round(time.time() - start, 2), seconds=round(time.time() - t, 1)); w.note("mirror_import", json.dumps(result, ensure_ascii=False))
        w.finish(last_note)
    except BaseException as e:
        w.abandon()
        if isinstance(e, PermissionError): raise SystemExit("Another program is using mirror.db, so the new data couldn't take its place. Close it and import again.") from None
        raise
    for (s, k), n in sorted(counts.items()): print(f"  {s:10} {k:15} {n:>8,}")
    for s, x in failed.items(): print(f"{nice(s)} was left out. {x}")
    print(f"Done: {w.n:,} records in {time.time() - t:.0f} s, saved to {db}"); tell("done", **result)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    a = argparse.ArgumentParser(); a.add_argument("--db", type=Path, default=DB); sub = a.add_subparsers(dest="do", required=True)
    i = sub.add_parser("import"); i.add_argument("folder", type=Path, nargs="?", default=DATA); i.add_argument("--without", nargs="*", default=[], metavar="SERVICE", help="services to leave out, even when Mirror already has their records"); i.add_argument("--events", action="store_true", help=argparse.SUPPRESS); sub.add_parser("demo"); s = sub.add_parser("serve"); s.add_argument("--port", type=int, default=8738); a = a.parse_args()
    if a.do == "import": build(a.folder, a.db, a.without, (lambda what, **more: print("@" + json.dumps({"what": what, **more}, ensure_ascii=False), flush=True)) if a.events else lambda what, **more: None)
    elif a.do == "demo":
        from demo import fill
        fill(a.db)
    else:
        from server import run
        run(a.db, a.port)


if __name__ == "__main__": main()
