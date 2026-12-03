"""Prices: TCGplayer market prices from TCGCSV's free daily copy, the user's own typed prices, and (for single
cards) Yugioh_NewsBot's database, read-only.

TCGCSV's rules (https://tcgcsv.com/docs, /faq; quoted in research/prices.md A1) and how each is kept here:
  - "Set a custom User-Agent header for all requests": USER_AGENT below, on every request.
  - "Include a time.sleep(100ms) in your update loop": MIN_INTERVAL (0.15 s) between two requests.
  - "Check last-updated.txt first" / "Only trigger a full sync if the timestamp is newer": it is the first request
    of every update; a set is fetched again only when the stamp is newer than that set's last good fetch.
  - "updated exactly once per day. There is no benefit to polling more frequently": a set is checked at most
    once in 20 hours (MIN_HOURS), whatever the button is pressed.
  - "more than 10,000 requests in a 24 hour period may be banned": this program stops at MAX_REQUESTS_PER_DAY (200).
  - "Save the responses to disk, store the results in a DB": every price goes into the prices table (on change).
  - "Don't make requests to TCGCSV directly from user-facing applications": only this server fetches, only when
    the user presses Update prices; the page reads the saved copy.
One update of one set = last-updated.txt + products + prices (+ the group list when the set's id is not known):
3 or 4 small requests.

Offline, throttled or changed format: nothing is lost; the last saved prices are shown with their date and a
plain message. A price can always be typed by hand (source 'manual'), which then wins over the fetched one.

The fetcher and the product reading follow Yugioh_NewsBot's newsbot/http.py (Fetcher) and
newsbot/sources/tcgcsv.py (copied in spirit, not imported; here the products WITHOUT a card number, the sealed
boxes and packs, are the ones that matter).

Dollars from the web become whole cents here (Decimal, half up). No profit maths in this file.
"""
import json
import re
import sqlite3
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zlib
from datetime import timedelta
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from pathlib import Path

from . import db

USER_AGENT = "YGOMath/1.0 (personal seller tool)"
HOST = "tcgcsv.com"
CATEGORY = 2                                   # Yu-Gi-Oh on TCGplayer
LAST_UPDATED_URL = "https://tcgcsv.com/last-updated.txt"
GROUPS_URL = "https://tcgcsv.com/tcgplayer/%d/groups" % CATEGORY
PRODUCTS_URL = "https://tcgcsv.com/tcgplayer/%d/{group}/products" % CATEGORY
PRICES_URL = "https://tcgcsv.com/tcgplayer/%d/{group}/prices" % CATEGORY
MIN_INTERVAL = 0.15                            # seconds between two requests (TCGCSV asks for 0.1)
MIN_HOURS = 20                                 # a set is checked at most once in this many hours
MAX_REQUESTS_PER_DAY = 200
GROUPS_MAX_AGE_DAYS = 7
MAX_BYTES = 24 * 1024 * 1024
RETRY_STATUSES = {429, 500, 502, 503, 504}
NEWSBOT_MAX_AGE_DAYS = 3                       # older than this: use our own TCGCSV copy for single cards
STALE_DAYS = 2                                 # a price older than this is shown as old
STATE_KEY = "tcgcsv"
ATTRIBUTION = "Prices: TCGplayer market prices from TCGCSV (tcgcsv.com), a free daily copy."
SEALED_KINDS = ("box", "pack", "case", "tin", "other")

_update_lock = threading.Lock()


class FetchError(Exception):
    """The price site could not be read. The message is short and plain."""


class BadPrice(ValueError):
    """A typed price we refuse, with a plain-words message."""


# ---------------------------------------------------------------------------------------------
# The fetcher
# ---------------------------------------------------------------------------------------------
class _NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise FetchError("the price site sent us somewhere else, not followed")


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
            raise FetchError("the price site's reply could not be unpacked") from None
        if len(out) > MAX_BYTES or d.unconsumed_tail:
            raise FetchError("the price site's reply is too big")
        return out
    return body


