"""Google Takeout, read straight from the zips. Not opened: contacts, account profile, payments, autofill, uploaded videos."""
import csv, io, json, re
from datetime import datetime
from pathlib import Path
from urllib.parse import unquote
from . import Box, exports, when

LABEL = "google"
HOW = {"get": "Zips of about 2 GB that end in -001, -002 and so on. A lot of photos or videos means a lot of zips.", "link": "https://takeout.google.com/", "wait": "A few minutes to a day", "steps": ["If your Google account isn't in English, set it to English first and change it back later. Mirror reads the English files.", "Press Deselect all, then tick My Activity, YouTube and YouTube Music, Maps, Google Play Store, Google Play Games Services and Fit.", "Under My Activity, open Multiple formats and change HTML to JSON. This is the step most people miss.", "Create the export. The page then lists numbered zips: download all of them."]}
CLOSED = re.compile(r"/(Contacts|Google Account|Google Pay)/|Addresses and more|/Settings\.json")
KIND = {"Search": "search", "Images": "image_search", "Video Search": "video_search", "Google Play Store": "store_search", "Maps": "map_search", "AI Mode": "ai_search", "Google Lens": "lens"}
START = (("Searched for ", None), ("Watched ", "watch"), ("Visited ", "visit"), ("Prompted ", "ai_prompt"), ("Said ", "assistant"), ("Played ", "game"), ("Directions to ", "directions"),
         ("Listened to ", "song"), ("Liked ", "video_like"), ("Disliked ", "video_dislike"), ("Subscribed to ", "subscribe"), ("Voted on ", "vote"))
POINT = re.compile(r"(-?\d+\.\d+),(-?\d+\.\d+)")
EXTRAS = re.compile(r"Google Play Store/(Installs|Purchase History|Devices)\.json$|/(Saved Places|Reviews)\.json$|/NotebookLM/.+\.json$")
PLAYED = re.compile(r"/Google Play Games Services/Games/([^/]+)/Activity\.html$"); CELL = re.compile(r"<TD>([^<]+)</TD><TD>([^<]+)</TD>", re.I)
READS = re.compile(r"/MyActivity\.json$|/(comments|live chats|playlists|Access Log Activity|Daily activity metrics)/.*\.csv$|Google Play Store/|/Google Play Games Services/|/(Saved Places|Reviews)\.json$|/NotebookLM/.+\.json$")
ROBOT = re.compile(r"-site:youtube\.com", re.I)


def find(folder): return exports(folder, "Takeout.*(?:" + READS.pattern + ")", "Takeout/", "all")   # an export of Maps and one of YouTube belong together


def check(export):
    """What this export is missing, in plain words, or None."""
    parts = {}
    for p in export.parts:
        if m := re.fullmatch(r"(takeout-.+-\d+)-(\d{3})(?: ?\(\d+\))?(?:\.zip)?", p.name): parts.setdefault(m[1], set()).add(int(m[2]))
    gone = [f"{start}-{i:03}.zip" for start, have in sorted(parts.items()) for i in range(1, max(have)) if i not in have]
    if gone: return f"{', '.join(gone[:3])}{' and more' if len(gone) > 3 else ''} {'is' if len(gone) == 1 else 'are'} missing, so part of your history would be left out. Download it from the same Google page."
    inside = [n for p in export.parts for n in export.inside[p]]
    if any(n.endswith("/MyActivity.html") for n in inside) and not any(n.endswith("/MyActivity.json") for n in inside): return "My Activity came as HTML, so searches, videos and Maps are left out. Ask for it again and choose JSON under Multiple formats."


def activity(w, product, rows, step=lambda part: None):
    seen = set()
    for i, x in enumerate(rows):
        if i % 2000 == 0: step(i / len(rows))
        same = (x.get("time"), x.get("title"), x.get("titleUrl"))   # Takeout repeats some rows word for word
        if same in seen: continue
        seen.add(same)
        title, kind = x.get("title", ""), None
        for start, k in START:
            if title.startswith(start):
                title, kind = title[len(start):], k or KIND.get(product, "other_search"); break
        if kind == "watch" and product != "YouTube": kind = "visit"   # a video opened from search results, on any site
        if kind == "watch" and any("Ads" in d.get("name", "") for d in x.get("details", [])): kind = "video_ad"
        if kind == "search" and ROBOT.search(title): kind = "auto_search"
        if product == "Google Lens": kind = "lens"
        if product == "Images" and x.get("title", "").startswith("Viewed"): kind = "image_view"
        if kind is None: kind = "feed_cards" if product == "Discover" else "map_view" if product == "Maps" else "other"
        who = (x.get("subtitles") or [{}])[0].get("name", "") if product == "YouTube" else title if kind in ("game", "directions") else x.get("description", "") if kind == "song" else product if kind == "other" else ""
        rec = w.add(LABEL, kind, when(x["time"]), who, title, x.get("titleUrl", ""))
        for l in x.get("locationInfos", [])[:1]:
            at, src = POINT.search(unquote(l.get("url", ""))), l.get("source", "")
            if at: w.place(rec, at[1], at[2], "home" if "Home" in src else "work" if "Work" in src else "device" if "device" in src else "guess")
        at = product == "Maps" and re.search(r"@(-?\d+\.\d+),(-?\d+\.\d+)", unquote(x.get("titleUrl", "")))
        if at: w.place(rec, at[1], at[2], "looked", title if kind == "map_search" else who)


