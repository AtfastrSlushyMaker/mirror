"""Spotify: what counts as a play, what stays closed, and what the music has to do with the rest."""
import json, tempfile, unittest, zipfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import store
from analysis import PAGES, music
from sources import spotify
from topics import topics

BOX = "Spotify Extended Streaming History/Streaming_History_Audio_2024_1.json"
utc = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
at = lambda *a: int(datetime(*a).timestamp())


def play(start, seconds, who="Ana", song="One", why="trackdone", began="clickrow", platform="ios", **more):
    return {"ts": utc(start + seconds), "username": "secret-name", "platform": platform, "ms_played": seconds * 1000, "conn_country": "FR", "ip_addr": "203.0.113.9", "master_metadata_track_name": song, "master_metadata_album_artist_name": who, "master_metadata_album_album_name": "Album", "spotify_track_uri": "spotify:track:" + "a" * 22,
            "episode_name": None, "episode_show_name": None, "spotify_episode_uri": None, "reason_start": began, "reason_end": why, "shuffle": False, "skipped": False, "offline": False, "offline_timestamp": start, "incognito_mode": False, **more}


class Base(unittest.TestCase):
    def load(self, files, extra=None):
        tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True); self.addCleanup(tmp.cleanup); root = Path(tmp.name)
        with zipfile.ZipFile(root / "my_spotify_data.zip", "w") as z: [z.writestr(n, json.dumps(rows)) for n, rows in files.items()]
        w = store.Writer(root / "m.db", topics); [spotify.load(e, w) for e in spotify.find(root)]
        if extra: extra(w)
        w.finish(); self.db = store.read(root / "m.db"); self.addCleanup(self.db.close); return lambda sql: [tuple(r) for r in self.db.execute(sql)]


