"""Messenger export of encrypted chats: one JSON per chat, notes to yourself included."""
import json, re
from collections import Counter
from . import Box, exports

LABEL = "messenger"
HOW = {"get": "One zip called messages.", "link": "https://www.messenger.com/", "wait": "A few minutes", "steps": ["Your older chats come with the Facebook export. This one adds the end-to-end encrypted chats.", "On a computer, open Privacy and safety, then End-to-end encrypted chats, then Message storage.", "Choose Download secure storage data and wait for the zip."]}


def find(folder):
    return exports(folder, r"export_report\.json$")


def load(folder, w):
    with Box(folder) as box: everything(box, w)


def everything(box, w):
    chats = [box.json(n) for n in box.under("", r".+_\d+\.json") if "/" not in n]
    seen = Counter(p for c in chats for p in set(c["participants"])); me = seen.most_common(1)[0][0] if seen else None
    known = w.db.execute("select value from info where key='messenger_me'").fetchone()   # the Facebook export says it outright
    if known and known[0] in seen: me = known[0]
    if me: w.note("messenger_me", me)
    w.note("messenger_groups", json.dumps({re.sub(r"_\d+$", "", c["threadName"]): sorted(set(c["participants"]) - {me}) for c in chats if len(set(c["participants"])) > 2}, ensure_ascii=False))
    for i, c in enumerate(chats):
        w.step(i, len(chats)); name = re.sub(r"_\d+$", "", c["threadName"]); name = "Notes to self" if len(set(c["participants"])) < 2 else f"{name} (group)" if len(set(c["participants"])) > 2 else name
        for m in c["messages"]:
            if m["type"] == "placeholder": continue   # an unsent message
            sent = m["senderName"] == me; text = m.get("text") or ""
            if text and not w.once(m["timestamp"], sent, text): continue   # also in the Facebook export
            rec = w.add(LABEL, "dm_sent" if sent else "dm_received", m["timestamp"] // 1000, name, text if m["type"] in ("text", "link") else f"[{m['type']}]")
            for x in m.get("media") or []:
                if isinstance(x, dict) and x.get("uri", "").startswith("./"): box.picture(w, rec, x["uri"][2:])
            if name.endswith("(group)"): w.voice(rec, m["senderName"])
            for r in m.get("reactions") or []:
                if r.get("actor") == me and not sent: w.voice(w.add(LABEL, "reaction", m["timestamp"] // 1000, name, r.get("reaction")), m["senderName"], rec)
                elif sent and r.get("actor") != me: w.voice(w.add(LABEL, "reaction_got", m["timestamp"] // 1000, name, r.get("reaction")), r.get("actor"), rec)
