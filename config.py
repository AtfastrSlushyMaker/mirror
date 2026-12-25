"""Where your data is. Set it with MIRROR_DATA or local/settings.json: {"data": "D:\\\\My exports"}. Anything in local/ stays off GitHub."""
import json, os, time
from pathlib import Path

DOCKER = os.environ.get("MIRROR_DOCKER") == "1"   # set in the Dockerfile: the data is in a volume, and the clock is told by the browser
LOCAL = Path(os.environ.get("MIRROR_LOCAL") or Path(__file__).with_name("local"))


def local(name):
    """A JSON file from local/, or an empty dict."""
    f = LOCAL / name
    return json.loads(f.read_text("utf-8")) if f.is_file() else {}


DATA = Path(os.environ.get("MIRROR_DATA") or local("settings.json").get("data") or Path.home() / "Mirror")
DB = Path(not os.environ.get("MIRROR_DATA") and local("settings.json").get("db") or DATA / "mirror.db")   # stays where it is when another folder is chosen


def remember(**new):
    """Keep a choice made on the Connect page, next to whatever else is in the file."""
    LOCAL.mkdir(exist_ok=True); f, part = LOCAL / "settings.json", LOCAL / "settings.json.new"
    part.write_text(json.dumps({**local("settings.json"), **new}, ensure_ascii=False, indent=1), "utf-8"); part.replace(f)


def zone(said=None):
    """The time zone in a container, which has no clock of its own. The browser tells it once, before the first import, and it's kept with the data. TZ in the environment wins."""
    if not DOCKER: return None
    if os.environ.get("TZ"): return os.environ["TZ"]
    kept = local("settings.json").get("zone"); name = kept or said
    if not name: return None
    from zoneinfo import available_timezones
    if name not in available_timezones(): return None
    if not kept: remember(zone=name)
    os.environ["TZ"] = name; time.tzset(); return name   # an import is its own program and gets it too
