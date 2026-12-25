"""Facebook export, read straight from its zip files. It also holds the Messenger chats, which are stored under "messenger" with the other Messenger export.
Not opened: IP addresses, cookies, passwords, payments, ID checks, your own phone numbers and emails, device numbers."""
import json, re
from collections import Counter
from pathlib import Path
from . import Box, exports

LABEL, CHAT = "facebook", "messenger"
HOW = {"get": "One zip, or ten and more for a big account, with random letters at the end.", "link": "https://accountscenter.facebook.com/", "wait": "A few minutes to a few days", "steps": ["Set Facebook to English first, and change it back later. Mirror reads the English files.", "Open Your information and permissions, then Export your information.", "Pick your Facebook profile and export to your device.", "Set the dates to All time and the format to JSON.", "Download every zip on the page. There can be ten or more, and only one of them holds your chats."]}
ALSO = ("messenger",)   # its chats are kept under Messenger
MARKS = re.compile("[\u200e\u200f\u2066-\u2069]")   # invisible marks around names written right to left
REACTED = re.compile(r"^(Liked a message|Reacted (.+) to (?:your|a) message|.{1,80} reacted (.+) to (?:your|a) message)\s*$")   # the same reaction is stored with the message itself
FACES = {"LIKE": "👍", "LOVE": "❤", "HAHA": "😆", "WOW": "😮", "SAD": "😢", "SORRY": "😢", "ANGRY": "😡", "ANGER": "😡", "CARE": "🤗"}
# Lines Messenger writes itself: a name, then one of these.
EVENT = re.compile(r".{1,60}? (?:(?:set|cleared|changed) .*nickname.*|removed the group (?:name|photo)|named the (?:group|chat) .+|changed the (?:group photo|theme).*|created (?:a custom theme|the group.*|a poll.*)|set the (?:quick reaction|emoji) to .+|(?:joined|left) the .*(?:group|call|chat)|"
                   r"started (?:a|an|sharing) .*(?:call|chat|video)|added .+ to the group|added a participant|removed .+ from the group|turned (?:on|off) .+|(?:un)?pinned a message|voted .+|(?:changed|removed) .*vote.*|made .+ admin.*|scored \d+ points? playing .+|unsent a message)(?:\.|🖤|\W)$")
ALONE = re.compile(r"(?:This poll is no longer available|The (?:video|audio) call ended|.{1,80} sent (?:an attachment|a link|a group|a photo|a video|a sticker))\.?")


def find(folder):
    return exports(folder, r"your_facebook_activity/.+\.json$", r"your_facebook_activity/|personal_information/profile_information/", "set")


def fix(x):   # Facebook writes UTF-8 bytes as if they were Latin-1
    if isinstance(x, list): return [fix(i) for i in x]
    if isinstance(x, dict): return {k: fix(v) for k, v in x.items()}
    if not isinstance(x, str): return x
    try: return x.encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError): return x


clean = lambda s: MARKS.sub("", s or "").strip()


def event(text):
    """True for a line Messenger wrote about a chat, such as a new nickname. It starts with a name, often a nickname, and always ends with a full stop."""
    return bool(ALONE.fullmatch(text) or EVENT.fullmatch(text))


def flat(e):
    """Label and value pairs of one entry, at any depth. The first of each label is kept."""
    out = {}
    def walk(items):
        for x in items:
            v = x.get("value", x.get("timestamp_value"))
            if x.get("label") and v not in (None, ""): out.setdefault(x["label"], v)
            walk(x.get("dict", []))
    walk(e.get("label_values", [])); return out


def load(path, w):
    with Box(path) as box:
        def read(rel, key=None):
            if not box.has(rel): return []
            d = fix(box.json(rel)); return d.get(key, []) if key and isinstance(d, dict) else d
        def picture(rec, uri):
            if uri: box.picture(w, rec, uri)
        me = (read("personal_information/profile_information/profile_information.json", "profile_v2") or {}).get("name", {}).get("full_name")
        me = chats(box.where, read, picture, w, me); activity(read, picture, w, me or "")


def chats(where, read, picture, w, me):
    parts = {}
    for n in where:
        if m := re.fullmatch(r"your_facebook_activity/messages/(?!filtered)[^/]+/([^/]+)/message_(\d+)\.json", n): parts.setdefault(n.rsplit("/", 1)[0], []).append((int(m[2]), n))
    threads = [[read(n) for _, n in sorted(v)] for _, v in sorted(parts.items())]; seen = Counter(p["name"] for t in threads for p in t[0]["participants"]); rooms = {}
    if me not in seen and seen: me = seen.most_common(1)[0][0]
    if me: w.note("messenger_me", me)
    for i, t in enumerate(threads):
        w.step(i, len(threads)); people = {clean(p["name"]) for p in t[0]["participants"]}; group = len(people) > 2 or "joinable_mode" in t[0]; title = clean(t[0]["title"])
        chat = "Notes to self" if people == {me} and not group else f"{title or 'Unnamed'} (group)" if group else title or "Facebook user"
        if group: rooms[chat[:-8]] = sorted(set(rooms.get(chat[:-8], [])) | people - {me})
        for m in (m for p in t for m in p["messages"]): message(m, chat, group, me, picture, w)
    w.note(f"{LABEL}_groups", json.dumps(rooms, ensure_ascii=False)); return me


