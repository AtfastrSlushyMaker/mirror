import tempfile, unittest
from datetime import datetime, timedelta
from pathlib import Path
import geo, store
from analysis import PAGES
from analysis.story import areas, called, short
from topics import topics

START = datetime(2024, 1, 1, 12)


class Map(unittest.TestCase):
    """Different people must get different maps, and a finding only shows when their days support it."""
    def page(self, been=(), looks=(), says=(), logins=(), name="places"):
        """been: (day number, lat, lng). looks: (day, kind, name, lat, lng). says: (day, who)."""
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics); at = lambda d: int((START + timedelta(d)).timestamp())
        for d, lat, lng in been: w.place(w.add("google", "search", at(d), "", "weather"), lat, lng, "device")
        for d, kind, n, lat, lng in looks: w.place(w.add("google", kind, at(d), n if kind == "directions" else "", n), lat, lng, "looked", n)
        for d, who in says: w.add("messenger", "dm_sent", at(d), who, "hey")
        for d, code in logins: w.add("facebook", "device_access", at(d), "", code)
        w.finish(); db = store.read(f); self.addCleanup(db.close); return PAGES[name](db, {})
    def test_nothing(self):
        d = self.page(); self.assertEqual((d["told"], d["areas"], d["spots"], d["home"], d["often"], d["outings"]), ([], [], [], None, [], None))
    def test_one_record(self):
        d = self.page(been=[(0, 48.85, 2.35)]); self.assertEqual((d["told"], [r["name"] for r in d["areas"]], d["home"]["country"]), ([], ["Paris"], "France"))
    def test_names(self):
        self.assertEqual([called(n) for n in ("36.8,10.1", "cafes near me", "8C72+5JW Stade Municipal, Lyon", "Blue Door Cafe", None, "Current location")], ["", "", "Stade Municipal, Lyon", "Blue Door Cafe", "", ""])
        self.assertEqual([short(n) for n in ("Blue Door Cafe, 5 Main St, Lyon", "Bank - East 2")], ["Blue Door Cafe", "Bank - East 2"])
        self.assertEqual([geo.spot(48.86, 2.35), geo.spot(49.13, 2.35), geo.spot(48.86, 2.35, "Spain"), geo.spot(-40.0, -120.0)], ["Paris", "30 km north of Paris", "Paris, France", None])
    def test_areas_chain(self):
        at = lambda *p: [{"lat": a, "lng": b} for a, b in p]; self.assertEqual(sorted(map(len, areas(at((0, 0), (0, .03), (0, .06), (0, .5), (80, 0), (80, .1)), 4))), [1, 2, 3])   # three in a row, one alone, and a pair where the lines of longitude are close
    def test_someone_who_only_looks(self):
        been = [(i, 48.85, 2.35) for i in range(60)]; looks = [(i * 5, "map_search", "Shibuya", 35.66, 139.70) for i in range(8)] + [(i, "map_search", f"Shop {i}", 48.85 + i / 1000, 2.35) for i in range(12)]
        d = self.page(been, looks); told = dict(d["told"]); self.assertTrue(any(k.startswith("Tokyo, Japan") and k.endswith("only on a screen") for k in told)); self.assertIn("You keep going back to Shibuya", told); self.assertEqual(d["often"][0]["days"], 8)
        d = self.page(been, looks, logins=[(200, "JP")] + [(i, "FR") for i in range(60)]); self.assertFalse(any("only on a screen" in t for t, _ in d["told"]))   # a login says they were there
    def test_who_goes_with_a_place(self):
        been = [(i, 48.40 if i % 3 == 0 else 48.85, 2.35) for i in range(120)]; there = [(i, "Ann") for i in range(0, 120, 3)] + [(i, "Bo") for i in range(120)]
        d = self.page(been, says=there); self.assertTrue(d["told"][0][0].startswith("Ann and ")); self.assertFalse(any(t.startswith("Bo and") for t, _ in d["told"])); away = next(r for r in d["areas"] if r["km"] and r["km"] > 15); self.assertEqual((away["been"], dict(map(tuple, away["people"]))), (40, {"Ann": 40, "Bo": 40}))
        self.assertFalse(any(" go together" in t for t, _ in self.page(been, says=[(i, "Bo") for i in range(0, 120, 2)])["told"]))   # every other day has nothing to do with every third
    def test_directions_by_weekday(self):
        fri = self.page(looks=[(4 + 7 * i, "directions", "Pool", 48.85, 2.35) for i in range(40)]); self.assertTrue(any(t.startswith("Friday") for t, _ in fri["told"])); even = self.page(looks=[(i, "directions", "Pool", 48.85, 2.35) for i in range(70)]); self.assertFalse(even["outings"]["sure"])
    def test_a_crowded_city_is_cut_up(self):
        looks = [(3 * i + j, "directions", f"Spot {j}", 48.80 + .05 * j + (i % 8) / 1000, 2.35) for i in range(10) for j in range(3)] + [(200 + i, "directions", "On the way", 48.80 + i / 100, 2.35) for i in range(11) if i not in (3, 8)]
        self.assertGreaterEqual(len(self.page(looks=looks)["areas"]), 3)
    def test_a_year_further_away(self):
        near, far = (48.85, 2.35), (35.66, 139.70); looks = [(y * 366 + i, "map_search", f"P{y}{i}", *(far if y == 1 and i % 2 else near)) for y in range(4) for i in range(40)]
        self.assertTrue(any(t == "In 2025 you looked further away" for t, _ in self.page(looks=looks, name="travel")["told"])); self.assertFalse(any("further away" in t for t, _ in self.page(looks=[(*k[:3], *near) for k in looks], name="travel")["told"]))


if __name__ == "__main__": unittest.main()
