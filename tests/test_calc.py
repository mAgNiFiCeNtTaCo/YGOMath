"""Tests for ygomath/calc.py. Run: python -m unittest tests.test_calc -v

Hand-worked examples carry their arithmetic in comments. All amounts are cents.

Monte Carlo tolerance used here: a simulated average must sit within 3 standard errors of the exact
value (standard error = spread of the single results / square root of how many were simulated). A correct
simulation lands inside that band 99.7% of the time, and because the seed is fixed the result never
changes between test runs. Money results get 2 cents on top, for the rounding of the reported parts.
"""
import json
import math
import statistics
import unittest

from ygomath import calc
from ygomath.calc import (FeeSettings, ValidationError, batch_cost, compare, hit_model, live_summary,
                          order_fees, pct, run_format, shipment_fees, simulate_packs_to_hit, tune_prices)

FEES = FeeSettings()        # the defaults: 8%, 2.9% + $0.30 per order, 6.6% fee tax, 8.25% buyer tax, $4.47

# A core set the way research/pull_rates.json describes one (Beyond the Brave).
CORE = {
    "code": "TEST", "name": "Test core set", "product": "booster box",
    "packs_per_box": 24, "cards_per_pack": 9, "boxes_per_case": 12,
    "rarities": [
        {"rarity": "Super Rare", "per_pack": 0.75, "per_box": 18, "confirmed": False},
        {"rarity": "Ultra Rare", "per_pack": 0.1667, "per_box": 4, "confirmed": False},
        {"rarity": "Secret Rare", "per_pack": 0.0833, "per_box": 2, "confirmed": False},
        {"rarity": "Starlight Rare", "per_pack": 0.0128, "per_box": 0.31, "confirmed": False},
        {"rarity": "Ghost Rare", "per_pack": None, "per_box": None, "confirmed": False},
        {"rarity": "Never Rare", "per_pack": 0.0, "per_box": None, "confirmed": False},
    ],
}
# One box, $50.00, no tax or shipping: 5000 / 24 = 208.33 cents a pack.
BOX = {"name": "Test box", "quantity": 1, "packs_per_unit": 24, "price_paid_cents": 5000,
       "tax_paid_cents": 0, "shipping_in_cents": 0}
# One box at $57.60: exactly 240 cents a pack.
BOX240 = dict(BOX, price_paid_cents=5760)
CASE = dict(BOX, name="Test case", quantity=12, price_paid_cents=60000)


def no_nan(obj):
    """json.dumps refuses NaN and Infinity when allow_nan is False."""
    return json.dumps(obj, allow_nan=False)


class RoundingAndFees(unittest.TestCase):
    def test_pct_rounds_half_up(self):
        self.assertEqual(pct(100, 800), 8)        # 8.00
        self.assertEqual(pct(100, 825), 8)        # 8.25 -> 8
        self.assertEqual(pct(447, 825), 37)       # 36.8775 -> 37
        self.assertEqual(pct(50, 100), 1)         # 0.50 -> 1 (half goes up)
        self.assertEqual(pct(49, 100), 0)         # 0.49 -> 0
        self.assertEqual(pct(0, 800), 0)

    def test_one_order_first_purchase(self):
        # $1 pack, the buyer's first purchase, $4.47 shipping (RESEARCH.md section 1: keeps $0.42)
        # commission  = 8% of 100                          = 8
        # buyer paid  = 100 + tax 8 (8.25) + 447 + tax 37 (36.88) = 592
        # processing  = 2.9% of 592 = 17 (17.17) + 30      = 47
        # fee tax     = 6.6% of 47 = 3 (3.10)
        # keeps       = 100 - 8 - 47 - 3                   = 42
        r = order_fees(100, FEES, True)
        self.assertEqual(r, {"commission_cents": 8, "processing_cents": 47, "fee_tax_cents": 3,
                             "total_fees_cents": 58, "buyer_paid_cents": 592, "seller_keeps_cents": 42})

    def test_one_order_later_purchase(self):
        # $1 pack, same buyer's later purchase (no shipping): keeps $0.57
        # buyer paid 100 + 8 = 108; processing 3 (3.13) + 30 = 33; fee tax 2 (2.18); 100 - 8 - 33 - 2 = 57
        r = order_fees(100, FEES, False)
        self.assertEqual((r["buyer_paid_cents"], r["processing_cents"], r["fee_tax_cents"]), (108, 33, 2))
        self.assertEqual(r["seller_keeps_cents"], 57)

    def test_five_dollar_later_purchase(self):
        # $5 later purchase: keeps $4.11
        # commission 40; buyer paid 500 + 41 (41.25) = 541; processing 16 (15.69) + 30 = 46;
        # fee tax 3 (3.04); 500 - 40 - 46 - 3 = 411
        r = order_fees(500, FEES, False)
        self.assertEqual((r["commission_cents"], r["processing_cents"], r["fee_tax_cents"]), (40, 46, 3))
        self.assertEqual(r["seller_keeps_cents"], 411)

    def test_combined_order_three_packs_one_buyer(self):
        # One buyer wins three $5 packs: ONE shipping charge, THREE $0.30 fees.
        # 1st: commission 40; buyer paid 500 + 41 + 447 + 37 = 1025; processing 30 (29.73) + 30 = 60;
        #      fee tax 4 (3.96); keeps 500 - 40 - 60 - 4 = 396
        # 2nd and 3rd: keeps 411 each (the example above)
        r = shipment_fees([500, 500, 500], FEES)
        self.assertEqual([row["seller_keeps_cents"] for row in r["rows"]], [396, 411, 411])
        self.assertEqual(r["seller_keeps_cents"], 396 + 411 + 411)            # 1218
        self.assertEqual(r["processing_cents"], 60 + 46 + 46)                 # 152: three fixed fees
        self.assertEqual(r["commission_cents"], 120)
        self.assertEqual(r["buyer_paid_cents"], 1025 + 541 + 541)             # shipping only once
        self.assertEqual(r["orders"], 3)
        # the same three packs to three different buyers keep 3 x 396 = 1188, so combining is worth 30
        self.assertEqual(3 * order_fees(500, FEES, True)["seller_keeps_cents"], 1188)

    def test_per_buyer_mode_charges_the_fixed_fee_once(self):
        # "$0.30 once per buyer": the 2nd and 3rd pack pay no fixed fee.
        # later $5: processing 16; fee tax 1 (1.06); keeps 500 - 40 - 16 - 1 = 443
        fees = FeeSettings(fixed_fee_mode="per_buyer")
        r = shipment_fees([500, 500, 500], fees)
        self.assertEqual([row["seller_keeps_cents"] for row in r["rows"]], [396, 443, 443])
        self.assertEqual(r["processing_cents"], 60 + 16 + 16)                 # one fixed fee

    def test_commission_cap_above_1500(self):
        # $2,000 order: commission only on the first $1,500 = 12000; with no cap 16000
        self.assertEqual(order_fees(200000, FEES, False)["commission_cents"], 12000)
        self.assertEqual(order_fees(200000, FeeSettings(commission_cap_cents=0), False)["commission_cents"],
                         16000)

    def test_seller_shipping_and_supplies_are_per_shipment(self):
        fees = FeeSettings(seller_shipping_cents=100, supplies_cents=25)
        r = shipment_fees([500, 500], fees)
        self.assertEqual(r["seller_keeps_after_shipment_costs_cents"], 396 + 411 - 125)

    def test_fee_settings_round_trip_and_defaults_file(self):
        self.assertEqual(FeeSettings.from_dict(FEES.to_dict()), FEES)
        self.assertEqual(FeeSettings.from_dict({"commission_bps": 700, "unknown": 1}).commission_bps, 700)
        self.assertEqual(calc.default_fees(), FeeSettings())     # defaults.json matches the code
        raw = calc.load_defaults()
        for key in ("commission_bps", "processing_bps", "processing_fixed_cents", "fee_tax_bps",
                    "buyer_shipping_cents", "giveaway_label_cents"):
            self.assertTrue(raw["fees"][key]["source"].startswith("https://"), key)
            self.assertEqual(raw["fees"][key]["read_on"], "2026-12-02")
        self.assertEqual([t["id"] for t in raw["hit_tiers"]], ["ultra_up", "secret_up", "chase"])
        self.assertEqual((raw["price_guess"]["low_bps"], raw["price_guess"]["typical_bps"],
                          raw["price_guess"]["high_bps"]), (10000, 13000, 15000))


class Inventory(unittest.TestCase):
    def test_cost_per_pack(self):
        # $50.00 box + $4.13 tax + $3.00 shipping = 5713; 24 packs; 5713 / 24 = 238.04 -> 238
        self.assertEqual(batch_cost(5000, 413, 300, 1, 24),
                         {"total_cost_cents": 5713, "packs": 24, "cost_per_pack_cents": 238})
        # 3 boxes for $160.00: 16000 / 72 = 222.22 -> 222
        self.assertEqual(batch_cost(16000, 0, 0, 3, 24)["cost_per_pack_cents"], 222)
        # 60 cents over 24 packs = 2.5 -> 3 (half goes up)
        self.assertEqual(batch_cost(60, 0, 0, 1, 24)["cost_per_pack_cents"], 3)
        self.assertEqual(batch_cost(0, 0, 0, 1, 24)["cost_per_pack_cents"], 0)

    def test_profit_uses_the_exact_cost_not_the_rounded_one(self):
        # 5000 / 24 = 208.33 a pack. 24 packs at a fixed $10 to one buyer each: product cost must be
        # exactly 5000, not 24 x 208 = 4992.
        r = run_format("single_packs", {"mode": "bin", "price_typical_cents": 1000}, BOX, FEES, runs=50)
        self.assertEqual(r["expected"]["costs"]["product_cents"], 5000)