class Fetcher:
    """Polite GET for tcgcsv.com only: our User-Agent, a pause between requests, a few retries.
    transport(url, headers, timeout), clock() and sleep() can be swapped in tests, so tests never use the web."""

    def __init__(self, transport=None, clock=time.monotonic, sleep=time.sleep, user_agent=USER_AGENT, timeout=30,
                 retries=2, backoff=2.0, interval=MIN_INTERVAL):
        self.transport = transport or _urllib_transport
        self.clock, self.sleep = clock, sleep
        self.user_agent, self.timeout, self.retries, self.backoff, self.interval = user_agent, timeout, retries, backoff, interval
        self._last = None
        self._lock = threading.Lock()
        self.requests = 0

    def _wait_turn(self):
        with self._lock:
            now = self.clock()
            start = now if self._last is None else max(now, self._last + self.interval)
            self._last = start
        if start > now:
            self.sleep(start - now)

    def get(self, url) -> bytes:
        parts = urllib.parse.urlsplit(url)
        if parts.scheme != "https" or parts.netloc.lower() != HOST:
            raise FetchError("only https://%s is ever fetched" % HOST)
        headers = {"User-Agent": self.user_agent, "Accept-Encoding": "gzip", "Accept": "application/json, text/plain"}
        attempt = 0
        while True:
            self._wait_turn()
            self.requests += 1
            try:
                status, rh, body = self.transport(url, headers, self.timeout)
            except FetchError:
                raise
            except (OSError, ValueError) as e:
                if attempt >= self.retries:
                    raise FetchError("could not reach %s (%s)" % (HOST, e.__class__.__name__)) from None
                self.sleep(self.backoff * (2 ** attempt))
                attempt += 1
                continue
            if status in RETRY_STATUSES and attempt < self.retries:
                self.sleep(self.backoff * (2 ** attempt))
                attempt += 1
                continue
            if status != 200:
                raise FetchError("%s answered with error %s" % (HOST, status))
            if len(body) > MAX_BYTES:
                raise FetchError("the price site's reply is too big")
            return _unpack(body, rh)

    def get_text(self, url) -> str:
        return self.get(url).decode("utf-8", errors="replace")

    def get_results(self, url, what) -> list:
        try:
            data = json.loads(self.get(url).decode("utf-8-sig"))
        except ValueError:
            raise FetchError("the %s list from %s is not readable" % (what, HOST)) from None
        if not isinstance(data, dict) or not isinstance(data.get("results"), list):
            raise FetchError("the %s list from %s has a new shape" % (what, HOST))
        return [x for x in data["results"] if isinstance(x, dict)]


