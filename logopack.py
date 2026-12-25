"""Builds logos.json.gz, the logos Mirror can show. Run it to refresh them: python logopack.py. The app doesn't need the internet to use it.

The shapes are Simple Icons (CC0), taken from the npm registry in one download. Wikidata (CC0) says which names belong to them, which names mean something else more often, and who makes which game or product. The pack is the same for everyone, so building or downloading it says nothing about the person using it."""
import gzip, io, json, re, sys, tarfile, time, urllib.parse, urllib.request
from collections import defaultdict
from pathlib import Path
from logos import PACK, plain

AGENT = {"User-Agent": "mirror-logo-pack/1.0 (offline logo pack for an open source app)"}
GAME, SURE, MAKER, THING = 1, 2, 4, 8   # what is known about a name: a game, hardly ever anything else, the logo is its maker's, a product


def fetch(url, data=None):
    with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=AGENT), timeout=90) as r: return r.read()


def ask(query):
    """Wikidata's answer as rows of plain values. One question at a time, and it waits when it is told to."""
    for turn in range(4):
        try: b = json.loads(fetch("https://query.wikidata.org/sparql", urllib.parse.urlencode({"query": query, "format": "json"}).encode())); break
        except urllib.error.HTTPError as e:
            if e.code not in (429, 500, 502, 503, 504) or turn == 3: raise
            time.sleep(min(120, int(e.headers.get("Retry-After") or 30)))
    time.sleep(.5); names = b["head"]["vars"]
    return [[r[n]["value"].rsplit("/entity/", 1)[-1] if n in r else None for n in names] for r in b["results"]["bindings"]]


def icons():
    info = json.loads(fetch("https://registry.npmjs.org/simple-icons/latest")); tar = tarfile.open(fileobj=io.BytesIO(fetch(info["dist"]["tarball"])))
    read = lambda n: tar.extractfile("package/" + n).read().decode("utf-8"); d = json.loads(read("data/simple-icons.json")); d = d if isinstance(d, list) else d["icons"]
    for x in d:
        kind = (x.get("license") or {}).get("type", "CC0-1.0")
        if kind == "custom" or "NC" in kind or "ND" in kind: continue   # not free to pass on
        also = x.get("aliases") or {}; path = re.search(r'<path d="([^"]+)"', read(f"icons/{x['slug']}.svg"))
        if path: yield x["title"], x["hex"], path[1], [*also.get("aka", ()), *(y["title"] for y in also.get("dup", ()))]


def literal(n): q = json.dumps(n, ensure_ascii=False); return f"{q}@en {q}@mul"   # a name that is the same everywhere is only kept under mul
def cases(n): return {n, n.lower(), n[:1].upper() + n[1:]}
def lots(v, n): v = list(v); return (v[i:i + n] for i in range(0, len(v), n))


