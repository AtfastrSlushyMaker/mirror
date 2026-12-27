"""What a record is about. One regex per topic; a record can have several. These are everyday words anyone might use, on purpose without anyone's own games, artists or teams: sorting.py works those out from the data.
Topics of your own (your country, your school) go in local/topics.json: {"Name": "regex"}. An existing name is extended."""
import re
from functools import lru_cache
from config import local

TOPICS = {
    "Football": r"football|futbol|\bsoccer|premier league|la liga|bundesliga|serie a\b|champions league|world cup|goalkeeper|\bfifa\b",
    "Other sports": r"basketball|\bnba\b|\btennis\b|volleyball|handball|\brugby|\bcricket\b|baseball|\bnfl\b|\bufc\b|boxing|wrestling|olympic|formula (1|one)\b|\bf1\b|\bcycling|swimming|athletics|marathon",
    "Games": r"\bgames?\b|\bgamer|gaming|gameplay|walkthrough|speedrun|playstation|\bps[2-9]\b|\bxbox|nintendo|\bsteam\b|esports|multiplayer|\brpg\b|\bfps\b",
    "Anime": r"\banimes?\b|\bmanga|\bmanhwa|crunchyroll|\bcosplay|\botaku|\bshonen",
    "Films and series": r"\bmovies?\b|\bfilms?\b|\btrailer\b|netflix|\bimdb|\bactors?\b|actress|\btv (show|series)|\bsitcom|\bseason \d+|\bepisode",
    "Books": r"\bnovels?\b|\bauthor\b|\bebooks?\b|audiobook|goodreads|\bpoems?\b|\bpoetry|\blibrary book|\bkindle",
    "Making music": r"\bbpm\b|\bmidi\b|\bvsts?\b|\bpiano|\bguitar|\bchords?\b|sheet music|instrumental|\bsoundfont|\bdrum|music production",
    "Listening to music": r"\blyrics|paroles|spotify|\bsongs?\b|\balbums?\b|official (music )?video|\bconcert|\bsingers?\b|\brapper|\bplaylist",
    "Art and design": r"\bdrawings?\b|\bpainting|\bsketch|illustration|photoshop|\bfigma\b|\blogo\b|\bfonts?\b|photograph|\bcamera\b|\bblender\b",
    "Coding": r"\bpython\b|javascript|typescript|\bc\+\+|\bhtml|\bcss\b|\bjava\b|\bphp\b|github|\bgit\b|\bsql\b|\bapis?\b|programming|\bcoding\b|\bcompil(e|er|ation)\b|\bsource code|algorithm",
    "Cloud and Linux": r"\blinux|ubuntu|debian|kubernetes|\bk8s|docker|\baws\b|\bazure\b|\bdevops|virtual machine|\bssh\b|\bfirewall|\bservers?\b.*\binstall|\bsudo ",
    "AI": r"chat ?gpt|openai|\bclaude|gemini|copilot|\bllms?\b|neural network|machine learning|artificial intelligence|\bai\b|midjourney|stable diffusion",
    "Phones and PCs": r"iphone|\bipad|macbook|\bmacos|android|\bsmartphone|\bgpu|\bcpu|\bram\b|motherboard|\bmonitors?\b|keyboard|laptop|\bwindows (\d|update)|\bpc\b|\bssd\b|\bwi-?fi|\brouter|headphones|bluetooth",
    "Science": r"physics|chemistry|biology|\bblack hole|quantum|astronom|\buniverse|\bnasa\b|\bscien(ce|tist)|\bevolution\b|\batoms?\b|\bmathematic",
    "History and politics": r"\bhistory of\b|\bworld war|\bww[12]\b|\bempire\b|\bancient\b|\belections?\b|president|\bparliament|\bgovernment|\bpolitic",
    "Food": r"recipe|recette|receta|rezept|\bcook(ing|ed)?\b|\bfoods?\b|\bchefs?\b|\bpizza|burger|chicken|restaurant|noodle|\bbak(e|ing)\b|\bcakes?\b|\bpasta\b",
    "Health and body": r"symptom|\bpain\b|doctor|hospital|\bdisease|\bcovid|headache|anxiety|\badhd\b|vitamin|medicine|\binjur|surgery|\bdentist|\bpregnan|insomnia|\ballerg",
    "Fitness": r"\bgym\b|push ?ups?|workout|\bprotein\b|bench press|calisthenic|bodybuild|\bfitness|\byoga\b|\bpilates|lose weight|\bcalories?\b|jogging",
    "Beauty and clothes": r"\bhairstyle|\bhaircut|\bskin ?care|makeup|\bperfume|\bnails\b|\bsneakers|\bfashion|\boutfits?\b|\bdress(es)?\b|\bjackets?\b|\bhoodie",
    "School": r"\bexams?\b|\bexamen|\bcours\b|exercice|homework|universit|\bassignment|\blectures?\b|\bstudent|\bschool\b|\bcollege\b|\bthesis",
    "Career": r"linkedin|\bintern(ship)?\b|\bcv\b|\bresume\b|recruit|\bjob (offer|interview|search)|\bjobs\b|cover letter|\bsalary|freelanc",
    "Religion": r"\breligio|\bprayers?\b|\bgod\b|\bbible|\bchurch|\bchristian|\bjesus|\bmosque|\bislam|\bmuslim|quran|ramadan|\ballah|\bjewish|\btorah|\bhindu|\bbuddh|\btemple\b",
    "Cars": r"\bcars?\b|\bvoitures?\b|\bengine oil|\bhorsepower|\bdriving (licen|test|lesson)|\bbmw\b|mercedes|toyota|\baudi\b|\btires?\b|supercar|motorcycle",
    "Money": r"bitcoin|crypto|\bstocks?\b|\bprices?\b|paypal|\bbanks?\b|\btax(es)?\b|\bmortgage|\bloans?\b|\binvest|exchange rate|\bcoupon|\bdiscount",
    "Travel": r"\bflights?\b|\bhotels?\b|\bairbnb|\bairports?\b|\bvisa (application|requirement|for)|\bpassport|\btourist|\btravel|\bholidays? in\b|\btrain to\b|booking\.com",
    "Home and garden": r"\bfurniture|\bikea\b|\bdiy\b|\bgarden|\bhouse ?plants?|\bmattress|\bwashing machine|\bcleaning\b|\bkitchen|\bapartments?\b|\bappartement",
    "Animals": r"\bcats?\b|\bdogs?\b|\bpupp(y|ies)|\bkittens?\b|\banimals?\b|\bbirds?\b|\bwildlife|\bpets?\b|\bhorses?\b|\baquarium",
    "Memes and streamers": r"\bmemes?\b|twitch|\bstreamers?\b|\bfunny\b|\bcompilation|\breacts? to\b|\bprank|\btroll",
}
for name, more in local("topics.json").items(): TOPICS[name] = f"{TOPICS[name]}|{more}" if name in TOPICS else more
NAMES = list(TOPICS)
ODD = re.compile("[ſKıİ]")   # the only letters that ignoring case treats differently from writing in small letters


