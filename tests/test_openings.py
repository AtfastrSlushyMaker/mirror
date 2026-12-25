import tempfile, unittest
from datetime import datetime
from pathlib import Path
import store
from analysis import openings
from topics import topics


class Openings(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(); self.path = Path(tmp.name) / "m.db"; self.w = store.Writer(self.path, topics); self.addCleanup(tmp.cleanup)

    def open(self): self.w.finish(); db = store.read(self.path); self.addCleanup(db.close); return db

    def at(self, m, d=1, h=12): return int(datetime(2024 + (m - 1) // 12, (m - 1) % 12 + 1, d, h).timestamp())

    def test_the_reel_is_the_longest_sitting_not_the_one_with_most_videos(self):
        self.open(); t = self.at(1); many = [(t + i, "a") for i in range(40)]; long = [(t + 9000 + i * 60, "b") for i in range(20)]; r = openings.reel(many + long, 300, lambda u: t if u == "a" else None)
        self.assertEqual((len(r["rows"]), r["rows"][0], r["day"]), (19, [60, None, 870], "2024-01-01")); self.assertIsNone(openings.reel(many[:5], 300, lambda u: None))

    def test_an_hour_shows_what_is_asked_there_more_than_elsewhere(self):
        for i in range(60): self.w.add("chatgpt", "ai_prompt", self.at(1, 1 + i % 28, 3), "c", f"fix this python code for me {i}")
        for i in range(60): self.w.add("chatgpt", "ai_prompt", self.at(1, 1 + i % 28, 15), "c", f"something else entirely {i}")
        r = openings.hours(self.open(), "chatgpt"); self.assertEqual((len(r), r[3][0], r[15][1], r[4][0]), (24, 60, "", 0)); self.assertTrue(r[3][1] and r[3][2] > 1.9 and "python" in r[3][3])

    def test_the_stream_and_the_box_keep_empty_months_and_leave_groups_out(self):
        for m in (1, 2, 5, 14):
            for who in ("Sam", "Kim", "Trip (group)"): self.w.add("messenger", "dm_sent", self.at(m), who, "hi")
        for m in range(1, 9):
            for d in (1, 2, 3): self.w.add("google", "search", self.at(m, d), "", "weather")
            if m == 4: [self.w.add("google", "search", self.at(m, d), "", "kite repair") for d in (5, 6, 7)]
        db = self.open(); s = openings.stream(db, "messenger"); self.assertEqual((len(s["months"]), sorted((p[0], sum(p[1])) for p in s["people"])), (14, [("Kim", 4), ("Sam", 4)]))
        b = openings.box(db); self.assertEqual((len(b), b[3][:4], b[0][2]), (8, ["2024-04", 6, "kite repair", 3], "weather"))

    def test_nothing_to_draw_gives_nothing(self):
        self.w.add("google", "search", self.at(1), "", "x"); db = self.open(); self.assertEqual([openings.hours(db, "chatgpt"), openings.stream(db, "messenger"), openings.rings(db), openings.box(db)], [None] * 4)


if __name__ == "__main__": unittest.main()
