"""Sell sealed, the how-to guide of pack and type breaks, and the suggestions when every compared format loses."""
import math
import unittest

from ygomath import calc
from ygomath.calc import FeeSettings, ValidationError, compare, order_fees, run_format

FEES = FeeSettings()
# 2 boxes of 24 packs for $140: $2.9167 a pack, $70 a box
BOX2 = {"name": "Test set", "price_paid_cents": 14000, "tax_paid_cents": 0, "quantity": 2, "packs_per_unit": 24}


def keep(price, first=True):
    return order_fees(price, FEES, first)["seller_keeps_cents"]


def fees_on(price, first=True):
    return order_fees(price, FEES, first)["total_fees_cents"]


class SellSealed(unittest.TestCase):
    def test_exact_profit_at_one_price(self):
        r = run_format("sell_sealed", {"box_price_typical_cents": 8000}, BOX2, FEES, runs=300)
        self.assertEqual(r["params"]["boxes"], 2)                      # every whole box left
        want = 2 * keep(8000) - 14000                                  # each box its own buyer, nothing else
        self.assertEqual(r["expected"]["net_profit_cents"], want)
        self.assertEqual(r["exact"]["net_profit_cents"], want)
        self.assertEqual(r["sim"]["p_loss"], 0.0)
        self.assertEqual(r["expected"]["packs_used"], 48)
        self.assertEqual(r["stats"]["boxes_sold_mean"], 2)

    def test_starting_guess_is_the_box_price(self):
        r = run_format("sell_sealed", {}, BOX2, FEES, runs=100)
        p = r["params"]
        self.assertEqual((p["box_price_low_cents"], p["box_price_typical_cents"], p["box_price_high_cents"]),
                         (6300, 7000, 7700))                           # 90 / 100 / 110% of $70
        self.assertTrue(any("not confirmed" in w for w in r["warnings"]))
        self.assertLess(r["expected"]["net_profit_cents"], 0)          # at cost the fees make it a loss
        self.assertEqual(calc._spec("sell_sealed")["price_guess_bps"], [9000, 10000, 11000])

    def test_refusals(self):
        loose = dict(BOX2, packs_per_unit=1, quantity=48)
        with self.assertRaises(ValidationError) as e:
            run_format("sell_sealed", {}, loose, FEES, runs=10)
        self.assertIn("Single packs", str(e.exception))
        with self.assertRaises(ValidationError):
            run_format("sell_sealed", {"boxes": 3}, BOX2, FEES, runs=10)
        with self.assertRaises(ValidationError):
            run_format("sell_sealed", {}, dict(BOX2, packs_left=20), FEES, runs=10)
        one = run_format("sell_sealed", {}, dict(BOX2, packs_left=30), FEES, runs=10)
        self.assertEqual(one["params"]["boxes"], 1)


    def test_a_case_sells_as_boxes(self):
        case = {"name": "Case", "kind": "case", "price_paid_cents": 60000, "tax_paid_cents": 0, "quantity": 1,
                "packs_per_unit": 288}
        r = run_format("sell_sealed", {}, case, FEES, {"packs_per_box": 24}, runs=100)
        self.assertEqual(r["params"]["boxes"], 12)
        self.assertEqual(r["params"]["box_price_typical_cents"], 5000)             # $600 / 12 boxes
        self.assertEqual(r["stats"]["sealed_unit"], "box")
        self.assertIn("Sell sealed, 12 boxes of Case", r["summary"])
        whole = run_format("sell_sealed", {}, case, FEES, runs=100)               # box size unknown: the case itself
        self.assertEqual((whole["params"]["boxes"], whole["stats"]["sealed_unit"]), (1, "case"))
        self.assertIn("$600.00 a case", whole["summary"])
        out = compare(case, FEES, {"packs_per_box": 24}, {"single_packs": {"price_typical_cents": 150}}, runs=100,
                      suggest_params={"sell_sealed": {"box_price_typical_cents": 4900}})
        idea = [i for i in out["suggestions"]["items"] if i["format"] == "sell_sealed"][0]
        self.assertIn("sell 12 boxes sealed at about $49.00 each", idea["text"])