class Validation(unittest.TestCase):
    def check(self, message, fn, *args, **kw):
        with self.assertRaises(ValidationError) as cm:
            fn(*args, **kw)
        self.assertEqual(str(cm.exception), message)
        return cm.exception

    def test_messages(self):
        self.check("Price paid can't be negative.", batch_cost, -1, 0, 0, 1, 24)
        self.check("Quantity must be a whole number, 1 or more.", batch_cost, 100, 0, 0, 0, 24)
        self.check("Packs per box must be a whole number.", batch_cost, 100, 0, 0, 1, 2.5)
        self.check("Price paid must be a whole number.", batch_cost, "50", 0, 0, 1, 24)
        self.check("Sales tax paid must be a whole number.", batch_cost, 100, float("nan"), 0, 1, 24)
        self.check("Sale price must be at least $0.01.", order_fees, 0, FEES, True)
        self.check("Commission must be between 0% and 100%.", FeeSettings, commission_bps=10001)
        self.check("Fixed fee must be charged 'per_order' or 'per_buyer'.", FeeSettings,
                   fixed_fee_mode="sometimes")

    def test_format_messages_name_the_field(self):
        e = self.check("The low price can't be more than the typical price.", run_format, "single_packs",
                       {"price_low_cents": 500, "price_typical_cents": 400, "price_high_cents": 600},
                       BOX, FEES)
        self.assertEqual(e.field, "price_low_cents")
        self.check("The typical price can't be more than the high price.", run_format, "single_packs",
                   {"price_low_cents": 300, "price_typical_cents": 400, "price_high_cents": 350}, BOX, FEES)
        self.check("Typical price per pack must be at least $0.01.", run_format, "single_packs",
                   {"price_typical_cents": 0}, BOX, FEES)
        self.check("Packs to use: this batch only has 24 packs left.", run_format, "single_packs",
                   {"packs": 25}, BOX, FEES)
        self.check("Packs to use must be a whole number, 1 or more.", run_format, "single_packs",
                   {"packs": 0}, BOX, FEES)
        self.check("Packs that sell (buy it now) must be between 0% and 100%.", run_format, "single_packs",
                   {"sell_through_bps": 12000}, BOX, FEES)
        self.check("Packs you keep can't be more than the packs you use.", run_format, "single_packs",
                   {"kept_packs": 30}, BOX, FEES)
        self.check("That rip format doesn't exist.", run_format, "coin_flip", {}, BOX, FEES)
        self.check("Pick a batch first.", run_format, "single_packs", {}, None, FEES)
        self.check("This batch has no packs left.", run_format, "single_packs", {},
                   dict(BOX, packs_left=0), FEES)
        self.check("Your own chance of a hit per pack must be more than 0% and less than 100%.",
                   run_format, "rtyh_one_price", {"manual_per_pack": 1.0}, BOX, FEES, CORE)
        self.check("The pack minimum can't be more than the pack maximum.", run_format, "rtyh_one_price",
                   {"pack_min": 5, "pack_max": 3}, BOX, FEES, CORE)


class HitModelTests(unittest.TestCase):
    def test_geometric_one_over_p(self):
        # A flat 1-in-4 chance per pack: on average 1 / 0.25 = 4 packs until a hit.
        m = hit_model([], [], 24, manual_per_pack=0.25)
        self.assertAlmostEqual(m.expected_packs_to_hit(), 4.0)
        self.assertAlmostEqual(m.per_pack_chance(), 0.25)

    def test_fixed_per_box(self):
        # 2 Secrets fixed in a box of 24: (24 + 1) / (2 + 1) = 8.33 packs from a fresh box;
        # chance per pack 2 / 24 = 8.33%.
        m = hit_model(CORE["rarities"], ["Secret Rare"], 24)
        self.assertAlmostEqual(m.expected_packs_to_hit(), 25 / 3)
        self.assertAlmostEqual(m.per_pack_chance(), 2 / 24)
        # Ultra (4) + Secret (2) share the one foil slot, so 6 different packs: 25 / 7 = 3.57; 6 / 24 = 25%
        m = hit_model(CORE["rarities"], ["Ultra Rare", "Secret Rare"], 24)
        self.assertAlmostEqual(m.expected_packs_to_hit(), 25 / 7)
        self.assertAlmostEqual(m.per_pack_chance(), 0.25)

    def test_boxes_hold_exactly_the_fixed_count(self):
        import random
        rng = random.Random(1)
        m = hit_model(CORE["rarities"], ["Ultra Rare", "Secret Rare"], 24)
        for _ in range(500):
            box = m.new_box(rng)
            self.assertEqual(len(box), 24)
            self.assertEqual(sum(box), 6)          # always 6 hits
            self.assertEqual(max(box), 1)          # never two in one pack (one foil slot)

    def test_fraction_of_a_box_becomes_a_chance_per_pack(self):
        # Starlight 0.31 per box: no whole part, 0.31 / 24 = 1.29% per pack, about 1 pack in 77
        m = hit_model(CORE["rarities"], ["Starlight Rare"], 24)
        self.assertEqual(m.fixed, [])
        self.assertAlmostEqual(m.per_pack_chance(), 0.31 / 24)
        self.assertAlmostEqual(m.expected_packs_to_hit(), 24 / 0.31)
        # 2.5 per box: 2 placed + 0.5 / 24 chance, from the same foil slot
        m = hit_model([{"rarity": "X", "per_box": 2.5, "per_pack": None}], ["X"], 24)
        self.assertEqual(m.fixed, [("X", 2)])
        self.assertAlmostEqual(m.slot_chances[0][1], 0.5 / 24)
        self.assertEqual(m.chances, [])
        self.assertAlmostEqual(m.per_pack_chance(), 2.5 / 24)              # the stated rate, exactly

    def test_official_slot_odds_stay_independent(self):
        # A confirmed 1-in-4 per pack (Konami's Rarity Collection odds) is a chance per pack, not "6 per box".
        rows = [{"rarity": "Upgrade", "per_pack": 0.25, "per_box": 6, "confirmed": True}]
        m = hit_model(rows, ["Upgrade"], 24)
        self.assertEqual(m.fixed, [])
        self.assertAlmostEqual(m.expected_packs_to_hit(), 4.0)

    def test_two_tiers_combine(self):
        # Core box, one foil slot: Secret (2 per box) + Starlight (q = 0.31/24 a pack on average).
        # A Starlight only goes into one of the 22 packs without a Secret, at q' = q x 24/22 there, so
        # the average stays q: chance per pack = 2/24 + 0.31/24 = 0.09625 (was 0.09517 when the
        # Starlight could land on top of a Secret).
        q = 0.31 / 24
        q_free = q * 24 / 22
        m = hit_model(CORE["rarities"], ["Secret Rare", "Starlight Rare"], 24)
        self.assertAlmostEqual(m.per_pack_chance(), (2 + 0.31) / 24)
        self.assertAlmostEqual(m.per_pack_chance(), 1 - (22 / 24) * (1 - q_free))
        # expected packs = sum over t of P(no Secret in the first t) x P(no Starlight in those t free packs)
        #                = sum over t of C(24-t, 2) / C(24, 2) x (1 - q')^t
        want = sum((1 - q_free) ** t * math.comb(24 - t, 2) / math.comb(24, 2) for t in range(25))
        self.assertAlmostEqual(m.expected_packs_to_hit(), want)
        self.assertLess(want, 25 / 3)
        self.assertTrue(m.to_dict()["one_foil_slot"])

    def test_one_foil_slot_never_puts_two_hits_in_a_pack(self):
        import random
        rng = random.Random(5)
        m = hit_model(CORE["rarities"], ["Secret Rare", "Starlight Rare"], 24)
        totals = []
        for _ in range(4000):
            box = m.new_box(rng)
            self.assertLessEqual(max(box), 1)                  # one foil slot: never two hits in a pack
            self.assertGreaterEqual(sum(box), 2)               # the 2 Secrets are always there
            totals.append(sum(box))
        # hits per box average 2 + 0.31 (the stated rate); tolerance 3 standard errors
        se = statistics.stdev(totals) / math.sqrt(len(totals))
        self.assertLess(abs(statistics.mean(totals) - 2.31), 3 * se)

    def test_several_upgrade_slots_can_put_two_hits_in_one_pack(self):
        import random
        # Rarity Collection style: Konami's own odds for two different upgrade slots, independent.
        rows = [{"rarity": "Ultra-slot upgrade", "per_pack": 0.3056, "per_box": 8, "confirmed": True},
                {"rarity": "Secret-slot upgrade", "per_pack": 0.25, "per_box": 6, "confirmed": True}]
        m = hit_model(rows, ["Ultra-slot upgrade", "Secret-slot upgrade"], 24)
        self.assertEqual((m.fixed, m.slot_chances), ([], []))
        self.assertAlmostEqual(m.per_pack_chance(), 1 - (1 - 0.3056) * (1 - 0.25))
        rng = random.Random(2)
        doubles = sum(1 for _ in range(1000) for h in m.new_box(rng) if h == 2)
        # 24,000 packs x 0.3056 x 0.25 = about 1,834 packs with both
        self.assertGreater(doubles, 1500)
        self.assertFalse(m.to_dict()["one_foil_slot"])

    def test_missing_zero_and_certain_rates_ask_for_a_manual_rate(self):
        missing = hit_model(CORE["rarities"], ["Ghost Rare"], 24)
        self.assertIn("Type your own chance", missing.warning)
        self.assertIn("Ghost Rare", missing.warning)
        zero = hit_model(CORE["rarities"], ["Never Rare"], 24)
        self.assertIn("0%", zero.warning)
        every = hit_model([{"rarity": "Foil", "per_pack": 1.0, "per_box": 24, "confirmed": True}], ["Foil"], 24)
        self.assertIn("Every pack", every.warning)
        nothing = hit_model(None, ["Secret Rare"], 24)
        self.assertIn("Type your own chance", nothing.warning)
        for m in (missing, zero, every, nothing):
            self.assertFalse(m.usable)
            no_nan(m.to_dict())
        with self.assertRaises(ValidationError) as cm:
            run_format("rtyh_one_price", {"hit_rarities": ["Ghost Rare"]}, BOX, FEES, CORE)
        self.assertEqual(cm.exception.field, "manual_per_pack")
        with self.assertRaises(ValidationError):
            run_format("rtyh_per_pack", {}, BOX, FEES, None)             # no pull data at all
        # ... and a manual rate makes the same request work
        r = run_format("rtyh_one_price", {"hit_rarities": ["Ghost Rare"], "manual_per_pack": 0.1}, BOX,
                       FEES, CORE, runs=200)
        self.assertEqual(r["stats"]["hit_rarities_used"], ["Your own rate"])

    def test_two_hits_in_one_pack(self):
        import random
        # two rarities at 90% each: most packs hold both
        rows = [{"rarity": "A", "per_pack": 0.9, "per_box": None}, {"rarity": "B", "per_pack": 0.9, "per_box": None}]
        m = hit_model(rows, ["A", "B"], 24)
        self.assertAlmostEqual(m.per_pack_chance(), 0.99)
        box = m.new_box(random.Random(3))
        self.assertEqual(max(box), 2)
        r = run_format("rtyh_one_price", {"hit_rarities": ["A", "B"], "run_price_typical_cents": 1000}, BOX,
                       FEES, {"packs_per_box": 24, "rarities": rows}, runs=300)
        self.assertGreater(r["stats"]["multi_hit_packs_mean"], 10)          # about 0.81 x 24 = 19 packs
        # a double hit ends a "2 hits needed" run in one pack
        r2 = run_format("rtyh_one_price", {"hit_rarities": ["A", "B"], "target_hits": 2,
                                           "run_price_typical_cents": 1000}, BOX, FEES,
                        {"packs_per_box": 24, "rarities": rows}, runs=300)
        self.assertLess(r2["stats"]["avg_packs_per_run"], 1.5)

    def test_simulated_packs_until_a_hit_match_the_exact_average(self):
        # Tolerance: 3 standard errors of the simulated mean (see the top of this file).
        cases = [
            (hit_model([], [], 24, manual_per_pack=1 / 12), 12.0),                       # 1 / p
            (hit_model(CORE["rarities"], ["Secret Rare"], 24), 25 / 3),                  # (n+1)/(k+1)
            (hit_model(CORE["rarities"], ["Ultra Rare", "Secret Rare"], 24), 25 / 7),
        ]
        mixed = hit_model(CORE["rarities"], ["Secret Rare", "Starlight Rare"], 24)
        cases.append((mixed, mixed.expected_packs_to_hit()))
        for model, exact in cases:
            got = simulate_packs_to_hit(model, sims=10000, seed=20261202)
            se = statistics.stdev(got) / math.sqrt(len(got))
            self.assertLess(abs(statistics.mean(got) - exact), 3 * se,
                            f"mean {statistics.mean(got):.4f} vs exact {exact:.4f}, 3 SE = {3 * se:.4f}")


