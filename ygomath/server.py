"""YGOMath server (Python standard library only).

    python -m ygomath.server [--data DIR] [--port 5480] [--phone-port 5481] [--no-phone]

What it does:
  1. Serves the page (web/) and the JSON API of CONTRACT.md section 2 on http://127.0.0.1:5480 (this PC only).
  2. The phone listener: 127.0.0.1:5481, reached only through Tailscale's https front door (`tailscale serve`,
     https://<pc>.<tailnet>.ts.net:5481/, set up once by tools/phone_setup.py), behind a 6-digit PIN
     (made on first start, kept in data/phone.json, shown on the PC's Settings tab, never printed or logged).
  3. Keeps everything in data/ygomath.db (ygomath/db.py).

All money maths is done by ygomath/calc.py; this file checks the shape of what the page sends, stores it and
hands it over. Everything is whole cents. A refused request answers 400 {"error": "<plain words>"}; an unexpected
problem answers 500 with a plain JSON message too (the details go to the log, never to the page).

It connects to the internet only when "Update prices" is pressed (ygomath/prices.py, TCGCSV).

The two listeners, the PIN, the cookie sessions, the lockout after 5 wrong PINs, the Tailscale helpers and the
Host header check follow Yugioh_NewsBot's newsbot/server.py (same owner; copied, not imported).
How a changing request is recognised as coming from our own page (there is no custom header to send):
  - the Host header must be exactly ours (stops DNS rebinding),
  - an Origin header, when the browser sends one (it does on every POST / PUT / DELETE), must be ours,
  - Sec-Fetch-Site, when sent, must be same-origin or none,
  - a body must be JSON with Content-Type application/json (a plain cross-site form can't send that),
  and no CORS header is ever sent, so another site's page can neither read an answer nor pass a preflight.
"""
import argparse
import csv
import dataclasses
import importlib
import io
import json
import os
import re
import secrets
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import traceback
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import __version__, addons, db, history, paths, prices, pullrates

PORT = 5480
PHONE_PORT = 5481
SERVER_NAME = "YGOMath"
JSON_MAX = 256 * 1024
PIN_TRIES = 5              # wrong PINs in a row before the phone login locks
PIN_LOCK = 300             # seconds it stays locked (New PIN on the PC's Settings tab unlocks it)
SESSION_DAYS = 30          # how long a phone stays logged in
PHONE_RECHECK = 15         # seconds between looks at the Tailscale address
COOKIE = "ygomath_phone"
MAX_CENTS = 100_000_000    # $1,000,000: anything above is a typing slip
SESSIONS_LISTED = 200
SIM_RUNS = 10000
SIM_SEED = 20261202

# Icons the owner can replace with ones made from card art; those live in <data>/brand, never in the repo.
BRAND_FILES = {"icon-180.png", "icon-192.png", "icon-512.png", "icon-maskable.png"}
TYPES = {
    ".html": "text/html; charset=utf-8",
    ".css": "text/css; charset=utf-8",
    ".js": "text/javascript; charset=utf-8",
    ".svg": "image/svg+xml",
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".ico": "image/x-icon",
    ".json": "application/json; charset=utf-8",
    ".webmanifest": "application/manifest+json; charset=utf-8",
}
CSP = ("default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; script-src 'self'; "
       "connect-src 'self'; font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; "
       "object-src 'none'")
NO_PAGE = ("<!doctype html><html lang=en><meta charset=utf-8><title>YGOMath</title><body><h1>YGOMath</h1>"
           "<p>The server is running, but the screens (the web folder) are not installed yet.</p></body></html>")

# CONTRACT.md 1.2, used only when the maths module can't say its own defaults
FALLBACK_FEES = {
    "commission_bps": 800, "commission_cap_cents": 150000, "processing_bps": 290, "processing_fixed_cents": 30,
    "fixed_fee_mode": "per_order", "fee_tax_bps": 660, "buyer_tax_bps": 825, "buyer_shipping_cents": 447,
    "seller_shipping_cents": 0, "supplies_cents": 0, "giveaway_label_cents": 447, "checked_on": "2026-12-02",
    "fee_check_days": 30,
}
BATCH_READ_ONLY = {"id", "created", "archived", "packs", "packs_used", "total_cost_cents", "cost_per_pack_cents",
                   "market", "set_name", "market_box_cents", "market_pack_cents"}
EVENT_SHAPES = {
    # type: {field: (kind, required, default)}
    "sale": {"price_cents": ("price", True, None), "new_buyer": ("bool", False, False), "packs": ("count", False, 1)},
    "hit": {"rarity": ("text", True, None)},
    "giveaway": {"prize_cents": ("cents", True, None), "shipped_alone": ("bool", False, True)},
    # new_buyer: the refunded order was that buyer's first of the show (it carried their shipping)
    "refund": {"price_cents": ("price", True, None), "new_buyer": ("bool", False, False)},
    "kept": {"packs": ("count", True, None)},
    "promo": {"cents": ("cents", True, None)},
    "run": {"price_cents": ("price", True, None), "new_buyer": ("bool", False, False),
            "packs_opened": ("count", True, None)},
}
EXTRA_EVENT_FIELDS = 10   # fields the server doesn't know, kept as given (see clean_event)
EVENT_LABELS = {"price_cents": "The price", "prize_cents": "The prize cost", "cents": "The amount", "packs": "Packs",
                "packs_opened": "Packs opened", "rarity": "The rarity", "new_buyer": "New buyer",
                "shipped_alone": "Ships alone"}


class BadInput(ValueError):
    """A request we refuse with 400 and a plain-words message."""


class NotFound(Exception):
    """404 with a plain-words message."""


class Reply:
    """An answer that is not plain JSON 200 (a file download, a cookie, another status)."""

    def __init__(self, code=200, obj=None, body=None, ctype=None, headers=None, after=None):
        self.code, self.obj, self.body, self.ctype, self.headers, self.after = code, obj, body, ctype, headers or {}, after


# ---------------------------------------------------------------------------------------------
# The app: what both listeners share
# ---------------------------------------------------------------------------------------------
class App:
    def __init__(self, data, calc, log, fetcher=None, newsbot_db=None, learner=None):
        self.data = Path(data)
        self.calc = calc
        self.log = log
        self.fetcher = fetcher or prices.Fetcher()
        self.newsbot_db = newsbot_db
        self.phone = None
        self.lock = threading.Lock()       # one live-event change at a time (PC and phone tap together)
        self.pc_server = None
        try:                               # card art (YGOPRODeck pictures saved in <data>/art); optional
            from . import art
            self.art = art.Art(self.data, log=log)
        except Exception as e:             # the calculator works without pictures
            log("Card art is off: %s" % e)
            self.art = None
        # past box prices for the Hold or sell advice (data/history); downloads only when the owner asks first
        self.history = learner or history.Learner(self.data, log=log)

    def db(self):
        return db.connect(self.data)

    def is_validation_error(self, exc):
        cls = getattr(self.calc, "ValidationError", None)
        return isinstance(cls, type) and isinstance(exc, cls)


