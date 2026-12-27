"""Shared by every page."""
import re
from functools import lru_cache
from time import localtime

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
GROUPS = {"year": "year", "month": "month", "hour": "hour", "weekday": "wd", "source": "source", "kind": "kind", "who": "who", "text": "lower(trim(text))", "topic": "topic"}

# What the owner did, on any service. Everything else was shown or sent to them, or happened on its own. A new kind of action goes here.
DONE = ("search", "image_search", "image_view", "video_search", "ai_search", "ai_prompt", "assistant", "map_search", "store_search", "profile_search", "lens", "visit", "watch", "song", "game", "directions", "install", "purchase", "notebook",
        "dm_sent", "chat_sent", "server_message", "bot_command", "call", "voice_chat", "server_join", "server_leave", "reaction", "comment", "live_chat", "comment_like", "post_like", "post_saved", "story_like", "story_post", "story_answer", "instant", "video_like", "video_dislike", "vote", "subscribe", "playlist_add", "follow", "unfollow", "profile_change", "place_saved", "place_review", "ad_click", "live_watch", "series_watch", "post", "repost", "workout", "listen", "podcast")
AWAKE = DONE + ("tiktok_watch",)   # signs of being awake: a TikTok only makes way for the next one when it is swiped
HAND = "not (kind in ('listen','podcast') and id in (select rec from play where picked is not 1))"   # leaves out what came on by itself after the last song: it plays on while its owner sleeps
NOBODY = ("", "Unknown Discord user", "Notes to self", "Facebook user", "Instagram User", "Instagram user")   # deleted accounts share one name, so they are not one person
BEEN = ("device", "home", "work", "guess")   # places the owner was at, not places looked at on a map


@lru_cache(None)
def offset(quarter): return localtime(quarter * 900).tm_gmtoff   # clocks only ever change on a quarter of an hour


def local(ts): return ts + offset(ts // 900)   # seconds on this computer's clock


def rows(db, sql, *p): return [tuple(r) for r in db.execute(sql, p)]


def clock(h):
    h = round(h * 60) % 1440
    return f"{h // 60:02}:{h % 60:02}"


def filters(a):
    w, p = "1=1", []
    for k, test in (("source", "source=?"), ("kind", "kind=?"), ("from", "day>=?"), ("to", "day<=?"), ("day", "day=?"), ("who", "who=?"), ("hour", "hour=?"), ("wd", "wd=?"), ("topic", "id in (select rec from topic where topic=?)")):
        if a.get(k): w += " and " + test; p.append(a[k])
    if a.get("url"): w += " and instr(url, ?)"; p.append(a["url"])
    if a.get("night"): w += " and hour<5"
    if a.get("lat") and a.get("lng"): w += " and id in (select rec from place where abs(lat-?)<=? and abs(lng-?)<=?)"; r = float(a.get("reach") or .02); p += [float(a["lat"]), r, float(a["lng"]), r]
    if a.get("q"):
        w += " and (text like ? escape '\\' or who like ? escape '\\')"
        p += ["%" + re.sub(r"([\\%_])", r"\\\1", a["q"]) + "%"] * 2
    return w, p
