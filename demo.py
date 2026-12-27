"""An invented person with an invented life, so Mirror can be tried, tested and shown without anyone's data. Same seed, same life."""
import json, random
from datetime import datetime, timedelta
from pathlib import Path
from store import Writer, read
from topics import topics

FRIENDS = {"Noor Haddix": (900, "best"), "Theo Marlowe": (620, "rival"), "Priya Lindqvist": (430, "warm"), "Mama": (260, "family"), "Oskar Fenwick": (340, "drift"), "Dana Brook": (200, "harsh"), "Yuki Arden": (150, "plain"), "Leo Castellan": (120, "plain")}
SAY = {"best": ["on my way", "haha that is so you", "did you eat", "come over tonight", "lol yes", "i was thinking the same"], "rival": ["1v1 tonight", "you lost again haha", "rematch now", "ez", "we won and you know it lol", "noob haha"], "warm": ["thank you so much", "proud of you", "miss you", "good night", "how was the interview"],
       "family": ["yes mama", "ok mama", "i ate mama", "mama where are the keys", "home at eight"], "drift": ["long time", "you around", "we should meet", "haha ok"], "harsh": ["you are so stupid", "shut up", "whatever", "leave it", "fine"], "plain": ["ok", "see you there", "what time", "sounds good"]}
YEARS = {2021: ["minecraft house ideas", "how to draw hands", "guitar chords for beginners", "naruto filler list", "pancake recipe"], 2022: ["guitar chords wonderwall", "fl studio tutorial", "type beat bpm", "one piece watch order", "cheap laptop for music"],
         2023: ["python for beginners", "why is my python loop slow", "chatgpt login", "internship cv example", "gym push workout"], 2024: ["react vs svelte", "github actions docker", "world cup final date", "kubernetes explained", "is oat milk healthy"], 2025: ["linux dual boot", "ai agents explained", "iphone battery health", "marathon training plan", "used car price"]}
CHANNELS = {"Loop Garden": "python tutorial in one hour", "Kitchen Atlas": "cooking a pizza recipe at home", "Quiet Physics": "why black holes evaporate", "Goalmouth": "football highlights of the week", "Six String Barn": "fingerstyle guitar chords lesson", "Panel Break": "this anime scene explained", "Frame Skip": "the hardest games ever made"}
SONGS = [("The Paper Lanterns", "Harbour Lights"), ("Mira Sol", "Slow Orbit"), ("Copper Tide", "Seven Doors Down"), ("Ana Velde", "Northbound Again")]
ALBUM = {"The Paper Lanterns": ["Harbour Lights", "Low Tide Radio", "Glass Ferry"], "Mira Sol": ["Slow Orbit", "Velvet Static", "Half Past Blue"], "Copper Tide": ["Seven Doors Down", "Rust and Honey", "Long Way Up"], "Ana Velde": ["Northbound Again", "Winter Keys"], "Night Kiosk": ["Neon Laundry", "Last Bus Home", "Vending Machine"], "Saltwater Choir": ["Undertow", "Gull Song"], "Pixel Orchard": ["Boss Room", "Save Point", "Extra Life"], "Juno Park": ["Paper Planes at Noon", "Cherry Cola Sky"]}   # what they play on Spotify
CITY = (45.76, 4.84)   # Lyon


