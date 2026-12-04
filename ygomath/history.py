"""Price history for the Hold or sell advice: sealed box prices of every booster set, once a month since 2024-02.

Where it comes from (research/prices.md, "History"): TCGCSV keeps one archive of TCGplayer prices per day,
https://tcgcsv.com/archive/tcgplayer/prices-YYYY-MM-DD.ppmd.7z, since 2024-02-08. TCGCSV asks: "Please do not
download an archive again once you have it." So each archive is downloaded once into data/history/archives/ and
kept; reading it again later is done from disk. We take one archive a month (the 1st), about 4 MB each.
The archives hold prices only, so the names of a set's products (to find its booster box) come from TCGCSV's
products list of that set: one request per set, kept for good. Same User-Agent and pause as prices.py.

Reading the archives needs the py7zr package (with pyppmd). It is on the owner's PC; where it is missing (the
portable zip) the page says so and everything else keeps working.

Nothing here does maths: calc.learn_hold and calc.hold_advice do that from series().
"""
import json
import re
import sqlite3
import sys
import tempfile
import threading
import types
from datetime import date, datetime, timedelta
from pathlib import Path

from . import prices

ARCHIVE_URL = "https://tcgcsv.com/archive/tcgplayer/prices-%s.ppmd.7z"
FIRST_DAY = date(2024, 2, 8)                 # the oldest archive TCGCSV has
ARCHIVE_INTERVAL = 3.0                       # seconds between two archive downloads
MAX_PRODUCT_REQUESTS = 120                   # products lists asked for in one run (TCGCSV: under 10,000 a day)
GROUPS_MAX_AGE_DAYS = 7
OLDEST_SET = "2020-01-01"                    # sets published before this are left out
ARCHIVE_MAX_BYTES = 24 * 1024 * 1024
SEALED = ("box", "pack", "case")

# booster products only: decks, tins, promos and the like don't sell like a booster box
NOT_A_BOOSTER = re.compile(
    r"structure deck|starter deck|promo|\btins?\b|prize|championship|tournament pack|speed duel|\bdeck\b|decks\b|"
    r"sneak peek|participation|special edition|premiere|demo|token|power of chaos|collection box|bundle|"
    r"yugioh day|game mat|duelist league|duelist pack|winner'?s pack|thank you pack|2-player", re.I)
SPECIAL_SET = re.compile(r"rarity collection|battles of legend|legendary|maximum gold|hidden arsenal|mega-pack|"
                         r"retro pack|25th|quarter century|ghosts from the past|pot collection|kaiba|bonanza|"
                         r"stampede|maze of|anniversary", re.I)

