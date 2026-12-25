import io, json, re, tempfile, unittest, zipfile
from contextlib import redirect_stdout
from datetime import datetime
from pathlib import Path
from unittest import mock
import cli, store
from analysis import PAGES
from analysis.services import strokes
from sources import Box, instagram
from topics import topics

LINK = "https://www.tiktokv.com/share/video/{}/"
VIDEO = LINK.format(1700000000 << 32)


def js(name, rows): return f"data/{name}.js", f"window.YTD.{name}.part0 = " + json.dumps(rows)


class Services(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); root = Path(cls.tmp.name); say = lambda day, who, text: {"Date": f"2026-01-0{day} 10:00:00", "From": who, "Content": text}
        with zipfile.ZipFile(root / "TikTok_Data_1.zip", "w") as z:
            z.writestr("user_data_tiktok.json", json.dumps({
                "Your Activity": {"Watch History": {"VideoList": [{"Date": f"2026-01-01 10:00:0{i}", "Link": VIDEO} for i in (0, 1, 9)]}, "Searches": {"SearchList": [{"Date": "2026-01-01 10:00:00", "SearchTerm": "real madrid "}]}, "Reposts": {"RepostList": None},
                    "Login History": {"LoginHistoryList": [{"Date": "2026-01-01 10:00:00", "IP": "10.9.8.7", "DeviceSystem": "iOS 26.2"}]}},
                "Likes and Favorites": {"Like List": {"ItemFavoriteList": [{"date": "2026-01-01 10:00:00", "link": VIDEO}]}},
                "Profile And Settings": {"Profile Info": {"ProfileMap": {"userName": "me", "emailAddress": "hidden@example.test"}}},
                "Direct Message": {"Direct Messages": {"ChatHistory": {"Chat History with sam:": [say(3, "sam", "yo"), say(2, "me", VIDEO), say(2, "sam", "Camera_Image/https://a"), say(1, "me", "hey"), say(1, "sam", "hi")]}}, "Group Chat": {"GroupChat": {"Group Chat with 1": [say(1, "kim", "hi")]}}},
                "TikTok Live": {"Watch Live History": {"WatchLiveMap": {"1": {"WatchTime": "2026-01-01 10:00:00", "Comments": [{"CommentContent": "", "RawTime": 1}, {"CommentContent": "nice", "RawTime": 1767261600}]}}}}}))
        ask = lambda chat, text: {"grokChatItem": {"chatId": chat, "createdAt": "2026-01-01T10:00:00.000Z", "sender": {"name": "User"}, "message": text}}
        dm = lambda a, b, text: {"dmConversation": {"conversationId": f"{a}-{b}", "messages": [{"messageCreate": {"senderId": a, "createdAt": "2020-01-01T10:00:00.000Z", "text": text}}]}}
        with zipfile.ZipFile(root / "twitter-1.zip", "w") as z:
            for x in (js("account", [{"account": {"accountId": "1", "createdAt": "2018-01-09T12:00:00.000Z", "email": "hidden@example.test"}}]), js("like", [{"like": {"tweetId": "1797687074424070153", "fullText": "football"}}]),
                      js("grok-chat-item", [ask("a", "write code"), ask("b", "put them in bikinis"), ask("b", "do it again")]), js("direct-messages", [dm("1", "2", "thanks"), dm("3", "1", "you won a prize")])): z.writestr(*x)
        said = lambda i, role, parts, ts=1700000000, **meta: {"message": {"id": i, "author": {"role": role}, "create_time": ts, "content": {"content_type": "text", "parts": parts}, "metadata": meta}}
        chat = lambda title, *ms: {"title": title, "mapping": {str(k): m for k, m in enumerate(({"message": None}, *ms))}}
        with zipfile.ZipFile(root / "abc.zip", "w") as z:
            z.writestr("conversations-000.json", json.dumps([chat("Lab", said("1", "user", ["admin_password = hunter22\nmysql://root:hunter33@db"]), said("2", "assistant", ["Sure"], model_slug="gpt-5-6-thinking")),
                chat("Branch", said("1", "user", ["again"]), said("3", "user", [{"content_type": "image_asset_pointer"}, "what is this"]), said("4", "user", [{"content_type": "audio_transcription", "text": "hello"}]), said("5", "assistant", ["Hi"], model_slug="text-davinci-002-render-sha"))]))
            z.writestr("group_chats.json", json.dumps({"chats": [{"messages": [{"role": "user", "text": "from someone"}]}]})); z.writestr("user.json", json.dumps({"email": "hidden@example.test"}))
        (root / "broken.zip").write_bytes(b"half a download")
        with redirect_stdout(io.StringIO()), mock.patch("sources.tiktok.local", return_value={}), mock.patch("store.local", return_value={}): cli.build(root, root / "m.db")
        cls.raw = (root / "m.db").read_bytes(); cls.db = store.read(root / "m.db")

    @classmethod
    def tearDownClass(cls): cls.db.close(); cls.tmp.cleanup()

    def q(self, sql): return [tuple(r) for r in self.db.execute(sql)]

    def test_tiktok_page(self):
        d = PAGES["tiktok"](self.db, {}); self.assertEqual((d["n"], d["different"], d["skipped"], d["liked"], d["oldest"][0]), (3, 1, .5, 1, "2023-11-14"))
        self.assertEqual([(p["who"], p["videos_sent"], p["streak"][0]) for p in d["people"]], [("sam", 1, 2), ("kim (group)", 0, 0)])

    def test_tiktok_messages_and_lives(self):
        self.assertEqual(self.q("select text from rec where source='tiktok' and who='sam' order by ts, id"), [("hi",), ("hey",), ("[photo]",), ("[video]",), ("yo",)])
        self.assertEqual(self.q("select text from rec where kind='live_chat'"), [("nice",)])

    def test_x_keeps_real_chats_and_drops_scams_and_photo_edits(self):
        d = PAGES["x"](self.db, {}); self.assertEqual(([t for *_, t in d["grok"]], d["left_out"], [c[1] for c in d["chats"]]), (["write code"], 1, [1])); self.assertEqual(self.q("select year from rec where kind='x_like'"), [(2024,)])

    def test_chatgpt(self):
        d = PAGES["chatgpt"](self.db, {}); self.assertEqual((d["n"], d["chats"], d["voice"], d["groups"], [m[:2] for m in d["models"]]), (3, 2, 1, 1, [["GPT-5", 1], ["GPT-3.5", 1]]))
        self.assertEqual(self.q("select text from rec where source='chatgpt' and who='Branch' order by id"), [("[picture]\nwhat is this",), ("hello",)])

    def test_private_fields_are_never_kept(self):
        for s in (b"10.9.8.7", b"hidden@example.test", b"bikinis", b"do it again", b"you won a prize", b"hunter22", b"hunter33", b"from someone"): self.assertNotIn(s, self.raw)


