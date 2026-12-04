"""The rip-and-sell-singles format (calc._prep_rip_singles) and its hits-per-case table (calc.case_table).

Expected numbers are worked out here from order_fees and the table rules, not from the simulation's own tables.
"""
import unittest

from ygomath import calc
from ygomath.calc import FeeSettings, ValidationError, case_table, order_fees, run_format

FEES = FeeSettings()
BATCH = {"name": "Test box", "total_cost_cents": 24 * 300, "packs": 24, "packs_per_unit": 24}
CASE = {"name": "Test case", "total_cost_cents": 288 * 300, "packs": 288, "packs_per_unit": 24}
FLAT = {"sell_low_bps": 8000, "sell_typical_bps": 8000, "sell_high_bps": 8000, "cards_per_buyer": 1}


def entry(case_hits=None, rarities=None, singles=None):
    return {"packs_per_box": 24, "boxes_per_case": 12, "rarities": rarities or [], "case_hits": case_hits or [],
            "singles": singles if singles is not None else
            [{"number": "T-001", "name": "Chase", "rarity": "Secret Rare (1st Edition)", "market_cents": 2000}]}


def keep_first(price):
    return order_fees(price, FEES, True)["seller_keeps_cents"]


def pulled(result, label):
    return result["stats"]["pulled: " + label]


class CaseTable(unittest.TestCase):
    def test_rows_come_from_own_entries_then_research_then_the_foil_slot(self):
        singles = [
            {"number": "G-1", "name": "A", "rarity": "Starlight Rare (1st Edition)", "market_cents": 8000},
            {"number": "G-1", "name": "A", "rarity": "Starlight Rare (Unlimited)", "market_cents": 9999},
            {"number": "G-2", "name": "B", "rarity": "Collector's Rare (1st Edition)", "market_cents": 3000},
            {"number": "G-3", "name": "C", "rarity": "Super Rare (1st Edition)", "market_cents": 50},
            {"number": "G-4", "name": "D", "rarity": "Rare (1st Edition)", "market_cents": 10},
            {"number": "G-5", "name": "E", "rarity": "Ultra Rare (1st Edition)", "market_cents": 400},
            {"number": "G-6", "name": "F", "rarity": "Rare (1st Edition)", "market_cents": None},
        ]
        rarities = [{"rarity": "Rare", "per_pack": 1.0, "per_box": 144, "source": "konami", "confirmed": True},
                    {"rarity": "Foil (Super Rare or better)", "per_pack": 1.0, "per_box": 24, "source": "konami",
                     "confirmed": True},
                    {"rarity": "Starlight Rare", "per_pack": None, "per_box": None},
                    {"rarity": "Ultra-slot upgrade (Ultimate Rare)", "per_pack": 0.3, "per_box": 7}]
        t = case_table(entry([{"rarities": ["Starlight Rare", "Collector's Rare"], "per": "case", "min": 6, "max": 7}],
                             rarities, singles))
        rows = {" + ".join(r["rarities"]): r for r in t["rows"]}
        self.assertEqual(set(rows), {"Starlight Rare + Collector's Rare", "Rare", "Super Rare"})
        own = rows["Starlight Rare + Collector's Rare"]
        self.assertEqual((own["per"], own["min"], own["max"]), ("case", 6, 7))
        self.assertEqual(own["cards"], [(8000, "A"), (3000, "B")])        # 1st Edition price kept, not Unlimited
        self.assertEqual((rows["Rare"]["per"], rows["Rare"]["min"]), ("box", 144))
        self.assertEqual(rows["Rare"]["cards"], [(10, "D")])               # an unpriced card is left out
        self.assertEqual(rows["Super Rare"]["rest_of_foil"], 24)
        self.assertEqual(t["unknown"], ["Ultra Rare"])                     # priced, no rate: listed, counts as none
        self.assertEqual(t["packs_per_case"], 288)

    def test_fractional_per_box_becomes_a_chance_per_pack(self):
        t = case_table(entry(rarities=[{"rarity": "Secret Rare", "per_box": 0.31, "per_pack": 0.0128}]))
        self.assertAlmostEqual(t["rows"][0]["chance"], 0.31 / 24)