def message(m, chat, group, me, picture, w):
    ts, sender, text, share = m["timestamp_ms"] // 1000, clean(m.get("sender_name")), clean(m.get("content")), m.get("share") or {}; sent = sender == me
    if text and not w.once(m["timestamp_ms"], sent, text): return   # also in the other Messenger export
    said = lambda rec, name, about=0: group and w.voice(rec, name, about)
    if m.get("is_unsent"):
        if sent: w.add(CHAT, "unsent", ts, chat)
        return
    if m.get("call_duration") is not None:
        mine = sent or text.endswith("your call.") or text.startswith("You called"); long = m["call_duration"]
        said(w.add(CHAT, "call", ts, chat, f"{max(1, round(long / 60))} min") if long else w.add(CHAT, "call_missed", ts, chat, "They missed it" if mine else "You missed it"), sender); return
    if REACTED.match(text): return
    files = [x for k in ("photos", "videos") for x in m.get(k, [])]
    if event(text):
        if not (files or share or ALONE.fullmatch(text)): said(w.add(CHAT, "chat_event", ts, chat, text), sender); return
        if text.endswith("available.") or text.endswith("ended."): return
        text = ""
    media = files or any(m.get(k) for k in ("audio_files", "gifs", "sticker"))
    rec = w.add(CHAT, "dm_sent" if sent else "dm_received", ts, chat, text or share.get("link") or ("[media]" if media else "[attachment]"), share.get("link")); said(rec, sender)
    for x in files: picture(rec, x.get("uri"))
    for r in m.get("reactions", []):
        who = clean(r.get("actor")); at = r.get("timestamp") or ts
        if who == me and not sent: w.voice(w.add(CHAT, "reaction", at, chat, r.get("reaction")), sender, rec)
        elif sent and who != me: w.voice(w.add(CHAT, "reaction_got", at, chat, r.get("reaction")), who, rec)


