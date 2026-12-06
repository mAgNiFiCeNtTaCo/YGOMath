"""The Surprise tab: a price per pull for a Surprise Set, from what its items cost. No internet."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ygomath import calc, db  # noqa: E402
import test_server  # noqa: E402

FEES = calc.FeeSettings()
ITEMS = [{"name": "Chase card", "qty": 1, "paid_cents": 4000, "market_cents": 6000},
         {"name": "BETB pack", "qty": 10, "paid_cents": 226, "market_cents": 209},
         {"name": "Mid card", "qty": 4, "paid_cents": 500, "market_cents": 800},
         {"name": "Bulk holo", "qty": 15, "paid_cents": 50, "market_cents": None}]


def sold_out_profit(price, n, cost):
    """The whole set sold, one pull per buyer: every order is a first order."""
    fee = calc.order_fees(price, FEES, True)["total_fees_cents"]
    return n * (price - fee) - cost


class SurpriseSet(unittest.TestCase):
    def test_totals_and_exact_sold_out_profit(self):
        r = calc.surprise_set(ITEMS, FEES, price_cents=500)
        self.assertEqual((r["pulls"], r["cost_cents"]), (30, 9010))
        self.assertEqual(r["price_from"], "yours")
        self.assertEqual(r["sold_out"]["profit_cents"], sold_out_profit(500, 30, 9010))
        self.assertEqual(r["sold_out"]["sales_cents"], 15000)
        self.assertEqual(r["per_pull"]["net_cents"] * 30, r["sold_out"]["profit_cents"] + 9010)

    def test_break_even_is_the_lowest_price_that_does_not_lose(self):
        r = calc.surprise_set(ITEMS, FEES)
        be = r["break_even_cents"]
        self.assertGreaterEqual(sold_out_profit(be, 30, 9010), 0)
        for lower in range(max(1, be - 60), be):                     # fees are rounded one by one: check a stretch
            self.assertLess(sold_out_profit(lower, 30, 9010), 0, lower)

    def test_target_and_suggested_price(self):
        r = calc.surprise_set(ITEMS, FEES)
        goal = r["target_profit_cents"]
        self.assertEqual(goal, 2703)                                  # 30% of $90.10
        self.assertGreaterEqual(sold_out_profit(r["target_cents"], 30, 9010), goal)
        self.assertLess(sold_out_profit(r["target_cents"] - 1, 30, 9010), goal)
        self.assertEqual(r["suggested_cents"] % 100, 0)               # a whole dollar, never below the target
        self.assertGreaterEqual(r["suggested_cents"], r["target_cents"])
        self.assertEqual((r["price_cents"], r["price_from"]), (r["suggested_cents"], "suggested"))
        more = calc.surprise_set(ITEMS, FEES, settings={"target_bps": 6000})
        self.assertGreater(more["target_cents"], r["target_cents"])

    def test_each_item_and_the_private_numbers(self):
        r = calc.surprise_set(ITEMS, FEES, price_cents=500)
        chase, pack = r["items"][0], r["items"][1]
        net = r["per_pull"]["net_cents"]
        self.assertEqual(chase["result_cents"], net - 4000)           # the chase card always loses on its own pull
        self.assertEqual(pack["result_cents"], net - 226)
        self.assertAlmostEqual(sum(x["chance_bps"] for x in r["items"]), 10000, delta=2)   # each share is rounded
        self.assertEqual(chase["buyer_bps"], 120000)                  # $60 for $5
        pv = r["private"]
        self.assertEqual(pv["market_known_pulls"], 15)                # the 15 bulk holos have no market value
        self.assertEqual((pv["lowest_cents"], pv["highest_cents"]), (209, 6000))
        self.assertEqual(pv["under_price_pulls"], 10)
        self.assertTrue(any("no market value" in w for w in r["warnings"]))

    def test_partial_sales_have_a_range_and_a_chance_of_loss(self):
        r = calc.surprise_set(ITEMS, FEES, price_cents=500)
        self.assertEqual([x["pulls"] for x in r["partial"]], [8, 15, 23])
        for x in r["partial"]:
            self.assertLessEqual(x["p5_cents"], x["p50_cents"])
            self.assertLessEqual(x["p50_cents"], x["p95_cents"])
            self.assertTrue(0 <= x["loss_bps"] <= 10000)
        self.assertGreater(r["partial"][0]["loss_bps"], 0)            # the chase card can leave in the first 8
        self.assertEqual(r["partial"], calc.surprise_set(ITEMS, FEES, price_cents=500)["partial"])   # same seed
        self.assertIsNotNone(r["pulls_to_cover"])

    def test_a_price_under_break_even_says_so(self):
        r = calc.surprise_set(ITEMS, FEES, price_cents=200)
        self.assertLess(r["sold_out"]["profit_cents"], 0)
        self.assertIsNone(r["pulls_to_cover"])
        self.assertTrue(any("break even" in w for w in r["warnings"]))
        self.assertIn("short", r["text"])
        self.assertNotIn("guarantee", (r["text"] + " ".join(r["warnings"])).lower())

    def test_empty_set_and_bad_input(self):
        r = calc.surprise_set([], FEES)
        self.assertEqual((r["pulls"], r["price_cents"]), (0, None))
        self.assertTrue(any("wheel" in t.lower() for t in r["rules"]))
        for bad in ([{"name": "", "qty": 1, "paid_cents": 5}], [{"name": "x", "qty": 0, "paid_cents": 5}],
                    [{"name": "x", "qty": 1}], [{"name": "x", "qty": 1, "paid_cents": -1}],
                    [{"name": "x", "qty": calc.SURPRISE_MAX_PULLS + 1, "paid_cents": 1}], "nope"):
            with self.assertRaises(calc.ValidationError):
                calc.surprise_set(bad, FEES)
        with self.assertRaises(calc.ValidationError):
            calc.surprise_set(ITEMS, FEES, settings={"target_bps": -1})

    def test_one_item_set_has_no_partial_table(self):
        r = calc.surprise_set([{"name": "Only", "qty": 1, "paid_cents": 300}], FEES)
        self.assertEqual(r["partial"], [])
        self.assertGreaterEqual(r["price_cents"], r["break_even_cents"])


class SurpriseMix(unittest.TestCase):
    BOX = {"name": "box", "paid_cents": 6672}
    PACK = {"name": "pack", "paid_cents": 278}

    def test_rate_breaks_even_and_one_filler_fewer_does_not(self):
        r = calc.surprise_mix(500, self.BOX, self.PACK, FEES)
        self.assertTrue(r["possible"])
        be = r["options"][0]
        self.assertEqual(be["goal_bps"], 0)
        n = be["fillers"]
        self.assertGreaterEqual(sold_out_profit(500, n + 1, n * 278 + 6672), 0)
        self.assertLess(sold_out_profit(500, n, (n - 1) * 278 + 6672), 0)
        self.assertEqual(be["profit_cents"], sold_out_profit(500, n + 1, n * 278 + 6672))
        self.assertEqual(be["items"], [{"name": "box", "qty": 1, "paid_cents": 6672, "market_cents": None},
                                       {"name": "pack", "qty": n, "paid_cents": 278, "market_cents": None}])
        full = calc.surprise_set(be["items"], FEES, price_cents=500)        # the builder and the pricer agree
        self.assertEqual(full["sold_out"]["profit_cents"], be["profit_cents"])

    def test_more_profit_needs_more_fillers_and_some_goals_are_out_of_reach(self):
        r = calc.surprise_mix(500, self.BOX, self.PACK, FEES)
        got = [o["fillers"] for o in r["options"] if o.get("fillers")]
        self.assertEqual(got, sorted(got))
        self.assertGreater(len(got), 1)
        for o in r["options"]:
            if o.get("fillers"):
                self.assertGreaterEqual(o["profit_bps"], o["goal_bps"] - 1)
        self.assertIsNone(r["options"][-1]["fillers"])               # 50% over cost can't be had from $1.18 a pull
        two = calc.surprise_mix(500, self.BOX, self.PACK, FEES, top_qty=2)
        self.assertGreater(two["options"][0]["fillers"], r["options"][0]["fillers"])

    def test_a_filler_that_loses_on_every_pull_is_refused_with_the_price_it_needs(self):
        r = calc.surprise_mix(300, self.BOX, self.PACK, FEES)
        self.assertFalse(r["possible"])
        self.assertEqual(r["options"], [])
        fee = lambda p: calc.order_fees(p, FEES, True)["total_fees_cents"]  # noqa: E731
        self.assertGreater(r["min_price_cents"] - fee(r["min_price_cents"]), 278)
        self.assertLessEqual(r["min_price_cents"] - 1 - fee(r["min_price_cents"] - 1), 278)
        self.assertIn("loses money", r["text"])
        with self.assertRaises(calc.ValidationError):
            calc.surprise_mix(0, self.BOX, self.PACK, FEES)


class SurpriseServer(test_server.ServerCase):
    CALC = calc
    PORT, PHONE_PORT = 5486, 0

    def setUp(self):
        con = db.connect(self.data)
        try:
            with db.tx(con):
                db.set_setting(con, "surprise", {})
        finally:
            con.close()

    def test_save_price_and_sources(self):
        v = self.ok("GET", "/api/surprise")
        self.assertEqual(v["result"]["pulls"], 0)
        b = self.ok("POST", "/api/batches", dict(test_server.BATCH))
        v = self.ok("PUT", "/api/surprise", {"items": ITEMS})
        self.assertEqual(v["result"]["pulls"], 30)
        self.assertEqual(v["result"]["price_from"], "suggested")
        src = [x for x in v["sources"]["batches"] if x["id"] == b["id"]][0]
        self.assertEqual(src["cost_per_pack_cents"], b["cost_per_pack_cents"])
        v = self.ok("PUT", "/api/surprise", {"price_cents": 450, "target_bps": 5000, "pulls_per_buyer": 2})
        self.assertEqual((v["set"]["price_cents"], v["result"]["price_cents"]), (450, 450))
        self.assertEqual(v["result"]["settings"]["target_bps"], 5000)
        self.assertEqual(len(v["set"]["items"]), 4)                  # a partial save keeps the items
        again = self.ok("GET", "/api/surprise")
        self.assertEqual(again["result"]["sold_out"], v["result"]["sold_out"])
        self.refused("PUT", "/api/surprise", {"items": [{"name": "x", "qty": 1}]})          # no cost
        self.refused("PUT", "/api/surprise", {"items": [{"name": "x", "qty": 1, "paid_cents": 1, "extra": 1}]})
        self.assertEqual(len(self.ok("GET", "/api/surprise")["set"]["items"]), 4)            # a refused save changes nothing
        v = self.ok("PUT", "/api/surprise", {"items": [], "price_cents": None})
        self.assertEqual(v["result"]["pulls"], 0)
        self.assertEqual(src["cost_per_box_cents"], 5435)                # $108.70 for 2 boxes
        self.assertEqual((src["unit"], src["packs_per_box"]), ("box", 24))
        case = self.ok("POST", "/api/batches", dict(test_server.BATCH, name="A case", kind="case", quantity=1,
                                                     packs_per_unit=288, price_paid_cents=60000, tax_paid_cents=0,
                                                     shipping_in_cents=0))
        csrc = [x for x in self.ok("GET", "/api/surprise")["sources"]["batches"] if x["id"] == case["id"]][0]
        self.assertEqual((csrc["unit"], csrc["packs_per_box"], csrc["cost_per_box_cents"]), ("box", 24, 5000))
        self.ok("DELETE", "/api/batches/%d" % case["id"])                # a case is offered as one of its boxes
        s = self.ok("POST", "/api/surprise/suggest", {
            "price_cents": 500, "top": {"name": "box", "paid_cents": 6672},
            "fillers": [{"name": "dear pack", "paid_cents": 300}, {"name": "cheap pack", "paid_cents": 200},
                        {"name": "too dear", "paid_cents": 450}]})
        self.assertEqual([r["filler"]["name"] for r in s["rows"]], ["cheap pack", "dear pack", "too dear"])
        self.assertFalse(s["rows"][2]["possible"])
        self.refused("POST", "/api/surprise/suggest", {"price_cents": 500, "top": {"name": "box", "paid_cents": 1},
                                                        "fillers": []})
        self.ok("DELETE", "/api/batches/%d" % b["id"])


if __name__ == "__main__":
    unittest.main()
