import json, tempfile, time, unittest
from datetime import datetime, timedelta
from pathlib import Path
import store
from analysis import PAGES
from topics import topics

at = lambda d, n=0, h=12: int(datetime.fromisoformat(d).timestamp()) + h * 3600 + n * 86400


class Home(unittest.TestCase):
    def person(self, *things, today=None):
        """things: (source, kind, first day, days between, how often, who, text)"""
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics)
        for s, k, d, step, n, who, text in things:
            for i in range(n): w.add(s, k, at(d, i * step), who, text)
        w.finish(); db = store.read(f); self.addCleanup(db.close); d = PAGES["home"](db, {"today": today} if today else {}); json.dumps(d); return d["today"] if today else d

    def test_nothing(self):
        self.assertEqual(self.person(), {"n": 0, "measured": 0}); self.assertIsNone(self.person(today="2026-05-01"))
        self.assertEqual(self.person(("x", "device_access", "2024-01-01", 1, 5, "phone", "")), {"n": 0, "measured": 0})

    def test_two_sides(self):
        d = self.person(("messenger", "dm_sent", "2024-01-01", 1, 60, "Ada", "hello"), ("messenger", "dm_received", "2024-01-01", 1, 40, "Ada", "hi"), ("x", "device_access", "2024-01-01", 1, 9, "", ""))
        self.assertEqual((d["n"], d["days"], d["step"]), (100, 60, 1)); self.assertEqual((sum(map(sum, d["out"])), sum(map(sum, d["came"]))), (60, 40)); self.assertAlmostEqual(d["back"], .4)
        self.assertEqual(len(d["best"]), 60); self.assertEqual(d["best"][0], "2024-01-01")

    def test_one_service_and_weeks(self):
        d = self.person(("google", "search", "2022-01-05", 3, 200, "", "weather"))
        self.assertEqual((d["step"], d["back"], d["names"]), (7, 0, ["google"])); self.assertEqual(d["start"], "2022-01-03"); self.assertEqual(len(d["out"][0]), len(d["best"])); self.assertEqual(sum(d["out"][0]), 200)

    def test_one_record(self):
        d = self.person(("google", "search", "2024-01-01", 1, 1, "", "weather")); self.assertEqual((d["n"], len(d["best"]), d["lost"]), (1, 1, []))

    def test_what_went_quiet(self):
        d = self.person(("messenger", "dm_sent", "2020-01-01", 2, 50, "Ada", "hello"), ("messenger", "dm_sent", "2020-01-01", 20, 110, "Bo", "hello"), ("messenger", "dm_sent", "2020-01-01", 2, 50, "Club (group)", "hello"), ("messenger", "dm_sent", "2020-01-01", 2, 50, "Facebook user", "hello"))
        self.assertEqual([(x["kind"], x["name"], x["days"]) for x in d["lost"]], [("person", "Ada", 50)])   # Bo is still there, a group is no person, and a deleted account is nobody

    def test_adult_stays_out(self):
        d = self.person(("google", "search", "2020-01-01", 1, 30, "", "xxx porn"), ("google", "search", "2020-01-01", 1, 30, "", "blue curtains"), ("google", "search", "2025-01-01", 1, 30, "", "weather"))
        self.assertEqual((d["n"], d["lost"]), (60, []))   # the ordinary search was only ever typed next to the other one

    def test_moments(self):
        """Stops in the replay: a service that starts later, a day far above the usual one, a long gap. Never a person or typed words."""
        d = self.person(("google", "search", "2022-01-01", 1, 120, "", "secret words"), *[("google", "search", "2022-02-01", 1, 1, "", f"secret {i}") for i in range(40)], ("messenger", "dm_sent", "2022-04-01", 1, 30, "Ada", "hello"), ("google", "search", "2022-07-01", 1, 60, "", "secret words"))
        m = {(x["what"], x.get("source")): x for x in d["moments"]}; self.assertEqual(set(m), {("busy", "google"), ("first", "messenger"), ("gap", None)}); self.assertEqual((m["busy", "google"]["day"], m["busy", "google"]["n"], m["busy", "google"]["usual"]), ("2022-02-01", 41, 1))
        self.assertEqual(m["first", "messenger"]["day"], "2022-04-01"); self.assertEqual((m["gap", None]["after"], m["gap", None]["day"], m["gap", None]["n"]), ("2022-04-30", "2022-07-01", 61)); self.assertNotIn("Ada", json.dumps(d["moments"])); self.assertNotIn("secret", json.dumps(d["moments"]))
        self.assertEqual(self.person(("google", "search", "2024-01-01", 1, 9, "", "weather"))["moments"], [])
        w = self.person(("google", "search", "2024-01-01", 1, 60, "", "weather"), *[("google", "watch", "2024-02-06", 0, 12, "Channel", "clip")])["moments"]; self.assertIn(("watch", 12, "Channel", "2024-02-06"), [(x["what"], x["n"], x.get("name"), x["day"]) for x in w])

    def test_adult_is_no_moment(self):
        d = self.person(("google", "search", "2024-01-01", 1, 60, "", "weather"), ("google", "search", "2024-02-01", 0, 50, "", "xxx porn")); self.assertEqual(d["moments"], [])

    def test_hours(self):
        """An hour only gets a service when it holds in both halves of the last 90 days."""
        h = self.person(("google", "search", "2024-01-01", 1, 200, "", "weather"))["hours"]; self.assertEqual((h["of"], h["top"][12], h["any"][12], h["top"][3]), (90, ["google", 90], 90, None))
        h = self.person(("google", "search", "2024-01-01", 1, 200, "", "weather"), ("tiktok", "tiktok_watch", "2024-06-04", 1, 45, "", "clip"))["hours"]; self.assertEqual(h["top"][12][0], "google")
        half = self.person(("google", "search", "2024-01-01", 1, 45, "", "weather"), ("messenger", "dm_sent", "2024-02-15", 1, 45, "Ada", "hello"))["hours"]; self.assertIsNone(half["top"][12])   # one stopped as the other started
        self.assertIsNone(self.person(("google", "search", "2024-01-01", 1, 20, "", "weather"))["hours"])

    def test_small_things_of_a_week(self):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics)
        for i in range(4): w.add("google", "search", at("2024-05-01", 0, 9 + i), "", f"how to bake bread {i}")
        w.finish(); db = store.read(f); self.addCleanup(db.close); d = PAGES["home"](db, {"days": "2024-05-01,2024-05-02,' or 1"})["days"]
        self.assertEqual((list(d), d["2024-05-01"]["bits"][0][0], d["2024-05-01"]["photos"], d["2024-05-02"]), (["2024-05-01", "2024-05-02"], "search", [], None))

    def test_this_day(self):
        d = self.person(("messenger", "dm_sent", "2024-05-01", 1, 1, "Ada", "hello"), *[("messenger", "dm_sent", "2024-05-01", 1, 1, "Ada", str(i)) for i in range(4)], ("google", "search", "2024-05-01", 1, 1, "", "how to bake bread"), today="2026-05-01")
        self.assertEqual((d["off"], [y["day"] for y in d["years"]]), (0, ["2024-05-01"])); self.assertEqual([b[0] for b in d["years"][0]["bits"]], ["person", "search"])
        near = self.person(*[("google", "search", "2025-02-27", 1, 1, "", f"question {i}") for i in range(4)], today="2028-02-29"); self.assertEqual(near, None)   # no 29 February in the years before
        near = self.person(*[("google", "search", "2025-04-29", 1, 1, "", f"question {i}") for i in range(4)], today="2026-05-01"); self.assertEqual((near["off"], near["years"][0]["day"]), (2, "2025-04-29"))
        self.assertIsNone(self.person(("google", "search", "2025-04-29", 1, 4, "", "weather"), today="' or 1"))


if __name__ == "__main__": unittest.main()
