"""The Pulls tab: the value of cards already ripped, sold as singles. No internet."""
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ygomath import calc, db, paths  # noqa: E402
import test_server  # noqa: E402

FEES = calc.FeeSettings()


class PullsValue(unittest.TestCase):
    def test_a_card_at_the_typical_share_after_fees(self):
        v = calc.pulls_value([{"qty": 2, "market_cents": 4000}], FEES)
        r, t = v["rows"][0], v["totals"]
        self.assertEqual(r["kind"], "single")
        self.assertEqual(r["price_cents"], 3400)                       # 85% of $40.00
        fee = calc.order_fees(3400, FEES, True)["total_fees_cents"]   # one card per buyer: every sale is a first order
        self.assertEqual(r["fees_cents"], 2 * fee)
        self.assertEqual(t["net_cents"], 2 * 3400 - 2 * fee)
        self.assertLess(t["net_low_cents"], t["net_cents"])
        self.assertLess(t["net_cents"], t["net_high_cents"])
        self.assertEqual(t["market_cents"], 8000)

    def test_own_price_bulk_cutoff_and_unpriced(self):
        v = calc.pulls_value([{"qty": 1, "market_cents": 1000, "own_price_cents": 1500},
                              {"qty": 3, "market_cents": 50},            # sells for 43c: under the $1 cutoff
                              {"qty": 20, "bulk": True},
                              {"qty": 1, "market_cents": None}], FEES, {"bulk_cents": 5})
        kinds = [r["kind"] for r in v["rows"]]
        self.assertEqual(kinds, ["single", "to_bulk", "bulk", "unpriced"])
        self.assertEqual(v["rows"][0]["price_cents"], 1500)
        self.assertEqual(v["rows"][0]["net_low_cents"], v["rows"][0]["net_high_cents"])   # your price: no range
        t = v["totals"]
        self.assertEqual(t["bulk_cards"], 23)
        self.assertEqual(t["bulk_value_cents"], 23 * 5)
        self.assertEqual(t["unpriced_cards"], 1)
        self.assertEqual(t["cards"], 25)

    def test_shipping_is_shared_by_cards_per_buyer(self):
        fees = calc.FeeSettings.from_dict(dict(calc.FeeSettings().to_dict(), seller_shipping_cents=100,
                                               supplies_cents=20))
        one = calc.pulls_value([{"qty": 4, "market_cents": 2000}], fees, {"cards_per_buyer": 1})["totals"]
        four = calc.pulls_value([{"qty": 4, "market_cents": 2000}], fees, {"cards_per_buyer": 4})["totals"]
        self.assertEqual(one["shipping_cents"], 4 * 120)
        self.assertEqual(four["shipping_cents"], 120)
        self.assertGreater(four["net_cents"], one["net_cents"])

    def test_settings_checked(self):
        self.assertEqual(calc.pulls_settings({})["sell_typical_bps"], 8500)
        with self.assertRaises(calc.ValidationError):
            calc.pulls_settings({"sell_low_bps": 9000, "sell_typical_bps": 8000})
        with self.assertRaises(calc.ValidationError):
            calc.pulls_settings({"cards_per_buyer": 0})


class SoldAndPaid(unittest.TestCase):
    def test_sale_on_whatnot_and_elsewhere(self):
        s = calc.pull_sale(2, 3500, FEES)
        fee = calc.order_fees(3500, FEES, True)["total_fees_cents"]
        self.assertEqual(s["fees_cents"], 2 * fee)
        self.assertEqual(s["net_cents"], 7000 - 2 * fee)
        off = calc.pull_sale(500, 2, FEES, whatnot=False)
        self.assertEqual((off["fees_cents"], off["net_cents"]), (0, 1000))
        self.assertEqual(calc.pull_sale(1, 0, FEES)["net_cents"], 0)            # given away: nothing comes off

    def test_packs_cost(self):
        self.assertEqual(calc.packs_cost(10870, 48, 48), 10870)
        self.assertEqual(calc.packs_cost(10870, 48, 24), 5435)
        with self.assertRaises(calc.ValidationError):
            calc.packs_cost(10870, 48, 49)

    def test_compare(self):
        held = {"net_low_cents": 3000, "net_cents": 5000, "net_high_cents": 7000}
        c = calc.pulls_compare(10000, 6000, held)
        self.assertEqual((c["result_low_cents"], c["result_cents"], c["result_high_cents"]), (-1000, 1000, 3000))
        self.assertEqual(c["result_so_far_cents"], -4000)
        self.assertEqual(c["still_needed_cents"], 4000)
        self.assertEqual(c["back_bps"], 6000)
        self.assertIn("$40.00 still to make back", c["text"])
        self.assertIn("Paid back", calc.pulls_compare(5000, 6000, held)["text"])
        self.assertIn("only about", calc.pulls_compare(20000, 1000, held)["text"])


