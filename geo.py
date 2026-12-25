"""Names for coordinates, worked out on this computer: the country from Natural Earth's borders and the nearest big city."""
import json, math, unicodedata
from functools import lru_cache
from pathlib import Path
from config import local

WEB = Path(__file__).with_name("web")


@lru_cache(1)
def countries():
    """[(name, box, rings)] from the TopoJSON file the map also uses."""
    d = json.loads((WEB / "world.json").read_text("utf-8")); (sx, sy), (tx, ty) = d["transform"]["scale"], d["transform"]["translate"]; arcs, out = [], []
    for arc in d["arcs"]:
        x = y = 0; line = []
        for dx, dy in arc: x += dx; y += dy; line.append((x * sx + tx, y * sy + ty))
        arcs.append(line)
    for g in d["objects"]["countries"]["geometries"]:
        shapes = g.get("arcs", []) if g["type"] == "MultiPolygon" else [g.get("arcs", [])]
        for rings in shapes:
            r = [[p for i in ring for p in (arcs[i] if i >= 0 else arcs[~i][::-1])] for ring in rings]
            if r: xs, ys = [p[0] for p in r[0]], [p[1] for p in r[0]]; out.append((g["properties"]["name"], (min(xs), min(ys), max(xs), max(ys)), r))
    return out


def inside(x, y, ring):
    hit, (px, py) = False, ring[-1]
    for qx, qy in ring:
        if (qy > y) != (py > y) and x < (px - qx) * (y - qy) / (py - qy) + qx: hit = not hit
        px, py = qx, qy
    return hit


@lru_cache(None)
def country(lat, lng):
    for name, (a, b, c, d), rings in countries():
        if a <= lng <= c and b <= lat <= d and sum(inside(lng, lat, r) for r in rings) % 2: return name


@lru_cache(1)
def cities():
    """The big cities of the world, and the owner's own towns from local/cities.json: [["Town", latitude, longitude]]."""
    return json.loads((WEB / "cities.json").read_text("utf-8")) + list(local("cities.json"))


@lru_cache(1)
def codes(): return json.loads(Path(__file__).with_name("countries.json").read_text("utf-8"))   # two-letter codes, as logins give them


@lru_cache(None)
def code(c):
    """The country behind a two-letter code, under the name the map uses."""
    said = codes().get(c, c); plain = lambda s: "".join(x for x in unicodedata.normalize("NFD", s.lower().replace("&", "and").replace("st.", "saint")) if x.isalpha())
    return next((n for n, _, _ in countries() if plain(n) == plain(said)), said)


@lru_cache(None)
def name(lat, lng):
    """'near Paris, France', or just the country when no big city is close, or None out at sea."""
    far = lambda c: math.hypot(c[1] - lat, (c[2] - lng) * math.cos(math.radians(lat))) * 111
    near = min(cities(), key=far); where = country(lat, lng) or country(round(near[1], 2), round(near[2], 2)) if far(near) < 60 else country(lat, lng)
    return f"near {near[0]}, {where}" if far(near) < 60 and where else where


SIDES = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")


@lru_cache(None)
def spot(lat, lng, home=None):
    """'Paris', '21 km north of Paris', or the country when no big city is within 150 km. The country is added when it isn't the one given as home."""
    side = lambda c: ((lng - c[2]) * math.cos(math.radians(lat)) * 111, (lat - c[1]) * 111); c = min(cities(), key=lambda c: math.hypot(*side(c))); x, y = side(c); d = math.hypot(x, y); where = country(lat, lng) or (country(round(c[1], 2), round(c[2], 2)) if d < 60 else None)
    if d > 150 or not where: return where
    said = c[0] if d < 10 else f"{d:.0f} km {SIDES[round(math.degrees(math.atan2(x, y)) / 45) % 8]} of {c[0]}"
    return said if home in (None, where) else f"{said}, {where}"