class BreakGuide(unittest.TestCase):
    def rows(self, r):
        return {row["label"]: row for row in r["guide"]["rows"]}

    def test_pack_break_money_per_slot(self):
        r = run_format("pack_break", {"slot_price_typical_cents": 450}, BOX2, FEES, runs=200)
        g = r["guide"]
        rows = self.rows(r)
        self.assertEqual(rows["Slot price (typical)"]["cents"], 450)
        self.assertEqual(rows["Whatnot fees on a slot"]["cents"], -fees_on(450))     # one slot per buyer
        self.assertEqual(rows["Your pack (cost per pack)"]["cents"], -292)
        self.assertEqual(rows["Left per slot sold"]["cents"], round(450 - fees_on(450) - 14000 / 48))
        self.assertEqual(rows["All 24 slots at $4.50"]["cents"], 24 * 450)
        self.assertEqual(rows["What the packs cost you"]["cents"], -7000)
        self.assertEqual(rows["Expected profit of the whole break"]["cents"], r["expected"]["net_profit_cents"])
        self.assertEqual(rows["Break-even slot price"]["cents"], r["break_even"]["price_cents"])
        text = " ".join(g["steps"])
        be = calc.fmt_money(r["break_even"]["price_cents"])
        self.assertIn(f"Below {be} a slot the average break loses money", text)   # break-even itself doesn't lose
        for words in ("24 slots", "Show Notes", "Card Breaks Policy", "$4.50", "live in this same show"):
            self.assertIn(words, text)

    def test_pack_break_cancel_and_pick_wording(self):
        r = run_format("pack_break", {"slot_price_typical_cents": 450, "mode": "pick", "unsold": "cancel"}, BOX2,
                       FEES, runs=100)
        text = " ".join(r["guide"]["steps"])
        self.assertIn("buyers pick their slot number", text)
        self.assertIn("cancel the whole break", text)

    def test_type_break_spots_needed(self):
        r = run_format("type_break", {"packs": 24, "spots": 6, "spot_price_typical_cents": 1500}, BOX2, FEES,
                       runs=200)
        rows = self.rows(r)
        left = 1500 - fees_on(1500)
        self.assertEqual(rows["Left per spot sold"]["cents"], left)
        self.assertEqual(rows["The 24 packs you open (all of them, sold or not)"]["cents"], -7000)
        self.assertEqual(rows["Spots to sell at $15.00 to pay for the packs"]["text"],
                         f"{math.ceil(7000 / left)} of 6")
        self.assertIn("at least one card", " ".join(r["guide"]["steps"]))

    def test_type_break_too_few_spots_says_so(self):
        r = run_format("type_break", {"packs": 24, "spots": 3, "spot_price_typical_cents": 1000}, BOX2, FEES,
                       runs=100)
        self.assertIn("more spots than you have", " ".join(r["guide"]["steps"]))

    def test_only_breaks_have_a_guide(self):
        self.assertNotIn("guide", run_format("single_packs", {}, BOX2, FEES, runs=50))
        self.assertNotIn("guide", run_format("sell_sealed", {}, BOX2, FEES, runs=50))


LOSING = {"single_packs": {"price_low_cents": 250, "price_typical_cents": 280, "price_high_cents": 320},
          "pack_break": {"slot_price_typical_cents": 280}}


class Suggestions(unittest.TestCase):
    def test_none_when_a_format_makes_money(self):
        out = compare(BOX2, FEES, None, {"single_packs": {"price_typical_cents": 600}, "pack_break": {}}, runs=200,
                      suggest_params={"sell_sealed": {}})
        self.assertIsNone(out["suggestions"])

    def test_every_format_loses(self):
        sealed = {"box_price_low_cents": 7500, "box_price_typical_cents": 8000, "box_price_high_cents": 8500}
        out = compare(BOX2, FEES, None, LOSING, runs=400, suggest_params={"sell_sealed": sealed})
        s = out["suggestions"]
        self.assertTrue(s["all_lose"])
        least = max(out["results"], key=lambda r: r["expected"]["profit_per_pack_cents"])
        self.assertEqual(s["least_loss"], least["format"])
        self.assertIn("smallest loss", s["note"])
        kinds = {(i["kind"], i["format"]) for i in s["items"]}
        self.assertIn(("format", "sell_sealed"), kinds)
        self.assertIn(("price", "single_packs"), kinds)
        self.assertIn(("price", "pack_break"), kinds)
        for item in s["items"]:
            again = run_format(item["format"], item["params"], BOX2, FEES, runs=400)   # the same maths, the same answer
            self.assertEqual(again["expected"]["net_profit_cents"], item["expected_cents"])
            self.assertIn("chance of a loss", item["text"])
            if item["kind"] == "price":
                be = next(r for r in out["results"] if r["format"] == item["format"])["break_even"]["price_cents"]
                self.assertGreater(item["to_cents"], be)
                self.assertGreater(item["to_cents"], item["from_cents"])
                self.assertIn("Only works if buyers really pay that", item["text"])
                self.assertGreaterEqual(item["expected_cents"], 0)

    def test_sealed_only_when_given_and_not_compared(self):
        out = compare(BOX2, FEES, None, LOSING, runs=200)
        self.assertNotIn("sell_sealed", {i["format"] for i in out["suggestions"]["items"]})
        both = dict(LOSING, sell_sealed={"box_price_typical_cents": 6000})
        out = compare(BOX2, FEES, None, both, runs=200, suggest_params={"sell_sealed": {}})
        self.assertNotIn("format", {i["kind"] for i in out["suggestions"]["items"]})

    def test_smallest_loss_is_per_pack(self):
        # one box as a pack break against both boxes as single packs, at the same losing price per pack
        out = compare(BOX2, FEES, None, {"single_packs": {"price_low_cents": 200, "price_typical_cents": 200,
                                                          "price_high_cents": 200},
                                         "pack_break": {"slot_price_typical_cents": 190}}, runs=200)
        by = {r["format"]: r["expected"] for r in out["results"]}
        self.assertLess(by["pack_break"]["packs_used"], by["single_packs"]["packs_used"])
        self.assertGreater(by["pack_break"]["net_profit_cents"], by["single_packs"]["net_profit_cents"])  # smaller
        self.assertEqual(out["suggestions"]["least_loss"], "single_packs")                             # per pack
        self.assertIn("a pack", out["suggestions"]["note"])

    def test_a_loss_that_only_shrinks_says_so(self):
        out = compare(BOX2, FEES, None, {"single_packs": LOSING["single_packs"]}, runs=200,
                      suggest_params={"sell_sealed": {"box_price_typical_cents": 6900}})
        sealed = [i for i in out["suggestions"]["items"] if i["format"] == "sell_sealed"]
        self.assertTrue(sealed and sealed[0]["text"].startswith("Loses less per pack: "))


if __name__ == "__main__":
    unittest.main()
