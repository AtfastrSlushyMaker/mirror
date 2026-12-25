"""The app has to look different for different people: other pages, another order, another headline, other colors."""
import json, tempfile, unittest
from pathlib import Path
import store
from analysis import PAGES
from analysis.frame import frame, title
from tests.people import PEOPLE, make
from topics import topics


class Frame(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.open, cls.seen, cls.line = [], {}, {}
        for name in PEOPLE:
            db = store.read(make(name, Path(cls.tmp.name) / f"{name}.db")); cls.open.append(db); read = lambda p: json.loads(json.dumps(PAGES[p](db, {}))); cls.seen[name] = frame(db, read); cls.line[name] = title(db, PAGES["home"](db, {})["start"])

    @classmethod
    def tearDownClass(cls): [db.close() for db in cls.open]; cls.tmp.cleanup()

    def test_nobody_gets_the_same_app(self):
        for part in (lambda n: self.line[n], lambda n: str(self.seen[n]["pages"]), lambda n: str((self.seen[n]["order"], self.seen[n]["tint"]))): self.assertEqual(len({part(n) for n in PEOPLE}), len(PEOPLE))

    def test_what_someone_does_most_comes_first(self): self.assertEqual({n: f["order"][0] for n, f in self.seen.items()}, {"talker": "People", "player": "Watched", "traveller": "Mind", "newcomer": "Mind"})

    def test_pages_fit_the_data(self):
        has = lambda n, *pages: [p in self.seen[n]["pages"] for p in pages]
        self.assertEqual(has("talker", "relations", "groups", "games", "places"), [True, True, False, False]); self.assertEqual(has("player", "games", "channels", "relations", "places"), [True, True, False, False])
        self.assertEqual(has("traveller", "places", "travel", "people", "games"), [True, True, False, False]); self.assertEqual(has("newcomer", "rhythm", "people", "asking"), [True, False, False])

    def test_headline_names_no_person(self):
        self.assertIn("talking", self.line["talker"]); self.assertIn("after dark", self.line["player"]); self.assertIn("countries", self.line["traveller"]); self.assertEqual(self.line["newcomer"].split(" of ")[1], "asking an AI")
        for l in self.line.values(): self.assertNotRegex(l, "Ilse|Tariq|Wren|Petra|Nadia")

    def test_empty(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "e.db"; store.Writer(f, topics).finish(); db = store.read(f); self.assertEqual(frame(db, None), {"pages": None}); db.close()
            f = Path(tmp) / "s.db"; w = store.Writer(f, topics); [w.measure("health", f"2025-{1 + i // 28:02}-{1 + i % 28:02}", "steps", 1000 + 37 * i % 900) for i in range(140)]; w.finish(); db = store.read(f)   # a phone that only counted steps
            d = frame(db, lambda p: json.loads(json.dumps(PAGES[p](db, {})))); self.assertEqual((sorted(d["pages"]), d["services"], d["tint"]["Home"]), (["body", "fitness"], ["health"], "health")); self.assertEqual(PAGES["home"](db, {}), {"n": 0, "measured": 140}); db.close(); from importer import Importer; self.assertEqual(Importer(f).holds()[0], {"health": (140, "2025-01-01", "2025-05-28", 1)})   # so the demo can't replace it
