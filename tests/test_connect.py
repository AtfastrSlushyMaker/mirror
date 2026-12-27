"""The Connect page: finding exports, saying what is wrong with one, and importing without losing anything."""
import http.client, io, json, os, sqlite3, tempfile, threading, time, unittest, zipfile
from contextlib import redirect_stdout
from urllib.parse import quote
from pathlib import Path
from unittest import mock
import cli, config, importer, server, sources
from sources import Box, google, instagram, later
from store import Writer
from topics import topics


def pack(path, files):
    path.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(path, "w") as z:
        for n, x in files.items(): z.writestr(n, x if isinstance(x, str) else json.dumps(x))
    return path


def chats(root, n=3, name="conversations-000.zip"): return pack(root / name, {"conversations.json": [{"uuid": str(i), "name": "Chat", "chat_messages": [{"sender": "human", "created_at": "2025-05-05T10:00:00Z", "text": f"hello {i}"}]} for i in range(n)]})
def searches(root, n=4, name="takeout-20260102T101010Z-1-001.zip", product="Search", words="pasta"): return pack(root / name, {f"Takeout/My Activity/{product}/MyActivity.json": [{"title": f"Searched for {words} {i}", "time": f"2025-01-0{i + 1}T10:00:00Z"} for i in range(n)]})
def twitter(root, day="2026-01-01", text="window.YTD.tweets.part0 = [", name="tweets"): return pack(root / f"twitter-{day}-a.zip", {f"data/{name}.js": text})


class Base(unittest.TestCase):
    def setUp(self): self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.root = Path(self.tmp.name).resolve() / "exports"; self.root.mkdir(); self.db = self.root / "mirror.db"
    def tearDown(self): self.tmp.cleanup()
    def build(self, *a, **k):
        with redirect_stdout(io.StringIO()): cli.build(self.root, self.db, *a, **k)
    def have(self):
        db = sqlite3.connect(self.db); out = dict(db.execute("select source, count(*) from rec group by 1")); db.close(); return out
    def status(self): return importer.Importer(self.db).status()
    def state(self): return {s["name"]: s["state"] for s in self.status()["services"]}