class Pages(unittest.TestCase):
    """The pages built only from the shared columns."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); f = Path(self.tmp.name) / "m.db"; w = store.Writer(f, lambda *a: []); t = 1767261600   # 1 Jan 2026, 10:00 UTC
        for at, kind, text in ((0, "dm_sent", "hi"), (120, "dm_received", "hey"), (180, "dm_sent", "ok"), (9 * 3600, "dm_received", "you there"), (9 * 3600 + 60, "dm_sent", "yes")): w.add("messenger", kind, t + at, "Sam", text)
        w.add("messenger", "reaction", t, "Sam", "\u2764\ufe0f"); w.add("messenger", "reaction", t, "Sam", "\u2764"); w.add("messenger", "dm_sent", t, "Notes to self", "milk")
        for who in ("a", "b"): w.add("instagram", "follow", t, who)
        w.add("instagram", "follower", t, "b"); w.add("instagram", "post_like", t, "a", "x"); w.add("instagram", "post_like", t + 86400, "a", "y")
        for day in range(3): w.add("google", "search", t + day * 86400, "", "speed test")
        w.add("google", "visit", t, "", "Page", "https://www.google.com/url?q=https://www.example.com/a&usg=1"); w.add("claude", "ai_prompt", t, "Chat", "hello"); w.measure("claude", "2026-01-01", "minutes with Claude", 90); w.finish()
        self.db = store.read(f)

    def tearDown(self): self.db.close(); self.tmp.cleanup()

    def test_messenger(self):
        d = PAGES["messenger"](self.db, {}); sam = d["people"][0]
        self.assertEqual((d["n"], d["sent"], d["notes"], sam["who"], sam["opened"], d["faces"]), (6, 4, 1, "Sam", [1, 1], [("\u2764", 2)]))

    def test_instagram(self):
        d = PAGES["instagram"](self.db, {}); self.assertEqual((d["following"], d["followers"], d["mutual"], d["streak"][0], d["creators"], d["talk"]["n"]), (2, 1, 1, 2, [("a", 2)], 0))

    def test_google_and_claude(self):
        d = PAGES["google"](self.db, {}); self.assertEqual((d["often"][0][:2], d["sites"]), (("speed test", 3), [("example.com", 1)]))
        c = PAGES["claude"](self.db, {}); self.assertEqual((c["n"], c["chats"], c["time"]["hours"]), (1, 1, 1.5))

    def test_every_page_survives_an_empty_database(self):
        f = Path(self.tmp.name) / "e.db"; w = store.Writer(f, lambda *a: []); w.add("other", "note", 1767261600); w.finish(); db = store.read(f)
        for p in ("google", "instagram", "messenger", "claude", "chatgpt", "tiktok", "x"): self.assertEqual(PAGES[p](db, {})["n"], 0, p)
        db.close()


class Across(unittest.TestCase):
    """Pages that read two services side by side."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); f = Path(self.tmp.name) / "m.db"; w = store.Writer(f, topics); t = 1704103200; year = 366 * 86400   # 1 Jan 2024, 10:00 UTC
        for d in range(20):
            w.add("google", "search", t + d * 86400, "", "docker compose tutorial"); w.add("chatgpt", "ai_prompt", t + year + d * 86400, "Chat", "docker compose tutorial please")
        for d in range(5): w.add("chatgpt", "ai_prompt", t + d * 86400 + 60, "Chat", "explain docker compose tutorial")
        post = "https://www.instagram.com/reel/{}/?x=1".format
        for i in range(60): w.add("instagram", "dm_received", t + i, "Sam", "look", post(f"code{i:04}"))
        for i in range(15): w.add("instagram", "post_like", t + 500 + i, "maker", "funny", post(f"code{i:04}"))
        w.add("instagram", "story_like", t, "sam_user"); w.alias["sam_user"] = "Sam"; w.note("instagram_groups", json.dumps({"us": ["sam_user", "Ann"]}))
        w.add("tiktok", "tiktok_watch", t, "", "", "https://www.tiktokv.com/share/video/7300000000000000001/"); w.add("tiktok", "dm_sent", t + 4, "Ann", "", "https://www.tiktokv.com/share/video/7300000000000000001/"); w.finish()
        self.db = store.read(f)

    def tearDown(self): self.db.close(); self.tmp.cleanup()

    def test_asking(self):
        d = PAGES["asking"](self.db, {}); coding = next(t for t in d["topics"] if "Linux" in t["topic"] or t["topic"] == "Coding")
        self.assertEqual((d["years"], coding["share"], d["twice"]["n"], d["twice"]["wait"]), ([2024, 2025], [.2, 1.0], 5, 60))

    def test_taste(self):
        d = PAGES["taste"](self.db, {}); self.assertEqual((d["chats"], d["after"], d["stories"], d["tiktok"]["wait"]), ([["Sam", 15, 60]], 15, [["Sam", 1, 60]], 4))
        self.assertEqual(json.loads(self.db.execute("select value from info where key='instagram_groups'").fetchone()[0]), {"us": ["Ann", "Sam"]})

    def test_lines_instagram_writes_are_not_messages(self):
        with tempfile.TemporaryDirectory() as tmp:
            box = Path(tmp) / "x/your_instagram_activity/messages/inbox/sam_1"; box.mkdir(parents=True); say = lambda who, text, **k: {"sender_name": who, "timestamp_ms": 1704103200000, "content": text, **k}
            (box / "message_1.json").write_text(json.dumps({"title": "Sam", "participants": [{"name": "Sam"}, {"name": "Me"}], "messages": [say("Me", "hi"), say("Me", "You sent an attachment.", share={"link": "https://www.instagram.com/reel/abcdefg/"}), say("Sam", "Sam sent an attachment."), say("Sam", "Liked a message"), say("Sam", "sam.x reacted \U0001F602 to a message ")]}))
            box2 = box.parent / "ann_2"; box2.mkdir(); (box2 / "message_1.json").write_text(json.dumps({"title": "Ann", "participants": [{"name": "Ann"}, {"name": "Me"}], "messages": [say("Me", "yo")]}))
            f = Path(tmp) / "m.db"; w = store.Writer(f, lambda *a: []); instagram.chats(Box(instagram.find(Path(tmp) / "x")[-1]), w, {"sam.x": "Sam Smith"}); w.finish(); db = store.read(f)
            self.assertEqual([tuple(r) for r in db.execute("select kind, text from rec where who='Sam' order by id")], [("dm_sent", "hi"), ("dm_sent", "https://www.instagram.com/reel/abcdefg/"), ("dm_received", "[attachment]"), ("reaction_got", "\u2764"), ("reaction_got", "\U0001F602")]); db.close()


