"""Card art: each set's booster-pack picture and its chase cards (the best hits), from YGOPRODeck, saved on this PC.

Where it comes from (checked 2026-12-03):
  - the set's card list:  https://db.ygoprodeck.com/api/v7/cardinfo.php?cardset=<set name>  -> {"data": [cards]}
  - the set picture:      https://images.ygoprodeck.com/images/sets/<CODE>.jpg  (404 when the site has none)
  - a card's art crop:    https://images.ygoprodeck.com/images/cards_cropped/<image id>.jpg
  - the list of sets:     https://db.ygoprodeck.com/api/v7/cardsets.php, a plain list of {set_name, set_code,
    num_of_cards, tcg_date, set_image (not always)}. Used ONLY when the name lookup finds nothing, to find the exact
    set name for a code; kept a week.

Rules kept here (YGOPRODeck's API guide asks for at most 20 requests a second and for images to be saved, never
hot-linked):
  - only https://db.ygoprodeck.com and https://images.ygoprodeck.com, redirects never followed;
  - at least MIN_INTERVAL (0.12 s) between two requests, our own User-Agent, a few retries;
  - every picture is saved once under <data_dir>/art/img/ and never fetched again while it is there;
  - a set's card list is fetched again after 7 days at most once; after a failed try, not again for an hour.

The art is Konami's: <data_dir>/art/ is in the git-ignored data folder and must never be committed.

Files:
  <data_dir>/art/<CODE>.json    the set's cards (every card of the set with its printings) and the chosen chase cards
  <data_dir>/art/cardsets.json  YGOPRODeck's set list, reduced to code -> names
  <data_dir>/art/img/set-<CODE>.jpg, c-<image id>.jpg   the pictures

No profit maths in this file. Prices come in from the server (whole cents) and only decide which cards are shown.
"""
import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import datetime, timedelta, timezone
from pathlib import Path

from . import db

USER_AGENT = "YGOMath/1.0 (personal seller tool)"
HOSTS = ("db.ygoprodeck.com", "images.ygoprodeck.com")
CARDINFO_URL = "https://db.ygoprodeck.com/api/v7/cardinfo.php?cardset={name}"
CARDSETS_URL = "https://db.ygoprodeck.com/api/v7/cardsets.php"
SET_IMG_URL = "https://images.ygoprodeck.com/images/sets/{code}.jpg"
CARD_IMG_URL = "https://images.ygoprodeck.com/images/cards_cropped/{id}.jpg"
MIN_INTERVAL = 0.12                       # seconds between two requests (YGOPRODeck allows 20 a second)
MAX_AGE = timedelta(days=7)               # a set's card list is fetched again after this
RETRY_AFTER = timedelta(hours=1)          # after a failed try, wait this long before the next
SETS_MAX_AGE = timedelta(days=7)          # the set list is fetched at most once in this
MAX_CARDS = 8
MAX_BAD_IMAGES = 4                        # pictures that may fail in one run before it stops trying more
MAX_BYTES = 24 * 1024 * 1024              # the biggest answer read at all
MAX_IMG_BYTES = 4 * 1024 * 1024           # the biggest picture kept
RETRY_STATUSES = {429, 500, 502, 503, 504}
NOT_FOUND_STATUSES = {400, 404}           # YGOPRODeck answers 400 for "no card matching your query"
ATTRIBUTION = "Card art from YGOPRODeck (ygoprodeck.com). Yu-Gi-Oh! card art belongs to Konami."

CODE_RE = re.compile(r"[A-Z0-9]{2,8}")
FILE_RE = re.compile(r"(set-[A-Z0-9]{2,8}|c-\d{1,10})\.jpg")

# Best first. Other spellings and rarer names are mapped onto these in _ALIASES.
RARITIES = ["Starlight Rare", "Quarter Century Secret Rare", "Platinum Secret Rare", "Ghost Rare", "Collector's Rare",
            "Prismatic Ultimate Rare", "Ultimate Rare", "Secret Rare", "Ultra Rare", "Super Rare", "Rare", "Common"]
