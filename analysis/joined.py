"""What only shows when the services are put side by side. Each page has its own file; what they share is here."""
import math
from statistics import NormalDist

WORDS = {"google": "Google", "chatgpt": "ChatGPT", "claude": "Claude", "messenger": "Messenger", "instagram": "Instagram", "facebook": "Facebook", "discord": "Discord", "tiktok": "TikTok", "x": "X", "health": "Apple Health", "spotify": "Spotify"}
LUCK = .05   # the share of findings allowed to be luck, over everything that was tested together


def service(s): return WORDS.get(s, s[:1].upper() + s[1:])


def sure(tests, share=LUCK):
    """tests: (z, anything). Keeps the ones that hold up after counting how many were tried (the Benjamini-Hochberg method), strongest first."""
    tests, luck = sorted(tests, key=lambda t: -t[0]), NormalDist(); last = max((i for i, t in enumerate(tests, 1) if 1 - luck.cdf(t[0]) <= share * i / len(tests)), default=0)
    return tests[:last]


def listed(words): words = list(words); return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}" if words else ""


def wait(s): return f"{max(1, round(s))} second{'' if round(s) <= 1 else 's'}" if s < 90 else f"{round(s / 60)} minutes" if s < 5400 else f"{round(s / 3600)} hours" if s < 129600 else f"{round(s / 86400)} days"


def lower(k, n, z=1.96):
    """The low end of what a share could really be, so 3 of 3 doesn't beat 80 of 100."""
    if not n: return 0
    p = k / n; return (p + z * z / (2 * n) - z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))) / (1 + z * z / n)


from .chapters import chapters
from .kinds import kinds
from .passed import passed
from .reflexes import reflexes