def branches(p):
    """The parts of a pattern between its outermost | signs."""
    out, depth, inside, i = [""], 0, False, 0
    while i < len(p):
        c = p[i:i + 2] if p[i] == "\\" else p[i]; i += len(c)
        if inside: inside = c != "]" or out[-1].endswith("[")
        elif c == "[": inside = True
        elif c in "()": depth += 1 if c == "(" else -1
        elif c == "|" and not depth: out.append(""); continue
        out[-1] += c
    return out


def quick(patterns):
    """One pattern that says whether any of these match small letters. Sorting the branches by first letter saves trying hundreds of them at every letter. None when a pattern is too unusual for that."""
    if any(any(ord(c) > 127 and c.lower() != c.upper() for c in p) or re.search(r"(?<!\\)[A-Z]|\(\?[^:]|\\\d", p) for p in patterns): return None
    first, rest = {"\\b": {}, "": {}}, []
    for b in (b for p in patterns for b in branches(p)):
        edge = "\\b" if b.startswith("\\b") else ""; said = b[len(edge):]
        if re.match(r"[a-z0-9 ](?![?*+{])", said): first[edge].setdefault(said[0], []).append(said[1:])
        else: rest.append(b)
    parts = [edge + "(?:" + "|".join(f"{c}(?:{'|'.join(v)})" for c, v in letters.items()) + ")" for edge, letters in first.items() if letters]
    return re.compile("|".join(parts + rest))


def anywhere(*patterns):
    """A quick test for whether any of these patterns is in a text, whatever the case."""
    slow, fast = re.compile("|".join(patterns), re.I).search, quick(patterns)
    return (lambda s: bool(slow(s) if ODD.search(s) else fast.search(s.lower()))) if fast else lambda s: bool(slow(s))


ANY, EACH = anywhere(*TOPICS.values()), [anywhere(p) for p in TOPICS.values()]
# Things said to other people are not sorted: a chat message is too short to say what it is about. Neither are songs: a title says nothing about the listener's interests.
SKIP = {"dm_sent", "dm_received", "chat_sent", "server_message", "bot_command", "voice_chat", "server_join", "server_leave", "device_access", "auto_search", "workout", "listen", "podcast", "song_skipped"}


def topics(kind, who, text, tags=()):
    if kind in SKIP: return []
    return find(f"{who} {text[:600]} {' '.join(tags)}")


@lru_cache(50000)
def find(s): return [n for n, has in zip(NAMES, EACH) if has(s)] if ANY(s) else []
