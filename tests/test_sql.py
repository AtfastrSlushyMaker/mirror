"""The SQL page: it answers, it explains, and it never writes or shows what is protected."""
import http.client, io, json, sqlite3, tempfile, threading, time, unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock
from urllib.parse import urlencode
import demo, server, sqlpage, store
from topics import topics

ENDLESS = "with recursive a(n) as (select 1 union all select n + 1 from a) select count(*) from a"


class Sql(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); cls.path = Path(cls.tmp.name) / "a.db"; w = store.Writer(cls.path, topics); t = 1700000000
        for i in range(700): w.add("google", "search", t + i * 3600, "", f"how python {i}")
        w.add("messenger", "dm_sent", t, "Sam O'Neil", "hello"); w.add("messenger", "dm_received", t, "Sam O'Neil", "yo 😀")
        w.add("google", "search", t, "", "porn openword"); pic = Path(cls.tmp.name) / "hiddenfile.jpg"; pic.write_bytes(b"x")
        secret = w.add("google", "search", t, "", "teen porn secretword", "https://x.test/secretword"); w.picture(secret, pic); w.place(secret, 1, 2, "device", "secretword"); w.voice(secret, "secretword")
        w.measure("google", "2023-01-01", "steps", 5); w.finish(); cls.before = cls.path.read_bytes()
        cls.srv = server.make(cls.path, 0); cls.port = cls.srv.server_address[1]; threading.Thread(target=cls.srv.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls): cls.srv.shutdown(); cls.srv.server_close(); cls.tmp.cleanup()

    def tearDown(self): self.assertEqual(self.path.read_bytes(), self.before); self.assertEqual(sqlpage.RUNNING, {})

    def get(self, **a):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=30); c.request("GET", "/api/sql?" + urlencode(a)); r = c.getresponse(); b = r.read(); c.close(); self.assertEqual(r.status, 200); return json.loads(b)
    def ask(self, q): return sqlpage.run(self.path, q)

    def test_answers(self):
        d = self.get(q="select count(*) as n from metric; "); self.assertEqual((d["columns"], d["rows"], d["cut"]), (["n"], [[1]], False)); self.assertGreaterEqual(d["ms"], 0)
        self.assertEqual([(len(d["rows"]), d["cut"]) for d in (self.ask("select id from rec"), self.ask("select id from rec limit 500"))], [(500, True), (500, False)])
        self.assertEqual(self.ask("with recursive a(n) as (select 1 union all select n + 1 from a where n < 5) select sum(n) from a")["rows"], [[15]])
        self.assertEqual(self.ask("select 9e999, 9007199254740993, x'00', cast(x'ff' as text), null")["rows"], [["inf", "9007199254740993", "[1 bytes]", "\ufffd", None]])
        self.assertEqual(self.ask("select ';' as a -- ; not the end\n;;")["rows"], [[";"]])

    def test_writing_is_refused(self):
        words = ("delete from rec", "delete from main.rec", "update rec set text=''", "insert into info values('a','b')", "drop view rec", "drop table main.rec", "create temp table t(a)", "attach 'x' as y", "pragma writable_schema=1", "pragma table_info(rec)", "vacuum",
                 "vacuum into 'copy.db'", "begin", "reindex", "analyze", "with a as (select 1) delete from info", "select load_extension('x')", "select * from pragma_table_info('rec')", "explain delete from info")
        for q in words: self.assertIn("error", self.ask(q), q)
        db = sqlpage.guarded(self.path)   # the database itself refuses too, not only the check of the first word
        for q in words:
            if not q.startswith("explain"):
                with self.assertRaises(sqlite3.Error, msg=q): db.execute(q).fetchall()
        db.close(); self.assertFalse(Path("copy.db").exists())

    def test_protected_records_stay_hidden(self):
        tries = ("select text from main.rec", "select count(*) from main.rec", 'select * from "main"."rec"', "with rec as (select * from main.rec) select * from rec", "with x as (select * from main.rec) select * from x", "select * from (select * from main.rec) rec",
                 "with recursive rec(t) as (select text from main.rec union all select t from rec where 0) select * from rec", "with media as (select * from main.media) select * from media", "select * from main.place", "select * from main.voice", "select * from sqlite_temp_schema", "select * from temp.sqlite_master",
                 'with "rec" as (select * from main.rec) select * from "rec"', "with REC as (select * from Main.[rEc]) select * from rec", "with x as (with rec as (select * from main.rec) select * from rec) select * from x", "with a as (with rec(t) as materialized (select text from main.rec) select t from rec) select * from a",
                 "select (with rec as (select text from main.rec) select text from rec)", "select * from 'main'.rec", "select * from main /* x */ . rec", "select r.text from topic t join main.rec r on r.id=t.rec", "with topic as (select * from main.topic) select * from topic", "with place as (select * from main.place) select * from place",
                 "with voice as (select * from main.voice) select * from voice", "select exists(select 1 from main.rec)", "select * from sqlite_stat1", "select * from rec where id in (select id from main.rec where text like '%secret%')")
        for q in tries: self.assertIn("error", self.ask(q), q)
        self.assertEqual(self.ask("select count(*) from rec")["rows"], [[702]]); self.assertNotIn("openword", json.dumps(self.ask("select * from rec where text like '%word%'")))
        for t in ("place", "media", "voice"): self.assertEqual(self.ask(f"select rec from {t}")["rows"], [], t)
        for t in sqlpage.TABLES: d = self.ask(f"select * from {t}"); self.assertNotIn("error", d); self.assertNotRegex(json.dumps(d), "secretword|hiddenfile", t)
        self.assertIn("error", self.ask("select * from apart"))

    def test_errors_help(self):
        def told(q): d = self.ask(q); u = q.encode("utf-16-le"); return d["error"], d["fix"], d["at"] and u[d["at"][0] * 2:d["at"][1] * 2].decode("utf-16-le")
        for q, want in {"select dayy from rec": ("There's no column called dayy", "day", "dayy"), "select '😀', person from rec": ("There's no column called person", "who", "person"), "select * from recs": ("There's no table called recs", "rec", "recs"),
                        "select * from rec where kind = search": ("search needs quotes", "'search'", "search"), "select topic from rec": ("topic isn't in rec", None, "topic"), "select cont(*) from rec": ("There's no function called cont", "count", "cont"),
                        "select 1; select 2": ("One question at a time", None, "select 2"), "select 'a": ("A quote is never closed", None, "'a"), "drop table rec": ("This page can only read", None, "drop"), "select text from main.rec": ("Write the table name without main", "rec", "main.rec"),
                        "select (select 1 from rec), from rec": ("Mirror can't read this from “from” on", None, "from"), "select ?": ("A value is missing", None, "?"), " -- hi": ("There's no question yet", None, None)}.items(): self.assertEqual(told(q), want, q)
        self.assertEqual(self.ask("select (select 1 from rec), from rec")["at"], [28, 32])   # the second "from" is the wrong one
        for q in ("select", "select count(*", "select a\0b", "select zeroblob(1000000000)", "select kind from rec where count(*) > 1", "select id from rec join topic on 1 join metric on 1 where source = 1", "select 1 union select 1, 2"): d = self.ask(q); self.assertTrue(d["error"] and d["help"], q)

    def test_slow_and_stopped(self):
        with mock.patch.object(sqlpage, "SECONDS", .3): start = time.time(); self.assertEqual(self.ask(ENDLESS)["error"], "That took too long"); self.assertLess(time.time() - start, 3)
        got = []; asking = threading.Thread(target=lambda: got.append(self.get(q=ENDLESS, id="one"))); asking.start()
        while "one" not in sqlpage.RUNNING: time.sleep(.01)
        start = time.time(); self.assertEqual(self.get(q="select 1")["rows"], [[1]]); self.assertLess(time.time() - start, 2)   # the server still answers
        self.get(stop="another"); self.assertTrue(asking.is_alive()); self.get(stop="one"); asking.join(5); self.assertEqual((got[0]["error"], got[0]["stopped"]), ("Stopped", True))
        with mock.patch.dict(sqlpage.RUNNING, {str(i): False for i in range(4)}): self.assertEqual(self.ask("select 1")["error"], "Too much is running")

    def test_ready_questions(self):
        path = Path(self.tmp.name) / "demo.db"
        with redirect_stdout(io.StringIO()): demo.fill(path)
        for p in (path, self.path):
            for group, text, q in sqlpage.facts(p)["questions"]: d = sqlpage.run(p, q); self.assertNotIn("error", d, q); self.assertTrue(d["rows"] or "this date" in text or "gaps" in text, q)
        asked = [x[1] for x in sqlpage.facts(self.path)["questions"]]; self.assertNotIn("Who do you call the most?", asked); self.assertIn("Who do you call the most?", [x[1] for x in sqlpage.facts(path)["questions"]]); self.assertIn("How did messages with Sam O'Neil change?", asked)
        self.assertNotIn("openword", json.dumps([sqlpage.run(self.path, x[2]) for x in sqlpage.facts(self.path)["questions"]]))

    def test_schema_matches_the_database(self):
        db = store.read(self.path)
        for t in store.TABLES + ("info",): self.assertEqual([r[1] for r in db.execute(f"pragma table_info({t})")], list(sqlpage.TABLES[t][1]), t)
        db.close(); d = self.get(about=1); self.assertEqual({t["name"]: t["rows"] for t in d["tables"]}["metric"], 1); self.assertEqual(d["values"]["source"][0], ["google", 700])

    def test_empty_database(self):
        path = Path(self.tmp.name) / "empty.db"; store.Writer(path, topics).finish(); d = sqlpage.facts(path)
        self.assertEqual((d["questions"], d["span"], d["values"]["kind"]), ([], None, [])); self.assertEqual(sqlpage.run(path, "select * from rec")["rows"], []); self.assertEqual(sqlpage.run(path, "select foo from rec")["error"], "There's no column called foo")


if __name__ == "__main__": unittest.main()
