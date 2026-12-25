"""Four invented people whose lives have little in common, to check that Mirror looks different for each of them. python tests/people.py FOLDER writes one database each."""
import random, sys
from datetime import datetime, timedelta
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent.parent))
import store
from topics import topics


def days(first, last):
    d, end = datetime.fromisoformat(first), datetime.fromisoformat(last)
    while d <= end: yield d; d += timedelta(1)


def talker(w, r):
    """Two and a half years of chats, one very close friend, one who faded, a busy group. Hardly looks anything up."""
    say = ["on my way", "haha", "did you see that", "call me", "love that", "where are you", "ok", "no way", "tell me everything", "goodnight"]
    for d in days("2022-06-01", "2024-12-10"):
        age = (d - datetime(2022, 6, 1)).days
        for who, often, until in (("Ilse Varga", .9, 9999), ("Tariq Bloom", .5, 420), ("Wren Solis", .35, 9999), ("Aunt Petra", .12, 9999), ("Climbing crew (group)", .4, 9999)):
            if age > until or r.random() > often: continue
            t = int((d + timedelta(hours=r.uniform(8, 22))).timestamp())
            for _ in range(r.randint(4, 30)):
                t += r.randint(5, 200); mine = r.random() < (.62 if who == "Tariq Bloom" else .48); m = w.add("messenger" if who != "Wren Solis" else "instagram", "dm_sent" if mine else "dm_received", t, who, r.choice(say))
                if who.endswith("(group)") and not mine: w.voice(m, r.choice(["Ilse Varga", "Wren Solis", "Jory Finch"]))
                if not mine and r.random() < .1: w.add("messenger", "reaction", t + 4, who, r.choice("❤😂"))
        if r.random() < .5: w.add("instagram", "post_like", int((d + timedelta(hours=21)).timestamp()), r.choice(["ridge.runners", "ceramic.days", "ilsevarga"]), r.choice(["new route up on the wall", "glaze test", "sunset"]))
    w.note("messenger_me", "Nadia Orlov")


def player(w, r):
    """Nights on Discord and YouTube, one game that takes over from another, no messages to anyone by name."""
    for d in days("2023-01-05", "2025-03-01"):
        age = (d - datetime(2023, 1, 5)).days; game = "Stellar Drift" if r.random() < min(.9, age / 500) else "Mudlark"
        for _ in range(r.randint(0, 2)):
            t = int((d + timedelta(hours=r.uniform(21, 27))).timestamp()); long = r.randint(30, 220); w.add("discord", "game", t, game, f"{long} min"); w.measure("discord", f"{d:%Y-%m-%d}", "minutes playing", long)
            if r.random() < .5: w.add("discord", "voice_chat", t + 60, "Night Shift", f"{long - 10} min, up to 4 people")
            for _ in range(r.randint(0, 9)): w.add("discord", "server_message", t + r.randint(60, 5000), "Night Shift", r.choice(["one more", "gg", "push now", "lag again"]))
        for _ in range(r.randint(1, 8)): w.add("google", "watch", int((d + timedelta(hours=r.uniform(22, 28))).timestamp()), r.choice(["Patchnotes Pat", "Orbital Guides", "Slow Lore"]), f"{game} {r.choice(['boss guide', 'best loadout', 'story explained', 'speedrun game'])} {r.randint(1, 90)}")
        if r.random() < .4: w.add("google", "search", int((d + timedelta(hours=23)).timestamp()), "", f"{game.lower()} {r.choice(['map', 'crash on start', 'game wiki'])}")


def traveller(w, r):
    """Eight years of searches, recipes, gardens and trips. No chats, no games."""
    trips = [("2018-05-10", 12, 41.15, -8.61), ("2019-09-01", 20, 35.01, 135.77), ("2022-04-03", 9, 64.15, -21.94), ("2024-10-12", 16, -13.53, -71.97)]
    for d in days("2017-02-01", "2025-01-20"):
        away = next(((y, x) for s, n, y, x in trips if 0 <= (d - datetime.fromisoformat(s)).days < n), None); y, x = away or (51.05, 3.72)
        for _ in range(r.randint(0, 5)):
            rec = w.add("google", "search", int((d + timedelta(hours=r.uniform(6, 20))).timestamp()), "", r.choice(["sourdough recipe rye", "when to prune roses garden", "seed potatoes garden", "slow cooked lamb recipe", "train to ghent", "compost garden smell", "cardamom buns recipe", "museum opening hours"] + (["hotel breakfast", "old town walking map", "flights home"] if away else [])))
            if r.random() < .6: w.place(rec, y + r.gauss(0, .01), x + r.gauss(0, .015), "device")
        w.measure("google", f"{d:%Y-%m-%d}", "steps", max(500, r.gauss(14000 if away else 7000, 2000)))


def newcomer(w, r):
    """Six weeks with an AI assistant and nothing else."""
    for d in days("2025-01-02", "2025-02-14"):
        for i in range(r.randint(0, 9)): w.add("chatgpt", "ai_prompt", int((d + timedelta(hours=r.uniform(9, 18))).timestamp()), r.choice(["Thesis", "Spanish practice", "Statistics"]), r.choice(["explain p values simply", "correct my spanish essay", "rewrite this paragraph for my thesis", "what is a confidence interval", "conjugate tener in the past", "shorten this thesis abstract"]))


PEOPLE = {f.__name__: f for f in (talker, player, traveller, newcomer)}


def make(name, path):
    w = store.Writer(path, topics); PEOPLE[name](w, random.Random(5)); w.finish(); return path


if __name__ == "__main__":
    for name in PEOPLE: print(make(name, Path(sys.argv[1]) / f"{name}.db"))
