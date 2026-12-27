"""Interests, rabbit holes, companies, findings and the pages about apps and years, on small made-up people."""
import json, random, tempfile, unittest
from datetime import date, timedelta
from pathlib import Path
import store
from analysis import PAGES
from analysis.arcs import arcs, holds
from analysis.interests import fair
from topics import topics

T, DAY = 1609495200, 86400   # 1 Jan 2021, 10:00 UTC
MINE = ("profile", "drift", "eras", "evolution", "asking", "taste", "games", "channels", "songs", "curious", "companies", "wrapped", "algorithm", "life", "day")
FILL = "lamp river paper cloud stone window garden bottle carpet ladder basket candle feather pillow button ribbon hammer saddle anchor copper velvet marble timber meadow harbor lantern pebble thimble".split()
THING = "zorblat quimby fendrake".split()
OTHER = [x.split() for x in ("wexley tarnib ovrek", "jundle sprock vimrat", "plinder gorvax hestil", "mirbo clanth dworvel", "quastor belfin ruddick")]


def filler(w, r, days, each=3):
    for d in range(days):
        for i in range(each): w.add("google", "search", T + d * DAY + i * 3600, "", " ".join(r.sample(FILL, 2)))


def obsessed(w, spans=((200, 40), (700, 40)), days=1000):
    """Three made-up words that arrive on TikTok, reach Google minutes later, let go, and come back."""
    r = random.Random(4); filler(w, r, days)
    for d in range(0, days, 3): w.add("tiktok", "search", T + d * DAY + 20000, "", " ".join(r.sample(FILL, 2)))
    for a, n in spans:
        for d in range(a, a + n): w.add("tiktok", "search", T + d * DAY + 30000, "", " ".join(r.sample(THING, 2)) + f" {r.choice(FILL)}"); w.add("google", "search", T + d * DAY + 30300, "", " ".join(THING) + f" {r.choice(FILL)}")
    for i, group in enumerate(OTHER):   # things that come up now and then, all the time
        for d in range(i, days, 9): w.add("google", "search", T + d * DAY + 25000, "", " ".join(group) + f" {r.choice(FILL)}")
    for i in range(12): w.add("google", "search", T + 710 * DAY + 40000 + i * 240, "", " ".join(THING) + f" {FILL[i]}")


