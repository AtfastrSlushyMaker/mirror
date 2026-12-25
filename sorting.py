"""Sorts lines the list in topics.py doesn't cover, by counting. Nothing is trained or kept: it is worked out again at every import, inside the owner's own database, and only the topic of each line is written down.
A word goes with a topic when most of its lines are already about that topic, or sit right between lines that are. Those words then help to place the next ones, for a few rounds. How sure a line has to be is measured on this
very data: lines the list knows are shown without the words that gave them away, and each topic's bar is set where they are still sorted right often enough. With too little to measure on, nothing is added."""
import re
from collections import Counter, defaultdict
from analysis.interests import STOP
from analysis.phrases import COMMON
from analysis.relations import own_names
from topics import find

READ = "('search','video_search','ai_search','store_search','image_search','map_search','ai_prompt','watch','video_like','post_like')"
WORD = re.compile(r"[^\W\d_][^\W_]{2,}|[a-z]+\d+\w*")
NEAR, SOON = 2, 600            # lines on each side that count as the same moment, and the seconds they may be apart
FEW, WEIGHT = 5, 3             # lines a word needs, and how many ordinary lines each word starts with, so a rare word can't look sure
SURE, AHEAD, ROUNDS = .4, 2, 4 # share of a word's lines that must be about the topic, how far ahead of the second topic, and rounds of counting
RIGHT, TRIED = .85, 30          # how often a hidden line must be sorted right, and how many of them are needed to know


def lines(db):
    """[(ts, words, topics by the list, record)] for every line read or written, oldest first, and what the list says about each word. A channel counts as one word."""
    skip, memo, out = STOP | COMMON | own_names(db), {}, []
    titles = {" ".join(re.findall(r"\w+", w.lower())) for w, in db.execute("select distinct who from rec where kind='game'")}; titles = {t for t in titles if len(t) > 6 and " " in t}   # games that were played are known to be games
    of = defaultdict(list)
    for t in titles: of[t.split()[0]].append(t)
    for i, ts, kind, who, text in db.execute(f"select id, ts, kind, who, lower(substr(text,1,300)) from rec where kind in {READ} and text<>'' and text not like 'http%' order by ts, id"):
        ws = {w for w in WORD.findall(text) if w not in skip and len(w) < 30}; known = set(find(f"{who} {text}")); flat = None
        for w in ws:
            if w not in memo: memo[w] = frozenset(find(w))
            if w in of: flat = flat or " ".join(re.findall(r"\w+", text)); known |= {"Games"} if any(t in flat for t in of[w]) else set()
        if who and kind in ("watch", "post_like"): w = "@" + who; ws.add(w); memo.setdefault(w, frozenset(find(who)))
        out.append((ts, ws, known, i))
    return out, memo


def weigh(data, memo, sure):
    """{word: {topic: share of its lines about it}}. A word is never proof of itself: a line only counts when something else in it, or the moment around it, says so. sure holds the words placed so far."""
    says = lambda w: memo[w] | ({sure[w][0]} if w in sure else frozenset()); n, hit, base = Counter(), defaultdict(Counter), Counter(); full = []
    for _, ws, known, _ in data: votes = Counter(t for w in ws for t in says(w)); full.append((known | votes.keys(), votes)); base.update(full[-1][0])
    total = len(data) or 1
    for i, (t, ws, known, _) in enumerate(data):
        around = Counter(x for j in (*range(max(0, i - NEAR), i), *range(i + 1, min(len(data), i + NEAR + 1))) if abs(data[j][0] - t) <= SOON for x in full[j][0]); mine, votes = full[i]
        for w in ws:
            n[w] += 1; own = says(w)
            here = {x for x in mine if x not in own or votes[x] > 1 or (x in known and x not in own)}
            for x in here: hit[w][x] += 1
            for x, k in around.items():
                if x not in here and k > 1: hit[w][x] += .5   # both sides of the moment say so
    return {w: {x: (h + WEIGHT * base[x] / total) / (k + WEIGHT) for x, h in hit[w].items()} for w, k in n.items() if k >= FEW}


def place(data, memo):
    """{word: (topic, how sure)}, only for words the list doesn't know."""
    sure = {}
    for _ in range(ROUNDS):
        new = {}
        for w, s in weigh(data, memo, sure).items():
            if memo[w] or not s: continue
            (p, x), (q, _) = sorted(((p, x) for x, p in s.items()), reverse=True)[:2] if len(s) > 1 else (max((p, x) for x, p in s.items()), (0, ""))
            if p >= SURE and p >= AHEAD * q: new[w] = x, p
        if new.keys() == sure.keys(): break
        sure = new
    return sure


def guess(ws, sure):
    """(how sure, topic) for a line from its placed words: two half-sure words together are surer than one."""
    miss = defaultdict(lambda: 1.0)
    for w in ws:
        if w in sure: miss[sure[w][0]] *= 1 - sure[w][1]
    return max(((1 - m, x) for x, m in miss.items()), default=(0, ""))


def bars(data, memo, sure):
    """{topic: (lowest sureness that is right often enough, how often that was, lines tried)}. Known lines are shown without the words that gave them away, and every topic has to earn its own bar."""
    tried, out = defaultdict(list), {}
    for _, ws, known, _ in data:
        if known:
            p, x = guess(ws, sure)
            if x: tried[x].append((p, x in known))
    for x, all_ in tried.items():
        all_.sort(reverse=True); good = 0
        for i, (p, ok) in enumerate(all_, 1):
            good += ok
            if i >= TRIED and good / i >= RIGHT and (i == len(all_) or all_[i][0] < p): out[x] = p, good / i, i
    return out


def fill(db):
    """Adds the counted topics to a database that is being made, and says how many lines got one."""
    data, memo = lines(db); sure = place(data, memo); b = bars(data, memo, sure)
    new = [(i, x) for _, ws, known, i in data if not known for p, x in [guess(ws, sure)] if x in b and p >= b[x][0]]
    db.executemany("insert into topic values(?,?)", new); return len(new)