class RipSingles(unittest.TestCase):
    def test_fixed_pulls_and_one_price_give_the_exact_profit(self):
        e = entry([{"rarities": ["Secret Rare"], "per": "box", "min": 2, "max": 2}])
        r = run_format("rip_singles", FLAT, BATCH, FEES, e, runs=200)
        price = 2000 * 8000 // 10000                                     # 80% of $20.00
        want = 2 * keep_first(price) - 24 * 300 - 2 * (FEES.seller_shipping_cents + FEES.supplies_cents)
        self.assertEqual(r["expected"]["net_profit_cents"], want)
        self.assertEqual(r["sim"]["p10_cents"], want)
        self.assertEqual(r["stats"]["singles_sold_mean"], 2)
        self.assertEqual(r["expected"]["money_in_cents"], 2 * price)

    def test_break_even_share_is_the_lowest_share_that_does_not_lose(self):
        e = entry([{"rarities": ["Secret Rare"], "per": "box", "min": 2, "max": 2}],
                  singles=[{"number": "T-1", "name": "Big", "rarity": "Secret Rare", "market_cents": 9000}])
        r = run_format("rip_singles", FLAT, BATCH, FEES, e, runs=50)
        share = r["break_even"]["market_share_bps"]
        cost = 24 * 300 + 2 * (FEES.seller_shipping_cents + FEES.supplies_cents)

        def profit(bps):
            p = max(1, int(int(9000 * 8000 / 10000 + 0.5) * bps / 8000 + 0.5))
            return 2 * keep_first(p) - cost
        self.assertGreaterEqual(profit(share), 0)
        self.assertLess(profit(share - 1), 0)
        self.assertIn("% of market", r["summary"])
        self.assertIsNone(r["break_even"]["price_cents"])

    def test_range_per_case_and_part_of_a_case(self):
        e = entry([{"rarities": ["Secret Rare"], "per": "case", "min": 6, "max": 7}])
        full = run_format("rip_singles", FLAT, CASE, FEES, e, runs=4000)
        self.assertAlmostEqual(pulled(full, "Secret Rare"), 6.5, delta=0.05)
        self.assertEqual(full["stats"]["cases_opened"], 1.0)
        half = run_format("rip_singles", dict(FLAT, packs=144), CASE, FEES, e, runs=4000)
        self.assertAlmostEqual(pulled(half, "Secret Rare"), 3.25, delta=0.1)

    def test_the_rest_of_the_foil_slot_is_super_rares(self):
        singles = [{"number": "S-1", "name": "Sup", "rarity": "Super Rare", "market_cents": 500},
                   {"number": "U-1", "name": "Ult", "rarity": "Ultra Rare", "market_cents": 900}]
        e = entry([{"rarities": ["Ultra Rare"], "per": "box", "min": 4, "max": 4}],
                  [{"rarity": "Foil (Super Rare or better)", "per_box": 24, "per_pack": 1.0}], singles)
        r = run_format("rip_singles", FLAT, BATCH, FEES, e, runs=100)
        self.assertEqual(pulled(r, "Super Rare"), 20)
        self.assertEqual(pulled(r, "Ultra Rare"), 4)

    def test_cheap_cards_go_to_bulk_at_the_bulk_value(self):
        singles = [{"number": "R-1", "name": "Cheap", "rarity": "Rare", "market_cents": 20},
                   {"number": "X-1", "name": "Chase", "rarity": "Secret Rare", "market_cents": 2000}]
        e = entry([{"rarities": ["Rare"], "per": "box", "min": 144, "max": 144},
                   {"rarities": ["Secret Rare"], "per": "box", "min": 1, "max": 1}], singles=singles)
        r = run_format("rip_singles", dict(FLAT, bulk_cents=2), BATCH, FEES, e, runs=100)
        self.assertEqual(r["stats"]["bulk_cards_mean"], 144)
        self.assertEqual(r["stats"]["singles_sold_mean"], 1)
        self.assertEqual(r["expected"]["kept_value_cents"], 144 * 2)

    def test_unsold_cards_stay_yours_at_the_low_share(self):
        e = entry([{"rarities": ["Secret Rare"], "per": "box", "min": 2, "max": 2}])
        r = run_format("rip_singles", dict(FLAT, sell_through_bps=0), BATCH, FEES, e, runs=50)
        self.assertEqual(r["stats"]["singles_sold_mean"], 0)
        self.assertEqual(r["expected"]["kept_value_cents"], 2 * 2000 * 8000 // 10000)
        self.assertIsNone(r["break_even"]["market_share_bps"])

    def test_warnings_and_refusals(self):
        e = entry(singles=[{"number": "U-1", "name": "Ult", "rarity": "Ultra Rare", "market_cents": 900},
                           {"number": "X-1", "name": "S", "rarity": "Secret Rare", "market_cents": 900}],
                  case_hits=[{"rarities": ["Secret Rare"], "per": "box", "min": 1, "max": 1}])
        r = run_format("rip_singles", FLAT, BATCH, FEES, e, runs=20)
        self.assertTrue(any("Ultra Rare" in w and "Hits per case" in w for w in r["warnings"]))
        with self.assertRaises(ValidationError) as no_prices:
            run_format("rip_singles", FLAT, BATCH, FEES, entry(singles=[]), runs=20)
        self.assertIn("Update prices", str(no_prices.exception))
        with self.assertRaises(ValidationError):
            run_format("rip_singles", dict(FLAT, sell_low_bps=9000), BATCH, FEES, e, runs=20)
        with self.assertRaises(ValidationError) as no_rows:
            run_format("rip_singles", FLAT, BATCH, FEES, entry(), runs=20)
        self.assertIn("Hits per case", str(no_rows.exception))

    def test_same_seed_same_answer(self):
        e = entry([{"rarities": ["Secret Rare"], "per": "case", "min": 6, "max": 7}])
        a = run_format("rip_singles", {}, CASE, FEES, e, runs=300, seed=5)
        b = run_format("rip_singles", {}, CASE, FEES, e, runs=300, seed=5)
        self.assertEqual(a["sim"], b["sim"])


if __name__ == "__main__":
    unittest.main()