class Formats(unittest.TestCase):
    def test_specs_shape(self):
        specs = calc.format_specs()
        ids = [s["id"] for s in specs]
        self.assertEqual(ids, ["single_packs", "rtyh_one_price", "rtyh_per_pack", "pack_break",
                               "type_break", "rip_singles", "sell_sealed", "bundles", "giveaway_plan", "pack_battle",
                               "hit_or_refund"])
        types = {"cents", "int", "bps", "choice", "bool", "prob", "decimal", "rarities", "mix"}
        for s in specs:
            self.assertTrue(s["name"] and s["summary"])
            for p in s["params"]:
                self.assertEqual(set(p), {"key", "label", "help", "type", "default", "min", "max", "choices"})
                self.assertIn(p["type"], types)
                self.assertTrue(p["label"] and p["help"])
                if p["type"] == "choice":
                    self.assertIn(p["default"], p["choices"])
            if not s["allowed"]:
                self.assertEqual(s["params"], [])
                self.assertIn("https://help.whatnot.com/", s["rule"])
        no_nan(specs)

    def test_not_allowed_formats_have_no_calculator(self):
        for fid, words in (("pack_battle", "Product wars"), ("hit_or_refund", "guarantees")):
            r = run_format(fid, {}, BOX, FEES)
            self.assertFalse(r["allowed"])
            self.assertIsNone(r["expected"])
            self.assertIn(words, r["rule"])

    def test_fixed_price_single_packs_by_hand(self):
        # 24 packs at a fixed $10.00, each to a different buyer (first purchase), box cost $50.00.
        # One order: commission 80; buyer paid 1000 + 83 (82.5) + 447 + 37 = 1567;
        # processing 45 (45.44) + 30 = 75; fee tax 5 (4.95); keeps 1000 - 80 - 75 - 5 = 840.
        # Show: money 24000; fees 24 x 160 = 3840; product 5000; profit 24 x 840 - 5000 = 15160.
        r = run_format("single_packs", {"mode": "bin", "price_typical_cents": 1000}, BOX, FEES, runs=200)
        e = r["expected"]
        self.assertEqual(e["money_in_cents"], 24000)
        self.assertEqual(e["fees"], {"commission_cents": 1920, "processing_cents": 1800,
                                     "fee_tax_cents": 120, "total_cents": 3840})
        self.assertEqual(e["net_profit_cents"], 15160)
        self.assertEqual(e["profit_per_pack_cents"], 632)                  # 15160 / 24 = 631.67
        self.assertEqual(e["margin_bps"], 6317)                            # 15160 / 24000 = 63.17%
        self.assertEqual(e["packs_used"], 24.0)
        self.assertEqual(r["exact"]["net_profit_cents"], 15160)
        s = r["sim"]
        self.assertEqual((s["p10_cents"], s["p50_cents"], s["p90_cents"], s["min_cents"], s["max_cents"]),
                         (15160,) * 5)
        self.assertEqual(s["p_loss"], 0.0)
        self.assertEqual(len(s["histogram"]), 20)
        self.assertEqual(sum(b["count"] for b in s["histogram"]), 200)

    def test_one_buyer_takes_everything(self):
        # Same show, but one buyer takes all 24: one shipping charge.
        # First order keeps 840; the other 23: buyer paid 1083; processing 31 (31.41) + 30 = 61;
        # fee tax 4 (4.03); keeps 1000 - 80 - 61 - 4 = 855. Profit 840 + 23 x 855 - 5000 = 15505.
        fees = FeeSettings(supplies_cents=50)                              # one package: supplies once
        r = run_format("single_packs", {"mode": "bin", "price_typical_cents": 1000, "packs_per_buyer": 24},
                       BOX, fees, runs=50)
        self.assertEqual(r["expected"]["net_profit_cents"], 15505 - 50)
        self.assertEqual(r["expected"]["costs"]["supplies_cents"], 50)
        self.assertEqual(r["stats"]["shipments_mean"], 1.0)

    def test_break_even_fixed_price_by_hand(self):
        # Cost 240 a pack, every pack to a new buyer. Find the lowest price that keeps 240 or more.
        # $3.23: commission 26 (25.84); buyer paid 323 + 27 + 484 = 834; processing 24 + 30 = 54;
        #        fee tax 4 (3.56); keeps 323 - 26 - 54 - 4 = 239  -> 1 cent short
        # $3.24: commission 26 (25.92); buyer paid 324 + 27 + 484 = 835; processing 24 + 30 = 54;
        #        fee tax 4; keeps 324 - 26 - 54 - 4 = 240          -> breaks even
        self.assertEqual(order_fees(323, FEES, True)["seller_keeps_cents"], 239)
        self.assertEqual(order_fees(324, FEES, True)["seller_keeps_cents"], 240)
        r = run_format("single_packs", {"mode": "bin", "price_typical_cents": 500}, BOX240, FEES, runs=200)
        self.assertEqual(r["break_even"]["price_cents"], 324)
        self.assertEqual(r["break_even"]["unit"], "per pack")
        at = run_format("single_packs", {"mode": "bin", "price_typical_cents": 324}, BOX240, FEES, runs=50)
        below = run_format("single_packs", {"mode": "bin", "price_typical_cents": 323}, BOX240, FEES, runs=50)
        self.assertEqual(at["expected"]["net_profit_cents"], 0)
        self.assertEqual(at["sim"]["p_loss"], 0.0)          # a profit of exactly 0 is not a loss (M28)
        self.assertEqual(below["expected"]["net_profit_cents"], -24)
        self.assertEqual(below["sim"]["p_loss"], 1.0)

    def test_break_even_with_random_prices_sits_on_the_zero_line(self):
        params = {"price_low_cents": 200, "price_typical_cents": 300, "price_high_cents": 500,
                  "packs_per_buyer": 2.5}
        be = run_format("single_packs", params, BOX, FEES, runs=2000)["break_even"]["price_cents"]

        def profit_at(typical):
            d = typical - 300
            p = {"price_low_cents": 200 + d, "price_typical_cents": typical, "price_high_cents": 500 + d,
                 "packs_per_buyer": 2.5}
            return run_format("single_packs", p, BOX, FEES, runs=2000)["expected"]["net_profit_cents"]
        self.assertGreaterEqual(profit_at(be), -2)         # 2 cents: rounding of the reported parts
        self.assertLess(profit_at(be - 1), 2)

    def test_simulated_money_matches_the_exact_average(self):
        # Tolerance: 3 standard errors of the simulated mean + 2 cents of rounding.
        cases = [
            ("single_packs", {"price_low_cents": 200, "price_typical_cents": 300, "price_high_cents": 600},
             CASE),
            ("single_packs", {"mode": "bin", "price_low_cents": 250, "price_typical_cents": 400,
                              "price_high_cents": 450, "sell_through_bps": 8000, "refund_bps": 500,
                              "packs_per_buyer": 1.7, "giveaways": 3, "promo_cents": 500, "kept_packs": 4},
             BOX),
            ("pack_break", {"slot_price_low_cents": 300, "slot_price_typical_cents": 500,
                            "slot_price_high_cents": 900, "sell_through_bps": 9000, "slots_per_buyer": 2},
             BOX),
            ("pack_break", {"slot_price_typical_cents": 500, "sell_through_bps": 9700, "unsold": "cancel"},
             BOX),
            ("type_break", {"spots": 12, "spot_price_low_cents": 400, "spot_price_typical_cents": 700,
                            "spot_price_high_cents": 1500, "sell_through_bps": 8500,
                            "unsold_value_cents": 150, "refund_bps": 300}, BOX),
            ("giveaway_plan", {"giveaways": 5, "giveaway_prize_cents": 300, "giveaway_bundled_bps": 4000},
             BOX),
        ]
        fees = FeeSettings(supplies_cents=40, seller_shipping_cents=10)
        for fid, params, batch in cases:
            r = run_format(fid, params, batch, fees)
            exact = r["exact"]["net_profit_cents"]
            se = r["sim"]["sd_cents"] / math.sqrt(r["sim"]["runs"])
            self.assertLessEqual(abs(r["expected"]["net_profit_cents"] - exact), 3 * se + 2,
                                 f"{fid}: simulated {r['expected']['net_profit_cents']} vs exact {exact}, "
                                 f"3 SE = {3 * se:.1f}")
            no_nan(r)

    def test_result_shape_and_adding_up(self):
        r = run_format("rtyh_one_price", {"giveaways": 2, "promo_cents": 300, "refund_bps": 200}, CASE,
                       FeeSettings(supplies_cents=30), CORE, runs=1000)
        self.assertEqual(set(r), {"format", "allowed", "label", "params", "expected", "exact", "break_even",
                                  "sim", "stats", "warnings", "summary"})
        e = r["expected"]
        self.assertEqual(e["fees"]["total_cents"], e["fees"]["commission_cents"]
                         + e["fees"]["processing_cents"] + e["fees"]["fee_tax_cents"])
        c = e["costs"]
        self.assertEqual(c["total_cents"], c["product_cents"] + c["shipping_cents"] + c["supplies_cents"]
                         + c["giveaways_cents"] + c["promo_cents"] + c["refunds_cents"])
        self.assertEqual(e["net_profit_cents"], e["money_in_cents"] - e["fees"]["total_cents"]
                         - c["total_cents"] + e["kept_value_cents"])
        self.assertEqual(r["sim"]["mean_cents"], e["net_profit_cents"])
        s = r["sim"]
        self.assertTrue(s["min_cents"] <= s["p10_cents"] <= s["p50_cents"] <= s["p90_cents"] <= s["max_cents"])
        self.assertEqual(sum(b["count"] for b in s["histogram"]), 1000)
        self.assertLessEqual(s["histogram"][0]["from_cents"], s["min_cents"])
        self.assertGreater(s["histogram"][-1]["to_cents"], s["max_cents"])
        for key in ("avg_packs_per_run", "p_first_pack_hit", "p_run_over_2x_avg", "p95_packs_per_run",
                    "p_out_of_stock", "out_of_stock_cost_cents", "runs_completed_mean",
                    "multi_hit_packs_mean"):
            self.assertIn(key, r["stats"])
        self.assertIn("expected profit", r["summary"])
        self.assertIn("chance of a loss", r["summary"])
        self.assertIn("estimate", r["summary"])
        self.assertNotIn("guaranteed", no_nan(r).lower())

    def test_same_inputs_same_answer(self):
        a = run_format("rtyh_one_price", {}, BOX, FEES, CORE, runs=500)
        b = run_format("rtyh_one_price", {}, BOX, FEES, CORE, runs=500)
        c = run_format("rtyh_one_price", {}, BOX, FEES, CORE, runs=500, seed=7)
        self.assertEqual(a, b)
        self.assertEqual(a["sim"]["seed"], 20261202)
        self.assertNotEqual(a["sim"]["histogram"], c["sim"]["histogram"])

    def test_rtyh_pack_maximum_of_one_by_hand(self):
        # Pack maximum 1: every run opens exactly one pack, so 24 runs at a fixed $10.00.
        # Each run keeps 840 (worked above): profit 24 x 840 - 5000 = 15160, whatever gets pulled.
        r = run_format("rtyh_one_price", {"run_price_typical_cents": 1000, "pack_max": 1}, BOX, FEES, CORE,
                       runs=300)
        self.assertEqual(r["expected"]["net_profit_cents"], 15160)
        self.assertEqual(r["stats"]["avg_packs_per_run"], 1.0)
        self.assertEqual(r["stats"]["runs_completed_mean"], 24.0)
        self.assertEqual(r["stats"]["p_out_of_stock"], 0.0)
        self.assertEqual(r["break_even"]["unit"], "per run")

    def test_rtyh_first_run_matches_the_box_formula(self):
        # One run from a fresh case, Secret only: (24 + 1) / (2 + 1) = 8.33 packs on average.
        r = run_format("rtyh_one_price", {"hit_rarities": ["Secret Rare"], "runs": 1,
                                          "run_price_typical_cents": 3000}, CASE, FEES, CORE)
        self.assertAlmostEqual(r["exact"]["expected_packs_first_run"], 25 / 3, places=3)
        self.assertAlmostEqual(r["exact"]["expected_packs_per_run_long"], 12.0, places=3)
        self.assertAlmostEqual(r["stats"]["avg_packs_per_run"], 25 / 3, delta=0.2)   # 3 SE is about 0.17
        self.assertEqual(r["stats"]["p_out_of_stock"], 0.0)
        self.assertAlmostEqual(r["stats"]["p_first_pack_hit"], 2 / 24, delta=0.01)
        # the product cost counted is only the packs opened: about 8.33 x 208.33 = 1736
        self.assertAlmostEqual(r["expected"]["costs"]["product_cents"], 1736, delta=45)
        self.assertAlmostEqual(r["expected"]["packs_used"], 25 / 3, delta=0.2)

    def test_hit_in_the_first_pack(self):
        r = run_format("rtyh_one_price", {"manual_per_pack": 0.999, "run_price_typical_cents": 1000}, BOX,
                       FEES, CORE, runs=300)
        self.assertGreater(r["stats"]["p_first_pack_hit"], 0.99)
        self.assertLess(r["stats"]["avg_packs_per_run"], 1.01)
        # a pack minimum still opens that many packs
        r = run_format("rtyh_one_price", {"manual_per_pack": 0.999, "run_price_typical_cents": 1000,
                                          "pack_min": 3}, BOX, FEES, CORE, runs=300)
        self.assertGreaterEqual(r["stats"]["avg_packs_per_run"], 3.0)

    def test_out_of_stock_refund(self):
        # 3 packs, a 1% chance per pack, one run at $20: the product almost always runs out.
        # Then: no money in, the 3 packs are gone (3 x 208.33 = 625) and the refund costs the
        # processing fee and its tax plus the buyer's shipping:
        # buyer paid 2000 + 165 + 447 + 37 = 2649; processing 77 (76.82) + 30 = 107; fee tax 7 (7.06);
        # refund cost 107 + 7 + 447 = 561. Show result -625 - 561 = -1186.
        params = {"packs": 3, "manual_per_pack": 0.01, "runs": 1, "run_price_typical_cents": 2000}
        r = run_format("rtyh_one_price", params, BOX, FEES, CORE, runs=2000)
        self.assertGreater(r["stats"]["p_out_of_stock"], 0.95)
        self.assertEqual(r["sim"]["p50_cents"], -1186)
        self.assertEqual(r["sim"]["min_cents"], -1186)
        self.assertGreater(r["expected"]["costs"]["refunds_cents"], 500)
        self.assertGreater(r["stats"]["out_of_stock_cost_cents"], 1100)
        self.assertEqual(r["expected"]["packs_used"], r["stats"]["packs_opened_mean"])
        no_nan(r)

    def test_out_of_stock_open_more(self):
        params = {"packs": 3, "manual_per_pack": 0.2, "runs": 1, "run_price_typical_cents": 2000,
                  "out_of_stock": "open_more", "extra_pack_cents": 400}
        r = run_format("rtyh_one_price", params, BOX, FEES, CORE, runs=2000)
        # the run always finishes; P(no hit in 3 packs) = 0.8^3 = 51.2% of shows need extra packs
        self.assertEqual(r["stats"]["runs_completed_mean"], 1.0)
        self.assertAlmostEqual(r["stats"]["p_out_of_stock"], 0.512, delta=0.04)
        self.assertGreater(r["stats"]["extra_packs_mean"], 1.0)             # 0.512 x 5 = 2.56 on average
        self.assertEqual(r["expected"]["costs"]["refunds_cents"], 0)
        self.assertAlmostEqual(r["stats"]["avg_packs_per_run"], 5.0, delta=0.4)     # 1 / 0.2
        no_nan(r)

    def test_rtyh_per_pack_sells_every_pack(self):
        r = run_format("rtyh_per_pack", {"price_typical_cents": 500, "hit_rarities": ["Secret Rare"]}, BOX,
                       FEES, CORE, runs=1000)
        self.assertEqual(r["expected"]["money_in_cents"], 24 * 500)
        self.assertEqual(r["stats"]["packs_sold"], 24)
        # 2 Secrets a box: chases end at each Secret, a 3rd chase starts unless the last pack was a hit
        self.assertGreater(r["stats"]["chases_mean"], 2.5)
        self.assertLessEqual(r["stats"]["chases_mean"], 3.0)
        self.assertAlmostEqual(r["exact"]["expected_packs_first_run"], 25 / 3, places=3)

    def test_pack_break_cancel(self):
        # Sell-through 0: nothing sells, the break is cancelled, nothing is lost.
        r = run_format("pack_break", {"slot_price_typical_cents": 500, "sell_through_bps": 0,
                                      "unsold": "cancel"}, BOX, FEES, runs=100)
        self.assertEqual(r["expected"]["net_profit_cents"], 0)
        self.assertEqual(r["stats"]["p_cancelled"], 1.0)
        self.assertIsNone(r["break_even"]["price_cents"])
        # Half sell: always cancelled; each sold $5 slot costs max($3, 3% = 15c) = 300 in cancellation fees
        r = run_format("pack_break", {"slots": 2, "slot_price_typical_cents": 500, "sell_through_bps": 5000,
                                      "unsold": "cancel"}, BOX, FEES, runs=4000)
        # exact: P(0 sold) 25% -> 0; P(1 sold) 50% -> -300; P(2 sold) 25% -> 2 x 396 - 417 = 375 (first
        # purchases keep 396 each, product 2 x 208.33): -150 + 93.83 = -56
        self.assertEqual(r["exact"]["net_profit_cents"], -56)
        self.assertEqual(r["sim"]["min_cents"], -300)
        self.assertEqual(r["sim"]["max_cents"], 375)

    def test_giveaway_plan_by_hand(self):
        # 4 giveaways, prize $2.00 each, 25% of winners also bought, label $4.47, supplies $0.50:
        # 4 x (200 + 0.75 x 497) = 2291
        fees = FeeSettings(supplies_cents=50)
        r = run_format("giveaway_plan", {"giveaways": 4, "giveaway_prize_cents": 200,
                                         "giveaway_bundled_bps": 2500}, BOX, fees)
        self.assertEqual(r["exact"]["net_profit_cents"], -2291)
        self.assertEqual(r["sim"]["p_loss"], 1.0)
        self.assertEqual(r["sim"]["min_cents"], -(4 * 200 + 4 * 497))
        self.assertEqual(r["sim"]["max_cents"], -(4 * 200))
        self.assertIsNone(r["break_even"]["price_cents"])
        self.assertEqual(r["expected"]["fees"]["total_cents"], 0)

    def test_odd_inputs_never_give_nan_or_infinity(self):
        free = dict(BOX, price_paid_cents=0)
        cases = [
            ("single_packs", {"price_typical_cents": 1}, free),
            ("single_packs", {"kept_packs": 24}, BOX),                         # nothing sold
            ("single_packs", {"mode": "bin", "sell_through_bps": 0}, BOX),
            ("single_packs", {"refund_bps": 10000}, BOX),                      # everything refunded
            ("single_packs", {"price_typical_cents": 100000000}, BOX),
            ("pack_break", {"sell_through_bps": 0}, BOX),
            ("type_break", {"spots": 1, "sell_through_bps": 0}, BOX),
            ("type_break", {"spots": 1000}, free),
            ("rtyh_one_price", {"manual_per_pack": 0.000001}, BOX),
            ("rtyh_one_price", {"manual_per_pack": 0.999999, "target_hits": 100}, BOX),
            ("rtyh_one_price", {"packs": 1, "pack_min": 5}, BOX),
            ("rtyh_per_pack", {"packs": 1, "refund_bps": 5000}, free),
            ("giveaway_plan", {"giveaways": 1000, "giveaway_prize_cents": 0, "giveaway_bundled_bps": 10000},
             BOX),
        ]
        for fid, params, batch in cases:
            r = run_format(fid, params, batch, FEES, CORE, runs=200)
            text = no_nan(r)
            for bad in ("NaN", "Infinity", "undefined"):
                self.assertNotIn(bad, text)
            self.assertIsInstance(r["expected"]["net_profit_cents"], int)
            self.assertIsInstance(r["expected"]["margin_bps"], int)
        # nothing sold: margin and profit per pack are 0, not a division by zero
        r = run_format("single_packs", {"kept_packs": 24}, BOX, FEES, runs=100)
        self.assertEqual((r["expected"]["margin_bps"], r["expected"]["profit_per_pack_cents"],
                          r["expected"]["money_in_cents"]), (0, 0, 0))
        self.assertIsNone(r["break_even"]["price_cents"])

    def test_auction_floor(self):
        # 24 packs all sold at the $1 start, each to a new buyer: 24 x 42 - 5000 = -3992
        r = run_format("single_packs", {"price_typical_cents": 400}, BOX, FEES, runs=100)
        self.assertEqual(r["stats"]["auction_floor_profit_cents"], -3992)

    def test_compare(self):
        out = compare(BOX, FEES, CORE, {
            "single_packs": {"price_typical_cents": 400},
            "rtyh_one_price": {},
            "pack_break": {"slot_price_typical_cents": 500},
            "rtyh_per_pack": {"hit_rarities": ["Ghost Rare"]},        # no data: carries an error
            "pack_battle": {},
        }, runs=500)
        by = {r["format"]: r for r in out["results"]}
        self.assertEqual(len(out["results"]), 5)
        self.assertIn("error", by["rtyh_per_pack"])
        self.assertFalse(by["pack_battle"]["allowed"])
        ranked = [r for r in out["results"] if r.get("expected")]
        best = max(ranked, key=lambda r: r["expected"]["net_profit_cents"])
        self.assertEqual(out["best_expected"], best["format"])
        safest = min(ranked, key=lambda r: (r["sim"]["p_loss"], -r["sim"]["p10_cents"]))
        self.assertEqual(out["lowest_risk"], safest["format"])
        # both fixed-price formats never lose: the tie on chance of a loss goes to the higher 10th percentile
        self.assertEqual(out["lowest_risk"], "pack_break")
        no_nan(out)
        everything = compare(BOX, FEES, CORE, None, runs=100)
        self.assertEqual(len(everything["results"]), 10)
        singles = next(r for r in everything["results"] if r["format"] == "rip_singles")
        self.assertIn("Update prices", singles["error"])       # no card prices in this entry: a clear reason