def fill(path):
    if Path(path).is_file():
        db = read(path); used = db.execute("select 1 from rec limit 1").fetchone(); db.close()
        if used: raise SystemExit("This database already has data, so nothing was changed.")
    r, w = random.Random(7), Writer(path, topics); day, end = datetime(2021, 1, 4), datetime(2025, 12, 20)
    print("google     making up a life", flush=True)
    while day < end:
        age = (day - datetime(2021, 1, 4)).days; words = YEARS[day.year]; wake = 9 if day.weekday() < 5 else 11; late = 23.3 + 1.6 * r.random() + (1.2 if day.weekday() in (4, 5) else 0)
        at = lambda a, b: int((day + timedelta(hours=r.uniform(a, b))).timestamp())
        for _ in range(r.randint(3, 9)):
            t = at(wake, late); q = r.choice(words) if r.random() < .5 else r.choice(sum(YEARS.values(), [])) if r.random() < .2 else f"{r.choice(words).split()[0]} {r.choice(['meaning', 'near me', 'price', 'review', 'online'])}"
            rec = w.add("google", "search", t, "", q)
            if r.random() < .3: away = 300 < age < 312 or 1300 < age < 1306; base = ((41.39, 2.17) if age < 400 else (59.33, 18.07)) if away else CITY; w.place(rec, base[0] + r.gauss(0, .02), base[1] + r.gauss(0, .03), "device")
            if r.random() < .3: c = r.choice(list(CHANNELS)); w.add("google", "watch", t + r.randint(40, 900), c, CHANNELS[c])
        for _ in range(int(r.expovariate(1 / (14 if day.year == 2023 else 6)))): c = r.choice(list(CHANNELS)); w.add("google", "watch", at(18, late), c, f"{CHANNELS[c]}, part {r.randint(1, 60)}")
        if day.year >= 2023:
            for _ in range(r.randint(0, 2 + 3 * (day.year - 2023))): w.add("claude", "ai_prompt", at(10, late), "Side project", r.choice(["explain this python error", "review my cv for an internship", "plan a week of running", "write a docker file for this app"]))
        if r.random() < .06: w.add("google", "song", at(17, late), *(r.choice(SONGS) if r.random() < .7 else ("", "unrecognized song")))
        if r.random() < .02: s = r.choice(SONGS); w.add("google", "watch", at(18, late), "Music", f"{s[0]} - {s[1]}")
        if age < 700 and r.random() < .3: w.add("google", "watch", at(18, late), "Night Rails", f"old train lines, part {age}")
        if r.random() < .1: w.add("google", "game", at(17, 22), r.choice(["Minecraft", "Clash Royale", "Chess"]), "")
        for who, (n, how) in FRIENDS.items():
            if how == "drift" and age > 900 or r.random() > n / 1100: continue
            t = at(15, late)
            for i in range(r.randint(3, 12)):
                sent = r.random() < .5; t += r.randint(5, 240); w.add("messenger" if n > 300 else "instagram", "dm_sent" if sent else "dm_received", t, who, r.choice(SAY[how]))
                if not sent and r.random() < .06: w.add("messenger" if n > 300 else "instagram", "reaction", t, who, r.choice("❤😂😮"))
        for _ in range(r.randint(0, 4)): w.add("instagram", "post_like", at(12, late), r.choice(["studio.moss", "trailnotes", "goalmouth", "tinykitchens", "synth.shed"]), r.choice(["new recipe up", "football season is back", "live at the gym", "guitar chords for tonight", "python tip of the day"]), f"https://example.test/p/{r.randint(1, 9999)}/")
        w.measure("google", f"{day:%Y-%m-%d}", "steps", max(300, r.gauss(6500, 2600))); day += timedelta(1)
    for i in range(1400):   # the last month of reels
        t = int((end - timedelta(days=r.randint(1, 29))).replace(hour=r.choice([13, 18, 21, 22, 23])).timestamp()) + r.randint(0, 2400); url = f"https://example.test/reel/r{i}/"; text = r.choice(["football skills", "gym motivation", "ai is wild", "easy pizza recipe", "guitar chords", "car drifting", "anime edit"])
        w.add("instagram", "reel_shown", t, "", text, url)
        if r.random() < (.16 if "guitar" in text or "recipe" in text else .05): w.add("instagram", "post_like", t + 5, "studio.moss", text, url)
    for lat, lng, name in ((48.86, 2.35, "Paris"), (35.68, 139.69, "Tokyo"), (64.15, -21.94, "Reykjavik"), (45.44, 12.32, "Venice")): w.place(w.add("google", "map_search", int(end.timestamp()) - 86400 * 40, "", name), lat, lng, "looked", name)
    for c in [*CHANNELS][:4] + ["Unopened Letters", "Dust and Dials"]: w.add("google", "subscribe", int(datetime(2021, 3, 1).timestamp()), "", c)
    for i, who in enumerate([*FRIENDS][:3]): w.add("instagram", "follow", int(datetime(2020, 12, 20 + i).timestamp()), who)
    w.note("google_games", json.dumps([["Tile Harbor", "2021-02-03", "2021-02-03", 0], ["Marble Maze", "2021-06-11", "2022-03-02", 4], ["Chess", "2021-01-09", "2025-11-20", 12]]))
    crew = {"Sunday football (group)": (["Noor Haddix", "Theo Marlowe", "Oskar Fenwick"], 60, ["who is in goal", "pitch is booked", "i scored twice", "theo missed an open goal", "rain again", "bring the ball"]), "Band practice (group)": (["Noor Haddix", "Priya Lindqvist", "Yuki Arden"], 35, ["new riff", "drums are too loud", "same time thursday", "who has the amp", "that take was perfect"]), "Football and food (group)": (["Noor Haddix", "Theo Marlowe", "Oskar Fenwick", "Dana Brook"], 25, ["pizza or tacos", "table for five", "dana is late", "never again that place"])}
    for g, (who, n, lines) in crew.items():
        for _ in range(n):
            t = int((datetime(2021, 3, 1) + timedelta(days=r.randint(0, 1500), hours=r.uniform(17, 22))).timestamp())
            for i in range(r.randint(4, 14)):
                by = r.choices(["", *who], [3, 5, *[2] * (len(who) - 1)])[0]; t += r.randint(8, 400); m = w.add("messenger", "dm_received" if by else "dm_sent", t, g, r.choice(lines))
                if by: w.voice(m, by)
                for fan in who:
                    if fan != by and r.random() < (.3 if fan == "Theo Marlowe" and not by else .06): w.voice(w.add("messenger", "reaction_got", t + 3, g, "😆"), fan, m)
                if by and r.random() < .12: w.voice(w.add("messenger", "reaction", t + 3, g, "😆"), by, m)
    for who in [*FRIENDS][:5]:
        for _ in range(r.randint(4, 30)): w.add("messenger", *r.choice([("call",)] * 3 + [("call_missed",)]), int((datetime(2021, 6, 1) + timedelta(days=r.randint(0, 1600), hours=r.uniform(18, 23))).timestamp()), who, f"{r.randint(1, 70)} min")
    for i, who in enumerate([*FRIENDS, *"Ines Halvard,Marco Bright,Sofie Lund,Jonah Reed,Ava Calder,Tomas Vieira".split(",")]): w.add("facebook", "friend", int(datetime(2021, 1 + i % 12, 3 + i).timestamp()), who)
    for i in range(60): w.add("facebook", "post_like", int((datetime(2021, 2, 1) + timedelta(days=i * 25, hours=20)).timestamp()), r.choice([*FRIENDS]), r.choice("👍❤😆"))
    games, day = ["Minecraft", "Rocket League", "Stardew Valley", "Hades", "Chess Royale", "Tiny Rally"], {"minutes playing": {}, "minutes in voice": {}}   # Discord: evenings with a game, some of them in a call
    for i in range(520):
        d = datetime(2021, 9, 1, 19) + timedelta(days=i * 3, minutes=r.randrange(240)); game = games[min(5, int(r.random() ** 2 * 6))]; long = 25 + int(r.random() ** 2 * 190); t = int(d.timestamp()); key = d.date().isoformat()
        w.add("discord", "game", t, game, f"{long} min"); day["minutes playing"][key] = min(long, 1440 - d.hour * 60 - d.minute)
        if game != "Stardew Valley" and r.random() < .6: w.add("discord", "voice_chat", t + 120, "Friday Crew", f"{long - 5} min, up to {r.randrange(2, 6)} people"); day["minutes in voice"][key] = min(long - 5, 1438 - d.hour * 60 - d.minute)
        for _ in range(r.randrange(6)): w.add("discord", "server_message", t + r.randrange(3600), "Friday Crew", r.choice(["one more", "gg", "who is on tonight", "brb food", "nice one"]))
        if i % 4 == 0: w.add("discord", "chat_sent", t - 900, r.choice([*FRIENDS]), r.choice(["you on?", "ten minutes", "send the link"]))
    for name, by in day.items():
        for d, m in by.items(): w.measure("discord", d, name, m)
    w.note("discord_servers", '["Friday Crew", "Map Nerds"]'); w.note("discord_friends", 9)
    for i, page in enumerate(("Lyon Night Market", "Harbour Lights", "Trail Runners", "Old Maps Club")): w.add("facebook", "page_like", int(datetime(2021, 2 + i, 9).timestamp()), page)
    for i in range(160): d = datetime(2021, 1, 9, 20) + timedelta(days=i * 11); w.add("facebook", "device_access", int(d.timestamp()), "Lyon", "FR")
    for year in (2022, 2024):   # the same island twice, in the same month
        for i in range(8): w.add("facebook", "device_access", int(datetime(year, 9, 12 + i, 20).timestamp()), "Reykjavik", "IS")
    for i, (d, lat, lng, name) in enumerate([(datetime(2022, 8, 1), 64.15, -21.94, "Harbour hostel Reykjavik")] * 3 + [(datetime(2023, 1, 5), 45.77, 4.83, "Corner bakery")] * 12 + [(datetime(2023, 2, 5), -33.86, 151.21, "Opera House")]): w.place(w.add("google", "map_search", int((d + timedelta(days=i * 9)).timestamp()), "", name), lat, lng, "looked", name)
    for i in range(40): w.add("messenger", "dm_sent", int((datetime(2022, 3, 1) + timedelta(days=i * 21, hours=20)).timestamp()), "Priya Lindqvist", r.choice(["one day japan", "we should see japan", "norway in winter"]))
    h, rings = random.Random(11), []   # Apple Health: a Watch since 2023, a run now and then and football on Sundays
    for i in range(1080):
        d = datetime(2023, 1, 2) + timedelta(days=i); key = f"{d:%Y-%m-%d}"; sport = ("Soccer", 88, 6.1, 18) if d.weekday() == 6 and h.random() < .7 else ("Running", h.randint(22, 55), 0, 7) if h.random() < .16 else ("Cycling", h.randint(35, 120), 0, 17) if h.random() < .05 else None; sport = sport if not 570 < i < 580 else None; long = sport[1] if sport else 0
        if sport: far = sport[2] or long * (.17 if sport[0] == "Running" else .33); w.place(w.add("health", "workout", int((d + timedelta(hours=sport[3], minutes=h.randint(0, 50))).timestamp()), sport[0], f"{long} min, {far:.1f} km"), CITY[0] + h.gauss(0, .015), CITY[1] + h.gauss(0, .02), "device")
        if h.random() < .93: up = max(0, round(h.gauss(24, 13))) + long; rings.append([key, round(max(60, h.gauss(360, 110)) + 7 * long), 450, up, 30, min(16, max(3, round(h.gauss(11, 2.5)))), 12]); w.measure("health", key, "minutes of exercise", up); w.measure("health", key, "metres walked", round(max(400, h.gauss(4600, 1700))))
    s = random.Random(19); start = datetime(2021, 9, 1)   # Spotify: tastes that come and go, one song on repeat, and Night Kiosk late in the evening
    for i in range((end - start).days):
        d = start + timedelta(days=i); year = i / 365
        if s.random() < .3: continue
        love = {"The Paper Lanterns": 5, "Mira Sol": 1 + 2 * year, "Copper Tide": 7 if year < 1.6 else 0, "Ana Velde": 2, "Saltwater Choir": .8, "Pixel Orchard": 5 if 1.2 < year < 2.8 else .4, "Juno Park": 4 if year > 2.5 else 0}; late = s.random() < .3; t = int((d + timedelta(hours=s.uniform(22.5, 24.8) if late else s.uniform(8, 20))).timestamp()); on = s.choice(["iPhone or iPad", "iPhone or iPad", "Windows"]) if year > 1 else "Android"; heard = 0
        for _ in range(s.randint(3, 22)):
            who = "Night Kiosk" if late and s.random() < .5 else s.choices([*love], [*love.values()])[0]; song = "Glass Ferry" if 800 < i < 812 and s.random() < .5 else s.choice(ALBUM[who]); who = "The Paper Lanterns" if song == "Glass Ferry" else who
            if s.random() < .25: w.add("spotify", "song_skipped", t, who, song); t += s.randint(3, 28); continue
            long, full = s.randint(150, 260), s.random() < .8; long = long if full else s.randint(35, 140); w.play(w.add("spotify", "listen", t, who, song), long, who, s.random() < .35, full, s.random() < .5, on, "IS" if (d.year, d.month) in ((2022, 9), (2024, 9)) and 12 <= d.day < 20 else "FR"); heard += long; t += long + s.randint(0, 5)
        if heard: w.measure("spotify", f"{d:%Y-%m-%d}", "minutes of music", round(heard / 60, 1))
    w.note("health_rings", json.dumps(rings)); w.note("demo", 1); w.note("messenger_me", "Robin Vale"); w.note("messenger_groups", json.dumps({"Sunday football": ["Noor Haddix", "Theo Marlowe", "Oskar Fenwick"], "Band practice": ["Noor Haddix", "Priya Lindqvist", "Yuki Arden"]}))
    w.note("instagram_labels", json.dumps(["Frequent travelers", "Interested in guitars", "New smartphone"])); w.note("instagram_advertisers", json.dumps(["Northwind Shoes", "Tiny Synth Co.", "Example Bank"])); w.note("instagram_places", json.dumps(["Lyon, France"]))
    n = w.n; w.finish(); print(f"Done: {n:,} made-up records")
