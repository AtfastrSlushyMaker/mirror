"""Telltale words per language, used to guess languages and the tone of a chat. Add a language by adding one entry.
say: words that give the language away. warm, insult, laugh, contest, kin: tone. Everything is matched in lower case."""
import re

LANGUAGES = {
    "English": {"say": r"the|you|is|what|and|to|it|my|this|why|how|for|that|yeah|are", "warm": r"love (you|u|ya)|miss (you|u)|proud of you|thank (you|u)|thanks|take care|good night|gn|congrats\w*|happy birthday", "insult": r"idiots?|stupid|dumb|moron|loser|shut up|stfu|fuck (you|off|u)|bitch|asshole|hate (you|u)|clown|trash|pathetic|disgusting",
                "laugh": r"(?:a?ha){2,}h?|lo+l|lmf?ao+|rofl|xd+", "contest": r"1v1|rank(ed)?|you lost|i won|we won|beat (you|u|me)|rematch|noob|ez|carried|skill issue|better than you|score", "kin": r"mom|mum|mommy|dad|daddy|grandma|grandpa|aunt(ie)?|uncle"},
    "French": {"say": r"je|tu|est|pas|les|des|une|pour|avec|c'est|oui|mais|dans|bonjour|merci", "warm": r"je t'aime|jtm|tu me manques|merci|bonne nuit|bon courage|félicitations|joyeux anniversaire", "insult": r"connard|connasse|con|salope|ta gueule|tg|abruti|débile|imbécile|ferme[- ]la", "laugh": r"mdr+|ptdr+|jpp", "contest": r"j'ai gagné|t'as perdu|revanche|classement", "kin": r"maman|papa|tata|tonton|mamie|papi"},
    "Spanish": {"say": r"que|el|los|las|una|para|con|pero|muy|hola|gracias|estoy", "warm": r"te quiero|te amo|te extraño|gracias|buenas noches|felicidades", "insult": r"idiota|estúpido|estupido|imbécil|gilipollas|pendejo|cállate", "laugh": r"(?:ja){2,}", "contest": r"gané|perdiste|revancha", "kin": r"mamá|papá|abuela|abuelo|tía|tío"},
    "German": {"say": r"ich|du|ist|nicht|und|das|die|der|ein|wir|aber|danke", "warm": r"liebe dich|vermisse dich|danke|gute nacht|glückwunsch", "insult": r"idiot|arschloch|dumm|halt die fresse|vollidiot", "laugh": r"(?:ha){2,}", "contest": r"gewonnen|verloren|revanche", "kin": r"mama|papa|oma|opa|tante|onkel"},
    "Portuguese": {"say": r"você|vc|não|uma|para|com|mas|muito|obrigad[oa]|estou", "warm": r"te amo|saudades?|obrigad[oa]|boa noite|parabéns", "insult": r"idiota|burro|otário|cala a boca", "laugh": r"k{4,}|(?:rs){2,}", "contest": r"ganhei|perdeu|revanche", "kin": r"mãe|pai|vó|vô|tia|tio"},
    "Arabic": {"say": r"[\u0600-\u06ff]{2,}", "warm": r"أحبك|بحبك|نحبك|توحشتك|شكرا|تصبح على خير|مبروك", "insult": r"غبي|حمار|كلب|اسكت", "laugh": r"ه{3,}|خ{3,}", "contest": r"ربحت|خسرت", "kin": r"ماما|بابا|أمي|امي|أبي|جدتي|خالتي|عمتي"},
    "Arabic in Latin letters": {"say": r"[a-z]*[a-z][379][a-z]\w*|ena|enti|enta|chnowa|chnia|barcha|bech|mch|kif|wallah|sahbi|bahi|fama|hedha|yezi|lezem|inta|ana|shu|mesh|3ala", "warm": r"n?7eb+[ie]?k|nhebb?ek|twa7(a|e)cht?ek|habib\w*|7abib\w*|3aychek|ya3tik essa7a|mabrouk", "insult": r"bhim|7mar|hmar|kalb|sakker fomm?ek|zebbi|nayek|9a7ba|ma?nyou?k", "laugh": r"h{4,}|(?:he){3,}", "contest": r"rba7t|khsert|ghlebtek", "kin": r"mama|baba|ommi|omi|bou(ya|ye)|khalti|3amti|jaddi|memmti"},
}
ANY = {tone: re.compile(r"(?<!\w)(?:" + "|".join(v[tone] for v in LANGUAGES.values()) + r")(?!\w)") for tone in ("warm", "insult", "laugh", "contest")}
SAY = {k: re.compile(rf"(?<!\w)(?:{v['say']})(?!\w)") for k, v in LANGUAGES.items()}
KIN = "|".join(v["kin"] for v in LANGUAGES.values())
CALLED = re.compile(rf"^(?:hey|hi|hello|salut|allo|yes|ok|ya|ey|oui|non|no|bonjour|sbah el khir|aslema)?\s*(?:{KIN})(?!\w)|(?<!my )(?<!your )(?<!his )(?<!her )(?<!\w)(?:{KIN})[\s!?.]*$")   # said to someone, not about someone
KIN_NAME = re.compile(rf"(?<!\w)(?:{KIN})(?!\w)")
HEARTS, LAUGHS = re.compile("[❤♥😍😘🥰💕💖💗💙💚💛🧡💜🤍🖤]"), re.compile("[😂🤣😆😹]")


def language(text):
    """The language with the most telltale words, or None when there are none."""
    n = {k: len(v.findall(text.lower())) for k, v in SAY.items()}; best = max(n, key=n.get)
    return best if n[best] else None


def tone(text):
    """Which of warm, insult, laugh, contest and kin a message holds."""
    t = text.lower(); out = {k for k, v in ANY.items() if v.search(t)}
    if HEARTS.search(t): out.add("warm")
    if LAUGHS.search(t): out.add("laugh")
    if len(t) < 60 and CALLED.search(t.strip()): out.add("kin")
    return out