def keep(price, first, fees=FEES):
    """What one order keeps, straight from order_fees (not from the simulation's own tables)."""
    return order_fees(price, fees, first)["seller_keeps_cents"]


def refund_cost(price, first, fees=FEES):
    """What refunding one order costs: the processing fee + its tax stay lost, a first order's shipping
    goes back (RESEARCH.md section 1). Worked out from order_fees, independent of the simulation."""
    r = order_fees(price, fees, first)
    return r["processing_cents"] + r["fee_tax_cents"] + (fees.buyer_shipping_cents if first else 0)


class ReviewFixes(unittest.TestCase):
    """specs/VERDICT-calc.md findings 1-5 (finding 7 is in HitModelTests)."""

    # ---- finding 1: open more + a set number of runs had no limit
    def test_open_more_that_would_take_too_many_packs_is_refused(self):
        import time
        start = time.perf_counter()
        # the judge's input: 1 hit in 1,000 packs, 50 runs: about 50,000 packs in one show
        with self.assertRaises(ValidationError) as cm:
            run_format("rtyh_one_price", {"manual_per_pack": 0.001, "runs": 50, "out_of_stock": "open_more"},
                       BOX, FEES, CORE)
        self.assertEqual(cm.exception.field, "runs")
        self.assertIn("about 50,000 packs in one show", str(cm.exception))
        self.assertIn(f"{calc.MAX_SHOW_PACKS:,}", str(cm.exception))
        # runs = 0: the last run alone would need about 10,000 packs
        with self.assertRaises(ValidationError) as cm:
            run_format("rtyh_one_price", {"manual_per_pack": 0.0001, "out_of_stock": "open_more"}, BOX, FEES,
                       CORE)
        self.assertEqual(cm.exception.field, "out_of_stock")
        self.assertLess(time.perf_counter() - start, 1.0)           # refused at once, nothing simulated

    def test_a_show_stops_at_the_pack_limit(self):
        # 9 runs at 1 hit in 1,000 packs: 9,000 packs on average, allowed, but many shows reach the
        # 10,000-pack show limit (MAX_SHOW_PACKS, twice the 5,000-pack stock limit).
        r = run_format("rtyh_one_price", {"manual_per_pack": 0.001, "runs": 9, "out_of_stock": "open_more"},
                       BOX, FEES, CORE, runs=300)
        st = r["stats"]
        self.assertGreater(st["p_show_pack_limit"], 0.1)
        self.assertLessEqual(st["packs_opened_mean"], calc.MAX_SHOW_PACKS)
        self.assertLess(st["runs_completed_mean"], 9)
        self.assertTrue(any(f"{calc.MAX_SHOW_PACKS:,}" in w for w in r["warnings"]))
        no_nan(r)
        # One run at 1 hit in 6,000 packs (6,000 on average, allowed): it reaches 10,000 packs with chance
        # (1 - 1/6000)^9976 = 19%. There the run is stopped and refunded instead of opening on and on.
        r = run_format("rtyh_one_price", {"manual_per_pack": 1 / 6000, "runs": 1, "out_of_stock": "open_more",
                                          "run_price_typical_cents": 50000}, BOX, FEES, CORE, runs=300)
        self.assertGreater(r["stats"]["p_show_pack_limit"], 0.1)
        self.assertGreater(r["expected"]["costs"]["refunds_cents"], 0)
        self.assertLessEqual(r["stats"]["packs_opened_mean"], calc.MAX_SHOW_PACKS)

    # ---- finding 2: packs per run left out the run cut off by running out
    def test_packs_per_run_counts_the_run_cut_off_by_running_out(self):
        # One box, 1 hit in 12 packs, runs sold until the box is gone, then that buyer is refunded.
        # A run takes 1 / p = 12 packs on average; counting only the runs that finished gave 7.15.
        # Tolerance 3 standard errors: a run's packs spread sd = sqrt(1 - p) / p = 11.5 over about
        # 29,000 runs gives 0.07, so 0.2.
        r = run_format("rtyh_one_price", {"manual_per_pack": 1 / 12}, BOX, FEES, CORE)
        st = r["stats"]
        self.assertAlmostEqual(st["avg_packs_per_run"], 12.0, delta=0.2)
        # the last run is cut off unless pack 24 holds a hit: 11/12 of shows (3 SE = 0.0083)
        self.assertAlmostEqual(st["cut_off_runs_mean"], 11 / 12, delta=0.0083)
        # runs finished = hits in 24 packs = 24 / 12 = 2 (sd 1.35, 3 SE = 0.04)
        self.assertAlmostEqual(st["runs_completed_mean"], 2.0, delta=0.04)
        self.assertLess(st["cut_off_run_packs_opened_mean"], 24)
        self.assertEqual(st["product_cost_per_run_cents"], int(st["avg_packs_per_run"] * 5000 / 24 + 0.5))
        # the same for "per pack": the chase the product cut off counts at its full length
        r = run_format("rtyh_per_pack", {"manual_per_pack": 1 / 12}, BOX, FEES, CORE)
        self.assertAlmostEqual(r["stats"]["avg_packs_per_chase"], 12.0, delta=0.2)

    # ---- finding 3: a tiny typed chance crashed
    def test_a_tiny_typed_chance_gives_a_message_not_a_crash(self):
        for p in (9.99e-7, 1e-17, 1e-310):
            for fid in ("rtyh_one_price", "rtyh_per_pack"):
                with self.assertRaises(ValidationError) as cm:
                    run_format(fid, {"manual_per_pack": p}, BOX, FEES, CORE, runs=50)
                self.assertEqual(str(cm.exception), "That chance is too small to work with: type at least "
                                                     "0.0001%.")
                self.assertEqual(cm.exception.field, "manual_per_pack")
        # 0.0001% itself works, in both formats, with no NaN or Infinity
        for fid in ("rtyh_one_price", "rtyh_per_pack"):
            r = run_format(fid, {"manual_per_pack": 1e-6}, BOX, FEES, CORE, runs=200)
            no_nan(r)
            self.assertAlmostEqual(r["exact"]["expected_packs_per_run_long"], 1e6)

    def test_tiny_chances_from_data_ask_for_your_own(self):
        import random
        rows = [{"rarity": "Ghostly", "per_pack": 1e-9, "per_box": None, "confirmed": True}]
        m = hit_model(rows, ["Ghostly"], 24)
        self.assertFalse(m.usable)
        self.assertIn("Type your own chance", m.warning)
        # a pack-by-pack draw never breaks on a chance far too small to show up
        rng = random.Random(1)
        for p in (1e-17, 1e-310, 5e-324):
            self.assertEqual(calc.HitModel(packs_per_box=24, chances=[("x", p)]).new_box(rng), [0] * 24)

    # ---- finding 4: a live refund was $4.47 cheaper than the same refund in the prediction
    def test_live_refund_of_a_first_purchase_matches_the_simulation(self):
        # $5 to a new buyer, then refunded. By hand: the money (500) and commission (40) go back; the
        # processing fee 60 and its tax 4 stay lost; the buyer's shipping 447 goes back: -511.
        events = [{"type": "sale", "price_cents": 500, "new_buyer": True, "packs": 1},
                  {"type": "refund", "price_cents": 500, "new_buyer": True}]
        s = live_summary(events, FEES, 0)
        self.assertEqual(s["net_profit_cents"], -(60 + 4 + 447))
        self.assertEqual(s["net_profit_cents"], -refund_cost(500, True))
        self.assertEqual(s["net_profit_cents"], -calc._FeeTables(FEES).refund[1][500])   # what the sim charges
        self.assertEqual(s["refund_shipping_cents"], 447)
        # a later purchase: only the processing fee 46 and its tax 3 are lost
        events = [{"type": "sale", "price_cents": 500, "new_buyer": False, "packs": 1},
                  {"type": "refund", "price_cents": 500}]
        s = live_summary(events, FEES, 0)
        self.assertEqual(s["net_profit_cents"], -(46 + 3))
        self.assertEqual(s["net_profit_cents"], -calc._FeeTables(FEES).refund[0][500])
        with self.assertRaises(ValidationError) as cm:
            live_summary([{"type": "refund", "price_cents": 500, "new_buyer": "yes"}], FEES, 0)
        self.assertEqual(cm.exception.field, "new_buyer")

    # ---- finding 5: break-even could be 2 cents above the lowest
    def test_break_even_is_the_lowest_price_cost_221(self):
        # Cost 221 a pack (24 x 221 = 5304), fixed price, every pack to a new buyer.
        # $3.01: commission 24 (24.08); buyer paid 301 + 25 (24.83) + 447 + 37 = 810;
        #        processing 23 (23.49) + 30 = 53; fee tax 3 (3.498); keeps 301-24-53-3 = 221
        # $3.02: commission 24; buyer paid 302 + 25 + 484 = 811; processing 24 (23.52) + 30 = 54;
        #        fee tax 4 (3.56); keeps 302-24-54-4 = 220   <- a loss, although the price went up
        # $3.03: keeps 303-24-54-4 = 221. Bisection used to land on 303; the lowest is 301.
        self.assertEqual((keep(301, True), keep(302, True), keep(303, True)), (221, 220, 221))
        self.assertLess(keep(300, True), 221)
        box = dict(BOX, price_paid_cents=221 * 24)
        r = run_format("single_packs", {"mode": "bin", "price_typical_cents": 500}, box, FEES, runs=200)
        self.assertEqual(r["break_even"]["price_cents"], 301)

    def test_break_even_matches_brute_force_on_fixed_prices(self):
        # Every cost per pack from 50 to 1,500 cents, one pack per buyer and 24 packs to one buyer:
        # the reported break-even must be the lowest price that keeps the cost, found by trying them all.
        top = 2200
        k1 = [None] + [keep(p, True) for p in range(1, top)]
        k0 = [None] + [keep(p, False) for p in range(1, top)]
        for cost in range(50, 1501, 7):
            box = dict(BOX, price_paid_cents=cost * 24)
            for per_buyer, ok in ((1, lambda p: k1[p] >= cost),
                                  (24, lambda p: k1[p] + 23 * k0[p] >= 24 * cost)):
                want = next(p for p in range(1, top) if ok(p))
                got = run_format("single_packs", {"mode": "bin", "price_typical_cents": 500,
                                                  "packs_per_buyer": per_buyer}, box, FEES, runs=1)
                self.assertEqual(got["break_even"]["price_cents"], want, f"cost {cost}, {per_buyer} per buyer")

    def test_break_even_reprices_refunds_and_cancellations(self):
        # A made-up show with fixed orders, so the lowest break-even price can be found by hand-made brute
        # force from order_fees: 10 first orders and 5 later ones kept, 20 refunded first orders and 3
        # refunded later ones, product 3,000; and a second show adding 4 cancelled slots.
        def run(cancelled):
            def sim(rng):
                return ([500] * 10, [500] * 5, [500] * 20, [500] * 3, [500] * cancelled, 3000, 0, 0, 0, 0, 0, 38)
            return calc._run_sim(sim, FEES, 3, 1, 500)[2]

        def brute(cancelled):
            def profit(p):
                cancel_fee = max(FEES.cancel_fee_min_cents, pct(p, FEES.cancel_fee_bps))
                return (10 * keep(p, True) + 5 * keep(p, False) - 20 * refund_cost(p, True)
                        - 3 * refund_cost(p, False) - cancelled * cancel_fee - 3000)
            return next(p for p in range(1, 100000) if profit(p) >= 0)
        self.assertEqual(run(0), brute(0))          # kills M9 (refunds not re-priced when the price moves)
        self.assertEqual(run(4), brute(4))          # kills M10 (cancellation fees left out)
        self.assertGreater(brute(4), brute(0))

    def test_break_even_with_refunds_scans_far_enough(self):
        # With refunded orders the profit dips further when the price rises (a refund's processing fee
        # grows with the price), so the lowest break-even can sit several cents below the bisection's
        # answer: one kept later order and two refunded later ones, fixed cost 102: bisection lands on
        # 245, the lowest is 238. Checked against brute force over a grid of such shows.
        def be(n1, n0, r1, r0, fixed):
            def sim(rng):
                return [500] * n1, [500] * n0, [500] * r1, [500] * r0, [], fixed, 0, 0, 0, 0, 0, 1
            return calc._run_sim(sim, FEES, 1, 1, 500)[2]

        def brute(n1, n0, r1, r0, fixed):
            return next(p for p in range(1, 100000)
                        if n1 * keep(p, True) + n0 * keep(p, False) - r1 * refund_cost(p, True)
                        - r0 * refund_cost(p, False) - fixed >= 0)
        self.assertEqual(be(0, 1, 0, 2, 102), 238)
        for n1, n0, r1, r0 in ((0, 1, 0, 2), (1, 1, 1, 2), (2, 0, 2, 1), (1, 2, 0, 2)):
            for fixed in range(100, 1300, 41):
                self.assertEqual(be(n1, n0, r1, r0, fixed), brute(n1, n0, r1, r0, fixed),
                                 (n1, n0, r1, r0, fixed))


