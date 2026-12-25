"""People joined over services, group roles and service pages, on small made-up data. Run: python -m unittest tests.test_people"""
import json, sqlite3, sys, unittest
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parents[1]))
import analysis, store
from analysis import PAGES, beside, bonds

G = sys.modules["analysis.groups"]
PAGE = "relations people groups graph messenger instagram facebook google tiktok x chatgpt claude".split()
T0 = datetime(2022, 1, 3, 15).timestamp()
at = lambda day, sec=0: int(T0 + day * 86400 + sec)


def made(records, voices=(), info=()):
    """records: (source, kind, ts, who, text)"""
    db = sqlite3.connect(":memory:"); db.executescript(store.SCHEMA)
    for i, (s, k, t, w, x) in enumerate(sorted(records, key=lambda r: r[2]), 1):
        d = datetime.fromtimestamp(t); db.execute("insert into rec values(?,?,?,?,?,?,?,?,?,?,?,?)", (i, s, k, t, f"{d:%Y-%m-%d}", f"{d:%Y-%m}", d.year, d.hour, d.weekday(), w, x, ""))
    for t, name in voices: db.execute("insert into voice select id, ?, 0 from rec where ts=?", (name, t))
    db.executemany("insert into info values(?,?)", info); db.executescript(store.INDEXES); return db


def chat(who, days, slow=60, source="messenger", back=30):
    """Two messages each a day. They answer after `slow` seconds, the owner after `back`."""
    return [r for d in days for r in ((source, "dm_sent", at(d), who, "hello there"), (source, "dm_received", at(d, slow), who, "hi you"), (source, "dm_sent", at(d, slow + back), who, "how are things"), (source, "dm_received", at(d, 2 * slow + back), who, "all good"))]


class Bonds(unittest.TestCase):
    def test_middle_wait_counts_unanswered(self):
        fast = [(10, True)] * 10
        self.assertEqual(bonds.middle(fast), 10)
        self.assertIsNone(bonds.middle(fast + [(10_000, False)] * 30))             # most never got an answer, so there is no middle to name
        self.assertEqual(bonds.middle([(t, True) for t in range(1, 21)]), 10)
        self.assertIsNone(bonds.middle(fast[:9]))                                  # too few answers

    def test_waits_have_the_right_side(self):
        theirs, mine = bonds.waits([(0, 0), (20, 0), (50, 1), (150, 0), (30_000, 0)], 31_000)   # they write twice, then wait again after a silence
        self.assertEqual((theirs, mine), ([(30, True), (29_850, False), (1000, False)], [(100, True)]))

    def test_silence_is_measured_against_that_chat(self):
        daily, monthly = list(range(100)), list(range(0, 3000, 30))
        self.assertLess(bonds.silence(daily, 140)[3], .02); self.assertGreater(bonds.silence(monthly, 3000)[3], .5)

    def test_closest_person_changes(self):
        db = made(chat("Ana Reed", range(0, 200)) + chat("Bo Lind", range(200, 500)) + chat("Cy Moss", range(0, 500, 9))); d = bonds.bonds(db)
        self.assertEqual([e["who"] for e in d["eras"]], ["Ana Reed", "Bo Lind"]); self.assertIn("Ana Reed", [q[0] for q in d["quiet"]]); self.assertNotIn("Cy Moss", [q[0] for q in d["quiet"]])
        self.assertTrue(any("Bo Lind was your closest" in t for t, _ in d["told"]))

    def test_found_again(self):
        d = bonds.bonds(made(chat("Ana Reed", [*range(0, 40), *range(400, 440)]) + chat("Bo Lind", range(0, 440))))
        self.assertEqual([(w, n) for w, n, *_ in d["back"]], [("Ana Reed", 361)])

    def test_same_person_needs_the_same_letters(self):
        db = made(chat("Zoé Marchetti", range(5)) + chat("Zoe Marquez", range(5)) + chat("Max Oduya", range(5)) + [("instagram", "follow", at(1), w, "") for w in ("zoe_marchetti", "max.oduya.fan", "oduya_max", "zoe")])
        self.assertEqual({(s["who"], s["as"]) for s in bonds.same(db)}, {("Zoé Marchetti", "zoe_marchetti"), ("Max Oduya", "oduya_max")})

    def test_two_people_talking_at_once_are_not_one(self):
        self.assertEqual(bonds.same(made(chat("Zoe Marchetti", range(20)) + chat("zoe marchetti", range(5, 15)))), [])

    def test_friend_first(self):
        db = made(chat("Ana Reedham", range(30, 60)) + chat("Bo Lind", range(60)) + [("facebook", "friend", at(0, -500), "Ana Reedham", ""), ("instagram", "follow", at(10), "ana.reedham", "")]); d = bonds.friend(db, "Ana Reedham")
        self.assertEqual([t for _, t, _ in d["firsts"]], ["Facebook friends", "You followed them", "First private message"]); self.assertEqual((d["me"], d["them"], d["both"], d["as"]), (30, 60, 30, ["ana.reedham"]))
        self.assertEqual(bonds.friend(db, "Nobody Here"), {"n": 0})

    def test_many_tests_need_more(self):
        self.assertEqual(bonds.sure([(.04, "a")]), ["a"]); self.assertEqual(bonds.sure([(.04, "a")] + [(.9, i) for i in range(20)]), [])