SUPER_RANK = RARITIES.index("Super Rare")


def _letters(text) -> str:
    return re.sub(r"[^0-9a-z]", "", str(text or "").lower())


_CANON = {_letters(r): r for r in RARITIES}
_ALIASES = {
    "quartercenturyrare": "Quarter Century Secret Rare",
    "qcsecretrare": "Quarter Century Secret Rare",
    "10000secretrare": "Starlight Rare",           # as rare as a Starlight
    "ghostgoldrare": "Ghost Rare",
    "collectorsrare": "Collector's Rare",
    "prismaticcollectorsrare": "Collector's Rare",
    "prismaticsecretrare": "Secret Rare",
    "goldsecretrare": "Secret Rare",
    "secretpharaohsrare": "Secret Rare",
    "premiumgoldrare": "Ultra Rare",
    "goldrare": "Ultra Rare",
    "platinumrare": "Ultra Rare",
    "ultraparallelrare": "Ultra Rare",
    "ultrapharaohsrare": "Ultra Rare",
    "starfoilrare": "Rare",
    "mosaicrare": "Rare",
    "shatterfoilrare": "Rare",
    "shortprint": "Common",
    "supershortprint": "Common",
}


class FetchError(Exception):
    """YGOPRODeck could not be read. The message is short and plain."""


class NotFound(FetchError):
    """YGOPRODeck answered, but has no such thing (400 / 404)."""


# ---------------------------------------------------------------------------------------------
# The fetcher (the same politeness as prices.Fetcher, for YGOPRODeck's two hosts)
# ---------------------------------------------------------------------------------------------
class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise FetchError("YGOPRODeck sent us somewhere else, not followed")


_OPENER = urllib.request.build_opener(_NoRedirects)


def _urllib_transport(url, headers, timeout):
    """-> (status, lower-case headers, body). Raises OSError on network errors."""
    req = urllib.request.Request(url, headers=headers)
    try:
        with _OPENER.open(req, timeout=timeout) as r:
            body = r.read(MAX_BYTES + 1)
            return r.status, {k.lower(): v for k, v in r.headers.items()}, body
    except urllib.error.HTTPError as e:
        return e.code, {k.lower(): v for k, v in (e.headers or {}).items()}, b""


def _unpack(body, headers):
    if headers.get("content-encoding", "").lower() == "gzip" or body[:2] == b"\x1f\x8b":
        d = zlib.decompressobj(16 + zlib.MAX_WBITS)
        try:
            out = d.decompress(body, MAX_BYTES + 1)
        except zlib.error:
            raise FetchError("YGOPRODeck's reply could not be unpacked") from None
        if len(out) > MAX_BYTES or d.unconsumed_tail:
            raise FetchError("YGOPRODeck's reply is too big")
        return out
    return body


def allowed(url) -> bool:
    parts = urllib.parse.urlsplit(url)
    return parts.scheme == "https" and parts.netloc.lower() in HOSTS


