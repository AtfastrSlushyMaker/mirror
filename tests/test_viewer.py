"""The picture viewer's captions and the Photos page, with made-up files and people."""
import json, tempfile, threading, unittest, urllib.error, urllib.request
from pathlib import Path
import store
from analysis.pictures import photos, pictures
from server import make
from topics import topics

T, DAY = 1609495200, 86400   # 1 Jan 2021, 10:00 UTC


class Pictures(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); self.dir, self.n = Path(tmp.name), 0

    def made(self, fill):
        self.n += 1; self.file = self.dir / f"{self.n}.db"; w = store.Writer(self.file, topics); fill(w); w.finish(); db = store.read(self.file); self.addCleanup(db.close); return db

    def shot(self, w, kind, ts, who, text="[media]", source="messenger", end="jpg", **more):
        self.n += 1; f = self.dir / f"{self.n}.{end}"; f.write_bytes(b"picture"); rec = w.add(source, kind, ts, who, text, **more); w.picture(rec, f); return rec

    def test_captions(self):
        def fill(w):
            self.shot(w, "dm_sent", T, "Sam", "look at this"); self.shot(w, "dm_received", T + 60, "Sam", end="mp4"); self.shot(w, "dm_sent", T + 90, "Notes to self"); self.shot(w, "story_post", T + 100, "", source="instagram")
        d = pictures(self.made(fill), {"ids": "1,2,3,4,99,x,-1,1"})["pictures"]
        self.assertEqual([(p["way"], p["who"], p["text"], p["video"], p["type"]) for p in d], [("sent", "Sam", "look at this", False, "jpg"), ("received", "Sam", "", True, "mp4"), ("sent", "", "", False, "jpg"), ("posted", "", "", False, "jpg")])
        self.assertTrue(d[2]["self"]); self.assertEqual(pictures(self.made(fill), {}), {"pictures": []})

    def test_order_filters_and_months(self):
        def fill(w):
            for i in range(10): self.shot(w, "dm_sent" if i % 2 else "dm_received", T + i * 20 * DAY, "Sam" if i < 6 else "Kim")
        db = self.made(fill); d = photos(db, {}); self.assertEqual(d["ids"], list(range(10, 0, -1))); self.assertEqual(sum(n for _, n in d["months"]), 10); self.assertEqual([m for m, _ in d["months"]], sorted({m for m, _ in d["months"]}, reverse=True))
        d = photos(db, {"who": "Kim", "way": "sent"}); self.assertEqual(d["ids"], [10, 8]); self.assertEqual(dict(d["filters"]["who"]), {"Sam": 3, "Kim": 2}); self.assertEqual(dict(d["filters"]["way"]), {"sent": 2, "received": 2}); self.assertEqual(d["total"], 10)
        self.assertEqual(photos(db, {"year": "1999"})["ids"], [])

    def test_few_say_nothing_and_many_say_what_is_true(self):
        self.assertEqual(photos(self.made(lambda w: w.add("google", "search", T, "", "x")), {})["told"], [])
        self.assertEqual(photos(self.made(lambda w: [self.shot(w, "dm_received", T + i, "Sam") for i in range(5)]), {})["told"], [])
        def even(w):
            for i in range(60): self.shot(w, "dm_sent" if i % 2 else "dm_received", T + i * DAY * 3, ("Sam", "Kim")[i // 2 % 2])
        self.assertEqual([t["title"] for t in photos(self.made(even), {})["told"]], [])
        def lopsided(w):
            for i in range(90): self.shot(w, "dm_received" if i % 6 else "dm_sent", T + i * DAY * 3, "Sam" if i % 5 else "Kim")
        said = " ".join(t["title"] for t in photos(self.made(lopsided), {})["told"]); self.assertIn("You get 5.0 pictures for every one you send", said); self.assertIn("72 pictures between you and Sam", said)

    def test_files_by_number_only(self):
        self.made(lambda w: self.shot(w, "dm_sent", T, "Sam")).close(); site = make(self.file, 0); threading.Thread(target=site.serve_forever, daemon=True).start(); at = f"http://127.0.0.1:{site.server_address[1]}/photo/"
        try:
            with urllib.request.urlopen(at + "1") as r: self.assertEqual(r.read(), b"picture")
            for n in ("2", "0", "x", "1%20"):
                with self.assertRaises(urllib.error.HTTPError) as e: urllib.request.urlopen(at + n)
                self.assertEqual(e.exception.code, 404); e.exception.close()
        finally: site.shutdown(); site.server_close()


if __name__ == "__main__": unittest.main()