class PullsTable(unittest.TestCase):
    def test_upgrade_keeps_old_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            con = sqlite3.connect(paths.db_path(tmp))           # a version 1 database, as the owner has it
            for stmt in db._statements(db.MIGRATIONS[1]):
                con.execute(stmt)
            con.execute("PRAGMA user_version = 1")
            con.execute("INSERT INTO settings VALUES ('x', '1')")
            con.commit()
            con.close()
            self.assertEqual(db.init(tmp), db.SCHEMA_VERSION)
            con = db.connect(tmp)
            try:
                self.assertEqual(db.get_setting(con, "x"), 1)
                with db.tx(con):
                    a = db.add_pull(con, "BETB", "BETB-EN001", "Card", "Secret Rare", 1)
                    b = db.add_pull(con, "BETB", "BETB-EN001", "Card", "Secret Rare", 2)
                self.assertEqual(a, b)                               # the same card adds to its count
                self.assertEqual(db.get_pull(con, a)["qty"], 3)
                with db.tx(con):
                    db.update_pull(con, a, qty=0)
                self.assertIsNone(db.get_pull(con, a))
            finally:
                con.close()


class PullsServer(test_server.ServerCase):
    CALC = calc
    PORT, PHONE_PORT = 5485, 0

    def setUp(self):
        con = db.connect(self.data)
        try:
            with db.tx(con):
                db.clear_pulls(con)
                db.clear_pull_sales(con)
                for number, name, rarity, cents in (("BETB-EN001", "Brave Dragon", "Secret Rare", 4000),
                                                    ("BETB-EN002", "Brave Knight", "Ultra Rare", 800),
                                                    ("BETB-EN050", "Common Guy", "Common", 10)):
                    db.put_price(con, {"set_code": "BETB", "source": "tcgcsv", "kind": "single", "name": name,
                                       "number": number, "rarity": rarity, "market_cents": cents, "low_cents": cents})
        finally:
            con.close()

    def test_find_add_and_total(self):
        cards = self.ok("GET", "/api/pulls/cards?set_code=BETB&q=brave")["cards"]
        self.assertEqual([c["name"] for c in cards], ["Brave Dragon", "Brave Knight"])      # most valuable first
        v = self.ok("POST", "/api/pulls", {"set_code": "BETB", **{k: cards[0][k] for k in ("number", "name", "rarity")}})
        v = self.ok("POST", "/api/pulls", {"set_code": "BETB", **{k: cards[0][k] for k in ("number", "name", "rarity")}})
        self.assertEqual(len(v["rows"]), 1)
        self.assertEqual(v["rows"][0]["qty"], 2)
        self.assertEqual(v["rows"][0]["market_cents"], 4000)
        self.assertEqual(v["totals"]["market_cents"], 8000)
        v = self.ok("POST", "/api/pulls", {"set_code": "BETB", "bulk": True, "qty": 30})
        self.assertEqual(v["totals"]["bulk_cards"], 30)
        self.assertEqual(v["by_set"][0]["set_code"], "BETB")

    def test_change_own_price_and_remove(self):
        v = self.ok("POST", "/api/pulls", {"set_code": "BETB", "number": "BETB-EN002", "name": "Brave Knight",
                                           "rarity": "Ultra Rare"})
        rid = v["rows"][0]["id"]
        v = self.ok("PUT", "/api/pulls/%d" % rid, {"qty": 3, "own_price_cents": 1200})
        self.assertEqual(v["rows"][0]["qty"], 3)
        self.assertEqual(v["rows"][0]["price_cents"], 1200)
        v = self.ok("PUT", "/api/pulls/%d" % rid, {"own_price_cents": None})
        self.assertEqual(v["rows"][0]["price_cents"], 680)                                   # back to 85% of $8.00
        v = self.ok("DELETE", "/api/pulls/%d" % rid)
        self.assertEqual(v["rows"], [])
        self.refused("PUT", "/api/pulls/%d" % rid, {"qty": 1}, status=404)

    def test_card_by_hand_needs_a_price(self):
        self.refused("POST", "/api/pulls", {"set_code": "BETB", "name": "Unknown Card"})
        v = self.ok("POST", "/api/pulls", {"set_code": "BETB", "name": "Unknown Card", "own_price_cents": 999})
        self.assertEqual(v["rows"][0]["price_cents"], 999)
        self.refused("POST", "/api/pulls", {"set_code": "BETB", "name": "X", "own_price_cents": 5, "qty": 0})
        self.refused("POST", "/api/pulls", {"set_code": "BETB", "name": "X", "own_price_cents": 5, "extra": 1})

    def test_settings_and_clear(self):
        self.ok("POST", "/api/pulls", {"set_code": "BETB", "number": "BETB-EN001", "name": "Brave Dragon",
                                       "rarity": "Secret Rare"})
        v = self.ok("PUT", "/api/pulls/settings", {"sell_typical_bps": 9000})
        self.assertEqual(v["rows"][0]["price_cents"], 3600)
        self.refused("PUT", "/api/pulls/settings", {"sell_typical_bps": 10500})
        v = self.ok("POST", "/api/pulls/clear", {})
        self.assertEqual(v["totals"]["cards"], 0)
        self.ok("PUT", "/api/pulls/settings", {"sell_typical_bps": 8500})

    def test_sell_undo_and_compare(self):
        b = self.ok("POST", "/api/batches", dict(test_server.BATCH))                 # BETB, 48 packs, $108.70
        v = self.ok("POST", "/api/pulls", {"set_code": "BETB", "number": "BETB-EN001", "name": "Brave Dragon",
                                           "rarity": "Secret Rare", "qty": 3})
        rid = v["rows"][0]["id"]
        self.refused("POST", "/api/pulls/%d/sold" % rid, {"qty": 4, "price_cents": 3500})   # holds only 3
        v = self.ok("POST", "/api/pulls/%d/sold" % rid, {"qty": 2, "price_cents": 3500})
        self.assertEqual(v["rows"][0]["qty"], 1)
        self.assertEqual(v["sold"]["cards"], 2)
        sale = v["sales"][0]
        self.assertEqual(sale["net_cents"], calc.pull_sale(2, 3500, FEES)["net_cents"])
        v = self.ok("PUT", "/api/pulls/cost", {"set_code": "BETB", "batch_id": b["id"], "packs": 24})
        x = v["by_set"][0]
        self.assertEqual(x["cost"]["paid_cents"], 5435)                                 # half the batch
        self.assertEqual(x["compare"]["sold_cents"], sale["net_cents"])
        self.assertEqual(x["compare"]["held_cents"], x["totals"]["net_cents"])
        self.assertEqual([y["id"] for y in x["batches"]], [b["id"]])
        v = self.ok("PUT", "/api/pulls/cost", {"set_code": "BETB", "cents": 2000})
        self.assertEqual(v["by_set"][0]["cost"]["paid_cents"], 2000)
        v = self.ok("PUT", "/api/pulls/cost", {"set_code": "BETB"})                     # forget it
        self.assertIsNone(v["by_set"][0]["compare"])
        v = self.ok("DELETE", "/api/pulls/sales/%d" % sale["id"])                       # undo: back to 3 held
        self.assertEqual(v["rows"][0]["qty"], 3)
        self.assertEqual(v["sold"]["cards"], 0)
        v = self.ok("POST", "/api/pulls/%d/sold" % rid, {"qty": 3, "price_cents": 100, "whatnot": False})
        self.assertEqual(v["rows"], [])                                                 # all sold: off the held list
        self.assertEqual(v["sold"]["net_cents"], 300)
        v = self.ok("POST", "/api/pulls/sales/clear", {})
        self.assertEqual(v["sales"], [])
        self.ok("DELETE", "/api/batches/%d" % b["id"])


if __name__ == "__main__":
    unittest.main()