class Fetcher:
    """Polite GET for YGOPRODeck only: our User-Agent, a pause between requests, a few retries.
    transport(url, headers, timeout), clock() and sleep() can be swapped in tests, so tests never use the web.
    One Fetcher is shared by every download thread, so the pause holds across threads."""

    def __init__(self, transport=None, clock=time.monotonic, sleep=time.sleep, user_agent=USER_AGENT, timeout=30,
                 retries=2, backoff=2.0, interval=MIN_INTERVAL):
        self.transport = transport or _urllib_transport
        self.clock, self.sleep = clock, sleep
        self.user_agent, self.timeout, self.retries, self.backoff, self.interval = user_agent, timeout, retries, backoff, interval
        self._last = None
        self._lock = threading.Lock()
        self.requests = 0
        self.bytes = 0

    def _wait_turn(self):
        with self._lock:
            now = self.clock()
            start = now if self._last is None else max(now, self._last + self.interval)
            self._last = start
        if start > now:
            self.sleep(start - now)

    def get(self, url) -> bytes:
        if not allowed(url):
            raise FetchError("only https://db.ygoprodeck.com and https://images.ygoprodeck.com are ever fetched")
        host = urllib.parse.urlsplit(url).netloc.lower()
        headers = {"User-Agent": self.user_agent, "Accept-Encoding": "gzip", "Accept": "application/json, image/jpeg"}
        attempt = 0
        while True:
            self._wait_turn()
            with self._lock:
                self.requests += 1
            try:
                status, rh, body = self.transport(url, headers, self.timeout)
            except FetchError:
                raise
            except (OSError, ValueError) as e:
                if attempt >= self.retries:
                    raise FetchError("could not reach %s (%s)" % (host, e.__class__.__name__)) from None
                self.sleep(self.backoff * (2 ** attempt))
                attempt += 1
                continue
            if status in RETRY_STATUSES and attempt < self.retries:
                self.sleep(self.backoff * (2 ** attempt))
                attempt += 1
                continue
            if status in NOT_FOUND_STATUSES:
                raise NotFound("%s has no such thing (answer %s)" % (host, status))
            if status != 200:
                raise FetchError("%s answered with error %s" % (host, status))
            if len(body) > MAX_BYTES:
                raise FetchError("YGOPRODeck's reply is too big")
            with self._lock:
                self.bytes += len(body)
            return _unpack(body, rh)

    def get_json(self, url):
        try:
            return json.loads(self.get(url).decode("utf-8-sig"))
        except ValueError:
            raise FetchError("YGOPRODeck's answer is not readable") from None


# ---------------------------------------------------------------------------------------------
# Reading YGOPRODeck's answers, and choosing the chase cards
# ---------------------------------------------------------------------------------------------
def rarity_name(text):
    """A rarity as spelled anywhere (YGOPRODeck quirks like 'PLatinum Secret Rare', TCGplayer's 'Super Rare
    (1st Edition)') -> one of RARITIES, or None when unknown."""
    t = re.sub(r"\s*\([^()]*\)\s*$", "", str(text or "")).strip() or str(text or "")
    k = _letters(t)
    return _CANON.get(k) or _ALIASES.get(k)


def rarity_rank(text) -> int:
    """0 = the best rarity; unknown rarities rank below Common."""
    r = rarity_name(text)
    return RARITIES.index(r) if r else len(RARITIES)


def _rarity_key(text):
    return rarity_name(text) or _letters(text)


def norm_name(name) -> str:
    """Card name for matching: case and punctuation ignored, trailing '(Starlight Rare)'-style parts dropped."""
    s = str(name or "")
    while True:
        t = re.sub(r"\s*\([^()]*\)\s*$", "", s)
        if t == s or not t.strip():
            break
        s = t
    return re.sub(r"[\W_]+", " ", s.casefold()).strip()


def _trailing_rarity(name):
    for part in reversed(re.findall(r"\(([^()]*)\)", str(name or ""))):
        r = rarity_name(part)
        if r:
            return r
    return None


def _int_id(value):
    if isinstance(value, bool):
        return None
    try:
        n = int(value)
    except (TypeError, ValueError):
        return None
    return n if 0 < n < 10 ** 10 else None


def parse_cards(data, code) -> list:
    """YGOPRODeck's cardinfo answer -> [{"name", "id" (the first picture's id), "printings": [[number, rarity]]}],
    only printings of THIS set (number starts with CODE-). Cards with no printing in the set are left out."""
    if not isinstance(data, dict) or not isinstance(data.get("data"), list):
        raise FetchError("YGOPRODeck's card list has a new shape")
    prefix = code.upper() + "-"
    out = []
    for card in data["data"]:
        if not isinstance(card, dict):
            continue
        name = str(card.get("name") or "").strip()[:200]
        imgs = card.get("card_images")
        img_id = None
        if isinstance(imgs, list) and imgs and isinstance(imgs[0], dict):
            img_id = _int_id(imgs[0].get("id"))
        if img_id is None:
            img_id = _int_id(card.get("id"))
        if not name or img_id is None:
            continue
        printings = []
        for s in card.get("card_sets") or []:
            if not isinstance(s, dict):
                continue
            number = str(s.get("set_code") or "").strip().upper()[:40]
            if not number.startswith(prefix):
                continue
            p = [number, str(s.get("set_rarity") or "").strip()[:80]]
            if p not in printings:
                printings.append(p)
        if printings:
            out.append({"name": name, "id": img_id, "printings": printings})
    return out


