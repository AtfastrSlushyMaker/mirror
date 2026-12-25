"""X (Twitter) archive, read straight from the zip. Not opened: email, phone, IP addresses, device tokens, contacts."""
import json, re
from email.utils import parsedate_to_datetime
from pathlib import Path
from . import Box, exports, when

LABEL = "x"
HOW = {"get": "One zip that starts with twitter-.", "link": "https://x.com/settings/account", "wait": "A day or more", "steps": ["Open Your account, then Download an archive of your data.", "Confirm it's you and request the archive.", "Download it when X tells you it's ready, and leave the zip closed."]}
# Grok chats that change how a person in a photo is dressed or posed. They show real people, so the whole chat and its pictures are left out.
BODY = re.compile(r"naked|\bnude|bikini|shirt|undress|see.?thr?ough|clothes|shorts\b|dildo|\bkiss|lingerie|underwear", re.I)


def find(folder): return exports(folder, r"data/(?:tweets|like|account|direct-messages)(?:-part\d+)?\.js$")


def posted(i): return ((int(i) >> 22) + 1288834974657) // 1000   # a post's number holds the time it was written


def load(path, w):
    with Box(path) as box:
        def read(name):
            """A long list goes on in name-part1.js, name-part2.js."""
            out = []
            for n in box.under("data/", re.escape(name) + r"(?:-part\d+)?\.js"): text = box.read(n).decode("utf-8"); out += [next(iter(x.values())) for x in json.loads(text[text.index("=") + 1:])]
            return out
        me = next((x["accountId"] for x in read("account")), ""); names = {}
        for x in read("account"): w.add(LABEL, "profile_change", when(x["createdAt"]), "Account opened", "")
        for t in read("tweets"):
            for u in t["entities"].get("user_mentions", []): names[u["id_str"]] = u["screen_name"]
            again = t["full_text"].startswith("RT @"); w.add(LABEL, "repost" if again else "post", int(parsedate_to_datetime(t["created_at"]).timestamp()), t.get("in_reply_to_screen_name"), t["full_text"], f"https://x.com/i/status/{t['id_str']}")
        for x in read("like"):   # X doesn't say when a like was given, so it gets the date of the post
            text = x.get("fullText") or ""; w.add(LABEL, "x_like", posted(x["tweetId"]), "", "" if "{learnmore}" in text else text, x.get("expandedUrl"))
        for x in read("screen-name-change"): c = x["screenNameChange"]; w.add(LABEL, "profile_change", when(c["changedAt"]), "Username", c["changedTo"])
        for x in read("protected-history"): w.add(LABEL, "profile_change", when(x["protectedAt"]), "Privacy", "Public" if x["action"] == "Unprotect" else "Private")
        for x in read("ip-audit"): w.add(LABEL, "device_access", when(x["createdAt"]), "", "X")
        for x in read("direct-messages"):
            ms = [m["messageCreate"] for m in x["messages"] if "messageCreate" in m]
            if not any(m["senderId"] == me for m in ms): continue   # requests nobody answered are nearly all scams
            other = next((i for i in x["conversationId"].split("-") if i != me), me)
            for m in ms: w.add(LABEL, "dm_sent" if m["senderId"] == me else "dm_received", when(m["createdAt"]), names.get(other, f"X user {other[-4:]}"), m["text"])
        grok(w, read("grok-chat-item"))
        for x in read("personalization"):
            likes = x.get("interests", {}); w.note(f"{LABEL}_labels", json.dumps(sorted({i["name"] for i in likes.get("interests", [])}), ensure_ascii=False))
            w.note(f"{LABEL}_advertisers", json.dumps(likes.get("audienceAndAdvertisers", {}).get("advertisers", []), ensure_ascii=False))
        for what in ("following", "follower"): w.note(f"{LABEL}_{what}", len(read(what)))


def grok(w, rows):
    mine = [x for x in rows if x["sender"]["name"] == "User"]; skip = {x["chatId"] for x in mine if BODY.search(x["message"])}
    for x in mine:
        if x["chatId"] not in skip: w.add(LABEL, "ai_prompt", when(x["createdAt"]), "Grok", x["message"])
    w.note(f"{LABEL}_grok_left_out", len(skip))
