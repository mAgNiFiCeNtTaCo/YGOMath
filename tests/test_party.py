"""The Party screen: a Party Purchase planned from what its items and rewards cost. No internet."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ygomath import calc, db  # noqa: E402
import test_server  # noqa: E402

FEES = calc.FeeSettings()
PACKS = [{"name": "Pack", "qty": 40, "paid_cents": 215, "price_cents": 500}]


def keep(price):
    """What one sale leaves before the item's cost: one purchase per buyer, so every order is a first order."""
    return price - calc.order_fees(price, FEES, True)["total_fees_cents"]


class PartyPlan(unittest.TestCase):
    def test_no_rewards_is_sales_times_margin(self):
        r = calc.party_plan(PACKS, [], FEES)
        self.assertEqual(r["sales_max"], 40)
        self.assertEqual(r["result"]["full_cents"], 40 * (keep(500) - 215))
        self.assertEqual(r["per_sale"]["profit_cents"], keep(500) - 215)
        self.assertEqual(r["result"]["loss_ranges"], [])
        self.assertEqual((r["result"]["worst_at"], r["result"]["worst_cents"]), (1, keep(500) - 215))
        self.assertEqual(r["rewards_cost_full_cents"], 0)

    def test_giveaway_costs_prize_and_label_from_its_sale_on(self):
        tiers = [{"at": 20, "kind": "giveaway", "name": "A pack", "cost_cents": 215}]
        r = calc.party_plan(PACKS, tiers, FEES)
        by = {s["sales"]: s for s in r["stops"]}
        each = keep(500) - 215
        self.assertEqual(by[19]["profit_cents"], 19 * each)
        self.assertEqual(by[20]["profit_cents"], 20 * each - 215 - FEES.giveaway_label_cents)
        self.assertEqual(by[20]["tier"], 0)
        self.assertEqual(by[40]["rewards_cents"], 215 + FEES.giveaway_label_cents)
        r2 = calc.party_plan(PACKS, tiers, FEES, {"giveaway_ships_alone": False})
        self.assertEqual(r2["result"]["full_cents"], 40 * each - 215)

    def test_discount_later_or_for_everyone(self):
        tiers = [{"at": 5, "kind": "percent", "bps": 500}]
        full, cut = keep(500) - 215, keep(475) - 215
        r = calc.party_plan(PACKS, tiers, FEES)
        self.assertEqual((r["rule"], r["other_rule"]), ("later", "all"))
        by = {s["sales"]: s for s in r["stops"]}
        self.assertEqual(by[4]["profit_cents"], 4 * full)
        self.assertEqual(by[5]["profit_cents"], 5 * full)                 # the sale that unlocks it pays full price
        self.assertEqual(by[5]["profit_other_cents"], 5 * cut)            # ... unless everyone gets it
        self.assertEqual(by[40]["profit_cents"], 5 * full + 35 * cut)
        self.assertEqual(by[40]["profit_other_cents"], 40 * cut)
        flipped = calc.party_plan(PACKS, tiers, FEES, {"discount_rule": "all"})
        self.assertEqual(flipped["result"]["full_cents"], 40 * cut)

    def test_discounts_do_not_add_up_and_dollars_off(self):
        tiers = [{"at": 2, "kind": "dollars", "cents": 100}, {"at": 4, "kind": "percent", "bps": 1000}]
        r = calc.party_plan(PACKS, tiers, FEES)
        # after both unlock the price is the lower of 400 (dollars) and 450 (percent), never 350
        self.assertEqual(r["result"]["full_cents"], 2 * (keep(500) - 215) + 38 * (keep(400) - 215))

    def test_coupon_counts_per_buyer_and_share_used(self):
        tiers = [{"at": 10, "kind": "coupon", "cents": 200}]
        r = calc.party_plan(PACKS, tiers, FEES, {"coupon_use_bps": 5000})
        self.assertEqual(r["result"]["full_cents"], 40 * (keep(500) - 215) - 40 * 100)

    def test_a_reward_that_costs_too_much_is_named(self):
        tiers = [{"at": 40, "kind": "giveaway", "name": "Box", "cost_cents": 9000}]
        r = calc.party_plan(PACKS, tiers, FEES)
        self.assertLess(r["result"]["full_cents"], 0)
        self.assertEqual(r["result"]["loss_ranges"], [[40, 40]])
        self.assertTrue(any("lose money if the party stops at 40" in w for w in r["warnings"]))
        self.assertIn("loses", r["text"])
        be = r["break_even"]
        self.assertGreater(be["bps"], 10000)
        # at the break-even prices the full party is at zero or above, and one step lower it is not
        up = calc.party_plan([dict(PACKS[0], price_cents=be["prices_cents"][0])], tiers, FEES)
        self.assertGreaterEqual(up["result"]["full_cents"], 0)
        self.assertGreaterEqual(be["safe_bps"], be["bps"])

    def test_blend_of_two_items(self):
        items = PACKS + [{"name": "Box", "qty": 10, "paid_cents": 6000, "price_cents": 9000}]
        r = calc.party_plan(items, [], FEES)
        want = 40 * (keep(500) - 215) + 10 * (keep(9000) - 6000)
        self.assertEqual(r["result"]["full_cents"], want)

    def test_unreachable_reward_and_empty_plan(self):
        r = calc.party_plan(PACKS, [{"at": 60, "kind": "percent", "bps": 500}], FEES)
        self.assertTrue(any("can't unlock" in w for w in r["warnings"]))
        empty = calc.party_plan([], [], FEES)
        self.assertEqual((empty["stops"], empty["curve"]), ([], None))

    def test_what_is_refused(self):
        bad = [
            (PACKS, [{"at": 5, "kind": "wheel"}]),
            (PACKS, [{"at": 5, "kind": "percent", "bps": 9500}]),
            (PACKS, [{"at": 5, "kind": "percent", "bps": 500}, {"at": 5, "kind": "dollars", "cents": 100}]),
            (PACKS, [{"at": 0, "kind": "dollars", "cents": 100}]),
            (PACKS, [{"at": 5, "kind": "giveaway", "name": "x"}]),
            ([{"name": "x", "qty": 1, "paid_cents": 100}], []),
            ([{"name": "", "qty": 1, "paid_cents": 100, "price_cents": 200}], []),
        ]
        for items, tiers in bad:
            with self.assertRaises(calc.ValidationError, msg=repr(tiers or items)):
                calc.party_plan(items, tiers, FEES)
        with self.assertRaises(calc.ValidationError):
            calc.party_plan(PACKS, [], FEES, {"discount_rule": "maybe"})

    def test_never_says_guaranteed(self):
        r = calc.party_plan(PACKS, [{"at": 20, "kind": "giveaway", "name": "A pack", "cost_cents": 215}], FEES)
        text = " ".join([r["text"]] + r["warnings"] + r["notes"]).lower()
        self.assertNotIn("guarantee", text)
        self.assertIn("not something this can tell you", text)