class Found(unittest.TestCase):
    """Names, limits and titles come from the data. Two invented people must read differently."""
    def person(self, channel, thing, game):
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics); t, day = 1609495200, 86400   # 1 Jan 2021
        w.note("x_me", "Zorblat Quinn")
        for d in range(0, 900, 3):
            w.add("google", "search", t + d * day, "", f"weather {d}")
            if d < 300: w.add("google", "watch", t + d * day, channel, f"part {d}")
            if d % 2: w.add("google", "watch", t + d * day, "Steady", f"episode {d}")
            if d > 400 and d % 4 == 0: w.add("google", "search", t + d * day, "", thing); w.add("google", "search", t + d * day + 60, "", f"{game} game tips"); w.add("google", "search", t + d * day + 90, "", "zorblat")
        for d in (0, 1, 2, 500, 501, 502): w.add("google", "game", t + d * day, game, game)
        w.add("google", "song", t, "Copper Tide", "Seven Doors Down"); w.add("google", "watch", t + 2 * day, "Music", "Copper Tide - Seven Doors Down"); w.add("google", "watch", t + 3 * day, "Other", "seven doors down the longest street in the whole wide world today"); w.finish(); db = store.read(f); self.addCleanup(db.close); return db

    def test_two_people_get_their_own_findings(self):
        for channel, thing, game in (("Kiln Talk", "raku glaze", "Tidepool"), ("Bus Spotter", "routemaster", "Kerplunk")):
            db = self.person(channel, thing, game); names = [f[0] for f in PAGES["curious"](db, {})["firsts"]]
            self.assertIn(thing, names); self.assertNotIn("zorblat", names)   # never the owner's own name
            c = PAGES["channels"](db, {}); self.assertEqual([r["name"] for r in c["left"]], [channel]); self.assertTrue(any(channel in x[0] for x in c["told"]))
            g = PAGES["games"](db, {}); self.assertIn([f"You came back to {game} after 498 days", "You stopped on {2021-01-03} and opened it again on {2022-05-16}."], [list(x) for x in g["told"]]); self.assertTrue(any(game.lower() in r["name"] for r in g["looked"]))
            s = PAGES["songs"](db, {})["stuck"]; self.assertEqual([(x["song"], x["days"]) for x in s], [("Seven Doors Down", 1)])

    def test_opening_pictures(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp) / "o.db"; w = store.Writer(f, topics); t = 1704103200; day = 86400   # 1 Jan 2024
            for i in range(3): w.add("instagram", "post_like", t + i, "ann", "p")
            w.add("instagram", "post_like", t + 9, "bo", "p"); w.add("instagram", "post_like", t + 70 * day, "", "p")
            w.note("x_labels", json.dumps(["Football (sport)", "Opera"])); w.add("x", "x_like", t, "", "football tonight"); w.add("google", "search", t, "", "Football scores")
            for i in range(30): w.add("claude", "ai_prompt", t + i * day, "Chat", "ab " * (i + 1))
            w.add("claude", "ai_prompt", t + 40 * day, "Chat", "y" * 9000); w.add("messenger", "dm_sent", t, "Sam", "hi"); w.add("messenger", "dm_received", t + 400 * day, "Sam", "yo"); w.finish(); db = store.read(f)
            self.assertEqual([m[:4] for m in PAGES["instagram"](db, {})["lens"]], [["2024-01", 4, "ann", 3], ["2024-02", 0, "", 0], ["2024-03", 1, "", 0]])
            self.assertEqual(PAGES["x"](db, {})["guesses"], [["Football (sport)", 2], ["Opera", 0]]); d = PAGES["claude"](db, {})["written"]; self.assertEqual((d["unit"], len(d["rows"]), d["rows"][-1][1:4], len(d["rows"][-1][4])), ("message", 31, (4000, 1, 1), 160))
            many = strokes(db, "claude", 10); self.assertEqual((many["unit"], len(many["rows"]), sum(r[2] for r in many["rows"])), ("week", 6, 31)); self.assertEqual(PAGES["people"](db, {})["rows"][0]["by"], [[1, 0], [0, 1]]); db.close()

    def test_no_dates_of_one_person_in_the_code(self):
        root = Path(cli.__file__).parent; month = r"(January|February|March|April|May|June|July|August|September|October|November|December) 20\d\d"
        for f in [*root.glob("web/*.js"), *root.glob("analysis/*.py")]:
            self.assertIsNone(re.search(month, re.sub(r"(//|#).*", "", f.read_text("utf-8"))), f.name)


