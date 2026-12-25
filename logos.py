"""Finds the logo of a game, a channel, a brand or a word, in a pack that is on this computer. Nothing is looked up online here; logofind.py does that, when it is turned on."""
import gzip, json, re, threading, unicodedata
from functools import lru_cache
from pathlib import Path

PACK = Path(__file__).with_name("logos.json.gz")
GAME, SURE, MAKER, THING = 1, 2, 4, 8   # see logopack.py
KINDS, LOCK = ("game", "channel", "brand", "site", "word"), threading.Lock()


def plain(n):
    n = "".join(c for c in unicodedata.normalize("NFKD", re.sub("[™®©]", "", n)) if not unicodedata.combining(c))
    return " ".join(re.findall(r"[^\W_]+|[+#]+", n.lower().replace("'", "").replace("’", "")))


@lru_cache(1)
def read():
    try: d = json.loads(gzip.decompress(PACK.read_bytes()))
    except (OSError, ValueError): return [], {}
    return d["marks"], d["names"]


def pack():
    with LOCK: return read()


def site(host):
    """The name in an address: docs.github.com is github, and bbc.co.uk is bbc."""
    p = re.sub(r"^\w+://", "", host.lower()).split("/")[0].split(":")[0].split("."); p = p[:-1]
    if len(p) > 1 and len(p[-1]) <= 3 and p[-1] in ("co", "com", "org", "net", "ac", "gov", "edu"): p = p[:-1]
    return p[-1] if p else ""


def look(name, kind):
    """The number of a logo, or None when it isn't clear. The kind says what the name is known to be, so a game called Rust doesn't get the logo of the language."""
    if kind == "site": name, kind = site(name), "brand"
    names = pack()[1]; n = plain(name); hit = names.get(n)
    if kind == "game":
        if hit and hit[1] & SURE: return hit[0]
        words = n.split()
        while words:   # the start of a longer title counts too, as in a series with a number
            hit = names.get(" ".join(words))
            if hit and hit[1] & GAME and (len(words) > 1 or len(words[0]) > 3 or " ".join(words) == n): return hit[0]
            words.pop()
        return None
    if not hit or hit[1] & GAME and hit[1] & MAKER: return None
    if kind == "brand" or hit[1] & (SURE | THING) and len(n) > 2: return hit[0]


def answer(asked):
    """{kind: [names]} in, {kind: {name: number}} and the shapes out."""
    marks, out, used = pack()[0], {}, set()
    for kind in KINDS:
        v = asked.get(kind); out[kind] = {}
        for name in v[:600] if isinstance(v, list) else ():
            if isinstance(name, str) and (i := look(name[:120], kind)) is not None: out[kind][name] = i; used.add(i)
    return {"found": out, "marks": {i: marks[i] for i in used}}