class PartySuggest(unittest.TestCase):
    PRIZES = [{"name": "Cheap pack", "cost_cents": 215}, {"name": "Box", "cost_cents": 6678}]

    def test_prices_reach_the_profit_wanted(self):
        s = calc.party_suggest([{"name": "Pack", "qty": 60, "paid_cents": 215}], self.PRIZES, FEES, {"target_bps": 3000})
        item = s["items"][0]
        self.assertEqual(item["price_from"], "suggested")
        self.assertEqual(item["price_cents"] % 100, 0)
        self.assertGreaterEqual(keep(item["price_cents"]) - 215, 215 * 0.3)
        self.assertLess(keep(item["price_cents"] - 100) - 215, 215 * 0.3)      # a dollar less would not

    def test_rewards_stay_inside_the_budget_and_the_plan_never_dips_below_zero(self):
        s = calc.party_suggest([{"name": "Pack", "qty": 100, "paid_cents": 215, "price_cents": 600}], self.PRIZES, FEES,
                               {"give_back_bps": 3000, "goal": 60})
        self.assertEqual(s["goal"], 60)
        self.assertTrue(s["tiers"])
        self.assertTrue(all(t["at"] <= 60 for t in s["tiers"]))
        self.assertLessEqual(s["tiers"][0]["at"], 15)                           # an early first reward
        earned, plan = s["earned_without_rewards_cents"], s["plan"]
        self.assertEqual(s["budget_cents"], round(earned * 0.3))
        at_goal = [x for x in plan["curve"]["sales"] if x <= 60][-1]
        cost = earned - plan["curve"]["profit_cents"][plan["curve"]["sales"].index(at_goal)]
        self.assertLessEqual(cost, s["budget_cents"])
        self.assertEqual(plan["result"]["loss_ranges"], [])

    def test_nothing_to_give_back_when_sales_earn_nothing(self):
        s = calc.party_suggest([{"name": "Pack", "qty": 30, "paid_cents": 215, "price_cents": 200}], self.PRIZES, FEES)
        self.assertEqual((s["tiers"], s["budget_cents"]), ([], 0))
        self.assertTrue(s["notes"])

    def test_no_prizes_means_discount_only(self):
        s = calc.party_suggest([{"name": "Pack", "qty": 100, "paid_cents": 215, "price_cents": 900}], [], FEES,
                               {"give_back_bps": 5000})
        self.assertTrue(all(t["kind"] == "percent" for t in s["tiers"]))
        self.assertTrue(any("No prizes" in n for n in s["notes"]))


