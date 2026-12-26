"""YGOMath maths module: every number the app shows is worked out here.

Rules (CONTRACT.md section 1):
- Money is whole cents (int). Rates are basis points (800 = 8%). Chances are floats 0..1.
- Every fee is rounded to the cent on its own, per order, the way a receipt shows it.
- Simulations use random.Random(seed): the same inputs give the same answer.
- Nothing here returns NaN or Infinity: every division is guarded.

Standard library only.
"""
from __future__ import annotations

import json
import math
import random
import re
from collections import Counter
from dataclasses import dataclass, field, fields, asdict
from pathlib import Path

DEFAULT_RUNS = 10000
DEFAULT_SEED = 20261202
BREAK_EVEN_RUNS = 2000
HISTOGRAM_BINS = 20
MAX_CENTS = 100_000_000          # $1,000,000: no single field goes above this
MAX_PACKS = 5000                 # packs in one rip (a 12-box case is 288)
MAX_SHOW_PACKS = 2 * MAX_PACKS   # packs opened in one simulated show, stock and extra packs together
                                 # (twice the stock limit, so a full stock can still finish its last run)
MAX_RUNS = 100_000
MIN_CHANCE = 1e-6                # smallest hit chance per pack the maths works with (0.0001%)
BREAK_EVEN_SCAN_MAX = 2000       # cents below the bisection result that break-even checks at most
_DEFAULTS_PATH = Path(__file__).with_name("defaults.json")

GAMBLING_POLICY_URL = ("https://help.whatnot.com/hc/en-us/articles/4410443596813-"
                       "Gambling-and-Purchase-Based-Prize-Policy")
BREAKS_POLICY_URL = "https://help.whatnot.com/hc/en-us/articles/34107485220237-Card-Breaks-Policy"


# --------------------------------------------------------------------------- validation

class ValidationError(ValueError):
    """A bad input, said in plain words. `field` is the key it belongs to (may be None)."""

    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


def _is_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _whole(v, label, key=None):
    """Return v as an int, or complain. 24.0 counts as 24; 24.5, True, '24' do not."""
    if isinstance(v, bool) or not isinstance(v, (int, float)):
        raise ValidationError(f"{label} must be a whole number.", key)
    if isinstance(v, float):
        if not math.isfinite(v) or v != int(v):
            raise ValidationError(f"{label} must be a whole number.", key)
        v = int(v)
    return v


def _cents(v, label, key=None, minimum=0, maximum=MAX_CENTS):
    v = _whole(v, label, key)
    if v < 0:
        raise ValidationError(f"{label} can't be negative.", key)
    if v < minimum:
        raise ValidationError(f"{label} must be at least {fmt_money(minimum)}.", key)
    if v > maximum:
        raise ValidationError(f"{label} can't be more than {fmt_money(maximum)}.", key)
    return v


def _count(v, label, key=None, minimum=1, maximum=MAX_PACKS):
    v = _whole(v, label, key)
    if v < minimum:
        if minimum == 0:
            raise ValidationError(f"{label} can't be negative.", key)
        raise ValidationError(f"{label} must be a whole number, {minimum} or more.", key)
    if v > maximum:
        raise ValidationError(f"{label} can't be more than {maximum:,}.", key)
    return v


def _bps(v, label, key=None):
    v = _whole(v, label, key)
    if v < 0 or v > 10000:
        raise ValidationError(f"{label} must be between 0% and 100%.", key)
    return v


def _prob(v, label, key=None, open_interval=False):
    if not _is_number(v):
        raise ValidationError(f"{label} must be a number.", key)
    v = float(v)
    if open_interval:
        if not 0.0 < v < 1.0:
            raise ValidationError(f"{label} must be more than 0% and less than 100%.", key)
    elif not 0.0 <= v <= 1.0:
        raise ValidationError(f"{label} must be between 0% and 100%.", key)
    return v


def _decimal(v, label, key=None, minimum=1.0, maximum=1000.0):
    if not _is_number(v):
        raise ValidationError(f"{label} must be a number.", key)
    v = float(v)
    if v < minimum:
        raise ValidationError(f"{label} must be {minimum:g} or more.", key)
    if v > maximum:
        raise ValidationError(f"{label} can't be more than {maximum:g}.", key)
    return v


def fmt_money(cents):
    """1234 -> '$12.34', -5 -> '-$0.05'. For messages and summaries only."""
    cents = int(round(cents))
    sign = "-" if cents < 0 else ""
    cents = abs(cents)
    return f"{sign}${cents // 100:,}.{cents % 100:02d}"


def _fmt_pct(p):
    """0.183 -> '18%'; small non-zero chances show one decimal or 'under 0.1%'."""
    if p <= 0:
        return "0%"
    if p >= 1:
        return "100%"
    x = p * 100
    if x < 0.1:
        return "under 0.1%"
    if x < 10:
        return f"{x:.1f}%"
    if x > 99.9:
        return "over 99.9%"
    return f"{x:.1f}%" if x > 99 else f"{x:.0f}%"


# --------------------------------------------------------------------------- rounding + fees

def pct(amount_cents, bps):
    """amount x rate, rounded half up to the cent. For non-negative amounts."""
    return (amount_cents * bps + 5000) // 10000


def load_defaults():
    """The contents of defaults.json (fee defaults with sources, price guess, hit tiers)."""
    with open(_DEFAULTS_PATH, "r", encoding="utf-8") as f:
        return json.load(f)


_FEE_LABELS = {
    "commission_bps": "Commission",
    "commission_cap_cents": "The commission cap",
    "processing_bps": "Payment processing",
    "processing_fixed_cents": "The processing fixed fee",
    "fee_tax_bps": "Sales tax on the processing fee",
    "buyer_tax_bps": "Buyer's sales tax",
    "buyer_shipping_cents": "Shipping the buyer pays",
    "seller_shipping_cents": "Shipping you pay",
    "supplies_cents": "Supplies per shipment",
    "giveaway_label_cents": "The giveaway label",
    "cancel_fee_bps": "The cancellation fee percent",
    "cancel_fee_min_cents": "The cancellation fee minimum",
}


@dataclass
class FeeSettings:
    commission_bps: int = 800
    commission_cap_cents: int = 150000
    processing_bps: int = 290
    processing_fixed_cents: int = 30
    fixed_fee_mode: str = "per_order"
    fee_tax_bps: int = 660
    buyer_tax_bps: int = 825
    buyer_shipping_cents: int = 447
    seller_shipping_cents: int = 0
    supplies_cents: int = 0
    giveaway_label_cents: int = 447
    checked_on: str = "2026-12-02"
    fee_check_days: int = 30
    # Not in CONTRACT.md's list (added, see specs/REPORT-calc.md): a seller-caused cancellation.
    cancel_fee_bps: int = 300
    cancel_fee_min_cents: int = 300

    def __post_init__(self):
        for key, label in _FEE_LABELS.items():
            v = getattr(self, key)
            setattr(self, key, _bps(v, label, key) if key.endswith("_bps") else _cents(v, label, key))
        if self.fixed_fee_mode not in ("per_order", "per_buyer"):
            raise ValidationError("Fixed fee must be charged 'per_order' or 'per_buyer'.", "fixed_fee_mode")
        if not isinstance(self.checked_on, str):
            raise ValidationError("Fees last checked must be a date like 2026-12-02.", "checked_on")
        self.fee_check_days = _count(self.fee_check_days, "The fee reminder (days)", "fee_check_days",
                                     minimum=1, maximum=3650)

    @classmethod
    def from_dict(cls, d):
        """Build from a dict; missing keys take the defaults, unknown keys are ignored."""
        if d is None:
            return cls()
        if isinstance(d, cls):
            return d
        if not isinstance(d, dict):
            raise ValidationError("Fee settings must be a set of named values.", "fees")
        names = {f.name for f in fields(cls)}
        return cls(**{k: v for k, v in d.items() if k in names})

    def to_dict(self):
        return asdict(self)


def default_fees():
    """FeeSettings from defaults.json (falls back to the built-in values if the file is missing)."""
    try:
        raw = load_defaults().get("fees", {})
        return FeeSettings.from_dict({k: v.get("value") for k, v in raw.items() if isinstance(v, dict)})
    except (OSError, ValueError):
        return FeeSettings()


def _fees(fees):
    return fees if isinstance(fees, FeeSettings) else FeeSettings.from_dict(fees)


def _order_parts(item, f, first):
    """(commission, processing, fee_tax, buyer_paid) for one order. No validation: hot path."""
    cap = f.commission_cap_cents
    commission = pct(min(item, cap) if cap else item, f.commission_bps)
    buyer_paid = item + pct(item, f.buyer_tax_bps)
    if first:
        buyer_paid += f.buyer_shipping_cents + pct(f.buyer_shipping_cents, f.buyer_tax_bps)
    processing = pct(buyer_paid, f.processing_bps)
    if first or f.fixed_fee_mode == "per_order":
        processing += f.processing_fixed_cents
    return commission, processing, pct(processing, f.fee_tax_bps), buyer_paid


def order_fees(item_cents, fees, first_in_shipment=True):
    """Whatnot's fees on ONE order (one pack won, one run, one slot).

    first_in_shipment: the buyer's first purchase of the show, which carries the shipping charge.
    seller_keeps does not take off the seller's own shipping or supplies: formats count those per shipment.
    """
    f = _fees(fees)
    item = _cents(item_cents, "Sale price", "item_cents", minimum=1)
    commission, processing, fee_tax, buyer_paid = _order_parts(item, f, bool(first_in_shipment))
    total = commission + processing + fee_tax
    return {
        "commission_cents": commission,
        "processing_cents": processing,
        "fee_tax_cents": fee_tax,
        "total_fees_cents": total,
        "buyer_paid_cents": buyer_paid,
        "seller_keeps_cents": item - total,
    }


def shipment_fees(item_cents_list, fees):
    """One buyer, several orders in one show. The first item carries the shipping charge."""
    f = _fees(fees)
    if not isinstance(item_cents_list, (list, tuple)) or not item_cents_list:
        raise ValidationError("A shipment needs at least one sale price.", "item_cents_list")
    rows = [order_fees(item, f, i == 0) for i, item in enumerate(item_cents_list)]
    out = {k: sum(r[k] for r in rows) for k in rows[0]}
    out["items_cents"] = sum(item_cents_list)
    out["orders"] = len(rows)
    out["seller_shipping_cents"] = f.seller_shipping_cents
    out["supplies_cents"] = f.supplies_cents
    out["seller_keeps_after_shipment_costs_cents"] = (
        out["seller_keeps_cents"] - f.seller_shipping_cents - f.supplies_cents)
    out["rows"] = rows
    return out


# --------------------------------------------------------------------------- inventory

def batch_cost(price_paid_cents, tax_paid_cents, shipping_in_cents, quantity, packs_per_unit):
    """What a batch cost in total and per pack (per pack rounded half up, for display)."""
    price = _cents(price_paid_cents, "Price paid", "price_paid_cents")
    tax = _cents(tax_paid_cents, "Sales tax paid", "tax_paid_cents")
    ship = _cents(shipping_in_cents, "Shipping paid", "shipping_in_cents")
    qty = _count(quantity, "Quantity", "quantity", maximum=100_000)
    ppu = _count(packs_per_unit, "Packs per box", "packs_per_unit", maximum=100_000)
    total = price + tax + ship
    packs = qty * ppu
    return {
        "total_cost_cents": total,
        "packs": packs,
        "cost_per_pack_cents": (2 * total + packs) // (2 * packs),
    }


def _batch_ctx(batch, mix=True):
    """Pull what the formats need out of a batch dict: exact cost per pack, packs available, names.
    batch["mix_batches"] = {id: batch dict} are the owner's other batches a mixed lot may use."""
    if not isinstance(batch, dict):
        raise ValidationError("Pick a batch first.", "batch_id")
    if batch.get("price_paid_cents") is not None and batch.get("quantity") is not None:
        bc = batch_cost(batch.get("price_paid_cents"), batch.get("tax_paid_cents") or 0,
                        batch.get("shipping_in_cents") or 0, batch.get("quantity"),
                        batch.get("packs_per_unit"))
        total, packs = bc["total_cost_cents"], bc["packs"]
        cpp = total / packs
    elif batch.get("total_cost_cents") is not None and batch.get("packs"):
        total = _cents(batch["total_cost_cents"], "Batch cost", "total_cost_cents")
        packs = _count(batch["packs"], "Packs in the batch", "packs", maximum=10_000_000)
        cpp = total / packs
    elif batch.get("cost_per_pack_cents") is not None:
        cpp = float(_cents(batch["cost_per_pack_cents"], "Cost per pack", "cost_per_pack_cents"))
        packs = _count(batch.get("packs") or batch.get("packs_left") or 1, "Packs in the batch", "packs",
                       maximum=10_000_000)
    else:
        raise ValidationError("This batch has no price paid yet.", "batch_id")
    left = batch.get("packs_left")
    available = packs if left is None else _count(left, "Packs left", "packs_left", minimum=0,
                                                  maximum=10_000_000)
    ppu = batch.get("packs_per_unit")
    return {
        "cpp": cpp,
        "cpp_cents": int(cpp + 0.5),
        "available": available,
        "packs_per_unit": ppu if isinstance(ppu, int) and not isinstance(ppu, bool) and ppu >= 1 else None,
        "name": str(batch.get("name") or batch.get("set_code") or "this batch"),
        "kind": batch.get("kind") if batch.get("kind") in ("pack", "box", "case") else None,
        "id": batch.get("id"),
        "mix": ({_whole(k, "Batch", "mix"): _batch_ctx(b, mix=False)
                 for k, b in (batch.get("mix_batches") or {}).items() if isinstance(b, dict)} if mix else {}),
    }


# --------------------------------------------------------------------------- hit model

def _geometric_hits(rng, p, n):
    """Packs 0..n-1 that get a hit when each gets one with chance p on its own.

    Jumps straight to the next hit (geometric gaps: floor(log U / log(1 - p)) packs without one).
    Kept in floats until the comparison with n, so a tiny p gives a huge gap, never int(infinity).
    """
    step = math.log1p(-p) if p < 1.0 else -math.inf
    if step == 0.0:                       # p too small to ever show up in n packs
        return
    i = math.log(1.0 - rng.random()) / step
    while i < n:
        i = int(i)
        yield i
        i += 1 + math.log(1.0 - rng.random()) / step


@dataclass
class HitModel:
    """Where the hits sit in a box.

    fixed:   [(rarity, count)] placed in that many random packs of every box (no pack twice per rarity;
             when `exclusive`, no pack twice across rarities either: one foil slot per pack).
    every:   hits that every pack holds (a count at or above the box size); makes the chance 100%.
    chances: [(rarity, p)] an independent chance in every pack (Konami's own slot odds, as in Rarity
             Collection, where several upgrade slots mean two hits in one pack can happen; or a typed rate).
    slot_chances: [(rarity, p)] the fraction left over from a per-box count (Starlight 0.31 a box), which
             comes out of the same one foil slot as the fixed hits (core sets, Maze, 60-card sets). Such a
             hit only goes into a pack that holds no fixed hit, and only one per pack, with the chance per
             free pack scaled up to p * n / (n - k) (k fixed hits in n packs) so the average stays p a
             pack. When that can't fit (no free pack, the scaled chances add up past 100%, `every` hits,
             or fixed hits sharing packs) they fall back to independent chances.
    """
    packs_per_box: int | None = None
    fixed: list = field(default_factory=list)
    chances: list = field(default_factory=list)
    slot_chances: list = field(default_factory=list)
    every: int = 0
    exclusive: bool = True
    manual: bool = False
    used: list = field(default_factory=list)
    unconfirmed: list = field(default_factory=list)
    no_data: list = field(default_factory=list)
    warning: str | None = None

    @property
    def usable(self):
        return self.warning is None

    @property
    def box_size(self):
        return self.packs_per_box or 24

    def _free_slot_chance(self):
        """Chance that a pack with no fixed hit gets a foil-slot hit, or None when the one-slot rule
        can't hold (see the class note) and slot_chances act as independent chances instead."""
        if not self.slot_chances or not self.exclusive or self.every:
            return None
        n = self.box_size
        k = sum(c for _, c in self.fixed)
        if k >= n:
            return None
        q = sum(p for _, p in self.slot_chances) * n / (n - k)
        return q if q <= 1.0 else None

    def _no_chance_hit(self):
        """Chance that a pack with no fixed hit holds no chance-based hit either."""
        q = 1.0
        for _, p in self.chances:
            q *= 1.0 - p
        slot = self._free_slot_chance()
        if slot is not None:
            q *= 1.0 - slot
        else:
            for _, p in self.slot_chances:
                q *= 1.0 - p
        return q

    def hits_per_pack(self):
        """Average number of hits in one pack (a pack with two counts twice)."""
        n = self.box_size
        return (self.every + sum(c for _, c in self.fixed) / n + sum(p for _, p in self.chances)
                + sum(p for _, p in self.slot_chances))

    def _no_fixed_hit_in_first(self, t):
        """Chance that none of the first t packs of a fresh box holds a fixed hit."""
        if self.every:
            return 1.0 if t == 0 else 0.0
        n = self.box_size
        if t > n:
            return 0.0 if self.fixed else 1.0
        counts = [sum(c for _, c in self.fixed)] if self.exclusive else [c for _, c in self.fixed]
        out = 1.0
        for c in counts:
            if c:
                out *= math.comb(n - t, c) / math.comb(n, c)
        return out

    def per_pack_chance(self):
        """Average chance that a pack holds at least one hit."""
        return min(1.0, max(0.0, 1.0 - self._no_fixed_hit_in_first(1) * self._no_chance_hit()))

    def expected_packs_to_hit(self):
        """Average packs opened until the first hit, starting on a fresh box. None when there is no hit.

        Chances only: 1/p. k hits fixed in a box of n: (n+1)/(k+1). Mixed: the exact sum of
        P(no hit in the first t packs).
        """
        if self.every:
            return 1.0
        miss = self._no_chance_hit()
        if not self.fixed:
            return None if miss >= 1.0 else 1.0 / (1.0 - miss)
        return sum(miss ** t * self._no_fixed_hit_in_first(t) for t in range(self.box_size + 1))

    def new_box(self, rng):
        """One box: a list with the number of hits in each pack."""
        return self.box_maker()(rng)

    def box_maker(self):
        """A fast new_box for a simulation: what doesn't change from box to box is worked out once."""
        n, every, packs = self.box_size, self.every, range(self.box_size)
        k = sum(c for _, c in self.fixed)
        placed = ([k] if k else []) if self.exclusive else [c for _, c in self.fixed]
        slot = self._free_slot_chance()
        free_n = n - k
        independent = [p for _, p in self.chances]
        if slot is None:
            independent += [p for _, p in self.slot_chances]

        def new_box(rng):
            box = [every] * n
            for c in placed:
                for i in rng.sample(packs, c):
                    box[i] += 1
            if slot is not None:
                # one foil slot: a chance hit only lands in a pack the fixed hits left empty
                picks = list(_geometric_hits(rng, slot, free_n))
                if picks:                     # most boxes get none: only then list the empty packs
                    free = [i for i in packs if not box[i]]
                    for j in picks:
                        box[free[j]] += 1
            for p in independent:
                for i in _geometric_hits(rng, p, n):
                    box[i] += 1
            return box
        return new_box

    def to_dict(self):
        ppc = self.per_pack_chance() if self.usable else None
        exp = self.expected_packs_to_hit() if self.usable else None
        return {
            "packs_per_box": self.packs_per_box,
            "fixed": [{"rarity": r, "per_box": c} for r, c in self.fixed],
            "chances": [{"rarity": r, "per_pack": round(p, 6)} for r, p in self.chances],
            "foil_slot_chances": [{"rarity": r, "per_pack": round(p, 6)} for r, p in self.slot_chances],
            "one_foil_slot": self._free_slot_chance() is not None,
            "manual": self.manual,
            "rarities_used": list(self.used),
            "unconfirmed": list(self.unconfirmed),
            "no_data": list(self.no_data),
            "per_pack_chance": None if ppc is None else round(ppc, 6),
            "expected_packs_to_hit": None if exp is None else round(exp, 4),
            "warning": self.warning,
        }


def _norm(name):
    return " ".join(str(name).replace("’", "'").replace("‘", "'").lower().split())


def hit_model(entry_rarities, chosen_rarities, packs_per_box, manual_per_pack=None):
    """Build the hit model for the chosen rarities of one product.

    A row's per-box count is used when it has one (whole part placed in random packs of every box, the
    fraction left over becomes a chance per pack). Exception: a row marked confirmed with a per-pack
    chance between 0 and 1 is Konami's own slot odds, so it stays an independent chance per pack.
    A manual chance (0 < p < 1) replaces the data.
    """
    n = None
    if packs_per_box is not None:
        n = _count(packs_per_box, "Packs per box", "packs_per_box", maximum=100_000)
    if manual_per_pack is not None:
        p = _prob(manual_per_pack, "Your chance of a hit per pack", "manual_per_pack", open_interval=True)
        if p < MIN_CHANCE:
            raise ValidationError("That chance is too small to work with: type at least 0.0001%.",
                                  "manual_per_pack")
        model = HitModel(packs_per_box=n, chances=[("Your own rate", p)], manual=True, used=["Your own rate"])
        _guard_chance(model)              # the same 0%-or-100% check as the data below
        if not model.usable:
            raise ValidationError("Your own chance of a hit per pack must be more than 0% and less than "
                                  "100%.", "manual_per_pack")
        return model

    model = HitModel(packs_per_box=n)
    rows = {}
    for row in entry_rarities or []:
        if isinstance(row, dict) and row.get("rarity") is not None:
            rows.setdefault(_norm(row["rarity"]), []).append(row)
    seen = set()
    for name in chosen_rarities or []:
        key = _norm(name)
        if key in seen or key not in rows:
            continue
        seen.add(key)
        chosen = None
        for row in rows[key]:                       # a name listed twice: the first row with a number
            pb, pp = row.get("per_box"), row.get("per_pack")
            pb = float(pb) if _is_number(pb) and pb >= 0 else None
            pp = float(pp) if _is_number(pp) and 0 <= pp <= 1 else None
            if pb is not None and n is None:
                pb = None
            if pb is not None or pp is not None:
                chosen = (row, pb, pp)
                break
        label = str(rows[key][0]["rarity"])
        if chosen is None:
            model.no_data.append(label)
            continue
        row, pb, pp = chosen
        official_odds = bool(row.get("confirmed")) and pp is not None and 0.0 < pp < 1.0
        if pb is not None and not official_odds:
            whole = int(pb)
            frac = pb - whole
            if whole >= n:
                model.every += whole // n
                whole = whole % n
            if whole:
                model.fixed.append((label, whole))
            if frac / n >= MIN_CHANCE:      # smaller chances are too small to work with: left out
                model.slot_chances.append((label, min(frac / n, 1.0)))
        elif pp >= 1.0:
            model.every += 1
        elif pp >= MIN_CHANCE:              # smaller chances are too small to work with: left out
            model.chances.append((label, pp))
        model.used.append(label)
        if not row.get("confirmed"):
            model.unconfirmed.append(label)

    if n is not None and sum(c for _, c in model.fixed) > n:
        model.exclusive = False          # more fixed hits than packs: they have to share packs
    if not model.used:
        if model.no_data:
            model.warning = ("No pull rate is known for " + ", ".join(model.no_data)
                             + " in this set. Type your own chance of a hit per pack.")
        else:
            model.warning = ("This set has no pull-rate data for the rarities you picked. "
                             "Type your own chance of a hit per pack.")
    else:
        _guard_chance(model)
    return model


