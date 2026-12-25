import json, random, tempfile, unittest
from datetime import datetime, timedelta
from pathlib import Path
import store
from analysis import PAGES
from topics import topics

NAMES = ("rhythm", "sleep", "attention", "links", "scrolling", "body")
at = lambda d, n, h: int(datetime.fromisoformat(d).timestamp()) + n * 86400 + int(h * 3600)


class Habits(unittest.TestCase):
    def person(self, things, metrics=()):
        """things: (source, kind, unix time, who, text)"""
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics)
        for s, k, t, who, text in things: w.add(s, k, t, who, text)
        for m in metrics: w.db.execute("insert or replace into metric(source,day,name,value) values(?,?,?,?)", m)
        w.finish(); db = store.read(f); self.addCleanup(db.close); return db

    def every(self, db):
        out = {n: PAGES[n](db, {}) for n in NAMES}; json.dumps(out); return out

    def titles(self, d): return " | ".join(t[0] for t in d["told"])

    def days(self, start, n, bed, up=8.0, step=.5, source="google", kind="search", seed=1, noise=.3):
        """A person awake from `up` to `bed` (hours, past 24 is after midnight), doing one thing every `step` hours."""
        r = random.Random(seed); out = []
        for d in range(n):
            b, u = (bed(d) if callable(bed) else bed) + r.gauss(0, noise), (up(d) if callable(up) else up) + r.gauss(0, noise); h = u
            while h < b: out.append((source, kind, at(start, d, h), "", f"thing {len(out) % 7}")); h += step * r.uniform(.5, 1.5)
            out.append((source, kind, at(start, d, b), "", "last"))
        return out

    def test_nothing_and_little(self):
        for things in ((), [("x", "tweet", at("2024-01-01", 0, 12), "", "hi")], [("messenger", "dm_received", at("2024-01-01", i, 12), "Ada", "hi") for i in range(200)], self.days("2024-01-01", 5, 23)):
            d = self.every(self.person(things))
            for n in ("sleep", "attention", "links", "scrolling", "body"): self.assertEqual(d[n]["told"], [], n)

    def test_one_service_night(self):
        d = PAGES["sleep"](self.person(self.days("2024-01-01", 200, 23.5, 7.5)), {}); y = d["years"][-1]
        self.assertAlmostEqual(y["from"], 23.5, delta=.4); self.assertAlmostEqual(y["to"], 7.5, delta=.4); self.assertEqual((d["fair"], y["video"]), ([], 0))
        for word in ("later than in", "Saturday", "clock moved"): self.assertNotIn(word, self.titles(d))

    def test_a_new_service_is_not_a_new_habit(self):
        # The same nights in both years. From 2025 on a second service also sees the last two hours.
        old = self.days("2024-01-01", 730, 23, 8); new = [("messenger", "dm_sent", at("2025-01-01", i, 23 + j / 2), "Ada", "x") for i in range(364) for j in range(1, 5)]; db = self.person(old + new); d = PAGES["sleep"](db, {})
        self.assertGreater(d["years"][1]["from"] - d["years"][0]["from"], 1.2); self.assertLess(abs(d["fair"][0]["from"]), .5)
        self.assertNotIn("than in 2024", self.titles(d)); self.assertNotIn("since 2024", self.titles(PAGES["rhythm"](db, {})))

    def test_a_real_change_is_found(self):
        d = PAGES["sleep"](self.person(self.days("2024-01-01", 730, lambda d: 23 if d < 366 else 25.5, lambda d: 7 if d < 366 else 9.5)), {})
        self.assertLess(d["fair"][0]["from"], -1.8); self.assertIn("later than in 2024", self.titles(d))

    def test_free_days_come_from_the_data(self):
        late = lambda d: 10.5 if d % 7 in (4, 5) else 7.5   # 2024-01-01 is a Monday, so Friday and Saturday
        d = PAGES["sleep"](self.person(self.days("2024-01-01", 300, 23.5, late)), {}); self.assertEqual(d["free"]["days"], ["Friday", "Saturday"]); self.assertAlmostEqual(d["free"]["hours"], 3, delta=.5)

    def test_videos_that_play_on_do_not_keep_you_awake(self):
        things = self.days("2024-01-01", 200, 23, 9) + [("google", "watch", at("2024-01-01", i, 23.2 + j / 3), "Channel", "video") for i in range(200) for j in range(9)]
        y = PAGES["sleep"](self.person(things), {})["years"][-1]; self.assertAlmostEqual(y["from"], 23, delta=.5); self.assertGreater(y["video"], 120)

    def test_received_messages_are_no_sign(self):
        base = self.days("2024-01-01", 120, 23, 8); more = [("messenger", "dm_received", at("2024-01-01", i, 27), "Ada", "x") for i in range(120)]
        self.assertEqual(PAGES["sleep"](self.person(base), {})["years"], PAGES["sleep"](self.person(base + more), {})["years"])

    def test_links_need_a_link(self):
        r = random.Random(4); busy = [r.randint(1, 12) for _ in range(300)]; things = []
        for d, n in enumerate(busy):
            things += [("google", "search", at("2024-01-01", d, 10 + i / 5), "", "a") for i in range(n)] + [("chatgpt", "ai_prompt", at("2024-01-01", d, 14 + i / 5), "", "b") for i in range(n + r.randint(0, 2))]
            things += [("messenger", "call", at("2024-01-01", d, 18 + i / 5), "Ada", "") for i in range(r.randint(1, 12))]
        d = PAGES["links"](self.person(things), {}); pair = {frozenset((p["a"], p["b"])): p for p in d["pairs"]}; yes = pair[frozenset(("Searches", "AI prompts"))]; no = pair[frozenset(("Searches", "Calls"))]
        self.assertTrue(yes["sure"] and yes["r"] > .8); self.assertLess(abs(no["r"]), .2); self.assertIn("rise together", self.titles(d)); self.assertNotIn("Calls", d["told"][0][0]); self.assertEqual(d["spikes"], [])

    def test_a_shared_trend_is_not_a_link(self):
        r = random.Random(5); things = []
        for d in range(400):
            for s, k, h in (("google", "search", 9), ("chatgpt", "ai_prompt", 15)): things += [(s, k, at("2024-01-01", d, h + i / 20), "", "a") for i in range(max(1, round(1 + d / 12 + r.gauss(0, 2))))]
        self.assertFalse([p for p in PAGES["links"](self.person(things), {})["pairs"] if p["sure"] and abs(p["r"]) > .2])

    def test_unusual_day_says_who(self):
        things = [("messenger", "dm_sent", at("2024-01-01", d, 12 + i / 60), "Ada", "x") for d in range(150) for i in range(5 + d % 3)] + [("messenger", "dm_sent", at("2024-01-01", 70, 15 + i / 60), "Bo", "x") for i in range(200)]
        s = PAGES["links"](self.person(things), {})["spikes"]; self.assertEqual([(x["day"], x["who"]) for x in s], [("2024-03-11", "Bo")])

    def test_rhythm(self):
        d = PAGES["rhythm"](self.person(self.days("2024-01-01", 100, 23) + [("google", "search", at("2024-01-01", i, 12), "", "x") for i in range(110, 130)]), {}); h = {(w, h): n for w, h, n in d["heat"]}
        self.assertLessEqual(max(h.values()), 1); self.assertEqual(d["runs"]["on"][0][0], 100); self.assertEqual(d["runs"]["off"][0][0], 10); self.assertNotIn("busiest", self.titles(d))

    def test_attention(self):
        things = []
        for d in range(100):   # one search and one message in turn, and an answer within a minute
            for i in range(20): things.append(("google", "search", at("2024-01-01", d, 12) + i * 240, "", "x")); things.append(("messenger", "dm_sent", at("2024-01-01", d, 12) + i * 240 + 120, "Ada", "x"))
            things += [("google", "search", at("2024-01-01", d, 18) + i * 60, "", "x") for i in range(30)] + [("messenger", "dm_received", at("2024-01-01", d, 18) + 900, "Ada", "x"), ("messenger", "dm_sent", at("2024-01-01", d, 18) + 950, "Ada", "y")]
        d = PAGES["attention"](self.person(things), {}); self.assertEqual((d["pulled"]["n"], d["pulled"]["hit"]), (100, 100)); self.assertGreater(d["switch"][0]["rate"], 5); self.assertEqual(d["pace"], [])

    def test_scrolling_and_body(self):
        things = [("tiktok", "tiktok_watch", at("2024-01-01", d, 12) + i * 20, "", "") for d in range(40) for i in range(181)] + [("google", "watch", at("2024-01-01", d, 20) + i * 200, "Chan", "v") for d in range(40) for i in range(4)]
        d = PAGES["scrolling"](self.person(things), {}); p = {x["source"]: x for x in d["parts"]}; self.assertEqual((p["tiktok"]["usual"], p["tiktok"]["trend"], p["google"]["metres"], d["screens"]), (60, None, 0, 40 * 181))
        r = random.Random(2); steps = [("fit", f"2024-{1 + i // 28:02}-{1 + i % 28:02}", "steps", 1000 + r.randint(0, 900)) for i in range(140)]; d = PAGES["body"](self.person((), steps), {})
        self.assertEqual((d["metrics"][0]["days"], len(d["metrics"][0]["week"])), (140, 7)); self.assertNotIn("day for steps", self.titles(d))

    def measured(self, seed, tie):
        """400 days with steps and an invented service that writes down paddling and its minutes. tie: how much a day with many steps takes from the paddling."""
        r = random.Random(seed); things, m, slow = [], [], 0
        for i in range(400):
            day = datetime(2023, 1, 1) + timedelta(days=i); slow = .7 * slow + r.gauss(0, 900); steps = max(200, 6000 + slow + r.gauss(0, 1500) + 1500 * (day.weekday() == 5)); key = f"{day:%Y-%m-%d}"; m.append(("band", key, "steps", steps))
            if r.random() < .5 + tie * (6000 - steps) / 4000: m.append(("lake", key, "minutes paddling", r.randint(20, 90))); things.append(("lake", "game", int((day + timedelta(hours=15)).timestamp()), "Canoe", ""))
        return PAGES["body"](self.person(things, m), {})

    def test_what_goes_together(self):
        d = self.measured(1, .5); [p] = d["pairs"]; self.assertEqual((p["a"], p["b"], p["title"]), ("steps", "minutes paddling", "Less time paddling on days with more steps")); self.assertGreater(p["low"], p["high"]); self.assertIn(p["title"], self.titles(d))   # the service's own records are the same thing, so they are not a second finding
        paddle = next(x for x in d["metrics"] if x["name"] == "minutes paddling"); self.assertTrue(paddle["every"]); self.assertLess(paddle["months"][0][1], paddle["typical"])   # days without any count in the months
        self.assertLessEqual(sum(len(self.measured(s, 0)["pairs"]) for s in range(2, 32)), 4)   # thirty people without a link


if __name__ == "__main__": unittest.main()