# ---------------------------------------------------------------------------------------------
# Reading TCGCSV's lists
# ---------------------------------------------------------------------------------------------
def to_cents(value):
    """Dollars from a price list -> whole cents (half up). None for missing, zero, negative or not-a-number:
    'no price' is never stored as $0."""
    if value is None or isinstance(value, bool):
        return None
    try:
        d = Decimal(str(value))
    except (InvalidOperation, ValueError):
        return None
    if not d.is_finite() or d <= 0:
        return None
    return int((d * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def parse_updated(text):
    """'2026-12-02T20:05:44+0000' -> '2026-12-02T20:05:44Z', or None."""
    t = re.sub(r"([+-]\d{2})(\d{2})$", r"\1:\2", (text or "").strip())
    dt = db.parse_iso(t)
    return db.now_iso(dt) if dt else None


def _ext(product) -> dict:
    out = {}
    for e in product.get("extendedData") or []:
        if isinstance(e, dict) and e.get("name"):
            out[e["name"]] = e.get("value")
    return out


def classify(name) -> str:
    """What kind of sealed product a TCGplayer product name is: box, pack, case, tin or other."""
    n = " " + re.sub(r"[^a-z0-9]+", " ", (name or "").lower()) + " "
    if " case " in n or " display " in n:
        return "case"
    if " tin " in n or " tins " in n:
        return "tin"
    if " booster box " in n:
        return "box"
    if " booster pack " in n or " mega pack " in n:
        return "pack"
    if " tuck box " in n or " mini box " in n or " deck box " in n:
        return "other"
    if " box " in n:
        return "box"
    if " pack " in n:
        return "pack"
    return "other"


def parse_products(products, prices, set_code) -> list:
    """Join TCGCSV's product list and price list for one set into rows for the prices table.
    A product with no card number is a sealed item (kind box/pack/case/tin/other); one with a number and a rarity
    is a single card (kind 'single'). A missing market price stays None (never filled in)."""
    by_id = {}
    for p in products:
        try:
            by_id[int(p["productId"])] = p
        except (KeyError, TypeError, ValueError):
            continue
    rows = []
    for row in prices:
        try:
            p = by_id.get(int(row.get("productId")))
        except (TypeError, ValueError):
            continue
        if p is None:
            continue
        ext = _ext(p)
        number = str(ext.get("Number") or "").strip().upper()
        rarity = str(ext.get("Rarity") or "").strip()
        name = str(p.get("name") or "").strip()[:200]
        if not name:
            continue
        market, low = to_cents(row.get("marketPrice")), to_cents(row.get("lowPrice"))
        base = {"set_code": set_code, "source": "tcgcsv", "name": name, "product_id": int(p["productId"]),
                "sub_type": str(row.get("subTypeName") or "")[:40], "market_cents": market, "low_cents": low,
                "presale": bool((p.get("presaleInfo") or {}).get("isPresale"))}
        if number and rarity:
            if market is None and low is None:
                continue
            rows.append(dict(base, kind="single", number=number[:40], rarity=rarity[:80]))
        elif not number:
            rows.append(dict(base, kind=classify(name), number="", rarity=""))
    return rows


def find_group(groups, code, name=None):
    """(groupId, group name) for a set code (TCGCSV's 'abbreviation'), else by exact set name, else None."""
    code_u = (code or "").upper()
    for g in groups:
        if str(g.get("abbreviation") or "").upper() == code_u and g.get("groupId"):
            return int(g["groupId"]), str(g.get("name") or "")
    if name:
        want = re.sub(r"[^a-z0-9]+", " ", name.lower()).strip()
        for g in groups:
            if re.sub(r"[^a-z0-9]+", " ", str(g.get("name") or "").lower()).strip() == want and g.get("groupId"):
                return int(g["groupId"]), str(g.get("name") or "")
    return None


# ---------------------------------------------------------------------------------------------
# Updating one set
# ---------------------------------------------------------------------------------------------
def _state(con) -> dict:
    s = db.get_setting(con, STATE_KEY, {})
    if not isinstance(s, dict):
        s = {}
    s.setdefault("sets", {})
    s.setdefault("groups", {})
    s.setdefault("requests", {})
    return s


def _save_state(con, state):
    with db.tx(con):
        db.set_setting(con, STATE_KEY, state)


def _friendly_time(iso):
    dt = db.parse_iso(iso)
    return dt.astimezone().strftime("%Y-%m-%d %H:%M") if dt else "an unknown time"


def update_set(con, code, set_name=None, group_id=None, fetcher=None, now=None) -> dict:
    """Fetch one set's prices from TCGCSV if the rules allow it now, and save them.
    -> {"fetched": bool, "offline": bool, "message": plain words, "requests": n}. Never raises for web trouble."""
    with _update_lock:
        return _update_set(con, code, set_name, group_id, fetcher or Fetcher(), now)


def _update_set(con, code, set_name, group_id, fetcher, now):
    now_dt = db.parse_iso(now) if now else None
    now = db.now_iso(now_dt)
    now_dt = db.parse_iso(now)
    state = _state(con)
    mine = state["sets"].get(code, {})
    out = {"fetched": False, "offline": False, "message": "", "requests": 0}

    checked = db.parse_iso(mine.get("checked_at"))
    if checked and now_dt - checked < timedelta(hours=MIN_HOURS):
        out["message"] = ("Prices for %s were already checked at %s. The price site updates once a day, so there is "
                          "nothing newer yet." % (code, _friendly_time(mine["checked_at"])))
        return out

    today = now[:10]
    used = int(state["requests"].get(today, 0))
    start = fetcher.requests

    def spent():
        return used + fetcher.requests - start

    def budget():
        if spent() >= MAX_REQUESTS_PER_DAY:
            raise FetchError("today's limit of %d requests to the price site is used up; try tomorrow" % MAX_REQUESTS_PER_DAY)

    def finish(message, fetched=False, offline=False):
        state["requests"] = {today: spent()}
        _save_state(con, state)
        out.update(fetched=fetched, offline=offline, message=message, requests=fetcher.requests - start)
        return out

    try:
        budget()
        updated = parse_updated(fetcher.get_text(LAST_UPDATED_URL))
        if not updated:
            raise FetchError("the price site's date stamp is not readable")
        if mine.get("data_from") and updated <= mine["data_from"] and mine.get("ok_at"):
            mine["checked_at"] = now
            state["sets"][code] = mine
            return finish("No new prices yet: the price site's newest data is from %s, which is already saved."
                          % _friendly_time(updated))
        gid = group_id or mine.get("group_id")
        gname = mine.get("group_name") or set_name or code
        if not gid:
            cache = state["groups"]
            fetched_at = db.parse_iso(cache.get("fetched_at"))
            group_age = now_dt - fetched_at if fetched_at else None
            # the set list is kept a week; a code that is not in it is looked up again at most once a day
            if group_age is None or group_age > timedelta(days=GROUPS_MAX_AGE_DAYS) or (
                    code not in cache.get("by_code", {}) and group_age > timedelta(hours=MIN_HOURS)):
                budget()
                groups = fetcher.get_results(GROUPS_URL, "set")
                by_code = {}
                for g in groups:
                    abbr = str(g.get("abbreviation") or "").upper()
                    if abbr and g.get("groupId"):
                        by_code.setdefault(abbr, [int(g["groupId"]), str(g.get("name") or "")])
                found = find_group(groups, code, set_name)
                if found:
                    by_code[code] = [found[0], found[1]]
                state["groups"] = cache = {"fetched_at": now, "by_code": by_code}
            hit = cache.get("by_code", {}).get(code)
            if not hit:
                return finish("The price site has no set with the code %s. You can type its prices by hand." % code)
            gid, gname = int(hit[0]), hit[1] or gname
        budget()
        products = fetcher.get_results(PRODUCTS_URL.format(group=int(gid)), "product")
        budget()
        price_rows = fetcher.get_results(PRICES_URL.format(group=int(gid)), "price")
    except FetchError as e:
        saved = mine.get("ok_at")
        tail = (" Showing the prices saved on %s." % _friendly_time(saved)) if saved else \
            " No prices are saved for this set yet: you can type them by hand."
        return finish("Couldn't get new prices (%s).%s" % (e, tail), offline=True)

    rows = parse_products(products, price_rows, code)
    sealed = [r for r in rows if r["kind"] != "single"]
    singles = [r for r in rows if r["kind"] == "single"]
    if not rows:
        return finish("The price site has the set %s but no prices for it yet." % code)
    with db.tx(con):
        for r in rows:
            r["data_from"] = updated
            db.put_price(con, r, now)
    mine.update(group_id=int(gid), group_name=gname, checked_at=now, ok_at=now, data_from=updated,
                sealed=len(sealed), singles=len(singles))
    state["sets"][code] = mine
    return finish("Prices for %s updated: %d sealed products and %d single cards (the price site's data from %s)."
                  % (code, len(sealed), len(singles), _friendly_time(updated)), fetched=True)


# ---------------------------------------------------------------------------------------------
# The user's own prices
# ---------------------------------------------------------------------------------------------
def set_manual(con, set_code, kind, market_cents, name="", now=None):
    """Type a price by hand (market_cents None = take the typed price away again)."""
    if kind not in SEALED_KINDS:
        raise BadPrice("Pick what the price is for: box, pack, case, tin or other.")
    if not isinstance(name, str) or len(name) > 200:
        raise BadPrice("The product name can be 200 letters at most.")
    name = name.strip()
    if market_cents is None:
        with db.tx(con):
            db.delete_prices(con, set_code, "manual", kind, name)
        return
    if isinstance(market_cents, bool) or not isinstance(market_cents, int) or not 1 <= market_cents <= 100_000_000:
        raise BadPrice("The price must be at least $0.01 (send it in whole cents).")
    with db.tx(con):
        db.put_price(con, {"set_code": set_code, "source": "manual", "kind": kind, "name": name,
                           "market_cents": market_cents, "low_cents": None}, now)


# ---------------------------------------------------------------------------------------------
# Single cards from Yugioh_NewsBot (read-only)
# ---------------------------------------------------------------------------------------------
def newsbot_singles(db_file, set_code):
    """Per-printing TCGplayer prices of one set from NewsBot's database, opened READ-ONLY (file:...?mode=ro).
    -> list of rows, or None when the file is missing, locked or has another shape. Nothing is ever written."""
    if not db_file:
        return None
    p = Path(db_file)
    if not p.is_file() or not re.fullmatch(r"[A-Z0-9]{2,8}", set_code or ""):
        return None
    try:
        con = sqlite3.connect("file:" + urllib.parse.quote(p.as_posix(), safe="/:") + "?mode=ro", uri=True, timeout=5)
    except sqlite3.Error:
        return None
    try:
        cur = con.execute(
            "SELECT p.set_code, p.rarity, c.name, p.price_usd, p.taken_at FROM price_last p JOIN cards c USING (card_id) "
            "WHERE p.source = 'tcgplayer' AND p.set_code LIKE ? ESCAPE '\\'", (set_code + "-%",))
        out = []
        for number, rarity, name, usd, taken_at in cur.fetchall():
            cents = to_cents(usd)
            if cents is None:
                continue
            out.append({"number": str(number), "name": str(name or ""), "rarity": str(rarity or ""),
                        "market_cents": cents, "low_cents": None, "taken_at": str(taken_at or ""), "source": "newsbot",
                        "presale": False})
        return out
    except sqlite3.Error:
        return None
    finally:
        con.close()


# ---------------------------------------------------------------------------------------------
# What the page is shown
# ---------------------------------------------------------------------------------------------
def age_days(iso, now_dt):
    dt = db.parse_iso(iso)
    if not dt:
        return None
    return max(0, (now_dt - dt).days)


def _sealed_view(row, now_dt):
    age = age_days(row["seen_at"], now_dt)
    return {"set_code": row["set_code"], "kind": row["kind"], "name": row["name"], "sub_type": row["sub_type"],
            "market_cents": row["market_cents"], "low_cents": row["low_cents"], "presale": bool(row["presale"]),
            "source": row["source"], "manual": row["source"] == "manual", "taken_at": row["seen_at"],
            "first_seen_at": row["taken_at"], "age_days": age,
            "old": row["source"] != "manual" and (age is None or age > STALE_DAYS),
            "no_market_price": row["market_cents"] is None}


def _rank(view):
    """Smaller = the better pick for 'the' price of a kind: typed by hand, has a market price, not a pre-order,
    1st Edition, then the lowest product name."""
    return (not view["manual"], view["market_cents"] is None, view["presale"],
            "1st edition" not in view["name"].lower(), view["name"].lower())


def sealed_prices(con, set_code=None, now=None):
    """Every sealed price (fetched and typed), newest per product."""
    now_dt = db.parse_iso(now) or db.parse_iso(db.now_iso())
    return [_sealed_view(r, now_dt) for r in db.latest_prices(con, set_code=set_code, singles=False)]


def best_sealed(sealed) -> dict:
    """{kind: the one price to use for that kind} out of sealed_prices() of ONE set."""
    best = {}
    for kind in SEALED_KINDS:
        picks = sorted((v for v in sealed if v["kind"] == kind), key=_rank)
        if picks:
            best[kind] = picks[0]
    return best


def singles(con, set_code, newsbot_db=None, now=None, limit=60):
    """Single-card prices of a set: NewsBot's when fresh (3 days), else our own TCGCSV copy, else whichever is newer.
    -> (rows, most valuable first, info dict)."""
    now_dt = db.parse_iso(now) or db.parse_iso(db.now_iso())
    nb = newsbot_singles(newsbot_db, set_code) or []
    nb_newest = max((r["taken_at"] for r in nb), default=None)
    nb_age = age_days(nb_newest, now_dt)
    own = [{"number": r["number"], "name": r["name"], "rarity": r["rarity"] + (" (%s)" % r["sub_type"] if r["sub_type"] else ""),
            "market_cents": r["market_cents"], "low_cents": r["low_cents"], "taken_at": r["seen_at"], "source": "tcgcsv",
            "presale": bool(r["presale"])}
           for r in db.latest_prices(con, set_code=set_code, source="tcgcsv", singles=True) if r["market_cents"]]
    own_newest = max((r["taken_at"] for r in own), default=None)
    own_age = age_days(own_newest, now_dt)
    if nb and nb_age is not None and nb_age <= NEWSBOT_MAX_AGE_DAYS:
        rows, source, newest, age = nb, "newsbot", nb_newest, nb_age
    elif own and (not nb or (own_newest or "") >= (nb_newest or "")):
        rows, source, newest, age = own, "tcgcsv", own_newest, own_age
    elif nb:
        rows, source, newest, age = nb, "newsbot", nb_newest, nb_age
    else:
        rows, source, newest, age = [], None, None, None
    rows = sorted(rows, key=lambda r: -(r["market_cents"] or 0))
    info = {"source": source, "taken_at": newest, "age_days": age, "count": len(rows),
            "old": bool(rows) and (age is None or age > NEWSBOT_MAX_AGE_DAYS)}
    return rows[:limit], info


def overview(con, set_code=None, newsbot_db=None, now=None) -> dict:
    """The answer of GET /api/prices. With a set code: its sealed prices, the one to use per kind, and its most
    valuable single cards. Without: every saved sealed price (the Settings list)."""
    now = now or db.now_iso()
    state = _state(con)
    if not set_code:
        return {"set_code": None, "sealed": sealed_prices(con, None, now), "attribution": ATTRIBUTION,
                "checked": {c: {"checked_at": s.get("checked_at"), "data_from": s.get("data_from")}
                            for c, s in state["sets"].items()}}
    sealed = sealed_prices(con, set_code, now)
    best = best_sealed(sealed)
    cards, info = singles(con, set_code, newsbot_db, now)
    mine = state["sets"].get(set_code, {})
    fetched = [v for v in sealed if not v["manual"]]
    if not sealed:
        message = "No prices are saved for %s yet. Press Update prices, or type a price by hand." % set_code
    elif fetched and all(v["old"] for v in fetched):
        message = ("These prices are from %s (%d days old). Press Update prices for today's."
                   % (fetched[0]["taken_at"][:10], max(v["age_days"] or 0 for v in fetched)))
    else:
        message = ""
    if any(v["presale"] for v in best.values()):
        message = (message + " " if message else "") + "Some of these are pre-order prices, which are not reliable yet."
    return {"set_code": set_code, "sealed": sealed, "best": best, "singles": cards, "singles_info": info,
            "checked_at": mine.get("checked_at"), "data_from": mine.get("data_from"), "message": message,
            "can_update_now": not _checked_recently(mine, now), "attribution": ATTRIBUTION}


def _checked_recently(mine, now) -> bool:
    checked, now_dt = db.parse_iso(mine.get("checked_at")), db.parse_iso(now)
    return bool(checked and now_dt and now_dt - checked < timedelta(hours=MIN_HOURS))