def _price_index(prices):
    """-> ({(name, rarity): cents}, {name: highest cents}). Keeps the higher price when a name/rarity repeats
    (1st Edition and Unlimited)."""
    exact, by_name = {}, {}
    for p in prices or ():
        if not isinstance(p, dict):
            continue
        cents = p.get("market_cents")
        if isinstance(cents, bool) or not isinstance(cents, int) or cents <= 0:
            continue
        raw = str(p.get("name") or "")
        name = norm_name(raw)
        if not name:
            continue
        rk = rarity_name(p.get("rarity")) or _trailing_rarity(raw) or (_letters(p.get("rarity")) or None)
        if rk:
            exact[(name, rk)] = max(cents, exact.get((name, rk), 0))
        by_name[name] = max(cents, by_name.get(name, 0))
    return exact, by_name


def choose(cards, prices=(), exclude=(), limit=MAX_CARDS) -> list:
    """The chase cards of a set, best first: price known and higher first, then the better rarity, then the name.
    Each card counts once, with its best printing in the set. Only Super Rare and better while there are `limit` of
    them; else the rest fill up. limit=None -> every card, in that order."""
    exact, by_name = _price_index(prices)
    picks = []
    for c in cards:
        if c["id"] in exclude:
            continue
        n = norm_name(c["name"])
        best = None
        for number, rarity in c["printings"]:
            cents = exact.get((n, _rarity_key(rarity)))
            if cents is None and len(c["printings"]) == 1:
                cents = by_name.get(n)
            rank = rarity_rank(rarity)
            key = (cents is not None, cents or 0, -rank)
            if best is None or key > best[0]:
                best = (key, number, rarity, cents, rank)
        _, number, rarity, cents, rank = best
        picks.append({"name": c["name"], "rarity": rarity_name(rarity) or rarity, "market_cents": cents,
                      "id": c["id"], "number": number, "_rank": rank})
    picks.sort(key=lambda p: (p["market_cents"] is None, -(p["market_cents"] or 0), p["_rank"], p["name"].lower()))
    top = [p for p in picks if p["_rank"] <= SUPER_RANK]
    if limit is None or len(top) < limit:
        top += [p for p in picks if p["_rank"] > SUPER_RANK]
    for p in top:
        del p["_rank"]
    return top if limit is None else top[:limit]


def _set_map(data) -> dict:
    """cardsets.php's list -> {CODE: [set names, the biggest set first]}."""
    if not isinstance(data, list):
        raise FetchError("YGOPRODeck's set list has a new shape")
    found = {}
    for s in data:
        if not isinstance(s, dict):
            continue
        code = str(s.get("set_code") or "").strip().upper()
        name = str(s.get("set_name") or "").strip()[:200]
        if CODE_RE.fullmatch(code) and name:
            n = _int_id(s.get("num_of_cards")) or 0
            found.setdefault(code, []).append((-n, name))
    return {code: [name for _, name in sorted(v)] for code, v in found.items()}


def _code(code):
    c = str(code or "").strip().upper()
    return c if CODE_RE.fullmatch(c) else None


def _friendly_time(dt):
    return dt.astimezone().strftime("%Y-%m-%d %H:%M") if dt else "an unknown time"


