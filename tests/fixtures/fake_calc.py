"""A tiny stand-in for ygomath/calc.py, for the server tests only (tests/test_server.py).

It has the names and shapes CONTRACT.md section 1 gives the maths module and makes up simple, exact numbers, so a
server test can tell precisely what the server passed in and stored. It is NOT the calculator: no fees worth the
name, no simulation. The same server tests also run against the real ygomath/calc.py when it imports.
"""


class ValidationError(ValueError):
    def __init__(self, message, field=None):
        super().__init__(message)
        self.field = field


FEE_DEFAULTS = {
    "commission_bps": 800, "commission_cap_cents": 150000, "processing_bps": 290, "processing_fixed_cents": 30,
    "fixed_fee_mode": "per_order", "fee_tax_bps": 660, "buyer_tax_bps": 825, "buyer_shipping_cents": 447,
    "seller_shipping_cents": 0, "supplies_cents": 0, "giveaway_label_cents": 447, "checked_on": "2026-12-02",
    "fee_check_days": 30,
}


class FeeSettings:
    def __init__(self, **kw):
        self.values = dict(FEE_DEFAULTS)
        self.values.update({k: v for k, v in kw.items() if k in FEE_DEFAULTS})
        if self.values["commission_bps"] > 5000:
            raise ValidationError("Commission can't be above 50%.", "commission_bps")

    @classmethod
    def from_dict(cls, d):
        if isinstance(d, cls):
            return d
        return cls(**(d or {}))

    def to_dict(self):
        return dict(self.values)


def default_fees():
    return FeeSettings()


def format_specs():
    return [
        {"id": "single_packs", "name": "Single packs", "allowed": True, "summary": "Sell packs one at a time.",
         "params": [{"key": "packs", "label": "Packs to sell", "help": "", "type": "int", "default": None, "min": 1,
                     "max": None, "choices": None},
                    {"key": "price_typical_cents", "label": "Typical price per pack", "help": "", "type": "cents",
                     "default": None, "min": 1, "max": None, "choices": None}]},
        {"id": "pack_battle", "name": "Pack battles", "allowed": False, "summary": "Not allowed.",
         "rule": '"Wars" or "Product wars"', "params": []},
    ]


