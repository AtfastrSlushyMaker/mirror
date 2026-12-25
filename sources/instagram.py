"""Instagram JSON export, unzipped or as the closed zips."""
import json, re
from collections import Counter
from . import Box, exports

LABEL = "instagram"
HOW = {"get": "One zip, or several for a big account, with random letters at the end.", "link": "https://accountscenter.instagram.com/", "wait": "A few minutes to a few days", "steps": ["Set Instagram to English first, and change it back later. Mirror reads the English files.", "Open Your information and permissions, then Export your information.", "Pick your Instagram profile and export to your device.", "Set the dates to All time and the format to JSON.", "Download every zip on the page. A big account gets several."]}
ACT, ADS = "your_instagram_activity/", "ads_information/ads_and_topics/"
FILES = {"post_like": ACT + "likes/liked_posts.json", "post_saved": ACT + "saved/saved_posts.json", "story_like": ACT + "story_interactions/story_likes.json", "reel_shown": ACT + "story_interactions/stories_viewed.json",
         "post_shown": ADS + "posts_viewed.json", "video_shown": ADS + "videos_watched.json", "ad_shown": ADS + "ads_viewed.json", "ad_click": ADS + "ads_clicked.json"}


ATTACHED = re.compile(r"^.{1,60} sent an attachment\.$"); NOTICE = re.compile(r"^(Liked a message|Reacted (.+) to (?:your|a) message|.{1,60} reacted (.+) to a message)\s*$")   # lines Instagram writes itself


def find(folder):
    return exports(folder, r"your_instagram_activity/.+\.json$", r"your_instagram_activity/|media/(?:posts|stories|reels|other|profile)/|connections/followers_and_following/", "set")


def fix(s):   # Instagram writes UTF-8 bytes as if they were Latin-1
    try: return (s or "").encode("latin-1").decode("utf-8")
    except (UnicodeEncodeError, UnicodeDecodeError): return s


def fields(entry, names=None):
    """names collects username: display name, which is how an account is tied to its chat."""
    url = owner = caption = full = ""; tags = []
    for item in entry.get("label_values", []):
        if item.get("label") == "URL": url = item.get("value") or ""
        elif item.get("label") == "Caption": caption = fix(item.get("value"))
        elif item.get("title") in ("Hashtags", "Owner"):
            for x in (x for g in item.get("dict", []) for x in g.get("dict", [])):
                if item["title"] == "Hashtags" and x.get("label") == "Name": tags.append(fix(x.get("value")))
                elif x.get("label") == "Username": owner = fix(x.get("value"))
                elif x.get("label") == "Name": full = fix(x.get("value"))
    if names is not None and owner and full: names[owner] = full
    return url, owner, caption, tags


def load(folder, w):
    names = {}
    with Box(folder) as box: everything(box, w, names)


def everything(box, w, names):
    for kind, rel in FILES.items():
        if box.has(rel):
            for e in box.json(rel):
                url, owner, caption, tags = fields(e, names); w.add(LABEL, kind, e.get("timestamp"), owner, caption, url, tags)
    extras(box, w, names); chats(box, w, names)


