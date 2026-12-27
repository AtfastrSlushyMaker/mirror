"""People, subjects, channels and games as dots, joined when they belong together. The circles, the bridges and what counts as a link are all worked out from the data."""
import json, math
from collections import Counter, defaultdict
from statistics import NormalDist
from .cluster import bridges, communities
from .common import DONE, NOBODY, rows
from .relations import everyone
from .subjects import subjects
from .watched import ranked

BEST = 3       # each dot keeps its strongest links, so the picture stays readable
DOUBT = .05    # the share of links allowed to be luck, over all the pairs tested (the Benjamini-Hochberg method)


def spoke(db):
    """{group: {name: days they wrote there}}, for the groups where names are known."""
    out = defaultdict(lambda: defaultdict(set))
    for g, d, w in db.execute("select distinct rec.who, day, name from voice join rec on rec.id=voice.rec where kind='dm_received' and rec.who like '%(group)' and name<>''"): out[g][w].add(d)
    return out


def together(x, y, every):
    """How far the shared days of two things are above chance, in standard deviations. Chance is worked out month by month, so two things from the same busy year aren't linked for that alone."""
    both = want = spread = 0
    for m in x.keys() & y.keys():
        n, p, q = every[m], len(x[m]), len(y[m]); both += len(x[m] & y[m]); want += p * q / n
        if n > 1: spread += p * q * (n - p) * (n - q) / (n * n * (n - 1))
    return both, want, (both - want) / math.sqrt(spread) if spread > 0 else 0


