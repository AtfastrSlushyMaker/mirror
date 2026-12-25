"""Claude export, read straight from the zips. light_metadata (billing, logins) is never opened."""
from . import Box, exports, when
from .chatgpt import SIGNS

LABEL = "claude"
HOW = {"get": "Several small zips, such as conversations-000 and projects-000.", "link": "https://claude.ai/settings", "wait": "Minutes to a day", "steps": ["Open Settings, then Privacy, then Export data.", "Download every file from the page the email opens. There can be ten small zips. Keep them together."]}


def find(folder): return exports(folder, r"conversations\.json$", r"conversations\.json$|reflections/[0-9a-f-]{36}/time_spent\.json$", "set", lambda n: not n & SIGNS)


def load(path, w):
    with Box(path) as box: everything(box, w)


def everything(box, w):
    for chats in box.all("conversations.json"):
        for i, c in enumerate(chats):
            w.step(i, len(chats))
            if c.get("uuid") and not w.once("claude", c["uuid"]): continue   # the same chat in a newer download
            for m in c["chat_messages"]:
                if m["sender"] == "human":
                    text = "\n".join(x.get("text") or "" for x in m.get("content", []) if x.get("type") == "text") or m.get("text") or ""
                    w.add(LABEL, "ai_prompt", when(m["created_at"]), " ".join((c.get("name") or "Untitled").split()), text)
    days = {}
    for p in box.all("time_spent.json"):
        for x in p["reflections"]: days.setdefault(x["date"], x)
    for x in days.values(): w.measure(LABEL, x["date"], "minutes with Claude", x["seconds"] / 60)