class Facebook(unittest.TestCase):
    """Two zips of one export and an encrypted chat export that repeats one message."""
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.TemporaryDirectory(); root = Path(cls.tmp.name); T = 1700000000; raw = lambda s: s.encode("utf-8").decode("latin-1"); M = "your_facebook_activity/messages/inbox/"
        say = lambda i, who, text=None, **more: {"sender_name": raw(who), "timestamp_ms": (T + i) * 1000, **({"content": raw(text)} if text else {}), **more}; laugh = lambda who: {"reaction": raw("😆"), "actor": raw(who), "timestamp": T + 99}
        chat = lambda title, names, *ms: json.dumps({"participants": [{"name": raw(n)} for n in names], "title": raw(title), "messages": ms}); me = "Zoé Me"
        with zipfile.ZipFile(root / "facebook-me-2026-01-01-AAAA.zip", "w") as z:
            z.writestr(M + "1/message_1.json", chat("Ann", ["Ann", me], say(1, "Ann", "héllo"), say(2, me, "both exports"), say(3, "Ann", "Ann reacted 😆 to your message "), say(4, "Ann", "Ann called you.", call_duration=125), say(5, "Ann", "You missed a call from Ann.", call_duration=0), say(6, me, photos=[{"uri": M + "1/photos/p.jpg"}])))
            z.writestr("personal_information/profile_information/profile_information.json", json.dumps({"profile_v2": {"name": {"full_name": raw(me)}, "emails": {"emails": ["hidden@example.test"]}}}))
            z.writestr("personal_information/profile_information/synced_contacts_from_instagram.json", json.dumps({"label_values": [{"label": "Contacts", "vec": [{"dict": [{"label": "Contact point", "value": "ann@example.test"}, {"label": "Address book name", "value": "Ann"}]}]}]}))
        with zipfile.ZipFile(root / "facebook-me-2026-01-01-BBBB.zip", "w") as z:
            z.writestr(M + "1/photos/p.jpg", b"inside the zip")
            z.writestr(M + "2/message_1.json", chat("Us", ["Ann", "Bo", me], say(1, me, "a joke", reactions=[laugh("Ann"), laugh("Bo")]), say(2, "Bo", "funny", reactions=[laugh(me)]), say(3, "Ann", "Nickname set your nickname to Boss."), say(4, "Ann", "she left the building")))
            z.writestr("connections/friends/your_friends.json", json.dumps({"friends_v2": [{"name": "Ann", "timestamp": T}, {"name": "Cy", "timestamp": T}]}))
            z.writestr("your_facebook_activity/comments_and_reactions/likes_and_reactions_1.json", json.dumps([{"timestamp": T, "data": [{"reaction": {"reaction": "HAHA"}}], "title": raw(me) + " reacted to Ann's post."}]))
            z.writestr("your_facebook_activity/comments_and_reactions/likes_and_reactions.json", json.dumps([{"timestamp": T, "label_values": [{"label": "Reaction", "value": "Haha"}]}]))
        box = root / "e2ee"; box.mkdir(); (box / "export_report.json").write_text("{}")
        (box / "Ann_1.json").write_text(json.dumps({"participants": ["Ann", me], "threadName": "Ann_1", "messages": [{"senderName": me, "timestamp": (T + 2) * 1000, "type": "text", "text": "both exports"}, {"senderName": "Ann", "timestamp": (T + 9) * 1000, "type": "text", "text": "new one"}]}), "utf-8")
        with redirect_stdout(io.StringIO()), mock.patch("store.local", return_value={}): cli.build(root, root / "m.db")
        cls.raw = (root / "m.db").read_bytes(); cls.db = store.read(root / "m.db")

    @classmethod
    def tearDownClass(cls): cls.db.close(); cls.tmp.cleanup()

    def q(self, sql): return [tuple(r) for r in self.db.execute(sql)]

    def test_both_exports_join_without_repeats(self):
        self.assertEqual(self.q("select kind, text from rec where who='Ann' and kind like 'dm%' order by ts"), [("dm_received", "héllo"), ("dm_sent", "both exports"), ("dm_sent", "[media]"), ("dm_received", "new one")])

    def test_reactions_count_once_and_know_their_message(self):
        self.assertEqual(self.q("select r.kind, name, m.text from voice join rec r on r.id=rec join rec m on m.id=about order by name, r.kind"), [("reaction_got", "Ann", "a joke"), ("reaction", "Bo", "funny"), ("reaction_got", "Bo", "a joke")])

    def test_calls_events_and_likes(self):
        self.assertEqual(self.q("select kind, text from rec where kind like 'call%' order by ts"), [("call", "2 min"), ("call_missed", "You missed it")])
        self.assertEqual(self.q("select text from rec where kind='chat_event'"), [("Nickname set your nickname to Boss.",)]); self.assertEqual(self.q("select count(*) from rec where text='she left the building'"), [(1,)])
        self.assertEqual(self.q("select who, text from rec where kind='post_like'"), [("Ann", "😆")])

    def test_a_photo_opens_from_inside_the_zip(self):
        path, = self.q("select path from media")[0]; self.assertEqual(store.photo(path), b"inside the zip"); self.assertIsNone(store.photo(path + "x")); self.assertIsNone(store.photo(path.replace("p.jpg", "q.jpg")))

    def test_pages_and_contacts(self):
        d = PAGES["groups"](self.db, {}); self.assertEqual((d["n"], d["total"], d["sent"], d["yours"][0][1:3], d["best"][0][2:]), (1, 3, 1, ["Boss", "Ann"], ["a joke", 2]))
        d = PAGES["facebook"](self.db, {}); self.assertEqual((d["friends"], d["never"], d["contacts"]), (2, 1, [["Ann", "ann@example.test"]])); self.assertNotIn(b"hidden@example.test", self.raw)


