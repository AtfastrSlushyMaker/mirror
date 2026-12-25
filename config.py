"""Where your data is. Set it with MIRROR_DATA or local/settings.json: {"data": "D:\\\\My exports"}. Anything in local/ stays off GitHub."""
import json, os
from pathlib import Path

LOCAL = Path(__file__).with_name("local")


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