def _guard_chance(model):
    """Set model.warning when the chance a pack holds a hit is 0% (or too small to work with) or 100%."""
    p = model.per_pack_chance()
    if p < MIN_CHANCE:
        model.warning = ("The pull rates for the rarities you picked come to 0% (or less than 0.0001% a "
                         "pack). Type your own chance of a hit per pack.")
    elif p >= 1.0:
        model.warning = ("Every pack of this product holds one of the rarities you picked, so there is "
                         "nothing to chase. Pick rarer ones, or type your own chance of a hit per pack.")


def simulate_packs_to_hit(model, sims=10000, seed=DEFAULT_SEED, target_hits=1):
    """Packs opened until `target_hits` hits, each time from a fresh box. A list of `sims` counts."""
    if not model.usable:
        raise ValidationError(model.warning, "manual_per_pack")
    rng = random.Random(seed)
    new_box = model.box_maker()
    out = []
    for _ in range(sims):
        got = opened = 0
        while got < target_hits:
            for h in new_box(rng):
                opened += 1
                got += h
                if got >= target_hits:
                    break
        out.append(opened)
    return out


# --------------------------------------------------------------------------- format specs

def _p(key, label, help_, type_, default=None, minimum=None, maximum=None, choices=None):
    return {"key": key, "label": label, "help": help_, "type": type_, "default": default,
            "min": minimum, "max": maximum, "choices": choices}


def _price_params(prefix, what):
    return [
        _p(f"{prefix}_low_cents", f"Low price per {what}", f"A slow moment: the least a {what} goes for. "
           "Leave empty for the starting guess; the note under the result says which price it used.", "cents", None, 1, MAX_CENTS),
        _p(f"{prefix}_typical_cents", f"Typical price per {what}", f"What a {what} usually goes for. "
           "Leave empty for the starting guess: your own sale prices once History has 5, otherwise 130% "
           "of the market price per pack (or of your cost when no price is saved).", "cents", None, 1, MAX_CENTS),
        _p(f"{prefix}_high_cents", f"High price per {what}", f"A good moment: the most a {what} goes for. "
           "Leave empty for the starting guess; the note under the result says which price it used.", "cents", None, 1, MAX_CENTS),
    ]


def _extras():
    return [
        _p("giveaways", "Giveaways", "How many giveaways you run during this rip.", "int", 0, 0, 1000),
        _p("giveaway_prize_cents", "Prize cost per giveaway", "What each prize cost you. Leave empty to "
           "use your cost of one pack.", "cents", None, 0, MAX_CENTS),
        _p("giveaway_bundled_bps", "Winners who also bought", "Share of giveaway winners who also bought "
           "something, so the prize rides in their package and needs no label of its own. 50% is a guess.",
           "bps", 5000, 0, 10000),
        _p("refund_bps", "Orders refunded", "Share of orders you end up refunding. You lose the product "
           "and the processing fee, and give back the buyer's shipping.", "bps", 0, 0, 10000),
        _p("promo_cents", "Promotion spend", "What you pay Whatnot to promote or boost this show.",
           "cents", 0, 0, MAX_CENTS),
    ]


def _hit_params():
    tiers = _hit_tiers()
    return [
        _p("hit_tier", "What counts as a hit", "; ".join(f"{t['name']}: {t['help']}" for t in tiers),
           "choice", "secret_up", choices=[t["id"] for t in tiers]),
        _p("hit_rarities", "Or pick the rarities yourself", "A list of this set's rarity names. When it "
           "isn't empty it replaces the choice above.", "rarities", []),
        _p("manual_per_pack", "Your own chance of a hit per pack", "Only needed when the set has no pull "
           "rates (or to overrule them). Example: 1 pack in 12 is 0.0833.", "prob", None, 0, 1),
        _p("target_hits", "Hits needed", "How many hits end the run.", "int", 1, 1, 100),
    ]


_FALLBACK_TIERS = [
    {"id": "ultra_up", "name": "Ultra and up", "help": "Ultra, Secret, Starlight and rarer.",
     "rarities": ["Ultra Rare", "Secret Rare", "Starlight Rare", "Collector's Rare",
                  "Quarter Century Secret Rare", "Prismatic Secret Rare"]},
    {"id": "secret_up", "name": "Secret and up", "help": "Secret, Starlight and rarer.",
     "rarities": ["Secret Rare", "Starlight Rare", "Collector's Rare", "Quarter Century Secret Rare",
                  "Prismatic Secret Rare"]},
    {"id": "chase", "name": "Chase only", "help": "Starlight, Collector's, Quarter Century Secret.",
     "rarities": ["Starlight Rare", "Collector's Rare", "Quarter Century Secret Rare"]},
]
_tiers_cache = None


def _hit_tiers():
    global _tiers_cache
    if _tiers_cache is None:
        try:
            tiers = load_defaults().get("hit_tiers")
            _tiers_cache = tiers if tiers else _FALLBACK_TIERS
        except (OSError, ValueError):
            _tiers_cache = _FALLBACK_TIERS
    return _tiers_cache


def _price_guess():
    try:
        g = load_defaults().get("price_guess", {})
        return (int(g["low_bps"]), int(g["typical_bps"]), int(g["high_bps"]), str(g["label"]))
    except (OSError, ValueError, KeyError, TypeError):
        return (10000, 13000, 15000, "Starting guess from sports and Pokemon break guides, not Yu-Gi-Oh "
                "data. Replace it with your own Whatnot history.")


_FORMATS = None
# Sealed boxes sell near their market price, not at the 130% a pack fetches live: 90 / 100 / 110% of the box market
# price is a starting guess (not confirmed; RESEARCH.md), replaced by the owner's own prices.
SEALED_GUESS_BPS = (9000, 10000, 11000)


def _formats():
    global _FORMATS
    if _FORMATS is not None:
        return _FORMATS
    per_buyer = lambda key, what: _p(  # noqa: E731
        key, f"{what} per buyer (average)", f"A buyer who takes several ships them together: the "
        "shipping charge and your supplies count once per buyer. 1.5 is fine.", "decimal", 1, 1, 1000)
    _FORMATS = [
        {"id": "single_packs", "name": "Single packs", "allowed": True,
         "summary": "Sell packs one at a time, by auction or at a fixed price. The cards are the buyer's, "
                    "so there is no pull risk for you.",
         "unit": "per pack",
         "params": [
             _p("packs", "Packs to use", "Packs from this batch for this rip. Leave empty for all of them.",
                "int", None, 1, MAX_PACKS),
             _p("mode", "How you sell", "auction: every pack goes to the highest bid. bin (buy it now): "
                "a fixed price, and some packs may not sell.", "choice", "auction", choices=["auction", "bin"]),
             *_price_params("price", "pack"),
             _p("auction_start_cents", "Auction start price", "Used for the 'nobody bids' floor: what the "
                "rip makes if every pack sells at the start price.", "cents", 100, 1, MAX_CENTS),
             _p("sell_through_bps", "Packs that sell (buy it now)", "Chance that a listed pack sells. "
                "Unsold packs stay yours and are not a cost of this rip. Ignored for auctions.",
                "bps", 10000, 0, 10000),
             per_buyer("packs_per_buyer", "Packs"),
             _p("kept_packs", "Packs you keep", "Packs you hold back for later. Not sold, not a cost of "
                "this rip.", "int", 0, 0, MAX_PACKS),
             *_extras()]},
        {"id": "rtyh_one_price", "name": "Rip til you hit, one price", "allowed": True,
         "summary": "The buyer pays one price. You open packs until the hit shows up. A long dry run is "
                    "your cost, not the buyer's.",
         "unit": "per run",
         "params": [
             _p("packs", "Packs to use", "Packs from this batch you are willing to open. Leave empty for "
                "all of them.", "int", None, 1, MAX_PACKS),
             *_price_params("run_price", "run"),
             *_hit_params(),
             _p("pack_min", "Pack minimum", "Every run opens at least this many packs, even after a hit. "
                "0 = no minimum.", "int", 0, 0, MAX_PACKS),
             _p("pack_max", "Pack maximum", "A run stops here even without a hit; the buyer keeps what was "
                "opened. 0 = no maximum.", "int", 0, 0, MAX_PACKS),
             _p("runs", "Runs to sell", "0 = keep selling runs until the product runs out.", "int", 0, 0,
                MAX_PACKS),
             _p("out_of_stock", "If the product runs out mid-run", "Refund the buyer: they get their money "
                "back (you lose the packs opened and the processing fee). Open more product: you open extra "
                "packs to finish the run.", "choice", "refund", choices=["refund", "open_more"]),
             _p("extra_pack_cents", "Cost of an extra pack", "What a pack costs you when you have to open "
                "more to finish a run. Leave empty to use your cost per pack.", "cents", None, 0, MAX_CENTS),
             per_buyer("runs_per_buyer", "Runs"),
             _p("seller_keeps_value_cents", "Value you keep per pack", "If the buyer only takes the hits, "
                "what the leftover cards of one pack are worth to you. 0 if the buyer takes everything.",
                "cents", 0, 0, MAX_CENTS),
             *_extras()]},
        {"id": "rtyh_per_pack", "name": "Rip til you hit, per pack", "allowed": True,
         "summary": "The buyer pays for each pack and keeps buying until a hit. The dry-run risk is the "
                    "buyer's; you are selling packs.",
         "unit": "per pack",
         "params": [
             _p("packs", "Packs to use", "Packs from this batch for this rip. Leave empty for all of them.",
                "int", None, 1, MAX_PACKS),
             *_price_params("price", "pack"),
             *_hit_params(),
             _p("pack_max", "Packs before a buyer gives up", "A buyer stops chasing after this many packs "
                "without a hit. 0 = they never give up.", "int", 0, 0, MAX_PACKS),
             per_buyer("chases_per_buyer", "Chases"),
             *_extras()]},
        {"id": "pack_break", "name": "Pack break (slots)", "allowed": True,
         "summary": "A box sold as numbered slots; each slot is one pack. Allowed under Whatnot's Card "
                    "Breaks Policy (rules in the Show Notes, product on camera, opened in the same show).",
         "unit": "per slot",
         "params": [
             _p("slots", "Slots", "One slot = one pack. Leave empty for one box.", "int", None, 1, MAX_PACKS),
             _p("mode", "How slots are given out", "random: Whatnot's Breaks tool assigns the packs. "
                "pick: buyers pick their number. The money maths is the same.", "choice", "random",
                choices=["random", "pick"]),
             *_price_params("slot_price", "slot"),
             _p("sell_through_bps", "Slots that sell", "Chance that each slot sells.", "bps", 10000, 0, 10000),
             _p("unsold", "If slots don't sell", "keep: you run the break and keep the unsold packs sealed "
                "(not a cost of this rip). cancel: you cancel the whole break unless every slot sells, and "
                "pay Whatnot's cancellation fee on each sold slot.", "choice", "keep",
                choices=["keep", "cancel"]),
             per_buyer("slots_per_buyer", "Slots"),
             *_extras()]},
        {"id": "type_break", "name": "Attribute / type / archetype break", "allowed": True,
         "summary": "Spots are DARK, Dragon, an archetype and so on; every matching card goes to that "
                    "spot. You open all the product whether or not every spot sells.",
         "unit": "per spot",
         "params": [
             _p("packs", "Packs opened", "Packs from this batch opened for the break. Leave empty for one "
                "box.", "int", None, 1, MAX_PACKS),
             _p("spots", "Spots", "How many spots you sell.", "int", 10, 1, 1000),
             *_price_params("spot_price", "spot"),
             _p("sell_through_bps", "Spots that sell", "Chance that each spot sells.", "bps", 10000, 0, 10000),
             _p("unsold_value_cents", "Value of an unsold spot's cards", "You keep the cards of a spot "
                "nobody bought. What they are worth to you, per spot.", "cents", 0, 0, MAX_CENTS),
             per_buyer("spots_per_buyer", "Spots"),
             *_extras()]},
        {"id": "rip_singles", "name": "Rip and sell singles", "allowed": True,
         "summary": "You open the packs yourself and sell the good cards one by one at a share of their market "
                    "price; cheap cards go to bulk. Uses the set's hits per case.",
         "unit": "per card",
         "params": [
             _p("packs", "Packs to open", "Packs from this batch you open. Leave empty for all of them (a "
                "12-box case of 24-pack boxes is 288 packs).", "int", None, 1, MAX_PACKS),
             _p("sell_low_bps", "Low sale price (share of market)", "A slow sale: what a single goes for compared "
                "with its TCGplayer market price. 70 / 85 / 100% is a starting guess, not Yu-Gi-Oh data: change "
                "it to what your singles really sell for.", "bps", 7000, 0, 10000),
             _p("sell_typical_bps", "Typical sale price (share of market)", "What a single usually goes for "
                "compared with its market price.", "bps", 8500, 0, 10000),
             _p("sell_high_bps", "High sale price (share of market)", "A good sale: the most a single goes for "
                "compared with its market price.", "bps", 10000, 0, 10000),
             _p("min_single_cents", "Cheapest card you sell on its own", "A card whose typical sale price is "
                "below this goes to bulk instead of being listed.", "cents", 100, 0, MAX_CENTS),
             _p("bulk_cents", "What a bulk card is worth to you", "Per card. Counted as value you keep, not as a "
                "Whatnot sale. 0 if you don't sell bulk.", "cents", 0, 0, 10000),
             _p("sell_through_bps", "Singles that sell", "Share of the listed singles that sell. An unsold card "
                "stays yours, counted at the low share of its market price.", "bps", 10000, 0, 10000),
             per_buyer("cards_per_buyer", "Cards"),
             *_extras()]},
        {"id": "sell_sealed", "name": "Sell sealed", "allowed": True,
         "summary": "Sell the boxes unopened, by auction or at a fixed price. No ripping, so no pull luck either way; "
                    "often the smallest loss when every rip format loses.",
         "unit": "per box",
         "price_guess_bps": list(SEALED_GUESS_BPS),
         "params": [
             _p("boxes", "Boxes to sell", "Whole boxes from this batch (a case is sold as its boxes). Leave empty for "
                "every whole box left.",
                "int", None, 1, MAX_PACKS),
             _p("box_price_low_cents", "Low price per box", "A slow moment: the least a box goes for. Leave empty "
                "for the starting guess (90% of the market price of a box, or of your cost when no price is saved).",
                "cents", None, 1, MAX_CENTS),
             _p("box_price_typical_cents", "Typical price per box", "What a sealed box usually goes for. Leave empty "
                "for the starting guess: the market price of a box (or your cost when no price is saved).",
                "cents", None, 1, MAX_CENTS),
             _p("box_price_high_cents", "High price per box", "A good moment: the most a box goes for. Leave empty "
                "for the starting guess (110% of the market price of a box).", "cents", None, 1, MAX_CENTS),
             _p("sell_through_bps", "Boxes that sell", "Chance that each box sells. Unsold boxes stay yours and are "
                "not a cost.", "bps", 10000, 0, 10000),
             per_buyer("boxes_per_buyer", "Boxes"),
             *_extras()]},
        {"id": "bundles", "name": "Bundles / mixed lots", "allowed": True,
         "summary": "Several sealed packs sold as one listing, from this batch alone or mixed with packs of your other "
                    "batches (say what is in a lot in the listing). One order a lot, so Whatnot's fixed fee per order "
                    "is paid once for the whole lot.",
         "unit": "per lot",
         "params": [
             _p("packs_per_lot", "Packs of this batch per lot", "How many of this batch's packs go in one lot. "
                "0 is allowed when the lot is made only of other batches.", "int", 3, 0, MAX_PACKS),
             _p("mix", "Packs of your other batches per lot", "Mix in packs of other batches you own, for example "
                "2 of this set + 1 of another in every lot. Every lot holds the same packs, written in the listing "
                "(not a random mystery lot). Leave empty for lots of this batch only.", "mix", []),
             _p("lots", "Lots to sell", "Leave empty for as many lots as your packs allow.", "int", None, 1,
                MAX_PACKS),
             _p("mode", "How you sell", "auction: every lot goes to the highest bid. bin (buy it now): a fixed price, "
                "and some lots may not sell.", "choice", "auction", choices=["auction", "bin"]),
             *_price_params("lot_price", "lot"),
             _p("sell_through_bps", "Lots that sell (buy it now)", "Chance that a listed lot sells. Unsold lots stay "
                "yours sealed and are not a cost. Ignored for auctions.", "bps", 10000, 0, 10000),
             per_buyer("lots_per_buyer", "Lots"),
             *_extras()]},
        {"id": "giveaway_plan", "name": "Giveaways", "allowed": True,
         "summary": "What a number of giveaways costs you: prize, label and supplies. Whatnot charges no "
                    "fees on a giveaway, but you pay the label.",
         "unit": "per giveaway",
         "params": [
             _p("giveaways", "Giveaways", "How many giveaways you run.", "int", 1, 1, 1000),
             *_extras()[1:3],
             _p("promo_cents", "Promotion spend", "What you pay Whatnot to promote or boost this show.",
                "cents", 0, 0, MAX_CENTS)]},
        {"id": "pack_battle", "name": "Pack battles / product wars", "allowed": False,
         "summary": "Buyers compete with their pulls for a prize. Whatnot does not allow it, so there is "
                    "no calculator.",
         "rule": "Whatnot's Gambling and Purchase-Based Prize Policy bans: \"'Wars' or 'Product wars,' or "
                 "other games where cards or other items purchased are used to compete for a prize.\" "
                 "Source: " + GAMBLING_POLICY_URL,
         "rule_source": GAMBLING_POLICY_URL, "params": []},
        {"id": "hit_or_refund", "name": "Hit-or-refund / guaranteed-hit offers", "allowed": False,
         "summary": "A refund, bonus or prize tied to what gets pulled. Whatnot does not allow it, so "
                    "there is no calculator. The allowed way to promise a hit is rip til you hit.",
         "rule": "Whatnot's Card Breaks Policy: \"Breaks may not include paid bounties, guarantees, or "
                 "bonus items tied to specific outcomes or assignments.\" Its Gambling and Purchase-Based "
                 "Prize Policy also bans \"sales where an item purchased also carries a chance at winning "
                 "an additional item or prize.\" Source: " + BREAKS_POLICY_URL,
         "rule_source": BREAKS_POLICY_URL, "params": []},
    ]
    return _FORMATS


def format_specs():
    """Every format, with the form fields the page draws. A copy: callers may change it freely."""
    return json.loads(json.dumps(_formats()))


def _spec(format_id):
    for f in _formats():
        if f["id"] == format_id:
            return f
    raise ValidationError("That rip format doesn't exist.", "format")


# --------------------------------------------------------------------------- parameter cleaning

def _clean(spec, params):
    """Validate params against the spec. Missing or empty values take the default (may stay None)."""
    if params is None:
        params = {}
    if not isinstance(params, dict):
        raise ValidationError("The settings for this format are not readable.", "params")
    out = {}
    for p in spec["params"]:
        key, label, typ = p["key"], p["label"], p["type"]
        v = params.get(key)
        if v is None or v == "":
            v = p["default"]
            if v is None:
                out[key] = None
                continue
        if typ == "cents":
            v = _cents(v, label, key, minimum=p["min"] or 0, maximum=p["max"] or MAX_CENTS)
        elif typ == "int":
            v = _count(v, label, key, minimum=p["min"] or 0, maximum=p["max"] or MAX_PACKS)
        elif typ == "bps":
            v = _bps(v, label, key)
        elif typ == "choice":
            if v not in p["choices"]:
                raise ValidationError(f"{label}: pick one of {', '.join(p['choices'])}.", key)
        elif typ == "bool":
            if not isinstance(v, bool):
                raise ValidationError(f"{label} must be yes or no.", key)
        elif typ == "prob":
            v = _prob(v, label, key, open_interval=True)
        elif typ == "decimal":
            v = _decimal(v, label, key, minimum=p["min"] or 0.0, maximum=p["max"] or 1000.0)
        elif typ == "mix":
            v = _mix_list(v, label, key)
        elif typ == "rarities":
            if isinstance(v, str):
                v = [v]
            if not isinstance(v, (list, tuple)) or not all(isinstance(x, str) for x in v):
                raise ValidationError(f"{label} must be a list of rarity names.", key)
            v = [x for x in v if x.strip()]
        out[key] = v
    return out


MAX_MIX = 5                     # other batches in one lot


def _mix_list(v, label, key):
    """[{"batch_id": int, "packs": int}] with at most MAX_MIX batches, each once; packs 0 are dropped."""
    if not isinstance(v, (list, tuple)):
        raise ValidationError(f"{label}: send a list of batches and packs.", key)
    out, seen = [], set()
    for item in v:
        if not isinstance(item, dict):
            raise ValidationError(f"{label}: send a list of batches and packs.", key)
        bid = _whole(item.get("batch_id"), "Batch", key)
        packs = _count(item.get("packs"), f"{label}: packs", key, minimum=0, maximum=MAX_PACKS)
        if bid in seen:
            raise ValidationError(f"{label}: each batch once.", key)
        seen.add(bid)
        if packs:
            out.append({"batch_id": bid, "packs": packs})
    if len(out) > MAX_MIX:
        raise ValidationError(f"{label}: at most {MAX_MIX} other batches.", key)
    return out


def _fill_prices(out, prefix, base_cents, warnings, what, guess=None):
    """Fill empty low/typical/high from the starting guess and check low <= typical <= high."""
    lo_k, ty_k, hi_k = (f"{prefix}_low_cents", f"{prefix}_typical_cents", f"{prefix}_high_cents")
    lo_bps, ty_bps, hi_bps, label = guess or _price_guess()
    if out[ty_k] is None:
        out[ty_k] = min(MAX_CENTS, max(1, int(base_cents * ty_bps / 10000 + 0.5)))
        warnings.append(f"The typical price per {what} is a starting guess ({ty_bps / 100:g}% of your "
                        f"cost). {label}")
        if out[lo_k] is None:
            out[lo_k] = min(out[ty_k], max(1, int(base_cents * lo_bps / 10000 + 0.5)))
        if out[hi_k] is None:
            out[hi_k] = min(MAX_CENTS, max(out[ty_k], int(base_cents * hi_bps / 10000 + 0.5)))
    if out[lo_k] is None:
        out[lo_k] = out[ty_k]
    if out[hi_k] is None:
        out[hi_k] = out[ty_k]
    if out[lo_k] > out[ty_k]:
        raise ValidationError("The low price can't be more than the typical price.", lo_k)
    if out[ty_k] > out[hi_k]:
        raise ValidationError("The typical price can't be more than the high price.", ty_k)
    return out[lo_k], out[ty_k], out[hi_k]


def _fill_packs(out, key, ctx, default, label="Packs to use"):
    if ctx["available"] < 1:
        raise ValidationError("This batch has no packs left.", key)
    if out[key] is None:
        out[key] = max(1, min(default, ctx["available"], MAX_PACKS))
    if out[key] > ctx["available"]:
        raise ValidationError(f"{label}: this batch only has {ctx['available']:,} packs left.", key)
    return out[key]


def _model_for(out, pull_entry, ctx):
    entry = pull_entry if isinstance(pull_entry, dict) else {}
    n = entry.get("packs_per_box")
    if not (isinstance(n, int) and not isinstance(n, bool) and n >= 1):
        n = ctx["packs_per_unit"]
    chosen = out["hit_rarities"]
    if not chosen:
        chosen = next(t["rarities"] for t in _hit_tiers() if t["id"] == out["hit_tier"])
    model = hit_model(entry.get("rarities"), chosen, n, out["manual_per_pack"])
    if not model.usable:
        raise ValidationError(model.warning, "manual_per_pack")
    return model


# --------------------------------------------------------------------------- simulation engine