def extras(box, w, names=None):
    """Everything smaller. A missing file is skipped. IP addresses, contacts, emails and phone numbers are never read."""
    def read(rel, key=None):
        if not box.has(rel): return []
        d = box.json(rel); return d.get(key, []) if key else d
    val = lambda e: {x.get("label") or x.get("title"): x.get("value") for x in e.get("label_values", [])}
    one = lambda e: (e.get("string_list_data") or [{}])[0]
    PEOPLE, SEEN, STORY = "connections/followers_and_following/", "logged_information/", ACT + "story_interactions/"
    for p in read(PEOPLE + "following.json", "relationships_following"): w.add(LABEL, "follow", one(p).get("timestamp"), p.get("title"))
    for p in read(PEOPLE + "followers_1.json"): w.add(LABEL, "follower", one(p).get("timestamp"), one(p).get("value"))
    for e in read(PEOPLE + "recently_unfollowed_profiles.json"): w.add(LABEL, "unfollow", e.get("timestamp"), val(e).get("Username"))
    for e in read(SEEN + "link_history/link_history.json"): v = val(e); w.add(LABEL, "visit", e.get("timestamp"), "", fix(v.get("Title of website page you visited")), v.get("Website link you visited"))
    for p in read(SEEN + "recent_searches/profile_searches.json", "searches_user"): w.add(LABEL, "profile_search", one(p).get("timestamp"), "", fix(p.get("title")))
    for p in read(SEEN + "recent_searches/word_or_phrase_searches.json", "searches_keyword"): m = p["string_map_data"]; w.add(LABEL, "search", m["Time"]["timestamp"], "", fix(m["Search"].get("value")))
    for p in read(ACT + "comments/post_comments_1.json"): m = p["string_map_data"]; w.add(LABEL, "comment", m["Time"]["timestamp"], fix(m.get("Media Owner", {}).get("value")), fix(m.get("Comment", {}).get("value")))
    for p in read(ACT + "likes/liked_comments.json", "likes_comment_likes"): w.add(LABEL, "comment_like", one(p).get("timestamp"), p.get("title"), "", one(p).get("href"))
    for kind in ("polls", "quizzes", "emoji_sliders"):
        for e in read(f"{STORY}{kind}.json"): w.add(LABEL, "story_answer", e.get("timestamp"), fields(e)[1], fix(val(e).get("Question")))
    for p in read(ACT + "threads/threads_viewed.json", "text_post_app_text_post_app_posts_seen"): m = p["string_map_data"]; w.add(LABEL, "thread_shown", m["Time"]["timestamp"], m.get("Author", {}).get("value"), "", m.get("URL", {}).get("href"))
    for e in read(ACT + "instants/instants_interactions.json"): w.add(LABEL, "instant", e.get("timestamp"), fields(e, names)[1], fix(val(e).get("Emoji")))
    for p in read("security_and_login_information/login_and_profile_creation/login_activity.json", "account_history_login_history"):
        m = p["string_map_data"]; agent = m.get("User Agent", {}).get("value") or ""; w.add(LABEL, "login", m["Time"]["timestamp"], next((x for x in ("iPhone", "iPad", "Android", "Windows", "Mac") if x.lower() in agent.lower()), "Other"))
    for p in read("personal_information/personal_information/profile_changes.json", "profile_profile_change"):
        m = p["string_map_data"]; w.add(LABEL, "profile_change", m["Change date"]["timestamp"], m["Changed"].get("value"), fix(m["New value"].get("value")))
    for p in read(ACT + "media/stories.json", "ig_stories"): box.picture(w, w.add(LABEL, "story_post", p.get("creation_timestamp"), "", fix(p.get("title"))), p["uri"])
    names = lambda rel: [fix(x["value"]) for g in (read(rel) or {}).get("label_values", []) for x in g.get("vec", []) if x.get("value")]
    ads = "ads_information/instagram_ads_and_businesses/"
    for key, rel in (("places", "personal_information/information_about_you/locations_of_interest.json"), ("labels", ads + "other_categories_used_to_reach_you.json"), ("advertisers", ads + "advertisers_using_your_activity_or_information.json")):
        w.note(f"{LABEL}_{key}", json.dumps(names(rel), ensure_ascii=False))


def chats(box, w, names=None):
    chats, rooms, found = [], {}, {}
    for n in box.under(ACT + "messages/inbox/", r"message_.*\.json"): found.setdefault(n.rsplit("/", 1)[0], []).append(n)
    for d, files in found.items():
        parts = [box.json(n) for n in files]; d = d.rsplit("/", 1)[-1]
        if parts and len(parts[0].get("participants", [])) > 2: rooms[fix(parts[0].get("title")) or d] = {fix(x.get("name")) for x in parts[0]["participants"]}
        if parts: chats.append((fix(parts[0].get("title")) or d, len(parts[0].get("participants", [])) > 2, [m for p in parts for m in p["messages"]]))
    seen = Counter(s for *_, ms in chats for s in {m.get("sender_name") for m in ms}); me = seen.most_common(1)[0][0] if seen else None
    if me: w.note(f"{LABEL}_me", fix(me))
    w.note(f"{LABEL}_groups", json.dumps({n: sorted(p - {fix(me)}) for n, p in rooms.items()}, ensure_ascii=False))
    fold = lambda s: "".join(x for x in s.lower() if x.isalnum()); full = Counter(fold(n) for n in (names or {}).values()); alone = Counter(fold(n) for n, group, _ in chats if not group); known = {fold(n): n for n, group, _ in chats if not group}
    for user, name in (names or {}).items():   # only when one account and one chat carry that name
        k = fold(name)
        if len(k) > 4 and full[k] == alone[k] == 1: w.alias[user] = known[k]
    for i, (name, group, ms) in enumerate(chats):
        w.step(i, len(chats)); chat = name + (" (group)" if group else "")
        for m in ms:
            ts, sent = m["timestamp_ms"] // 1000, m.get("sender_name") == me; share = m.get("share") or {}
            if m.get("call_duration") is not None: w.add(LABEL, "call", ts, chat, f"{m['call_duration'] // 60} min"); continue
            text = fix(m.get("content")) or ""; notice = NOTICE.match(text)
            if notice: w.add(LABEL, "reaction_sent" if sent else "reaction_got", ts, chat, notice[2] or notice[3] or "❤"); continue
            if ATTACHED.match(text): text = ""
            rec = w.add(LABEL, "dm_sent" if sent else "dm_received", ts, chat, text or share.get("link") or ("[media]" if any(m.get(k) for k in ("photos", "videos", "audio_files", "gifs", "sticker")) or not m.get("content") else "[attachment]"), share.get("link"))
            for x in m.get("photos", []) + m.get("videos", []):
                if not x.get("uri", "http").startswith("http"): box.picture(w, rec, x["uri"])
            for r in m.get("reactions", []):
                if r.get("actor") == me and not sent: w.add(LABEL, "reaction", ts, chat, fix(r.get("reaction")))
