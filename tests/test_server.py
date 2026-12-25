import http.client, io, json, shutil, subprocess, tempfile, threading, time, unittest
from contextlib import redirect_stdout
from unittest import mock
from pathlib import Path
from urllib.parse import quote
import server, store
from saved import Answers
from analysis import PAGES
from analysis.profile import tools as profile_tools
import demo
from analysis.words import language, tone
from topics import topics


OLD = 1640995200


class Server(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.path = Path(cls.tmp.name) / "a.db"; w = store.Writer(cls.path, topics); t = 1700000000
        for i in range(400):
            for k, who, text in (("search", "", f"how python {i}"), ("watch", f"c{i % 9}", "anime"), ("dm_sent", "Sam", "100% yo"), ("dm_received", "Sam", "yo")):
                for j in range(1 + i % 4): w.add("google", k, t + i * 86400 + j, who, text)
        w.add("google", "search", OLD - 9, "", "porn oldword"); w.add("google", "visit", OLD - 9, "", "porn", "https://pornhub.com/oldword")
        w.add("google", "search", t, "", "porn newword"); w.add("google", "search", t, "", "teen porn thirdword")
        w.add("google", "visit", t, "", "x", "https://www.google.com/url?q=https://www.pornhub.com/a"); w.measure("google", "2023-01-01", "steps", 5)
        pic = Path(cls.tmp.name) / "a.jpg"; pic.write_bytes(b"jpegbytes"); mine = w.add("messenger", "dm_sent", t, "Sam", "[media]"); w.picture(mine, pic); w.picture(w.add("google", "search", t + 5, "", "porn pictureword"), pic); w.place(mine, 36.8, 10.2, "device")
        w.add("messenger", "dm_received", t, "Sam", "porn fromfriend"); w.finish()
        cls.before = cls.path.read_bytes()
        cls.srv = server.make(cls.path, 0); cls.port = cls.srv.server_address[1]; threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close(); cls.tmp.cleanup()

    def get(self, path, host=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("GET", path, headers={"Host": host} if host else {}); r = c.getresponse(); b = r.read(); c.close()
        return r.status, json.loads(b) if r.getheader("Content-Type").startswith("application/json") else b

    def test_adult_searches_are_never_stored(self):
        for word in (b"oldword", b"newword", b"thirdword", b"pictureword", b"pornhub"): self.assertNotIn(word, self.path.read_bytes())
        self.assertEqual(self.get("/api/records?q=fromfriend")[1]["total"], 1)   # what somebody else wrote is part of the chat
        for p in PAGES: code, body = self.get(f"/api/{p}?by=text"); self.assertEqual(code, 200, p); self.assertNotIn("adult", str(body).lower(), p)

    def test_photos_only_by_number(self):
        self.assertEqual(self.get("/photo/1"), (200, b"jpegbytes"))
        for p in ("2", "99", "../a.jpg", "a.jpg", ""): self.assertEqual(self.get("/photo/" + p)[0], 404, p)

    def test_day_place_and_connections(self):
        self.assertEqual(self.get("/api/places")[1]["spots"][0]["how"], "been"); self.assertEqual(self.get("/api/connect?lat=36.8&lng=10.2")[1]["n"], 1)
        d = self.get("/api/connect?topic=Coding")[1]; self.assertEqual((d["n"] > 0, len(d["trails"]) > 0), (True, False))

    def test_relationships(self):
        d = self.get("/api/relations")[1]; self.assertEqual([p["who"] for p in d["people"]], ["Sam"]); self.assertEqual(d["circle"][0]["top"][0][0], "Sam")
        self.assertEqual([language(t) for t in ("chnowa 3amel sahbi", "what is this", "123")], ["Arabic in Latin letters", "English", None])

    def test_tone(self):
        self.assertEqual([tone(t) for t in ("shut up haha", "ok mama", "my mom is nice", "1v1 now")], [{"insult", "laugh"}, {"kin"}, set(), {"contest"}])

    def test_tools_graph_includes_all_available_years(self):
        path = Path(self.tmp.name) / "tools.db"; w = store.Writer(path, topics)
        for year, kind in ((2019, "search"), (2020, "ai_prompt"), (2021, "search"), (2022, "ai_search")):
            w.add("google", kind, int(time.mktime(time.strptime(f"{year}-06-01", "%Y-%m-%d"))), "", kind)
        w.finish(); db = store.read(path)
        chart = next(profile_tools(db))[-1]
        self.assertEqual(chart["labels"], [2019, 2020, 2021, 2022])
        self.assertEqual([line[1] for line in chart["series"]], [[1, 0, 1, 0], [0, 1, 0, 1]])
        db.close()

    def test_demo_life(self):
        """A made-up life fills every page, people get sensible labels, and real data is never replaced by it."""
        path = Path(self.tmp.name) / "demo.db"
        with redirect_stdout(io.StringIO()): demo.fill(path)
        db = store.read(path); d = {p["who"]: p for p in PAGES["relations"](db, {})["people"]}
        self.assertEqual({k: d[k]["group"] for k in ("Noor Haddix", "Mama", "Oskar Fenwick")}, {"Noor Haddix": "Best friends", "Mama": "Family", "Oskar Fenwick": "Drifted apart"})
        self.assertIn("Rivals", d["Theo Marlowe"]["tags"]); self.assertIn("Tension", d["Dana Brook"]["tags"])
        self.assertTrue(any("Sunday football" in l["why"] for l in PAGES["graph"](db, {})["links"])); self.assertEqual({t["name"] for t in PAGES["places"](db, {})["trips"]}, {"near Barcelona, Spain", "near Stockholm, Sweden"}); db.close()
        with self.assertRaises(SystemExit): demo.fill(path)

    def test_an_empty_database_breaks_nothing(self):
        path = Path(self.tmp.name) / "empty.db"; store.Writer(path, topics).finish(); db = store.read(path)
        for p in PAGES: PAGES[p](db, {"by": "text"})
        db.close()

    def test_import_button(self):
        def post(origin):
            c = http.client.HTTPConnection("127.0.0.1", self.port); c.request("POST", "/api/services", headers={"Origin": origin} if origin else {}); r = c.getresponse(); r.read(); c.close(); return r.status
        self.assertEqual([post(None), post("http://evil.test")], [403, 403]); self.assertEqual(post(f"http://127.0.0.1:{self.port}"), 200)
        for _ in range(100):
            d = self.get("/api/services")[1]
            if d["state"] != "running": break
            time.sleep(.1)
        self.assertEqual((d["state"], d["lines"][-1]), ("failed", "No exports found there, so nothing was changed.")); self.assertEqual(self.path.read_bytes(), self.before)

    def test_every_grouping(self):
        for by in ("year", "month", "hour", "weekday", "source", "kind", "who", "text", "topic"): self.assertTrue(self.get(f"/api/explore?by={by}&split=topic")[1]["rows"], by)

    def test_percent_sign_is_not_a_wildcard(self): self.assertEqual(self.get("/api/records?q=" + quote("100%"))[1]["total"], 1000)
    def test_other_hosts_refused(self): self.assertEqual(self.get("/", "evil.test")[0], 403)

    def test_sql(self):
        ask = lambda q: self.get("/api/sql?q=" + quote(q))[1]
        self.assertEqual(ask("select count(*) from metric")["rows"], [[1]]); self.assertIn("error", ask("select * from apart"))
        for q in ("delete from rec", "attach 'x' as y", "pragma writable_schema=1", "drop view rec", "select text from main.rec"): self.assertIn("error", ask(q), q)
        self.assertEqual(self.path.read_bytes(), self.before)


class Saved(unittest.TestCase):
    """Pages are worked out once, kept on disk, and forgotten as soon as the data changes."""
    def test_answers(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "a.db"; calls = []; write = lambda text: (lambda w: (w.add("google", "search", 1700000000, "", text), w.finish()))(store.Writer(f, topics))
            def slow(db, a): calls.append(1); time.sleep(.2); return {"text": db.execute("select text from rec").fetchone()[0]}
            write("one"); pages = {"slow": slow}; first = Answers(f, pages, keep=True); got = []
            both = [threading.Thread(target=lambda: got.append(first.get("slow", {}))) for _ in range(2)]; [x.start() for x in both]; [x.join() for x in both]
            self.assertEqual((len(calls), got[0], got[1]), (1, b'{"text": "one"}', got[0]))
            Answers(f, pages, keep=True).get("slow", {}); self.assertEqual(len(calls), 1)   # a restart reads it from disk
            time.sleep(.02); write("two"); self.assertEqual(first.get("slow", {}), b'{"text": "two"}')

    def test_filters_a_click_brings_along(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "a.db"; w = store.Writer(f, topics)
            for h in range(24): w.add("google", "visit", 1700000000 + h * 3600, "", f"p{h}", "https://example.com/a" if h < 3 else "")
            w.finish(); db = store.read(f); count = lambda **a: PAGES["records"](db, a)["total"]
            self.assertEqual((count(hour="4"), count(night="1"), count(url="example.com"), count(wd="9")), (1, 5, 3, 0)); db.close()

    @unittest.skipUnless(shutil.which("node"), "Node is only needed for this check")
    def test_every_script_parses(self):
        for f in (Path(server.__file__).parent / "web").glob("*.js"):
            r = subprocess.run(["node", "--input-type=module", "--check"], input=f.read_bytes(), capture_output=True); self.assertEqual(r.returncode, 0, f"{f.name}: {r.stderr.decode()[-200:]}")


if __name__ == "__main__": unittest.main()
