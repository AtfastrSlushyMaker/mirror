import io, json, tempfile, unittest, zipfile
from datetime import datetime
from contextlib import redirect_stdout
from pathlib import Path
import cli, store

G = "Takeout/My Activity/"


class Import(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); root = Path(cls.tmp.name)
        def s(title, time, **k): return {"title": title, "time": time, **k}
        (root / "g").mkdir()
        with zipfile.ZipFile(root / "g/takeout-1-001.zip", "w") as z:
            z.writestr(G + "Search/MyActivity.json", json.dumps([
                s("Searched for real madrid", "2022-01-01T23:30:00Z"), s("Searched for porn", "2020-01-01T10:00:00Z", titleUrl="https://x/?q=porn"),
                s("Searched for porn", "2023-01-01T10:00:00.5Z"), s("Searched for abc -site:youtube.com", "2021-01-01T10:00:00Z")]))
            z.writestr(G + "YouTube/MyActivity.json", json.dumps([s("Watched A", "2023-01-01T10:00:00Z", subtitles=[{"name": "Vsauce"}]), s("Watched B", "2023-01-01T10:00:00Z", details=[{"name": "From Google Ads"}])]))
            z.writestr("Takeout/YouTube and YouTube Music/comments/comments.csv", 'Channel ID,Comment Create Timestamp,Comment Text\nx,2018-01-01T10:00:00+00:00,"{""text"":""nice""}"\n')
            z.writestr("Takeout/Fit/Daily activity metrics/Daily activity metrics.csv", "Date,Step count\n2020-02-01,1200\n")
            z.writestr("Takeout/Access Log Activity/Activities - x.csv", "Activity Timestamp,IP Address,User Agent String,Product Name\n2026-12-22 05:51:15 UTC,10.9.8.7,App : G. Os : IOS_OS. Os Version : 27,Gmail\n")
            z.writestr("Takeout/Google Play Games Services/Games/Chess/Activity.html", "<TR><TD>Time First Played</TD><TD>2018-01-09T12:00:00Z</TD></TR><TR><TD>Time Last Played</TD><TD>2018-02-23T12:00:00Z</TD></TR><TR><TD>Total number of achievements unlocked</TD><TD>10</TD></TR>")
            z.writestr("Takeout/Google Account/a.json", "not json")
        (root / "m").mkdir(); (root / "m/export_report.json").write_text("{}")
        def chat(name, people, *msgs): (root / f"m/{name}.json").write_text(json.dumps({"participants": people, "threadName": name, "messages": [{"senderName": a, "text": t, "type": "text", "timestamp": 1.7e12} for a, t in msgs]}))
        chat("Sam_1", ["Me", "Sam"], ("Me", "yo"), ("Sam", "password: hunter2")); chat("Me_2", ["Me"], ("Me", "abandon ability able about above absent absorb abstract absurd abuse access accident"))
        cls.path = root / "m.db"
        with redirect_stdout(io.StringIO()): cli.build(root, cls.path)
        cls.db = store.read(cls.path)

    @classmethod
    def tearDownClass(cls): cls.db.close(); cls.tmp.cleanup()

    def q(self, sql, *a): return [tuple(r) for r in self.db.execute(sql, a)]

    def test_times_follow_this_computer(self):
        t = datetime.fromisoformat("2022-01-01T23:30:00+00:00").astimezone(); self.assertEqual(self.q("select day, hour from rec where text='real madrid'"), [(str(t.date()), t.hour)])
    def test_topics(self): self.assertEqual(self.q("select distinct topic from topic join rec on rec.id=rec where text='real madrid'"), [])   # a team is not in the shared list, see test_sorting.py
    def test_adult(self): self.assertEqual((self.q("select count(*) from rec where text='porn'"), self.q("select count(*) from apart")), ([(0,)], [(6,)]))
    def test_ads_and_robots_kept_apart(self): self.assertEqual(self.q("select kind, count(*) from rec where kind in ('watch','video_ad','auto_search') group by 1 order by 1"), [("auto_search", 1), ("video_ad", 1), ("watch", 1)])
    def test_comments_steps_devices(self):
        self.assertEqual(self.q("select text from rec where kind='comment'"), [("nice",)]); self.assertEqual(self.q("select value from metric where name='steps'"), [(1200.0,)])
        self.assertEqual(self.q("select who, text from rec where kind='device_access'"), [("Ios", "Gmail")])
    def test_phone_games(self): self.assertEqual(json.loads(self.q("select value from info where key='google_games'")[0][0]), [["Chess", "2018-01-09", "2018-02-23", 10]])
    def test_secrets_never_reach_the_file(self):
        raw = self.path.read_bytes()
        for s in (b"hunter2", b"abandon ability", b"10.9.8.7"): self.assertNotIn(s, raw)
        self.assertEqual(self.q("select count(*) from rec where who='Notes to self'"), [(1,)])
    def test_ordinary_text_is_not_masked(self): self.assertEqual(store.mask("i forgot my password again bro"), "i forgot my password again bro")
    def test_reading_cannot_write(self):
        with self.assertRaises(Exception): self.db.execute("delete from rec")
    def test_failed_import_keeps_the_old_one(self):
        with tempfile.TemporaryDirectory() as d, self.assertRaises(SystemExit), redirect_stdout(io.StringIO()): cli.build(d, self.path)
        self.assertFalse(Path(str(self.path) + ".new").exists()); self.assertEqual(self.q("select count(*)>5 from rec"), [(1,)])


if __name__ == "__main__": unittest.main()
