"""Pull rates per product: ygomath/pull_rates.json (built from the research by tools/build_pull_rates.py) plus
the user's own changes kept in the database (table pull_overrides).

An entry has the shape CONTRACT.md 1.5 gives the maths module:
  {"code","name","product","packs_per_box","cards_per_pack","boxes_per_case",
   "rarities":[{"rarity","per_pack"|null,"per_box"|null,"text","source","confirmed"}],"notes"}
plus, for the page: "has_rates", "overridden", "release" and "packs_per_case" (when both sizes are known).
"""
import json
import math
import re

from . import db, paths

CODE_RE = re.compile(r"[A-Z0-9][A-Z0-9-]{1,15}")
OVERRIDE_KEYS = {"rarities", "packs_per_box", "cards_per_pack", "boxes_per_case", "name", "product", "notes", "reset",
                 "case_hits"}
CASE_HIT_KEYS = {"rarities", "per", "min", "max"}
RARITY_KEYS = {"rarity", "per_pack", "per_box", "text", "source", "confirmed"}
OWN_SOURCE = "Your own entry"

_cache = {"mtime": None, "data": None}


class BadRates(ValueError):
    """A pull-rate change we refuse, with a plain-words message."""


def clean_code(code) -> str:
    """Upper-case set code, or '' when it is not one."""
    c = str(code or "").strip().upper()
    return c if CODE_RE.fullmatch(c) else ""


def builtin() -> dict:
    """{"checked", "notes", "sets": [...]} from ygomath/pull_rates.json (read again when the file changes)."""
    try:
        mtime = paths.PULL_RATES.stat().st_mtime_ns
    except OSError:
        return {"checked": None, "notes": "", "sets": []}
    if _cache["mtime"] != mtime:
        _cache["data"] = json.loads(paths.PULL_RATES.read_text(encoding="utf-8"))
        _cache["mtime"] = mtime
    return _cache["data"]


def has_rates(entry) -> bool:
    """True when at least one rarity has a number to work with."""
    return any(r.get("per_pack") is not None or r.get("per_box") is not None for r in entry.get("rarities") or [])


def _finish(entry, overridden):
    e = dict(entry)
    e.setdefault("release", None)
    e["has_rates"] = has_rates(e)
    e["overridden"] = overridden
    ppb, bpc = e.get("packs_per_box"), e.get("boxes_per_case")
    e["packs_per_case"] = ppb * bpc if isinstance(ppb, int) and isinstance(bpc, int) else None
    return e


def all_sets(con) -> list:
    """Every product, the user's changes applied; sets the user added themselves come last."""
    overrides = db.get_overrides(con) if con is not None else {}
    out, seen = [], set()
    for s in builtin().get("sets", []):
        o = overrides.get(s["code"])
        e = dict(s)
        if o:
            e.update({k: v for k, v in o.items() if k in OVERRIDE_KEYS and k != "reset"})
            e["override_updated"] = o.get("_updated")
        out.append(_finish(e, bool(o and set(o) - {"case_hits", "_updated"})))     # hits per case alone: still Konami's rates
        seen.add(s["code"])
    for code in sorted(set(overrides) - seen):
        o = overrides[code]
        e = {"code": code, "name": o.get("name") or code, "release": None, "product": o.get("product") or "",
             "packs_per_box": o.get("packs_per_box"), "cards_per_pack": o.get("cards_per_pack"),
             "boxes_per_case": o.get("boxes_per_case"), "rarities": o.get("rarities") or [],
             "notes": o.get("notes") or "", "override_updated": o.get("_updated"), "own_set": True}
        out.append(_finish(e, True))
    return out


def entry(con, code):
    """The entry for a set code, or None (the maths then asks for a hand-typed rate)."""
    code = clean_code(code)
    if not code:
        return None
    return next((s for s in all_sets(con) if s["code"] == code), None)


def tcgcsv_group(code):
    s = next((s for s in builtin().get("sets", []) if s["code"] == code), None)
    return s.get("tcgcsv_group") if s else None


def _count(value, label, lo=1, hi=100000, allow_none=True):
    if value is None and allow_none:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise BadRates("%s must be a whole number from %d to %d." % (label, lo, hi))
    return value


def _rate(value, label, hi):
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value) or not 0 <= value <= hi:
        raise BadRates("%s must be a number from 0 to %s (or empty)." % (label, hi))
    if 0 < value < 1e-6:                  # calc.MIN_CHANCE: smaller chances break the maths
        raise BadRates("%s is too small to work with: type 0 or at least 0.000001." % label)
    return value


def _text(value, label, limit, default=""):
    if value is None:
        return default
    if not isinstance(value, str) or len(value) > limit:
        raise BadRates("%s must be text of at most %d letters." % (label, limit))
    return value.strip()