def activity(read, picture, w, me):
    """Everything outside the chats. A missing file is skipped."""
    MINE, SEEN, ADS, FRIENDS = "your_facebook_activity/", "logged_information/", "ads_information/", "connections/friends/"
    add = lambda kind, ts, who="", text="", url="": w.add(LABEL, kind, ts, clean(who), clean(text), url)
    owner = lambda t: (m[1] if (m := re.search(r"(?:liked|reacted to|commented on|replied to) (.+)['’]s [^']+\.$", clean(t))) and not re.search(r"\bown\b", m[0]) else "")
    does = lambda e: clean(e.get("title")).removeprefix(me).strip()
    for file, key, kind in (("your_friends", "friends_v2", "friend"), ("removed_friends", "deleted_friends_v2", "unfriend"), ("rejected_friend_requests", "rejected_requests_v2", "friend_declined"), ("received_friend_requests", "received_requests_v2", "friend_request"), ("sent_friend_requests", "sent_requests_v2", "friend_asked")):
        for p in read(f"{FRIENDS}{file}.json", key): add(kind, p.get("timestamp"), p.get("name"))
    for p in read("connections/followers/who_you've_followed.json", "following_v3"): add("follow", p.get("timestamp"), p.get("name"))
    for p in read(MINE + "pages/pages_and_profiles_you've_unfollowed.json", "pages_unfollowed_v2"): add("unfollow", p.get("timestamp"), p.get("title"))
    for p in read(MINE + "pages/pages_you've_liked.json", "page_likes_v2"): add("page_like", p.get("timestamp"), p.get("name"), "", p.get("url"))
    new = {e["timestamp"]: flat(e) for e in read(MINE + "comments_and_reactions/likes_and_reactions.json")}; old = {e["timestamp"]: e for e in read(MINE + "comments_and_reactions/likes_and_reactions_1.json")}
    for t in sorted(new.keys() | old.keys()):   # two files list the same likes in different ways
        n, o = new.get(t, {}), old.get(t, {}); face = n.get("Reaction") or next((d["reaction"]["reaction"] for d in o.get("data", []) if "reaction" in d), ""); title = o.get("title", "")
        add("comment_like" if title.endswith("comment.") or "comment_id=" in n.get("URL", "") else "post_like", t, owner(title) or n.get("Name"), FACES.get(face.upper(), face), n.get("URL"))
    for c in read(MINE + "comments_and_reactions/comments.json", "comments_v2"): add("comment", c.get("timestamp"), owner(c.get("title")), next((d["comment"].get("comment") for d in c.get("data", []) if "comment" in d), ""))
    for e in read(MINE + "stories/older_story_reactions.json"): add("story_like", e.get("timestamp"), flat(e).get("Name"))
    for s in read(SEEN + "search/your_search_history.json", "searches_v2"): add("profile_search" if "visited" in s.get("title", "") else "search", s.get("timestamp"), "", next((d["text"] for d in s.get("data", []) if d.get("text")), ""))
    for file, kind in (("groups_and_events_you've_visited", "group_visit"), ("profile_visits", "profile_visit")):
        for e in read(f"{SEEN}interactions/{file}.json"): add(kind, e.get("timestamp"), flat(e).get("Name"))
    videos = {}
    for file in ("shows_you_have_watched", "shows_that_you_have_not_finished_watching"):
        for e in read(f"{SEEN}interactions/{file}.json"): v = flat(e); videos.setdefault((v.get("URL"), e.get("timestamp", 0) // 86400), (e.get("timestamp"), v.get("Title"), v.get("URL")))
    for t, title, url in sorted(videos.values(), key=lambda x: x[0] or 0): m = re.search(r"facebook\.com/([^/]+)/videos", url or ""); add("watch", t, "" if not m or m[1].isdigit() else m[1], title, url)
    for e in read(SEEN + "interactions/items_viewed.json"): v = flat(e); add("market_view", e.get("timestamp"), "", v.get("Title") or v.get("Product name"))
    for e in read(MINE + "other_activity/link_history.json"): v = flat(e); add("visit", e.get("timestamp"), "", v.get("Title of website page you visited"), v.get("Website link you visited"))
    for p in read(MINE + "other_activity/pokes.json", "pokes_v2"): add("poke_sent" if p.get("poker") == me else "poke", p.get("timestamp"), p.get("pokee") if p.get("poker") == me else p.get("poker"))
    for g in read(MINE + "groups/your_group_membership_activity.json", "groups_joined_v2"): add("group_leave" if "stopped" in g.get("title", "") else "group_join", g.get("timestamp"), next((d["name"] for d in g.get("data", []) if d.get("name")), ""))
    for p in read(MINE + "posts/your_posts__check_ins__photos_and_videos_1.json"):
        title = does(p); say = next((d["post"] for d in p.get("data", []) if d.get("post")), ""); extra = [x for a in p.get("attachments", []) for x in a.get("data", [])]; out = next((x["external_context"] for x in extra if "external_context" in x), {})
        via = re.search(r"posted something via (.+?)\.$", title); likes = re.search(r"^(?:\W*)recommends (.+?)\.$", title)
        rec = add("app_post", p.get("timestamp"), via[1], say or out.get("name")) if via else add("recommend", p.get("timestamp"), likes[1], say) if likes else add("post", p.get("timestamp"), "", say or out.get("name") or title, out.get("url"))
        for x in extra:
            if "media" in x and "/stickers_used/" not in x["media"].get("uri", ""): picture(rec, x["media"].get("uri"))
    for p in read("personal_information/profile_information/profile_update_history.json", "profile_updates_v2"):
        if not re.search(r"\d{7}|@", p.get("title", "")): add("profile_change", p.get("timestamp"), "", does(p))
    for g in read(MINE + "facebook_gaming/instant_games_usage_data.json"):
        for start in next((x.get("vec", []) for x in g["label_values"] if x.get("label") == "Session start log"), []): add("game", flat({"label_values": start["dict"]}).get("session_start_time"), flat(g).get("App name"))
    for a in read("apps_and_websites_off_of_facebook/connected_apps_and_websites.json", "installed_apps_v2"): add("app_login", a.get("added_timestamp"), a.get("name"))
    for a in read("apps_and_websites_off_of_facebook/your_activity_off_meta_technologies.json"):
        for x in next((x.get("vec", []) for x in a["label_values"] if x.get("label") == "Events"), []): v = flat({"label_values": x["dict"]}); add("shared_with_facebook", v.get("Received on") or v.get("Recorded on"), a.get("title"), v.get("Event"))
    for e in read(ADS + "ads_viewed.json"): v = flat(e); add("ad_shown", v.get("Time"), v.get("Ad"))
    for e in read(ADS + "advertisers_you've_interacted_with.json"): add("ad_click", e.get("timestamp"), "", flat(e).get("Title"))
    for x in read("security_and_login_information/account_activity.json", "account_activity_v2"): add("device_access", x.get("timestamp"), x.get("city"), x.get("country"))
    values = lambda rel: [v["value"] for x in (read(rel) or {}).get("label_values", []) for v in x.get("vec", []) if v.get("value")]; note = lambda k, v: w.note(f"{LABEL}_{k}", json.dumps(v, ensure_ascii=False))
    note("labels", values(ADS + "other_categories_used_to_reach_you.json")); note("advertisers", values(ADS + "advertisers_using_your_activity_or_information.json")); note("places", values(SEEN + "other_logged_information/locations_of_interest.json"))
    note("interests", read(SEEN + "other_logged_information/ads_interests.json", "topics_v2")); note("apps", [a["name"] for a in read("apps_and_websites_off_of_facebook/connected_apps_and_websites.json", "installed_apps_v2")])
    contacts = [flat({"label_values": c.get("dict", [])}) for x in (read("personal_information/profile_information/synced_contacts_from_instagram.json") or {}).get("label_values", []) for c in x.get("vec", [])]
    note("contacts", [[c.get("Address book name", ""), c.get("Contact point", "")] for c in contacts])