def batch_cost(price_paid_cents, tax_paid_cents, shipping_in_cents, quantity, packs_per_unit):
    if price_paid_cents < 0:
        raise ValidationError("Price paid can't be negative.", "price_paid_cents")
    if quantity < 1 or packs_per_unit < 1:
        raise ValidationError("Quantity must be at least 1.", "quantity")
    total = price_paid_cents + tax_paid_cents + shipping_in_cents
    packs = quantity * packs_per_unit
    return {"total_cost_cents": total, "packs": packs, "cost_per_pack_cents": (2 * total + packs) // (2 * packs)}


def run_format(format_id, params, batch, fees, pull_entry=None, runs=10000, seed=20261202):
    fees = FeeSettings.from_dict(fees)
    if format_id == "pack_battle":
        return {"format": format_id, "allowed": False, "label": "Pack battles", "params": {}, "warnings": [],
                "summary": "Pack battles: not allowed on Whatnot."}
    if format_id == "boom":
        raise RuntimeError("a bug inside the maths module")
    if format_id == "nan":
        return {"format": format_id, "allowed": True, "expected": {"net_profit_cents": float("nan")}}
    if format_id != "single_packs":
        raise ValidationError("That format isn't known.", "format")
    price = params.get("price_typical_cents")
    if price is None:
        raise ValidationError("Typical price is missing. Type what a pack usually goes for.", "price_typical_cents")
    if not isinstance(price, int) or price < 1:
        raise ValidationError("Typical price per pack must be at least $0.01.", "price_typical_cents")
    packs = params.get("packs") or batch["packs_left"]
    if packs > batch["packs_left"]:
        raise ValidationError("This batch only has %d packs left." % batch["packs_left"], "packs")
    per_pack = price - batch["cost_per_pack_cents"]
    net = packs * per_pack
    return {
        "format": format_id, "allowed": True, "label": "Single packs, %s" % batch["name"],
        "params": {"packs": packs, "price_typical_cents": price},
        "expected": {"money_in_cents": packs * price,
                     "fees": {"commission_cents": 0, "processing_cents": 0, "fee_tax_cents": 0, "total_cents": 0},
                     "costs": {"product_cents": packs * batch["cost_per_pack_cents"], "shipping_cents": 0,
                               "supplies_cents": 0, "giveaways_cents": 0, "promo_cents": 0, "refunds_cents": 0,
                               "total_cents": packs * batch["cost_per_pack_cents"]},
                     "net_profit_cents": net, "profit_per_pack_cents": per_pack, "margin_bps": 0, "packs_used": packs},
        "exact": None,
        "break_even": {"price_cents": batch["cost_per_pack_cents"], "unit": "per pack", "note": ""},
        "sim": {"runs": runs, "seed": seed, "p_loss": 0.25, "p10_cents": net - 100, "p50_cents": net,
                "p90_cents": net + 100, "min_cents": net - 200, "max_cents": net + 200, "mean_cents": net,
                "histogram": []},
        "stats": {}, "warnings": [], "summary": "Single packs: expected profit %d cents." % net,
        # what the server handed over, so the tests can check it
        "saw": {"commission_bps": fees.to_dict()["commission_bps"],
                "pull_code": pull_entry.get("code") if isinstance(pull_entry, dict) else None,
                "pull_rarities": len(pull_entry.get("rarities", [])) if isinstance(pull_entry, dict) else None,
                "market_pack_cents": batch.get("market_pack_cents"), "market_box_cents": batch.get("market_box_cents"),
                "packs_left": batch.get("packs_left")},
    }


def compare(batch, fees, pull_entry=None, params_by_format=None, runs=10000, seed=20261202,
            suggest_params=None):
    results = [run_format(fid, p, batch, fees, pull_entry, runs, seed) for fid, p in (params_by_format or {}).items()]
    ok = [r for r in results if r.get("allowed")]
    best = max(ok, key=lambda r: r["expected"]["net_profit_cents"], default=None)
    return {"results": results, "best_expected": best["format"] if best else None,
            "lowest_risk": best["format"] if best else None, "saw_runs": runs, "saw_seed": seed}


def live_summary(events, fees, cost_per_pack_cents, prediction=None):
    fees = FeeSettings.from_dict(fees).to_dict()
    money = fee_total = packs = hits = orders = shipments = costs = 0
    for ev in events:
        kind = ev["type"]
        if kind in ("sale", "run"):
            if ev["price_cents"] == 66600:
                raise ValidationError("That sale price can't be used.", "price_cents")
            money += ev["price_cents"]
            fee_total += ev["price_cents"] * fees["commission_bps"] // 10000      # commission only: easy to check
            orders += 1
            shipments += 1 if ev.get("new_buyer") else 0
            packs += ev.get("packs", ev.get("packs_opened", 1))
        elif kind == "hit":
            hits += 1
        elif kind == "giveaway":
            costs += ev["prize_cents"] + (fees["giveaway_label_cents"] if ev.get("shipped_alone") else 0)
            packs += 1
        elif kind == "refund":
            money -= ev["price_cents"]
        elif kind == "promo":
            costs += ev["cents"]
    costs += packs * cost_per_pack_cents
    net = money - fee_total - costs
    per_pack = ((prediction or {}).get("expected") or {}).get("profit_per_pack_cents", 0)
    return {"money_in_cents": money, "fees_cents": fee_total, "costs_cents": costs, "net_profit_cents": net,
            "packs_used": packs, "hits": hits, "orders": orders, "shipments": shipments,
            "predicted_profit_so_far_cents": per_pack * packs, "difference_cents": net - per_pack * packs,
            "avg_sale_cents": money // orders if orders else 0}


def tune_prices(sale_prices_cents, market_pack_cents=None):
    n = len(sale_prices_cents)
    if n < 5:
        return {"low_cents": None, "typical_cents": None, "high_cents": None, "n": n, "ratio_bps": None,
                "reason": "Only %d real sales so far." % n}
    s = sorted(sale_prices_cents)
    return {"low_cents": s[0], "typical_cents": s[n // 2], "high_cents": s[-1], "n": n,
            "ratio_bps": s[n // 2] * 10000 // market_pack_cents if market_pack_cents else None, "reason": None}
