"""Answers that several pages share are worked out once per database."""
import os
from functools import wraps
from .common import rows

KEPT = {}   # answers several pages need, for the database they were worked out from


def once(function):
    """Work it out for the first page that asks and give the others the same answer, until another import replaces the database. For functions that don't look at the page's choices."""
    @wraps(function)
    def ask(db, a=None):
        path = rows(db, "pragma database_list")[0][2]
        if not path: return function(db, a)
        now = (path, os.stat(path).st_mtime_ns, os.stat(path).st_size); name = f"{function.__module__}.{function.__qualname__}"
        if KEPT.get(name, (None,))[0] != now: KEPT[name] = (now, function(db, a))
        return KEPT[name][1]
    return ask