def main():
    found = list(icons()); print(len(found), "logos", flush=True)
    games = set()   # video games, and series of them
    for c, low, high in (("Q7889", 6, 7), ("Q7889", 8, 10), ("Q7889", 11, 15), ("Q7889", 16, 25), ("Q7889", 26, 999), ("Q7058673", 6, 999)):
        games |= {g for g, in ask(f"SELECT ?g WHERE {{ ?g wdt:P31 wd:{c}; wikibase:sitelinks ?s. FILTER(?s>={low} && ?s<={high}) }}")}
    print(len(games), "games", flush=True)
    own, other = {}, defaultdict(int); wanted = {t: i for i, (t, *_) in enumerate(found)}
    for some in lots(wanted, 120):
        print(".", end="", flush=True)
        for n, item, s in ask("SELECT ?n ?i ?s WHERE { VALUES ?n {" + " ".join(map(literal, some)) + "} ?i (rdfs:label|skos:altLabel) ?n; wdt:P154 []; wikibase:sitelinks ?s. FILTER(?s>=2) }"):
            if int(s) > own.get(n, (0,))[0]: own[n] = (int(s), item)
    for some in lots(wanted, 120):
        back = defaultdict(list); [back[c].append(n) for n in some for c in cases(n)]
        for c, item, s in ask("SELECT ?n ?i ?s WHERE { VALUES ?n {" + " ".join(map(literal, back)) + "} ?i rdfs:label ?n; wikibase:sitelinks ?s. FILTER(?s>=3) }"):
            for n in back[c]:
                if item != own.get(n, (0, ""))[1]: other[n] = max(other[n], int(s))
    print(len(own), "of them known to Wikidata", flush=True)
    names, made = {}, {}; one = lambda n: len(plain(n).split()) == 1 and plain(n).isalpha()
    for i, (title, _, _, also) in enumerate(found):
        s, item = own.get(title, (0, "")); flag = (GAME if item in games else 0) | (SURE if s > other[title] or not s and not other[title] and not one(title) else 0)
        for n in (title, *also): names.setdefault(plain(n), [i, flag])
        if item: made.setdefault(item, i)
    real = {}
    for some in lots(made, 300):
        for item, n in ask("SELECT ?i ?n WHERE { VALUES ?i {" + " ".join("wd:" + x for x in some) + "} ?i rdfs:label ?n. FILTER(lang(?n) IN ('en','mul')) }"): real[item] = n
    for item, n in real.items(): names.setdefault(plain(n), [made[item], (GAME if item in games else 0) | SURE])
    # A game without a logo here shows its maker's: the developer's, or that of the company behind the studio, or else the publisher's. Only when they all lead to one.
    makers = " ".join("wd:" + x for x in made); by = {}; above = defaultdict(set)
    for p, up in ask("SELECT DISTINCT ?p ?u WHERE { VALUES ?u {" + makers + "} ?p wdt:P749|wdt:P127 ?u }"): above[p].add(made[up])
    over = {made[p]: ups - {made[p]} for p, ups in above.items() if p in made}
    near = lambda s: {x for x in s if not any(x in over.get(y, ()) for y in s)}   # a company and its owner: the company itself says more
    logo = lambda p: {made[p]} if p in made else near(above.get(p, set()))
    for prop in ("P123", "P178"):
        who = defaultdict(set)
        for some in lots(sorted(games), 2500):
            for g, p in ask("SELECT ?g ?p WHERE { VALUES ?g {" + " ".join("wd:" + x for x in some) + "} ?g wdt:" + prop + " ?p }"): who[g].add(p)
        for g, ps in who.items():
            mine = near(set().union(*map(logo, ps)))
            if len(mine) == 1 and (prop == "P178" or all(map(logo, ps))): by[g] = mine.pop()
    things = {}
    for g, p, n in ask("SELECT ?g ?p ?n WHERE { VALUES ?p {" + makers + "} ?g wdt:P176 ?p; wikibase:sitelinks ?s; rdfs:label ?n. FILTER(?s>=20 && lang(?n) IN ('en','mul')) }"):
        if not one(n) or re.search(r"[a-z][A-Z]", n): things[plain(n)] = [made[p], MAKER | THING]   # a single everyday word, such as a car called Golf, says too little
    for some in lots(by, 1500):
        for g, n in ask("SELECT ?g ?n WHERE { VALUES ?g {" + " ".join("wd:" + x for x in some) + "} ?g rdfs:label ?n. FILTER(lang(?n) IN ('en','mul')) }"): names.setdefault(plain(n), [by[g], GAME | MAKER])
    for n, v in things.items(): names.setdefault(n, v)
    names.pop("", None); pack = {"made": time.strftime("%Y-%m-%d"), "marks": [[t, h, p] for t, h, p, _ in found], "names": names}
    PACK.write_bytes(gzip.compress(json.dumps(pack, ensure_ascii=False, separators=(",", ":")).encode(), 9, mtime=0)); print(len(names), "names,", PACK.stat().st_size // 1024, "KB")


if __name__ == "__main__": main()