class Look(Base):
    def test_what_each_file_is(self):
        say = lambda name, files: (later.look(pack(self.root / name, files)) or ())[:2]
        self.assertEqual(say("facebook-me-2026-01-01-A.zip", {"your_facebook_activity/posts/a.html": "x"}), ("facebook", "format")); self.assertEqual(say("instagram-me-2026-01-01-A.zip", {"your_instagram_activity/likes/a.html": "x"}), ("instagram", "format"))
        self.assertEqual(say("TikTok_Data_1.zip", {"Activity/Watch History.txt": "x"}), ("tiktok", "format")); self.assertEqual(say("takeout-1-001.zip", {"Takeout/My Activity/Search/MyActivity.html": "x"}), ("google", "format"))
        self.assertEqual(say("holiday.zip", {"a.jpg": "x"}), ("", "unknown"))
        half = self.root / "twitter-1.zip"; half.write_bytes(b"PK half"); self.assertEqual(later.look(half)[:2], ("x", "wait")); os.utime(half, (1, 1700000000)); self.assertEqual(later.look(half)[:2], ("x", "broken"))
        part = self.root / "takeout-1-002.zip.crdownload"; part.write_bytes(b"x"); self.assertEqual(later.look(part)[:2], ("google", "wait")); note = self.root / "notes.txt"; note.write_text("x"); self.assertIsNone(later.look(note))

    def test_a_missing_takeout_part_is_noticed(self):
        searches(self.root); searches(self.root, name="takeout-20260102T101010Z-1-003.zip"); self.assertIn("1-002.zip is missing", google.check(google.find(self.root)[-1]))

    def test_every_guide_is_complete(self):
        guides = {**{m.LABEL: m.HOW for m in sources.discover()}, **later.LATER}; self.assertLessEqual({"discord", "spotify", "google", "facebook"}, set(guides))
        for s, h in guides.items(): self.assertTrue(h["link"].startswith("https://") and len(h["steps"]) > 1 and h["wait"], s)

    def test_hidden_folders_are_skipped(self):
        chats(self.root / ".trash"); chats(self.root / "a" / "b"); self.assertEqual([p.parent.name for p in sources.walk(self.root)], ["b"])

    def test_instagram_reads_the_same_closed_or_unzipped(self):
        box = "your_instagram_activity/messages/inbox/sam_1/message_1.json"; chat = {"title": "Sam", "participants": [{"name": "Sam"}, {"name": "Me"}], "messages": [{"sender_name": "Sam", "timestamp_ms": 1700000000000, "content": "hi"}]}
        z = pack(self.root / "instagram-me-2026-01-01-A.zip", {box: chat}); self.assertEqual([e.parts for e in instagram.find(self.root)], [[z]]); out = []
        with zipfile.ZipFile(z) as f: f.extractall(self.root / "open")
        for n, p in enumerate((self.root, self.root / "open")):
            w = Writer(self.root / f"{n}.db", topics); instagram.load(instagram.find(p)[-1], w); w.finish(); db = sqlite3.connect(self.root / f"{n}.db"); out.append(db.execute("select * from rec").fetchall()); db.close()
        self.assertEqual(out[0], out[1]); self.assertEqual(len(out[0]), 1)


    def test_every_service_is_known_whatever_happened_to_its_files(self):
        """Renamed, in a folder of its own, wrapped in a folder, or unzipped: found all the same, and only by its own service."""
        post, chat = "window.YTD.tweets.part0 = []", [{"mapping": {}}]
        inside = {"google": {"Takeout/My Activity/Search/MyActivity.json": []}, "facebook": {"your_facebook_activity/messages/inbox/a_1/message_1.json": {}}, "instagram": {"your_instagram_activity/likes/liked_posts.json": []}, "messenger": {"export_report.json": {}, "Sam_1.json": {}},
                  "tiktok": {"user_data_tiktok.json": {}}, "x": {"data/tweets.js": post, "data/account.js": post}, "spotify": {"Spotify Extended Streaming History/Streaming_History_Audio_2024_1.json": [], "Spotify Extended Streaming History/ReadMeFirst.pdf": "x"}, "health": {"apple_health_export/export.xml": "<HealthData/>", "apple_health_export/export_cda.xml": "<x/>"}, "chatgpt": {"conversations.json": chat, "chat.html": "x"}, "claude": {"conversations.json": [], "users.json": []}, "discord": {"Messages/index.json": {}, "Account/user.json": {}}}
        self.assertEqual(set(inside), {m.LABEL for m in sources.discover()})
        def seen(at): return {m.LABEL for m in sources.discover() if m.find(at)}
        for s, files in inside.items():
            pack(self.root / s / "a" / "renamed.zip", files); pack(self.root / s / "b" / "x.zip", {f"my copy/{n}": x for n, x in files.items()})
            with zipfile.ZipFile(self.root / s / "a" / "renamed.zip") as z: z.extractall(self.root / s / "c" / "some folder"); z.extractall(self.root / s / "d")
            for at in "abcd": self.assertEqual(seen(self.root / s / at), {s}, at)
        flat = self.root / "flat"
        for s, files in inside.items(): pack(flat / f"{s}.zip", files)
        self.assertEqual(seen(flat), set(inside))

    def test_parts_of_one_export_are_put_together(self):
        """Eight zips, one with the words. Spread over folders, mixed with unzipped ones and doubled, it is still one export with every photo."""
        M = "your_facebook_activity/messages/inbox/sam_1/"; name = "facebook-me-2026-01-01-{}.zip"
        words = {M + "message_1.json": {"title": "Sam", "participants": [{"name": "Sam"}, {"name": "Me"}], "messages": [{"sender_name": "Sam", "timestamp_ms": 1700000000000 + i, "photos": [{"uri": f"{M}photos/{i}.jpg"}]} for i in range(4)]}}
        pack(self.root / name.format("AAA"), {M + "photos/0.jpg": "0"}); pack(self.root / "more" / name.format("BBB"), words); pack(self.root / name.format("CCC (1)"), {M + "photos/1.jpg": "1"}); pack(self.root / name.format("CCC"), {M + "photos/1.jpg": "1"})
        p = pack(self.root / "out" / name.format("DDD"), {M + "photos/2.jpg": "2"})
        with zipfile.ZipFile(p) as z: z.extractall(self.root / p.stem)
        p.unlink(); found = sources.facebook.find(self.root); self.assertEqual([len(e.parts) for e in found], [4]); self.build()
        db = sqlite3.connect(self.db); self.assertEqual((db.execute("select count(*) from rec").fetchone()[0], db.execute("select count(*) from media").fetchone()[0]), (4, 3)); db.close()
        s = next(s for s in self.status()["services"] if s["name"] == "messenger"); f = next(s for s in self.status()["services"] if s["name"] == "facebook"); self.assertEqual((s["records"], f["missed"], f["export"]["parts"]), (4, 1, 4))

    def test_photos_without_the_words_say_so(self):
        p = pack(self.root / "facebook-me-2026-01-01-A.zip", {"your_facebook_activity/messages/inbox/a/photos/1.jpg": "x"}); self.assertFalse(sources.facebook.find(self.root)); self.assertEqual(later.look(p)[:2], ("facebook", "partly")); self.assertIn("The part with the chats", later.look(p)[2])
        p = pack(self.root / "takeout-1-001.zip", {"Takeout/Mon activité/Recherche/MonActivité.json": "[]"}); self.assertIn("English", later.look(p)[2])

    def test_long_x_lists_go_on_in_a_second_file(self):
        post = lambda i: "x = " + json.dumps([{"tweet": {"id_str": str(i), "created_at": "Fri Jan 02 10:00:00 +0000 2026", "full_text": f"post {i}", "entities": {}}}]); pack(self.root / "a.zip", {"data/tweets.js": post(1), "data/tweets-part1.js": post(2), "data/tweets-other.js": post(3)}); self.build(); self.assertEqual(self.have(), {"x": 2})