class Groups(unittest.TestCase):
    def test_roles_need_more_than_talking_a_lot(self):
        rec, voices, crew = [], [], ["Ana Reed", "Bo Lind", "Cy Moss"]
        for d in range(120):
            for i in range(9):
                t = at(d, i * 60); w = crew[(i + d) % 3] if i else "Ana Reed"; rec.append(("messenger", "dm_received", t, "Crew (group)", "https://a.example" if w == "Bo Lind" and i % 2 else "hey")); voices.append((t, w))
        r = {t: w for t, _, w, *_ in G.roles(made(rec, voices))}
        self.assertEqual(r["Gets it going"], "Ana Reed"); self.assertEqual(r["Drops the links"], "Bo Lind"); self.assertNotIn("Up at night", r)


class Services(unittest.TestCase):
    def test_late_and_stopped(self):
        rec = [("google", "search", at(d, h * 3600), "", f"thing {d}") for d in range(200) for h in (0, 2, 4)] + [("tiktok", "search", at(d, 10 * 3600 + i * 60), "", f"other {d}") for d in range(200) for i in range(3)] + [("google", "vote", at(d, 99), "Some Channel", "q") for d in range(60)]
        db = made(rec); told = [t for _, t, _ in beside.beside(db, "tiktok")["told"]]; self.assertIn("TikTok gets your late hours", told)
        self.assertEqual([s[0] for s in beside.beside(db, "google")["stopped"]], ["vote"])

    def test_traced_matches_whole_words(self):
        db = made([("google", "search", at(1), "", "3d printing at home"), ("google", "search", at(2), "", "carpet")])
        self.assertEqual(beside.traced(db, ["3D printing", "Car", "Carpet (floor)"]), (["3D printing", "Carpet (floor)"], ["Car"]))


class Every(unittest.TestCase):
    """No page may break on missing or tiny data, or say something it can't know."""
    def run_all(self, db, silent=True):
        for p in PAGE:
            with self.subTest(p):
                d = PAGES[p](db, {}); json.dumps(d, default=str)
                if silent: self.assertEqual(d.get("told", []), [])
        json.dumps(PAGES["relations"](db, {"who": "Ana Reed"}), default=str); self.assertEqual(bonds.bonds(db)["told"], [])

    def test_empty(self): self.run_all(made([]))
    def test_one_message(self): self.run_all(made([("messenger", "dm_sent", at(0), "Ana Reed", "hi")]))
    def test_one_of_everything(self):
        kinds = {"google": "search watch vote playlist_add directions purchase install comment live_chat video_like video_dislike", "instagram": "post_like story_like follow follower comment dm_sent dm_received instant call", "facebook": "friend post_like poke poke_sent app_login page_like shared_with_facebook", "tiktok": "tiktok_watch search dm_sent dm_received live_watch", "x": "post x_like dm_sent device_access", "chatgpt": "ai_prompt", "claude": "ai_prompt", "messenger": "dm_sent dm_received call call_missed unsent reaction chat_event"}
        for s, k in kinds.items():
            with self.subTest(s): self.run_all(made([(s, x, at(i), "Ana Reed", "a word") for i, x in enumerate(k.split())]))
        self.run_all(made([(s, x, at(i), "Ana Reed", "a word") for s, k in kinds.items() for i, x in enumerate(k.split())]))

    def test_no_words_from_nowhere(self):
        for t, text in bonds.bonds(made(chat("Ana Reed", range(300)))).get("told", []): self.assertNotRegex(t + text, r"\b(None|nan|he|she|his|her)\b")


if __name__ == "__main__": unittest.main()