class Mind(unittest.TestCase):
    def made(self, fill):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics); fill(w); w.finish(); db = store.read(f); self.addCleanup(db.close); return db

    def test_every_page_survives_little_data(self):
        def searches(w):
            for i in range(400): w.add("google", "search", T + i * DAY // 2, "", f"football scores {i % 9}")
        def tiny(w): w.add("messenger", "dm_sent", T, "Sam", "hi"); w.add("google", "search", T + 60, "", "weather"); w.add("facebook", "game", T + 90, "Farm"); w.add("google", "playlist_add", T, "Mix", "", "https://www.youtube.com/watch?v=abcdefghijk")
        def labels(w): w.add("facebook", "post", T, "", "hello"); w.note("facebook_interests", json.dumps(["Gardening"]))
        for name, fill in {"empty": lambda w: None, "searches": searches, "tiny": tiny, "labels": labels}.items():
            db = self.made(fill)
            for page in MINE:
                with self.subTest(data=name, page=page): json.dumps(PAGES[page](db, {}))
        self.assertEqual(PAGES["profile"](self.made(tiny), {})["findings"], [])

    def test_a_subject_nobody_named(self):
        db = self.made(obsessed); found = [s for s in arcs(db)["subjects"] if set(THING) <= set(s["words"])]; self.assertEqual(len(found), 1)
        h = found[0]["holds"]; self.assertEqual(len(h), 2)
        for (a, b, n, long), start in zip(h, (200, 700)): self.assertAlmostEqual(long, 40, delta=4)
        self.assertEqual(found[0]["path"][:2], ["tiktok", "google"]); self.assertFalse(found[0]["now"])
        d = PAGES["curious"](db, {}); self.assertEqual(set(d["dives"][0]["name"].split()), set(THING)); self.assertGreaterEqual(d["dives"][0]["n"], 12)
        self.assertTrue(any("came back after" in t for t, _ in d["told"]))

    def test_no_obsession_without_one(self):
        db = self.made(lambda w: filler(w, random.Random(1), 900)); self.assertFalse([s for s in arcs(db)["subjects"] if s["holds"]])
        self.assertFalse(any("came back" in t for t, _ in PAGES["drift"](db, {})["told"]))

    def test_a_busy_month_is_not_a_hold(self):
        r = random.Random(2); load = [((date(2021, 1, 1) + timedelta(i)).isoformat(), 60 if 300 <= i < 330 else 5) for i in range(720)]
        hits = {d for d, n in load if r.random() < 1 - .99 ** n}; self.assertEqual(holds(hits, load), [])   # every thing has the same chance, there are only more of them
        self.assertEqual(len(holds(hits | {d for d, _ in load[500:540]}, load)), 1)

    def test_a_new_service_is_not_a_new_interest(self):
        cells = {("search", y): 1000 for y in (2021, 2022, 2023)} | {("likes", 2023): 4000}; topic = {("search", y): 100 for y in (2021, 2022, 2023)} | {("likes", 2023): 2000}
        level = fair(cells, {"Food": topic})["Food"]; self.assertAlmostEqual(level[2021], level[2023], delta=1)
        topic = {("search", 2021): 100, ("search", 2022): 100, ("search", 2023): 300, ("likes", 2023): 2000}; level = fair(cells, {"Food": topic})["Food"]; self.assertGreater(level[2023], 2.5 * level[2021])

    def test_labels_against_the_data(self):
        def fill(w): obsessed(w); w.note("facebook_interests", json.dumps(["Zorblat (game)", "Lamp (channel)", "Deep sea fishing"])); w.note("facebook_advertisers", json.dumps(["Quimby", "Nobody Knows Ltd"])); w.add("google", "search", T, "", "quimby"); w.add("google", "search", T, "", "zorblat")
        d = PAGES["companies"](self.made(fill), {}); s = d["judged"]["services"][0]; self.assertEqual((s["best"][0][0], s["odd"]), ("Zorblat (game)", ["Deep sea fishing"])); self.assertNotIn("Lamp (channel)", [x for x, _ in s["best"]]); self.assertEqual(d["met"][0][0], "Quimby"); self.assertEqual(d["met_n"], 1)
        self.assertFalse([m for m in d["judged"]["missed"] if "zorblat" in m[0]])

    def test_what_never_left_did_not_come_back(self):
        def steady(w):
            obsessed(w)
            for d in range(240, 700, 20): w.add("google", "search", T + d * DAY + 31000, "", " ".join(THING))
        for fill, back in ((obsessed, True), (steady, False)):
            told = [t for t, _ in PAGES["curious"](self.made(fill), {})["told"]]; self.assertEqual(any("zorblat" in t and "came back after" in t for t in told), back)

    def test_games_start_when_the_store_says(self):
        def fill(w):
            w.note("google_games", json.dumps([["Tile Harbor", "2019-03-02", "2021-03-01", 0]])); w.note("google_me", "Robin Vale")
            for i in range(12): w.add("google", "game", T + i * DAY, "Tile Harbor"); w.add("google", "game", T + i * DAY + 60, "Google Play Games"); w.add("instagram", "post_like", T + i * DAY, "Robin Vale", "me"); w.add("google", "search", T + i * DAY, "", f"thing {i}")
            for i in range(320): w.add("instagram", "post_like", T + i * 3600, "Someone Else", "a post")
        db = self.made(fill); found = [(e["day"], e["text"]) for y in PAGES["life"](db, {})["years"] for e in y["events"] if e["kind"] == "game"]; self.assertEqual(found, [("2019-03-01", "You start playing Tile Harbor")])
        w = PAGES["wrapped"](db, {}); self.assertEqual([x[0] for x in w["games"]], ["Tile Harbor"]); self.assertEqual([x[0] for x in w["creators"]], ["Someone Else"])

    def test_wrapped_has_a_slide_for_what_the_year_holds(self):
        """Movement, AI and Discord only show up with their data, and two services that counted the same steps count once."""
        def busy(w):
            for i in range(320): w.add("google", "search", T + i * 3600, "", f"thing {i}")
            for i in range(40):
                day = str(date.fromtimestamp(T + i * DAY)); w.measure("google", day, "steps", 1000); w.measure("health", day, "steps", 2000 + i); w.measure("health", day, "metres walked", 1500); w.measure("discord", day, "minutes in voice", 60)
                w.add("chatgpt", "ai_prompt", T + i * DAY, "a chat", f"question {i}"); w.add("discord", "server_message", T + i * DAY, "Night Shift", "hello")
            for i in range(9): w.add("health", "workout", T + i * DAY, "Rowing")
        w = PAGES["wrapped"](self.made(busy), {}); self.assertEqual((w["moved"]["steps"], w["moved"]["metres"], w["moved"]["days"], w["moved"]["best"][1], w["moved"]["workouts"]), (80780, 60000, 40, 2039, [["Rowing", 9]] if isinstance(w["moved"]["workouts"][0], list) else [("Rowing", 9)]))
        self.assertEqual((w["asked"]["n"], w["asked"]["days"]), (40, 40)); self.assertEqual((w["discord"]["hours"], w["discord"]["servers"][0][0]), (40, "Night Shift"))
        def plain(w):
            for i in range(320): w.add("google", "search", T + i * 3600, "", f"thing {i}")
        w = PAGES["wrapped"](self.made(plain), {}); self.assertEqual((w["moved"], w["asked"], w["discord"]), (None, None, None))

    def test_each_search_box_has_a_job(self):
        def fill(w):
            for i in range(150):
                w.add("google", "search", T + i * DAY, "", f"football match score {i}"); w.add("tiktok", "search", T + i * DAY + 60, "", f"pasta recipe dinner {i}")
            w.add("google", "search", T + 149 * DAY, "", "blue lantern"); w.add("tiktok", "search", T + 149 * DAY + 5, "", "blue lantern")
        d = PAGES["asking"](self.made(fill), {}); job = {a["app"]: [t[0] for t in a["topics"]] for a in d["jobs"]["apps"]}; self.assertIn("Football", job["google"]); self.assertIn("Food", job["tiktok"]); self.assertNotIn("Food", job["google"]); self.assertEqual(d["everywhere"][0][:2], ["blue lantern", ["google", "tiktok"]])

    def test_one_video_in_two_services(self):
        link = "https://www.youtube.com/watch?v=abcdefghijk"
        def fill(w): w.add("messenger", "dm_received", T, "Sam", "look https://youtu.be/abcdefghijk?si=x"); w.add("google", "watch", T + 600, "Maker", "A made-up video", link); w.add("google", "watch", T + 900, "Maker", "Another", "https://www.youtube.com/watch?v=zzzzzzzzzzz")
        d = PAGES["taste"](self.made(fill), {})["crossed"]; self.assertEqual((d["n"], d["came"], d["rows"][0]["title"], len(d["rows"][0]["steps"])), (1, 1, "A made-up video", 2))

    def test_findings_differ_between_people(self):
        def watcher(w):
            r = random.Random(3)
            for i in range(900): w.add("google", "watch", T + i * DAY, f"Channel {r.randrange(40)}", "clip")
        a, b = (PAGES["profile"](self.made(f), {})["findings"] for f in (obsessed, watcher)); self.assertTrue(a and b); self.assertFalse({x["claim"] for x in a} & {x["claim"] for x in b})
        for found in (a, b):
            for area in {x["area"] for x in found}: self.assertLessEqual(sum(x["area"] == area for x in found), 2)

    def test_day_and_life(self):
        db = self.made(obsessed); year = PAGES["life"](db, {})["years"]; self.assertTrue(any(e["kind"] == "subject" and "zorblat" in e["text"] for y in year for e in y["events"]))
        self.assertGreater(PAGES["day"](db, {"day": "2022-12-12"})["usual"]["above"], .9)


if __name__ == "__main__": unittest.main()