def graph(db, a):
    nodes, days, links = {}, defaultdict(set), {}; people = [p for p in everyone(db) if p["who"] not in NOBODY][:30]; named = {p["who"] for p in people}
    add = lambda i, name, kind, n, **more: nodes.__setitem__(i, {"id": i, "name": name, "type": kind, "n": n, **more})
    for p in people: add("p:" + p["who"], p["who"], "person", p["n"], group=p["group"])
    for w, d in db.execute("select distinct who, day from rec where kind='dm_sent'"):
        if w in named: days["p:" + w].add(d)
    for t, n in rows(db, f"select topic, count(*) from topic join rec on rec.id=rec where kind in {DONE} group by 1 order by 2 desc limit 16"): add("t:" + t, t, "topic", n)
    for t, d in db.execute(f"select topic, day from topic join rec on rec.id=rec where kind in {DONE} group by 1,2 having count(*)>=3"):
        if "t:" + t in nodes: days["t:" + t].add(d)
    for kind, least, most in (("watch", 1, 18), ("game", 5, 10), ("listen", 20, 14)):
        for w, n in rows(db, f"select who, count(*) from rec where kind=? and who not in ('','Music') group by 1 having count(*)>={least} order by 2 desc limit {most}", kind): add(kind[0] + ":" + w, w, {"watch": "channel", "game": "game", "listen": "artist"}[kind], n)

    for w, d in db.execute("select distinct who, day from rec where kind='listen'"):
        if "l:" + w in nodes: days["l:" + w].add(d)

    def join(x, y, weight, why):
        k = tuple(sorted((x, y)))
        if x in nodes and y in nodes and x != y and weight > links.get(k, (0,))[0]: links[k] = (weight, why)
    for s in sorted((s for s in subjects(db)["found"] if s["new"] > .5), key=lambda s: -s["tight"] * math.log(s["n"]))[:8]:   # only what the topics above don't already say
        i = "s:" + s["name"]; add(i, s["name"], "found", s["n"], words=s["words"], q=s["words"][0]); days[i] = set(s["on"])
    for w, kind, t, n, total in db.execute("""with c as (select who, kind, count(*) n from rec where kind in ('watch','game') and who<>'' group by 1,2)
        select rec.who, rec.kind, topic, count(*), c.n from topic join rec on rec.id=rec join c on c.who=rec.who and c.kind=rec.kind group by 1,2,3 having count(*)>=5"""):
        if n / total >= .15: join(kind[0] + ":" + w, "t:" + t, n / total, f"{n / total:.0%} of it is about {t}")
    shared = defaultdict(lambda: [0, 0, ""]); rooms = spoke(db)
    for g, who in rooms.items():   # two people are close when they write in the same groups on the same days
        inside = [w for w in who if w in named]
        for i, x in enumerate(inside):
            for y in inside[i + 1:]:
                n = len(who[x] & who[y]); s = shared[tuple(sorted((x, y)))]; s[0] += n
                if n > s[1]: s[1:] = n, g.removesuffix(" (group)")
    wrote = Counter(); [wrote.update({w: len(d) for w, d in who.items()}) for who in rooms.values()]
    for (x, y), (n, most, g) in shared.items():
        if n >= 3: join("p:" + x, "p:" + y, n / math.sqrt(wrote[x] * wrote[y]), f"both wrote in the same group on {n:,} days, mostly {g}")
    known = set(wrote)
    for name, members in groups(db).items():   # no names on the messages: being in a small group together still says something
        inside = [m for m in members if m in named and m not in known]
        for i, x in enumerate(inside):
            for y in inside[i + 1:]: join("p:" + x, "p:" + y, 1 / math.sqrt(max(2, len(members) - 1)), f"both in the group {name}")
    every = Counter(d[:7] for d in set().union(*days.values())) if days else {}; by = {}
    for k, v in days.items():
        if k in nodes:
            m = by[k] = defaultdict(set)
            for d in v: m[d[:7]].add(d)
    ids = sorted(by); tests = max(1, len(ids) * (len(ids) - 1) // 2); pairs, odd = [], []
    for i, x in enumerate(ids):
        for y in ids[i + 1:]:
            both, want, z = together(by[x], by[y], every)
            if both >= 8 and z > 1: pairs.append((z, x, y, f"on the same {both:,} days, where chance gives {want:,.0f}", both / want))
    pairs.sort(reverse=True); luck = NormalDist(); sure = max((i for i, p in enumerate(pairs, 1) if 1 - luck.cdf(p[0]) <= DOUBT * i / tests), default=0)
    for z, x, y, why, more in pairs[:sure]:
        join(x, y, z / (z + 12), why)
        if x[0] != y[0] and more >= 1.25: odd.append((z, x, y, why))   # sure to be more than luck is not the same as a lot more
    keep = strongest({k: w for k, (w, _) in links.items()}); circles = [c for c in communities({k: links[k][0] for k in keep})]; tied = {n for c in circles for n in c}
    pull = Counter()
    for x, y in keep: pull[x] += links[x, y][0]; pull[y] += links[x, y][0]
    home = {n: i for i, c in enumerate(circles) for n in c}; through = bridges({k: links[k][0] for k in keep}) if keep else {}
    for n in tied: nodes[n]["circle"] = home[n]; nodes[n]["between"] = round(through.get(n, 0), 3)
    name = lambda n: nodes[n]["name"]; named_circles = []
    for c in circles:
        first = sorted(c, key=lambda n: -pull[n]); who = [n for n in first if nodes[n]["type"] == "person"]; what = [n for n in first if nodes[n]["type"] in ("topic", "found")]
        lead = [*what[:1], *who[:1]] if what and who else (who or what or first)[:2]
        named_circles.append({"name": " + ".join(name(n) for n in lead), "size": len(c), "people": len(who), "members": [name(n) for n in first[:6]]})
    return {"told": told(nodes, circles, home, through, keep, odd, pull), "nodes": [n for i, n in nodes.items() if i in tied], "circles": named_circles, "links": [{"a": x, "b": y, "w": round(links[x, y][0], 3), "why": links[x, y][1]} for x, y in keep]}


def strongest(weights):
    """The strongest links of every dot, plus whatever is needed so that nothing that is connected falls apart."""
    top, root = defaultdict(int), {}; keep = set()

    def find(n):
        while root.setdefault(n, n) != n: n = root[n]
        return n
    for (x, y), _ in sorted(weights.items(), key=lambda l: (-l[1], l[0])):
        a, b = find(x), find(y)
        if a != b or (top[x] < BEST and top[y] < BEST): keep.add((x, y)); top[x] += 1; top[y] += 1; root[a] = b
    return sorted(keep)


def told(nodes, circles, home, through, keep, odd, pull):
    out = []; name = lambda n: nodes[n]["name"]
    people = [n for n in through if nodes[n]["type"] == "person"]
    if len(circles) > 2 and people:
        n = max(people, key=lambda n: through[n]); reach = {home[m] for l in keep if n in l for m in l}
        if through[n] > .08: out.append((.5 + through[n], f"{name(n)} connects your circles", f"{through[n]:.0%} of the shortest paths between any two dots run through them" + (f", and they have a direct link into {len(reach)} of your {len(circles)} circles." if len(reach) > 1 else ".")))
    for z, x, y, why in sorted(odd, reverse=True):
        kinds = {nodes[x]["type"], nodes[y]["type"]}
        if "person" in kinds and x in home and y in home:
            p, t = (x, y) if nodes[x]["type"] == "person" else (y, x); out.append((.4 + min(.4, z / 40), f"{name(p)} and {name(t)} go together", f"You wrote to them and {name(t)} came up {why}.")); break
    crew = max(circles, key=lambda c: sum(nodes[n]["type"] == "person" for n in c), default=[]); who = sorted((n for n in crew if nodes[n]["type"] == "person"), key=lambda n: -pull[n])
    if len(who) > 3: out.append((.45, f"{len(who)} people form your biggest circle", f"{', '.join(name(n) for n in who[:4])}{' and others' if len(who) > 4 else ''}."))
    new = [n for n in home if nodes[n]["type"] == "found"]
    if new: n = max(new, key=lambda n: nodes[n]["n"]); out.append((.3, f"A subject nobody named: {name(n)}", f"Found because these words keep turning up together, on {nodes[n]['n']:,} different days."))
    return ranked(out)


def groups(db):
    out = {}
    for _, v in rows(db, "select key, value from info where key like '%_groups'"):
        if v.startswith("{"): out.update(json.loads(v))
    return out
