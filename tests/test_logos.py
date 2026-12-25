"""Matching names to the logo pack, with a small pack made here."""
import unittest
from unittest import mock
import logos
from logos import GAME, MAKER, SURE, THING, answer, look, plain, site

PACK = ([[n, "000000", "M0 0"] for n in ("Python", "Rust", "Apple", "Ubisoft", "Fortnite", "GitHub")],
        {"python": [0, SURE], "rust": [1, 0], "apple": [2, 0], "iphone 6": [2, MAKER | THING], "ubisoft": [3, SURE], "tom clancys rainbow six siege": [3, GAME | MAKER], "fortnite": [4, GAME | SURE], "github": [5, SURE]})


@mock.patch.object(logos, "pack", lambda: PACK)
class Look(unittest.TestCase):
    def test_words_need_to_be_clear(self):
        self.assertEqual(look("python", "word"), 0); self.assertIsNone(look("apple", "word")); self.assertEqual(look("Apple", "brand"), 2); self.assertEqual(look("iPhone 6", "word"), 2)

    def test_games(self):
        self.assertEqual(look("Tom Clancy's Rainbow Six® Siege", "game"), 3); self.assertEqual(look("Fortnite Battle Royale", "game"), 4)
        self.assertIsNone(look("Rust", "game")); self.assertEqual(look("GitHub", "game"), 5); self.assertIsNone(look("Python Quest", "game")); self.assertIsNone(look("", "game"))

    def test_sites(self):
        for a, b in {"docs.github.com": "github", "https://github.com/x/y": "github", "www.bbc.co.uk": "bbc", "localhost": "", "": ""}.items(): self.assertEqual(site(a), b)
        self.assertEqual(look("docs.github.com", "site"), 5)

    def test_answers_and_odd_input(self):
        d = answer({"game": ["Fortnite", "Nothing here"], "word": ["python", 3, None], "other": ["x"], "brand": "no list"})
        self.assertEqual(d["found"], {"game": {"Fortnite": 4}, "channel": {}, "brand": {}, "site": {}, "word": {"python": 0}}); self.assertEqual(set(d["marks"]), {0, 4})

    def test_plain(self): self.assertEqual(plain("  Pokémon™ GO! "), "pokemon go"); self.assertEqual(plain("C++"), "c ++")


class NoPack(unittest.TestCase):
    def test_a_missing_pack_only_means_no_logos(self):
        with mock.patch.object(logos, "PACK", logos.PACK.with_name("not there.gz")):
            logos.read.cache_clear(); self.assertEqual(answer({"word": ["python"]})["marks"], {}); logos.read.cache_clear()


if __name__ == "__main__": unittest.main()