class _Table(dict):
    """A price -> cents lookup that fills itself in."""

    def __init__(self, fn):
        super().__init__()
        self._fn = fn

    def __missing__(self, key):
        v = self[key] = self._fn(key)
        return v


class _FeeTables:
    def __init__(self, f):
        self.f = f
        part = lambda i, first: (lambda p: _order_parts(p, f, first)[i])  # noqa: E731
        self.comm = _Table(part(0, False))
        self.proc = (_Table(part(1, False)), _Table(part(1, True)))
        self.tax = (_Table(part(2, False)), _Table(part(2, True)))
        # what a refunded order costs the seller: the processing fee + its tax, and the buyer's shipping
        self.refund = (_Table(lambda p: sum(_order_parts(p, f, False)[1:3])),
                       _Table(lambda p: sum(_order_parts(p, f, True)[1:3]) + f.buyer_shipping_cents))
        self.cancel = _Table(lambda p: max(f.cancel_fee_min_cents, pct(p, f.cancel_fee_bps)))
        self.keep = (_Table(lambda p: p - sum(_order_parts(p, f, False)[:3])),
                     _Table(lambda p: p - sum(_order_parts(p, f, True)[:3])))


def _drawer(low, typ, high):
    """A function u -> price in cents from the triangular distribution (low, typical, high)."""
    span = high - low
    if span <= 0:
        return None
    cut = (typ - low) / span
    a = span * (typ - low)
    b = span * (high - typ)
    sqrt = math.sqrt

    def draw(u):
        x = low + sqrt(u * a) if u < cut else high - sqrt((1.0 - u) * b)
        return max(1, int(x + 0.5))
    return draw


def _draw_prices(rng, n, low, draw):
    if n <= 0:
        return []
    if draw is None:
        return [low] * n
    rnd = rng.random
    return [draw(rnd()) for _ in range(n)]


def _price_pmf(low, typ, high):
    """Exact chances of each whole-cent price for the rounded triangular draw. None if too wide."""
    if high == low:
        return {low: 1.0}
    if high - low > 50000:
        return None
    span = high - low

    def cdf(x):
        if x <= low:
            return 0.0
        if x >= high:
            return 1.0
        if x <= typ:
            return (x - low) ** 2 / (span * (typ - low))
        return 1.0 - (high - x) ** 2 / (span * (high - typ))
    out = {}
    prev = 0.0
    for c in range(low, high + 1):
        cur = cdf(c + 0.5)
        if cur > prev:
            out[c] = cur - prev
        prev = cur
    return out


def _shipments(orders, per_buyer):
    """How many different buyers (packages) `orders` orders make at an average of per_buyer each."""
    if orders <= 0:
        return 0
    return max(1, min(orders, int(orders / per_buyer + 0.5)))


def _split_orders(rng, prices, per_buyer, refund_p):
    """Sort one show's orders into (first-of-a-buyer, later, refunded first, refunded later)."""
    return _refund_split(rng, prices, _shipments(len(prices), per_buyer), refund_p)


def _refund_split(rng, prices, s, refund_p):
    """The first s orders carry shipping; each order is refunded with chance refund_p."""
    firsts, laters = prices[:s], prices[s:]
    if refund_p <= 0.0 or not prices:
        return firsts, laters, [], [], s
    rnd = rng.random
    if refund_p >= 1.0:
        return [], [], firsts, laters, s
    f_ok, f_ref, l_ok, l_ref = [], [], [], []
    for p in firsts:
        (f_ref if rnd() < refund_p else f_ok).append(p)
    for p in laters:
        (l_ref if rnd() < refund_p else l_ok).append(p)
    return f_ok, l_ok, f_ref, l_ref, s


def _binomial(rng, n, p):
    if p >= 1.0:
        return n
    if p <= 0.0:
        return 0
    rnd = rng.random
    return sum(1 for _ in range(n) if rnd() < p)


def _binomial_pmf(n, p):
    if p >= 1.0:
        return {n: 1.0}
    if p <= 0.0:
        return {0: 1.0}
    lp, lq = math.log(p), math.log1p(-p)
    lg = math.lgamma
    return {k: math.exp(lg(n + 1) - lg(k + 1) - lg(n - k + 1) + k * lp + (n - k) * lq) for k in range(n + 1)}


class _Giveaways:
    """Cost of a show's giveaways: prize each, plus label + supplies for winners who bought nothing."""

    def __init__(self, out, ctx, f):
        if out.get("giveaway_prize_cents") is None:
            out["giveaway_prize_cents"] = ctx["cpp_cents"]
        self.n = out.get("giveaways", 0)
        self.prize = out["giveaway_prize_cents"]
        self.alone_p = 1.0 - out["giveaway_bundled_bps"] / 10000
        self.alone_cost = f.giveaway_label_cents + f.supplies_cents

    def draw(self, rng):
        if not self.n:
            return 0
        if self.alone_p >= 1.0:
            alone = self.n
        elif self.alone_p <= 0.0:
            alone = 0
        else:
            alone = _binomial(rng, self.n, self.alone_p)
        return self.n * self.prize + alone * self.alone_cost

    def expected(self):
        return self.n * (self.prize + self.alone_p * self.alone_cost)


def _percentile(sorted_vals, q):
    """Nearest-rank percentile of a sorted list (q in 0..1)."""
    if not sorted_vals:
        return 0
    i = max(0, min(len(sorted_vals) - 1, math.ceil(q * len(sorted_vals)) - 1))
    return sorted_vals[i]