def plain(obj):
    """What the maths module returns, as plain dicts and lists (it may hand back dataclasses)."""
    if dataclasses.is_dataclass(obj) and not isinstance(obj, type):
        return plain(dataclasses.asdict(obj))
    if hasattr(obj, "to_dict") and callable(obj.to_dict) and not isinstance(obj, dict):
        return plain(obj.to_dict())
    if isinstance(obj, dict):
        return {str(k): plain(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [plain(v) for v in obj]
    return obj


def today() -> date:
    return datetime.now().date()


# ---------------------------------------------------------------------------------------------
# Checking what the page sent (shapes only; the maths module checks the money rules)
# ---------------------------------------------------------------------------------------------
def as_int(value, label, lo, hi):
    if isinstance(value, float) and value.is_integer():
        value = int(value)
    if isinstance(value, bool) or not isinstance(value, int):
        raise BadInput("%s must be a whole number." % label)
    if value < lo:
        raise BadInput("%s can't be %s." % (label, "negative" if lo == 0 and value < 0 else "less than %d" % lo))
    if value > hi:
        raise BadInput("%s is too big." % label)
    return value


def as_id(value, what):
    if isinstance(value, bool) or not isinstance(value, int) or value < 1:
        raise BadInput("Pick %s first." % what)
    return value


def only_keys(data, allowed, what="field"):
    extra = set(data) - set(allowed)
    if extra:
        raise BadInput("Unknown %s: %s." % (what, sorted(extra)[0]))


def clean_batch(app, con, data, old=None):
    """The storable fields of a batch from a POST (old=None) or a PUT (old = the stored batch)."""
    only_keys(data, set(db.BATCH_FIELDS) | BATCH_READ_ONLY | {"packs_left"})
    get = (lambda k, d: data[k] if k in data else (old[k] if old else d))
    code = get("set_code", "")
    if code in (None, ""):
        code = ""
    else:
        if not isinstance(code, str) or not pullrates.clean_code(code):
            raise BadInput("The set code is 2 to 16 letters or digits, like BETB (or leave it empty).")
        code = pullrates.clean_code(code)
    kind = get("kind", "box")
    if kind not in db.KINDS:
        raise BadInput("Pick what you bought: box, case, pack, tin or other.")
    name = get("name", "")
    if name is None:
        name = ""
    if not isinstance(name, str) or len(name) > 80:
        raise BadInput("The name can be 80 letters at most.")
    name = " ".join(name.split())
    if not name:
        entry = pullrates.entry(con, code) if code else None
        name = ("%s %s" % (entry["name"] if entry else code or "Yu-Gi-Oh!", kind)).strip()[:80]
    if "quantity" not in data and not old:
        raise BadInput("Type how many you bought.")
    if "packs_per_unit" not in data and not old:
        raise BadInput("Type how many packs are in each %s." % (kind if kind != "other" else "one"))
    if "price_paid_cents" not in data and not old:
        raise BadInput("Type the price you paid.")
    fields = {
        "name": name, "set_code": code, "kind": kind,
        "quantity": as_int(get("quantity", None), "Quantity", 1, 100000),
        "packs_per_unit": as_int(get("packs_per_unit", None), "Packs per %s" % (kind if kind != "other" else "unit"), 1, 100000),
        "price_paid_cents": as_int(get("price_paid_cents", None), "Price paid", 0, MAX_CENTS),
        "tax_paid_cents": as_int(get("tax_paid_cents", 0) or 0, "Sales tax paid", 0, MAX_CENTS),
        "shipping_in_cents": as_int(get("shipping_in_cents", 0) or 0, "Shipping cost", 0, MAX_CENTS),
    }
    # the maths module has the last word on the money rules (raises its ValidationError)
    app.calc.batch_cost(fields["price_paid_cents"], fields["tax_paid_cents"], fields["shipping_in_cents"],
                        fields["quantity"], fields["packs_per_unit"])
    return fields


def clean_event(ev):
    """One live event in the shape CONTRACT.md 1.7 lists, defaults filled in. Raises BadInput."""
    if not isinstance(ev, dict):
        raise BadInput("Send the event as an object.")
    shape = EVENT_SHAPES.get(ev.get("type")) if isinstance(ev.get("type"), str) else None
    if shape is None:
        raise BadInput("Unknown kind of event. Use: %s." % ", ".join(sorted(EVENT_SHAPES)))
    out = {"type": ev["type"]}
    # Fields this server doesn't know are stored as given (a newer page may send more than this file lists), as
    # long as they are short plain values; the maths module ignores what it doesn't use.
    extra = [k for k in ev if k not in shape and k not in ("type", "note")]
    if len(extra) > EXTRA_EVENT_FIELDS:
        raise BadInput("An event can carry at most %d extra fields." % EXTRA_EVENT_FIELDS)
    for k in extra:
        v = ev[k]
        if not re.fullmatch(r"[a-z][a-z0-9_]{0,39}", k):
            raise BadInput("Unknown event field: %s." % k[:40])
        plain_value = (v is None or isinstance(v, bool) or (isinstance(v, str) and len(v) <= 200)
                       or (isinstance(v, (int, float)) and abs(v) <= 10 ** 12))
        if not plain_value:
            raise BadInput("The event field %s must be a short plain value." % k)
        out[k] = v
    for key, (kind, required, default) in shape.items():
        label = EVENT_LABELS.get(key, key)
        value = ev.get(key)
        if value is None:
            if required:
                raise BadInput("%s is missing." % label)
            out[key] = default
        elif kind == "bool":
            if not isinstance(value, bool):
                raise BadInput("%s must be yes or no." % label)
            out[key] = value
        elif kind == "text":
            if not isinstance(value, str) or not value.strip() or len(value) > 100:
                raise BadInput("%s must be a short text." % label)
            out[key] = " ".join(value.split())
        elif kind == "price":
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value < 1:
                raise BadInput("%s must be at least $0.01." % label)
            out[key] = as_int(value, label, 1, MAX_CENTS)
        elif kind == "cents":
            out[key] = as_int(value, label, 0, MAX_CENTS)
        else:
            out[key] = as_int(value, label, 1, 100000)
    note = ev.get("note")
    if note is not None:
        if not isinstance(note, str) or len(note) > 200:
            raise BadInput("The note can be 200 letters at most.")
        if note.strip():
            out["note"] = note.strip()
    return out


# ---------------------------------------------------------------------------------------------
# Fees
# ---------------------------------------------------------------------------------------------
def default_fees(app) -> dict:
    for make in (lambda: app.calc.default_fees(), lambda: app.calc.FeeSettings()):
        try:
            d = plain(make())
            if isinstance(d, dict) and d:
                return d
        except Exception:
            continue
    try:
        raw = json.loads(paths.DEFAULTS.read_text(encoding="utf-8"))["fees"]
        d = {k: v["value"] for k, v in raw.items() if isinstance(v, dict) and "value" in v}
        if d:
            return d
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return dict(FALLBACK_FEES)


def load_fees(app, con) -> dict:
    fees = default_fees(app)
    stored = db.get_setting(con, "fees", {})
    if isinstance(stored, dict):
        fees.update({k: v for k, v in stored.items() if k in fees})
    return fees


def fees_for_calc(app, fees: dict):
    """The maths module takes a FeeSettings; older stand-ins take the plain dict."""
    cls = getattr(app.calc, "FeeSettings", None)
    if cls is not None and hasattr(cls, "from_dict"):
        return cls.from_dict(dict(fees))
    return dict(fees)


def check_fees(app, current, changes) -> dict:
    """current fees + the page's changes, checked. Raises BadInput (or the maths module's ValidationError)."""
    if not isinstance(changes, dict):
        raise BadInput("Send the fees as an object.")
    only_keys(changes, current, "fee")
    labels = fee_labels()
    out = dict(current)
    for key, value in changes.items():
        label = labels.get(key) or key
        if key.endswith("_bps"):
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not 0 <= value <= 10000:
                raise BadInput("%s must be between 0%% and 100%%." % label)
            out[key] = as_int(value, label, 0, 10000)
        elif key.endswith("_cents"):
            out[key] = as_int(value, label, 0, MAX_CENTS)
        elif key == "fee_check_days":
            out[key] = as_int(value, label, 1, 3650)
        elif key == "checked_on":
            try:
                out[key] = date.fromisoformat(value).isoformat()
            except (TypeError, ValueError):
                raise BadInput("%s must be a date like 2026-12-03." % label)
        elif isinstance(current[key], str):
            if not isinstance(value, str) or len(value) > 40:
                raise BadInput("%s is not one of the choices." % label)
            choices = fee_choices().get(key)
            if choices and value not in choices:
                raise BadInput("%s must be one of: %s." % (label, ", ".join(choices)))
            out[key] = value
        else:
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise BadInput("%s must be a number." % label)
            out[key] = value
    checked = plain(fees_for_calc(app, out))          # the maths module's own checks
    return {k: checked.get(k, out[k]) for k in out} if isinstance(checked, dict) else out


def read_defaults():
    """ygomath/defaults.json (labels, sources and dates for the Settings tab), or {}."""
    try:
        d = json.loads(paths.DEFAULTS.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def fee_labels():
    return {k: v.get("label") for k, v in (read_defaults().get("fees") or {}).items() if isinstance(v, dict)}


def fee_choices():
    out = {k: v.get("choices") for k, v in (read_defaults().get("fees") or {}).items()
           if isinstance(v, dict) and isinstance(v.get("choices"), list)}
    out.setdefault("fixed_fee_mode", ["per_order", "per_buyer"])
    return out


def fees_age(fees):
    """(days since the fees were last checked, warn?)."""
    try:
        age = (today() - date.fromisoformat(str(fees.get("checked_on")))).days
    except ValueError:
        return None, True
    limit = fees.get("fee_check_days")
    limit = limit if isinstance(limit, int) and not isinstance(limit, bool) else 30
    return age, age > limit


# ---------------------------------------------------------------------------------------------
# Batches, plans, sessions
# ---------------------------------------------------------------------------------------------
def batch_view(app, con, b, with_market=False) -> dict:
    out = {k: b[k] for k in ("id",) + db.BATCH_FIELDS + ("created",)}
    out["archived"] = bool(b["archived"])
    cost = plain(app.calc.batch_cost(b["price_paid_cents"], b["tax_paid_cents"], b["shipping_in_cents"],
                                     b["quantity"], b["packs_per_unit"]))
    out.update(cost)
    packs = out.get("packs")
    if not isinstance(packs, int) or isinstance(packs, bool):
        packs = out["packs"] = b["quantity"] * b["packs_per_unit"]
    out["packs_used"] = b["packs_used"]
    out["packs_left"] = max(0, packs - b["packs_used"] + b["packs_adjust"])
    if with_market and b["set_code"]:
        best = prices.best_sealed(prices.sealed_prices(con, b["set_code"]))
        box, pack = best.get("box"), best.get("pack")
        # what the maths module's starting price guess reads (None = unknown; it then uses the cost per pack)
        out["market_box_cents"] = box["market_cents"] if box and not box["presale"] else None
        out["market_pack_cents"] = pack["market_cents"] if pack and not pack["presale"] else None
    return out


def need_batch(app, con, data, with_market=True):
    b = db.get_batch(con, as_id(data.get("batch_id"), "a batch"))
    if b is None:
        raise BadInput("That batch no longer exists. Pick another one.")
    return batch_view(app, con, b, with_market=with_market)


def with_mix(app, con, batch, params):
    """A copy of batch with "mix_batches" = the other batches a mixed lot names ({id: batch view}); unknown ids are
    left out (calc then says the batch isn't one of yours)."""
    mix = (params or {}).get("mix") if isinstance(params, dict) else None
    if not isinstance(mix, list) or not mix:
        return batch
    found = {}
    for item in mix[:10]:
        bid = item.get("batch_id") if isinstance(item, dict) else None
        if isinstance(bid, int) and not isinstance(bid, bool) and bid not in found:
            b = db.get_batch(con, bid)
            if b is not None:
                found[bid] = batch_view(app, con, b, with_market=True)
    return dict(batch, mix_batches=found)


def need_params(value, what="params"):
    if value is None:
        return {}
    if not isinstance(value, dict):
        raise BadInput("Send %s as an object." % what)
    return value


# ---------------------------------------------------------------------------------------------
# The starting price guess (sale prices left empty)
# ---------------------------------------------------------------------------------------------
# PLAN.md: an empty sale price is a labelled starting guess of 100 / 130 / 150% of the market price per pack (TCGCSV
# box market / packs per box), or what the user's packs really sold for once History has 5 or more real sales.
# The maths module only knows the cost per pack, so the server picks the basis and lets calc do the arithmetic: one
# 1-show run of the format with the per-pack basis standing in for the cost per pack gives exactly the guess calc
# would make from that basis (per pack, per slot, per spot, or per run with its average packs per run). Those prices
# then go into the real run as if typed. No basis known: calc's own guess from the cost per pack is used.
PER_PACK_PRICE = {"single_packs", "rtyh_per_pack", "pack_break"}     # one sale = one pack: real pack prices fit as is
PRICE_KEY = re.compile(r"(.+)_typical_cents")


def money(cents) -> str:
    return "$" + dollars(cents) if isinstance(cents, int) and not isinstance(cents, bool) else "?"


def own_guess(app, fmt):
    """A format's own starting-guess shares (low, typical, high bps) when it has them (Sell sealed), else None."""
    for spec in plain(app.calc.format_specs()):
        if isinstance(spec, dict) and spec.get("id") == fmt:
            g = spec.get("price_guess_bps")
            if isinstance(g, list) and len(g) == 3 and all(isinstance(x, int) and x > 0 for x in g):
                return tuple(g)
    return None


def price_keys(app, fmt):
    """The (low, typical, high) price param keys of a format, or None."""
    for spec in plain(app.calc.format_specs()):
        if isinstance(spec, dict) and spec.get("id") == fmt and spec.get("allowed", True):
            keys = {p.get("key") for p in spec.get("params") or [] if isinstance(p, dict)}
            for k in keys:
                m = PRICE_KEY.fullmatch(k or "")
                if m:
                    three = tuple("%s_%s_cents" % (m.group(1), w) for w in ("low", "typical", "high"))
                    return (three, spec.get("unit")) if set(three) <= keys else None
    return None


def price_basis(app, con, batch, history=True):
    """What an empty sale price is guessed from: {"basis": "history" | "market" | "cost", ...}.
    history=False skips the owner's single-pack sales (a sealed box is priced from the market, not from packs)."""
    code = batch.get("set_code") or ""
    if not code:
        return {"basis": "cost", "why": "The batch has no set code, so YGOMath can't look up a market price."}
    sales = db.sale_prices(con, code) if history else []
    if len(sales) >= 5:
        t = plain(app.calc.tune_prices(sales))
        if isinstance(t, dict) and all(isinstance(t.get(k), int) and t[k] >= 1
                                       for k in ("low_cents", "typical_cents", "high_cents")):
            return {"basis": "history", "set_code": code, "n": t.get("n", len(sales)), "low_cents": t["low_cents"],
                    "typical_cents": t["typical_cents"], "high_cents": t["high_cents"]}
    best = prices.best_sealed(prices.sealed_prices(con, code))
    entry = pullrates.entry(con, code) or {}
    ppb = entry.get("packs_per_box")
    if not (isinstance(ppb, int) and not isinstance(ppb, bool) and ppb >= 1):
        ppb = batch.get("packs_per_unit") if batch.get("kind") == "box" else None
    order = ("pack", "box") if batch.get("kind") == "pack" else ("box", "pack")
    for kind in order:
        row = best.get(kind)
        m = row and row.get("market_cents")
        if not row or row.get("presale") or not isinstance(m, int) or m < 1:
            continue
        if kind == "box" and not ppb:
            continue
        per = m if kind == "pack" else (2 * m + ppb) // (2 * ppb)      # box price / packs, to the nearest cent
        if per < 1:
            continue
        return {"basis": "market", "set_code": code, "pack_cents": per, "from": kind, "product": row.get("name", ""),
                "product_cents": m, "packs_per_box": ppb if kind == "box" else None,
                "taken_at": row.get("taken_at"), "source": SOURCE_NAMES.get(row.get("source"), row.get("source"))}
    return {"basis": "cost", "set_code": code,
            "why": "No market price is saved for %s yet (press Update prices on the Settings tab)." % code}


def _market_stand_in(app, con, b):
    """Batch b as the price guess sees it: its market price per pack in place of its cost."""
    basis = price_basis(app, con, b, history=False)
    per = basis.get("pack_cents") if basis.get("basis") == "market" else None
    packs = b.get("packs") if isinstance(b.get("packs"), int) and b.get("packs") > 0 else 1
    if per is None:
        return b
    return {"total_cost_cents": per * packs, "packs": packs, "packs_left": b.get("packs_left"),
            "packs_per_unit": b.get("packs_per_unit"), "name": b.get("name"), "id": b.get("id")}


def _guess_run(app, fmt, params, keys, batch, fees_obj, entry, per_pack_cents_x10000):
    """calc's own guess (low, typical, high) for this format with a cost per pack of per_pack_cents_x10000 / 10000."""
    packs = batch.get("packs")
    if not isinstance(packs, int) or packs < 1:
        return None
    stand_in = {"total_cost_cents": (per_pack_cents_x10000 * packs + 5000) // 10000, "packs": packs,
                "packs_left": batch.get("packs_left"), "packs_per_unit": batch.get("packs_per_unit"),
                "name": batch.get("name"), "id": batch.get("id"), "kind": batch.get("kind"),
                "mix_batches": batch.get("mix_stand_in") or {}}
    p = {k: v for k, v in params.items() if k not in keys}
    try:
        r = plain(app.calc.run_format(fmt, p, stand_in, fees_obj, entry, runs=1, seed=SIM_SEED))
    except Exception as e:                    # the real run says what is wrong, in its own words
        if app.is_validation_error(e):
            return None
        raise
    got = tuple((r.get("params") or {}).get(k) for k in keys) if isinstance(r, dict) else ()
    if len(got) != 3 or not all(isinstance(v, int) and not isinstance(v, bool) and v >= 1 for v in got):
        return None
    return got


def guess_prices(app, con, fmt, params, batch, fees_obj, entry, basis=None):
    """params with empty sale prices filled from the price basis -> (params, basis or None, warning or None)."""
    found = price_keys(app, fmt)
    if not found:
        return params, None, None
    keys, unit = found
    if params.get(keys[1]) is not None:
        return params, None, None                                  # the user typed a typical price
    own = own_guess(app, fmt)
    if own and (basis is None or basis.get("basis") == "history"):
        basis = price_basis(app, con, batch, history=False)        # sealed: from the market, never from pack sales
    basis = basis or price_basis(app, con, batch)
    if batch.get("mix_batches"):
        # a mixed lot: every other batch stands in at its own market price per pack (its cost when none is known)
        batch = dict(batch, mix_stand_in={bid: _market_stand_in(app, con, mb) for bid, mb in batch["mix_batches"].items()})
    unit = unit or "per pack"
    label = (read_defaults().get("price_guess") or {}).get("label", "")
    if basis["basis"] == "cost":
        return params, dict(basis), basis["why"] + " So the starting guess uses your cost per pack instead."
    if basis["basis"] == "market":
        guess = _guess_run(app, fmt, params, keys, batch, fees_obj, entry, basis["pack_cents"] * 10000)
        if basis["from"] == "box":
            where = "%s, %s for %d packs on TCGplayer" % (basis["product"] or "a box", money(basis["product_cents"]),
                                                        basis["packs_per_box"])
        else:
            where = "%s on TCGplayer" % (basis["product"] or "a pack")
        g = read_defaults().get("price_guess") or {}
        bps = [g.get(k) for k in ("low_bps", "typical_bps", "high_bps")]
        if own:
            bps, label = list(own), "A starting guess, not confirmed: type what your boxes really sell for."
        shares = ("%g%% / %g%% / %g%%" % tuple(b / 100 for b in bps)) if all(isinstance(b, int) for b in bps) \
            else "100% / 130% / 150%"
        text = ("The prices %s are a starting guess from the market price, %s a pack (%s; price of %s, from %s): "
                "low / typical / high = %s of it%s. %s"
                % (unit, money(basis["pack_cents"]), where, (basis.get("taken_at") or "?")[:10], basis["source"],
                   shares, ", for a whole box" if own else "" if fmt in PER_PACK_PRICE else
                   ", for the packs the format uses", label)).strip()
    else:
        if fmt in PER_PACK_PRICE:
            guess = (basis["low_cents"], basis["typical_cents"], basis["high_cents"])
        else:
            # a run or a spot is priced from what single packs really sold for, the way calc prices it from a pack
            ty = (read_defaults().get("price_guess") or {}).get("typical_bps")
            ty = ty if isinstance(ty, int) and ty > 0 else 13000
            parts = [_guess_run(app, fmt, params, keys, batch, fees_obj, entry, basis[k] * 10000 * 10000 // ty)
                     for k in ("low_cents", "typical_cents", "high_cents")]
            guess = None if None in parts else tuple(p[1] for p in parts)
        text = ("The prices %s come from your own History: %d real single-pack sales of %s went for %s (low), %s "
                "(typical) and %s (high) a pack%s."
                % (unit, basis["n"], basis["set_code"], money(basis["low_cents"]), money(basis["typical_cents"]),
                   money(basis["high_cents"]), "" if fmt in PER_PACK_PRICE else ", scaled to the packs the format uses"))
    if not guess or not guess[0] <= guess[1] <= guess[2]:
        return params, None, None                                  # calc's own guess (and its warning) then
    out = dict(params)
    for k, v in zip(keys, guess):
        if out.get(k) is None:
            out[k] = v
    info = dict(basis, low_cents=out[keys[0]], typical_cents=out[keys[1]], high_cents=out[keys[2]], unit=unit)
    return out, info, text


def _with_basis(result, info, text):
    if isinstance(result, dict) and result.get("allowed", True) and "error" not in result and (info or text):
        if info:
            result["price_basis"] = info
        if text:
            result["warnings"] = [text] + list(result.get("warnings") or [])
    return result


SINGLES_FORMAT = "rip_singles"
SEALED_FORMAT = "sell_sealed"
BUNDLES_FORMAT = "bundles"


def with_singles(app, con, entry, code, wanted=True):
    """The pull entry plus the set's single-card prices ("singles"), which the singles format values pulls with."""
    if not wanted or not code:
        return entry
    rows, _info = prices.singles(con, code, app.newsbot_db, limit=2000)
    out = dict(entry or {})
    out["singles"] = [{"number": r.get("number"), "name": r.get("name"), "rarity": r.get("rarity"),
                       "market_cents": r.get("market_cents"), "presale": bool(r.get("presale"))} for r in rows]
    return out


def case_rates(app, con, code):
    """The hits-per-case table of a set as the singles format uses it, for the page."""
    code = pullrates.clean_code(code)
    entry = pullrates.entry(con, code)
    if entry is None:
        raise NotFound("That set isn't in YGOMath's list.")
    rows, info = prices.singles(con, code, app.newsbot_db, limit=2000)
    full = with_singles(app, con, entry, code)
    t = plain(app.calc.case_table(full))
    out_rows = []
    for r in t.get("rows") or []:
        cards = r.get("cards") or []
        out_rows.append({k: r.get(k) for k in ("rarities", "per", "min", "max", "chance", "rest_of_foil", "source",
                                               "confirmed") if r.get(k) is not None}
                        | {"cards_priced": len(cards), "top_cents": cards[0][0] if cards else None,
                           "average_cents": (sum(c[0] for c in cards) + len(cards) // 2) // len(cards) if cards else None})
    return {"code": code, "name": entry.get("name") or code, "packs_per_box": t.get("packs_per_box"),
            "boxes_per_case": t.get("boxes_per_case"), "packs_per_case": t.get("packs_per_case"),
            "rows": out_rows, "unknown": t.get("unknown") or [], "priced_rarities": t.get("priced_rarities") or [],
            "own": bool(entry.get("case_hits")),
            "prices": {"source": SOURCE_NAMES.get(info.get("source"), info.get("source")), "taken_at": info.get("taken_at"),
                       "count": len(rows), "presale": any(r.get("presale") for r in rows)}}


def plan(app, con, data):
    only_keys(data, {"batch_id", "format", "params"})
    batch = need_batch(app, con, data)
    fmt = data.get("format")
    if not isinstance(fmt, str) or not fmt:
        raise BadInput("Pick a format first.")
    fees = load_fees(app, con)
    fees_obj = fees_for_calc(app, fees)
    entry = with_singles(app, con, pullrates.entry(con, batch["set_code"]), batch["set_code"], fmt == SINGLES_FORMAT)
    params = need_params(data.get("params"))
    batch = with_mix(app, con, batch, params)
    params, info, text = guess_prices(app, con, fmt, params, batch, fees_obj, entry)
    result = _with_basis(plain(app.calc.run_format(fmt, params, batch, fees_obj, entry)), info, text)
    return batch, fees, result


def compare(app, con, data):
    only_keys(data, {"batch_id", "params_by_format"})
    batch = need_batch(app, con, data)
    by_format = need_params(data.get("params_by_format"), "params_by_format")
    for k, v in by_format.items():
        if v is not None and not isinstance(v, dict):
            raise BadInput("Send the settings of each format as an object.")
    fees = load_fees(app, con)
    fees_obj = fees_for_calc(app, fees)
    entry = pullrates.entry(con, batch["set_code"])
    if not by_format:                     # what calc compares when given nothing: every format but giveaways
        by_format = {s["id"]: {} for s in plain(app.calc.format_specs())
                     if isinstance(s, dict) and s.get("id") and s.get("id") != "giveaway_plan"}
    entry = with_singles(app, con, entry, batch["set_code"], SINGLES_FORMAT in by_format)
    batch = with_mix(app, con, batch, by_format.get(BUNDLES_FORMAT))
    basis, filled, notes = None, {}, {}
    for fid, p in by_format.items():
        found = price_keys(app, fid)
        if basis is None and found and (p or {}).get(found[0][1]) is None:
            basis = price_basis(app, con, batch)          # looked up once for the whole comparison
        filled[fid], info, text = guess_prices(app, con, fid, p or {}, batch, fees_obj, entry, basis)
        notes[fid] = (info, text)
    extra = {}
    if SEALED_FORMAT not in filled and price_keys(app, SEALED_FORMAT):
        # if every format loses, the suggestions try selling sealed at the market price of a box
        extra[SEALED_FORMAT] = guess_prices(app, con, SEALED_FORMAT, {}, batch, fees_obj, entry)[0]
    out = plain(app.calc.compare(batch, fees_obj, entry, filled, runs=SIM_RUNS, seed=SIM_SEED,
                                 suggest_params=extra))
    for r in out.get("results") or [] if isinstance(out, dict) else []:
        if isinstance(r, dict) and r.get("format") in notes:
            _with_basis(r, *notes[r["format"]])
    return out


def find(app, con, data):
    """The format finder: this batch, the owner's other batches with packs left (for mixed lots), market prices."""
    only_keys(data, {"batch_id"})
    batch = need_batch(app, con, data)
    fees_obj = fees_for_calc(app, load_fees(app, con))
    entry = with_singles(app, con, pullrates.entry(con, batch["set_code"]), batch["set_code"], True)
    others, other_market = {}, {}
    for b in db.list_batches(con):
        if b["id"] == batch["id"] or b["archived"]:
            continue
        v = batch_view(app, con, b, with_market=True)
        if v.get("packs_left", 0) > 0:
            others[b["id"]] = v
            ob = price_basis(app, con, v, history=False)
            other_market[b["id"]] = ob.get("pack_cents") if ob.get("basis") == "market" else None
    mine = price_basis(app, con, batch, history=False)
    market = {"pack_cents": mine.get("pack_cents") if mine.get("basis") == "market" else None,
              "box_cents": mine.get("product_cents") if mine.get("from") == "box" else None,
              "others": other_market}
    return plain(app.calc.find_formats(dict(batch, mix_batches=others), fees_obj, entry, market, seed=SIM_SEED))


def history_view(app):
    return {"status": history.status(app.data), "progress": app.history.progress.get(),
            "can_read_archives": history.available()}


def history_learn(app):
    if not history.available():
        raise BadInput("This copy of YGOMath can't open TCGCSV's price archives (the py7zr package is missing).")
    app.history.start()
    return history_view(app)


def hold(app, con, data):
    """Hold or sell for one batch: how boxes like its set moved in price, and selling sealed now against later."""
    only_keys(data, {"batch_id"})
    batch = need_batch(app, con, data)
    code = batch.get("set_code") or ""
    view = history_view(app)
    if not view["status"]["learned"]:
        return dict(view, learned=False)
    if not code:
        raise BadInput("This batch has no set code, so it can't be matched to past sets. Add the code on Batches.")
    info = history.set_info(app.data, code)
    if info is None:
        raise BadInput("%s isn't in the price history (only booster sets since 2020 are). Its release date is "
                       "needed to compare it with past sets." % code)
    basis = price_basis(app, con, batch, history=False)
    now = basis.get("product_cents") if basis.get("from") == "box" else None
    if not now and info["points"]:
        now = info["points"][-1][1]
    if not now:
        raise BadInput("No box price is known for %s yet: press Update prices on the Settings tab." % code)
    model = app.history.model(app.calc)
    advice = plain(app.calc.hold_advice(model, code, info["kind"], now, today=date.today().isoformat(),
                                        set_name=info["name"], published=info["published"]))
    out = dict(view, learned=True, advice=advice, box_now_cents=now,
               box_now_from="today's market price" if basis.get("from") == "box" else "price history, %s"
               % info["points"][-1][0])
    # selling sealed now, and after the best wait at the past cases' low / middle / high prices
    fees_obj = fees_for_calc(app, load_fees(app, con))
    entry = pullrates.entry(con, code)
    try:
        r = app.calc.run_format(SEALED_FORMAT, {"box_price_low_cents": (now * 9 + 5) // 10,
                                                 "box_price_typical_cents": now,
                                                 "box_price_high_cents": (now * 11 + 5) // 10}, batch, fees_obj, entry)
        best = next(x for x in advice["rows"] if x["months"] == advice["best_months"])
        lo, mid, hi = best["price_low_cents"], best["price_median_cents"], best["price_high_cents"]
        later = app.calc.run_format(SEALED_FORMAT, {"box_price_low_cents": max(1, min(lo, mid)),
                                                     "box_price_typical_cents": max(1, mid),
                                                     "box_price_high_cents": max(1, hi, mid)}, batch, fees_obj, entry)
        out["sealed_now"] = _brief(plain(r))
        out["sealed_later"] = dict(_brief(plain(later)), months=advice["best_months"])
    except Exception as e:
        if not app.is_validation_error(e):
            raise
        out["sealed_note"] = "Selling it sealed can't be worked out for this batch: %s" % e
    return out


def _brief(r):
    ex, sim = r.get("expected") or {}, r.get("sim") or {}
    return {"expected_cents": ex.get("net_profit_cents"), "per_pack_cents": ex.get("profit_per_pack_cents"),
            "p10_cents": sim.get("p10_cents"), "p90_cents": sim.get("p90_cents"), "p_loss": sim.get("p_loss"),
            "summary": r.get("summary"), "params": r.get("params")}


# ---------------------------------------------------------------------------------------------
# Pulls: cards already ripped and what they'd bring as singles
# ---------------------------------------------------------------------------------------------
PULLS_SETTING = "pulls"
PARTY_SETTING = "party"                      # {"name", "items", "tiers", + the keys of calc.PARTY_DEFAULTS}
SURPRISE_SETTING = "surprise"                # {"name", "items", "price_cents", "target_bps", "pulls_per_buyer"}
PULLS_COST_SETTING = "pulls_cost"            # {set code: {"batch_id", "packs"} or {"cents"}}
SALES_LISTED = 200
BULK_NAME = "Bulk cards"


def _card_key(name, number, rarity):
    return (str(number or "").strip().upper(), str(rarity or "").strip().lower(), str(name or "").strip().lower())


def _price_lookup(rows):
    """Three ways to find a card's price row: number + rarity, name + rarity, number alone (only when unique)."""
    by_nr, by_namer, by_n = {}, {}, {}
    for r in rows:
        n, rar, nm = _card_key(r.get("name"), r.get("number"), r.get("rarity"))
        by_nr.setdefault((n, rar), r)
        by_namer.setdefault((nm, rar), r)
        by_n.setdefault(n, []).append(r)
    return by_nr, by_namer, by_n


def _find_price(lookup, p):
    by_nr, by_namer, by_n = lookup
    n, rar, nm = _card_key(p["name"], p["number"], p["rarity"])
    r = by_nr.get((n, rar)) or by_namer.get((nm, rar))
    if r is None and n and len(by_n.get(n, [])) == 1:
        r = by_n[n][0]
    return r


def pulls_settings(app, con):
    return app.calc.pulls_settings(db.get_setting(con, PULLS_SETTING, {}))


def pulls_view(app, con):
    stored = db.list_pulls(con)
    fees_obj = fees_for_calc(app, load_fees(app, con))
    settings = pulls_settings(app, con)
    lookups, infos = {}, {}
    for code in sorted({p["set_code"] for p in stored}):
        rows, info = prices.singles(con, code, app.newsbot_db, limit=5000)
        lookups[code], infos[code] = _price_lookup(rows), info
    calc_rows = []
    for p in stored:
        market, source = None, None
        if not p["bulk"]:
            hit = _find_price(lookups[p["set_code"]], p)
            if hit is not None and hit.get("market_cents"):
                market, source = hit["market_cents"], "today"
            elif p["price_seen_cents"]:
                market, source = p["price_seen_cents"], "last seen"
        p["market_cents"], p["market_from"] = market, source
        calc_rows.append({"qty": p["qty"], "market_cents": market, "own_price_cents": p["own_price_cents"],
                          "bulk": bool(p["bulk"])})
    value = plain(app.calc.pulls_value(calc_rows, fees_obj, settings))
    out_rows = []
    for p, v in zip(stored, value["rows"]):
        out_rows.append({"id": p["id"], "set_code": p["set_code"], "number": p["number"], "name": p["name"],
                         "rarity": p["rarity"], "bulk": bool(p["bulk"]), "market_from": p["market_from"],
                         "updated": p["updated"], **v})
    sales = db.list_pull_sales(con)
    costs = db.get_setting(con, PULLS_COST_SETTING, {}) or {}
    sold = {"cards": 0, "gross_cents": 0, "fees_cents": 0, "net_cents": 0}
    for s in sales:
        sold["cards"] += s["qty"]
        sold["gross_cents"] += s["qty"] * s["price_cents"]
        sold["fees_cents"] += s["fees_cents"] + s["shipping_cents"]
        sold["net_cents"] += s["net_cents"]
    by_set = []
    for code in sorted({p["set_code"] for p in stored} | {s["set_code"] for s in sales} | set(costs)):
        part = [r for p, r in zip(stored, calc_rows) if p["set_code"] == code]
        t = plain(app.calc.pulls_value(part, fees_obj, settings))["totals"]
        info = infos.get(code) or {}
        mine = [s for s in sales if s["set_code"] == code]
        sold_net = sum(s["net_cents"] for s in mine)
        cost = _pull_cost(app, con, code, costs.get(code))
        by_set.append({"set_code": code, "name": _set_name(con, code), "totals": t,
                       "sold": {"cards": sum(s["qty"] for s in mine), "net_cents": sold_net},
                       "cost": cost,
                       "compare": (plain(app.calc.pulls_compare(cost["paid_cents"], sold_net, t))
                                   if cost.get("paid_cents") is not None else None),
                       "batches": _set_batches(app, con, code),
                       "prices": {"source": SOURCE_NAMES.get(info.get("source"), info.get("source")),
                                  "taken_at": info.get("taken_at"), "old": bool(info.get("old"))}})
    return {"rows": out_rows, "totals": value["totals"], "by_set": by_set, "settings": value["settings"],
            "sold": sold, "sales": [{k: s[k] for k in ("id", "set_code", "number", "name", "rarity", "qty",
                                                         "price_cents", "fees_cents", "shipping_cents", "net_cents",
                                                         "sold_at")} | {"bulk": bool(s["bulk"]),
                                                                        "whatnot": bool(s["whatnot"])}
                                    for s in sales[:SALES_LISTED]],
            "sales_count": len(sales)}


def _set_batches(app, con, code):
    out = []
    for b in db.list_batches(con, include_archived=True):
        if (b["set_code"] or "").upper() == code:
            v = batch_view(app, con, b)
            out.append({"id": b["id"], "name": b["name"], "packs": v.get("packs"),
                        "total_cost_cents": v.get("total_cost_cents"), "archived": bool(b["archived"])})
    return out


def _pull_cost(app, con, code, cfg):
    """What the pulls of a set cost: packs opened from one of your batches, or an amount you typed."""
    if not isinstance(cfg, dict):
        return {"paid_cents": None}
    if isinstance(cfg.get("cents"), int):
        return {"paid_cents": cfg["cents"], "words": "the amount you typed", "cents": cfg["cents"]}
    b = db.get_batch(con, cfg.get("batch_id")) if isinstance(cfg.get("batch_id"), int) else None
    if b is None:
        return {"paid_cents": None, "note": "The batch you picked for this set no longer exists: pick another."}
    v = batch_view(app, con, b)
    packs = v.get("packs") or 0
    opened = cfg.get("packs") if isinstance(cfg.get("packs"), int) and 1 <= cfg["packs"] <= packs else packs
    paid = app.calc.packs_cost(v["total_cost_cents"], packs, opened)
    return {"paid_cents": paid, "batch_id": b["id"], "packs": opened, "packs_total": packs,
            "words": "%s of %s packs of %s" % ("{:,}".format(opened), "{:,}".format(packs), b["name"])}


def _set_name(con, code):
    info = next((s for s in pullrates.all_sets(con) if s.get("code") == code), None)
    return (info or {}).get("name") or code


def pull_cards(app, con, code, q):
    """The cards of a set to pick from, most valuable first, filtered by name, number or rarity."""
    code = price_code(code)
    rows, info = prices.singles(con, code, app.newsbot_db, limit=5000)
    words = [w for w in str(q or "").lower().split() if w]
    found = []
    for r in rows:
        hay = " ".join(str(r.get(k) or "") for k in ("name", "number", "rarity")).lower()
        if all(w in hay for w in words):
            found.append({"number": r.get("number") or "", "name": r.get("name") or "", "rarity": r.get("rarity") or "",
                          "market_cents": r.get("market_cents"), "presale": bool(r.get("presale"))})
        if len(found) >= 60:
            break
    return {"set_code": code, "name": _set_name(con, code), "cards": found, "count": len(rows),
            "prices": {"source": SOURCE_NAMES.get(info.get("source"), info.get("source")),
                       "taken_at": info.get("taken_at"), "old": bool(info.get("old"))}}


def _text(data, key, label, limit=120, required=False):
    v = data.get(key)
    if v is None:
        v = ""
    if not isinstance(v, str):
        raise BadInput("%s must be text." % label)
    v = " ".join(v.split())[:limit]
    if required and not v:
        raise BadInput("Type the card's %s." % label.lower())
    return v


def _whole(data, key, label, minimum=0, maximum=db.MAX_PULL_QTY, default=None):
    v = data.get(key, default)
    if isinstance(v, bool) or not isinstance(v, int) or not minimum <= v <= maximum:
        raise BadInput("%s must be a whole number from %d to %s." % (label, minimum, "{:,}".format(maximum)))
    return v


def _price_or_none(data, key):
    v = data.get(key)
    if v is None or v == "":
        return None
    if isinstance(v, bool) or not isinstance(v, int) or not 1 <= v <= 100_000_000:
        raise BadInput("A price must be whole cents above 0.")
    return v


def pull_add(app, con, data):
    only_keys(data, {"set_code", "number", "name", "rarity", "qty", "bulk", "own_price_cents"})
    code = price_code(data.get("set_code"))
    bulk = data.get("bulk") is True
    qty = _whole(data, "qty", "How many", minimum=1, default=1)
    if bulk:
        number, name, rarity, own = "", BULK_NAME, "", None
    else:
        name = _text(data, "name", "Name", required=True)
        number = _text(data, "number", "Number", limit=40).upper()
        rarity = _text(data, "rarity", "Rarity", limit=80)
        own = _price_or_none(data, "own_price_cents")
    seen = None
    if not bulk:
        rows, _info = prices.singles(con, code, app.newsbot_db, limit=5000)
        hit = _find_price(_price_lookup(rows), {"name": name, "number": number, "rarity": rarity})
        seen = hit.get("market_cents") if hit else None
        if hit is None and own is None:
            raise BadInput("YGOMath has no price for that card. Type what you think it sells for.")
    with db.tx(con):
        db.add_pull(con, code, number, name, rarity, qty, bulk=bulk, own_price_cents=own, price_seen_cents=seen)
    return pulls_view(app, con)


def pull_change(app, con, data, pull_id):
    only_keys(data, {"qty", "own_price_cents"})
    if db.get_pull(con, pull_id) is None:
        raise NotFound("That card is no longer in your pulls.")
    qty = _whole(data, "qty", "How many") if "qty" in data else None
    own, clear = None, False
    if "own_price_cents" in data:
        own = _price_or_none(data, "own_price_cents")
        clear = own is None
    with db.tx(con):
        db.update_pull(con, pull_id, qty=qty, own_price_cents=own, clear_own_price=clear)
    return pulls_view(app, con)


def pull_clear(app, con, data):
    only_keys(data, {"set_code"})
    code = price_code(data.get("set_code"), allow_empty=True) if data.get("set_code") else None
    with db.tx(con):
        db.clear_pulls(con, code)
    return pulls_view(app, con)


def pull_sold(app, con, data, pull_id):
    only_keys(data, {"qty", "price_cents", "whatnot"})
    pull = db.get_pull(con, pull_id)
    if pull is None:
        raise NotFound("That card is no longer in your pulls.")
    qty = _whole(data, "qty", "How many sold", minimum=1, default=1)
    if qty > pull["qty"]:
        raise BadInput("You hold only %d of %s." % (pull["qty"], pull["name"]))
    price = data.get("price_cents")
    if isinstance(price, bool) or not isinstance(price, int) or not 0 <= price <= 100_000_000:
        raise BadInput("Type what each card sold for, like 12.50.")
    whatnot = data.get("whatnot", True)
    if not isinstance(whatnot, bool):
        raise BadInput("Say whether it sold on Whatnot.")
    fees_obj = fees_for_calc(app, load_fees(app, con))
    sale = plain(app.calc.pull_sale(qty, price, fees_obj, pulls_settings(app, con), whatnot=whatnot))
    with db.tx(con):
        db.add_pull_sale(con, pull, sale, whatnot)
    return pulls_view(app, con)


def pull_sale_undo(app, con, sale_id):
    sale = db.get_pull_sale(con, sale_id)
    if sale is None:
        raise NotFound("That sale is no longer in the list.")
    with db.tx(con):
        db.undo_pull_sale(con, sale)
    return pulls_view(app, con)


def pull_sales_clear(app, con, data):
    only_keys(data, {"set_code"})
    code = price_code(data.get("set_code")) if data.get("set_code") else None
    with db.tx(con):
        db.clear_pull_sales(con, code)
    return pulls_view(app, con)


def pull_cost_put(app, con, data):
    """{set_code, batch_id, packs} or {set_code, cents}; neither = forget what this set cost."""
    only_keys(data, {"set_code", "batch_id", "packs", "cents"})
    code = price_code(data.get("set_code"))
    costs = dict(db.get_setting(con, PULLS_COST_SETTING, {}) or {})
    if data.get("cents") is not None:
        costs[code] = {"cents": _whole(data, "cents", "What you paid", minimum=0, maximum=100_000_000)}
    elif data.get("batch_id") is not None:
        b = db.get_batch(con, as_id(data.get("batch_id"), "a batch"))
        if b is None:
            raise BadInput("That batch no longer exists. Pick another one.")
        packs = None
        if data.get("packs") is not None:
            total = batch_view(app, con, b).get("packs") or 0
            packs = _whole(data, "packs", "Packs opened", minimum=1, maximum=max(1, total))
        costs[code] = {"batch_id": b["id"], "packs": packs}
    else:
        costs.pop(code, None)
    with db.tx(con):
        db.set_setting(con, PULLS_COST_SETTING, costs)
    return pulls_view(app, con)


def pull_settings_put(app, con, data):
    only_keys(data, set(app.calc.PULLS_DEFAULTS))
    merged = dict(db.get_setting(con, PULLS_SETTING, {}) or {})
    merged.update(data)
    clean = app.calc.pulls_settings(merged)
    with db.tx(con):
        db.set_setting(con, PULLS_SETTING, clean)
    return pulls_view(app, con)


def surprise_stored(con):
    raw = db.get_setting(con, SURPRISE_SETTING, {}) or {}
    return {"name": raw.get("name") or "", "items": list(raw.get("items") or []), "price_cents": raw.get("price_cents"),
            "target_bps": raw.get("target_bps"), "pulls_per_buyer": raw.get("pulls_per_buyer")}


def surprise_view(app, con):
    """The saved Surprise Set, its numbers, and what can be added to it with its cost filled in."""
    st = surprise_stored(con)
    settings = {k: st[k] for k in ("target_bps", "pulls_per_buyer")}
    fees_obj = fees_for_calc(app, load_fees(app, con))
    result = plain(app.calc.surprise_set(st["items"], fees_obj, st["price_cents"], settings))
    st["target_bps"], st["pulls_per_buyer"] = result["settings"]["target_bps"], result["settings"]["pulls_per_buyer"]
    batches = batch_sources(app, con)
    cards = [{"name": r["name"], "rarity": r["rarity"], "set_code": r["set_code"], "qty": r["qty"],
              "market_cents": r.get("own_price_cents") if r.get("own_price_cents") is not None
              else r.get("market_cents")}
             for r in pulls_view(app, con)["rows"] if not r["bulk"]]
    cards.sort(key=lambda c: -(c["market_cents"] or 0))
    return {"set": st, "result": result, "sources": {"batches": batches, "pulls": cards[:200]}}


def batch_sources(app, con):
    """Every batch with what one pack and one sealed box of it cost: what a set or a party can be filled from."""
    out = []
    for b in db.list_batches(con):
        v = batch_view(app, con, b, with_market=True)
        out.append({"id": b["id"], "name": b["name"], "set_code": b["set_code"], "packs_left": v.get("packs_left"),
                    "cost_per_pack_cents": v.get("cost_per_pack_cents"),
                    "market_pack_cents": v.get("market_pack_cents"),
                    **_sealed_source(app, con, b, v)})
    return out


def _sealed_source(app, con, b, v):
    """One sealed unit of a batch as a big item: a box of the set's size when the batch is a case that splits into
    boxes, else the batch's own unit. Its cost is that many packs' share of what the batch cost."""
    ppu, packs = b["packs_per_unit"], v.get("packs") or 0
    entry = (pullrates.entry(con, b["set_code"]) if b["set_code"] else None) or {}
    ppb = entry.get("packs_per_box")
    if isinstance(ppb, int) and not isinstance(ppb, bool) and 2 <= ppb <= ppu and ppu % ppb == 0:
        size, unit = ppb, "box"
    else:
        size, unit = ppu, "case" if b["kind"] == "case" else "box"
    if not packs or size > packs or size < 2:
        return {"unit": None, "packs_per_box": None, "cost_per_box_cents": None, "market_box_cents": None}
    return {"unit": unit, "packs_per_box": size,
            "cost_per_box_cents": app.calc.packs_cost(v["total_cost_cents"], packs, size),
            "market_box_cents": v.get("market_box_cents") if unit == "box" else None}


def surprise_put(app, con, data):
    """Saves the whole set: {name, items: [{name, qty, paid_cents, market_cents}], price_cents (null = suggested),
    target_bps, pulls_per_buyer}."""
    only_keys(data, {"name", "items", "price_cents", "target_bps", "pulls_per_buyer"})
    cur = surprise_stored(con)
    cur.update(data)
    name = cur.get("name") or ""
    if not isinstance(name, str):
        raise BadInput("The set's name must be text.")
    cur["name"] = " ".join(name.split())[:80]
    for it in cur["items"] if isinstance(cur["items"], list) else ():
        if isinstance(it, dict):
            only_keys(it, {"name", "qty", "paid_cents", "market_cents"})
    fees_obj = fees_for_calc(app, load_fees(app, con))
    settings = {k: cur[k] for k in ("target_bps", "pulls_per_buyer")}
    result = plain(app.calc.surprise_set(cur["items"], fees_obj, cur["price_cents"], settings))    # checks everything
    cur["items"] = plain(app.calc.surprise_items(cur["items"]))
    cur["target_bps"], cur["pulls_per_buyer"] = result["settings"]["target_bps"], result["settings"]["pulls_per_buyer"]
    with db.tx(con):
        db.set_setting(con, SURPRISE_SETTING, cur)
    return surprise_view(app, con)


def surprise_suggest(app, con, data):
    """{price_cents, top {name, paid_cents, market_cents}, top_qty, fillers [{name, paid_cents, market_cents}]}:
    the rate for each filler, the one needing the fewest pulls for the profit you want first."""
    only_keys(data, {"price_cents", "top", "top_qty", "fillers"})
    fillers = data.get("fillers")
    if not isinstance(fillers, list) or not 1 <= len(fillers) <= 20:
        raise BadInput("Pick what the other pulls are (the filler).")
    if not isinstance(data.get("top"), dict):
        raise BadInput("Pick the big item.")
    st = surprise_stored(con)
    settings = {k: st[k] for k in ("target_bps", "pulls_per_buyer")}
    fees_obj = fees_for_calc(app, load_fees(app, con))
    rows = []
    for fl in fillers:
        if not isinstance(fl, dict):
            raise BadInput("Pick what the other pulls are (the filler).")
        rows.append(plain(app.calc.surprise_mix(data.get("price_cents"), data["top"], fl, fees_obj, settings,
                                                data.get("top_qty", 1))))
    target = plain(app.calc.surprise_settings(settings))["target_bps"]

    def rank(r):
        o = next((x for x in r["options"] if x["goal_bps"] == target and x.get("fillers")), None)
        return (0, o["pulls"]) if o else (1, 0) if r["possible"] else (2, 0)
    rows.sort(key=rank)
    return {"rows": rows, "target_bps": target}


PARTY_KEYS = ("discount_rule", "sales_per_buyer", "coupon_use_bps", "giveaway_ships_alone", "target_bps",
              "give_back_bps", "goal")


def party_stored(con):
    raw = db.get_setting(con, PARTY_SETTING, {}) or {}
    out = {"name": raw.get("name") or "", "items": list(raw.get("items") or []), "tiers": list(raw.get("tiers") or [])}
    out.update({k: raw.get(k) for k in PARTY_KEYS})
    return out


def _party_clean(data):
    for it in data.get("items") if isinstance(data.get("items"), list) else ():
        if isinstance(it, dict):
            only_keys(it, {"name", "qty", "paid_cents", "price_cents"})
    for t in data.get("tiers") if isinstance(data.get("tiers"), list) else ():
        if isinstance(t, dict):
            only_keys(t, {"at", "kind", "bps", "cents", "name", "cost_cents"})


def party_view(app, con):
    """The saved Party Purchase plan, its numbers, and the batches it can be filled from."""
    st = party_stored(con)
    fees_obj = fees_for_calc(app, load_fees(app, con))
    result = plain(app.calc.party_plan(st["items"], st["tiers"], fees_obj, {k: st[k] for k in PARTY_KEYS}))
    st.update({k: result["settings"][k] for k in PARTY_KEYS})
    return {"party": st, "result": result, "sources": {"batches": batch_sources(app, con)}}


def party_put(app, con, data):
    """Saves the whole plan: {name, items: [{name, qty, paid_cents, price_cents}], tiers: [{at, kind, bps | cents |
    name + cost_cents}], and any of PARTY_KEYS}."""
    only_keys(data, {"name", "items", "tiers", *PARTY_KEYS})
    _party_clean(data)
    cur = party_stored(con)
    cur.update(data)
    name = cur.get("name") or ""
    if not isinstance(name, str):
        raise BadInput("The party's name must be text.")
    cur["name"] = " ".join(name.split())[:80]
    fees_obj = fees_for_calc(app, load_fees(app, con))
    result = plain(app.calc.party_plan(cur["items"], cur["tiers"], fees_obj, {k: cur[k] for k in PARTY_KEYS}))  # checks all
    cur["items"] = result["items"]
    cur["tiers"] = [{k: t[k] for k in ("at", "kind", "bps", "cents", "name", "cost_cents") if t[k] is not None}
                    for t in result["tiers"]]
    cur.update({k: result["settings"][k] for k in PARTY_KEYS})
    with db.tx(con):
        db.set_setting(con, PARTY_SETTING, cur)
    return party_view(app, con)


# The stream overlay on this PC (another program of the owner's, if it runs): its party scene takes the rewards.
OVERLAY_PARTY_URL = "http://127.0.0.1:7790/api/party"
OVERLAY_OFF = ("The stream overlay is not running on this PC, so there is nowhere to send the rewards. "
               "Start it, then send again.")


def party_send(app, con, data):
    """POST /api/party/send {}: the saved rewards to the overlay's party scene (this PC only, nothing leaves it).
    Only the unlock numbers and what the stream shows are sent, never a cost."""
    only_keys(data, set())
    rewards = plain(app.calc.party_stream_rewards(party_stored(con)["tiers"]))
    if not rewards:
        raise BadInput("Add a reward first.")
    req = urllib.request.Request(OVERLAY_PARTY_URL, data=json.dumps({"tiers": rewards}).encode("utf-8"), method="POST",
                                 headers={"Content-Type": "application/json", "X-SRG-Hit": "1"})
    try:
        with urllib.request.urlopen(req, timeout=4) as r:
            r.read()
    except urllib.error.HTTPError as e:
        try:
            why = json.loads(e.read().decode("utf-8")).get("error")
        except (ValueError, AttributeError, UnicodeDecodeError):
            why = None
        if e.code == 404:
            raise BadInput("The stream overlay on this PC has no party scene yet. Update it, then send again.")
        raise BadInput("The stream overlay did not take the rewards: %s" % (why or "error %d" % e.code))
    except (urllib.error.URLError, OSError):
        raise BadInput(OVERLAY_OFF)
    return {"sent": len(rewards), "rewards": rewards}


def party_suggest(app, con, data):
    """{items: [{name, qty, paid_cents, price_cents?}], prizes: [{name, cost_cents}], + any of PARTY_KEYS}: prices for
    the items that have none and a ladder of rewards. Nothing is saved."""
    only_keys(data, {"items", "prizes", *PARTY_KEYS})
    _party_clean(data)
    st = party_stored(con)
    settings = {k: data.get(k, st[k]) for k in PARTY_KEYS}
    fees_obj = fees_for_calc(app, load_fees(app, con))
    return plain(app.calc.party_suggest(data.get("items"), data.get("prizes") or [], fees_obj, settings))


def summarize(app, session, events):
    """The maths module's running totals for a session, always with the fees the session STARTED with."""
    summary = plain(app.calc.live_summary(list(events), fees_for_calc(app, session["fees"]),
                                          session["cost_per_pack_cents"], session["prediction"]))
    if not isinstance(summary, dict):
        raise RuntimeError("live_summary did not return a dict")
    used = summary.get("packs_used", 0)
    return summary, used if isinstance(used, int) and not isinstance(used, bool) and used >= 0 else 0


def _dig(d, *keys):
    for k in keys:
        d = d.get(k) if isinstance(d, dict) else None
    return d


def session_view(con, s, events=True) -> dict:
    pred, summary = s["prediction"], s["summary"]
    out = {
        "id": s["id"], "batch_id": s["batch_id"], "batch_name": s["batch"].get("name", ""),
        "set_code": s["batch"].get("set_code", ""), "format": s["format"],
        "label": pred.get("label") or s["format"], "params": s["params"], "started": s["started"],
        "ended": s["ended"], "rev": s["rev"], "fees": s["fees"], "cost_per_pack_cents": s["cost_per_pack_cents"],
        "summary": summary, "prediction": pred,
        "predicted_profit_cents": _dig(pred, "expected", "net_profit_cents"),
        "real_profit_cents": summary.get("net_profit_cents"),
        "predicted": {"net_profit_cents": _dig(pred, "expected", "net_profit_cents"),
                      "profit_per_pack_cents": _dig(pred, "expected", "profit_per_pack_cents"),
                      "packs_used": _dig(pred, "expected", "packs_used"),
                      "p10_cents": _dig(pred, "sim", "p10_cents"), "p50_cents": _dig(pred, "sim", "p50_cents"),
                      "p90_cents": _dig(pred, "sim", "p90_cents"), "p_loss": _dig(pred, "sim", "p_loss")},
    }
    if events:
        out["events"] = [{"seq": seq, "at": at, "event": ev} for seq, at, ev in db.list_events(con, s["id"])]
        out["event_count"] = len(out["events"])
    return out


def need_session(con, sid):
    s = db.get_session(con, sid)
    if s is None:
        raise NotFound("That rip session no longer exists.")
    return s


def create_session(app, con, data):
    batch, fees, prediction = plan(app, con, data)
    if prediction.get("allowed") is False:
        raise BadInput("That format isn't allowed on Whatnot, so there is no session to run for it.")
    cost = batch.get("cost_per_pack_cents")
    if not isinstance(cost, int) or isinstance(cost, bool):
        raise RuntimeError("batch_cost gave no cost_per_pack_cents")
    stub = {"fees": fees, "cost_per_pack_cents": cost, "prediction": prediction}
    summary, _used = summarize(app, stub, [])
    params = prediction.get("params") if isinstance(prediction.get("params"), dict) else need_params(data.get("params"))
    sid = db.create_session(con, batch["id"], data["format"], params, prediction, fees, batch, cost, summary)
    return session_view(con, db.get_session(con, sid))


def add_event(app, con, sid, data):
    ev = clean_event(data["event"] if isinstance(data.get("event"), dict) else data)
    with app.lock:
        s = need_session(con, sid)
        if s["ended"]:
            raise BadInput("This rip session has ended. Start a new one (or reopen it) to add more.")
        events = [e for _seq, _at, e in db.list_events(con, sid)] + [ev]
        summary, used = summarize(app, s, events)        # the maths module may refuse it: nothing is stored then
        db.add_event(con, sid, ev, summary, used)
        return session_view(con, db.get_session(con, sid))


def undo_event(app, con, sid, seq):
    with app.lock:
        s = need_session(con, sid)
        if s["ended"]:
            raise BadInput("This rip session has ended, so its events can't be changed. Reopen it first.")
        rows = db.list_events(con, sid)
        if not any(r[0] == seq for r in rows):
            raise NotFound("That event was already removed.")
        summary, used = summarize(app, s, [e for q, _at, e in rows if q != seq])
        db.delete_event(con, sid, seq, summary, used)
        return session_view(con, db.get_session(con, sid))


def end_session(app, con, sid, data):
    only_keys(data, {"reopen"})
    reopen = data.get("reopen", False)
    if not isinstance(reopen, bool):
        raise BadInput("reopen must be true or false.")
    with app.lock:
        need_session(con, sid)
        db.end_session(con, sid, ended=not reopen)
        return session_view(con, db.get_session(con, sid))


def dollars(cents) -> str:
    """1234 -> '12.34', -5 -> '-0.05' (display only, for the CSV file)."""
    if isinstance(cents, bool) or not isinstance(cents, int):
        return ""
    return "%s%d.%02d" % ("-" if cents < 0 else "", abs(cents) // 100, abs(cents) % 100)


def _cell(text):
    """A text cell that a spreadsheet won't run as a formula."""
    text = "" if text is None else str(text)
    return "'" + text if text[:1] in ("=", "+", "-", "@", "\t", "\r") else text


def _label(key):
    words = key[:-6] if key.endswith("_cents") else key
    return words.replace("_", " ").capitalize()


def session_csv(con, s) -> bytes:
    """One session as a spreadsheet file: what it is, the totals (real and predicted), then every event."""
    view = session_view(con, s)
    buf = io.StringIO(newline="")
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(["YGOMath rip session", s["id"]])
    w.writerow(["Batch", _cell(view["batch_name"])])
    w.writerow(["Set", _cell(view["set_code"])])
    w.writerow(["Format", _cell(view["label"])])
    w.writerow(["Started (UTC)", s["started"]])
    w.writerow(["Ended (UTC)", s["ended"] or "still running"])
    w.writerow(["Cost per pack", dollars(s["cost_per_pack_cents"])])
    w.writerow([])
    w.writerow(["What happened (real)", "Value"])
    for key, value in view["summary"].items():
        if isinstance(value, (dict, list)):
            continue
        w.writerow([_label(key), dollars(value) if key.endswith("_cents") else _cell(value)])
    w.writerow([])
    w.writerow(["The estimate made before the show (whole plan)", "Value"])
    p = view["predicted"]
    w.writerow(["Expected profit", dollars(p["net_profit_cents"])])
    w.writerow(["Worst case (1 show in 10 is below this)", dollars(p["p10_cents"])])
    w.writerow(["Typical", dollars(p["p50_cents"])])
    w.writerow(["Best case (1 show in 10 is above this)", dollars(p["p90_cents"])])
    if isinstance(p["p_loss"], (int, float)) and not isinstance(p["p_loss"], bool):
        w.writerow(["Chance of a loss", "%.1f%%" % (p["p_loss"] * 100)])
    w.writerow([])
    w.writerow(["Fees used (as saved when the session started)", "Value"])
    for key, value in s["fees"].items():
        if key.endswith("_cents"):
            w.writerow([_label(key), dollars(value)])
        elif key.endswith("_bps") and isinstance(value, int):
            w.writerow([_label(key[:-4]) + " (%)", "%d.%02d" % (value // 100, value % 100)])
        else:
            w.writerow([_label(key), _cell(value)])
    w.writerow([])
    w.writerow(["#", "Time (UTC)", "What", "Price", "New buyer", "Packs", "Rarity", "Ships alone", "Note"])
    for row in view["events"]:
        e = row["event"]
        money = e.get("price_cents", e.get("prize_cents", e.get("cents")))
        yn = (lambda v: "" if v is None else ("yes" if v else "no"))
        w.writerow([row["seq"], row["at"], e.get("type", ""), dollars(money), yn(e.get("new_buyer")),
                    e.get("packs", e.get("packs_opened", "")), _cell(e.get("rarity", "")), yn(e.get("shipped_alone")),
                    _cell(e.get("note", ""))])
    return ("\ufeff" + buf.getvalue()).encode("utf-8")       # the mark lets Excel read it as UTF-8


# ---------------------------------------------------------------------------------------------
# Prices and pull rates for the page
# ---------------------------------------------------------------------------------------------
SOURCE_NAMES = {"tcgcsv": "TCGCSV", "manual": "typed by you", "newsbot": "Yu-Gi-Oh News Bot (TCGCSV)"}


def _named(row):
    row = dict(row)
    row["source_id"] = row.get("source")
    row["source"] = SOURCE_NAMES.get(row.get("source"), row.get("source"))
    return row


def prices_answer(app, con, code):
    o = prices.overview(con, code or None, app.newsbot_db)
    o["sealed"] = [_named(r) for r in o["sealed"]]
    o["prices"] = o["sealed"]                              # the list the page draws
    o["last_checked"] = o.get("checked_at")
    if code:
        o["best"] = {k: _named(v) for k, v in o["best"].items()}
        o["singles"] = [_named(r) for r in o["singles"]]
        o["singles_info"]["source"] = SOURCE_NAMES.get(o["singles_info"]["source"], o["singles_info"]["source"])
    return o


def price_code(value, allow_empty=False):
    if value in (None, "") and allow_empty:
        return ""
    code = pullrates.clean_code(value) if isinstance(value, str) else ""
    if not code:
        raise BadInput("Pick a set first (a code like BETB).")
    return code


def update_prices(app, con, data):
    only_keys(data, {"set_code"})
    code = price_code(data.get("set_code"))
    entry = pullrates.entry(con, code)
    res = prices.update_set(con, code, set_name=entry["name"] if entry else None,
                            group_id=pullrates.tcgcsv_group(code), fetcher=app.fetcher)
    out = prices_answer(app, con, code)
    out.update(updated=res["fetched"], offline=res["offline"], message=res["message"] or out.get("message", ""),
               requests=res["requests"])
    if res["offline"]:
        out["error"] = res["message"]                       # the page shows this next to the button
        return Reply(400, out)
    return out


def manual_price(app, con, data):
    only_keys(data, {"set_code", "kind", "name", "market_cents"})
    code = price_code(data.get("set_code"))
    cents = data.get("market_cents")
    if isinstance(cents, float) and cents.is_integer():
        cents = int(cents)
    try:
        prices.set_manual(con, code, data.get("kind"), cents, data.get("name") or "")
    except prices.BadPrice as e:
        raise BadInput(str(e))
    out = prices_answer(app, con, code)
    out["ok"] = True
    return out


def tuning(app, con, code):
    sales = db.sale_prices(con, code or None)
    best = prices.best_sealed(prices.sealed_prices(con, code)) if code else {}
    pack, box = best.get("pack"), best.get("box")
    pack_cents = pack["market_cents"] if pack and not pack["presale"] else None
    out = plain(app.calc.tune_prices(sales, pack_cents))
    if not isinstance(out, dict):
        out = {}
    out.update(set_code=code or None, sales=len(sales),
               market={"pack_cents": pack_cents, "box_cents": box["market_cents"] if box and not box["presale"] else None,
                       "taken_at": (pack or box or {}).get("taken_at")})
    guess = (read_defaults().get("price_guess") or {})
    if out.get("typical_cents") is None and guess.get("label"):
        out.setdefault("note", guess["label"])
    return out


def settings_answer(app, con, phone=False):
    fees = load_fees(app, con)
    age, warn = fees_age(fees)
    if app.phone:
        ph = app.phone.status(with_pin=not phone)
    else:
        ph = {"enabled": False, "up": False, "note": "The phone page is switched off (--no-phone).", "urls": [], "url": ""}
    out = {"fees": fees, "fee_check_days": fees.get("fee_check_days"), "fees_age_days": age, "fees_warning": warn,
           "checked_on": fees.get("checked_on"), "phone": ph, "client": "phone" if phone else "pc",
           "single_card_prices": "Yu-Gi-Oh News Bot (read-only)" if app.newsbot_db else "TCGCSV",
           "prices_attribution": prices.ATTRIBUTION}
    if not phone:
        out["data_folder"] = str(app.data)
    return out


def put_settings(app, con, data, phone=False):
    only_keys(data, {"fees", "fee_check_days"}, "setting")
    current = load_fees(app, con)
    changes = dict(need_params(data.get("fees"), "fees"))
    if "fee_check_days" in data:
        changes["fee_check_days"] = data["fee_check_days"]
    if not changes:
        raise BadInput("Nothing to change.")
    new = check_fees(app, current, changes)
    with db.tx(con):
        db.set_setting(con, "fees", new)
    out = settings_answer(app, con, phone)
    out["ok"] = True
    return out


def fees_checked(app, con, phone=False):
    fees = load_fees(app, con)
    fees["checked_on"] = today().isoformat()
    with db.tx(con):
        db.set_setting(con, "fees", fees)
    out = settings_answer(app, con, phone)
    out["ok"] = True
    return out


def state(app, con, phone=False):
    s = settings_answer(app, con, phone)
    batches = [batch_view(app, con, b, with_market=True) for b in db.list_batches(con)]
    return {"settings": {k: s[k] for k in s if k not in ("fees", "fees_age_days", "fees_warning")},
            "fees": s["fees"], "fees_age_days": s["fees_age_days"], "fees_warning": s["fees_warning"],
            "formats": plain(app.calc.format_specs()), "batches": batches, "sets": pullrates.all_sets(con),
            "defaults": read_defaults(), "version": __version__, "client": s["client"]}


# ---------------------------------------------------------------------------------------------
# The phone listener (Tailscale) and its PIN      [pattern: Yugioh_NewsBot newsbot/server.py]
# ---------------------------------------------------------------------------------------------
def is_tailscale(ip):
    try:
        a, b = (int(x) for x in ip.split(".")[:2])
    except (ValueError, AttributeError):
        return False
    return a == 100 and 64 <= b <= 127   # 100.64.0.0/10, the addresses Tailscale hands out


def _tailscale_exe():
    for cand in (r"C:\Program Files\Tailscale\tailscale.exe", r"C:\Program Files (x86)\Tailscale\tailscale.exe"):
        if os.path.isfile(cand):
            return cand
    return None


def tailscale_dns_name():
    """This PC's exact MagicDNS name (`tailscale status --json`, Self.DNSName, e.g. pc.tail1234.ts.net), or None."""
    exe = _tailscale_exe()
    if not exe:
        return None
    try:
        out = subprocess.run([exe, "status", "--json"], capture_output=True, text=True, timeout=8,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        name = (json.loads(out).get("Self") or {}).get("DNSName") or ""
    except (OSError, subprocess.SubprocessError, ValueError, AttributeError):
        return None
    name = name.strip().rstrip(".").lower()
    return name if name.endswith(".ts.net") else None


def tailscale_serving(dns, port):
    """True when `tailscale serve` sends https://<dns>:<port>/ to http://127.0.0.1:<port> (the one-time phone setup,
    tools/phone_setup.py). None when Tailscale can't be asked."""
    exe = _tailscale_exe()
    if not exe or not dns:
        return None
    try:
        out = subprocess.run([exe, "serve", "status", "--json"], capture_output=True, text=True, timeout=8,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
        conf = json.loads(out or "{}") or {}
    except (OSError, subprocess.SubprocessError, ValueError):
        return None
    if not isinstance(conf, dict):
        return None
    tcp = (conf.get("TCP") or {}).get(str(port)) or {}
    web = (conf.get("Web") or {}).get("%s:%d" % (dns, port)) or {}
    root = ((web.get("Handlers") or {}).get("/") or {}) if isinstance(web, dict) else {}
    want = {"http://127.0.0.1:%d" % port, "http://localhost:%d" % port, "127.0.0.1:%d" % port, "localhost:%d" % port}
    return bool(tcp.get("HTTPS")) and str(root.get("Proxy", "")).rstrip("/") in want


def tailscale_ip():
    """This PC's Tailscale IPv4 address (`tailscale ip -4`), or None."""
    exe = _tailscale_exe()
    if exe:
        try:
            out = subprocess.run([exe, "ip", "-4"], capture_output=True, text=True, timeout=8,
                                 creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)).stdout
            for line in out.split():
                if is_tailscale(line.strip()):
                    return line.strip()
        except (OSError, subprocess.SubprocessError):
            pass
    # No fallback to Windows' own address list: 100.64.0.0/10 is also handed out by some ISPs and hotspots, so
    # only an address Tailscale itself reports is used; otherwise the phone page stays off.
    return None


class Phone:
    """The PIN (data/phone.json), the logged-in phones (cookie sessions, kept in memory) and the lockout."""

    def __init__(self, data_dir, port):
        self.path = Path(data_dir) / "phone.json"
        self.port = port
        self.lock = threading.Lock()
        self.addr, self.note, self.dns, self.served = None, "Starting", None, False
        self.test = False
        self.fails, self.locked_until = 0, 0.0
        self.sessions = {}
        self.pin = None
        try:
            pin = json.loads(self.path.read_text(encoding="utf-8")).get("pin")
            if isinstance(pin, str) and re.fullmatch(r"\d{6}", pin):
                self.pin = pin
        except (OSError, ValueError, AttributeError):
            pass
        if self.pin is None:
            self.new_pin()

    def new_pin(self):
        with self.lock:
            self.pin = "%06d" % secrets.randbelow(10 ** 6)
            self.fails, self.locked_until = 0, 0.0
            self.sessions.clear()          # every phone logs in again with the new PIN
            tmp = self.path.with_name("phone.json.%s.tmp" % secrets.token_hex(4))
            tmp.write_text(json.dumps({"pin": self.pin}), encoding="utf-8")
            os.replace(tmp, self.path)

    def login(self, given):
        """(verdict, token): verdict 'ok' | 'wrong' | 'locked'."""
        with self.lock:
            now = time.monotonic()
            if now < self.locked_until:
                return "locked", None
            if isinstance(given, str) and secrets.compare_digest(given.encode("utf-8"), self.pin.encode("utf-8")):
                self.fails = 0
                token = secrets.token_urlsafe(32)
                self.sessions[token] = time.time() + SESSION_DAYS * 86400
                return "ok", token
            self.fails += 1
            if self.fails >= PIN_TRIES:
                self.fails, self.locked_until = 0, now + PIN_LOCK
                return "locked", None
            return "wrong", None

    def session_ok(self, token):
        if not token:
            return False
        with self.lock:
            exp = self.sessions.get(token)
            if exp is None:
                return False
            if exp < time.time():
                del self.sessions[token]
                return False
            return True

    def logout(self, token):
        with self.lock:
            self.sessions.pop(token, None)

    def set(self, addr, note, dns=None, served=False):
        with self.lock:
            self.addr, self.note, self.dns, self.served = addr, note, dns, bool(served)

    def status(self, with_pin=False):
        with self.lock:
            urls = []
            if self.addr and self.dns and self.served:
                urls.append("https://%s:%d/" % (self.dns, self.port))
            elif self.addr and self.test:
                urls.append("http://%s:%d/" % (self.addr, self.port))    # tests: the plain test listener
            out = {"enabled": True, "up": self.addr is not None, "note": self.note, "port": self.port,
                   "address": self.addr, "urls": urls, "url": urls[0] if urls else "",
                   "served": self.served, "setup": "python tools\\phone_setup.py",
                   "locked": time.monotonic() < self.locked_until, "phones_logged_in": len(self.sessions)}
            if with_pin:
                out["pin"] = self.pin
            return out


def run_phone(app, fixed_host=None, stop=None):
    """The phone listener: http on 127.0.0.1:<phone port> only. Tailscale's own `tailscale serve` (set up once,
    tools/phone_setup.py) answers https://<pc>.<tailnet>.ts.net:<phone port>/ on the tailnet and hands requests to
    it, so the phone gets a secure page it can install as a home-screen app, and nothing else on the network or the
    internet reaches it. Requests must carry that exact ts.net name as Host (a page in a PC browser can't), then the
    PIN. This loop keeps the name and the "is serve set up" answer fresh. fixed_host: tests only (that host is then
    the one accepted Host). stop: a threading.Event that ends it."""
    phone, announced = app.phone, None
    stop = stop or threading.Event()
    host = fixed_host or "127.0.0.1"
    while not stop.is_set():
        try:
            httpd = Server((host, phone.port), PhoneHandler)
            break
        except OSError as e:
            phone.set(None, "Could not listen on %s:%d (%s)" % (host, phone.port, e))
            if announced != "err":
                app.log("Phone page: could not listen on %s:%d (%s)" % (host, phone.port, e))
                announced = "err"
            stop.wait(PHONE_RECHECK)
    else:
        return
    httpd.app = app
    httpd.test_host = "%s:%d" % (fixed_host, phone.port) if fixed_host else None
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    while not stop.is_set():
        if fixed_host:
            phone.test = True
            phone.set(host, "", None, False)
        else:
            dns = tailscale_dns_name()
            served = tailscale_serving(dns, phone.port) if dns else None
            httpd.dns_name = dns
            if not dns:
                note, state = "Tailscale is off on this PC, so the phone can't reach YGOMath", "off"
            elif not served:
                note, state = ("One-time setup needed: run  python tools\\phone_setup.py  and click Yes on the "
                               "Windows box"), "setup"
            else:
                note, state = "", "up"
            phone.set(host, note, dns, bool(served))
            if announced != state:
                app.log({"off": "Phone page: Tailscale is off on this PC (checking every %d s)." % PHONE_RECHECK,
                         "setup": "Phone page: waiting for the one-time setup (python tools\\phone_setup.py).",
                         "up": "Phone page: https://%s:%d/ (Tailscale only, PIN on the PC's Settings tab)"
                               % (dns, phone.port)}[state])
                announced = state
        stop.wait(PHONE_RECHECK)
    httpd.shutdown()
    httpd.server_close()


# ---------------------------------------------------------------------------------------------
# HTTP
# ---------------------------------------------------------------------------------------------
class Server(ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = False   # a second copy must fail loudly, never share the port
    request_queue_size = 64
    app = None
    dns_name = None
    test_host = None

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()

    def handle_error(self, request, client_address):
        pass      # a phone that dropped its connection mid-answer is not worth a traceback in the log


ID = r"(\d{1,9})"
ROUTES = [
    # method, path pattern, handler name, PC only?
    ("GET", r"/api/ping", "api_ping", False),
    ("GET", r"/api/addons", "api_addons", False),
    ("GET", r"/api/state", "api_state", False),
    ("POST", r"/api/batches", "api_batch_add", False),
    ("PUT", r"/api/batches/" + ID, "api_batch_change", False),
    ("DELETE", r"/api/batches/" + ID, "api_batch_archive", False),
    ("POST", r"/api/plan", "api_plan", False),
    ("POST", r"/api/compare", "api_compare", False),
    ("GET", r"/api/sessions", "api_sessions", False),
    ("POST", r"/api/sessions", "api_session_start", False),
    ("GET", r"/api/sessions/" + ID, "api_session", False),
    ("GET", r"/api/sessions/" + ID + r"/csv", "api_session_csv", False),
    ("POST", r"/api/sessions/" + ID + r"/events", "api_event_add", False),
    ("DELETE", r"/api/sessions/" + ID + r"/events/" + ID, "api_event_undo", False),
    ("POST", r"/api/sessions/" + ID + r"/end", "api_session_end", False),
    ("POST", r"/api/find", "api_find", False),
    ("GET", r"/api/history", "api_history", False),
    ("GET", r"/api/pulls", "api_pulls", False),
    ("GET", r"/api/surprise", "api_surprise", False),
    ("PUT", r"/api/surprise", "api_surprise_put", False),
    ("POST", r"/api/surprise/suggest", "api_surprise_suggest", False),
    ("GET", r"/api/party", "api_party", False),
    ("PUT", r"/api/party", "api_party_put", False),
    ("POST", r"/api/party/suggest", "api_party_suggest", False),
    ("POST", r"/api/party/send", "api_party_send", False),
    ("GET", r"/api/pulls/cards", "api_pulls_cards", False),
    ("POST", r"/api/pulls", "api_pull_add", False),
    ("POST", r"/api/pulls/clear", "api_pulls_clear", False),
    ("PUT", r"/api/pulls/settings", "api_pulls_settings", False),
    ("PUT", r"/api/pulls/cost", "api_pulls_cost", False),
    ("POST", r"/api/pulls/" + ID + r"/sold", "api_pull_sold", False),
    ("DELETE", r"/api/pulls/sales/" + ID, "api_pull_sale_undo", False),
    ("POST", r"/api/pulls/sales/clear", "api_pull_sales_clear", False),
    ("PUT", r"/api/pulls/" + ID, "api_pull_change", False),
    ("DELETE", r"/api/pulls/" + ID, "api_pull_delete", False),
    ("POST", r"/api/history/learn", "api_history_learn", False),
    ("POST", r"/api/hold", "api_hold", False),
    ("GET", r"/api/settings", "api_settings", False),
    ("PUT", r"/api/settings", "api_settings_put", False),
    ("POST", r"/api/settings/fees-checked", "api_fees_checked", False),
    ("POST", r"/api/settings/new-pin", "api_new_pin", True),
    ("GET", r"/api/prices", "api_prices", False),
    ("POST", r"/api/prices/update", "api_prices_update", False),
    ("PUT", r"/api/prices/manual", "api_prices_manual", False),
    ("GET", r"/api/pullrates", "api_pullrates", False),
    ("GET", r"/api/pullrates/([A-Za-z0-9-]{2,16})", "api_pullrate", False),
    ("PUT", r"/api/pullrates/([A-Za-z0-9-]{2,16})", "api_pullrate_put", False),
    ("GET", r"/api/case-rates/([A-Za-z0-9-]{2,16})", "api_case_rates", False),
    ("PUT", r"/api/case-rates/([A-Za-z0-9-]{2,16})", "api_case_rates_put", False),
    ("GET", r"/api/tuning", "api_tuning", False),
    ("GET", r"/api/art/([A-Za-z0-9-]{2,16})", "api_art", False),
    ("POST", r"/api/login", "api_login", False),
    ("POST", r"/api/logout", "api_logout", False),
    ("POST", r"/api/quit", "api_quit", True),
]
ROUTES = [(m, re.compile(p), h, pc) for m, p, h, pc in ROUTES]
OPEN_TO_PHONE = {"api_login"}          # reachable before the PIN


class Handler(BaseHTTPRequestHandler):
    server_version = SERVER_NAME
    sys_version = ""
    protocol_version = "HTTP/1.1"
    phone = False
    timeout = 15          # a half-sent request can't hold a server thread forever

    @property
    def app(self):
        return self.server.app

    def log_message(self, fmt, *args):
        pass   # quiet: the log is for errors and starts

    # -- answers ---------------------------------------------------------------------------
    def _send(self, code, body, ctype, extra=None, cache="no-store"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", cache)
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        # same-origin, not no-referrer: with no-referrer a browser sends "Origin: null" on our own page's POSTs
        self.send_header("Referrer-Policy", "same-origin")
        if ctype.startswith("text/html"):
            self.send_header("Content-Security-Policy", CSP)
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        if code >= 400 and "Connection" not in (extra or {}):
            # a refused request may leave its body unread: never read it as the next request
            self.send_header("Connection", "close")
            self.close_connection = True
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_json(self, code, obj, extra=None):
        try:
            body = json.dumps(obj, allow_nan=False).encode("utf-8")
        except (TypeError, ValueError):
            # the page must never be handed NaN / Infinity or something that isn't data
            self.app.log("An answer for %s could not be written as JSON (NaN, Infinity or a non-data value)." % self.path)
            code, body = 500, json.dumps({"error": "YGOMath worked out a number it can't show. Nothing was saved; "
                                                   "check the numbers you typed and try again."}).encode("utf-8")
        self._send(code, body, "application/json; charset=utf-8", extra)

    def send_text(self, code, text):
        self.close_connection = True
        self._send(code, text.encode("utf-8"), "text/plain; charset=utf-8", {"Connection": "close"})

    # -- who is asking ---------------------------------------------------------------------
    def own_hosts(self):
        port = self.server.server_address[1]
        return {"127.0.0.1:%d" % port, "localhost:%d" % port}

    def host_ok(self):
        return (self.headers.get("Host") or "").lower() in self.own_hosts()

    def own_origins(self):
        return {"http://" + h for h in self.own_hosts()}

    def write_ok(self):
        """A changing request must come from our own page (see the top of this file)."""
        origin = self.headers.get("Origin")
        if origin is not None and origin.lower() not in self.own_origins():
            return False
        site = self.headers.get("Sec-Fetch-Site")
        return site is None or site.lower() in ("same-origin", "none")

    # -- files -----------------------------------------------------------------------------
    def serve_web(self, rel):
        if not re.fullmatch(r"[A-Za-z0-9_-]+(\.[A-Za-z0-9_-]+)*", rel):
            return self.send_text(404, "Not found")
        full = paths.WEB / rel
        if rel in BRAND_FILES and (self.app.data / "brand" / rel).is_file():
            full = self.app.data / "brand" / rel          # the owner's icons from card art (tools/make_icons.py --art)
        ext = full.suffix.lower()
        if ext not in TYPES:
            return self.send_text(404, "Not found")
        if not full.is_file():
            if rel == "index.html":
                return self._send(200, NO_PAGE.encode("utf-8"), TYPES[".html"])
            return self.send_text(404, "Not found")
        self._send(200, full.read_bytes(), TYPES[ext], cache="no-cache")

    def serve_addon(self, path):
        """A page file of a local add-on (ygomath/addons.py). The PC page only."""
        full = None if self.phone else addons.web_file(path)
        if full is None or full.suffix.lower() not in TYPES:
            return self.send_text(404, "Not found")
        self._send(200, full.read_bytes(), TYPES[full.suffix.lower()], cache="no-cache")

    def serve_art(self, name):
        """A saved card picture (<data>/art/img). The name never changes its picture, so phones may keep it a week."""
        full = self.app.art.file(name) if self.app.art else None
        if full is None:
            return self.send_text(404, "Not found")
        self._send(200, full.read_bytes(), TYPES[".jpg"], cache="private, max-age=604800")

    # -- entry points ----------------------------------------------------------------------
    def do_GET(self):
        self.handle_request("GET")

    def do_HEAD(self):
        self.handle_request("GET")

    def do_POST(self):
        self.handle_request("POST")

    def do_PUT(self):
        self.handle_request("PUT")

    def do_DELETE(self):
        self.handle_request("DELETE")

    def do_PATCH(self):
        self.handle_request("PATCH")

    def gate(self, method, path):
        """Phone only: the PIN wall. True = carry on."""
        return True

    def handle_request(self, method):
        try:
            if not self.host_ok():
                return self.send_text(403, "Forbidden")
            path = urllib.parse.urlsplit(self.path).path
            if method != "GET" and not self.write_ok():
                return self.send_json(403, {"error": "That request did not come from the YGOMath page."})
            if not self.gate(method, path):
                return
            if not path.startswith("/api/"):
                if method != "GET":
                    return self.send_json(404, {"error": "Not found"})
                if path in ("/", "/index.html"):
                    return self.serve_web("index.html")
                if path == "/login":
                    return self.serve_web("login.html")
                if path.startswith("/art/"):
                    return self.serve_art(path[5:])
                if path.startswith("/addons/"):
                    return self.serve_addon(path)
                return self.serve_web(path.lstrip("/"))
            self.api(method, path)
        except (ConnectionError, TimeoutError):
            self.close_connection = True
        except Exception:
            self.app.log("Unexpected problem on %s %s:\n%s" % (method, self.path.split("?")[0], traceback.format_exc(limit=8)))
            try:
                self.send_json(500, {"error": "Something went wrong inside YGOMath. Nothing was lost; try again."})
            except Exception:
                self.close_connection = True

    # -- the API ---------------------------------------------------------------------------
    def read_body(self, limit):
        """The raw body of a request, for a local add-on that takes a file. Refuses more than `limit` bytes."""
        if self.headers.get("Transfer-Encoding"):
            raise BadInput("Send a plain body with a length.")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise BadInput("Bad length.")
        if n < 0 or n > limit:
            raise BadInput("That is too big.")
        return self.rfile.read(n) if n else b""

    @property
    def kit(self):
        """This module, for a local add-on's route: kit.Reply, kit.BadInput, kit.NotFound, kit.load_fees... An add-on
        must not import ygomath.server itself: started with -m, this module is __main__ and a second copy would have
        other classes."""
        return sys.modules[__name__]

    def addon(self, func, hit):
        """Run a local add-on's route (ygomath/addons.py): plain data goes out as JSON, a Reply as it is."""
        try:
            answer = func(self, *hit.groups())
        except BadInput as e:
            return self.send_json(400, {"error": str(e)})
        except NotFound as e:
            return self.send_json(404, {"error": str(e)})
        if not isinstance(answer, Reply):
            return self.send_json(200, answer)
        if answer.body is not None:
            return self._send(answer.code, answer.body, answer.ctype, answer.headers)
        self.send_json(answer.code, answer.obj, answer.headers)

    def read_json(self):
        if self.headers.get("Transfer-Encoding"):
            raise BadInput("Send a plain body with a length.")
        try:
            n = int(self.headers.get("Content-Length") or 0)
        except ValueError:
            raise BadInput("Bad length.")
        if n < 0 or n > JSON_MAX:
            raise BadInput("That request is too big.")
        if n == 0:
            return {}
        ctype = (self.headers.get("Content-Type") or "").split(";")[0].strip().lower()
        if ctype != "application/json":
            raise BadInput("Send JSON (Content-Type: application/json).")
        raw = self.rfile.read(n)

        def no_const(name):
            raise BadInput("One of the numbers sent is not a real number, which is not allowed.")
        try:
            data = json.loads(raw.decode("utf-8"), parse_constant=no_const)
        except BadInput:
            raise
        except (UnicodeDecodeError, ValueError, RecursionError):
            raise BadInput("That was not valid JSON.")
        if not isinstance(data, dict):
            raise BadInput("Send a JSON object.")
        return data

    def api(self, method, path):
        found, other_method = None, False
        for m, pattern, name, pc_only in ROUTES:
            hit = pattern.fullmatch(path)
            if not hit:
                continue
            if m != method:
                other_method = True
                continue
            found = (name, pc_only, hit)
            break
        if found is None and not self.phone:
            for m, pattern, func in addons.routes(log=self.app.log):
                hit = pattern.fullmatch(path)
                if hit and m == method:
                    return self.addon(func, hit)
        if found is None or (found[1] and self.phone) or (found[0] in ("api_login", "api_logout") and not self.phone):
            return self.send_json(405 if other_method and found is None else 404, {"error": "Not found"})
        name, _pc, hit = found
        self.query = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
        con = None
        try:
            data = self.read_json() if method != "GET" else {}
            con = self.app.db()
            answer = getattr(self, name)(con, data, *hit.groups())
        except BadInput as e:
            return self.send_json(400, {"error": str(e)})
        except NotFound as e:
            return self.send_json(404, {"error": str(e)})
        except pullrates.BadRates as e:
            return self.send_json(400, {"error": str(e)})
        except sqlite3.Error as e:
            self.app.log("database error on %s %s: %s" % (method, path, e))
            return self.send_json(503, {"error": "The database is busy. Nothing was saved; try again in a moment."})
        except Exception as e:
            if self.app.is_validation_error(e):
                out = {"error": str(e) or "One of the numbers can't be used."}
                if isinstance(getattr(e, "field", None), str):
                    out["field"] = e.field              # which box the message belongs to
                return self.send_json(400, out)
            raise
        finally:
            if con is not None:
                con.close()
        if isinstance(answer, Reply):
            if answer.body is not None:
                self._send(answer.code, answer.body, answer.ctype, answer.headers)
            else:
                self.send_json(answer.code, answer.obj, answer.headers)
            if answer.after:
                answer.after()
            return
        self.send_json(200, answer)

    def qs(self, name, default=""):
        return (self.query.get(name, [default])[0] or default)[:100]

    def api_ping(self, con, data):
        return {"app": SERVER_NAME, "version": __version__}

    def api_addons(self, con, data):
        return {"addons": [] if self.phone else addons.pages()}

    def api_state(self, con, data):
        return state(self.app, con, self.phone)

    def api_batch_add(self, con, data):
        fields = clean_batch(self.app, con, data)
        bid = db.add_batch(con, fields)
        return batch_view(self.app, con, db.get_batch(con, bid), with_market=True)

    def api_batch_change(self, con, data, bid):
        old = db.get_batch(con, int(bid))
        if old is None:
            raise NotFound("That batch no longer exists.")
        fields = clean_batch(self.app, con, data, old)
        if data.get("packs_left") is not None:
            packs = fields["quantity"] * fields["packs_per_unit"]           # a count of packs, not money
            left = as_int(data["packs_left"], "Packs left", 0, packs)
            fields["packs_adjust"] = left - (packs - old["packs_used"])
        db.update_batch(con, int(bid), fields)
        return batch_view(self.app, con, db.get_batch(con, int(bid)), with_market=True)

    def api_batch_archive(self, con, data, bid):
        if not db.archive_batch(con, int(bid)):
            raise NotFound("That batch no longer exists.")
        return {"ok": True}

    def api_plan(self, con, data):
        return plan(self.app, con, data)[2]

    def api_compare(self, con, data):
        return compare(self.app, con, data)

    def api_find(self, con, data):
        return find(self.app, con, data)

    def api_history(self, con, data):
        return history_view(self.app)

    def api_pulls(self, con, data):
        return pulls_view(self.app, con)

    def api_surprise(self, con, data):
        return surprise_view(self.app, con)

    def api_surprise_put(self, con, data):
        return surprise_put(self.app, con, data)

    def api_surprise_suggest(self, con, data):
        return surprise_suggest(self.app, con, data)

    def api_party(self, con, data):
        return party_view(self.app, con)

    def api_party_put(self, con, data):
        return party_put(self.app, con, data)

    def api_party_suggest(self, con, data):
        return party_suggest(self.app, con, data)

    def api_party_send(self, con, data):
        return party_send(self.app, con, data)

    def api_pulls_cards(self, con, data):
        return pull_cards(self.app, con, self.qs("set_code"), self.qs("q"))

    def api_pull_add(self, con, data):
        return pull_add(self.app, con, data)

    def api_pull_change(self, con, data, pull_id):
        return pull_change(self.app, con, data, int(pull_id))

    def api_pull_delete(self, con, data, pull_id):
        return pull_change(self.app, con, {"qty": 0}, int(pull_id))

    def api_pulls_clear(self, con, data):
        return pull_clear(self.app, con, data)

    def api_pulls_settings(self, con, data):
        return pull_settings_put(self.app, con, data)

    def api_pull_sold(self, con, data, pull_id):
        return pull_sold(self.app, con, data, int(pull_id))

    def api_pull_sale_undo(self, con, data, sale_id):
        return pull_sale_undo(self.app, con, int(sale_id))

    def api_pull_sales_clear(self, con, data):
        return pull_sales_clear(self.app, con, data)

    def api_pulls_cost(self, con, data):
        return pull_cost_put(self.app, con, data)

    def api_history_learn(self, con, data):
        return history_learn(self.app)

    def api_hold(self, con, data):
        return hold(self.app, con, data)

    def api_sessions(self, con, data):
        return {"sessions": [session_view(con, s) for s in db.list_sessions(con, limit=SESSIONS_LISTED)]}

    def api_session_start(self, con, data):
        return create_session(self.app, con, data)

    def api_session(self, con, data, sid):
        return session_view(con, need_session(con, int(sid)))

    def api_session_csv(self, con, data, sid):
        s = need_session(con, int(sid))
        name = "ygomath-session-%d-%s.csv" % (s["id"], s["started"][:10])
        return Reply(200, body=session_csv(con, s), ctype="text/csv; charset=utf-8",
                     headers={"Content-Disposition": 'attachment; filename="%s"' % name})

    def api_event_add(self, con, data, sid):
        return add_event(self.app, con, int(sid), data)

    def api_event_undo(self, con, data, sid, seq):
        return undo_event(self.app, con, int(sid), int(seq))

    def api_session_end(self, con, data, sid):
        return end_session(self.app, con, int(sid), data)

    def api_settings(self, con, data):
        return settings_answer(self.app, con, self.phone)

    def api_settings_put(self, con, data):
        return put_settings(self.app, con, data, self.phone)

    def api_fees_checked(self, con, data):
        return fees_checked(self.app, con, self.phone)

    def api_new_pin(self, con, data):
        if not self.app.phone:
            raise BadInput("The phone page is switched off.")
        self.app.phone.new_pin()
        out = settings_answer(self.app, con, False)
        out["ok"] = True
        return out

    def api_prices(self, con, data):
        return prices_answer(self.app, con, price_code(self.qs("set_code"), allow_empty=True))

    def api_prices_update(self, con, data):
        return update_prices(self.app, con, data)

    def api_prices_manual(self, con, data):
        return manual_price(self.app, con, data)

    def api_pullrates(self, con, data):
        b = pullrates.builtin()
        return {"checked": b.get("checked"), "notes": b.get("notes", ""), "sets": pullrates.all_sets(con)}

    def api_pullrate(self, con, data, code):
        entry = pullrates.entry(con, code)
        if entry is None:
            raise NotFound("YGOMath has no pull rates for %s yet. You can add your own." % code.upper())
        return entry

    def api_pullrate_put(self, con, data, code):
        entry = pullrates.save_override(con, code, data)
        if entry is None:
            return {"ok": True, "code": code.upper(), "removed": True, "rarities": []}
        return dict(entry, ok=True)

    def api_tuning(self, con, data):
        return tuning(self.app, con, price_code(self.qs("set_code"), allow_empty=True))

    def api_case_rates(self, con, data, code):
        return case_rates(self.app, con, code)

    def api_case_rates_put(self, con, data, code):
        only_keys(data, {"rows", "reset"})
        if data.get("reset") is True:
            rows = []
        else:
            rows = data.get("rows")
            if not isinstance(rows, list):
                raise BadInput("Send the rows of hits per case as a list.")
        try:
            pullrates.save_case_hits(con, code, rows)
        except pullrates.BadRates as e:
            raise BadInput(str(e))
        return case_rates(self.app, con, code)

    def api_art(self, con, data, code):
        """The chase cards and booster picture of a set. The first ask starts the download in the background
        (state 'fetching'); the page asks again until it is 'ready'."""
        code = code.upper()
        if self.app.art is None:
            return {"code": code, "state": "none", "set_image": None, "cards": [], "note": "Card art is off."}
        info = next((s for s in pullrates.all_sets(con) if s.get("code") == code), None)
        if info is None:
            return dict(self.app.art.status(code), state="none", note="This set isn't in the list, so there is no card art.")
        rows, _info = prices.singles(con, code, self.app.newsbot_db, limit=400)
        known = [{"name": r.get("name") or "", "rarity": r.get("rarity") or "", "market_cents": r.get("market_cents")} for r in rows]
        return self.app.art.ensure(code, info.get("name") or code, known)

    def api_quit(self, con, data):
        if data:
            raise BadInput("Send {}.")
        self.app.log("Stopping (asked by launch.pyw --stop).")
        return Reply(200, {"ok": True},
                     after=lambda: threading.Thread(target=self.server.shutdown, daemon=True).start())


class PhoneHandler(Handler):
    """The phone (https://<pc>.<tailnet>.ts.net:5481/ through `tailscale serve`): the same page and API after a PIN
    login. Not for the phone: seeing or changing the PIN, the data folder path, stopping the server."""
    phone = True
    # reachable before the PIN: the login page and what an iPhone fetches without cookies to install the app
    OPEN_FILES = {"login.html", "login.js", "login.css", "app.css", "theme.css", "icon.svg", "favicon.ico",
                  "manifest.webmanifest", "icon-180.png", "icon-192.png", "icon-512.png", "icon-maskable.png"}

    def own_hosts(self):
        port = self.server.server_address[1]
        if self.server.test_host:
            return {self.server.test_host}
        dns = getattr(self.server, "dns_name", None)    # the exact name from Tailscale, not any <pc>.*.ts.net
        return {"%s:%d" % (dns, port), dns} if dns else set()

    def own_origins(self):
        return {"https://%s" % h for h in self.own_hosts() if ":" in h} | \
               ({"http://" + self.server.test_host} if self.server.test_host else set())

    def secure(self):
        return "" if self.server.test_host else "; Secure"

    def token(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            k, _, v = part.strip().partition("=")
            if k == COOKIE:
                return v
        return ""

    def gate(self, method, path):
        phone = self.app.phone
        if method == "GET" and path.lstrip("/") in self.OPEN_FILES:
            return True
        if method == "POST" and path == "/api/login":
            return True
        if phone.session_ok(self.token()):
            if method == "GET" and path == "/login":
                self._send(303, b"", "text/plain", {"Location": "/"})
                return False
            return True
        if path.startswith("/api/"):
            self.send_json(401, {"error": "Log in with the PIN first.", "login": True})
        elif method == "GET" and path in ("/", "/index.html", "/login"):
            self.serve_web("login.html")
        else:
            self.send_text(404, "Not found")
        return False

    def api_login(self, con, data):
        if set(data) != {"pin"} or not isinstance(data["pin"], str) or len(data["pin"]) > 20:
            raise BadInput("Type the 6-digit PIN shown on the PC's Settings tab.")
        verdict, token = self.app.phone.login(data["pin"].strip())
        if verdict == "ok":
            cookie = "%s=%s; Path=/; Max-Age=%d; HttpOnly; SameSite=Strict%s" % (COOKIE, token, SESSION_DAYS * 86400,
                                                                          self.secure())
            return Reply(200, {"ok": True}, headers={"Set-Cookie": cookie})
        if verdict == "locked":
            return Reply(429, {"error": "Too many wrong PINs. Wait 5 minutes, or press New PIN on the PC's Settings tab."})
        return Reply(401, {"error": "Wrong PIN."})

    def api_logout(self, con, data):
        self.app.phone.logout(self.token())
        return Reply(200, {"ok": True},
                     headers={"Set-Cookie": "%s=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict%s" % (COOKIE, self.secure())})


# ---------------------------------------------------------------------------------------------
# Start
# ---------------------------------------------------------------------------------------------
def start(data_dir=None, port=PORT, phone_port=PHONE_PORT, phone_host=None, log=None, calc=None, fetcher=None,
          newsbot_db="auto"):
    """Take the PC port, THEN open / upgrade the database, then start the phone watcher. Returns the PC server
    (call serve_forever on it; its .app holds the shared state, .stop_phone ends the phone watcher).
    Tests call this in-process with their own calc stand-in, fetcher and temp folder."""
    log = log or print
    data = paths.data_dir(data_dir)
    if calc is None:
        calc = importlib.import_module("ygomath.calc")
    if newsbot_db == "auto":
        # the real News Bot database is read only next to the real data folder, never from a test's temp folder
        newsbot_db = paths.newsbot_db_path() if paths.is_live(data) else None
    httpd = Server(("127.0.0.1", port), Handler)      # the port first: a second copy stops here, before the database
    try:
        db.init(data)
        app = App(data, calc, log, fetcher, newsbot_db)
        httpd.app = app
        app.pc_server = httpd
        httpd.stop_phone = threading.Event()
        threading.Thread(target=app.history.keep_current, args=(httpd.stop_phone,), daemon=True).start()
        if phone_port:
            app.phone = Phone(data, phone_port)
            threading.Thread(target=run_phone, args=(app, phone_host, httpd.stop_phone), daemon=True).start()
        else:
            log("Phone page: off (--no-phone).")
    except BaseException:
        httpd.server_close()
        raise
    return httpd


def main(argv=None):
    ap = argparse.ArgumentParser(description="YGOMath: Whatnot rip-profit calculator (server)")
    ap.add_argument("--data", default=None, help="data folder (default: the project's data folder, or YGOMATH_DATA)")
    ap.add_argument("--port", type=int, default=PORT)
    ap.add_argument("--phone-port", type=int, default=PHONE_PORT)
    ap.add_argument("--no-phone", action="store_true", help="no phone listener")
    ap.add_argument("--phone-host", default=None, help=argparse.SUPPRESS)   # tests only: accept plain 127.0.0.1 requests
    args = ap.parse_args(argv)
    if args.phone_host and args.phone_host != "127.0.0.1":
        ap.error("--phone-host is for tests and must be 127.0.0.1")

    def log(msg):
        print("%s  %s" % (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), msg), flush=True)

    try:
        httpd = start(args.data, args.port, 0 if args.no_phone else args.phone_port, args.phone_host, log=log)
    except OSError as e:
        log("Could not start on port %d: %s. Is YGOMath already running?" % (args.port, e))
        sys.exit(1)
    except ImportError as e:
        log("Could not start: the maths module (ygomath/calc.py) is missing or broken: %s" % e)
        sys.exit(1)
    log("YGOMath %s: http://127.0.0.1:%d/  (data: %s)" % (__version__, args.port, httpd.app.data))
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        httpd.stop_phone.set()
        httpd.server_close()
        log("Stopped.")


if __name__ == "__main__":
    main()