class MutantKillers(unittest.TestCase):
    """Tests for the mutants that survived in specs/REVIEW-tests.md, each named in a comment."""

    def test_simulated_money_against_an_independent_exact_value(self):
        # Kills M1 (packages floored), M25 (a later order's refund free), M26 (sell-through ignored),
        # M23 (default giveaway prize 0). The exact value here is built from order_fees and the binomial
        # chances directly, not from calc's own tables or _exact_simple.
        # Buy it now, fixed $4.00, 24 packs, 75% sell, 2.5 packs per buyer, 20% of orders refunded,
        # 3 giveaways at the default prize (the cost of a pack, 5000/24 -> 208), 40% of winners bought.
        fees = FeeSettings(supplies_cents=40, seller_shipping_cents=10)
        params = {"mode": "bin", "price_typical_cents": 400, "sell_through_bps": 7500, "packs_per_buyer": 2.5,
                  "refund_bps": 2000, "giveaways": 3, "giveaway_bundled_bps": 4000}
        r = run_format("single_packs", params, BOX, fees)
        k1, k0 = keep(400, True, fees), keep(400, False, fees)
        c1, c0 = refund_cost(400, True, fees), refund_cost(400, False, fees)
        net = money = 0.0
        for n in range(25):
            pn = math.comb(24, n) * 0.75 ** n * 0.25 ** (24 - n)
            s = max(1, min(n, math.floor(n / 2.5 + 0.5))) if n else 0   # packages: n / 2.5, rounded
            net += pn * (s * (0.8 * k1 - 0.2 * c1) + (n - s) * (0.8 * k0 - 0.2 * c0) - n * 5000 / 24
                         - s * (10 + 40))
            money += pn * n * 0.8 * 400
        net -= 3 * (208 + 0.6 * (447 + 40))
        se = r["sim"]["sd_cents"] / math.sqrt(r["sim"]["runs"])
        self.assertLessEqual(abs(r["expected"]["net_profit_cents"] - net), 3 * se + 2,
                             f"simulated {r['expected']['net_profit_cents']} vs exact {net:.1f}, 3 SE {3 * se:.1f}")
        # money in: 400 x Binomial(24, 0.75 x 0.8), sd 400 x sqrt(24 x 0.6 x 0.4) = 960; 3 SE = 28.8
        self.assertAlmostEqual(r["expected"]["money_in_cents"], money, delta=29)
        self.assertEqual(r["params"]["giveaway_prize_cents"], 208)                # M23

    def test_open_more_money(self):
        # Kills M3 (extra packs free) and M16 (extra packs charged twice). 3 packs in stock, 1 hit in 5,
        # one run at a fixed $20. Packs from stock min(L, 3), extra packs max(0, L - 3) at $4.00, with L the
        # packs the run takes (geometric, p = 0.2): E = 2.44 from stock and 0.8^3 x 5 = 2.56 extra.
        params = {"packs": 3, "manual_per_pack": 0.2, "runs": 1, "run_price_typical_cents": 2000,
                  "out_of_stock": "open_more", "extra_pack_cents": 400}
        r = run_format("rtyh_one_price", params, BOX, FEES, CORE)
        dist = [(L, 0.8 ** (L - 1) * 0.2) for L in range(1, 400)]
        cost = [(min(L, 3) * 5000 / 24 + max(0, L - 3) * 400, p) for L, p in dist]
        mean = sum(c * p for c, p in cost)
        sd = math.sqrt(sum((c - mean) ** 2 * p for c, p in cost))
        self.assertAlmostEqual(mean, 2.44 * 5000 / 24 + 2.56 * 400, places=3)            # 1532.33
        tol = 3 * sd / math.sqrt(r["sim"]["runs"]) + 2                                  # about 51
        self.assertAlmostEqual(r["expected"]["costs"]["product_cents"], mean, delta=tol)
        self.assertAlmostEqual(r["expected"]["net_profit_cents"], keep(2000, True) - mean, delta=tol)

    def test_rtyh_per_pack_pack_max(self):
        # Kills M7 (pack maximum ignored). 1 hit in 10, a buyer gives up after 3 packs: a chase is
        # min(L, 3) packs, on average 1 + 0.9 + 0.81 = 2.71, sd 0.637. Tolerance 3 SE.
        r = run_format("rtyh_per_pack", {"manual_per_pack": 0.1, "pack_max": 3}, BOX, FEES, CORE, runs=2000)
        st = r["stats"]
        n = st["chases_mean"] * 2000
        self.assertAlmostEqual(st["avg_packs_per_chase"], 2.71, delta=3 * 0.637 / math.sqrt(n) + 0.005)
        self.assertEqual(st["longest_chase_packs"], 3)
        self.assertGreater(st["p_chase_gave_up"], 0.6)                              # 0.9^3 = 0.729

    def test_rtyh_per_pack_target_hits(self):
        # Kills M8 (hits needed ignored). 2 hits needed at 1 in 4: 2 / 0.25 = 8 packs a chase on average
        # (sd sqrt(2 x 0.75) / 0.25 = 4.9). Tolerance 3 SE.
        r = run_format("rtyh_per_pack", {"manual_per_pack": 0.25, "target_hits": 2}, BOX, FEES, CORE, runs=2000)
        n = r["stats"]["chases_mean"] * 2000
        self.assertAlmostEqual(r["stats"]["avg_packs_per_chase"], 8.0, delta=3 * 4.9 / math.sqrt(n) + 0.005)

    def test_rtyh_per_pack_packages_follow_the_chases(self):
        # Kills M32 (packages counted by packs instead of chases). One chase per buyer: one package each.
        r = run_format("rtyh_per_pack", {"manual_per_pack": 0.25, "chases_per_buyer": 1}, BOX, FEES, CORE,
                       runs=500)
        self.assertEqual(r["stats"]["shipments_mean"], r["stats"]["chases_mean"])
        self.assertLess(r["stats"]["shipments_mean"], 10)                           # not 24 (one per pack)

    def test_runs_per_buyer_and_kept_value(self):
        # Kills M12 (runs per buyer ignored) and M4 (value kept per pack ignored).
        # Pack maximum 1: 24 runs of one pack at a fixed $10. 2 runs per buyer: 12 packages, so 12 first
        # orders keep 840 and 12 later ones keep 855. The seller keeps cards worth 50 a pack: 24 x 50 = 1200.
        # Profit 12 x 840 + 12 x 855 - 5000 + 1200 = 16540.
        self.assertEqual((keep(1000, True), keep(1000, False)), (840, 855))
        r = run_format("rtyh_one_price", {"run_price_typical_cents": 1000, "pack_max": 1, "runs_per_buyer": 2,
                                          "seller_keeps_value_cents": 50}, BOX, FEES, CORE, runs=100)
        self.assertEqual(r["expected"]["kept_value_cents"], 1200)
        self.assertEqual(r["expected"]["net_profit_cents"], 16540)
        self.assertEqual(r["stats"]["shipments_mean"], 12.0)

    def test_fixed_hits_that_outnumber_the_packs(self):
        # Kills M5 (exact chance treats them as one slot anyway) and M6 (only the first rarity placed).
        # 20 A and 10 B in a box of 24: 30 hits can't each have a pack, so each rarity is placed on its own.
        import random
        rows = [{"rarity": "A", "per_box": 20, "per_pack": None}, {"rarity": "B", "per_box": 10, "per_pack": None}]
        m = hit_model(rows, ["A", "B"], 24)
        self.assertFalse(m.exclusive)
        # no hit in a pack: it is one of the 4 without an A and one of the 14 without a B
        self.assertAlmostEqual(m.per_pack_chance(), 1 - (4 / 24) * (14 / 24))
        want = sum(math.comb(24 - t, 20) / math.comb(24, 20) * math.comb(24 - t, 10) / math.comb(24, 10)
                   for t in range(25))
        self.assertAlmostEqual(m.expected_packs_to_hit(), want)
        rng = random.Random(4)
        for _ in range(300):
            box = m.new_box(rng)
            self.assertEqual(sum(box), 30)
            self.assertLessEqual(max(box), 2)

    def test_risk_card_numbers(self):
        # Kills M27 (p10 shown as the median) and M28 (a zero profit counted as a loss).
        # 10 giveaways, prize $0, half the winners need a $4.47 label: profit = -447 x B, B ~ Binomial(10, 1/2).
        # Nearest rank on 10,000 shows: P(B >= 8) = 5.5% < 10% <= P(B >= 7) = 17.2%, so p10 = -447 x 7;
        # P(B >= 6) = 37.7% < 50% <= 62.3%: p50 = -447 x 5; P(B >= 4) = 82.8% < 90% <= 94.5%: p90 = -447 x 3.
        r = run_format("giveaway_plan", {"giveaways": 10, "giveaway_prize_cents": 0,
                                         "giveaway_bundled_bps": 5000}, BOX, FEES)
        s = r["sim"]
        self.assertEqual((s["p10_cents"], s["p50_cents"], s["p90_cents"]), (-3129, -2235, -1341))
        # a loss unless B = 0 (profit exactly 0): 1023 / 1024; 3 SE = 0.00094
        self.assertAlmostEqual(s["p_loss"], 1023 / 1024, delta=0.00094)
        self.assertLess(s["p_loss"], 1.0)

    def test_run_length_tail_numbers(self):
        # Kills M30 (p95 = the longest run) and M31 (the "over 2x the average" share counting 3x).
        # Chances only, so each run's packs are geometric. 1 in 10: P(L <= 28) = 94.8% < 95% <= P(L <= 29),
        # so the 95th percentile is 29.
        r = run_format("rtyh_one_price", {"manual_per_pack": 0.1}, CASE, FEES, CORE, runs=5000)
        self.assertEqual(r["stats"]["p95_packs_per_run"], 29)
        self.assertGreater(r["stats"]["longest_run_packs"], 29)
        # 1 in 0.07: average 14.29, twice that 28.6, so "over twice" is L >= 29: 0.93^28 = 13.1%.
        # About 100,000 runs: 3 SE = 3 x sqrt(0.131 x 0.869 / 100000) = 0.0032.
        r = run_format("rtyh_one_price", {"manual_per_pack": 0.07}, CASE, FEES, CORE, runs=5000)
        self.assertAlmostEqual(r["stats"]["avg_packs_per_run"], 1 / 0.07, delta=0.15)
        self.assertAlmostEqual(r["stats"]["p_run_over_2x_avg"], 0.93 ** 28, delta=0.0032)