class Import(Base):
    def test_a_broken_export_does_not_stop_the_others(self):
        chats(self.root); twitter(self.root); self.build(); self.assertEqual(self.have(), {"claude": 3}); s = {x["name"]: x for x in self.status()["services"]}; self.assertEqual(s["claude"]["state"], "in"); self.assertIn("isn't the way Mirror knows it", s["x"]["failed"])

    def test_nothing_of_a_broken_export_stays(self):
        def half(p, w): w.add("claude", "ai_prompt", 1700000000, "", "left over"); w.note("claude_x", "1"); raise KeyError("x")
        searches(self.root); chats(self.root)
        with mock.patch("sources.claude.load", half): self.build()
        db = sqlite3.connect(self.db); self.assertEqual(db.execute("select count(*) from rec where source='claude'").fetchone(), (0,)); self.assertIsNone(db.execute("select 1 from info where key='claude_x'").fetchone()); db.close(); self.assertEqual(self.have(), {"google": 4})

    def test_an_older_copy_is_used_when_the_newest_is_broken(self):
        chats(self.root / "old"); new = chats(self.root / "new"); os.utime(new, (4e9, 4e9)); os.utime(new.parent, (4e9, 4e9)); os.utime(self.root / "old", (1, 1)); real = sources.claude.load
        def load(p, w):
            if p.path.parent.name == "new": raise zipfile.BadZipFile
            real(p, w)
        with mock.patch("sources.claude.load", load): self.build()
        self.assertEqual(self.have(), {"claude": 3}); self.assertEqual(cli.before(self.db)[1]["readers"]["claude"]["name"], "conversations-000.zip")

    def test_nothing_you_have_is_dropped_without_asking(self):
        chats(self.root); g = searches(self.root); self.build(); was = self.db.read_bytes(); g.unlink(); self.assertEqual(self.state()["google"], "gone")
        with self.assertRaises(SystemExit) as e: self.build()
        self.assertIn("Google has 4 records", str(e.exception)); self.assertEqual(self.db.read_bytes(), was); self.assertFalse(Path(f"{self.db}.new").exists())
        self.build(without=("google",)); self.assertEqual(self.have(), {"claude": 3})

    def test_new_since_the_last_import_and_how_many_more(self):
        c = chats(self.root); self.assertFalse(self.db.exists()); self.build(); self.assertEqual(self.state()["claude"], "in"); chats(self.root, 9); self.assertEqual(self.state()["claude"], "new"); self.build()
        s = next(x for x in self.status()["services"] if x["name"] == "claude"); self.assertEqual((s["state"], s["records"], s["changed"], s["first"]), ("in", 9, 6, "2025-05-05"))

    def test_two_takeouts_together_keep_the_newer_file_and_the_older_rest(self):
        searches(self.root, 2, "takeout-20250101T101010Z-1-001.zip", words="old"); searches(self.root, 2, "takeout-20250101T101010Z-1-002.zip", "Maps", "map"); searches(self.root, 4); self.build()
        db = sqlite3.connect(self.db); said = [r[0] for r in db.execute("select text from rec")]; db.close(); self.assertFalse(any("old" in s for s in said)); self.assertEqual((sum("pasta" in s for s in said), sum("map" in s for s in said)), (4, 2))

    def test_the_same_chats_twice_count_once(self): chats(self.root); chats(self.root, name="conversations-001.zip"); self.build(); self.assertEqual(self.have(), {"claude": 3})

    def test_progress_is_told(self):
        chats(self.root); said = []; self.build(tell=lambda what, **more: said.append((what, more))); self.assertEqual([w for w, _ in said if w != "part"], ["plan", "reading", "read", "finishing", "done"]); json.dumps(said)


