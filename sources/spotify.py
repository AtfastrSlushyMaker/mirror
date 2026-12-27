"""Spotify streaming history, read straight from the zip. Only the files with plays are opened, and from each play never the username or the IP address. Payments, profile, identity and inferences stay closed."""
from datetime import datetime
from . import Box, exports, when

LABEL = "spotify"
HOW = {"get": "One zip that starts with my_spotify_data.", "link": "https://www.spotify.com/account/privacy/", "wait": "Up to 30 days",
       "steps": ["Sign in on Spotify's Account privacy page.", "Under Download your data, tick Extended streaming history. The normal history only covers one year and says less about each song.", "Press Request data, then confirm in the email Spotify sends you.", "Download the zip when the second email comes, and leave it closed."]}
LONG = r"(?:Streaming_History_(?:Audio|Video)_[\w-]+|endsong_\d+)\.json"   # the extended history, and what it was called before 2023
YEAR = r"StreamingHistory(?:_?\w+?)?_?\d+\.json"                              # the normal one: only an end time, a name and a length
HEARD = 30             # seconds Spotify itself needs to count a song as played. A song dragged to its end is over in two and still says it was finished
HAND = {"clickrow", "playbtn", "fwdbtn", "backbtn", "remote", "uriopen", "click-row"}   # starts that took a tap. After trackdone the next song came by itself
CUT = {"endplay", "fwdbtn", "backbtn", "clickrow", "click-row", "remote"}               # ends that took one
BREAK = 600            # when the export doesn't say how a song began, the first one after ten minutes of silence was started by hand, and nothing is said about the rest
PAUSED = 6 * 3600      # a play that was paused ends when it is closed, sometimes hours later. The other clock in the file says when it began


def find(folder): return exports(folder, rf"(?:{LONG}|{YEAR})$", how="all")


def device(p):
    p = (p or "").lower()
    for name, signs in (("Watch", ("wear", "watch")), ("Browser", ("web_player", "webplayer")), ("PlayStation", ("playstation", "scei", "ps4", "ps5")), ("Xbox", ("xbox",)), ("TV", ("tizen", "android_tv", "webos", "roku", "_tv", "tvos", "chromecast", "cast")), ("Speaker", ("sonos", "alexa", "amazon", "google_home", "speaker")), ("Car", ("carplay", "android auto", "car_")),
                        ("iPhone or iPad", ("ios", "iphone", "ipad")), ("Tablet", ("android-tablet",)), ("Android", ("android",)), ("Windows", ("windows",)), ("Mac", ("osx", "os x", "macos")), ("Linux", ("linux",))):
        if any(s in p for s in signs): return name
    return ""


def begun(end, seconds, other):
    """When a play began. Later exports also say when it started, in seconds or milliseconds."""
    start = end - round(seconds); other = (other or 0) / (1000 if (other or 0) > 1e11 else 1); return int(other) if 0 < start - other < PAUSED else start


def link(uri): p = (uri or "").split(":"); return f"https://open.spotify.com/{p[1]}/{p[2]}" if len(p) == 3 and p[0] == "spotify" else ""


def load(export, w):
    minutes, last, quiet = {}, 0, 0
    def heard(ts, seconds, talk): d = datetime.fromtimestamp(ts).strftime("%Y-%m-%d"); k = d, "minutes of podcasts" if talk else "minutes of music"; minutes[k] = minutes.get(k, 0) + seconds / 60
    with Box(export) as box:
        files = box.under("", LONG); short = box.under("", YEAR); every = len(files) + len(short)
        for i, f in enumerate(files):
            for x in box.json(f):
                seconds, song, show = (x.get("ms_played") or 0) / 1000, x.get("master_metadata_track_name"), x.get("episode_show_name") or x.get("audiobook_title"); name = song or x.get("episode_name") or x.get("audiobook_chapter_title"); uri = x.get("spotify_track_uri") or x.get("spotify_episode_uri") or x.get("audiobook_chapter_uri"); end = when(x["ts"]); last = max(last, end)
                if not name or seconds < 1 or not w.once(LABEL, end, uri, x["ms_played"]): continue   # nothing was heard, or the same line twice
                ts, why, stop = begun(end, seconds, x.get("offline_timestamp")), (x.get("reason_start") or "").lower(), (x.get("reason_end") or "").lower(); who = x.get("master_metadata_album_artist_name") if song else show; heard(ts, seconds, not song)
                if seconds < HEARD:
                    if song and stop in CUT: w.add(LABEL, "song_skipped", ts, who, name, link(uri))
                    continue
                w.play(w.add(LABEL, "listen" if song else "podcast", ts, who, name, link(uri)), seconds, x.get("master_metadata_album_album_name"), why in HAND if why else 1 if ts - quiet > BREAK else None, stop == "trackdone" if stop else None, x.get("shuffle"), device(x.get("platform")), x.get("conn_country")); quiet = end
            w.step(i + 1, every)
        for i, f in enumerate(short):   # one year only, so it just fills in what the extended history doesn't reach
            for x in box.json(f):
                seconds, song, name = (x.get("msPlayed") or 0) / 1000, x.get("trackName"), x.get("trackName") or x.get("episodeName"); end = when(x["endTime"] + "+00:00") if x.get("endTime") else 0; who = x.get("artistName") if song else x.get("podcastName")
                if not name or end <= last or seconds < 1 or not w.once(LABEL, end, who, name, x["msPlayed"]): continue
                ts = end - round(seconds); heard(ts, seconds, not song)
                if seconds >= HEARD: w.play(w.add(LABEL, "listen" if song else "podcast", ts, who, name), seconds, picked=1 if ts - quiet > BREAK + 60 else None); quiet = end   # these times are whole minutes
                elif song: w.add(LABEL, "song_skipped", ts, who, name)
            w.step(len(files) + i + 1, every)
    for (d, name), n in minutes.items(): w.measure(LABEL, d, name, round(n, 2))