class PartyServer(test_server.ServerCase):
    CALC = calc
    PORT, PHONE_PORT = 5486, 0

    def setUp(self):
        con = db.connect(self.data)
        try:
            with db.tx(con):
                db.set_setting(con, "party", {})
        finally:
            con.close()

    def test_save_view_and_suggest(self):
        v = self.ok("GET", "/api/party")
        self.assertEqual((v["party"]["items"], v["result"]["stops"]), ([], []))
        b = self.ok("POST", "/api/batches", dict(test_server.BATCH))
        v = self.ok("PUT", "/api/party", {"name": "  Friday  party ", "items": PACKS,
                                          "tiers": [{"at": 20, "kind": "giveaway", "name": "A pack", "cost_cents": 215},
                                                    {"at": 5, "kind": "percent", "bps": 500}]})
        self.assertEqual(v["party"]["name"], "Friday party")
        self.assertEqual([t["at"] for t in v["party"]["tiers"]], [5, 20])            # stored in the order they unlock
        self.assertEqual(v["party"]["tiers"][0], {"at": 5, "kind": "percent", "bps": 500})
        self.assertEqual(v["result"]["sales_max"], 40)
        self.assertTrue(any(x["id"] == b["id"] for x in v["sources"]["batches"]))
        v = self.ok("PUT", "/api/party", {"discount_rule": "all"})                    # a partial save keeps the rest
        self.assertEqual((len(v["party"]["items"]), v["result"]["rule"]), (1, "all"))
        self.refused("PUT", "/api/party", {"tiers": [{"at": 5, "kind": "wheel"}]})
        self.refused("PUT", "/api/party", {"items": [dict(PACKS[0], extra=1)]})
        self.refused("PUT", "/api/party", {"surprise": 1})
        again = self.ok("GET", "/api/party")
        self.assertEqual(again["result"]["result"], v["result"]["result"])            # a refused save changes nothing
        s = self.ok("POST", "/api/party/suggest", {"items": [{"name": "Pack", "qty": 60, "paid_cents": 215}],
                                                   "prizes": [{"name": "Cheap pack", "cost_cents": 215}], "goal": 40})
        self.assertEqual(s["items"][0]["price_from"], "suggested")
        self.assertEqual(s["goal"], 40)
        self.assertEqual(len(self.ok("GET", "/api/party")["party"]["items"]), 1)      # suggesting saves nothing