SCHEMA = """
CREATE TABLE IF NOT EXISTS groups (
    group_id INTEGER PRIMARY KEY, code TEXT, name TEXT NOT NULL, published TEXT, kind TEXT NOT NULL,
    products_at TEXT);
CREATE TABLE IF NOT EXISTS products (
    product_id INTEGER PRIMARY KEY, group_id INTEGER NOT NULL, name TEXT NOT NULL, kind TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS points (
    product_id INTEGER NOT NULL, day TEXT NOT NULL, market_cents INTEGER NOT NULL, PRIMARY KEY (product_id, day));
CREATE TABLE IF NOT EXISTS read_days (
    day TEXT NOT NULL, group_id INTEGER NOT NULL, PRIMARY KEY (day, group_id));
CREATE TABLE IF NOT EXISTS state (key TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


class HistoryError(Exception):
    pass


def folder(data_dir) -> Path:
    d = Path(data_dir) / "history"
    (d / "archives").mkdir(parents=True, exist_ok=True)
    return d


def connect(data_dir) -> sqlite3.Connection:
    con = sqlite3.connect(folder(data_dir) / "history.db", timeout=30, isolation_level=None)
    con.row_factory = sqlite3.Row
    con.executescript(SCHEMA)
    return con


def _get_state(con, key, default=None):
    row = con.execute("SELECT value FROM state WHERE key = ?", (key,)).fetchone()
    return json.loads(row["value"]) if row else default


def _set_state(con, key, value):
    con.execute("INSERT OR REPLACE INTO state (key, value) VALUES (?, ?)", (key, json.dumps(value)))


# ---------------------------------------------------------------------------------------------
# Which archives and which sets
# ---------------------------------------------------------------------------------------------
def days_wanted(today) -> list:
    """The first archive, then the 1st of every month, up to yesterday (a day's archive appears that evening)."""
    last = today - timedelta(days=1)
    out = [FIRST_DAY] if FIRST_DAY <= last else []
    y, m = 2024, 3
    while date(y, m, 1) <= last:
        out.append(date(y, m, 1))
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return [d.isoformat() for d in out]


def set_kind(name) -> str:
    return "special" if SPECIAL_SET.search(name or "") else "core"


def wanted_groups(groups, today) -> list:
    """Booster sets published since OLDEST_SET (and not more than 4 months ahead): [(groupId, code, name, published)]."""
    latest = (today + timedelta(days=120)).isoformat()
    out = []
    for g in groups:
        try:
            gid = int(g.get("groupId"))
        except (TypeError, ValueError):
            continue
        name = str(g.get("name") or "").strip()
        pub = str(g.get("publishedOn") or "")[:10]
        if not name or NOT_A_BOOSTER.search(name) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", pub):
            continue
        if OLDEST_SET <= pub <= latest:
            out.append((gid, str(g.get("abbreviation") or "").strip().upper()[:16], name[:200], pub))
    return out


# ---------------------------------------------------------------------------------------------
# Reading an archive
# ---------------------------------------------------------------------------------------------
class _NoCrypto:
    """Stand-in for the encryption library py7zr loads at start. TCGCSV's archives are not encrypted, so it is
    never used; if it ever were, it fails loudly instead of doing anything."""

    def __getattr__(self, name):
        raise HistoryError("this archive is encrypted, which TCGCSV's never are")


def load_py7zr():
    """The py7zr module, or None when it (or pyppmd) isn't installed."""
    try:
        import py7zr
        return py7zr
    except ModuleNotFoundError as e:
        if not str(e.name or "").startswith("Cryptodome"):
            return None
    for name in [n for n in sys.modules if n == "py7zr" or n.startswith("py7zr.")]:
        del sys.modules[name]
    for name, attrs in (("Cryptodome", {}), ("Cryptodome.Cipher", {"AES": _NoCrypto()}),
                        ("Cryptodome.Random", {"get_random_bytes": _NoCrypto()})):
        if name not in sys.modules:
            mod = types.ModuleType(name)
            mod.__dict__.update(attrs)
            sys.modules[name] = mod
    try:
        import py7zr
        return py7zr
    except ImportError:
        return None


def available() -> bool:
    py7zr = load_py7zr()
    if py7zr is None:
        return False
    try:
        import pyppmd  # noqa: F401
    except ImportError:
        return False
    return True


def read_archive(path, day, group_ids) -> dict:
    """{groupId: [price rows]} for the Yu-Gi-Oh sets asked for, from one archive file."""
    py7zr = load_py7zr()
    if py7zr is None:
        raise HistoryError("the py7zr package isn't installed, so the price archives can't be opened")
    wanted = {"%s/%d/%d/prices" % (day, prices.CATEGORY, g): g for g in group_ids}
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        with py7zr.SevenZipFile(str(path), mode="r") as z:
            names = [n for n in z.getnames() if n in wanted]          # exact names only: nothing else is written
        if not names:
            return out
        with py7zr.SevenZipFile(str(path), mode="r") as z:
            z.extract(path=tmp, targets=names)
        for n in names:
            f = Path(tmp, *n.split("/"))
            try:
                data = json.loads(f.read_bytes().decode("utf-8-sig"))
            except (OSError, ValueError):
                continue
            rows = data.get("results") if isinstance(data, dict) else None
            if isinstance(rows, list):
                out[wanted[n]] = [r for r in rows if isinstance(r, dict)]
    return out


# ---------------------------------------------------------------------------------------------
# One learning run: groups, products, archives
# ---------------------------------------------------------------------------------------------
class Progress:
    def __init__(self):
        self.lock = threading.Lock()
        self.view = {"state": "idle", "step": "", "done": 0, "total": 0, "error": None, "finished_at": None}

    def set(self, **kw):
        with self.lock:
            self.view.update(kw)

    def get(self) -> dict:
        with self.lock:
            return dict(self.view)


def update(data_dir, fetcher=None, today=None, reader=read_archive, progress=None, log=print, archive_fetcher=None):
    """Bring the history up to date. Downloads only archives it doesn't have. Returns a short summary dict."""
    today = today or date.today()
    fetcher = fetcher or prices.Fetcher()
    archive_fetcher = archive_fetcher or prices.Fetcher(interval=ARCHIVE_INTERVAL, timeout=120)
    progress = progress or Progress()
    con = connect(data_dir)
    arch = folder(data_dir) / "archives"
    try:
        # 1. the set list (at most once a week)
        fetched = _get_state(con, "groups_at")
        if not fetched or (datetime.now() - datetime.fromisoformat(fetched)).days >= GROUPS_MAX_AGE_DAYS:
            progress.set(step="Reading the list of sets")
            groups = fetcher.get_results(prices.GROUPS_URL, "set")
            with con:
                for gid, code, name, pub in wanted_groups(groups, today):
                    con.execute("INSERT INTO groups (group_id, code, name, published, kind) VALUES (?, ?, ?, ?, ?) "
                                "ON CONFLICT(group_id) DO UPDATE SET code = excluded.code, name = excluded.name, "
                                "published = excluded.published, kind = excluded.kind",
                                (gid, code, name, pub, set_kind(name)))
                _set_state(con, "groups_at", datetime.now().isoformat(timespec="seconds"))
        # 2. product names of sets not seen yet (to find each set's booster box)
        todo = [r["group_id"] for r in con.execute("SELECT group_id FROM groups WHERE products_at IS NULL "
                                                   "ORDER BY published DESC").fetchall()]
        for i, gid in enumerate(todo[:MAX_PRODUCT_REQUESTS]):
            progress.set(step="Finding the booster box of each set", done=i, total=min(len(todo), MAX_PRODUCT_REQUESTS))
            items = fetcher.get_results(prices.PRODUCTS_URL.format(group=gid), "product")
            with con:
                for p in items:
                    ext = prices._ext(p)
                    name = str(p.get("name") or "").strip()[:200]
                    if not name or str(ext.get("Number") or "").strip():
                        continue                                    # a single card
                    kind = prices.classify(name)
                    if kind in SEALED:
                        try:
                            con.execute("INSERT OR REPLACE INTO products VALUES (?, ?, ?, ?)",
                                        (int(p["productId"]), gid, name, kind))
                        except (KeyError, TypeError, ValueError):
                            continue
                con.execute("UPDATE groups SET products_at = ? WHERE group_id = ?",
                            (datetime.now().isoformat(timespec="seconds"), gid))
        # 3. the archives, one a month; each downloaded once and read for the sets not read from it yet
        known = {r["group_id"] for r in con.execute("SELECT group_id FROM groups WHERE products_at IS NOT NULL")}
        sealed_ids = {r["product_id"]: r["group_id"] for r in con.execute("SELECT product_id, group_id FROM products")}
        days = days_wanted(today)
        new_days = 0
        for i, day in enumerate(days):
            done = {r["group_id"] for r in con.execute("SELECT group_id FROM read_days WHERE day = ?", (day,))}
            need = sorted(known - done)
            if not need:
                continue
            progress.set(step="Reading the price archive of %s" % day, done=i, total=len(days))
            f = arch / ("prices-%s.ppmd.7z" % day)
            if not f.exists():
                body = archive_fetcher.get(ARCHIVE_URL % day)
                if len(body) > ARCHIVE_MAX_BYTES:
                    raise HistoryError("the archive of %s is bigger than expected" % day)
                tmp = f.with_suffix(".part")
                tmp.write_bytes(body)
                tmp.replace(f)
                new_days += 1
            rows = reader(f, day, need)
            with con:
                for gid in need:
                    for r in rows.get(gid, []):
                        try:
                            pid = int(r.get("productId"))
                        except (TypeError, ValueError):
                            continue
                        cents = prices.to_cents(r.get("marketPrice"))
                        if sealed_ids.get(pid) == gid and isinstance(cents, int) and cents > 0:
                            con.execute("INSERT OR REPLACE INTO points VALUES (?, ?, ?)", (pid, day, cents))
                    con.execute("INSERT OR IGNORE INTO read_days VALUES (?, ?)", (day, gid))
        with con:
            _set_state(con, "updated_at", datetime.now().isoformat(timespec="seconds"))
        left = len(todo) - min(len(todo), MAX_PRODUCT_REQUESTS)
        return {"days": len(days), "new_archives": new_days, "sets": len(known), "sets_left": left}
    finally:
        con.close()


# ---------------------------------------------------------------------------------------------
# What the maths reads
# ---------------------------------------------------------------------------------------------
def series(data_dir) -> list:
    """Every set with a booster box price: [{"group_id", "code", "name", "published", "kind", "box": product name,
    "points": [(day, cents), ...] oldest first}]. The box is the set's box product with the most prices."""
    f = folder(data_dir) / "history.db"
    if not f.exists():
        return []
    con = connect(data_dir)
    try:
        rows = con.execute(
            "SELECT g.group_id, g.code, g.name, g.published, g.kind, p.product_id, p.name AS box, "
            "COUNT(pt.day) AS n FROM groups g JOIN products p ON p.group_id = g.group_id AND p.kind = 'box' "
            "JOIN points pt ON pt.product_id = p.product_id GROUP BY p.product_id ORDER BY g.group_id, n DESC, "
            "p.product_id").fetchall()
        out, seen = [], set()
        for r in rows:
            if r["group_id"] in seen:
                continue
            seen.add(r["group_id"])
            pts = [(x["day"], x["market_cents"]) for x in con.execute(
                "SELECT day, market_cents FROM points WHERE product_id = ? ORDER BY day", (r["product_id"],))]
            out.append({"group_id": r["group_id"], "code": r["code"] or "", "name": r["name"],
                        "published": r["published"], "kind": r["kind"], "box": r["box"], "points": pts})
        return out
    finally:
        con.close()


def set_info(data_dir, code):
    """{"name", "published", "kind", "points"} of the set with this code (points [] when it has no box price yet),
    or None."""
    code = str(code or "").strip().upper()
    if not code or not (folder(data_dir) / "history.db").exists():
        return None
    for s in series(data_dir):
        if s["code"] == code:
            return {"name": s["name"], "published": s["published"], "kind": s["kind"], "points": s["points"]}
    con = connect(data_dir)
    try:
        r = con.execute("SELECT name, published, kind FROM groups WHERE code = ? ORDER BY published DESC",
                        (code,)).fetchone()
        return {"name": r["name"], "published": r["published"], "kind": r["kind"], "points": []} if r else None
    finally:
        con.close()


def status(data_dir) -> dict:
    """What has been learned so far, for the page."""
    f = folder(data_dir) / "history.db"
    if not f.exists():
        return {"learned": False, "archives": 0, "sets": 0, "updated_at": None}
    con = connect(data_dir)
    try:
        days = con.execute("SELECT COUNT(DISTINCT day) FROM read_days").fetchone()[0]
        sets = con.execute("SELECT COUNT(DISTINCT p.group_id) FROM points pt JOIN products p "
                           "ON p.product_id = pt.product_id AND p.kind = 'box'").fetchone()[0]
        return {"learned": days > 0 and sets > 0, "archives": days, "sets": sets,
                "updated_at": _get_state(con, "updated_at")}
    finally:
        con.close()


class Learner:
    """Runs update() in the background, one run at a time, and keeps it current: after the first run it checks
    once a day whether a new month's archive is out."""

    def __init__(self, data_dir, log=print, fetcher=None, archive_fetcher=None, reader=read_archive):
        self.data_dir, self.log = data_dir, log
        self.fetcher, self.archive_fetcher, self.reader = fetcher, archive_fetcher, reader
        self.progress = Progress()
        self._lock = threading.Lock()
        self._running = False
        self._model = None                   # (key, model) cache: the model is learned again when the data changes

    def start(self) -> bool:
        with self._lock:
            if self._running:
                return False
            self._running = True
        self.progress.set(state="running", step="Starting", done=0, total=0, error=None)
        threading.Thread(target=self._run, daemon=True, name="ygomath-history").start()
        return True

    def _run(self):
        try:
            out = update(self.data_dir, fetcher=self.fetcher, reader=self.reader, progress=self.progress,
                         log=self.log, archive_fetcher=self.archive_fetcher)
            self.progress.set(state="done", step="", finished_at=datetime.now().isoformat(timespec="seconds"),
                              summary=out)
        except Exception as e:                      # shown on the page; the server keeps running
            self.log("Price history: %s: %s" % (e.__class__.__name__, e))
            self.progress.set(state="error", error=str(e) or e.__class__.__name__)
        finally:
            with self._lock:
                self._running = False

    def keep_current(self, stop):
        """Daily check, only once the owner has learned the history the first time."""
        while not stop.wait(60 if not self.progress.get().get("finished_at") else 24 * 3600):
            if status(self.data_dir)["learned"]:
                last = self.progress.get().get("finished_at") or ""
                if last[:10] != date.today().isoformat():
                    self.start()

    def model(self, calc):
        """The learned model, learned again only when the history changed."""
        st = status(self.data_dir)
        key = (st["archives"], st["sets"], st["updated_at"])
        cached = self._model
        if cached and cached[0] == key:
            return cached[1]
        m = calc.learn_hold(series(self.data_dir), as_of=date.today().isoformat())
        self._model = (key, m)
        return m

