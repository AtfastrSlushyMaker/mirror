"""Every page is a function(db, args) -> dict, where db comes from store.read. To add one, write it here and add it to web/pages.js."""
from .discord import discord
from .connect import connect, trails
from .evolution import evolution
from .explore import days, explore, options, records
from .fun import algorithm, scrolling, wrapped
from .graph import graph
from .groups import facebook, groups
from .habits import links, rhythm
from .home import home
from .interests import drift, eras
from .joined import chapters, kinds, passed, reflexes
from .across import asking, taste
from .body import body
from .health import health
from .life import people
from .meanwhile import meanwhile
from .fitness import fitness
from .music import spotify
from .pictures import photos, pictures
from .profile import profile
from .relations import relations
from .services import chatgpt, claude, google, instagram, messenger, tiktok, x
from .signals import attention, companies, curious, sleep
from .story import day, life, places
from .travel import travel
from .watched import channels, games, songs

PAGES = {"home": home, "chapters": chapters, "reflexes": reflexes, "kinds": kinds, "meanwhile": meanwhile, "fitness": fitness, "health": health, "passed": passed, "travel": travel, "groups": groups, "facebook": facebook, "discord": discord, "games": games, "channels": channels, "songs": songs, "asking": asking, "taste": taste, "graph": graph, "wrapped": wrapped, "scrolling": scrolling, "algorithm": algorithm, "relations": relations, "sleep": sleep, "attention": attention, "curious": curious, "companies": companies, "life": life, "day": day, "photos": photos, "pictures": pictures, "connect": connect, "trails": lambda db, a: {"trails": trails(db, a, 24)}, "places": places, "options": options, "profile": profile, "evolution": evolution, "explore": explore, "days": days, "drift": drift, "eras": eras, "rhythm": rhythm, "links": links, "people": people, "body": body, "records": records, "tiktok": tiktok, "x": x, "chatgpt": chatgpt, "claude": claude, "google": google, "instagram": instagram, "messenger": messenger, "spotify": spotify}
