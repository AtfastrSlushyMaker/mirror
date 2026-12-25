"""TikTok JSON export, read straight from the zip. Not opened: autofill, wallet, shop, addresses, IP addresses, phone numbers and emails."""
import json, re
from urllib.parse import urlsplit
from config import local
from . import Box, exports, when

LABEL = "tiktok"
HOW = {"get": "One small zip that starts with TikTok_Data.", "link": "https://www.tiktok.com/setting", "wait": "A few days", "steps": ["Open Settings and privacy, Account, then Download your data.", "Choose All data, and JSON as the format.", "Come back to the same page for the file within four days, and leave the zip closed. TikTok only gives the last six months of videos."]}
LINK = re.compile(r"https://www\.tiktok(?:v)?\.com/\S+")


def find(folder): return exports(folder, r"user_data_tiktok\.json$")


def utc(s): return when(s.removesuffix(" UTC") + "+00:00") if s and s != "N/A" else None


def said(text):
    """What a message holds, and its link. Sent videos, photos and GIFs are links in the export."""
    text = text or ""; link = LINK.search(text)
    if link: return text.replace(link[0], "").strip() or "[video]", link[0]
    if text.startswith(("Camera_Image/", "Camera_Video/")): return "[photo]" if "Image" in text[:13] else "[video]", ""
    return ("[gif]" if re.match(r"\[https://media\d*\.tenor\.com", text) else text), ""


def load(path, w):
    with Box(path) as box: d = box.json("user_data_tiktok.json")

    def at(*keys):   # empty lists come as null
        x = d
        for k in keys: x = (x or {}).get(k)
        return x or []
    get = lambda x, k: x.get(k) or x.get(k.lower()) or ""   # some lists write their keys in lower case
    name = lambda x: "" if x.get("UserName") == "N/A" else x.get("UserName")
    ACT, LIKES, ME = "Your Activity", "Likes and Favorites", "Profile And Settings"
    for kind, rows in (("tiktok_watch", at(ACT, "Watch History", "VideoList")), ("video_like", at(LIKES, "Like List", "ItemFavoriteList")), ("post_saved", at(LIKES, "Favorite Videos", "FavoriteVideoList")), ("repost", at(ACT, "Reposts", "RepostList"))):
        for x in rows: w.add(LABEL, kind, utc(get(x, "Date")), "", "", get(x, "Link"))
    for x in at(ACT, "Searches", "SearchList"): w.add(LABEL, "search", utc(x["Date"]), "", x["SearchTerm"].strip())
    for x in at("Comment", "Comments", "CommentsList"): w.add(LABEL, "comment", utc(x["date"]), "", x["comment"])
    for x in at("Post", "Posts", "VideoList"): w.add(LABEL, "post", utc(x["Date"]), "", "" if x.get("Title") == "N/A" else x.get("Title"))
    for x in at(ME, "Following", "Following"): w.add(LABEL, "follow", utc(x["Date"]), name(x))
    for x in at(ME, "Follower", "FansList"): w.add(LABEL, "follower", utc(x["Date"]), name(x))
    for x in at(ACT, "Login History", "LoginHistoryList"): w.add(LABEL, "device_access", utc(x["Date"]), x.get("DeviceSystem", "").split(" ")[0].title(), "TikTok")
    for x in at(ACT, "Ads Visit History", "AdsVisitHistoryList"): w.add(LABEL, "ad_click", utc(x["CreateTime"]), urlsplit(x["AdLink"]).hostname, "" if x["AdTitle"] == "N/A" else x["AdTitle"])
    for x in at(ACT, "Mini Drama Watch History", "MiniDramaWatchHistoryData"):
        for y in x["WatchHistory"]: w.add(LABEL, "series_watch", utc(y["LastWatchedTime"]), x["CollectionName"], x["CollectionName"])
    for x in (at("TikTok Live", "Watch Live History", "WatchLiveMap") or {}).values():
        w.add(LABEL, "live_watch", utc(x["WatchTime"]))
        for c in x.get("Comments") or []:
            if c["CommentContent"]: w.add(LABEL, "live_chat", c["RawTime"], "", c["CommentContent"])
    chats(w, at(ME, "Profile Info", "ProfileMap", "userName"), at("Direct Message", "Direct Messages", "ChatHistory") or {}, at("Direct Message", "Group Chat", "GroupChat") or {})


def chats(w, me, private, groups):
    rooms, known = {}, local("people.json")
    for title, ms in private.items(): talk(w, me, title.removeprefix("Chat History with ").rstrip(":"), ms)
    for ms in groups.values():   # TikTok leaves out the group's name, so it is called after the people who wrote in it
        people = sorted(known.get(p, p) for p in {m["From"] for m in ms} - {me}); room = ", ".join(people) or "Group"; rooms[room] = people; talk(w, me, room + " (group)", ms)
    w.note(f"{LABEL}_groups", json.dumps(rooms, ensure_ascii=False))


def talk(w, me, who, ms):
    for m in reversed(ms): w.add(LABEL, "dm_sent" if m["From"] == me else "dm_received", utc(m["Date"]), who, *said(m["Content"]))   # newest first in the export
