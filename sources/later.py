"""Services Mirror can't read yet, with how to ask for them, and a look at any other file in the folder. Once a service has a file of its own here, take it out of LATER."""
import re, time
from pathlib import Path
from . import names

LATER = {
    "spotify": {"get": "One zip that starts with my_spotify_data.", "link": "https://www.spotify.com/account/privacy/", "steps": ["Sign in on Spotify's Account privacy page.", "Under Download your data, tick Extended streaming history. The normal history only covers one year.", "Press Request data, then confirm in the email Spotify sends you."], "wait": "Up to 30 days"},
}
SIGNS = (("spotify", re.compile(r"Streaming_?History.*\.json$", re.I)),)
PAGES = (("facebook", re.compile(r"(?:^|/)your_facebook_activity/.+\.html$")), ("instagram", re.compile(r"(?:^|/)your_instagram_activity/.+\.html$")), ("google", re.compile(r"/MyActivity\.html$")), ("tiktok", re.compile(r"(?:^|/)(?:user_data(?:_tiktok)?|Watch History|Browsing History)\.txt$")))
PHOTOS = (("facebook", re.compile(r"(?:^|/)your_facebook_activity/")), ("instagram", re.compile(r"(?:^|/)(?:your_instagram_activity|media/(?:posts|stories|reels|other|profile))/")))   # the parts of a big export that hold no words
PARTLY = re.compile(r"\.(?:crdownload|part|partial|download|opdownload|tmp)$", re.I)
NICE = {"google": "Google", "facebook": "Facebook", "instagram": "Instagram", "tiktok": "TikTok", "messenger": "Messenger", "x": "X", "chatgpt": "ChatGPT", "claude": "Claude", "discord": "Discord", "health": "Apple Health", "spotify": "Spotify"}
# Names each service gives its files, for saying whose download is broken when it can't be opened.
CALLED = (("google", "takeout-"), ("facebook", "facebook-"), ("instagram", "instagram-"), ("tiktok", "tiktok_data"), ("x", "twitter-"), ("claude", "conversations-"), ("discord", "package"), ("spotify", "my_spotify_data"))


def whose(path): return next((s for s, start in CALLED if Path(path).name.lower().startswith(start)), None)


def look(path):
    """(service, what is wrong, what to do) for a file no reader claims, or None when it is nobody's business."""
    path = Path(path); s = whose(path)
    if PARTLY.search(path.name): return (whose(path) or "", "wait", "Still downloading. It can be read once your browser finishes it.") if s or ".zip" in path.name.lower() else None
    if path.suffix.lower() != ".zip": return None
    inside = names(path)
    if inside is None:
        fresh = time.time() - path.stat().st_mtime < 90
        return s or "", "wait" if fresh else "broken", "Still being copied or downloaded." if fresh else "This zip can't be opened. The download was probably cut off, so download it again."
    for service, sign in SIGNS:
        if any(sign.search(n) for n in inside): return service, "later", f"This is your {NICE[service]} export. Mirror can't read {NICE[service]} yet, so keep it here for when it can."
    for service, sign in PAGES:
        if any(sign.search(n) for n in inside): return service, "format", f"This {NICE[service]} export is made to be read by people, not programs. Ask for it again and choose JSON as the format."
    if (m := next((s for s, sign in PHOTOS if any(sign.search(n) for n in inside)), None)) and not any(n.endswith(".json") for n in inside): return m, "partly", f"This part of your {NICE[m]} export only holds photos and videos. The part with the chats and posts isn't here. Download every zip on {NICE[m]}'s page."
    if any(n.startswith("Takeout/") for n in inside): return "google", "partly", "A Google export without anything Mirror reads. Tick My Activity and choose JSON for it. If your account isn't in English, switch it to English before you ask, because the files are named in your language."
    if re.search(r" ?\(\d+\)\.zip$", path.name): return s or "", "copy", "Looks like a second copy of a download. It isn't used."
    if s: return s, "partly", f"The name says {NICE[s]}, but nothing Mirror reads is inside. Check that you ticked everything when you asked for it."
    return "", "unknown", "Not an export Mirror knows. It's left alone."


def unzipped(files):
    """Unzipped exports that hold web pages instead of JSON."""
    said = {}
    for p in files:
        if p.suffix != ".html": continue
        for s, sign in PAGES:
            if m := re.search(r"/(?:your_(?:facebook|instagram)_activity|Takeout)/", p.as_posix()) if s != "tiktok" and sign.search(p.as_posix()) else None: said.setdefault(s, p.as_posix()[:m.start()])
    return [(Path(at), s, "format", f"This {NICE[s]} export is made to be read by people. Ask for it again and choose JSON.") for s, at in said.items()]