class Page(Base):
    def setUp(self):
        super().setUp(); Writer(self.db, topics).finish(); self.srv = server.make(self.db, 0); self.port = self.srv.server_address[1]; threading.Thread(target=self.srv.serve_forever, daemon=True).start()
    def tearDown(self): self.srv.shutdown(); self.srv.server_close(); super().tearDown()
    def ask(self, path="/api/services", body=None, origin=True, raw=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=20); post = body is not None or raw is not None
        c.request("POST" if post else "GET", path, raw if raw is not None else json.dumps(body) if post else None, {"Origin": f"http://127.0.0.1:{self.port}"} if origin else {}); r = c.getresponse(); b = r.read(); c.close(); return r.status, json.loads(b) if b[:1] == b"{" else b
    def wait(self):
        for _ in range(200):
            d = self.ask()[1]
            if d["state"] != "running": return d
            time.sleep(.05)

    def test_import_from_the_page(self):
        chats(self.root); self.assertEqual(self.ask(body={})[0], 200); d = self.wait(); self.assertEqual((d["state"], d["empty"], d["run"]["result"]["changes"]), ("done", False, {"claude": [3, 3]})); self.assertEqual(d["run"]["services"]["claude"]["state"], "read")

    def test_only_this_page_may_press_the_buttons(self):
        for p in ("/api/services", "/api/folder", "/api/open", "/api/stop", "/api/demo", "/api/check", "/api/add?service=claude&name=a.zip"): self.assertEqual(self.ask(p, {}, origin=False)[0], 403, p)
        self.assertEqual(self.ask("/api/folder", raw="[1]")[0], 400); self.assertEqual(self.ask("/api/folder", raw="x" * 70000)[0], 400); self.assertEqual(self.ask("/api/other", {})[0], 404)

    def pick(self, service, *files):
        """What the window of a service does: every file goes in, then Mirror says what each one is."""
        got = [self.ask(f"/api/add?service={service}&name={quote(p.name)}&made=1700000000000", raw=p.read_bytes()) for p in files]; return self.ask("/api/check", {"service": service, "files": [d["name"] for c, d in got if c == 200]})[1]

    def test_picking_the_files_of_a_service(self):
        z = chats(self.root.parent / "away"); more = pack(self.root.parent / "away" / "projects-000.zip", {"projects/a.json": {}}); said = self.pick("claude", z, more)
        self.assertEqual({k: v[1] for k, v in said.items()}, {"conversations-000.zip": "ok", "projects-000.zip": "unknown"}); self.assertEqual([p.name for p in (self.root / "claude").iterdir()], ["conversations-000.zip"]); self.assertTrue(z.exists() and more.exists())
        self.ask(body={}); self.assertEqual(self.wait()["run"]["result"]["changes"], {"claude": [3, 3]}); self.pick("claude", z); self.assertEqual(len(list((self.root / "claude").iterdir())), 1); self.assertEqual(self.state()["claude"], "in")

    def test_a_file_picked_in_the_wrong_window_goes_to_the_right_service(self):
        said = self.pick("facebook", searches(self.root.parent / "away")); self.assertEqual([v[:2] for v in said.values()], [["google", "ok"]]); self.assertEqual(self.state()["google"], "new")

    def test_parts_with_only_photos_wait_for_the_rest(self):
        away = self.root.parent / "away"; M = "your_facebook_activity/messages/inbox/sam_1/"; a = pack(away / "facebook-me-2026-01-01-A.zip", {M + "photos/1.jpg": "x"}); b = pack(away / "facebook-me-2026-01-01-B.zip", {M + "message_1.json": {"title": "Sam", "participants": [{"name": "Sam"}, {"name": "Me"}], "messages": [{"sender_name": "Sam", "timestamp_ms": 1700000000000, "photos": [{"uri": M + "photos/1.jpg"}]}]}})
        self.assertIn("The part with the chats", self.pick("facebook", a)[a.name][2]); self.assertEqual({v[1] for v in self.pick("facebook", b).values()}, {"ok"}); f = next(s for s in self.ask()[1]["services"] if s["name"] == "facebook"); self.assertEqual((f["state"], f["export"]["parts"]), ("new", 2))

    def test_a_picked_file_never_lands_anywhere_else(self):
        z = chats(self.root.parent / "away").read_bytes(); send = lambda s, name: self.ask(f"/api/add?service={s}&name={name}", raw=z)[0]
        self.assertEqual([send("claude", "..%2F..%2Fup.zip"), send("..%2Fx", "a.zip"), send("claude", "a.exe")], [200, 409, 409]); self.assertEqual([p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file() and p != self.db], ["claude/up.zip"])

    def test_choosing_a_folder_is_checked_and_not_saved_for_a_test_database(self):
        good = self.root.parent / "other"; good.mkdir(); chats(good)
        with mock.patch("importer.remember") as kept:
            for bad in ("", "exports", str(self.root / "nowhere"), "\\\\server\\share", str(Path.home()), self.root.anchor): code, d = self.ask("/api/folder", {"folder": bad}); self.assertEqual(code, 409, bad); self.assertTrue(d["error"])
            code, d = self.ask("/api/folder", {"folder": f'"{good}"'}); self.assertEqual((code, d["folder"]), (200, str(good))); self.assertFalse(kept.called)
        self.assertTrue(next(s for s in d["services"] if s["name"] == "claude")["found"])

    def test_made_up_data_never_replaces_real_data(self):
        chats(self.root); self.ask(body={}); self.wait(); self.ask("/api/demo", {}); d = self.wait(); self.assertEqual((d["demo"], [s["records"] for s in d["services"] if s["records"]]), (False, [3]))

    def test_open_shows_only_the_chosen_folder(self):
        with mock.patch("importer.sys.platform", "linux"), mock.patch("importer.subprocess.Popen") as run: self.assertEqual(self.ask("/api/open", {"folder": "C:\\Windows"})[0], 200); self.assertEqual(run.call_args[0][0], ["xdg-open", str(self.root)])


class Settings(unittest.TestCase):
    def test_a_choice_keeps_the_other_settings(self):
        with tempfile.TemporaryDirectory() as tmp, mock.patch("config.LOCAL", Path(tmp)):
            (Path(tmp) / "settings.json").write_text('{"a": 1}'); config.remember(data="D:/x", db="D:/y/mirror.db"); self.assertEqual(json.loads((Path(tmp) / "settings.json").read_text("utf-8")), {"a": 1, "data": "D:/x", "db": "D:/y/mirror.db"})


if __name__ == "__main__": unittest.main()