class ReCheckFixes(unittest.TestCase):
    """Findings of the second review panel (specs/RECHECK-correctness.md, specs/RECHECK-tests.md)."""

    # Chase tier on the core set: only the Starlight row, 0.31 per box = a one-slot chance of
    # p = 0.31 / 24 = 0.0129167 a pack, independent from pack to pack (no fixed hits in this tier).
    P_CHASE = 0.31 / 24

    def test_packs_per_run_on_real_set_data_with_a_pack_maximum(self):
        # RECHECK-tests #2: the real-data branch with a pack maximum of 30.
        # A run is min(G, 30) packs, G geometric: E = sum_{k=0}^{29} q^k = (1 - q^30) / p
        # q = 0.9870833, q^30 = 0.67715, so E = 0.32285 / 0.0129167 = 24.99.
        # sd of min(G, 30) is about 7.5; 5 runs x 10,000 shows = 50,000 runs: 3 SE = 0.10, so 0.15.
        p = self.P_CHASE
        q = 1 - p
        r = run_format("rtyh_one_price", {"hit_tier": "chase", "runs": 5, "pack_max": 30}, CASE, FEES, CORE)
        st = r["stats"]
        self.assertAlmostEqual(st["avg_packs_per_run"], (1 - q ** 30) / p, delta=0.15)
        self.assertLessEqual(st["longest_run_packs"], 30)          # the maximum is never passed
        self.assertLessEqual(st["p95_packs_per_run"], 30)
        # a run is stopped by the maximum (ends without its hit) when none of the 30 packs has one:
        # q^30 = 67.7% (3 SE = 3 x sqrt(0.677 x 0.323 / 50,000) = 0.0063)
        self.assertAlmostEqual(st["p_run_stopped_at_max"], q ** 30, delta=0.0063)

    def test_packs_per_run_on_real_set_data_with_a_pack_minimum(self):
        # RECHECK-tests #2: the real-data branch with a pack minimum of 30.
        # A run is max(G, 30) packs: E = 30 + E[(G - 30)+] = 30 + q^30 / p = 30 + 0.67715 / 0.0129167 = 82.42.
        # sd about 72; 50,000 runs: 3 SE = 0.97, so 1.0.
        p = self.P_CHASE
        q = 1 - p
        r = run_format("rtyh_one_price", {"hit_tier": "chase", "runs": 5, "pack_min": 30}, CASE, FEES, CORE)
        self.assertAlmostEqual(r["stats"]["avg_packs_per_run"], 30 + q ** 30 / p, delta=1.0)

    def test_a_pack_maximum_gets_past_the_open_more_refusal(self):
        # RECHECK-tests #4: 1 hit in 1,000 packs, 50 runs, open more: about 50,000 packs, refused.
        params = {"manual_per_pack": 0.001, "runs": 50, "out_of_stock": "open_more",
                  "run_price_typical_cents": 5000}
        with self.assertRaises(ValidationError) as cm:
            run_format("rtyh_one_price", params, BOX, FEES, CORE, runs=50)
        self.assertIn("Sell fewer runs", str(cm.exception))
        # The message's own advice: a pack maximum of 40 caps the work at 50 x 40 = 2,000 packs.
        r = run_format("rtyh_one_price", dict(params, pack_max=40), BOX, FEES, CORE, runs=200)
        self.assertLessEqual(r["stats"]["longest_run_packs"], 40)
        no_nan(r)

    def test_no_runs_set_the_refusal_does_not_say_sell_fewer_runs(self):
        # RECHECK-correctness #1: with runs = 0 there are no runs to sell fewer of.
        # 1 hit in 10,000 packs: finishing the last run needs 24 + 10,000 packs > 10,000, refused.
        with self.assertRaises(ValidationError) as cm:
            run_format("rtyh_one_price", {"manual_per_pack": 0.0001, "out_of_stock": "open_more"},
                       BOX, FEES, CORE, runs=50)
        self.assertTrue(str(cm.exception).endswith(
            "Set a pack maximum, or refund the buyer when the product runs out."), str(cm.exception))

    def test_open_more_finishes_the_last_run_on_a_full_stock(self):
        # RECHECK-correctness #1: 4,992 packs (208 boxes) with "open more" used to be refused, then
        # refunded the last buyer in 5% of shows. The show limit is now twice the stock limit.
        big = dict(BOX, quantity=208, price_paid_cents=208 * 5000)
        r = run_format("rtyh_one_price", {"manual_per_pack": 1 / 12, "out_of_stock": "open_more",
                                          "run_price_typical_cents": 3000}, big, FEES, CORE, runs=40)
        self.assertEqual(r["stats"]["p_show_pack_limit"], 0)
        self.assertEqual(r["expected"]["costs"]["refunds_cents"], 0)
        self.assertGreater(r["stats"]["extra_packs_mean"], 0)          # the last run did open more
        self.assertEqual(calc.MAX_SHOW_PACKS, 2 * calc.MAX_PACKS)

    def test_cut_off_run_packs_by_hand(self):
        # RECHECK-tests #6: one box, 1 hit in 12 packs. The cut-off run is the stretch after the last hit,
        # L packs, counted when L >= 1. P(L >= k) = q^k (k <= 24), so E[L] = q (1 - q^24) / p = 9.63 and
        # E[L | L >= 1] = E[L] / q = (1 - q^24) / p = 10.51. sd about 7.5, ~9,200 cut-off shows: 3 SE = 0.24.
        p, q = 1 / 12, 11 / 12
        r = run_format("rtyh_one_price", {"manual_per_pack": p}, BOX, FEES, CORE)
        self.assertAlmostEqual(r["stats"]["cut_off_run_packs_opened_mean"], (1 - q ** 24) / p, delta=0.25)

    def test_a_nonsense_tiny_rate_in_set_data_is_left_out_not_a_crash(self):
        # RECHECK-correctness #3: 1e-320 typed into the pull-rate editor crashed both rip-til-you-hit formats.
        tiny = dict(CORE, rarities=CORE["rarities"] + [
            {"rarity": "Tiny Rare", "per_pack": 1e-320, "per_box": None, "confirmed": False}])
        for fid in ("rtyh_one_price", "rtyh_per_pack"):
            r = run_format(fid, {"hit_rarities": ["Secret Rare", "Tiny Rare"]}, BOX, FEES, tiny, runs=200)
            no_nan(r)
            # Secret only: 2 in 24 packs, the tiny rate adds nothing
            self.assertAlmostEqual(r["stats"]["per_pack_chance"], 2 / 24, places=6)
        # alone, it is "too small to work with": a field message
        with self.assertRaises(ValidationError):
            run_format("rtyh_one_price", {"hit_rarities": ["Tiny Rare"]}, BOX, FEES, tiny, runs=50)
        # and the pull-rate editor refuses it in the first place
        from ygomath import pullrates
        with self.assertRaises(pullrates.BadRates):
            pullrates.clean_override({"rarities": [{"rarity": "Tiny Rare", "per_pack": 1e-320}]})
        pullrates.clean_override({"rarities": [{"rarity": "Zero Rare", "per_pack": 0}]})   # 0 is fine

    def test_one_foil_slot_falls_back_when_the_slot_is_full(self):
        # RECHECK-tests #7: 23 fixed hits in 24 packs plus two slot rarities of 0.6 per box each
        # (0.6 / 24 = 0.025 a pack each). Squeezed into the one pack with no fixed hit they would need
        # (0.025 + 0.025) x 24 / 1 = 1.2 > 1, impossible, so the slot chances count on their own instead.
        rows = [{"rarity": "Fixed", "per_box": 23, "per_pack": None, "confirmed": False},
                {"rarity": "Slot A", "per_box": 0.6, "per_pack": None, "confirmed": False},
                {"rarity": "Slot B", "per_box": 0.6, "per_pack": None, "confirmed": False}]
        m = hit_model(rows, ["Fixed", "Slot A", "Slot B"], 24)
        self.assertIsNone(m._free_slot_chance())
        # no hit in a pack: 1/24 of packs have no fixed hit, and then miss both chances: (1/24) x 0.975^2
        self.assertAlmostEqual(m.per_pack_chance(), 1 - (1 / 24) * 0.975 ** 2, places=6)
        full = {"code": "F", "packs_per_box": 24, "rarities": rows}
        r = run_format("rtyh_one_price", {"hit_rarities": ["Fixed", "Slot A", "Slot B"], "runs": 3},
                       BOX, FEES, full, runs=50)
        no_nan(r)


