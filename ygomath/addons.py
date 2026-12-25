"""Local add-ons: screens kept on this PC only, in folders under `private/` next to the app.

`private/` is never part of the public copy or the download zip, so a copy without it simply has no add-ons and
every function here returns nothing. An add-on is a folder `private/<name>/` that may hold:

    routes.py     ROUTES = [(method, pattern, func)]: pattern is a regular expression for the whole path
                  (it must start with /api/), func(handler, *groups) answers with plain data (sent as JSON) or a
                  handler.kit.Reply. The PC page only: the phone gets 404. func may raise handler.kit.BadInput /
                  NotFound. handler.kit is the running server module: never import ygomath.server in an add-on.
    web/page.js   a module script that calls window.YGOMathAddon({name, title, icon, before, show(section)})
    web/page.css  its styles; every file under web/ is served at /addons/<name>/... (PC only)
    tests/        test_*.py files, run with the rest of the tests (tests/test_addons.py)

Add-ons never change how the app's own screens or tables work.
"""
import importlib
import re
import sys

from . import paths

DIR = paths.PROJECT / "private"
METHODS = ("GET", "POST", "PUT", "PATCH", "DELETE")
_NAME = re.compile(r"[a-z][a-z0-9_]{0,30}")
_PART = re.compile(r"[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*")
_routes = None


def names(root=None):
    """The add-ons on this PC, sorted. None when private/ is missing."""
    root = root or DIR
    if not root.is_dir():
        return []
    return sorted(p.name for p in root.iterdir() if p.is_dir() and _NAME.fullmatch(p.name))


def routes(root=None, log=None):
    """[(method, compiled pattern, func)] of every add-on's routes.py. Loaded once; an add-on that fails to load is
    left out and named in the log, so a broken add-on never stops the app."""
    global _routes
    if _routes is not None and root is None:
        return _routes
    base = root or DIR
    out = []
    for n in names(base):
        if not (base / n / "routes.py").is_file():
            continue
        try:
            if str(base.parent) not in sys.path:
                sys.path.append(str(base.parent))
            mod = importlib.import_module("%s.%s.routes" % (base.name, n))
            for method, pattern, func in mod.ROUTES:
                if method not in METHODS or not pattern.startswith("/api/") or not callable(func):
                    raise ValueError("bad route %r %r" % (method, pattern))
                out.append((method, re.compile(pattern), func))
        except Exception as e:                      # noqa: BLE001 (any failure of local code is the same to us)
            if log:
                log("Add-on %s was not loaded: %s: %s" % (n, type(e).__name__, e))
    if root is None:
        _routes = out
    return out


def web_file(path, root=None):
    """The file of /addons/<name>/<parts...>, or None."""
    parts = path.split("/")
    if len(parts) < 4 or parts[0] != "" or parts[1] != "addons" or len(parts) > 8:
        return None
    name, rest = parts[2], parts[3:]
    if name not in names(root) or not all(_PART.fullmatch(p) for p in rest):
        return None
    full = (root or DIR).joinpath(name, "web", *rest)
    return full if full.is_file() else None


def pages(root=None):
    """The add-on screens for the PC page."""
    out = []
    base = root or DIR
    for n in names(base):
        web = base / n / "web"
        if (web / "page.js").is_file():
            out.append({"name": n, "script": "/addons/%s/page.js" % n,
                        "style": "/addons/%s/page.css" % n if (web / "page.css").is_file() else None})
    return out
