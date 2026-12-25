"""Topics worked out by counting: the same code has to find different words for different people, and nothing when there is too little to go on."""
import sqlite3, tempfile, unittest
from pathlib import Path
import store
from topics import find, topics

DAY, START = 86400, 1609495200


class Sorting(unittest.TestCase):
    def made(self, lines):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics)
        for i, (text, adult) in enumerate(lines): w.add("google", "search", START + i * DAY, "", text + (" porn" if adult else ""))
        w.finish(); db = sqlite3.connect(f); self.addCleanup(db.close); return db

    def test_two_people_get_their_own_words(self):
        for name, club, sign, topic in (("zorblat", "quinnari", "football", "Football"), ("mervish", "tolbane", "recipe", "Food")):
            self.assertEqual(find(f"{name} {club}"), [])   # the list doesn't know them
            db = self.made([(f"{name} {club} {sign} part{i}x", False) for i in range(60)] + [(f"weather outside {i}x", False) for i in range(60)] + [(f"{name} {club} photo{i}x", False) for i in range(12)] + [(f"lonely thing{i}x", False) for i in range(12)])
            got = lambda like: db.execute("select count(*) from topic join rec on rec.id=rec where text like ? and topic=?", (like, topic)).fetchone()[0]
            self.assertEqual((got("%photo%"), got("weather%"), got("lonely%")), (12, 0, 0))

    def test_too_little_to_go_on(self): self.assertEqual(self.made([("zorblat football", False)] * 5 + [("zorblat", False)] * 5).execute("select count(*) from topic").fetchone()[0], 5)

    def test_adult_lines_are_never_counted(self):
        db = self.made([(f"zorblat quinnari football {i}x", True) for i in range(60)] + [(f"zorblat quinnari {i}x", False) for i in range(9)]); self.assertEqual(db.execute("select count(*) from topic").fetchone()[0], 0)

    def test_empty(self): self.assertEqual(self.made([]).execute("select count(*) from topic").fetchone()[0], 0)
