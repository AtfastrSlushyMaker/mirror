"""The online logo lookup, without going online: every request goes to a stand-in that keeps what was asked."""
import json, struct, tempfile, unittest, urllib.error, urllib.parse
from pathlib import Path
from unittest import mock
import logofind, store
from logofind import Finder, choose, measure
from topics import topics

PNG = b"\x89PNG\r\n\x1a\n" + b"\0\0\0\rIHDR" + struct.pack(">II", 48, 48)
def row(n, item, s, w=None, h="false", g="false"): return {"n": {"value": n}, "i": {"value": item}, "s": {"value": str(s)}, "h": {"value": h}, "g": {"value": g}, **({"w": {"value": w}} if w else {})}


class Choose(unittest.TestCase):
    def test_only_clear_names(self):
        club = [150, False, False, {"https://www.club.com/"}]
        self.assertEqual(choose([club], "word"), ["club.com", "www.club.com"]); self.assertEqual(choose([club, [140, False, False, set()]], "word"), [])
        self.assertEqual(choose([[90, True, False, {"https://person.com"}]], "word"), []); self.assertEqual(choose([club, [148, True, False, set()]], "channel"), [])
        self.assertEqual(choose([[12, False, False, {"https://small.com"}]], "word"), []); self.assertEqual(choose([club], "game"), []); self.assertEqual(choose([], "word"), [])

    def test_a_page_on_a_shared_site_is_not_its_logo(self):
        self.assertEqual(choose([[50, False, True, {"https://store.steampowered.com/app/1", "https://maker.com/games/a", "https://agame.com"}]], "game"), ["agame.com", "www.agame.com", "maker.com", "www.maker.com"])

    def test_pictures(self):
        self.assertEqual(measure(PNG), ("image/png", 48)); self.assertIsNone(measure(b"<svg onload=x>")); self.assertIsNone(measure(b"")); self.assertEqual(measure(b"\0\0\1\0\1\0" + b"\x20" * 16), ("image/x-icon", 32))


class Lookup(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(); self.addCleanup(self.tmp.cleanup); path = Path(self.tmp.name) / "a.db"; w = store.Writer(path, topics); t = 1700000000
        for k, who in (("dm_sent", "Zorvane Quill"), ("follow", "private.friend"), ("follow", "testclub"), ("follow", "secret_friend"), ("page_like", "Testclub"), ("watch", "Zorvane Quill"), ("friend", "Mirabel Oak")): w.add("facebook", k, t, who, "hello")
        w.finish(); self.finder, self.sent, self.wrong = Finder(path), [], None

    def ask(self, asked):
        def fetch(url, data=None):
            self.sent.append(urllib.parse.unquote_plus((data or url.encode()).decode()))
            if self.wrong: raise self.wrong
            if "duckduckgo" in url:
                if "testclub.com" in url or "github" in url or "docs.example.org" in url: return PNG
                raise urllib.error.HTTPError(url, 404, "no", {}, None)
            return json.dumps({"results": {"bindings": [row("Testclub", "Q1", 90, "https://www.testclub.com"), row("Lostgame", "Q2", 40, "https://lost.example.com", g="true")]}}).encode()
        with mock.patch.object(logofind, "fetch", fetch): return self.finder.answer(asked)

    def test_finds_once_and_keeps_the_answer(self):
        self.assertEqual(self.ask({"word": ["testclub"], "game": ["Lostgame"]}), {"word": {"testclub": ["testclub.com", 48]}}); n = len(self.sent)
        self.assertEqual(self.ask({"word": ["testclub"], "game": ["Lostgame"]}), {"word": {"testclub": ["testclub.com", 48]}}); self.assertEqual(len(self.sent), n)
        self.assertEqual(self.finder.picture("testclub.com"), ("image/png", PNG)); self.assertIsNone(self.finder.picture("../a")); self.assertIsNone(self.finder.picture("other.com"))

    def test_people_and_private_things_are_never_sent(self):
        names = ["Zorvane Quill", "zorvanequill", "zorvane", "gift for mirabel", "private.friend", "Secret Friend", "a@b.com", "call 555 123 4567 now", "free porn", "one two three four five", "", "x" * 80]
        for kind in ("word", "brand", "channel"): self.ask({kind: names if kind == "word" else names[:2] + names[4:8]})
        self.ask({"game": ["Mirabel Oak"], "site": ["localhost", "192.168.1.4", "nas.local", "mydesk"], "other": ["x"], "brand": [3, None]}); self.assertEqual(self.sent, [])

    def test_sites_go_only_to_the_icon_service(self):
        self.assertEqual(self.ask({"site": ["docs.example.org"]}), {"site": {"docs.example.org": ["docs.example.org", 48]}}); self.assertEqual(len(self.sent), 1); self.assertIn("duckduckgo", self.sent[0])

    def test_it_stops_when_it_goes_wrong(self):
        self.wrong = urllib.error.HTTPError("u", 429, "slow", {"Retry-After": "5"}, None); self.assertEqual(self.ask({"word": ["testclub"]}), {}); self.ask({"word": ["testclub"]}); self.assertEqual(len(self.sent), 1)
        self.wrong, self.finder.wait = None, 0; self.assertIn("word", self.ask({"word": ["testclub"]}))   # a failure isn't kept as "nothing"


if __name__ == "__main__": unittest.main()