class PartySend(test_server.ServerCase):
    """The saved rewards go to the stream overlay's party scene (a stand-in for it on a test port)."""
    CALC = calc
    PORT, PHONE_PORT = 5485, 0

    def test_rewards_as_the_stream_shows_them(self):
        rows = calc.party_stream_rewards([{"at": 20, "kind": "giveaway", "name": "A sealed booster box", "cost_cents": 6500},
                                          {"at": 5, "kind": "percent", "bps": 500}, {"at": 9, "kind": "dollars", "cents": 200},
                                          {"at": 12, "kind": "coupon", "cents": 500}, {"at": 30, "kind": "giveaway", "cost_cents": 100}])
        self.assertEqual(rows, [{"at": 5, "kind": "percent", "label": "5% OFF", "sub": ""},
                                {"at": 9, "kind": "dollars", "label": "$2.00 OFF", "sub": ""},
                                {"at": 12, "kind": "coupon", "label": "$5.00 COUPON", "sub": ""},
                                {"at": 20, "kind": "giveaway", "label": "GIVEAWAY", "sub": "A sealed booster box"},
                                {"at": 30, "kind": "giveaway", "label": "GIVEAWAY", "sub": ""}])
        self.assertNotIn("6500", str(rows))                                          # no cost leaves the app

    def test_send(self):
        import json
        import threading
        from http.server import BaseHTTPRequestHandler, HTTPServer
        from ygomath import server
        got = []

        class Overlay(BaseHTTPRequestHandler):
            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                got.append((self.path, self.headers.get("X-SRG-Hit"), body))
                bad = body["tiers"][0]["at"] == 7
                out = json.dumps({"error": "Up to 12 rewards"} if bad else {"ok": True}).encode()
                self.send_response(400 if bad else 200)
                self.send_header("Content-Length", str(len(out)))
                self.end_headers()
                self.wfile.write(out)

            def log_message(self, *a):
                pass

        con = db.connect(self.data)
        try:
            with db.tx(con):
                db.set_setting(con, "party", {})
        finally:
            con.close()
        real = server.OVERLAY_PARTY_URL
        fake = HTTPServer(("127.0.0.1", 5484), Overlay)
        threading.Thread(target=fake.serve_forever, daemon=True).start()
        try:
            server.OVERLAY_PARTY_URL = "http://127.0.0.1:5484/api/party"
            self.assertIn("Add a reward first", self.refused("POST", "/api/party/send", {}))
            self.ok("PUT", "/api/party", {"tiers": [{"at": 20, "kind": "giveaway", "name": "A pack", "cost_cents": 215},
                                                    {"at": 5, "kind": "percent", "bps": 500}]})
            r = self.ok("POST", "/api/party/send", {})
            self.assertEqual(r["sent"], 2)
            self.assertEqual(got, [("/api/party", "1", {"tiers": [{"at": 5, "kind": "percent", "label": "5% OFF", "sub": ""},
                                                                  {"at": 20, "kind": "giveaway", "label": "GIVEAWAY", "sub": "A pack"}]})])
            self.ok("PUT", "/api/party", {"tiers": [{"at": 7, "kind": "percent", "bps": 500}]})
            self.assertIn("Up to 12 rewards", self.refused("POST", "/api/party/send", {}))                             # the overlay's own reason is passed on
            self.refused("POST", "/api/party/send", {"x": 1})
            fake.shutdown()
            fake.server_close()
            fake = None
            self.assertIn("not running", self.refused("POST", "/api/party/send", {}))
        finally:
            server.OVERLAY_PARTY_URL = real
            if fake:
                fake.shutdown()
                fake.server_close()



if __name__ == "__main__":
    unittest.main()