class LiveAndHistory(unittest.TestCase):
    def test_live_summary_by_hand(self):
        events = [
            {"type": "sale", "price_cents": 500, "new_buyer": True, "packs": 1},    # fees 40+60+4 = 104
            {"type": "sale", "price_cents": 500, "new_buyer": False, "packs": 1},   # fees 40+46+3 = 89
            {"type": "hit", "rarity": "Secret Rare"},
            {"type": "giveaway", "prize_cents": 208, "shipped_alone": True},        # 208 + 447 label = 655
            {"type": "promo", "cents": 100},
            # a $30 run, new buyer, 7 packs: commission 240; buyer paid 3000 + 248 + 447 + 37 = 3732;
            # processing 108 (108.23) + 30 = 138; fee tax 9 (9.11); fees 387
            {"type": "run", "price_cents": 3000, "new_buyer": True, "packs_opened": 7},
            {"type": "kept", "packs": 2},
            {"type": "refund", "price_cents": 500},       # money back 500, commission 40 comes back
        ]
        s = live_summary(events, FEES, 208, {"expected": {"profit_per_pack_cents": 20}})
        self.assertEqual(s["money_in_cents"], 500 + 500 + 3000 - 500)               # 3500
        self.assertEqual(s["fees_cents"], 104 + 89 + 387 - 40)                      # 540
        self.assertEqual(s["packs_used"], 9)
        self.assertEqual(s["costs_cents"], 9 * 208 + 655 + 100)                     # 2627
        self.assertEqual(s["net_profit_cents"], 3500 - 540 - 2627)                  # 333
        self.assertEqual((s["hits"], s["orders"], s["shipments"]), (1, 3, 2))
        self.assertEqual(s["predicted_profit_so_far_cents"], 180)                   # 20 x 9
        self.assertEqual(s["difference_cents"], 333 - 180)
        self.assertEqual(s["avg_sale_cents"], 1333)                                 # 4000 / 3
        self.assertEqual(s["packs_kept"], 2)

    def test_live_summary_uses_the_fee_snapshot(self):
        events = [{"type": "sale", "price_cents": 500, "new_buyer": False, "packs": 1}]
        old = live_summary(events, {"commission_bps": 800}, 0)
        new = live_summary(events, {"commission_bps": 1000}, 0)
        self.assertEqual(old["fees_cents"], 89)
        self.assertEqual(new["fees_cents"], 99)

    def test_live_summary_empty_and_bad(self):
        s = live_summary([], FEES, 208, None)
        self.assertEqual((s["net_profit_cents"], s["avg_sale_cents"], s["orders"]), (0, 0, 0))
        no_nan(s)
        with self.assertRaises(ValidationError):
            live_summary([{"type": "dance"}], FEES, 208)
        with self.assertRaises(ValidationError):
            live_summary([{"type": "sale", "price_cents": 0, "new_buyer": True}], FEES, 208)

    def test_tune_prices(self):
        # sorted 100..500: 10th percentile sits 0.4 of the way from 100 to 200 = 140; middle 300;
        # 90th sits 0.6 of the way from 400 to 500 = 460; typical / market = 300 / 250 = 120%
        t = tune_prices([300, 100, 500, 200, 400], 250)
        self.assertEqual(t, {"low_cents": 140, "typical_cents": 300, "high_cents": 460, "n": 5,
                             "ratio_bps": 12000, "reason": None})
        few = tune_prices([300, 400])
        self.assertIsNone(few["typical_cents"])
        self.assertEqual(few["n"], 2)
        self.assertIn("at least 5", few["reason"])
        self.assertIsNone(tune_prices([100] * 5, 0)["ratio_bps"])
        self.assertIsNone(tune_prices([100] * 5)["ratio_bps"])


if __name__ == "__main__":
    unittest.main()