def clean_override(body) -> dict:
    """Check a PUT /api/pullrates/<code> body and return what is stored. Raises BadRates."""
    if not isinstance(body, dict):
        raise BadRates("Send the pull rates as an object.")
    extra = set(body) - OVERRIDE_KEYS
    if extra:
        raise BadRates("Unknown field: %s." % sorted(extra)[0])
    out = {}
    for key, label in (("packs_per_box", "Packs per box"), ("cards_per_pack", "Cards per pack"),
                       ("boxes_per_case", "Boxes per case")):
        if key in body:
            out[key] = _count(body[key], label, 1, 10000)
    for key, label, limit in (("name", "The set name", 120), ("product", "The product", 120), ("notes", "The notes", 2000)):
        if key in body:
            out[key] = _text(body[key], label, limit)
    if "rarities" in body:
        rows = body["rarities"]
        if not isinstance(rows, list) or len(rows) > 40:
            raise BadRates("Send the rarities as a list (40 at most).")
        clean, names = [], set()
        for r in rows:
            if not isinstance(r, dict):
                raise BadRates("Each rarity must be an object.")
            extra = set(r) - RARITY_KEYS - {"other_sources", "derived_from"}
            if extra:
                raise BadRates("Unknown rarity field: %s." % sorted(extra)[0])
            name = _text(r.get("rarity"), "The rarity name", 100)
            if not name:
                raise BadRates("Every rarity needs a name.")
            if name.casefold() in names:
                raise BadRates('"%s" is listed twice. Each rarity can be listed once.' % name)
            names.add(name.casefold())
            confirmed = r.get("confirmed", False)
            if not isinstance(confirmed, bool):
                raise BadRates("Confirmed must be true or false.")
            clean.append({"rarity": name,
                          "per_pack": _rate(r.get("per_pack"), 'The chance per pack for "%s"' % name, 1),
                          "per_box": _rate(r.get("per_box"), 'The number per box for "%s"' % name, 10000),
                          "text": _text(r.get("text"), "The note", 600),
                          "source": _text(r.get("source"), "The source", 400) or OWN_SOURCE,
                          "confirmed": confirmed})
        out["rarities"] = clean
    if "case_hits" in body:
        out["case_hits"] = clean_case_hits(body["case_hits"])
    return out


def clean_case_hits(rows) -> list:
    """The owner's hits per case for the singles format: [{"rarities": [names], "per": "case"|"box", "min", "max"}]."""
    if not isinstance(rows, list) or len(rows) > 30:
        raise BadRates("Send the hits per case as a list (30 rows at most).")
    out, seen = [], set()
    for r in rows:
        if not isinstance(r, dict):
            raise BadRates("Each row of hits per case must be an object.")
        extra = set(r) - CASE_HIT_KEYS
        if extra:
            raise BadRates("Unknown field in hits per case: %s." % sorted(extra)[0])
        names = r.get("rarities")
        if not isinstance(names, list) or not 1 <= len(names) <= 8:
            raise BadRates("Each row needs 1 to 8 rarities.")
        clean_names = []
        for n in names:
            n = _text(n, "A rarity name", 100)
            if not n:
                raise BadRates("A rarity name can't be empty.")
            if n.casefold() in seen:
                raise BadRates('"%s" is in two rows. Each rarity can be in one row.' % n)
            seen.add(n.casefold())
            clean_names.append(n)
        per = r.get("per", "case")
        if per not in ("case", "box"):
            raise BadRates("Per must be case or box.")
        lo = _count(r.get("min"), "The lowest number", 0, 100000, allow_none=False)
        hi = _count(r.get("max"), "The highest number", 0, 100000, allow_none=False)
        if lo > hi:
            raise BadRates("The lowest number can't be more than the highest (%s)." % " + ".join(clean_names))
        out.append({"rarities": clean_names, "per": per, "min": lo, "max": hi})
    return out


def save_case_hits(con, code, rows):
    """Store the owner's hits per case for a known set; an empty list (or None) goes back to the research rates."""
    code = clean_code(code)
    if not code or entry(con, code) is None:
        raise BadRates("That set isn't in YGOMath's list.")
    old = db.get_overrides(con).get(code, {})
    old.pop("_updated", None)
    if rows:
        old["case_hits"] = clean_case_hits(rows)
    else:
        old.pop("case_hits", None)
    if old:
        db.set_override(con, code, old)
    else:
        db.delete_override(con, code)
    return entry(con, code)


def save_override(con, code, body):
    """Store the user's rates for a set (or, with {"reset": true}, go back to the built-in ones).
    Returns the entry as it now is (None after resetting a set the user had added themselves)."""
    code = clean_code(code)
    if not code:
        raise BadRates("A set code is 2 to 16 letters or digits, like BETB.")
    if isinstance(body, dict) and body.get("reset") is True:
        if set(body) != {"reset"}:
            raise BadRates("Send only reset to go back to the built-in rates.")
        db.delete_override(con, code)
        return entry(con, code)
    clean = clean_override(body)
    if not clean:
        raise BadRates("Nothing to change.")
    known = any(s["code"] == code for s in builtin().get("sets", []))
    old = db.get_overrides(con).get(code, {})
    old.pop("_updated", None)
    merged = dict(old, **clean)
    if not known and "rarities" not in merged:
        raise BadRates("%s is not a set YGOMath knows yet: send its rarities to add it." % code)
    db.set_override(con, code, merged)
    return entry(con, code)