class Import(Base):
    def test_plays_skips_and_episodes(self):
        t = at(2024, 5, 4, 10); q = self.load({BOX: [play(t, 200), play(t + 300, 5, song="Two", why="fwdbtn"), play(t + 400, 900, None, None, master_metadata_album_album_name=None, spotify_track_uri=None, episode_name="Talk", episode_show_name="Show", spotify_episode_uri="spotify:episode:" + "b" * 22)]})
        self.assertEqual(q("select kind, who, text, ts from rec order by ts"), [("listen", "Ana", "One", t), ("song_skipped", "Ana", "Two", t + 300), ("podcast", "Show", "Talk", t + 400)])
        self.assertEqual(q("select seconds, picked, finished, country from play join rec on rec.id=rec where kind='listen'"), [(200, 1, 1, "FR")]); self.assertEqual(q("select value from metric where name='minutes of music'")[0][0] // 1, 3)

    def test_dragged_to_the_end_is_not_a_play(self):
        t = at(2024, 5, 4, 10); q = self.load({BOX: [play(t + i * 9, 3) for i in range(20)] + [play(t + 900, 200)]}); self.assertEqual(q("select count(*) from rec where kind='listen'"), [(1,)])

    def test_name_and_address_stay_out(self):
        self.load({BOX: [play(at(2024, 5, 4, 10), 200)], "Spotify Account Data/Payments.json": {"card": "secret-card"}, "Spotify Account Data/Userdata.json": {"email": "secret-mail"}})
        text = "\n".join(str(tuple(r)) for (n,) in self.db.execute("select name from sqlite_master where type='table'").fetchall() for r in self.db.execute(f"select * from {n}")); [self.assertNotIn(x, text) for x in ("secret", "203.0.113")]

    def test_no_music_is_no_page(self):
        self.load({BOX: [play(at(2024, 5, 4, 10), 5, why="fwdbtn")]}); self.assertEqual(PAGES["spotify"](self.db, {})["n"], 0); self.assertIsNone(music.mix(self.db))


class Anyone(Base):
    """People whose export looks nothing like the one Mirror was built on."""
    def everything(self, files, extra=None):
        self.load(files, extra); return {p: PAGES[p](self.db, {}) for p in PAGES}

    def test_only_the_normal_one_year_history(self):
        """No reasons, countries or devices in it: nothing is said about them, and the songs that began a sitting still count as being awake."""
        t = at(2024, 1, 1, 9); rows = [{"endTime": utc(t + d * 86400 + i * 200 + 200)[:16].replace("T", " "), "artistName": w, "trackName": f"{w} {i}", "msPlayed": 200000} for d in range(120) for i, w in enumerate(["周杰倫", "Åsa", "فيروز"])]
        d = self.everything({"Spotify Account Data/StreamingHistory_music_0.json": rows}); s = d["spotify"]; self.assertEqual((s["n"], s["picked"], s["finished"], s["skipped"], s["lands"]), (360, None, None, None, [])); self.assertFalse(any("skip" in t[0] for t in s["told"]))
        self.assertEqual(self.db.execute("select count(*) from play where picked=1").fetchone()[0], 120); self.assertIsNone(d["songs"]["mix"])

    def test_reasons_missing(self):
        t = at(2024, 1, 1, 9); s = self.everything({BOX: [play(t + i * 210, 200, why=None, began=None, platform=None, conn_country=None, shuffle=None, offline_timestamp=None) for i in range(60)]})["spotify"]; self.assertEqual((s["n"], s["picked"], s["finished"]), (60, None, None))

    def test_very_little_only_podcasts_or_nothing(self):
        t = at(2024, 1, 1, 9); s = self.everything({BOX: [play(t, 200)]})["spotify"]; self.assertEqual((s["n"], s["told"]), (1, []))
        talk = self.everything({BOX: [play(t + i * 86400, 1800, None, None, master_metadata_album_album_name=None, spotify_track_uri=None, episode_name=f"Part {i}", episode_show_name="Show", spotify_episode_uri="spotify:episode:" + f"{i:022}") for i in range(30)]})["spotify"]; self.assertEqual((talk["n"], talk["podcasts"][0][:2]), (0, ["Show", 30]))
        self.assertEqual(self.everything({BOX: []})["spotify"]["n"], 0)

    def test_names_in_any_script(self):
        t = at(2024, 1, 1, 18); self.load({BOX: [play(t + i * 86400, 200, w, "晴天") for i in range(30) for w in ("周杰倫",)]}, lambda w: [w.add("google", "watch", t + 60, "Someone", "周杰倫 - 晴天"), w.add("google", "search", t + 99, "", "周杰倫 歌詞")]); self.assertEqual([m[3] for m in music.seen(self.db, music.plays(self.db))], ["video", "search"])


class Findings(Base):
    def test_a_week_on_repeat_and_an_artist_left_behind(self):
        t, rows = at(2023, 1, 2, 18), []
        for i in range(600):
            rows += [play(t + i * 86400, 200, "Ana", f"Song {i % 9}")]
            if i < 120: rows.append(play(t + i * 86400 + 400, 200, "Ben", f"Tune {i % 7}"))
            if 300 <= i < 305: rows += [play(t + i * 86400 + 1000 + k * 210, 200, "Cleo", "Again") for k in range(6)]
        self.load({BOX: rows}); d = PAGES["spotify"](self.db, {})
        self.assertEqual(d["stuck"][0][:2] + [d["stuck"][0][3]], ["Again", "Cleo", 30]); self.assertEqual([x["name"] for x in d["left"]], ["Ben"]); self.assertEqual([y["who"] for y in d["years"]], ["Ana", "Ana"]); self.assertEqual(d["hours"], round(sum(m[1] for m in d["months"])))

    def test_artist_and_person_on_the_same_days(self):
        """Ana is played on the days Sam is written to. Ben is played as often, on days that have nothing to do with Sam."""
        t = at(2024, 1, 1, 18); on = [i for i in range(300) if i % 5 in (0, 3)]; rows = [play(t + i * 86400, 200, w, "One") for i in range(300) for w in (["Ana"] if i in on else ["Ben"] if (i * 7) % 11 < 4 else ["Cleo"])]
        self.load({BOX: rows}, lambda w: [w.add("messenger", "dm_sent", t + i * 86400 + 600, "Sam", "hi there") for i in on]); found = [(r["who"], r["with"]) for r in music.mix(self.db)["pairs"]["rows"]]; self.assertIn(("Ana", "Sam"), found); self.assertNotIn(("Ben", "Sam"), found)

    def test_a_common_word_is_not_an_artist(self):
        """A search only counts when it is the name itself, names a song too, or is about music."""
        t = at(2024, 1, 1, 18); rows = [play(t + i * 86400, 200, "Winter", "Slow Train") for i in range(60)]
        self.load({BOX: rows}, lambda w: [w.add("google", "search", t + i * 60, "", x) for i, x in enumerate(["winter tyres", "winter", "winter slow train", "winter lyrics"])]); self.assertEqual([m[4] for m in music.seen(self.db, music.plays(self.db))], ["winter", "winter slow train", "winter lyrics"])

    def test_music_during_a_game(self):
        self.assertEqual(music.overlap([(0, 100), (200, 300)], [(50, 60), (90, 210), (290, 400)]), 10 + 10 + 10 + 10)
        self.assertEqual(music.overlap([(0, 100), (50, 80)], [(0, 100)]), 130)


if __name__ == "__main__": unittest.main()