def extras(w, name, d):
    """Small files outside My Activity."""
    if name.endswith("Installs.json"):
        for i in (x["install"] for x in d): w.add(LABEL, "install", when(i["firstInstallationTime"]), i.get("deviceAttribute", {}).get("deviceDisplayName"), i.get("doc", {}).get("title"))
    elif name.endswith("Purchase History.json"):
        for i in (x["purchaseHistory"] for x in d): w.add(LABEL, "purchase", when(i["purchaseTime"]), i.get("invoicePrice"), i.get("doc", {}).get("title"))
    elif name.endswith("Google Play Store/Devices.json"):
        for i in (x["device"] for x in d): w.add(LABEL, "device", when(i["deviceRegistrationTime"]), i["mostRecentData"].get("manufacturer"), i["mostRecentData"].get("deviceName") or i["mostRecentData"].get("modelName"))
    elif name.endswith(("Saved Places.json", "Reviews.json")):
        for i in d.get("features", []):
            p = i["properties"]; at = p.get("location", {}).get("name") or p.get("location", {}).get("address"); lng, lat = i["geometry"]["coordinates"]
            w.place(w.add(LABEL, "place_saved" if "Saved" in name else "place_review", when(p["date"]), "", at), lat, lng, "saved", at)
    elif "/NotebookLM/" in name and isinstance(d, dict) and d.get("title") and (d.get("metadata") or {}).get("createTime"):
        w.add(LABEL, "notebook", when(d["metadata"]["createTime"]), name.split("/NotebookLM/")[1].split("/")[0], d["title"])


def words(s): return "".join(re.findall(r'"text":"((?:[^"\\]|\\.)*)"', s)).replace('\\"', '"').replace("\\n", "\n") or s


def table(w, name, text):
    rows = list(csv.DictReader(io.StringIO(text)))
    get = lambda r, *keys: next((v for k, v in r.items() if k and v and any(x in k for x in keys)), "")
    if "/comments/" in name or "/live chats/" in name:
        for r in rows:
            t = get(r, "Create Timestamp", "Timestamp")
            if t: w.add(LABEL, "comment" if "/comments/" in name else "live_chat", when(t), "", words(get(r, "Comment Text", "Live Chat Text", "Text", "text")))
    elif "Access Log Activity/Activities" in name:
        for r in rows:   # which device and app, never the IP address
            os = re.search(r"Os : (\w+?)(_OS)?\.", r.get("User Agent String") or ""); w.add(LABEL, "device_access", when(r["Activity Timestamp"]), os[1].title() if os else "Other", r.get("Product Name"))
    elif "/playlists/" in name and name.endswith("-videos.csv"):
        for r in rows:
            if get(r, "Creation Timestamp"): w.add(LABEL, "playlist_add", when(get(r, "Creation Timestamp")), name.rsplit("/", 1)[1][:-11], "", "https://www.youtube.com/watch?v=" + get(r, "Video ID"))
    elif name.endswith("Daily activity metrics/Daily activity metrics.csv"):
        for r in rows:
            for col, key in (("Step count", "steps"), ("Move Minutes", "move minutes"), ("Distance", "metres walked"), ("Average weight", "weight")):
                v = get(r, col)
                if v and r.get("Date"): w.measure(LABEL, r["Date"], key, v)


def played(name, page):
    """One phone game: name, first day, last day, achievements. The client numbers in the file are left out."""
    d = dict(CELL.findall(page)); a, b = d.get("Time First Played"), d.get("Time Last Played")
    return [name, *(datetime.fromtimestamp(when(x)).strftime("%Y-%m-%d") for x in (a, b)), int(d.get("Total number of achievements unlocked") or 0)] if a and b else None


def load(path, w):
    games = []
    with Box(path) as box:   # a file that is in two exports comes from the newer one
        todo = sorted(n for n in box.where if not CLOSED.search(n) and READS.search(n)); size = {n: box.size(n) for n in todo}; total, done = sum(size.values()), 0
        for n in todo:
            m = re.search(r"/My Activity/([^/]+)/MyActivity\.json$", n)
            if m: activity(w, m[1], box.json(n), lambda part: w.step(done + part * size[n], total))
            elif n.endswith(".csv") and re.search(r"/(comments|live chats|playlists|Access Log Activity|Daily activity metrics)/", n): table(w, n, box.read(n).decode("utf-8-sig", "replace"))
            elif EXTRAS.search(n): extras(w, n, box.json(n))
            elif g := PLAYED.search(n):
                if row := played(g[1], box.read(n).decode("utf-8", "replace")): games.append(row)
            done += size[n]; w.step(done, total)
    w.note(f"{LABEL}_games", json.dumps(sorted(games, key=lambda g: g[1]), ensure_ascii=False))
