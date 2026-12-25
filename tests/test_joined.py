"""The four pages that put services side by side, with small made-up people."""
import random, tempfile, unittest
from pathlib import Path
import store
from analysis import joined
from analysis.meanwhile import meanwhile
from analysis.kinds import cluster, fit
from analysis.passed import codes
from topics import topics

T, DAY = 1609495200, 86400   # 1 Jan 2021, 10:00 UTC
PAGES = {n: getattr(joined, n) for n in ("chapters", "kinds", "reflexes", "passed")} | {"meanwhile": meanwhile}


class Made(unittest.TestCase):
    def made(self, fill):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics); fill(w); w.finish(); db = store.read(f); self.addCleanup(db.close); return db


class Small(Made):
    def test_empty_one_service_and_tiny(self):
        def one(w):
            for i in range(400): w.add("google", "search", T + i * DAY // 2, "", f"football scores {i % 9}")
        def tiny(w):
            w.add("messenger", "dm_sent", T, "Sam", "hi"); w.add("google", "search", T + 60, "", "weather"); w.add("messenger", "dm_received", T + 90, "Sam", "https://youtu.be/abcdefghijk")
        for name, fill in {"empty": lambda w: w.add("other", "note", T), "one": one, "tiny": tiny}.items():
            db = self.made(fill)
            for page, run in PAGES.items():
                with self.subTest(data=name, page=page):
                    d = run(db, {}); self.assertIsInstance(d, dict)
                    if name != "one": self.assertFalse(d.get("told"), d.get("told"))


class Chapters(Made):
    def life(self, change, youtube=0):
        """Two years of messages and searches. Halfway, the friend and the subject change, or nothing does."""
        rnd = random.Random(3)
        def fill(w):
            for d in range(728):
                late = change and d >= 364
                for i in range(6):
                    at = T + d * DAY + i * 3000 + rnd.randrange(2000); w.add("messenger", "dm_sent", at, rnd.choice(["Ben", "Ben", "Ben", "Kim"] if late else ["Ana", "Ana", "Ana", "Kim"]), "see you there"); w.add("google", "search", at + 50, "", rnd.choice(["football match score", "football league"] if late else ["guitar chords", "piano lesson"]))
                    if youtube and d >= youtube: w.add("google", "watch", at + 90, "Channel", "some video")
        return joined.chapters(self.made(fill), {})["chapters"]

    def test_a_real_change_is_found_where_it_happened(self):
        c = self.life(True); self.assertEqual(len(c), 2, [(x["from"], x["name"]) for x in c]); self.assertTrue("2021-12-15" <= c[1]["from"] <= "2022-01-15", c[1]["from"])
        self.assertIn("Ana", [w for w, _ in c[0]["who"]]); self.assertIn([True, "who", "Ben"], c[1]["change"])

    def test_nothing_changes(self): self.assertEqual(len(self.life(False)), 1)

    def test_a_service_that_begins_is_not_a_chapter(self): self.assertEqual(len(self.life(False, youtube=400)), 1)


class Kinds(Made):
    def test_two_shapes_of_day(self):
        rnd = random.Random(5)
        def fill(w):
            for d in range(420):
                day = T - 10 * 3600 + d * DAY
                if d % 7 < 2:
                    for i in range(rnd.randint(25, 35)): w.add("google", "watch", day + 20 * 3600 + rnd.randrange(3 * 3600), "Channel", "a video")
                elif d % 7 < 5:
                    for i in range(rnd.randint(25, 35)): w.add("messenger", "dm_sent", day + 9 * 3600 + rnd.randrange(3 * 3600), "Ana", "hello")
                else:
                    for i in range(rnd.randint(5, 8)): w.add("google", "search", day + 14 * 3600 + rnd.randrange(3 * 3600), "", "weather")
        db = self.made(fill); a = joined.kinds(db, {}); self.assertGreaterEqual(len(a["kinds"]), 3); self.assertEqual(a, joined.kinds(db, {}))
        self.assertEqual(sum(k["n"] for k in a["kinds"]), a["n"]); self.assertEqual(len({k["name"] for k in a["kinds"]}), len(a["kinds"])); self.assertTrue(any("watching" in k["name"] for k in a["kinds"]), [k["name"] for k in a["kinds"]])
        self.assertTrue(any(max(k["week"]) > .9 for k in a["kinds"]))

    def test_groups_are_apart(self):
        p = [(x + random.Random(i).random() / 9, 0) for i, x in enumerate([0, 5] * 20)]; c = cluster(p, 2, random.Random(1)); self.assertEqual(sorted(round(x) for x, _ in c), [0, 5]); self.assertGreater(fit(p, c), .9)


class Reflexes(Made):
    def moves(self, habit):
        rnd = random.Random(9); do = [("google", "search", "", "weather"), ("messenger", "dm_sent", "Ana", "hi"), ("tiktok", "tiktok_watch", "", ""), ("chatgpt", "ai_prompt", "", "explain this")]
        def fill(w):
            for d in range(300):
                at = T + d * DAY
                for _ in range(8):
                    x = rnd.randrange(4)
                    for _ in range(4): w.add(*do[x][:2], at, *do[x][2:]); at += 60; x = 1 if habit and x == 0 and rnd.random() < .8 else rnd.randrange(4)
                    at += 3600
        return joined.reflexes(self.made(fill), {})

    def test_a_habit_is_found(self):
        d = self.moves(True); s = d["strong"][0]; self.assertEqual((s["a"], s["b"]), ("Google", "Messenger")); self.assertGreater(s["share"], 1.5 * s["want"])

    def test_chance_is_not_a_habit(self): self.assertLessEqual(len(self.moves(False)["strong"]), 1)


class Passed(Made):
    def test_codes(self):
        same = ["https://www.youtube.com/watch?v=abcdefghijk&t=3", "look https://youtu.be/abcdefghijk?si=x", "https://youtube.com/shorts/abcdefghijk"]
        self.assertEqual(len({str(sorted(codes(u))) for u in same}), 1); self.assertTrue(codes(same[0])); self.assertFalse(codes("https://example.com/watch?v=abcdefghijk"))

    def test_who_sends_what_gets_watched(self):
        url = lambda p, i: f"https://www.youtube.com/watch?v={p}{i:010d}"
        def fill(w):
            w.add("google", "watch", T - DAY, "Channel", "older", url("z", 0))
            for i in range(60):
                at = T + i * DAY; w.add("messenger", "dm_received", at, "Ana", url("a", i)); w.add("messenger", "dm_received", at + 5, "Bob", url("b", i))
                if i % 2: w.add("google", "watch", at + 3600, "Channel", f"video {i}", url("a", i))
            [w.add("messenger", "dm_sent", T + i * DAY + 7200, "Bob", url("a", i)) for i in (3, 7, 11)]
            w.add("google", "search", T + 99 * DAY, "", "best noodles nearby"); w.add("tiktok", "video_search", T + 99 * DAY + 600, "", "best noodles nearby")
        d = joined.passed(self.made(fill), {}); by = {p["who"]: p for p in d["people"]}
        self.assertEqual((by["Ana"]["after"], by["Bob"]["after"]), (30, 0)); self.assertEqual(d["relay"]["n"], 3); self.assertEqual(d["relay"]["routes"][0][:2], ["Ana", "Bob"]); self.assertEqual(d["twice"]["n"], 1)


class Meanwhile(Made):
    def play(self, differ):
        """Games on every third evening. When differ is set, videos stop during them and searches triple."""
        rnd = random.Random(8)
        def fill(w):
            for d in range(300):
                eve = T + d * DAY + 8 * 3600; on = d % 3 == 0   # from 18:00 UTC, three hours
                if on: w.add("discord", "game", eve, "Skyforge", "180 min")
                for i in range(30):
                    at = eve + i * 360 + rnd.randrange(300)
                    if rnd.random() < (.05 if on and differ else .5): w.add("tiktok", "watch", at, "someone", "a video")
                    if rnd.random() < (.6 if on and differ else .2): w.add("google", "search", at + 20, "", "boss guide" if on and differ else rnd.choice(["bread", "weather", "bus times"]))
        return meanwhile(self.made(fill), {})

    def test_what_changes_during_a_game(self):
        d = self.play(True); k = next(k for k in d["kinds"] if k["what"] == "games"); r = {x[0]: x[1] for x in k["rows"]}
        self.assertLess(r["TikTok"], .5); self.assertGreater(r["Google"], 1.8); self.assertIn("boss", [s[0] for s in k["subjects"]]); self.assertTrue(d["told"])

    def test_nothing_is_said_when_nothing_changes(self):
        d = self.play(False); self.assertFalse([k["rows"] for k in d["kinds"] if k["rows"]]); self.assertFalse(d["told"])


if __name__ == "__main__": unittest.main()