# ---------------------------------------------------------------------------------------------
# The art store
# ---------------------------------------------------------------------------------------------
class Art:
    """Card art per set code. status() never touches the network; ensure() starts at most one background download
    per code; refresh_now() does the same work right away. Safe to call from many request threads."""

    def __init__(self, data_dir, fetcher=None, log=None, now=None):
        self.dir = Path(data_dir) / "art"
        self.img_dir = self.dir / "img"
        self.fetcher = fetcher or Fetcher()
        self.log = log or (lambda text: None)
        if now is None:
            self._now = lambda: datetime.now(timezone.utc)
        elif callable(now):
            self._now = now
        else:
            fixed = db.parse_iso(now)
            self._now = lambda: fixed
        self._cond = threading.Condition(threading.RLock())
        self._busy = {}            # code -> the thread doing its download (or "sync" for refresh_now)
        self._docs = {}            # code -> the saved doc (or None), read from disk once
        self._sets_lock = threading.Lock()
        self._sets_failed_at = None

    # ---- files -----------------------------------------------------------------------------------
    def file(self, name):
        """The saved picture called `name`, or None. Only names like set-BETB.jpg and c-12345678.jpg."""
        if not isinstance(name, str) or not FILE_RE.fullmatch(name):
            return None
        p = self.img_dir / name
        try:
            if p.resolve().parent != self.img_dir.resolve() or not p.is_file():
                return None
        except OSError:
            return None
        return p

    def _has(self, name):
        return (self.img_dir / name).is_file()

    def _write_atomic(self, path, data: bytes):
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name("%s.%d.tmp" % (path.name, threading.get_ident()))
        try:
            with open(tmp, "wb") as f:
                f.write(data)
            os.replace(tmp, path)
        finally:
            if tmp.exists():
                try:
                    tmp.unlink()
                except OSError:
                    pass

    def _doc(self, code):
        with self._cond:
            if code not in self._docs:
                doc = None
                try:
                    doc = json.loads((self.dir / ("%s.json" % code)).read_text(encoding="utf-8"))
                except (OSError, ValueError):
                    pass
                self._docs[code] = doc if isinstance(doc, dict) else None
            return self._docs[code]

    def _save(self, code, doc):
        with self._cond:
            self._write_atomic(self.dir / ("%s.json" % code),
                               json.dumps(doc, ensure_ascii=False, indent=1, allow_nan=False).encode("utf-8"))
            self._docs[code] = doc

    # ---- what the page is shown ------------------------------------------------------------------
    def status(self, code) -> dict:
        c = _code(code)
        if not c:
            return {"code": str(code or "")[:20] or None, "state": "none", "set_name": None, "set_image": None,
                    "cards": [], "fetched_at": None,
                    "note": "This product has no set code, so there is no card art for it."}
        with self._cond:
            doc = self._doc(c) or {}
            fetching = c in self._busy
        cards = []
        for card in doc.get("cards") or []:
            img = "c-%d.jpg" % card["id"]
            if self._has(img):
                cards.append({"name": card["name"], "rarity": card["rarity"], "market_cents": card.get("market_cents"),
                              "img": "/art/" + img, "id": card["id"], "number": card.get("number", "")})
        set_img = "set-%s.jpg" % c
        fetched_at = doc.get("fetched_at")
        failed = db.parse_iso(doc.get("failed_at"))
        error = doc.get("error") or "an unknown problem"
        again = _friendly_time(failed + RETRY_AFTER) if failed else ""
        if fetching:
            state = "fetching"
            note = "Getting the card art from YGOPRODeck..."
        elif fetched_at:
            state = "ready"
            note = "Card art from YGOPRODeck, saved %s." % fetched_at[:10]
            if not cards:
                note += " No card pictures could be saved for this set."
            if failed and doc.get("failed_at") > fetched_at:
                note += " The last try to update it failed (%s); it will try again after %s." % (error, again)
        elif failed:
            state = "error"
            note = "%s It will try again after %s." % (doc.get("error_note") or
                                                      "Couldn't get the card art from YGOPRODeck (%s)." % error, again)
        else:
            state = "missing"
            note = "No card art is saved for %s yet." % c
        return {"code": c, "state": state, "set_name": doc.get("set_name"),
                "set_image": "/art/" + set_img if self._has(set_img) else None,
                "cards": cards, "fetched_at": fetched_at, "note": note}

    # ---- starting the work ---------------------------------------------------------------------
    def _plan(self, code, prices):
        """None (nothing to do), 'full' (fetch the card list) or 'images' (only download missing pictures).
        Called with the lock held. May re-rank the saved cards by new prices without the network."""
        doc = self._doc(code)
        now = self._now()
        failed = db.parse_iso((doc or {}).get("failed_at"))
        if failed and now - failed < RETRY_AFTER:
            return None
        fetched = db.parse_iso((doc or {}).get("fetched_at"))
        if not doc or not fetched or now - fetched > MAX_AGE:
            return "full"
        if prices:
            chosen = choose(doc.get("all") or [], prices, exclude=set(doc.get("bad") or []))
            if [(p["id"], p["market_cents"]) for p in chosen] != \
                    [(p["id"], p.get("market_cents")) for p in doc.get("cards") or []]:
                if all(self._has("c-%d.jpg" % p["id"]) for p in chosen):
                    self._save(code, dict(doc, cards=chosen))
                    return None
                return "images"
        if any(not self._has("c-%d.jpg" % p["id"]) for p in doc.get("cards") or []):
            return "images"
        return None

    def ensure(self, code, set_name, prices=()) -> dict:
        """Start ONE background download for this code when its art is missing, older than 7 days, or the cards to
        show changed with new prices (and the last failed try is over an hour ago). Returns status(code) at once."""
        c = _code(code)
        if c:
            prices = list(prices or ())
            with self._cond:
                if c not in self._busy:
                    mode = self._plan(c, prices)
                    if mode:
                        t = threading.Thread(target=self._run, args=(c, set_name, prices, mode), daemon=True,
                                             name="art-%s" % c)
                        self._busy[c] = t
                        t.start()
        return self.status(code)

    def refresh_now(self, code, set_name, prices=()) -> dict:
        """The same work, synchronous, whatever the cache's age (for tests and a manual 'Update art')."""
        c = _code(code)
        if c:
            with self._cond:
                while c in self._busy:
                    self._cond.wait()
                self._busy[c] = "sync"
            try:
                self._work(c, set_name, list(prices or ()), "full")
            finally:
                with self._cond:
                    self._busy.pop(c, None)
                    self._cond.notify_all()
        return self.status(code)

    def wait(self, code=None, timeout=None) -> bool:
        """Wait until no download runs (for `code`, or for any). False on timeout."""
        c = _code(code) if code else None
        end = None if timeout is None else time.monotonic() + timeout
        with self._cond:
            while (c in self._busy) if c else self._busy:
                left = None if end is None else end - time.monotonic()
                if left is not None and left <= 0:
                    return False
                self._cond.wait(left)
        return True

    def _run(self, code, set_name, prices, mode):
        try:
            self._work(code, set_name, prices, mode)
        finally:
            with self._cond:
                self._busy.pop(code, None)
                self._cond.notify_all()

    # ---- the work ----------------------------------------------------------------------------------
    def _fail(self, code, doc, now, error, note=None):
        doc = dict(doc or {}, code=code, failed_at=db.now_iso(now), error=error, error_note=note)
        self._save(code, doc)
        self.log("art %s: %s" % (code, note or error))

    def _work(self, code, set_name, prices, mode):
        try:
            self._do_work(code, set_name, prices, mode)
        except Exception as e:      # a bug must not kill the server thread silently or retry forever
            self._fail(code, self._doc(code), self._now(), "unexpected %s" % e.__class__.__name__)

    def _do_work(self, code, set_name, prices, mode):
        doc = dict(self._doc(code) or {})
        now = self._now()
        set_name = str(set_name or "").strip()[:200]
        if mode == "full" or not doc.get("all"):
            try:
                cards, used = self._card_list(code, set_name)
            except FetchError as e:
                return self._fail(code, doc, now, str(e))
            if not cards:
                return self._fail(code, doc, now, "no such set",
                                  "YGOPRODeck has no set with the code %s%s, so there is no card art for it."
                                  % (code, " (looked for '%s')" % set_name if set_name else ""))
            doc.update(code=code, set_name=used, all=cards, bad=[], fetched_at=db.now_iso(now), set_image_missing=False)
        doc["asked_name"] = set_name
        error = None
        try:
            set_img = "set-%s.jpg" % code
            if not self._has(set_img) and not doc.get("set_image_missing"):
                try:
                    self._download(SET_IMG_URL.format(code=code), set_img)
                except NotFound:
                    doc["set_image_missing"] = True
            bad = set(doc.get("bad") or [])
            chosen, failures = [], 0
            for card in choose(doc["all"], prices, exclude=bad, limit=None):
                if len(chosen) >= MAX_CARDS or failures >= MAX_BAD_IMAGES:
                    break
                img = "c-%d.jpg" % card["id"]
                if not self._has(img):
                    try:
                        self._download(CARD_IMG_URL.format(id=card["id"]), img)
                    except NotFound:
                        bad.add(card["id"])
                        failures += 1
                        self.log("art %s: no picture for %s (%d)" % (code, card["name"], card["id"]))
                        continue
                chosen.append(card)
            doc["bad"] = sorted(bad)
        except FetchError as e:
            error = str(e)
            # keep what is on disk: the cards whose pictures are there, in the new order
            chosen = [c for c in choose(doc["all"], prices, exclude=set(doc.get("bad") or []), limit=None)
                      if self._has("c-%d.jpg" % c["id"])][:MAX_CARDS]
        doc["cards"] = chosen
        if error:
            return self._fail(code, doc, now, error)
        doc.update(failed_at=None, error=None, error_note=None)
        self._save(code, doc)
        self.log("art %s: %d chase cards saved (%s)" % (code, len(chosen), doc.get("set_name")))

    def _download(self, url, name):
        body = self.fetcher.get(url)
        if body[:3] != b"\xff\xd8\xff":
            raise NotFound("not a JPEG picture")
        if len(body) > MAX_IMG_BYTES:
            raise NotFound("picture too big")
        self._write_atomic(self.img_dir / name, body)

    def _cards_for(self, code, name):
        if not name:
            return []
        try:
            data = self.fetcher.get_json(CARDINFO_URL.format(name=urllib.parse.quote(name, safe="")))
        except NotFound:
            return []
        if isinstance(data, dict) and "error" in data and "data" not in data:
            return []
        return parse_cards(data, code)

    def _card_list(self, code, set_name):
        """-> (cards, the set name that found them). The name the server knows first; when that finds nothing,
        the names YGOPRODeck's set list gives for the code."""
        cards = self._cards_for(code, set_name)
        if cards:
            return cards, set_name
        for name in self._set_names(code)[:3]:
            if name.lower() == set_name.lower():
                continue
            cards = self._cards_for(code, name)
            if cards:
                return cards, name
        return [], None

    def _set_names(self, code):
        """Names YGOPRODeck gives a set code, from its set list (fetched at most once a week)."""
        path = self.dir / "cardsets.json"
        with self._sets_lock:
            now = self._now()
            doc = None
            try:
                doc = json.loads(path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                pass
            if not isinstance(doc, dict) or not isinstance(doc.get("sets"), dict):
                doc = None
            fetched = db.parse_iso((doc or {}).get("fetched_at"))
            stale = not fetched or now - fetched > SETS_MAX_AGE
            recently_failed = self._sets_failed_at and now - self._sets_failed_at < RETRY_AFTER
            if stale and not recently_failed:
                try:
                    doc = {"fetched_at": db.now_iso(now), "sets": _set_map(self.fetcher.get_json(CARDSETS_URL))}
                    self._write_atomic(path, json.dumps(doc, ensure_ascii=False, allow_nan=False).encode("utf-8"))
                except FetchError:
                    self._sets_failed_at = now
                    if doc is None:
                        raise
            names = (doc or {}).get("sets", {}).get(code) or []
            return [n for n in names if isinstance(n, str)]
