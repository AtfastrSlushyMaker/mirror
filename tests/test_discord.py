import json, tempfile, unittest, zipfile
from pathlib import Path
from unittest import mock
import store
from analysis import PAGES
from sources import discord
from topics import topics


def package(path, messages=(), events=(), **more):
    """A small made-up package. messages: (channel, type, server or recipients, [(time, text)])."""
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("Messages/index.json", json.dumps({c: f"Direct Message with {n}#0" for c, _, n, _ in messages if isinstance(n, str)}))
        z.writestr("Account/user.json", json.dumps({"id": "1", "email": "hidden@example.test", "phone": "+100", "relationships": [{"type": "FRIEND", "user": {"id": "3", "username": "kim"}}], **more})); z.writestr("Servers/index.json", json.dumps({"77": "𝒯𝑜𝓌𝓃  Square"})); z.writestr("Ads/traits.json", json.dumps({"age_group": "18-24", "mobile_genre_names": ["Mobile Gamer > Strategy"]}))
        z.writestr("Account/user_data_exports/discord_billing/payments.json", "{\"card\": \"4111\"}")
        for c, kind, who, said in messages:
            z.writestr(f"Messages/c{c}/channel.json", json.dumps({"id": c, "type": kind, **({"guild": {"id": "77", "name": "x"}} if who is None else {"recipients": ["1", *(["2"] if isinstance(who, str) else who)]})}))
            z.writestr(f"Messages/c{c}/messages.json", json.dumps([{"ID": i, "Timestamp": t, "Contents": x, "Attachments": ""} for i, (t, x) in enumerate(said)]))
        lines = [json.dumps({"event_type": k, "event_id": str(i), "timestamp": f'"{t}"', "ip": "10.9.8.7", **e}, separators=(",", ":")) for i, (k, t, e) in enumerate(events)]
        for part in ("reporting", "modeling"): z.writestr(f"Activity/{part}/events-1.json", "\n".join([*lines, '{"event_type":"launch_game","cut']))   # the same events are in two files


class Discord(unittest.TestCase):
    def build(self, *a, **k):
        tmp = tempfile.TemporaryDirectory(); root = Path(tmp.name); package(root / "package.zip", *a, **k)
        with mock.patch("store.local", return_value={}):
            w = store.Writer(root / "m.db", topics); [found] = discord.find(root); discord.load(found, w); w.finish()
        self.raw = (root / "m.db").read_bytes(); db = store.read(root / "m.db"); self.addCleanup(tmp.cleanup); self.addCleanup(db.close); self.db = db; return lambda sql: [tuple(r) for r in db.execute(sql)]

    def test_messages_are_one_sided_and_private_files_stay_closed(self):
        q = self.build([("10", "DM", "sam", [("2024-01-01 10:00:00", "hi <@3> <:wave:123>")]), ("11", "GROUP_DM", ["3", "4"], [("2024-01-01 11:00:00", "")]), ("12", "GUILD_TEXT", None, [("2024-01-02 10:00:00", "hello all")])])
        self.assertEqual(q("select kind, who, text, ts from rec order by ts"), [("chat_sent", "sam", "hi @kim :wave:", 1704103200), ("chat_sent", "kim and 1 more (group)", "[sticker]", 1704106800), ("server_message", "Town Square", "hello all", 1704189600)])
        for secret in (b"hidden@example", b"10.9.8.7", b"4111", b"+100"): self.assertNotIn(secret, self.raw)
        self.assertEqual(PAGES["relations"](self.db, {}).get("n", 0) if isinstance(PAGES["relations"](self.db, {}), dict) else 0, 0)

    def test_games_and_calls_overlap_and_count_once(self):
        shut = lambda t, s, **e: ("application_closed", t, {"application_id": "5", "activity_duration_s": s, **e})
        q = self.build([("12", "GUILD_VOICE", None, [])], [("game_detected", "2024-01-01T09:00:00Z", {"game_id": "5", "game": "Moss™ Quest"}), shut("2024-01-01T12:00:00Z", 7200), shut("2024-01-01T12:00:01Z", 7200), shut("2024-01-03T12:00:00Z", 10 ** 6), ("launch_game", "2024-01-01T10:00:20Z", {"game": "Moss Quest"}), ("launch_game", "2024-01-05T10:00:00Z", {"game": "Moss Quest"}),
            ("leave_voice_channel", "2024-01-01T12:00:00Z", {"channel_id": "12", "guild_id": "77", "duration": 3600000, "max_voice_state_count": 4}), ("voice_disconnect", "2024-01-01T12:00:00Z", {"channel_id": "12", "guild_id": "77", "duration": 3500000, "context": "default"}), ("voice_disconnect", "2024-01-01T11:50:00Z", {"channel_id": "12", "duration": 36000000, "context": "stream"}), ("start_listening", "2020-01-01T10:00:00Z", {"channel_id": "12", "guild_id": "77"})])
        self.assertEqual(q("select who, text from rec where kind='game' order by ts"), [("Moss Quest", "120 min"), ("Moss Quest", "")]); self.assertEqual(q("select who, text from rec where kind='voice_chat' order by ts"), [("Town Square", ""), ("Town Square", "60 min, up to 4 people")])
        self.assertEqual(q("select name, sum(value) from metric group by 1"), [("minutes in voice", 60), ("minutes playing", 120)]); d = PAGES["discord"](self.db, {}); self.assertEqual((d["voice"], d["played"], d["nights"][0][2]), (1, 2, [["Moss Quest", 60]]))

    def test_bot_orders_are_told_apart_from_talking(self):
        orders = [("2024-01-01 10:00:00", f"zap {x}") for x in ("fish", "hunt", "beg") for _ in range(50)] + [("2024-01-01 10:00:00", "!play song")] * 12; talk = [("2024-01-02 10:00:00", f"the {chr(97 + i % 26)}{chr(97 + i // 26)} thing") for i in range(200)] + [("2024-01-02 10:00:00", "?")] * 20
        q = self.build([("12", "GUILD_TEXT", None, orders + talk)]); self.assertEqual(q("select kind, count(*) from rec group by 1"), [("bot_command", 162), ("server_message", 220)])

    def test_a_nearly_empty_package_works(self):
        self.build(); self.assertEqual(PAGES["discord"](self.db, {})["n"], 0); self.build([("10", "DM", "sam", [("2024-01-01 10:00:00", "hi")])]); self.assertEqual(PAGES["discord"](self.db, {})["written"], 1)


if __name__ == "__main__": unittest.main()
