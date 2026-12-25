"""ChatGPT export, read straight from the zip. Not opened: account, settings, memory summaries and uploaded files."""
import json, re
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path
from . import Box, exports

LABEL = "chatgpt"
HOW = {"get": "One zip with a very long name.", "link": "https://chatgpt.com/", "wait": "Minutes to a day", "steps": ["Open Settings, then Data controls, then Export data.", "Download the zip from the email before its link runs out.", "It is one zip with a very long name."]}
CHATS = re.compile(r"conversations(?:-\d+)?\.json$")


SIGNS = {"chat.html", "user.json", "message_feedback.json", "shared_conversations.json"}   # Claude has a conversations.json too, but none of these


def find(folder): return exports(folder, CHATS.pattern, how="one", fits=lambda n: n & SIGNS or any("-" in x for x in n if CHATS.fullmatch(x)))


def family(slug):
    """gpt-5-6-thinking and gpt-5-mini are both GPT-5. The first ChatGPT called itself text-davinci-002-render."""
    if not slug: return None
    if "davinci" in slug: return "GPT-3.5"
    m = re.match(r"gpt-(\d)(o|-1(?!\d))?", slug)
    if m: return f"GPT-{m[1]}" + ({"o": "o", "-1": ".1"}.get(m[2], "") if m[1] == "4" else "")
    return "o1 and o3" if re.match(r"o\d", slug) else "Other"


def words(message):
    """What was typed or said, with a mark for each picture."""
    out = []
    for p in message["content"].get("parts") or []:
        if isinstance(p, str): out.append(p)
        elif p.get("content_type") == "audio_transcription": out.append(p.get("text") or "")
        elif p.get("content_type") == "image_asset_pointer": out.append("[picture]")
    return "\n".join(x for x in out if x.strip())


def load(path, w):
    seen, chats, voice, models = set(), 0, 0, defaultdict(Counter)
    with Box(path) as z:
        files = sorted(n for n in z.where if CHATS.fullmatch(n))
        for i, name in enumerate(files):
            w.step(i, len(files))
            for c in z.json(name):
                title = " ".join((c.get("title") or "Untitled").split()); mine = spoken = False
                for m in (n["message"] for n in c["mapping"].values() if n.get("message")):
                    if not m.get("create_time") or m["id"] in seen: continue   # a branched chat repeats the messages it came from
                    seen.add(m["id"]); role = m["author"]["role"]
                    if role == "user":
                        mine = True; spoken |= any(isinstance(p, dict) and p.get("content_type") == "audio_transcription" for p in m["content"].get("parts") or [])
                        w.add(LABEL, "ai_prompt", int(m["create_time"]), title, words(m))
                    elif role == "assistant" and m["content"].get("content_type") in ("text", "multimodal_text"):
                        f = family((m.get("metadata") or {}).get("model_slug"))
                        if f: models[datetime.fromtimestamp(m["create_time"]).strftime("%Y-%m")][f] += 1
                chats += mine; voice += spoken
        # Group chats don't say which member wrote what, so they can't be counted as the owner's.
        groups = len(z.json("group_chats.json").get("chats", [])) if z.has("group_chats.json") else 0
    for k, v in (("chats", chats), ("voice", voice), ("groups_left_out", groups), ("models", json.dumps(models))): w.note(f"{LABEL}_{k}", v)