def _histogram(profits, bins=HISTOGRAM_BINS):
    lo, hi = min(profits), max(profits)
    width = max(1, -(-(hi - lo + 1) // bins))
    counts = [0] * bins
    for v in profits:
        counts[min(bins - 1, (v - lo) // width)] += 1
    return [{"from_cents": lo + i * width, "to_cents": lo + (i + 1) * width, "count": counts[i]}
            for i in range(bins)]


def _r(x, digits=4):
    return round(float(x), digits) if math.isfinite(x) else 0.0


def _run_sim(sim, f, runs, seed, typical, be_runs=BREAK_EVEN_RUNS):
    """Run `sim(rng)` `runs` times and settle each show's money.

    sim returns (firsts, laters, refunded_firsts, refunded_laters, cancelled, product, shipping,
    supplies, giveaways, promo, kept_value, packs_used): lists of order prices, then costs in cents.
    Also gathers what the break-even search needs from the first `be_runs` shows.
    """
    t = _FeeTables(f)
    comm, proc0, proc1 = t.comm.__getitem__, t.proc[0].__getitem__, t.proc[1].__getitem__
    tax0, tax1 = t.tax[0].__getitem__, t.tax[1].__getitem__
    ref0, ref1, canc = t.refund[0].__getitem__, t.refund[1].__getitem__, t.cancel.__getitem__
    rng = random.Random(seed)
    profits = []
    tot = [0.0] * 12
    be_n = min(be_runs, runs)
    be = [Counter() for _ in range(5)]
    be_fixed = 0.0
    for i in range(runs):
        fi, la, rf, rl, ca, product, shipping, supplies, give, promo, kept, used = sim(rng)
        money = sum(fi) + sum(la)
        c = sum(map(comm, fi)) + sum(map(comm, la))
        pr = sum(map(proc1, fi)) + sum(map(proc0, la))
        tx = sum(map(tax1, fi)) + sum(map(tax0, la))
        refunds = sum(map(ref1, rf)) + sum(map(ref0, rl)) + sum(map(canc, ca))
        fixed = product + shipping + supplies + give + promo - kept
        profits.append(int(math.floor(money - c - pr - tx - refunds - fixed + 0.5)))
        for j, v in enumerate((money, c, pr, tx, refunds, product, shipping, supplies, give, promo, kept,
                               used)):
            tot[j] += v
        if i < be_n:
            for counter, prices in zip(be, (fi, la, rf, rl, ca)):
                if prices:
                    counter.update(prices)
            be_fixed += fixed
    mean = [v / runs for v in tot]
    names = ("money", "commission", "processing", "fee_tax", "refunds", "product", "shipping", "supplies",
             "giveaways", "promo", "kept", "packs_used")
    means = dict(zip(names, mean))

    def mean_profit_at(shift):
        """Average profit of the first be_n shows with every price moved by `shift` cents."""
        total = -be_fixed
        k0, k1 = t.keep
        for p, n in be[0].items():
            total += n * k1[max(1, p + shift)]
        for p, n in be[1].items():
            total += n * k0[max(1, p + shift)]
        for p, n in be[2].items():
            total -= n * t.refund[1][max(1, p + shift)]
        for p, n in be[3].items():
            total -= n * t.refund[0][max(1, p + shift)]
        for p, n in be[4].items():
            total -= n * t.cancel[max(1, p + shift)]
        return total / be_n

    has_sales = bool(be[0] or be[1])
    if not (has_sales and typical):
        return profits, means, None
    window = _break_even_window(f, *(sum(c.values()) for c in be))
    return profits, means, _break_even_price(mean_profit_at, typical, window)


def _break_even_window(f, firsts, laters, refunded_firsts, refunded_laters, cancelled):
    """How many cents below a losing price a lower break-even price could still hide.

    Profit does not always rise with the price: each fee is rounded on its own, so what an order keeps
    can drop by a cent or two when the price goes up a cent (keep(301) = 221, keep(302) = 220). Over d
    cents, though, the show's profit moves by at least d x (the slope of the unrounded fees) minus the
    rounding, which is at most 3 cents per order each way (commission, processing and its tax: 0.5 each,
    plus the buyer-tax and processing roundings carried into them; cancellation fee: 0.5). So once
    d x slope > 2 x rounding, a price d below a losing price loses too. The answer is that d; when the
    slope isn't positive (refunds or cancellation fees outweigh sales) it is BREAK_EVEN_SCAN_MAX.
    """
    proc_slope = f.processing_bps / 10000 * (1 + f.buyer_tax_bps / 10000) * (1 + f.fee_tax_bps / 10000)
    kept = firsts + laters
    refunded = refunded_firsts + refunded_laters
    slope = (kept * (1 - f.commission_bps / 10000 - proc_slope) - refunded * proc_slope
             - cancelled * f.cancel_fee_bps / 10000)
    rounding = 2 * (3 * kept + 3 * refunded + 0.5 * cancelled)
    if slope <= 0:
        return BREAK_EVEN_SCAN_MAX
    return min(BREAK_EVEN_SCAN_MAX, math.ceil(rounding / slope))


def _break_even_price(mean_profit_at, typical, window=1):
    """Lowest typical price (cents) at which the average simulated profit is not a loss. None if none.

    Bisection finds a price that breaks even with the one a cent below it losing. Profit can dip as the
    price rises (see _break_even_window), so the `window` cents below that are checked one by one too
    and the lowest that breaks even wins; below the window every price is a loss.
    """
    first = 1 - typical                   # typical price of 1 cent
    if mean_profit_at(first) >= 0:
        return 1
    hi = max(typical, 100)
    while mean_profit_at(hi) < 0:
        hi *= 2
        if typical + hi > MAX_CENTS:
            return None
    lo = first
    while hi - lo > 1:                    # profit(lo) < 0 <= profit(hi)
        mid = (lo + hi) // 2
        if mean_profit_at(mid) >= 0:
            hi = mid
        else:
            lo = mid
    best = hi
    for shift in range(hi - 2, max(first, hi - 1 - window) - 1, -1):    # hi - 1 = lo is a loss
        if mean_profit_at(shift) >= 0:
            best = shift
    return typical + best


# --------------------------------------------------------------------------- the formats

def _prep_single(out, ctx, f, pull_entry, warnings):
    packs = _fill_packs(out, "packs", ctx, ctx["available"])
    low, typ, high = _fill_prices(out, "price", ctx["cpp"], warnings, "pack")
    if out["kept_packs"] > packs:
        raise ValidationError("Packs you keep can't be more than the packs you use.", "kept_packs")
    listed = packs - out["kept_packs"]
    auction = out["mode"] == "auction"
    st = 1.0 if auction else out["sell_through_bps"] / 10000
    per_buyer, refund_p = out["packs_per_buyer"], out["refund_bps"] / 10000
    give = _Giveaways(out, ctx, f)
    draw = _drawer(low, typ, high)
    cpp, promo = ctx["cpp"], out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    acc = {"sold": 0, "shipments": 0}

    def sim(rng):
        n = _binomial(rng, listed, st)
        fi, la, rf, rl, s = _split_orders(rng, _draw_prices(rng, n, low, draw), per_buyer, refund_p)
        acc["sold"] += n
        acc["shipments"] += s
        return fi, la, rf, rl, (), n * cpp, s * ship_cost, s * sup_cost, give.draw(rng), promo, 0, n

    def stats(runs):
        st_ = {"packs_listed": listed, "packs_sold_mean": _r(acc["sold"] / runs, 2),
               "packs_unsold_mean": _r(listed - acc["sold"] / runs, 2), "packs_kept": out["kept_packs"],
               "shipments_mean": _r(acc["shipments"] / runs, 2)}
        if auction and listed:
            start = out["auction_start_cents"]
            s = _shipments(listed, per_buyer)
            t = _FeeTables(f)
            floor = (s * t.keep[1][start] + (listed - s) * t.keep[0][start] - listed * cpp
                     - s * (ship_cost + sup_cost) - give.expected() - promo)
            st_["auction_start_cents"] = start
            st_["auction_floor_profit_cents"] = int(math.floor(floor + 0.5))
        return st_

    def exact():
        return _exact_simple(f, (low, typ, high), listed, st, per_buyer, refund_p, cpp, 0.0, 0.0,
                             give.expected() + promo, cancel=False)

    if listed == 0:
        warnings.append("You are keeping every pack, so nothing is sold in this rip.")
    what = f"{packs:,} pack{'s' if packs != 1 else ''}"
    return {"sim": sim, "stats": stats, "exact": exact, "typical": typ, "what": what,
            "price_words": f"{fmt_money(typ)} a pack"}


def _exact_simple(f, prices, orders_max, sell_p, per_buyer, refund_p, unit_cost, fixed_cost, unsold_value,
                  other_costs, cancel):
    """Closed-form average for formats where each of up to `orders_max` units sells with chance sell_p.

    Average over the price distribution of what one order nets (kept, or refunded with chance refund_p),
    then over how many sell (binomial). Returns None when the price range is too wide to add up.
    """
    pmf = _price_pmf(*prices)
    if pmf is None:
        return None
    t = _FeeTables(f)
    a = [0.0, 0.0]            # average net of one order: later, first
    money1 = 0.0
    cancel_fee = 0.0
    for price, pr in pmf.items():
        for first in (0, 1):
            a[first] += pr * ((1 - refund_p) * t.keep[first][price] - refund_p * t.refund[first][price])
        money1 += pr * (1 - refund_p) * price
        cancel_fee += pr * t.cancel[price]
    ship = f.seller_shipping_cents + f.supplies_cents
    net = money = 0.0
    for n, pn in _binomial_pmf(orders_max, sell_p).items():
        if cancel and n < orders_max:
            net -= pn * n * cancel_fee
            continue
        s = _shipments(n, per_buyer)
        net += pn * (s * a[1] + (n - s) * a[0] - n * unit_cost - s * ship
                     + (orders_max - n) * unsold_value)
        money += pn * n * money1
    net -= fixed_cost + other_costs
    return {"net_profit_cents": int(math.floor(net + 0.5)), "money_in_cents": int(math.floor(money + 0.5)),
            "note": "Worked out exactly (no simulation): the average over every price and every number "
                    "of sales."}


def _prep_pack_break(out, ctx, f, pull_entry, warnings):
    box = ctx["packs_per_unit"] or 24
    slots = _fill_packs(out, "slots", ctx, box, "Slots")
    low, typ, high = _fill_prices(out, "slot_price", ctx["cpp"], warnings, "slot")
    st = out["sell_through_bps"] / 10000
    cancel = out["unsold"] == "cancel"
    per_buyer, refund_p = out["slots_per_buyer"], out["refund_bps"] / 10000
    give = _Giveaways(out, ctx, f)
    draw = _drawer(low, typ, high)
    cpp, promo = ctx["cpp"], out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    acc = {"sold": 0, "shipments": 0, "cancelled": 0}

    def sim(rng):
        n = _binomial(rng, slots, st)
        prices = _draw_prices(rng, n, low, draw)
        if cancel and n < slots:
            acc["cancelled"] += 1
            return (), (), (), (), prices, 0, 0, 0, give.draw(rng), promo, 0, 0
        fi, la, rf, rl, s = _split_orders(rng, prices, per_buyer, refund_p)
        acc["sold"] += n
        acc["shipments"] += s
        return fi, la, rf, rl, (), n * cpp, s * ship_cost, s * sup_cost, give.draw(rng), promo, 0, n

    def stats(runs):
        p_cancel = acc["cancelled"] / runs
        if cancel and p_cancel > 0.2:
            warnings.append(f"The break gets cancelled in {_fmt_pct(p_cancel)} of shows because a slot "
                            "stays unsold. Lower the price, sell fewer slots, or keep the unsold packs.")
        return {"slots": slots, "slots_sold_mean": _r(acc["sold"] / runs, 2),
                "shipments_mean": _r(acc["shipments"] / runs, 2), "p_cancelled": _r(p_cancel)}

    def exact():
        return _exact_simple(f, (low, typ, high), slots, st, per_buyer, refund_p, cpp, 0.0, 0.0,
                             give.expected() + promo, cancel=cancel)

    return {"sim": sim, "stats": stats, "exact": exact, "typical": typ,
            "what": f"{slots:,} slot{'s' if slots != 1 else ''}", "price_words": f"{fmt_money(typ)} a slot"}


def _prep_type_break(out, ctx, f, pull_entry, warnings):
    box = ctx["packs_per_unit"] or 24
    packs = _fill_packs(out, "packs", ctx, box, "Packs opened")
    spots = out["spots"]
    low, typ, high = _fill_prices(out, "spot_price", ctx["cpp"] * packs / spots, warnings, "spot")
    st = out["sell_through_bps"] / 10000
    per_buyer, refund_p = out["spots_per_buyer"], out["refund_bps"] / 10000
    unsold_value = out["unsold_value_cents"]
    give = _Giveaways(out, ctx, f)
    draw = _drawer(low, typ, high)
    product, promo = packs * ctx["cpp"], out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    acc = {"sold": 0, "shipments": 0}

    def sim(rng):
        n = _binomial(rng, spots, st)
        fi, la, rf, rl, s = _split_orders(rng, _draw_prices(rng, n, low, draw), per_buyer, refund_p)
        acc["sold"] += n
        acc["shipments"] += s
        return (fi, la, rf, rl, (), product, s * ship_cost, s * sup_cost, give.draw(rng), promo,
                (spots - n) * unsold_value, packs)

    def stats(runs):
        return {"spots": spots, "spots_sold_mean": _r(acc["sold"] / runs, 2),
                "spots_unsold_mean": _r(spots - acc["sold"] / runs, 2),
                "shipments_mean": _r(acc["shipments"] / runs, 2), "packs_opened": packs}

    def exact():
        return _exact_simple(f, (low, typ, high), spots, st, per_buyer, refund_p, 0.0, product,
                             unsold_value, give.expected() + promo, cancel=False)

    return {"sim": sim, "stats": stats, "exact": exact, "typical": typ,
            "what": f"{spots:,} spots on {packs:,} packs", "price_words": f"{fmt_money(typ)} a spot"}


def _prep_giveaway_plan(out, ctx, f, pull_entry, warnings):
    give = _Giveaways(out, ctx, f)
    promo = out["promo_cents"]

    def sim(rng):
        return (), (), (), (), (), 0, 0, 0, give.draw(rng), promo, 0, 0

    def stats(runs):
        return {"giveaways": give.n, "prize_cents": give.prize,
                "label_and_supplies_cents": give.alone_cost,
                "ship_alone_share": _r(give.alone_p),
                "cost_per_giveaway_cents": int(give.prize + give.alone_p * give.alone_cost + 0.5)}

    def exact():
        return {"net_profit_cents": -int(math.floor(give.expected() + promo + 0.5)), "money_in_cents": 0,
                "note": "Giveaways x (prize + label and supplies for the winners who bought nothing)."}

    return {"sim": sim, "stats": stats, "exact": exact, "typical": 0,
            "what": f"{give.n:,} giveaway{'s' if give.n != 1 else ''}", "price_words": None}


def _run_length_stats(lengths, prefix="run"):
    """Spread of packs per run from a Counter {packs: how many runs}.

    The Counter holds every run that was started, a run cut off by running out of product included at
    the length it would have had (see _finish_run).
    """
    total = sum(lengths.values())
    if not total:
        return {f"avg_packs_per_{prefix}": 0.0, f"p95_packs_per_{prefix}": 0,
                f"p_{prefix}_over_2x_avg": 0.0, f"p_{prefix}_over_3x_avg": 0.0,
                f"longest_{prefix}_packs": 0}
    avg = sum(k * v for k, v in lengths.items()) / total
    seen, p95 = 0, 0
    for k in sorted(lengths):
        seen += lengths[k]
        if seen >= 0.95 * total:
            p95 = k
            break
    return {f"avg_packs_per_{prefix}": _r(avg, 2), f"p95_packs_per_{prefix}": p95,
            f"p_{prefix}_over_2x_avg": _r(sum(v for k, v in lengths.items() if k > 2 * avg) / total),
            f"p_{prefix}_over_3x_avg": _r(sum(v for k, v in lengths.items() if k > 3 * avg) / total),
            f"longest_{prefix}_packs": max(lengths)}


def _finish_run(rng, model, hits, pos, opened, got, target, pmin, pmax):
    """How many packs a run that was cut off (the product ran out) would have taken in the end.

    Only for the packs-per-run stats: nothing opened here is charged or counted as used. Without these
    the stats would keep only the runs short enough to finish before the product ran out, and read low
    (one box at 1 hit in 12 packs: 7.2 packs a run instead of 12).
    Chances only (no hits fixed per box): every pack is like every other, so it jumps from hit to hit
    (geometric gaps), however rare the hit. Fixed hits: it opens the rest of the box and new boxes, which
    hold a hit each, so it ends soon; capped at 10 x MAX_SHOW_PACKS packs to be safe.
    """
    def done(o, g):
        return (g >= target and o >= pmin) or (pmax and o >= pmax)
    if done(opened, got):
        return opened
    if got >= target:                      # only the pack minimum is left
        return pmin if not pmax else min(pmin, pmax)
    if not model.fixed and not model.every:
        slot = model._free_slot_chance()
        streams = [p for _, p in model.chances]
        streams += [slot] if slot is not None else [p for _, p in model.slot_chances]
        streams = [p for p in streams if p > 0.0]

        def gap(p):                        # packs up to and including the next one with this hit
            if p < MIN_CHANCE:
                return math.inf
            step = math.log1p(-p) if p < 1.0 else -math.inf
            return 1.0 + math.floor(math.log(1.0 - rng.random()) / step) if step else math.inf
        nxt = [opened + gap(p) for p in streams]
        while True:
            m = min(nxt)
            if pmax and m > pmax:
                return pmax
            for i, p in enumerate(streams):
                if nxt[i] == m:
                    got += 1
                    nxt[i] = m + gap(p)
            if got >= target:
                return max(int(m), pmin)
    limit = opened + 10 * MAX_SHOW_PACKS
    while opened < limit:
        if pos >= len(hits):
            hits.extend(model.new_box(rng))
        got += hits[pos]
        pos += 1
        opened += 1
        if done(opened, got):
            break
    return opened


def _model_warnings(model, warnings):
    if model.unconfirmed:
        warnings.append("Pull rates for " + ", ".join(model.unconfirmed) + " are community counts, not "
                        "numbers from Konami. Treat the result as an estimate.")
    if model.no_data:
        warnings.append("No pull rate is known for " + ", ".join(model.no_data)
                        + " in this set, so those don't count as hits here.")


def _exact_hits(model, extra_note=""):
    ppc = model.per_pack_chance()
    return {"per_pack_chance": _r(ppc, 6),
            "expected_packs_first_run": _r(model.expected_packs_to_hit(), 4),
            "expected_packs_per_run_long": _r(1.0 / ppc, 4) if ppc > 0 else None,
            "net_profit_cents": None,
            "note": "Packs until one hit, with no pack minimum or maximum. 'First run' starts on a fresh "
                    "box; 'long' is the average when runs follow each other through the boxes (1 / chance "
                    "per pack)." + extra_note}


def _prep_rtyh_one(out, ctx, f, pull_entry, warnings):
    stock = _fill_packs(out, "packs", ctx, ctx["available"])
    model = _model_for(out, pull_entry, ctx)
    _model_warnings(model, warnings)
    target, pmin, pmax, n_runs = out["target_hits"], out["pack_min"], out["pack_max"], out["runs"]
    if pmax and pmin > pmax:
        raise ValidationError("The pack minimum can't be more than the pack maximum.", "pack_min")
    cpp = ctx["cpp"]
    if out["extra_pack_cents"] is None:
        out["extra_pack_cents"] = ctx["cpp_cents"]
    extra_cost = out["extra_pack_cents"]
    long_run = target / model.per_pack_chance()        # usable model: the chance is at least MIN_CHANCE
    guess = max(long_run, pmin)
    if pmax:
        guess = min(guess, pmax)
    open_more = out["out_of_stock"] == "open_more"
    if open_more:
        # Opening more until every run finishes has no natural end: check the average work first.
        need = n_runs * guess if n_runs else stock + guess
        if need > MAX_SHOW_PACKS:
            what = f"{n_runs:,} run{'s' if n_runs != 1 else ''}" if n_runs else "the last run"
            raise ValidationError(
                f"Finishing {what} would take about {need:,.0f} packs in one show (a run needs about "
                f"{guess:,.0f} packs on average), more than the {MAX_SHOW_PACKS:,} packs one show can open "
                "here. " + ("Sell fewer runs, set" if n_runs else "Set") + " a pack maximum, or refund the "
                "buyer when the product runs out.",
                "runs" if n_runs else "out_of_stock")
    low, typ, high = _fill_prices(out, "run_price", cpp * guess, warnings, "run")
    per_buyer, refund_p = out["runs_per_buyer"], out["refund_bps"] / 10000
    keeps_value = out["seller_keeps_value_cents"]
    give = _Giveaways(out, ctx, f)
    draw = _drawer(low, typ, high)
    promo = out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    refund_tbl = _FeeTables(f).refund
    new_box = model.box_maker()
    lengths = Counter()
    acc = {"runs": 0, "completed": 0, "first_hit": 0, "multi": 0, "oos": 0, "oos_cost": 0.0, "at_max": 0,
           "opened": 0, "extra": 0, "shipments": 0, "cut": 0, "cut_opened": 0, "limit": 0}

    def sim(rng):
        hits = []
        pos = extra = multi = 0
        prices = []
        oos_price = None
        started = 0
        while True:
            if n_runs and started == n_runs:
                break
            if pos >= stock and not (open_more and n_runs):
                break
            if pos >= MAX_SHOW_PACKS:               # the show's pack limit: no more runs are sold
                acc["limit"] += 1
                break
            started += 1
            price = low if draw is None else draw(rng.random())
            opened = got = 0
            done = False
            while True:
                if pos >= stock:
                    if not open_more:
                        break
                    if pos >= MAX_SHOW_PACKS:       # the show's pack limit: this run is refunded too
                        acc["limit"] += 1
                        break
                    extra += 1
                if pos >= len(hits):
                    hits.extend(new_box(rng))
                h = hits[pos]
                pos += 1
                opened += 1
                if h:
                    got += h
                    if h > 1:
                        multi += 1
                    if opened == 1:
                        acc["first_hit"] += 1
                if got >= target and opened >= pmin:
                    done = True
                    break
                if pmax and opened >= pmax:
                    done = True
                    acc["at_max"] += 1
                    break
            if done:
                prices.append(price)
                lengths[opened] += 1
            else:                                   # product ran out: this run is refunded
                oos_price = price
                acc["oos_cost"] += max(0, min(pos, stock) - (pos - opened)) * cpp   # its packs from stock
                acc["cut"] += 1
                acc["cut_opened"] += opened
                lengths[_finish_run(rng, model, hits, pos, opened, got, target, pmin, pmax)] += 1
                break
        from_stock = pos - extra
        fi, la, rf, rl, s = _split_orders(rng, prices, per_buyer, refund_p)
        if oos_price is not None or extra:
            acc["oos"] += 1
        if oos_price is not None:
            first = not prices
            (rf if first else rl).append(oos_price)
            acc["oos_cost"] += refund_tbl[1 if first else 0][oos_price]
        acc["oos_cost"] += extra * extra_cost
        acc["runs"] += started
        acc["completed"] += len(prices)
        acc["multi"] += multi
        acc["opened"] += pos
        acc["extra"] += extra
        acc["shipments"] += s
        return (fi, la, rf, rl, (), from_stock * cpp + extra * extra_cost, s * ship_cost, s * sup_cost,
                give.draw(rng), promo, pos * keeps_value, pos)

    def stats(runs):
        st = _run_length_stats(lengths)
        st.update({
            "p_first_pack_hit": _r(acc["first_hit"] / acc["runs"]) if acc["runs"] else 0.0,
            "p_out_of_stock": _r(acc["oos"] / runs),
            "out_of_stock_cost_cents": int(acc["oos_cost"] / runs + 0.5),
            "runs_completed_mean": _r(acc["completed"] / runs, 2),
            "multi_hit_packs_mean": _r(acc["multi"] / runs, 4),
            "packs_opened_mean": _r(acc["opened"] / runs, 2),
            "extra_packs_mean": _r(acc["extra"] / runs, 2),
            "shipments_mean": _r(acc["shipments"] / runs, 2),
            "p_run_stopped_at_max": _r(acc["at_max"] / acc["runs"]) if acc["runs"] else 0.0,
            "product_cost_per_run_cents": int(st["avg_packs_per_run"] * cpp + 0.5),
            "cut_off_runs_mean": _r(acc["cut"] / runs, 4),
            "cut_off_run_packs_opened_mean": _r(acc["cut_opened"] / acc["cut"], 2) if acc["cut"] else 0.0,
            "p_show_pack_limit": _r(acc["limit"] / runs),
            "per_pack_chance": _r(model.per_pack_chance(), 6),
            "hit_rarities_used": list(model.used),
            "packs_in_stock": stock,
        })
        if st["p_out_of_stock"] > 0.5 and not open_more:
            warnings.append(f"In {_fmt_pct(st['p_out_of_stock'])} of shows the product runs out in the "
                            "middle of a run and that buyer is refunded. Selling a set number of runs, or "
                            "a pack maximum, avoids it.")
        if acc["limit"]:
            warnings.append(f"In {_fmt_pct(st['p_show_pack_limit'])} of shows the runs would need more than "
                            f"{MAX_SHOW_PACKS:,} packs, the most one show opens here, so the show stops there "
                            "(a run still going is refunded). Sell fewer runs or set a pack maximum.")
        return st

    def exact():
        note = "" if (target == 1 and not pmin and not pmax) else \
            " Your hits needed, pack minimum or maximum change the real average: see the simulated one."
        return _exact_hits(model, note)

    return {"sim": sim, "stats": stats, "exact": exact, "typical": typ,
            "what": f"{stock:,} pack{'s' if stock != 1 else ''}", "price_words": f"{fmt_money(typ)} a run"}


def _prep_rtyh_pack(out, ctx, f, pull_entry, warnings):
    stock = _fill_packs(out, "packs", ctx, ctx["available"])
    model = _model_for(out, pull_entry, ctx)
    _model_warnings(model, warnings)
    target, pmax = out["target_hits"], out["pack_max"]
    low, typ, high = _fill_prices(out, "price", ctx["cpp"], warnings, "pack")
    per_buyer, refund_p = out["chases_per_buyer"], out["refund_bps"] / 10000
    give = _Giveaways(out, ctx, f)
    draw = _drawer(low, typ, high)
    cpp, promo = ctx["cpp"], out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    new_box = model.box_maker()
    lengths = Counter()
    acc = {"chases": 0, "first_hit": 0, "unfinished": 0, "gave_up": 0, "multi": 0, "shipments": 0}

    def sim(rng):
        hits = []
        while len(hits) < stock:
            hits.extend(new_box(rng))
        chases = opened = got = 0
        for pos in range(stock):
            if opened == 0:
                chases += 1
            h = hits[pos]
            opened += 1
            if h:
                got += h
                if h > 1:
                    acc["multi"] += 1
                if opened == 1:
                    acc["first_hit"] += 1
            if got >= target:
                lengths[opened] += 1
                opened = got = 0
            elif pmax and opened >= pmax:
                lengths[opened] += 1
                acc["gave_up"] += 1
                opened = got = 0
        if opened:                          # the product ran out mid-chase: count its full length too
            acc["unfinished"] += 1
            lengths[_finish_run(rng, model, hits, stock, opened, got, target, 0, pmax)] += 1
        prices = _draw_prices(rng, stock, low, draw)
        s = max(1, min(stock, _shipments(chases, per_buyer)))
        firsts, laters, rf, rl, s = _refund_split(rng, prices, s, refund_p)
        acc["chases"] += chases
        acc["shipments"] += s
        return (firsts, laters, rf, rl, (), stock * cpp, s * ship_cost, s * sup_cost, give.draw(rng),
                promo, 0, stock)

    def stats(runs):
        st = _run_length_stats(lengths, "chase")
        st.update({
            "chases_mean": _r(acc["chases"] / runs, 2),
            "p_first_pack_hit": _r(acc["first_hit"] / acc["chases"]) if acc["chases"] else 0.0,
            "p_last_chase_unfinished": _r(acc["unfinished"] / runs),
            "p_chase_gave_up": _r(acc["gave_up"] / acc["chases"]) if acc["chases"] else 0.0,
            "typical_chase_cost_to_buyer_cents": int(st["avg_packs_per_chase"] * typ + 0.5),
            "multi_hit_packs_mean": _r(acc["multi"] / runs, 4),
            "shipments_mean": _r(acc["shipments"] / runs, 2),
            "per_pack_chance": _r(model.per_pack_chance(), 6),
            "hit_rarities_used": list(model.used),
            "packs_sold": stock,
        })
        return st

    def exact():
        return _exact_hits(model, " Every pack is sold either way, so the pull rate changes how many "
                                  "buyers (packages) you get, not the money per pack.")

    return {"sim": sim, "stats": stats, "exact": exact, "typical": typ,
            "what": f"{stock:,} pack{'s' if stock != 1 else ''}", "price_words": f"{fmt_money(typ)} a pack"}


# --------------------------------------------------------------------------- rip and sell singles

DEFAULT_BOXES_PER_CASE = 12      # most Yu-Gi-Oh! booster cases (research/pull_rates.md); used only when a set has none
BASE_RARITIES = {"common", "rare", "short print", "super short print"}     # the non-foil slots
_EDITION = re.compile(r"\s*\((1st edition|unlimited|limited|1st)[^)]*\)\s*$", re.I)


def _base_rarity(rarity):
    """'Starlight Rare (1st Edition)' -> 'Starlight Rare'."""
    return _EDITION.sub("", str(rarity or "")).strip()


def _priced_cards(singles):
    """{rarity casefold: {"rarity": name, "cards": [(market_cents, card name)]}}: one row per card number,
    the 1st Edition price when both are listed (booster boxes are 1st Edition)."""
    best = {}
    for r in singles or []:
        if not isinstance(r, dict):
            continue
        m = r.get("market_cents")
        if not isinstance(m, int) or isinstance(m, bool) or m < 1:
            continue
        base = _base_rarity(r.get("rarity"))
        if not base:
            continue
        first = "1st" in str(r.get("rarity")).lower()
        key = (base.casefold(), str(r.get("number") or r.get("name") or ""))
        old = best.get(key)
        if old is None or (first and not old[3]):
            best[key] = (min(m, MAX_CENTS), str(r.get("name") or ""), base, first)
    out = {}
    for (k, _num), (m, name, base, _first) in best.items():
        out.setdefault(k, {"rarity": base, "cards": []})["cards"].append((m, name))
    for v in out.values():
        v["cards"].sort(reverse=True)
    return out


def _whole_or_none(v):
    return v if isinstance(v, int) and not isinstance(v, bool) and v >= 1 else None


def _rate_number(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0


def case_table(entry):
    """How many cards of each rarity a case gives, as the singles format uses it.

    entry: a pull-rate entry plus "singles" (prices of the set's cards, any order) and "case_hits" (the owner's own
    rows: {"rarities": [names], "per": "case" | "box", "min", "max"}). Only rarities cards are actually priced in
    count (the research names slots like 'Ultra-slot upgrade (...)', which no card is sold as). The owner's rows
    come first; a priced rarity with a per-box or per-pack number in the research gets that; in sets with a foil
    slot ('Foil (Super Rare or better)') whatever isn't a better foil is a Super Rare. Everything else is listed in
    "unknown" and counts as none.
    """
    entry = entry if isinstance(entry, dict) else {}
    ppb = _whole_or_none(entry.get("packs_per_box"))
    bpc = _whole_or_none(entry.get("boxes_per_case"))
    priced = _priced_cards(entry.get("singles"))
    rows, covered = [], set()
    for g in entry.get("case_hits") or []:
        if not isinstance(g, dict):
            continue
        names = [str(n) for n in g.get("rarities") or [] if str(n).strip()]
        if not names:
            continue
        rows.append({"rarities": names, "per": "box" if g.get("per") == "box" else "case",
                     "min": int(g.get("min") or 0), "max": int(g.get("max") or 0), "source": "Your own entry",
                     "confirmed": False})
        covered |= {n.casefold() for n in names}
    foil = None
    for r in entry.get("rarities") or []:
        if not isinstance(r, dict):
            continue
        k = str(r.get("rarity") or "").casefold()
        if k.startswith("foil"):
            foil = r
            continue
        if k in covered or k not in priced:
            continue
        pb, pp = r.get("per_box"), r.get("per_pack")
        row = {"rarities": [priced[k]["rarity"]], "source": r.get("source") or "", "confirmed": bool(r.get("confirmed"))}
        if _rate_number(pb) and ppb and float(pb).is_integer():
            row.update(per="box", min=int(pb), max=int(pb))
        elif _rate_number(pb) and ppb:
            row.update(per="pack", chance=min(1.0, pb / ppb))
        elif _rate_number(pp) and pp < 1:
            row.update(per="pack", chance=pp)
        elif _rate_number(pp) and ppb:
            row.update(per="box", min=ppb, max=ppb)
        else:
            continue
        rows.append(row)
        covered.add(k)
    if (foil is not None and "super rare" in priced and "super rare" not in covered and ppb
            and _rate_number(foil.get("per_box")) and float(foil["per_box"]).is_integer()):
        rows.append({"rarities": [priced["super rare"]["rarity"]], "per": "box", "rest_of_foil": int(foil["per_box"]),
                     "source": foil.get("source") or "", "confirmed": bool(foil.get("confirmed"))})
        covered.add("super rare")
    for row in rows:
        cards = []
        for n in row["rarities"]:
            cards.extend(priced.get(n.casefold(), {}).get("cards", []))
        row["cards"] = sorted(cards, reverse=True)
        row["foil"] = any(n.casefold() not in BASE_RARITIES for n in row["rarities"])
    unknown = sorted(v["rarity"] for k, v in priced.items() if k not in covered)
    return {"packs_per_box": ppb, "boxes_per_case": bpc, "packs_per_case": ppb * bpc if ppb and bpc else None,
            "rows": rows, "unknown": unknown, "priced_rarities": sorted(v["rarity"] for v in priced.values())}


def _row_label(row):
    return " + ".join(row["rarities"])


def _row_words(row):
    if "chance" in row:
        return f"{_fmt_pct(row['chance'])} chance per pack"
    if "rest_of_foil" in row:
        return f"the rest of the {row['rest_of_foil']} foils per box"
    span = f"{row['min']}" if row["min"] == row["max"] else f"{row['min']} to {row['max']}"
    return f"{span} per {row['per']}"


def _prep_rip_singles(out, ctx, f, pull_entry, warnings):
    entry = pull_entry if isinstance(pull_entry, dict) else {}
    packs = _fill_packs(out, "packs", ctx, ctx["available"], "Packs to open")
    lo_b, ty_b, hi_b = out["sell_low_bps"], out["sell_typical_bps"], out["sell_high_bps"]
    if lo_b > ty_b:
        raise ValidationError("The low share can't be more than the typical share.", "sell_low_bps")
    if ty_b > hi_b:
        raise ValidationError("The typical share can't be more than the high share.", "sell_typical_bps")
    if ty_b < 1:
        raise ValidationError("The typical share must be more than 0%.", "sell_typical_bps")
    table = case_table(entry)
    if not entry.get("singles"):
        raise ValidationError("No single-card prices are saved for this set yet: press Update prices on the "
                              "Settings tab first.", "packs")
    ppb = table["packs_per_box"] or ctx["packs_per_unit"]
    if not ppb:
        raise ValidationError("YGOMath doesn't know how many packs are in a box of this set: add it under "
                              "pull rates.", "packs")
    ppc = table["packs_per_case"]
    if not ppc:
        ppc = ppb * DEFAULT_BOXES_PER_CASE
        warnings.append(f"Boxes per case aren't known for this set, so a case is taken as "
                        f"{DEFAULT_BOXES_PER_CASE} boxes ({ppc:,} packs).")
    rows = [r for r in table["rows"] if r["cards"]]
    empty = [_row_label(r) for r in table["rows"] if not r["cards"]]
    if empty:
        warnings.append("No card prices match " + ", ".join(empty) + ", so those pulls count as worth nothing. "
                        "Check the rarity names under Hits per case.")
    if table["unknown"]:
        warnings.append("No pull rate is known for " + ", ".join(table["unknown"]) + " in this set, so none are "
                        "counted (the result is lower than it should be). Add them under Hits per case.")
    if not rows:
        raise ValidationError("There are no pull rates for this set's priced rarities yet: add them under Hits "
                              "per case.", "packs")
    guesses = [_row_label(r) for r in rows if not r["confirmed"] and "you" not in r["source"].lower()]
    if guesses:
        warnings.append("Pull rates for " + ", ".join(guesses) + " are community counts or not confirmed by "
                        "Konami.")
    if any(r.get("presale") for r in entry.get("singles") or [] if isinstance(r, dict)):
        warnings.append("Some card prices are pre-release prices. They often drop in the weeks after a set "
                        "comes out; press Update prices again then.")

    floor, bulk_value = out["min_single_cents"], out["bulk_cents"]
    for r in rows:      # which cards are worth listing on their own (typical sale price >= floor)
        r["worth"] = [m for m, _n in r["cards"] if m * ty_b >= floor * 10000]
    frac = _drawer(lo_b, ty_b, hi_b)
    st = out["sell_through_bps"] / 10000
    per_buyer, refund_p = out["cards_per_buyer"], out["refund_bps"] / 10000
    give = _Giveaways(out, ctx, f)
    cpp, promo = ctx["cpp"], out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    foil_rows = [r for r in rows if r["foil"] and "rest_of_foil" not in r]
    rest_rows = [r for r in rows if "rest_of_foil" in r]
    plain_rows = [r for r in rows if "rest_of_foil" not in r]
    be_n = BREAK_EVEN_RUNS
    acc = {"shows": 0, "sold": 0, "bulk": 0, "unsold": 0, "market": 0.0, "counts": Counter(),
           "be": [Counter() for _ in range(4)], "be_fixed": 0.0, "be_shows": 0}

    def count(rng, row, n_packs):
        if "chance" in row:
            return rng.binomialvariate(n_packs, row["chance"])
        unit = ppc if row["per"] == "case" else ppb
        lo, hi = row["min"], row["max"]
        whole, left = divmod(n_packs, unit)
        n = whole * lo if hi == lo else sum(rng.randint(lo, hi) for _ in range(whole))
        if left:
            n += rng.binomialvariate(lo if hi == lo else rng.randint(lo, hi), left / unit)
        return n

    def sim(rng):
        counts = {id(r): count(rng, r, packs) for r in plain_rows}
        foils_taken = sum(counts[id(r)] for r in foil_rows)
        for r in rest_rows:
            total = count(rng, {"per": "box", "min": r["rest_of_foil"], "max": r["rest_of_foil"]}, packs)
            counts[id(r)] = max(0, total - foils_taken)
        prices, kept, bulk, unsold, market = [], 0.0, 0, 0, 0
        rnd, rand = rng.random, rng.randrange
        for r in rows:
            n = counts[id(r)]
            acc["counts"][_row_label(r)] += n
            if not n:
                continue
            worth, cards = r["worth"], r["cards"]
            k = rng.binomialvariate(n, len(worth) / len(cards)) if len(worth) < len(cards) else n
            bulk += n - k
            for _ in range(k):
                m = worth[rand(len(worth))]
                market += m
                if st < 1.0 and rnd() >= st:
                    unsold += 1
                    kept += m * lo_b / 10000          # an unsold card stays yours, at the low share of market
                    continue
                share = frac(rnd()) if frac else lo_b
                prices.append(max(1, int(m * share / 10000 + 0.5)))
        kept += bulk * bulk_value
        fi, la, rf, rl, s = _split_orders(rng, prices, per_buyer, refund_p)
        fixed = packs * cpp + s * (ship_cost + sup_cost)
        g = give.draw(rng)
        acc["shows"] += 1
        acc["sold"] += len(prices)
        acc["bulk"] += bulk
        acc["unsold"] += unsold
        acc["market"] += market
        if acc["be_shows"] < be_n:
            acc["be_shows"] += 1
            for c, ps in zip(acc["be"], (fi, la, rf, rl)):
                if ps:
                    c.update(ps)
            acc["be_fixed"] += fixed + g + promo - kept
        return fi, la, rf, rl, (), packs * cpp, s * ship_cost, s * sup_cost, g, promo, kept, packs

    def stats(runs):
        st_ = {"packs_opened": packs, "cases_opened": _r(packs / ppc, 2),
               "singles_sold_mean": _r(acc["sold"] / runs, 1), "bulk_cards_mean": _r(acc["bulk"] / runs, 1),
               "single_market_value_mean_cents": int(acc["market"] / runs + 0.5)}
        if st < 1.0:
            st_["singles_unsold_mean"] = _r(acc["unsold"] / runs, 1)
        for r in rows:
            st_["pulled: " + _row_label(r)] = _r(acc["counts"][_row_label(r)] / runs, 2)
        return st_

    def break_even():
        """The typical share of market (bps) at which the average of the first shows is not a loss."""
        n = acc["be_shows"]
        unit = "share of market"
        if not n or not (acc["be"][0] or acc["be"][1]):
            return {"price_cents": None, "market_share_bps": None, "unit": unit,
                    "note": "Nothing sells with these settings, so there is no break-even."}
        t = _FeeTables(f)
        k0, k1 = t.keep

        def profit_at(share_bps):
            x = share_bps / ty_b
            total = -acc["be_fixed"]
            for p, c in acc["be"][0].items():
                total += c * k1[max(1, int(p * x + 0.5))]
            for p, c in acc["be"][1].items():
                total += c * k0[max(1, int(p * x + 0.5))]
            for p, c in acc["be"][2].items():
                total -= c * t.refund[1][max(1, int(p * x + 0.5))]
            for p, c in acc["be"][3].items():
                total -= c * t.refund[0][max(1, int(p * x + 0.5))]
            return total / n

        top = 100000                                          # 1000% of market
        if profit_at(top) < 0:
            return {"price_cents": None, "market_share_bps": None, "unit": unit,
                    "note": "Even at 10 times the market price the average show loses money: the cards these "
                            "packs give are worth less than the packs cost."}
        lo, hi = 0, top
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if profit_at(mid) >= 0:
                hi = mid
            else:
                lo = mid
        return {"price_cents": None, "market_share_bps": hi, "unit": unit,
                "note": f"Your singles must sell for {hi / 100:g}% of their market price on average (typical) "
                        f"for the average show not to lose money. Found on {n:,} simulated shows; which cards are "
                        "worth listing stays as set."}

    what = f"{packs:,} pack{'s' if packs != 1 else ''}"
    if packs % ppc == 0:
        what = f"{packs // ppc:,} case{'s' if packs // ppc != 1 else ''} ({what})"
    return {"sim": sim, "stats": stats, "exact": lambda: None, "typical": None, "what": what,
            "price_words": f"{ty_b / 100:g}% of market a card", "break_even": break_even}


def _sealed_unit(ctx, pull_entry):
    """(packs in one sealed unit, its name): a box of the set's size when the batch splits into boxes (a case of
    12 boxes sells as 12 boxes), else the batch's own unit (a case when the set's box size is unknown)."""
    ppu = ctx["packs_per_unit"]
    if not ppu or ppu < 2:
        raise ValidationError("This batch is loose packs, not boxes: use Single packs to sell them sealed.", "boxes")
    ppb = (pull_entry or {}).get("packs_per_box")
    if isinstance(ppb, int) and not isinstance(ppb, bool) and 2 <= ppb <= ppu and ppu % ppb == 0:
        return ppb, "box"
    return ppu, "case" if ctx.get("kind") == "case" else "box"


def _units(n, word):
    return f"{n:,} {word}{'es' if word == 'box' and n != 1 else 's' if n != 1 else ''}"


def _prep_bundles(out, ctx, f, pull_entry, warnings):
    own = out["packs_per_lot"]
    parts = [(ctx, own)] if own else []
    for m in out["mix"]:
        other = ctx["mix"].get(m["batch_id"])
        if other is None:
            raise ValidationError("A batch in the mix isn't one of your batches (or was deleted).", "mix")
        if m["batch_id"] == ctx.get("id"):
            raise ValidationError("This batch is already in the lot: set its packs above instead.", "mix")
        parts.append((other, m["packs"]))
    if not parts:
        raise ValidationError("A lot needs at least one pack.", "packs_per_lot")
    most = min(c["available"] // k for c, k in parts)
    if most < 1:
        short = next(c for c, k in parts if c["available"] < k)
        raise ValidationError(f"{short['name']} has only {short['available']:,} packs left: fewer per lot.",
                              "packs_per_lot")
    if out["lots"] is None:
        out["lots"] = min(most, MAX_PACKS)
    if out["lots"] > most:
        raise ValidationError(f"Lots to sell: your packs make {most:,} lot{'s' if most != 1 else ''}.", "lots")
    lots = out["lots"]
    lot_cost = sum(c["cpp"] * k for c, k in parts)
    lot_packs = sum(k for _, k in parts)
    low, typ, high = _fill_prices(out, "lot_price", lot_cost, warnings, "lot")
    auction = out["mode"] == "auction"
    st = 1.0 if auction else out["sell_through_bps"] / 10000
    per_buyer, refund_p = out["lots_per_buyer"], out["refund_bps"] / 10000
    give = _Giveaways(out, ctx, f)
    draw = _drawer(low, typ, high)
    promo = out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    acc = {"sold": 0, "shipments": 0}

    def sim(rng):
        n = _binomial(rng, lots, st)
        fi, la, rf, rl, s = _split_orders(rng, _draw_prices(rng, n, low, draw), per_buyer, refund_p)
        acc["sold"] += n
        acc["shipments"] += s
        return fi, la, rf, rl, (), n * lot_cost, s * ship_cost, s * sup_cost, give.draw(rng), promo, 0, n * lot_packs

    def stats(runs):
        return {"lots": lots, "packs_per_lot_total": lot_packs, "lot_cost_cents": int(lot_cost + 0.5),
                "lots_sold_mean": _r(acc["sold"] / runs, 2), "shipments_mean": _r(acc["shipments"] / runs, 2),
                "lot_contents": ", ".join(f"{k} {c['name']}" for c, k in parts)}

    def exact():
        return _exact_simple(f, (low, typ, high), lots, st, per_buyer, refund_p, lot_cost, 0.0, 0.0,
                             give.expected() + promo, cancel=False)

    contents = " + ".join(f"{k} {c['name']}" for c, k in parts)
    if len(parts) > 1:
        warnings.append("A mixed lot doesn't change what each pack is worth: it pairs your batches so they sell "
                        "together. Say exactly what is in a lot in the listing.")
    return {"sim": sim, "stats": stats, "exact": exact, "typical": typ,
            "what": f"{lots:,} lot{'s' if lots != 1 else ''} of {contents}", "price_words": f"{fmt_money(typ)} a lot"}


def _prep_sell_sealed(out, ctx, f, pull_entry, warnings):
    ppu, word = _sealed_unit(ctx, pull_entry)
    whole = ctx["available"] // ppu
    if whole < 1:
        raise ValidationError(f"Fewer than {ppu} packs are left, so no whole {word}: use Single packs.", "boxes")
    if out["boxes"] is None:
        out["boxes"] = min(whole, MAX_PACKS)
    if out["boxes"] > whole:
        raise ValidationError(f"Boxes to sell: this batch has {_units(whole, 'whole ' + word)} left.", "boxes")
    boxes = out["boxes"]
    lo, ty, hi = SEALED_GUESS_BPS
    low, typ, high = _fill_prices(out, "box_price", ctx["cpp"] * ppu, warnings, word,
                                  (lo, ty, hi, f"Sealed: 90 / 100 / 110% of the price of a {word}, a starting "
                                   f"guess, not confirmed. Type the prices your {word}{'es' if word == 'box' else 's'} "
                                   "really sell for."))
    st = out["sell_through_bps"] / 10000
    per_buyer, refund_p = out["boxes_per_buyer"], out["refund_bps"] / 10000
    give = _Giveaways(out, ctx, f)
    draw = _drawer(low, typ, high)
    box_cost, promo = ctx["cpp"] * ppu, out["promo_cents"]
    ship_cost, sup_cost = f.seller_shipping_cents, f.supplies_cents
    acc = {"sold": 0, "shipments": 0}

    def sim(rng):
        n = _binomial(rng, boxes, st)
        fi, la, rf, rl, s = _split_orders(rng, _draw_prices(rng, n, low, draw), per_buyer, refund_p)
        acc["sold"] += n
        acc["shipments"] += s
        return fi, la, rf, rl, (), n * box_cost, s * ship_cost, s * sup_cost, give.draw(rng), promo, 0, n * ppu

    def stats(runs):
        return {"boxes": boxes, "packs_per_box": ppu, "sealed_unit": word,
                "boxes_sold_mean": _r(acc["sold"] / runs, 2), "shipments_mean": _r(acc["shipments"] / runs, 2)}

    def exact():
        return _exact_simple(f, (low, typ, high), boxes, st, per_buyer, refund_p, box_cost, 0.0, 0.0,
                             give.expected() + promo, cancel=False)

    return {"sim": sim, "stats": stats, "exact": exact, "typical": typ,
            "what": _units(boxes, word), "price_words": f"{fmt_money(typ)} a {word}"}


# --------------------------------------------------------------------------- how to run a break

def _avg_order_fees(price, f, per_buyer):
    """Whatnot's fees on one order, averaged over a buyer's first order (which carries the shipping charge) and
    the later ones."""
    first = sum(_order_parts(price, f, True)[:3])
    later = sum(_order_parts(price, f, False)[:3])
    k = max(1.0, float(per_buyer))
    return (first + (k - 1) * later) / k


def _break_guide(format_id, out, ctx, f, be_price, net):
    """A plain how-to for a pack break or a type break: the money of one slot or spot at the typical price, and
    the steps with this rip's numbers. Policy points come from Whatnot's Card Breaks Policy (RESEARCH.md 2)."""
    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
    cpp = ctx["cpp"]
    ship = f.seller_shipping_cents + f.supplies_cents
    be = fmt_money(be_price) if be_price else None
    if format_id == "pack_break":
        slots, price, per_buyer = out["slots"], out["slot_price_typical_cents"], out["slots_per_buyer"]
        fees = _avg_order_fees(price, f, per_buyer)
        ship_share = ship / max(1.0, per_buyer)
        left = price - fees - cpp - ship_share
        rows = [{"label": "Slot price (typical)", "cents": price},
                {"label": "Whatnot fees on a slot", "cents": -rc(fees)},
                {"label": "Your pack (cost per pack)", "cents": -rc(cpp)}]
        if ship_share >= 0.5:
            rows.append({"label": "Your shipping and supplies, per slot", "cents": -rc(ship_share)})
        rows += [{"label": "Left per slot sold", "cents": rc(left), "total": True},
                 {"label": f"All {slots:,} slots at {fmt_money(price)}", "cents": slots * price},
                 {"label": "What the packs cost you", "cents": -rc(slots * cpp)},
                 {"label": "Expected profit of the whole break", "cents": net, "total": True},
                 {"label": "Break-even slot price", "cents": be_price}]
        how = ("Whatnot's Breaks tool hands out the slots at random" if out["mode"] == "random"
               else "buyers pick their slot number")
        unsold = ("Slots nobody buys: those packs stay sealed and yours, they are not a cost of this break."
                  if out["unsold"] == "keep" else
                  "If a slot doesn't sell, you cancel the whole break and every buyer gets their money back; Whatnot "
                  "charges its cancellation fee on each sold slot.")
        steps = [
            f"Get ready: {slots:,} slots, one sealed pack of {ctx['name']} each. The packs cost you "
            f"{fmt_money(rc(slots * cpp))} ({fmt_money(rc(cpp))} each).",
            f"Before the show, write the rules in the Show Notes: {slots:,} slots, one pack per slot, {how}, and every "
            "pack is opened live in this show. Whatnot's Card Breaks Policy asks for this.",
            f"List the slots at about {fmt_money(price)} each."
            + (f" Below {be} a slot the average break loses money." if be else
               " No slot price covers the costs with these settings."),
            unsold,
            "Show the sealed packs on camera, then open every pack live in this same show and say whose slot it is.",
            "Ship each buyer their pack's cards. A buyer with several slots gets one package, so shipping and "
            "supplies count once for them.",
        ]
        return {"title": "How to run this break", "unit": "slot", "rows": rows, "steps": steps}

    packs, spots, price = out["packs"], out["spots"], out["spot_price_typical_cents"]
    per_buyer = out["spots_per_buyer"]
    fees = _avg_order_fees(price, f, per_buyer)
    ship_share = ship / max(1.0, per_buyer)
    left = price - fees - ship_share
    product = packs * cpp
    rows = [{"label": "Spot price (typical)", "cents": price},
            {"label": "Whatnot fees on a spot", "cents": -rc(fees)}]
    if ship_share >= 0.5:
        rows.append({"label": "Your shipping and supplies, per spot", "cents": -rc(ship_share)})
    rows += [{"label": "Left per spot sold", "cents": rc(left), "total": True},
             {"label": f"The {packs:,} packs you open (all of them, sold or not)", "cents": -rc(product)}]
    if left > 0:
        need = math.ceil(product / left - 1e-9)
        rows.append({"label": f"Spots to sell at {fmt_money(price)} to pay for the packs", "text": f"{need:,} of {spots:,}"})
        cover = (f"To pay for the packs ({fmt_money(rc(product))}) you need about {need:,} of the {spots:,} spots sold "
                 f"at {fmt_money(price)}." + (" That is more spots than you have: raise the price or open fewer packs."
                                               if need > spots else ""))
    else:
        cover = "At this price a spot doesn't even cover its own fees and shipping."
    rows += [{"label": "Expected profit of the whole break", "cents": net, "total": True},
             {"label": "Break-even spot price", "cents": be_price}]
    steps = [
        f"Get ready: {packs:,} sealed packs of {ctx['name']} and {spots:,} spots (for example the attributes, monster "
        "types or archetypes of this set).",
        "Pick spots so every spot surely gets at least one card: Whatnot's Card Breaks Policy says every buyer gets at "
        "least one card. Write the spots and the rules in the Show Notes before the show.",
        f"Sell the spots at about {fmt_money(price)} each, bought by name or handed out by Whatnot's Breaks tool (no "
        "wheels: Whatnot bans them)." + (f" Below {be} a spot the average break loses money." if be else ""),
        f"You open all {packs:,} packs whether or not every spot sells. " + cover,
        "Open every pack on camera in this same show and sort each card to its spot. The cards of spots nobody bought "
        "stay yours.",
        "Ship each buyer the cards of all their spots in one package.",
    ]
    return {"title": "How to run this break", "unit": "spot", "rows": rows, "steps": steps}


# --------------------------------------------------------------------------- when every format loses

def _price_prefix(format_id):
    for prm in _spec(format_id)["params"]:
        if prm["key"].endswith("_typical_cents"):
            return prm["key"][:-len("_typical_cents")]
    return None


def _round_up(cents, step=25):
    return int(math.ceil(cents / step) * step)


def _suggestions(batch, fees, pull_entry, params_by_format, results, runs, seed, suggest_params):
    """Ways out when every compared format loses money, each one worked out with the real maths. None when at
    least one format doesn't lose. Nothing here is a promise: a higher price only helps if buyers pay it."""
    ranked = [r for r in results if r.get("allowed") and "error" not in r and r["format"] != "giveaway_plan"]
    if not ranked or any(r["expected"]["net_profit_cents"] >= 0 for r in ranked):
        return None
    # formats can use different numbers of packs (a break of one box, single packs of the whole batch): the
    # smallest loss is judged per pack, the fair way to put them side by side
    per_pack = lambda r: r["expected"]["profit_per_pack_cents"]  # noqa: E731
    least = max(ranked, key=lambda r: (per_pack(r), r["expected"]["net_profit_cents"]))
    items = []

    def tried(fid, params, kind, text_fn, extra):
        try:
            r = run_format(fid, params, batch, fees, pull_entry, runs, seed)
        except ValidationError:
            return
        net, p_loss = r["expected"]["net_profit_cents"], r["sim"]["p_loss"]
        item = {"kind": kind, "format": fid, "label": _spec(fid)["name"], "params": r["params"],
                "expected_cents": net, "per_pack_cents": r["expected"]["profit_per_pack_cents"], "p_loss": p_loss, "p10_cents": r["sim"]["p10_cents"],
                "p90_cents": r["sim"]["p90_cents"]}
        item.update(extra)
        item["text"] = ("Loses less per pack: " if net < 0 else "") + text_fn(item, r) + (f" Expected {fmt_money(net)} (range {fmt_money(item['p10_cents'])} to "
                                        f"{fmt_money(item['p90_cents'])}), {_fmt_pct(p_loss)} chance of a loss.")
        items.append(item)

    for r in ranked:
        fid, params, be = r["format"], dict(r["params"]), r["break_even"]
        if fid == "rip_singles":
            share = be.get("market_share_bps")
            if share is None:
                continue
            new = min(100000, int(math.ceil((share + 500) / 100) * 100))
            old = params["sell_typical_bps"]
            spread_lo, spread_hi = old - params["sell_low_bps"], params["sell_high_bps"] - old
            params.update(sell_typical_bps=new, sell_low_bps=max(0, new - spread_lo),
                          sell_high_bps=min(100000, new + spread_hi))
            tried(fid, params, "share", lambda it, res, o=old, n=new: (
                f"Rip and sell singles at about {n / 100:g}% of market instead of {o / 100:g}%."
                + (" That is more than the cards' market price: unlikely." if n > 10000 else "")),
                {"from_bps": old, "to_bps": new})
            continue
        prefix = _price_prefix(fid)
        price = be.get("price_cents")
        if not prefix or not price:
            continue
        lo_k, ty_k, hi_k = f"{prefix}_low_cents", f"{prefix}_typical_cents", f"{prefix}_high_cents"
        old = params[ty_k]
        new = max(_round_up(price * 1.1), price + 1)
        if new <= old:
            continue
        params.update({ty_k: new, lo_k: max(1, int(params[lo_k] * new / old + 0.5)),
                       hi_k: min(MAX_CENTS, max(new, int(params[hi_k] * new / old + 0.5)))})
        unit = _spec(fid)["unit"]
        tried(fid, params, "price", lambda it, res, o=old, n=new, u=unit, lab=r["label"]: (
            f"{lab} at about {fmt_money(n)} {u} instead of {fmt_money(o)} (+{(n - o) * 100 / o:.0f}%). "
            "Only works if buyers really pay that."), {"from_cents": old, "to_cents": new})

    sealed = (suggest_params or {}).get("sell_sealed")
    if "sell_sealed" not in params_by_format and sealed is not None:
        tried("sell_sealed", dict(sealed), "format", lambda it, res: (
            f"A different format: sell {_units(it['params']['boxes'], res['stats']['sealed_unit'])} sealed at about "
            f"{fmt_money(it['params']['box_price_typical_cents'])}{' each' if it['params']['boxes'] != 1 else ''} "
            "(no ripping, no pull luck)."), {})

    good = sorted([i for i in items if i["expected_cents"] >= 0],
                  key=lambda i: (i["kind"] != "format", i.get("to_cents", 0) / max(1, i.get("from_cents", 1))
                                 if i["kind"] == "price" else 0, -i["expected_cents"]))
    other = sorted([i for i in items if i["expected_cents"] < 0 and i["per_pack_cents"] > per_pack(least)],
                   key=lambda i: -i["per_pack_cents"])
    least_words = (f"{least['label']} ({fmt_money(per_pack(least))} a pack, "
                   f"{fmt_money(least['expected']['net_profit_cents'])} in all)")
    if good:
        note = (f"Every format you picked loses money at these prices; the smallest loss is {least_words}. These changes "
                "would stop the loss on average (still estimates):")
    else:
        note = (f"Every format you picked loses money at these prices, and none of the changes below fixes it. The "
                f"smallest loss is {least_words}. You can also keep the product sealed for now: prices change after a "
                "release, up or down.")
    return {"all_lose": True, "least_loss": least["format"], "note": note, "items": (good + other)[:5]}


_PREP = {
    "single_packs": _prep_single,
    "rtyh_one_price": _prep_rtyh_one,
    "rtyh_per_pack": _prep_rtyh_pack,
    "pack_break": _prep_pack_break,
    "type_break": _prep_type_break,
    "giveaway_plan": _prep_giveaway_plan,
    "rip_singles": _prep_rip_singles,
    "sell_sealed": _prep_sell_sealed,
    "bundles": _prep_bundles,
}


def _not_allowed(spec):
    return {"format": spec["id"], "allowed": False, "label": spec["name"], "params": {},
            "rule": spec["rule"], "rule_source": spec["rule_source"],
            "expected": None, "exact": None, "break_even": None, "sim": None, "stats": {},
            "warnings": [], "summary": f"{spec['name']}: not allowed on Whatnot, so there is no "
                                       f"calculator. {spec['rule']}"}


def run_format(format_id, params, batch, fees, pull_entry=None, runs=DEFAULT_RUNS, seed=DEFAULT_SEED):
    """Work out one rip format for one batch. Returns the Result dict of CONTRACT.md 1.6."""
    spec = _spec(format_id)
    if not spec["allowed"]:
        return _not_allowed(spec)
    f = _fees(fees)
    runs = _count(runs, "Simulated shows", "runs", minimum=1, maximum=MAX_RUNS)
    seed = _whole(seed, "The seed", "seed")
    ctx = _batch_ctx(batch)
    out = _clean(spec, params)
    warnings = []
    prep = _PREP[format_id](out, ctx, f, pull_entry, warnings)
    profits, m, be_price = _run_sim(prep["sim"], f, runs, seed, prep["typical"])
    stats = prep["stats"](runs)

    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
    fee_parts = {"commission_cents": rc(m["commission"]), "processing_cents": rc(m["processing"]),
                 "fee_tax_cents": rc(m["fee_tax"])}
    fee_parts["total_cents"] = sum(fee_parts.values())
    costs = {"product_cents": rc(m["product"]), "shipping_cents": rc(m["shipping"]),
             "supplies_cents": rc(m["supplies"]), "giveaways_cents": rc(m["giveaways"]),
             "promo_cents": rc(m["promo"]), "refunds_cents": rc(m["refunds"])}
    costs["total_cents"] = sum(costs.values())
    money_in, kept = rc(m["money"]), rc(m["kept"])
    net = money_in - fee_parts["total_cents"] - costs["total_cents"] + kept
    used = m["packs_used"]
    expected = {
        "money_in_cents": money_in, "fees": fee_parts, "costs": costs, "kept_value_cents": kept,
        "net_profit_cents": net,
        "profit_per_pack_cents": rc(net / used) if used > 0 else 0,
        "margin_bps": rc(net * 10000 / money_in) if money_in > 0 else 0,
        "packs_used": _r(used, 2),
    }
    ordered = sorted(profits)
    avg = sum(profits) / runs
    sd = math.sqrt(sum((v - avg) ** 2 for v in profits) / (runs - 1)) if runs > 1 else 0.0
    sim = {
        "runs": runs, "seed": seed, "sd_cents": _r(sd, 2),
        "p_loss": _r(sum(1 for v in profits if v < 0) / runs),
        "p10_cents": _percentile(ordered, 0.10), "p50_cents": _percentile(ordered, 0.50),
        "p90_cents": _percentile(ordered, 0.90),
        "min_cents": ordered[0], "max_cents": ordered[-1], "mean_cents": net,
        "histogram": _histogram(profits),
    }
    unit = spec["unit"]
    if be_price is None:
        note = ("A giveaway has no sale price, so there is no break-even." if format_id == "giveaway_plan"
                else "No price breaks even with these settings (nothing is sold, or the costs can't be "
                     "covered).")
    elif be_price <= 1:
        note = "Even at $0.01 the average show is not a loss."
    else:
        note = (f"The lowest typical price {unit} at which the average simulated show is not a loss "
                f"(low and high prices move with it). Found on {min(BREAK_EVEN_RUNS, runs):,} simulated "
                "shows.")
    break_even = {"price_cents": be_price, "unit": unit, "note": note}
    if prep.get("break_even"):              # formats with no single sale price say it their own way
        break_even = prep["break_even"]()

    name = f"{spec['name']}, {prep['what']} of {ctx['name']}"
    if format_id == "single_packs":
        name = f"{spec['name']} ({'auction' if out['mode'] == 'auction' else 'buy it now'}), " \
               f"{prep['what']} of {ctx['name']}"
    if format_id == "bundles":
        name = f"{spec['name']}, {prep['what']}"
    if format_id == "giveaway_plan":
        summary = (f"Giveaways, {prep['what']}: expected cost {fmt_money(-net)} "
                   f"(range {fmt_money(-sim['p90_cents'])} to {fmt_money(-sim['p10_cents'])}). "
                   "Whatnot charges no fees on giveaways; you pay the prize and the label. "
                   "This is an estimate.")
    else:
        be_words = f"break-even {fmt_money(be_price)} {unit}" if be_price else "no break-even price"
        if break_even.get("market_share_bps") is not None:
            be_words = f"break-even when singles sell for {break_even['market_share_bps'] / 100:g}% of market"
        elif prep.get("break_even"):
            be_words = "no break-even"
        summary = (f"{name} at {prep['price_words']}: expected profit {fmt_money(net)} "
                   f"(range {fmt_money(sim['p10_cents'])} to {fmt_money(sim['p90_cents'])}), "
                   f"{_fmt_pct(sim['p_loss'])} chance of a loss, {be_words}. "
                   f"Whatnot fees {fmt_money(fee_parts['total_cents'])} of {fmt_money(money_in)} sold. "
                   f"This is an estimate from {runs:,} simulated shows.")
    result = {"format": format_id, "allowed": True, "label": spec["name"], "params": out,
              "expected": expected, "exact": prep["exact"](), "break_even": break_even, "sim": sim,
              "stats": stats, "warnings": warnings, "summary": summary}
    if format_id in ("pack_break", "type_break"):
        result["guide"] = _break_guide(format_id, out, ctx, f, be_price, net)
    return result


def compare(batch, fees, pull_entry=None, params_by_format=None, runs=DEFAULT_RUNS, seed=DEFAULT_SEED,
            suggest_params=None):
    """Run several formats on the same batch. A format that can't run carries its reason in "error".

    When every format loses, "suggestions" lists changes that were worked out the same way (a higher price, a
    higher share for singles, selling sealed with suggest_params["sell_sealed"]); otherwise it is None."""
    if params_by_format is not None and not isinstance(params_by_format, dict):
        raise ValidationError("The settings to compare are not readable.", "params_by_format")
    if params_by_format:
        ids = list(params_by_format)
    else:
        params_by_format = {}
        ids = [s["id"] for s in _formats() if s["id"] != "giveaway_plan"]
    _batch_ctx(batch)                     # a bad batch is one clear error, not one per format
    results = []
    for fid in ids:
        spec = _spec(fid)
        try:
            results.append(run_format(fid, params_by_format.get(fid) or {}, batch, fees, pull_entry, runs,
                                      seed))
        except ValidationError as e:
            results.append({"format": fid, "allowed": True, "label": spec["name"], "error": str(e),
                            "error_field": e.field})
    ranked = [r for r in results if r.get("allowed") and "error" not in r and r["format"] != "giveaway_plan"]
    best = max(ranked, key=lambda r: r["expected"]["net_profit_cents"], default=None)
    safest = min(ranked, key=lambda r: (r["sim"]["p_loss"], -r["sim"]["p10_cents"]), default=None)
    return {"results": results, "best_expected": best["format"] if best else None,
            "lowest_risk": safest["format"] if safest else None,
            "suggestions": _suggestions(batch, fees, pull_entry, params_by_format, results, runs, seed,
                                        suggest_params)}


# --------------------------------------------------------------------------- format finder

FIND_RUNS = 2000
FIND_MAX_ITEMS = 6


def _trio(base_cents, share_bps, lo_bps, hi_bps):
    """(low, typical, high) around base x share: 20 points either side, never outside lo..hi of the base."""
    ty = max(1, int(base_cents * share_bps / 10000 + 0.5))
    low = max(1, min(ty, int(base_cents * max(lo_bps, share_bps - 2000) / 10000 + 0.5)))
    high = max(ty, int(base_cents * min(hi_bps, share_bps + 2000) / 10000 + 0.5))
    return low, ty, high


def find_formats(batch, fees, pull_entry=None, market=None, runs=FIND_RUNS, seed=DEFAULT_SEED):
    """Try many ways to sell this batch at realistic prices and rank them by profit per pack.

    market = {"pack_cents": market price of one pack or None, "box_cents": of one box or None,
              "others": {batch_id: market price per pack or None}} (the owner's other batches are
    batch["mix_batches"]). Prices never go above the high starting guess (150% of the market price per pack by
    default); without a market price the cost per pack stands in, and the result says so. Every idea is a normal
    run_format, so "Try it on Plan" gives the same answer with more simulated shows."""
    market = market or {}
    ctx = _batch_ctx(batch)
    if ctx["available"] < 1:
        raise ValidationError("This batch has no packs left.", "batch_id")
    lo, ty, hi, _label = _price_guess()
    m = market.get("pack_cents")
    known = isinstance(m, int) and m > 0
    base = m if known else ctx["cpp"]
    avail = ctx["available"]
    ppb = (pull_entry or {}).get("packs_per_box")
    ppb = ppb if isinstance(ppb, int) and not isinstance(ppb, bool) and ppb >= 2 else (ctx["packs_per_unit"] or 24)
    pct_words = lambda s: f"{s / 100:g}% of {'market' if known else 'your cost'}"  # noqa: E731
    cands = []

    def add(fid, params, words):
        cands.append((fid, params, words))

    shares = sorted({lo, (lo + ty) // 2, ty, hi})
    for s in shares:
        low, typ, high = _trio(base, s, lo, hi)
        add("single_packs", {"mode": "auction", "price_low_cents": low, "price_typical_cents": typ,
                             "price_high_cents": high},
            f"Single packs by auction at about {fmt_money(typ)} a pack ({pct_words(s)})")
    for k in (2, 3, 5, 10):
        if avail >= 2 * k:
            for s in (ty, hi):
                low, typ, high = _trio(base * k, s, lo, hi)
                add("bundles", {"packs_per_lot": k, "mode": "auction", "lot_price_low_cents": low,
                                "lot_price_typical_cents": typ, "lot_price_high_cents": high},
                    f"Bundles of {k} packs by auction at about {fmt_money(typ)} a lot ({pct_words(s)})")
    slots = min(ppb, avail)
    for s in (lo, ty, hi):
        low, typ, high = _trio(base, s, lo, hi)
        add("pack_break", {"slots": slots, "slot_price_low_cents": low, "slot_price_typical_cents": typ,
                           "slot_price_high_cents": high},
            f"Pack break of {slots} slots at about {fmt_money(typ)} a slot ({pct_words(s)})")
    if (pull_entry or {}).get("singles"):
        for share in (8500, 10000):
            add("rip_singles", {"sell_low_bps": share - 1500, "sell_typical_bps": share,
                                "sell_high_bps": share + 1500},
                f"Rip and sell singles at about {share / 100:g}% of each card's market price")
    box = market.get("box_cents")
    box = box if isinstance(box, int) and box > 0 else None
    if ctx["packs_per_unit"] and ctx["packs_per_unit"] >= 2:
        box_base = box or base * ppb
        for s in (10000, 11000):
            low, typ, high = _trio(box_base, s, 9000, 11000)
            add("sell_sealed", {"box_price_low_cents": low, "box_price_typical_cents": typ,
                                "box_price_high_cents": high},
                f"Sell sealed boxes at about {fmt_money(typ)} a box ({s / 100:g}% of "
                f"{'the box market price' if box else 'a box at ' + ('market' if known else 'your cost')})")
    others = market.get("others") or {}
    for bid, oc in ctx["mix"].items():
        if oc["available"] < 1 or bid == ctx.get("id"):
            continue
        om = others.get(bid)
        o_known = isinstance(om, int) and om > 0
        o_base = om if o_known else oc["cpp"]
        basis_words = ("their market prices" if known and o_known else "your cost" if not known and not o_known
                       else f"the market price of {ctx['name'] if known else oc['name']} and your cost of the other")
        for a, b in ((1, 1), (2, 1), (1, 2)):
            low, typ, high = _trio(base * a + o_base * b, ty, lo, hi)
            add("bundles", {"packs_per_lot": a, "mix": [{"batch_id": bid, "packs": b}], "mode": "auction",
                            "lot_price_low_cents": low, "lot_price_typical_cents": typ, "lot_price_high_cents": high},
                f"Mixed lots of {a} {ctx['name']} + {b} {oc['name']} by auction at about {fmt_money(typ)} a lot "
                f"({ty / 100:g}% of {basis_words})")
            cands[-1][1]["_mix_note"] = (f"Mixing doesn't make a pack worth more: the lot does well or badly with "
                                         f"{oc['name']}, which cost you {fmt_money(int(oc['cpp'] + 0.5))} a pack.")

    items = []
    for fid, params, words in cands:
        mix_note = params.pop("_mix_note", None)
        try:
            r = run_format(fid, params, batch, fees, pull_entry, runs, seed)
        except ValidationError:
            continue
        ex = r["expected"]
        items.append({"format": fid, "label": _spec(fid)["name"], "params": r["params"], "words": words,
                      "expected_cents": ex["net_profit_cents"], "per_pack_cents": ex["profit_per_pack_cents"],
                      "packs_used": ex["packs_used"], "p_loss": r["sim"]["p_loss"],
                      "p10_cents": r["sim"]["p10_cents"], "p90_cents": r["sim"]["p90_cents"],
                      "break_even": r["break_even"], "mix_note": mix_note})
    items.sort(key=lambda i: (-i["per_pack_cents"], -i["expected_cents"]))
    picked, per_format = [], {}
    for it in items:                               # the best of each kind first, at most two of one format
        if per_format.get(it["format"], 0) < 2:
            per_format[it["format"]] = per_format.get(it["format"], 0) + 1
            picked.append(it)
        if len(picked) == FIND_MAX_ITEMS:
            break
    for it in picked:
        it["text"] = (f"{it['words']}: {fmt_money(it['per_pack_cents'])} a pack, {fmt_money(it['expected_cents'])} "
                      f"expected in all (range {fmt_money(it['p10_cents'])} to {fmt_money(it['p90_cents'])}), "
                      f"{_fmt_pct(it['p_loss'])} chance of a loss." + (" " + it["mix_note"] if it["mix_note"] else ""))
    cap = (f"Prices tried: {lo / 100:g}% to {hi / 100:g}% of the market price of a pack ({fmt_money(m)}), the app's "
           "starting-guess range, never more." if known else
           f"No market price is saved for this set, so prices are {lo / 100:g}% to {hi / 100:g}% of your cost per "
           "pack: press Update prices on the Settings tab for real ones.")
    if not picked:
        note = "Nothing could be worked out for this batch."
    elif not known:
        note = (f"Tried {len(items)} ways, but no market price is saved for this set, so every idea assumes buyers "
                f"pay {lo / 100:g}% to {hi / 100:g}% of what you paid, which may be far from what they really pay. "
                "Press Update prices on the Settings tab, then try again.")
    elif picked[0]["per_pack_cents"] >= 0:
        note = (f"Tried {len(items)} ways. The best makes {fmt_money(picked[0]['per_pack_cents'])} a pack on average. "
                "Still estimates: what buyers pay decides it.")
    else:
        note = (f"Tried {len(items)} ways and none reaches break-even at these prices. The closest loses "
                f"{fmt_money(-picked[0]['per_pack_cents'])} a pack. Holding the product may be worth a look (Hold or "
                "sell, below).")
    return {"tried": len(items), "note": note, "price_cap": cap, "items": picked, "market_known": known}


# --------------------------------------------------------------------------- hold or sell

HOLD_HORIZONS = (3, 6, 9, 12)                    # months
HOLD_KIND_WORDS = {"core": "core booster sets",
                   "special": "special sets (Rarity Collection, Battles of Legend, Legendary Duelists and other "
                              "reprint or side sets)"}
HOLD_MIN_TRAIN = 20                              # past cases needed before the backtest makes a call
HOLD_SKILL_BPS = 5500                            # a wait length is trusted only if the backtest was right this often
HOLD_SKILL_CASES = 200                           # ...on at least this many cases
HOLD_UP_BPS = 10500                              # "hold": the middle case at least 5% higher...
HOLD_SURE_BPS = 6000                             # ...and at least 60% of past cases higher
HOLD_DOWN_BPS = 10000                            # "sell": at every trusted wait the middle case is lower...
HOLD_UNSURE_BPS = 5000                           # ...and fewer than half of past cases were higher
HOLD_TESTED = ("Tested on this history and left out because they predicted nothing (no better than a coin "
               "toss): how old the set is, and whether its price rose or fell over the 3 or 6 months before.")


def _month_no(day):
    """'2025-03-14' -> a month number (year x 12 + month), or None."""
    try:
        return int(str(day)[:4]) * 12 + int(str(day)[5:7]) - 1
    except (TypeError, ValueError):
        return None


def _monthly(points):
    """{month number: cents}, the last price seen in each month."""
    by = {}
    for day, cents in points or ():
        m = _month_no(day)
        if m is not None and isinstance(cents, int) and cents > 0:
            by[m] = cents
    return by


def _ratio_stats(ratios):
    n = len(ratios)
    return {"median_bps": int(_percentile(ratios, 0.5) * 10000 + 0.5),
            "low_bps": int(_percentile(ratios, 0.1) * 10000 + 0.5),
            "high_bps": int(_percentile(ratios, 0.9) * 10000 + 0.5),
            "share_up_bps": int(10000 * sum(1 for r in ratios if r > 1.0) / n + 0.5) if n else 0}


def _walk_forward(cases):
    """Backtest that only uses what was known at the time: a case starting in month m is judged from the cases of
    OTHER sets of the same kind whose outcome was known by m. The call is "higher" when most of them were higher.
    Returns {"cases", "right_bps", "said_up", "said_up_right_bps"}; plain_bps = always calling the commoner outcome
    of all kinds together up to then (the same check without knowing the kind)."""
    right = total = said_up = said_up_right = plain_right = 0
    ends = sorted(cases, key=lambda c: c[2] + c[3])          # (si, kind, start month, h, ratio)
    for si, kind, m, h, ratio in cases:
        ups = n = all_ups = all_n = 0
        for sj, kj, mj, hj, rj in ends:
            if mj + hj > m:
                break
            if sj == si:
                continue
            all_n += 1
            all_ups += rj > 1.0
            if kj == kind:
                n += 1
                ups += rj > 1.0
        if n < HOLD_MIN_TRAIN:
            continue
        guess = ups * 2 > n
        total += 1
        right += guess == (ratio > 1.0)
        plain_right += (all_ups * 2 > all_n) == (ratio > 1.0)
        if guess:
            said_up += 1
            said_up_right += ratio > 1.0
    if not total:
        return {"cases": 0}
    return {"cases": total, "right_bps": int(10000 * right / total + 0.5),
            "plain_bps": int(10000 * plain_right / total + 0.5), "said_up": said_up,
            "said_up_right_bps": int(10000 * said_up_right / said_up + 0.5) if said_up else None}


def learn_hold(sets, as_of=None):
    """Learn from past box prices how a sealed booster box's price moved 3, 6, 9 and 12 months later.

    sets: [{"code", "name", "published": "YYYY-MM-DD", "kind": "core" | "special", "points": [("YYYY-MM-DD", cents)]}]
    (monthly TCGCSV market prices, history.series). A case = one set at one month after its release, and its box
    price h months later divided by its price then. The past cases are grouped by kind of set, the one thing that
    predicted anything in this history (HOLD_TESTED). The backtest is walk-forward: every case is judged only from
    cases whose outcome was already known, so it shows how the advice would really have done."""
    clean, cases = [], []
    for s in sets or ():
        pub = _month_no(s.get("published"))
        by = _monthly(s.get("points"))
        kind = s.get("kind") if s.get("kind") in HOLD_KIND_WORDS else "core"
        if pub is None or len(by) < 2:
            continue
        si = len(clean)
        clean.append({"code": s.get("code") or "", "name": s.get("name") or "", "published": s.get("published"),
                      "kind": kind, "months": len(by)})
        for m, price in by.items():
            if m < pub:
                continue                                   # presale prices aren't a guide
            for h in HOLD_HORIZONS:
                later = by.get(m + h)
                if later:
                    cases.append((si, kind, m, h, later / price))
    backtest = {}
    for h in HOLD_HORIZONS:
        bt = _walk_forward([c for c in cases if c[3] == h])
        bt["trusted"] = bool(bt.get("cases", 0) >= HOLD_SKILL_CASES and bt.get("right_bps", 0) >= HOLD_SKILL_BPS)
        backtest[h] = bt
    days = sorted({day for s in sets or () for day, _ in s.get("points") or ()})
    return {"as_of": as_of, "sets": clean, "cases": cases, "case_count": len(cases), "set_count": len(clean),
            "from_day": days[0] if days else None, "to_day": days[-1] if days else None, "backtest": backtest,
            "tested_out": HOLD_TESTED}


def hold_advice(model, code, kind, price_now_cents, today=None, set_name=None, published=None):
    """Hold or sell, for one set: how boxes of the same kind of set moved 3, 6, 9 and 12 months later, and what
    that would make this box worth. A guide from the past, never a promise: every line has its range and count.
    The set's own past is left out of the cases it is judged on. A firm call is made only at wait lengths where
    the walk-forward backtest was right at least HOLD_SKILL_BPS of the time."""
    if not model or not model.get("cases"):
        raise ValidationError("No price history has been learned yet.", "history")
    price = _cents(price_now_cents, "Box price now", "price_now_cents", minimum=1)
    kind = kind if kind in HOLD_KIND_WORDS else "core"
    leave = next((i for i, s in enumerate(model["sets"]) if code and s["code"] == code), None)
    like = HOLD_KIND_WORDS[kind]
    rows = []
    for h in HOLD_HORIZONS:
        found = [(si, r) for si, k, _m, hh, r in model["cases"] if hh == h and k == kind and si != leave]
        ratios = sorted(r for _si, r in found)
        if len(ratios) < HOLD_MIN_TRAIN:
            continue
        sets_n = len({si for si, _r in found})
        st = _ratio_stats(ratios)
        bt = model["backtest"].get(h) or {}
        lo, mid, hi = (int(price * st[k] / 10000 + 0.5) for k in ("low_bps", "median_bps", "high_bps"))
        rows.append(dict(st, months=h, cases=len(ratios), sets=sets_n, trusted=bool(bt.get("trusted")),
                         price_low_cents=lo, price_median_cents=mid, price_high_cents=hi, backtest=bt,
                         text=(f"In {h} months: {fmt_money(mid)} in the middle case (range {fmt_money(lo)} to "
                               f"{fmt_money(hi)}). Higher than now in {_fmt_pct(st['share_up_bps'] / 10000)} of "
                               f"{len(ratios):,} past cases from {sets_n} {like}.")))
    if not rows:
        raise ValidationError("Not enough price history to compare this set with.", "history")
    trusted = [r for r in rows if r["trusted"]]
    good = [r for r in trusted if r["median_bps"] >= HOLD_UP_BPS and r["share_up_bps"] >= HOLD_SURE_BPS]
    if good:
        best = max(good, key=lambda r: (r["median_bps"], -r["months"]))
        verdict = "hold"
        words = (f"Holding about {best['months']} months looks better than selling now: {like} were worth "
                 f"{(best['median_bps'] - 10000) / 100:+.0f}% {best['months']} months later in the middle case, and "
                 f"higher than at the start {_fmt_pct(best['share_up_bps'] / 10000)} of the time.")
    elif trusted and all(r["median_bps"] < HOLD_DOWN_BPS and r["share_up_bps"] < HOLD_UNSURE_BPS for r in trusted):
        best = max(trusted, key=lambda r: r["median_bps"])
        verdict = "sell"
        words = (f"Selling or ripping soon looks better: {like} mostly got cheaper, at every wait from 3 to 12 "
                 f"months. Even the best wait, {best['months']} months, ended at "
                 f"{(best['median_bps'] - 10000) / 100:+.0f}% in the middle case, higher only "
                 f"{_fmt_pct(best['share_up_bps'] / 10000)} of the time.")
    else:
        best = max(trusted or rows, key=lambda r: r["median_bps"])
        verdict = "unclear"
        words = ("No clear answer: " + (f"{like} went up about as often as down, so holding is a coin toss on price."
                                        if trusted else "the price history can't predict this well yet (its check "
                                        "below was right too rarely), so holding is a guess.")
                 + " Selling now frees the money.")
    bt = best["backtest"]
    if bt.get("cases"):
        words += (f" Checked on {bt['cases']:,} past cases, using only prices known at the time, this way of judging "
                  f"was right {_fmt_pct(bt['right_bps'] / 10000)} of the time at {best['months']} months (without "
                  f"the kind of set: {_fmt_pct(bt['plain_bps'] / 10000)}).")
    words += " Past prices are a guide, not a promise: a reprint or a ban list can move a set either way."
    age = None
    if published and _month_no(today or model.get("as_of") or "") is not None and _month_no(published) is not None:
        age = max(0, _month_no(today or model.get("as_of")) - _month_no(published))
    return {"verdict": verdict, "best_months": best["months"], "text": words, "rows": rows, "kind": kind,
            "kind_words": like, "age_months": age, "price_now_cents": price, "set_name": set_name,
            "set_in_history": leave is not None, "tested_out": model.get("tested_out"),
            "history": {"sets": model["set_count"], "cases": model["case_count"], "from": model["from_day"],
                        "to": model["to_day"]}}


# --------------------------------------------------------------------------- pulls (cards already ripped)

PULLS_DEFAULTS = {"sell_low_bps": 7000, "sell_typical_bps": 8500, "sell_high_bps": 10000, "min_single_cents": 100,
                  "bulk_cents": 0, "cards_per_buyer": 1}


def pulls_settings(raw=None):
    """The Pulls tab's settings, checked; missing ones take PULLS_DEFAULTS (the same guesses as Rip and sell singles)."""
    raw = raw if isinstance(raw, dict) else {}
    out = {}
    for k, default in PULLS_DEFAULTS.items():
        v = raw.get(k, default)
        if v is None or v == "":
            v = default
        if k.endswith("_bps"):
            out[k] = _bps(v, "Sale price (share of market)", k)
        elif k == "cards_per_buyer":
            out[k] = _count(v, "Cards per buyer", k, minimum=1, maximum=1000)
        else:
            out[k] = _cents(v, "Price", k)
    if not out["sell_low_bps"] <= out["sell_typical_bps"] <= out["sell_high_bps"]:
        raise ValidationError("The low, typical and high sale shares must go up in that order.", "sell_typical_bps")
    return out


def pulls_value(rows, fees, settings=None):
    """What the cards you pulled would bring, sold one by one on Whatnot.

    rows: [{"qty", "market_cents" (or None), "own_price_cents" (or None: your own sale price per card),
            "bulk": bool (a bulk counter, valued at the bulk price)}].
    A card sells at its own price, else at a share of its market price (low / typical / high). A card whose typical
    sale price is under the cutoff goes to bulk. Whatnot's fees are worked out per card (averaged over a buyer's first
    order, which carries the shipping charge, and the later ones); your shipping label and supplies are shared by the
    cards in one shipment. Returns {"rows": [...per row...], "totals": {...}}; money in whole cents."""
    f = _fees(fees)
    s = pulls_settings(settings)
    per_buyer = s["cards_per_buyer"]
    ship_each = (f.seller_shipping_cents + f.supplies_cents) / per_buyer
    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
    keys = ("sell_low_bps", "sell_typical_bps", "sell_high_bps")
    tot = {"cards": 0, "sold_cards": 0, "bulk_cards": 0, "unpriced_cards": 0, "market_cents": 0, "sale_cents": 0,
           "fees_cents": 0, "shipping_cents": 0, "bulk_value_cents": 0,
           "net_low_cents": 0, "net_cents": 0, "net_high_cents": 0}
    out = []
    for r in rows or ():
        qty = _count(r.get("qty"), "Quantity", "qty", minimum=0, maximum=1_000_000)
        market = r.get("market_cents")
        market = market if isinstance(market, int) and not isinstance(market, bool) and market > 0 else None
        own = r.get("own_price_cents")
        own = own if isinstance(own, int) and not isinstance(own, bool) and own > 0 else None
        row = {"qty": qty, "market_cents": market, "own_price_cents": own}
        tot["cards"] += qty
        if market:
            tot["market_cents"] += qty * market
        if r.get("bulk"):
            row.update(kind="bulk", price_cents=s["bulk_cents"], net_each_cents=s["bulk_cents"],
                       net_cents=qty * s["bulk_cents"])
            tot["bulk_cards"] += qty
            tot["bulk_value_cents"] += qty * s["bulk_cents"]
            for k in ("net_low_cents", "net_cents", "net_high_cents"):
                tot[k] += qty * s["bulk_cents"]
            out.append(row)
            continue
        if own is None and market is None:
            row.update(kind="unpriced", price_cents=None, net_each_cents=None, net_cents=None)
            tot["unpriced_cards"] += qty
            out.append(row)
            continue
        prices_ = [own] * 3 if own else [max(1, rc(market * s[k] / 10000)) for k in keys]
        if prices_[1] < s["min_single_cents"]:
            row.update(kind="to_bulk", price_cents=prices_[1], net_each_cents=s["bulk_cents"],
                       net_cents=qty * s["bulk_cents"])
            tot["bulk_cards"] += qty
            tot["bulk_value_cents"] += qty * s["bulk_cents"]
            for k in ("net_low_cents", "net_cents", "net_high_cents"):
                tot[k] += qty * s["bulk_cents"]
            out.append(row)
            continue
        nets = []
        for price in prices_:
            fee = _avg_order_fees(price, f, per_buyer)
            nets.append((rc(qty * fee), rc(qty * ship_each), qty * price - rc(qty * fee) - rc(qty * ship_each)))
        fee_c, ship_c, net_c = nets[1]
        row.update(kind="single", price_cents=prices_[1], fees_cents=fee_c, shipping_cents=ship_c, net_cents=net_c,
                   net_each_cents=rc(net_c / qty) if qty else rc(prices_[1] - _avg_order_fees(prices_[1], f, per_buyer)
                                                                - ship_each),
                   net_low_cents=nets[0][2], net_high_cents=nets[2][2], source="yours" if own else "market")
        tot["sold_cards"] += qty
        tot["sale_cents"] += qty * prices_[1]
        tot["fees_cents"] += fee_c
        tot["shipping_cents"] += ship_c
        tot["net_low_cents"] += nets[0][2]
        tot["net_cents"] += net_c
        tot["net_high_cents"] += nets[2][2]
        out.append(row)
    return {"rows": out, "totals": tot, "settings": s}


def pull_sale(qty, price_cents, fees, settings=None, whatnot=True):
    """One sale of pulled cards: qty copies at price_cents each. Sold on Whatnot, its fees come off (per card, as in
    pulls_value, with the shipping label and supplies shared by cards_per_buyer); sold elsewhere (a bulk buyer, a
    shop), nothing comes off. -> {"qty", "price_cents", "gross_cents", "fees_cents", "shipping_cents", "net_cents"}."""
    f = _fees(fees)
    s = pulls_settings(settings)
    qty = _count(qty, "How many", "qty", minimum=1, maximum=1_000_000)
    price = _cents(price_cents, "Price each", "price_cents")
    fees_c = ship_c = 0
    if whatnot and price > 0:
        rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
        fees_c = rc(qty * _avg_order_fees(price, f, s["cards_per_buyer"]))
        ship_c = rc(qty * (f.seller_shipping_cents + f.supplies_cents) / s["cards_per_buyer"])
    return {"qty": qty, "price_cents": price, "gross_cents": qty * price, "fees_cents": fees_c,
            "shipping_cents": ship_c, "net_cents": qty * price - fees_c - ship_c}


def packs_cost(total_cost_cents, packs_total, packs_opened):
    """What packs_opened packs of a batch cost: the batch's whole cost shared evenly over its packs (whole cents)."""
    total = _cents(total_cost_cents, "What the batch cost", "total_cost_cents")
    packs = _count(packs_total, "Packs in the batch", "packs_total", minimum=1)
    opened = _count(packs_opened, "Packs opened", "packs", minimum=1, maximum=packs)
    return (2 * total * opened + packs) // (2 * packs)


def pulls_compare(paid_cents, sold_net_cents, held_totals):
    """What you paid against what came in: money from cards already sold (after fees) plus what the cards you still
    hold would bring (pulls_value totals: low / typical / high). -> results low / typical / high (negative = a loss),
    the share of the cost already back, and what the cards still held must bring to break even."""
    paid = _cents(paid_cents, "What you paid", "paid_cents")
    sold = int(sold_net_cents or 0)
    held = held_totals or {}
    h_low, h_typ, h_high = (int(held.get(k) or 0) for k in ("net_low_cents", "net_cents", "net_high_cents"))
    still = max(0, paid - sold)
    out = {"paid_cents": paid, "sold_cents": sold, "held_low_cents": h_low, "held_cents": h_typ,
           "held_high_cents": h_high, "result_low_cents": sold + h_low - paid, "result_cents": sold + h_typ - paid,
           "result_high_cents": sold + h_high - paid, "result_so_far_cents": sold - paid,
           "back_bps": int(10000 * sold / paid + 0.5) if paid else None, "still_needed_cents": still}
    if still == 0:
        out["text"] = f"Paid back: your sales already brought {fmt_money(sold - paid)} more than the packs cost."
    elif h_typ >= still:
        out["text"] = (f"{fmt_money(still)} still to make back. The cards you still hold would bring about "
                       f"{fmt_money(h_typ)}, so you'd end about {fmt_money(sold + h_typ - paid)} up if they sell "
                       f"(range {fmt_money(sold + h_low - paid)} to {fmt_money(sold + h_high - paid)}).")
    else:
        out["text"] = (f"{fmt_money(still)} still to make back, and the cards you still hold would bring only about "
                       f"{fmt_money(h_typ)}: about {fmt_money(sold + h_typ - paid)} in the end (range "
                       f"{fmt_money(sold + h_low - paid)} to {fmt_money(sold + h_high - paid)}).")
    return out


# --------------------------------------------------------------------------- surprise sets
SURPRISE_POLICY_URL = "https://help.whatnot.com/hc/en-us/articles/34107510260237-Surprise-Sets-Policy"
SURPRISE_MAX_ROWS = 200           # different items in one set
SURPRISE_MAX_PULLS = 2000         # pulls (listings) in one set
SURPRISE_RUNS = 2000
SURPRISE_SHARES = (2500, 5000, 7500)     # "if only this share of the pulls sells"
SURPRISE_DEFAULTS = {"target_bps": 3000, "pulls_per_buyer": 1.0}
SURPRISE_RULES = [
    "Pick Surprise Sets as the show's main selling format.",
    "Put the full checklist in the listing: every item with its brand, name, condition and how many.",
    "One listing per item: sell exactly as many pulls as there are items in the set.",
    "Never say the floor, the ceiling or the average value of the set, and don't call anything a prize.",
    "One kind of item per set (Yu-Gi-Oh! only). Your own sealed repacks don't count as sealed product.",
    "No wheels or machines to pick the item. Everything stays on screen and is shown in the same show.",
]
WHEEL_NOTE = ("Wheel games are not allowed on Whatnot, physical or digital, weighted or not (Gambling and "
              "Purchase-Based Prize Policy, Card Breaks Policy, read 2026-12-03), so YGOMath doesn't price them. "
              "A Surprise Set does the same job inside the rules.")


def surprise_settings(raw=None):
    s = dict(SURPRISE_DEFAULTS)
    for k, v in (raw or {}).items():
        if k in s and v is not None:
            s[k] = v
    t = s["target_bps"]
    if isinstance(t, bool) or not isinstance(t, int) or not 0 <= t <= 100_000:
        raise ValidationError("Profit you want must be between 0% and 1000% of what the set cost.", "target_bps")
    s["pulls_per_buyer"] = _decimal(s["pulls_per_buyer"], "Pulls per buyer", "pulls_per_buyer")
    return s


def surprise_items(items):
    if not isinstance(items, (list, tuple)):
        raise ValidationError("The set's items must be a list.", "items")
    if len(items) > SURPRISE_MAX_ROWS:
        raise ValidationError(f"A set can hold {SURPRISE_MAX_ROWS} different items at most.", "items")
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            raise ValidationError("Each item needs a name, how many and what you paid.", "items")
        name = it.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValidationError(f"Item {i + 1} needs a name.", "items")
        name = " ".join(name.split())[:120]
        qty = _count(it.get("qty", 1), f"How many of {name}", "items", minimum=1, maximum=SURPRISE_MAX_PULLS)
        paid = _cents(it.get("paid_cents"), f"What you paid for {name}", "items")
        market = it.get("market_cents")
        market = None if market is None else _cents(market, f"Market value of {name}", "items")
        out.append({"name": name, "qty": qty, "paid_cents": paid, "market_cents": market})
    if sum(x["qty"] for x in out) > SURPRISE_MAX_PULLS:
        raise ValidationError(f"A set can hold {SURPRISE_MAX_PULLS:,} pulls at most.", "items")
    return out


def surprise_set(items, fees, price_cents=None, settings=None, runs=SURPRISE_RUNS, seed=DEFAULT_SEED):
    """Price a Surprise Set (a pool of items handed out at random, one listing per item, every pull the same price)
    from what its items cost you.

    items: [{"name", "qty", "paid_cents" (each), "market_cents" (each, or None)}]. price_cents: the price per pull to
    work the numbers at; None = the lowest price that reaches the profit you want (settings["target_bps"] of the
    set's cost), rounded up to a whole dollar. Whatnot's fees are per pull, averaged over a buyer's first order (it
    carries the shipping charge) and the later ones; your label and supplies are shared by the pulls of one buyer.

    Sold out, the result is exact: every item leaves, so luck plays no part. When only part of the set sells, which
    items left is random: `partial` gives the middle result, the range 9 times in 10, and the chance of a loss
    against the cost of the items that left (the rest are still yours).
    """
    f = _fees(fees)
    s = surprise_settings(settings)
    rows = surprise_items(items)
    n = sum(x["qty"] for x in rows)
    cost = sum(x["qty"] * x["paid_cents"] for x in rows)
    out = {"pulls": n, "cost_cents": cost, "settings": s, "rules": list(SURPRISE_RULES),
           "policy_url": SURPRISE_POLICY_URL, "wheel_note": WHEEL_NOTE, "warnings": []}
    if n == 0:
        out.update({"items": [], "price_cents": None, "text": "Add what goes in the set to see a price."})
        return out
    per_buyer = s["pulls_per_buyer"]
    ship_each = (f.seller_shipping_cents + f.supplies_cents) / per_buyer
    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731

    def net_each(price):                 # what one pull leaves you, before the item's cost (not rounded)
        return price - _avg_order_fees(price, f, per_buyer) - ship_each

    def profit_at(price):                # the whole set sold
        return rc(n * net_each(price)) - cost

    def lowest_price(goal):
        """Lowest price per pull whose sold-out profit reaches goal. Fees are rounded one by one, so the take can dip
        a cent as the price rises: after bisection the cents just below are checked too."""
        if profit_at(1) >= goal:
            return 1
        hi = 100
        while profit_at(hi) < goal:
            hi *= 2
            if hi > MAX_CENTS:
                return None
        lo = 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if profit_at(mid) >= goal:
                hi = mid
            else:
                lo = mid
        best = hi
        for q in range(hi - 2, max(1, hi - 1 - BREAK_EVEN_SCAN_MAX) - 1, -1):
            if profit_at(q) >= goal:
                best = q
        return best

    goal = rc(cost * s["target_bps"] / 10000)
    be = lowest_price(0)
    target = lowest_price(goal)
    out["break_even_cents"] = be
    out["target_cents"] = target
    out["target_profit_cents"] = goal
    suggested = _round_up(target, 100) if target is not None else None
    out["suggested_cents"] = suggested
    if price_cents is None:
        price, out["price_from"] = suggested, "suggested"
    else:
        price, out["price_from"] = _cents(price_cents, "Price per pull", "price_cents", minimum=1), "yours"
    out["price_cents"] = price
    if price is None:
        out["text"] = "No price up to $1,000,000 a pull covers this set. Check the costs."
        out["items"] = []
        return out

    net = net_each(price)
    fees_each = _avg_order_fees(price, f, per_buyer)
    profit = profit_at(price)
    out["per_pull"] = {"price_cents": price, "fees_cents": rc(fees_each), "shipping_cents": rc(ship_each),
                       "net_cents": rc(net), "cost_cents": rc(cost / n), "profit_cents": rc(net - cost / n)}
    out["sold_out"] = {"sales_cents": n * price, "fees_cents": rc(n * fees_each), "shipping_cents": rc(n * ship_each),
                       "cost_cents": cost, "profit_cents": profit,
                       "profit_bps": int(math.floor(10000 * profit / cost + 0.5)) if cost else None}
    out["pulls_to_cover"] = (min(n, int(math.ceil(cost / net))) if net > 0 and net * n >= cost else None)

    # each item: your result when it is the one pulled, and (for your eyes only) what the buyer got for the price
    known = [x for x in rows if x["market_cents"] is not None]
    items_out = []
    for x in rows:
        m = x["market_cents"]
        items_out.append({**x, "chance_bps": int(math.floor(10000 * x["qty"] / n + 0.5)),
                          "result_cents": rc(net) - x["paid_cents"],
                          "buyer_bps": None if m is None else int(math.floor(10000 * m / price + 0.5))})
    out["items"] = items_out
    known_n = sum(x["qty"] for x in known)
    private = {"market_known_pulls": known_n, "market_cents": None}
    if known_n:
        mk = sum(x["qty"] * x["market_cents"] for x in known)
        under = sum(x["qty"] for x in known if x["market_cents"] < price)
        private.update({"market_cents": mk, "average_cents": rc(mk / known_n),
                        "lowest_cents": min(x["market_cents"] for x in known),
                        "highest_cents": max(x["market_cents"] for x in known),
                        "under_price_pulls": under,
                        "under_price_bps": int(math.floor(10000 * under / known_n + 0.5)),
                        "sales_vs_market_bps": (int(math.floor(10000 * known_n * price / mk + 0.5)) if mk else None)})
    out["private"] = private

    # only part of the set sells: which items left is luck
    pool = [x["paid_cents"] for x in rows for _ in range(x["qty"])]
    rng = random.Random(seed)
    runs = max(100, min(int(runs), SURPRISE_RUNS))
    partial = []
    for share in SURPRISE_SHARES:
        k = max(1, min(n - 1, rc(n * share / 10000)))
        if n < 2 or any(q["pulls"] == k for q in partial):
            continue
        take = rc(k * net)
        results = sorted(take - sum(rng.sample(pool, k)) for _ in range(runs))
        partial.append({"share_bps": share, "pulls": k, "take_cents": take,
                        "p5_cents": _percentile(results, 0.05), "p50_cents": _percentile(results, 0.50),
                        "p95_cents": _percentile(results, 0.95),
                        "loss_bps": int(math.floor(10000 * sum(1 for r in results if r < 0) / runs + 0.5)),
                        "cash_vs_set_cents": take - cost})
    out["partial"] = partial

    w = out["warnings"]
    if be is not None and price < be:
        w.append(f"At {fmt_money(price)} a pull the set loses {fmt_money(-profit)} even sold out. It needs "
                 f"{fmt_money(be)} a pull to break even.")
    if len(known) < len(rows):
        w.append("Some items have no market value typed in, so the buyer's side of the numbers leaves them out.")
    if known_n and private["under_price_bps"] >= 7000:
        w.append(f"{private['under_price_pulls']} of {known_n} pulls hand the buyer something worth less than the "
                 "price. Buyers notice when most pulls are a letdown: add value or lower the price.")
    if price < 300:
        w.append("Cheap pulls lose a big share to Whatnot's fixed fee on every order "
                 f"({fmt_money(rc(fees_each))} of each {fmt_money(price)}).")
    if profit >= 0:
        out["text"] = (f"At {fmt_money(price)} a pull, selling all {n:,} pulls brings {fmt_money(profit)} over the "
                       f"{fmt_money(cost)} the set cost you, after Whatnot's fees. That part is exact: every item "
                       "leaves, so luck plays no part. The risk is pulls that don't sell.")
    else:
        out["text"] = (f"At {fmt_money(price)} a pull, selling all {n:,} pulls leaves you {fmt_money(-profit)} short "
                       f"of the {fmt_money(cost)} the set cost you, after Whatnot's fees.")
    return out


SURPRISE_MIX_GOALS = (0, 1500, 3000, 5000)       # profit levels the builder works a rate out for


def surprise_mix(price_cents, top, filler, fees, settings=None, top_qty=1):
    """How many fillers (packs) a Surprise Set needs per big item (a box) so that, sold out at price_cents a pull, it
    breaks even or reaches a profit level. price_cents is the price every pull sells for; with an auction it is the
    starting price, so the result is the worst sold-out case (bids above it are extra).

    top / filler: {"name", "paid_cents", "market_cents" (optional)}. Every filler pull has to leave something after
    its own cost, or no number of fillers can ever pay for the big item: then `possible` is False and
    `min_price_cents` is the lowest price at which a filler pull pays for itself.
    -> {"possible", "price_cents", "net_cents", "filler_margin_cents", "min_price_cents", "options": [{"goal_bps",
    "fillers", "pulls", "odds" (pulls per big item), "cost_cents", "profit_cents", "profit_bps", "pulls_to_cover",
    "items"}], "text"}."""
    f = _fees(fees)
    s = surprise_settings(settings)
    price = _cents(price_cents, "Starting price", "price_cents", minimum=1)
    t = _count(top_qty, "How many big items", "top_qty", minimum=1, maximum=50)
    tp, fl = surprise_items([dict(top, qty=1), dict(filler, qty=1)])
    per_buyer = s["pulls_per_buyer"]
    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
    net = price - _avg_order_fees(price, f, per_buyer) - (f.seller_shipping_cents + f.supplies_cents) / per_buyer
    margin = net - fl["paid_cents"]

    def fits(price_try):
        return (price_try - _avg_order_fees(price_try, f, per_buyer)
                - (f.seller_shipping_cents + f.supplies_cents) / per_buyer) > fl["paid_cents"]
    lo, hi = 1, max(100, price)
    while not fits(hi) and hi < MAX_CENTS:
        hi *= 2
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if fits(mid) else (mid, hi)
    min_price = hi if fits(hi) else None
    out = {"price_cents": price, "net_cents": rc(net), "filler_margin_cents": rc(margin), "min_price_cents": min_price,
           "top": tp, "filler": fl, "top_qty": t, "options": [], "possible": margin > 0}
    if margin <= 0:
        out["text"] = (f"At {fmt_money(price)} a pull you keep {fmt_money(rc(net))} after Whatnot's fees, and a "
                       f"{fl['name']} cost you {fmt_money(fl['paid_cents'])}: every filler pull loses money, so no "
                       f"number of them can pay for the {tp['name']}. "
                       + (f"Start at {fmt_money(min_price)} or more, or use a cheaper filler." if min_price else
                          "Use a cheaper filler."))
        return out
    goals = sorted(set(SURPRISE_MIX_GOALS) | {s["target_bps"]})
    for g in goals:
        k = 1 + g / 10000
        den = net - fl["paid_cents"] * k
        if den <= 0:
            out["options"].append({"goal_bps": g, "fillers": None})
            continue
        n = max(1, int(math.ceil(t * (tp["paid_cents"] * k - net) / den)))
        opt = None
        while n + t <= SURPRISE_MAX_PULLS:           # the exact, rounded sold-out profit has the last word
            cost = n * fl["paid_cents"] + t * tp["paid_cents"]
            profit = rc((n + t) * net) - cost
            if profit >= rc(cost * g / 10000):
                opt = {"goal_bps": g, "fillers": n, "pulls": n + t, "odds": _r((n + t) / t, 1), "cost_cents": cost,
                       "profit_cents": profit,
                       "profit_bps": int(math.floor(10000 * profit / cost + 0.5)) if cost else None,
                       "pulls_to_cover": min(n + t, int(math.ceil(cost / net))),
                       "items": [dict(tp, qty=t), dict(fl, qty=n)]}
                break
            n += 1
        out["options"].append(opt or {"goal_bps": g, "fillers": None})
    be = next((o for o in out["options"] if o["goal_bps"] == 0 and o.get("fillers")), None)
    want = next((o for o in out["options"] if o["goal_bps"] == s["target_bps"] and o.get("fillers")), None)
    words = lambda o: f"{o['fillers']:,} {fl['name']} to {t} {tp['name']}"  # noqa: E731
    if be is None:
        out["possible"] = False
        out["text"] = f"A set of {SURPRISE_MAX_PULLS:,} pulls is not enough at {fmt_money(price)}. Raise the price."
    else:
        out["text"] = (f"At {fmt_money(price)} a pull, {words(be)} breaks even sold out"
                       + (f"; {words(want)} makes {fmt_money(want['profit_cents'])} "
                          f"({_fmt_whole_pct(want['profit_bps'])} of cost)." if want and want is not be else ".")
                       + f" Each {fl['name']} pull leaves {fmt_money(rc(margin))} towards the {tp['name']}. "
                       "Sold out it is exact; the risk is the big item leaving early in a set that doesn't sell out.")
    return out


def _fmt_whole_pct(bps):
    return f"{int(math.floor(bps / 100 + 0.5))}%"


# --------------------------------------------------------------------------- live + history

def live_summary(events, fees, cost_per_pack_cents, prediction=None):
    """Running totals of a live session from its events, with the fee rates saved for that session."""
    f = _fees(fees)
    if not _is_number(cost_per_pack_cents) or cost_per_pack_cents < 0:
        raise ValidationError("Cost per pack can't be negative.", "cost_per_pack_cents")
    if not isinstance(events, (list, tuple)):
        raise ValidationError("The session's events are not readable.", "events")
    money = fee_total = packs = hits = orders = shipments = kept = 0
    giveaways = promo = refunds = refund_shipping = 0
    sale_money = 0
    for ev in events:
        if not isinstance(ev, dict):
            raise ValidationError("One of the session's events is not readable.", "events")
        kind = ev.get("type")
        if kind in ("sale", "run"):
            price = _cents(ev.get("price_cents"), "Sale price", "price_cents", minimum=1)
            new_buyer = bool(ev.get("new_buyer"))
            c, p, t, _ = _order_parts(price, f, new_buyer)
            money += price
            sale_money += price
            fee_total += c + p + t
            orders += 1
            shipments += 1 if new_buyer else 0
            if kind == "sale":
                packs += _count(ev.get("packs", 1), "Packs", "packs", minimum=1)
            else:
                packs += _count(ev.get("packs_opened", 1), "Packs opened", "packs_opened", minimum=0)
        elif kind == "hit":
            hits += 1
        elif kind == "giveaway":
            giveaways += _cents(ev.get("prize_cents", 0), "Prize cost", "prize_cents")
            if ev.get("shipped_alone"):
                giveaways += f.giveaway_label_cents + f.supplies_cents
        elif kind == "refund":
            # The sale's money and commission go back; the processing fee (and its tax), already counted
            # with the sale, stays lost. When it was the buyer's first purchase (new_buyer), the shipping
            # they paid goes back too: the same cost the simulation charges a refunded first order.
            price = _cents(ev.get("price_cents"), "Refund amount", "price_cents", minimum=1)
            new_buyer = ev.get("new_buyer")
            new_buyer = False if new_buyer is None else new_buyer
            if not isinstance(new_buyer, bool):
                raise ValidationError("New buyer must be yes or no.", "new_buyer")
            money -= price
            fee_total -= _order_parts(price, f, new_buyer)[0]
            if new_buyer:
                refund_shipping += f.buyer_shipping_cents
            refunds += 1
        elif kind == "kept":
            kept += _count(ev.get("packs", 1), "Packs kept", "packs", minimum=0)
        elif kind == "promo":
            promo += _cents(ev.get("cents", 0), "Promotion spend", "cents")
        else:
            raise ValidationError("That kind of live event isn't known.", "type")
    product = int(packs * cost_per_pack_cents + 0.5)
    costs = (product + shipments * (f.seller_shipping_cents + f.supplies_cents) + giveaways + promo
             + refund_shipping)
    net = money - fee_total - costs
    per_pack = 0
    if isinstance(prediction, dict):
        src = prediction.get("expected") if isinstance(prediction.get("expected"), dict) else prediction
        v = src.get("profit_per_pack_cents")
        per_pack = v if _is_number(v) else 0
    predicted = int(math.floor(per_pack * packs + 0.5))
    return {
        "money_in_cents": money, "fees_cents": fee_total, "costs_cents": costs,
        "net_profit_cents": net, "packs_used": packs, "hits": hits, "orders": orders,
        "shipments": shipments, "predicted_profit_so_far_cents": predicted,
        "difference_cents": net - predicted,
        "avg_sale_cents": (2 * sale_money + orders) // (2 * orders) if orders else 0,
        "product_cost_cents": product, "giveaways_cents": giveaways, "promo_cents": promo,
        "refunds": refunds, "refund_shipping_cents": refund_shipping, "packs_kept": kept,
    }


def tune_prices(sale_prices_cents, market_pack_cents=None):
    """Low / typical / high from real sale prices (10th / 50th / 90th percentile). Needs 5 or more."""
    if not isinstance(sale_prices_cents, (list, tuple)):
        raise ValidationError("The sale prices are not readable.", "sale_prices_cents")
    prices = sorted(_cents(p, "Sale price", "sale_prices_cents", minimum=1) for p in sale_prices_cents)
    n = len(prices)
    if n < 5:
        return {"low_cents": None, "typical_cents": None, "high_cents": None, "n": n, "ratio_bps": None,
                "reason": f"Only {n} real sale{'s' if n != 1 else ''} so far. The app needs at least 5 "
                          "before it replaces the starting guess."}

    def at(q):                            # straight-line between the two nearest sales
        pos = q * (n - 1)
        i = int(pos)
        j = min(n - 1, i + 1)
        return int(prices[i] + (prices[j] - prices[i]) * (pos - i) + 0.5)
    typical = at(0.5)
    ratio = None
    if market_pack_cents is not None:
        market = _cents(market_pack_cents, "Market price per pack", "market_pack_cents")
        if market > 0:
            ratio = (typical * 10000 + market // 2) // market
    return {"low_cents": at(0.1), "typical_cents": typical, "high_cents": at(0.9), "n": n,
            "ratio_bps": ratio, "reason": None}


# --------------------------------------------------------------------------- Party Purchase (tiers of rewards)

PARTY_HELP_URL = "https://help.whatnot.com/hc/en-us/articles/47808284488973-How-Party-Purchase-works"
PARTY_TERMS_URL = "https://help.whatnot.com/hc/en-us/articles/47940655712141"
PARTY_MAX_ITEMS = 20              # different Buy It Now items in one party
PARTY_MAX_TIERS = 12
PARTY_MAX_SALES = 2000
PARTY_KINDS = ("percent", "dollars", "coupon", "giveaway")
PARTY_RULES = ("later", "all")    # who gets a discount: purchases after it unlocks / every party purchase
PARTY_DEFAULTS = {"discount_rule": "later", "sales_per_buyer": 1.0, "coupon_use_bps": 10000,
                  "giveaway_ships_alone": True, "target_bps": 3000, "give_back_bps": 2500, "goal": None}
PARTY_NOTES = [
    "Party Purchase is a Whatnot beta for selected sellers. Whatnot's help pages would not open on 2026-12-24, so "
    "what is here comes from search summaries of them and from your account of Whatnot's seller video.",
    "A purchase goes through even when no reward unlocks, and discounts do not add together: the biggest one "
    "unlocked counts.",
    "Not confirmed: whether a discount also goes to buyers who bought before it unlocked. Both cases are worked out.",
    "Not confirmed: who pays for a discount or a coupon. It is counted as yours, and fees are counted on the lower price.",
    "A giveaway costs you the prize and its shipping label, as any giveaway does.",
]


def party_settings(raw=None):
    s = dict(PARTY_DEFAULTS)
    for k, v in (raw or {}).items():
        if k in s and v is not None:
            s[k] = v
    if s["discount_rule"] not in PARTY_RULES:
        raise ValidationError("Pick who gets a discount: later purchases, or every party purchase.", "discount_rule")
    s["sales_per_buyer"] = _decimal(s["sales_per_buyer"], "Purchases per buyer", "sales_per_buyer")
    s["coupon_use_bps"] = _bps(s["coupon_use_bps"], "Share of coupons used", "coupon_use_bps")
    s["giveaway_ships_alone"] = bool(s["giveaway_ships_alone"])
    for key, label in (("target_bps", "Profit you want"), ("give_back_bps", "Share of the profit to give back")):
        t = s[key]
        if isinstance(t, bool) or not isinstance(t, int) or not 0 <= t <= 100_000:
            raise ValidationError(f"{label} must be a percentage from 0 up.", key)
    if s["give_back_bps"] > 10000:
        raise ValidationError("You can give back 100% of the profit at most.", "give_back_bps")
    if s["goal"] is not None:
        s["goal"] = _count(s["goal"], "Sales you hope for", "goal", minimum=2, maximum=PARTY_MAX_SALES)
    return s


def party_items(items, need_price=True):
    if not isinstance(items, (list, tuple)):
        raise ValidationError("The party's items must be a list.", "items")
    if len(items) > PARTY_MAX_ITEMS:
        raise ValidationError(f"A party can hold {PARTY_MAX_ITEMS} different items at most.", "items")
    out = []
    for i, it in enumerate(items):
        if not isinstance(it, dict):
            raise ValidationError("Each item needs a name, how many, what you paid and its price.", "items")
        name = it.get("name")
        if not isinstance(name, str) or not name.strip():
            raise ValidationError(f"Item {i + 1} needs a name.", "items")
        name = " ".join(name.split())[:120]
        qty = _count(it.get("qty", 1), f"How many of {name}", "items", minimum=1, maximum=PARTY_MAX_SALES)
        paid = _cents(it.get("paid_cents"), f"What you paid for {name}", "items")
        price = it.get("price_cents")
        if price is None and not need_price:
            pass
        else:
            price = _cents(price, f"Buy It Now price of {name}", "items", minimum=1)
        out.append({"name": name, "qty": qty, "paid_cents": paid, "price_cents": price})
    if sum(x["qty"] for x in out) > PARTY_MAX_SALES:
        raise ValidationError(f"A party can hold {PARTY_MAX_SALES:,} items at most.", "items")
    return out


def party_tiers(tiers):
    """Rewards in the order they unlock: [{"at": sales, "kind", "bps" | "cents" | ("name", "cost_cents")}]."""
    if not isinstance(tiers, (list, tuple)):
        raise ValidationError("The rewards must be a list.", "tiers")
    if len(tiers) > PARTY_MAX_TIERS:
        raise ValidationError(f"A party can hold {PARTY_MAX_TIERS} rewards at most.", "tiers")
    out = []
    for i, t in enumerate(tiers):
        if not isinstance(t, dict) or t.get("kind") not in PARTY_KINDS:
            raise ValidationError(f"Reward {i + 1} must be a percent off, dollars off, a coupon or a giveaway.", "tiers")
        at = _count(t.get("at"), f"Sales that unlock reward {i + 1}", "tiers", minimum=1, maximum=PARTY_MAX_SALES)
        row = {"at": at, "kind": t["kind"], "bps": None, "cents": None, "name": None, "cost_cents": None}
        if t["kind"] == "percent":
            row["bps"] = _bps(t.get("bps"), f"Reward {i + 1}'s percent off", "tiers")
            if not 1 <= row["bps"] <= 9000:
                raise ValidationError(f"Reward {i + 1}'s percent off must be between 0.01% and 90%.", "tiers")
            row["label"] = f"{_pct_text(row['bps'])} off"
        elif t["kind"] in ("dollars", "coupon"):
            row["cents"] = _cents(t.get("cents"), f"Reward {i + 1}'s amount", "tiers", minimum=1)
            row["label"] = f"{fmt_money(row['cents'])} off" if t["kind"] == "dollars" else f"{fmt_money(row['cents'])} coupon"
        else:
            name = t.get("name")
            name = " ".join(name.split())[:120] if isinstance(name, str) and name.strip() else "Giveaway"
            row["name"] = name
            row["cost_cents"] = _cents(t.get("cost_cents"), f"What the prize of reward {i + 1} cost you", "tiers")
            row["label"] = f"Giveaway: {name}"
        out.append(row)
    out.sort(key=lambda r: r["at"])
    for a, b in zip(out, out[1:]):
        if a["at"] == b["at"]:
            raise ValidationError(f"Two rewards unlock at {a['at']} sales. Give each its own number.", "tiers")
    return out


def party_stream_rewards(tiers):
    """The rewards as the stream overlay's party scene shows them: [{"at", "kind", "label", "sub"}] (a short
    name in capitals, and for a giveaway the prize as the small line). No costs: nothing here is private."""
    out = []
    for r in party_tiers(tiers):
        sub = ""
        if r["kind"] == "percent":
            label = f"{_pct_text(r['bps'])} OFF"
        elif r["kind"] == "dollars":
            label = f"{fmt_money(r['cents'])} OFF"
        elif r["kind"] == "coupon":
            label = f"{fmt_money(r['cents'])} COUPON"
        else:
            label, sub = "GIVEAWAY", ("" if r["name"] == "Giveaway" else r["name"][:48])
        out.append({"at": r["at"], "kind": r["kind"], "label": label[:24], "sub": sub})
    return out


def _pct_text(bps):
    return (f"{bps // 100}%" if bps % 100 == 0 else f"{bps / 100:.2f}".rstrip("0").rstrip(".") + "%")


def _party_price(price, tiers_open):
    """The price a buyer pays with these discount rewards unlocked: the biggest one counts, never under 1 cent."""
    best = price
    for t in tiers_open:
        if t["kind"] == "percent":
            p = price - int(math.floor(price * t["bps"] / 10000 + 0.5))
        elif t["kind"] == "dollars":
            p = price - t["cents"]
        else:
            continue
        best = min(best, max(1, p))
    return best


def _party_curves(rows, tiers, f, s, scale_bps=10000):
    """Profit if the party stops after n sales, for n = 0..N, under both discount rules.
    Sales are an even blend of the items on offer (each weighted by how many there are)."""
    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
    total = sum(x["qty"] for x in rows)
    n_max = min(total, PARTY_MAX_SALES)
    per_buyer = s["sales_per_buyer"]
    ship_each = (f.seller_shipping_cents + f.supplies_cents) / per_buyer
    cost_each = sum(x["qty"] * x["paid_cents"] for x in rows) / total
    prices = [max(1, rc(x["price_cents"] * scale_bps / 10000)) for x in rows]

    def net_state(k):                    # one average sale with rewards 0..k-1 unlocked, before rewards' own cost
        open_ = tiers[:k]
        take = 0.0
        for x, p in zip(rows, prices):
            q = _party_price(p, open_)
            take += x["qty"] * (q - _avg_order_fees(q, f, per_buyer))
        return take / total - ship_each - cost_each

    nets = [net_state(k) for k in range(len(tiers) + 1)]
    label = f.giveaway_label_cents if s["giveaway_ships_alone"] else 0

    def rewards(n, k):                   # what the k rewards unlocked by n sales cost on top of any discount
        out = 0.0
        for t in tiers[:k]:
            if t["kind"] == "giveaway":
                out += t["cost_cents"] + label
            elif t["kind"] == "coupon":
                out += t["cents"] * s["coupon_use_bps"] / 10000 * n / per_buyer
        return out

    later, every, unlocked, extra = [0], [0], [0], [0]
    run = 0.0
    for n in range(1, n_max + 1):
        before = sum(1 for t in tiers if t["at"] < n)        # unlocked before this purchase
        k = sum(1 for t in tiers if t["at"] <= n)            # unlocked once it is made
        run += nets[before]
        r = rewards(n, k)
        later.append(rc(run - r))
        every.append(rc(n * nets[k] - r))
        unlocked.append(k)
        extra.append(rc(r))
    return {"later": later, "all": every, "unlocked": unlocked, "rewards": extra, "prices": prices, "nets": nets}


def _loss_ranges(curve):
    out, start = [], None
    for n in range(1, len(curve)):
        if curve[n] < 0 and start is None:
            start = n
        if curve[n] >= 0 and start is not None:
            out.append([start, n - 1])
            start = None
    if start is not None:
        out.append([start, len(curve) - 1])
    return out


def _party_side(curve):
    n_max = len(curve) - 1
    worst = min(range(1, n_max + 1), key=lambda n: (curve[n], n))
    best = max(range(1, n_max + 1), key=lambda n: (curve[n], -n))
    return {"full_cents": curve[n_max], "worst_cents": curve[worst], "worst_at": worst, "best_cents": curve[best],
            "best_at": best, "loss_ranges": _loss_ranges(curve),
            "loss_stops": sum(1 for n in range(1, n_max + 1) if curve[n] < 0)}


def party_plan(items, tiers, fees, settings=None):
    """A Party Purchase from what it costs you: Buy It Now items, and rewards that unlock as the sales add up.

    items: [{"name", "qty", "paid_cents" (each), "price_cents" (Buy It Now)}]; tiers: see party_tiers.
    The result is the profit after Whatnot's fees if the party stops at any number of sales. It is exact for the
    sales it assumes; what is not known is where the party stops, so the range runs over every stopping point and
    `loss_ranges` says which ones lose money. Nothing here is a forecast of how many will buy.
    """
    f = _fees(fees)
    s = party_settings(settings)
    rows = party_items(items)
    trs = party_tiers(tiers)
    out = {"settings": s, "notes": list(PARTY_NOTES), "help_url": PARTY_HELP_URL, "terms_url": PARTY_TERMS_URL,
           "warnings": [], "items": rows, "tiers": trs}
    total = sum(x["qty"] for x in rows)
    out["sales_max"] = min(total, PARTY_MAX_SALES)
    if not rows:
        out.update({"text": "Add what you will sell in the party to see the numbers.", "stops": [], "curve": None})
        return out
    c = _party_curves(rows, trs, f, s)
    n_max = out["sales_max"]
    rule, other = s["discount_rule"], ("all" if s["discount_rule"] == "later" else "later")
    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
    out["per_sale"] = {"price_cents": rc(sum(x["qty"] * x["price_cents"] for x in rows) / total),
                       "cost_cents": rc(sum(x["qty"] * x["paid_cents"] for x in rows) / total),
                       "profit_cents": rc(c["nets"][0]),
                       "profit_all_unlocked_cents": rc(c["nets"][-1])}
    marks = {1, n_max}
    for t in trs:
        if t["at"] <= n_max:
            marks.update({t["at"], max(1, t["at"] - 1)})
    out["stops"] = [{"sales": n, "unlocked": c["unlocked"][n], "rewards_cents": c["rewards"][n],
                     "profit_cents": c[rule][n], "profit_other_cents": c[other][n],
                     "tier": next((i for i, t in enumerate(trs) if t["at"] == n), None)} for n in sorted(marks)]
    step = max(1, (n_max + 199) // 200)
    out["curve"] = {"step": step, "sales": list(range(0, n_max + 1, step)), "profit_cents": c[rule][::step],
                    "profit_other_cents": c[other][::step]}
    out["rule"], out["other_rule"] = rule, other
    out["result"], out["result_other"] = _party_side(c[rule]), _party_side(c[other])
    no_rewards = _party_curves(rows, [], f, s)["later"][n_max]
    out["no_rewards_full_cents"] = no_rewards
    out["rewards_cost_full_cents"] = no_rewards - c[rule][n_max]
    out["give_back_bps"] = (int(math.floor(10000 * (no_rewards - c[rule][n_max]) / no_rewards + 0.5))
                            if no_rewards > 0 else None)

    def lowest_scale(ok):
        """Lowest share of your prices (basis points) that passes. Fees are rounded one by one, so the result can dip
        as prices rise: after bisection the steps just below are checked too."""
        if ok(1):
            return 1
        hi = 10000
        while not ok(hi):
            hi *= 2
            if hi > 2_560_000:
                return None
        lo = 1
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ok(mid):
                hi = mid
            else:
                lo = mid
        best = hi
        for q in range(hi - 1, max(1, hi - BREAK_EVEN_SCAN_MAX) - 1, -1):
            if ok(q):
                best = q
        return best

    worse = lambda cv: [min(a, b) for a, b in zip(cv["later"], cv["all"])]  # noqa: E731
    be = lowest_scale(lambda b: worse(_party_curves(rows, trs, f, s, b))[n_max] >= 0)
    safe = lowest_scale(lambda b: min(worse(_party_curves(rows, trs, f, s, b))[1:]) >= 0)
    price_at = lambda b: None if b is None else [max(1, rc(x["price_cents"] * b / 10000)) for x in rows]  # noqa: E731
    out["break_even"] = {"bps": be, "prices_cents": price_at(be), "safe_bps": safe, "safe_prices_cents": price_at(safe)}

    unreachable = [t for t in trs if t["at"] > n_max]
    w = out["warnings"]
    if unreachable:
        w.append(f"{len(unreachable)} reward{'s' if len(unreachable) != 1 else ''} can't unlock: only {n_max:,} "
                 f"item{'s are' if n_max != 1 else ' is'} on offer.")
    res, res_o = out["result"], out["result_other"]
    if c["nets"][0] <= 0:
        w.append("Each sale loses money before any reward. Raise the prices first.")
    if res["loss_ranges"]:
        a, b = res["loss_ranges"][0]
        w.append(f"You lose money if the party stops at {a:,}" + (f" to {b:,}" if b != a else "") + " sales"
                 + (" (and in other stretches below)." if len(res["loss_ranges"]) > 1 else "."))
    if res_o["full_cents"] < 0 <= res["full_cents"]:
        w.append("If Whatnot gives the discount to every party purchase, the full party loses "
                 f"{fmt_money(-res_o['full_cents'])}.")
    if out["give_back_bps"] is not None and out["give_back_bps"] > 5000:
        w.append(f"The rewards give away {_pct_text(out['give_back_bps'])} of what the party would earn without them.")
    words = {"later": "a discount only on purchases after it unlocks", "all": "a discount on every party purchase"}
    if res["full_cents"] >= 0:
        out["text"] = (f"With all {n_max:,} sold, the party brings {fmt_money(res['full_cents'])} after Whatnot's fees "
                       f"and the rewards ({words[rule]}). Stopping early can do worse: the lowest point is "
                       f"{fmt_money(res['worst_cents'])} at {res['worst_at']:,} sale{'s' if res['worst_at'] != 1 else ''}. "
                       "How many will buy is not something this can tell you.")
    else:
        out["text"] = (f"With all {n_max:,} sold, the party loses {fmt_money(-res['full_cents'])} after Whatnot's fees "
                       f"and the rewards ({words[rule]}).")
    return out


def party_suggest(items, prizes, fees, settings=None):
    """Prices and a ladder of rewards for a party, from what you have.

    items: as party_items, price optional (a missing price becomes the lowest whole dollar that reaches the profit
    you want, settings["target_bps"] of the item's cost). prizes: [{"name", "cost_cents"}] you could give away.
    The rewards may cost up to settings["give_back_bps"] of what the party would earn with none, counted at
    settings["goal"] sales (default: 30, or everything on offer if that is fewer). The first reward is set early, and
    no giveaway costs more than the party earned since the reward before it.
    """
    f = _fees(fees)
    s = party_settings(settings)
    rows = party_items(items, need_price=False)
    if not rows:
        raise ValidationError("Add what you will sell in the party first.", "items")
    if not isinstance(prizes, (list, tuple)) or len(prizes) > 50:
        raise ValidationError("The prizes must be a list of 50 at most.", "prizes")
    pool = []
    for p in prizes:
        if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not p["name"].strip():
            raise ValidationError("Each prize needs a name and what it cost you.", "prizes")
        pool.append({"name": " ".join(p["name"].split())[:120],
                     "cost_cents": _cents(p.get("cost_cents"), f"What {p['name']} cost you", "prizes")})
    rc = lambda x: int(math.floor(x + 0.5))  # noqa: E731
    per_buyer = s["sales_per_buyer"]
    ship_each = (f.seller_shipping_cents + f.supplies_cents) / per_buyer
    notes = []
    for x in rows:
        if x["price_cents"] is not None:
            x["price_from"] = "yours"
            continue
        goal = x["paid_cents"] * (10000 + s["target_bps"]) / 10000 + ship_each
        ok = lambda p: p - _avg_order_fees(p, f, per_buyer) >= goal  # noqa: E731
        hi = 100
        while not ok(hi) and hi <= MAX_CENTS:
            hi *= 2
        if hi > MAX_CENTS:
            raise ValidationError(f"No price covers {x['name']}. Check what you paid.", "items")
        lo = 0
        while hi - lo > 1:
            mid = (lo + hi) // 2
            if ok(mid):
                hi = mid
            else:
                lo = mid
        x["price_cents"], x["price_from"] = _round_up(hi, 100), "suggested"
    total = min(sum(x["qty"] for x in rows), PARTY_MAX_SALES)
    goal_n = min(total, s["goal"] or 30)
    priced = [{k: x[k] for k in ("name", "qty", "paid_cents", "price_cents")} for x in rows]
    base = _party_curves(priced, [], f, s)["later"]
    earned = base[goal_n]
    budget = rc(earned * s["give_back_bps"] / 10000) if earned > 0 else 0
    tiers = []
    if goal_n < 4 or budget <= 0:
        notes.append("Each sale has to earn something before there is anything to give back: raise the prices, or "
                     "offer more items." if budget <= 0 else "With fewer than 4 items on offer a ladder makes no sense.")
    else:
        spots = []
        for share in (2000, 5000, 7500, 10000):
            at = max(2, rc(goal_n * share / 10000))
            if not spots or at > spots[-1]:
                spots.append(at)
        left = budget
        rule = s["discount_rule"]

        def cost_of(trial):
            return earned - _party_curves(priced, party_tiers(trial), f, s)[rule][goal_n]

        for bps in (1000, 500):                              # an early discount, if it fits a third of the budget
            trial = [{"at": spots[0], "kind": "percent", "bps": bps}]
            c = cost_of(trial)
            if c <= budget * 0.35:
                tiers, left = trial, budget - c
                break
        rest = spots[1:] if tiers else spots
        label = f.giveaway_label_cents if s["giveaway_ships_alone"] else 0
        weights = [2, 3, 5, 8][:len(rest)]
        prev = spots[0] if tiers else 0
        for i, at in enumerate(rest):
            allow = left * weights[i] / sum(weights[i:])
            since = base[at] - base[prev]
            fits = [p for p in pool if p["cost_cents"] + label <= min(allow, since)]
            if fits:
                p = max(fits, key=lambda q: (q["cost_cents"], q["name"]))
                tiers.append({"at": at, "kind": "giveaway", "name": p["name"], "cost_cents": p["cost_cents"]})
                left -= p["cost_cents"] + label
                prev = at
        if not pool:
            notes.append("No prizes were picked, so only a discount is suggested. Pick packs or cards you could give "
                         "away to get giveaway rewards.")
        elif not any(t["kind"] == "giveaway" for t in tiers):
            notes.append("None of the prizes fits the budget. Give back a bigger share, or pick cheaper prizes.")
    plan = party_plan(priced, tiers, f, s)
    return {"items": rows, "tiers": plan["tiers"], "goal": goal_n, "budget_cents": budget,
            "earned_without_rewards_cents": earned, "notes": notes, "plan": plan, "settings": s}