class Travel(unittest.TestCase):
    """People who live, travel and move in different places must get different pages, and none of them may break it."""
    def person(self, *stays, looks=(), says=(), logins=False):
        """stays: (first day, number of days, latitude, longitude, country code)."""
        tmp = tempfile.TemporaryDirectory(); self.addCleanup(tmp.cleanup); f = Path(tmp.name) / "m.db"; w = store.Writer(f, topics); at = lambda d, n=0: int(datetime.fromisoformat(d).timestamp()) + 43200 + n * 86400
        for d, days, lat, lng, code in stays:
            for n in range(days):
                if logins: w.add("facebook", "device_access", at(d, n), "", code)
                else: w.place(w.add("google", "search", at(d, n), "", "weather"), lat, lng, "device")
        for d, name, lat, lng in looks: w.place(w.add("google", "map_search", at(d), "", name), lat, lng, "looked", name)
        for d, who, text in says: w.add("messenger", "dm_sent", at(d), who, text)
        w.finish(); db = store.read(f); self.addCleanup(db.close); return PAGES["travel"](db, {})
    def test_a_yearly_trip(self):
        d = self.person(("2022-01-01", 100, 48.85, 2.35, "FR"), ("2022-08-03", 5, 41.39, 2.17, "ES"), ("2023-01-01", 100, 48.85, 2.35, "FR"), ("2023-08-09", 4, 41.39, 2.17, "ES"), ("2023-10-01", 30, 48.85, 2.35, "FR"))
        self.assertEqual(([(t["country"], t["from"], t["days"]) for t in d["trips"]], d["told"][0][0]), ([("Spain", "2022-08-03", 5), ("Spain", "2023-08-09", 4)], "Barcelona in 2022 and 2023, always in August"))
    def test_someone_who_moved(self):
        d = self.person(("2021-01-01", 300, 0, 0, "BR"), ("2021-11-10", 300, 0, 0, "JP"), logins=True)
        self.assertEqual((d["trips"], list(d["told"][0])), ([], ["From Brazil to Japan", "Your usual country changes around {2021-11-10}."]))
    def test_someone_who_never_left(self):
        d = self.person(("2024-01-01", 40, -33.87, 151.21, "AU"), looks=[(f"2024-02-{i:02}", "Blue Door Cafe", -33.80, 151.10) for i in range(1, 9)] + [("2024-03-01", "Lima", -12.05, -77.04)], says=[(f"2024-01-{i:02}", "Kai", "lets go to portugal") for i in range(1, 7)])
        self.assertEqual((d["trips"], d["been"], d["talk"][0]["name"], d["talk"][0]["who"]), ([], ["Australia"], "Portugal", "Kai")); self.assertTrue(12700 < max(float(re.sub(r"\D", "", t[1].split(" km")[0]) or 0) for t in d["told"] if " km" in t[1]) < 12900)
    def test_nothing_to_go_on(self):
        d = self.person(); self.assertEqual((d["trips"], d["told"], d["talk"]), ([], [], []))


if __name__ == "__main__": unittest.main()
