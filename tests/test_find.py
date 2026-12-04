"""Bundles / mixed lots, the format finder, the price history and the Hold or sell advice. No internet."""
import json
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from ygomath import calc, history, prices  # noqa: E402
import test_server  # noqa: E402

FEES = calc.FeeSettings()
BOX = {"id": 1, "name": "Box A", "price_paid_cents": 7200, "tax_paid_cents": 0, "quantity": 1, "packs_per_unit": 24}
OTHER = {"id": 2, "name": "Box B", "price_paid_cents": 4800, "tax_paid_cents": 0, "quantity": 1, "packs_per_unit": 24}


def fixed(prefix, cents):
    return {prefix + "_low_cents": cents, prefix + "_typical_cents": cents, prefix + "_high_cents": cents}


class Bundles(unittest.TestCase):
    def test_one_order_fee_per_lot(self):
        # 3 packs at $3.00 each as single packs, against lots of 3 at $9.00: the same money in, fewer orders
        single = calc.run_format("single_packs", dict(fixed("price", 300), packs=24), BOX, FEES, runs=200)
        lots = calc.run_format("bundles", dict(fixed("lot_price", 900), packs_per_lot=3), BOX, FEES, runs=200)
        self.assertEqual(lots["stats"]["lots"], 8)
        self.assertEqual(single["expected"]["money_in_cents"], lots["expected"]["money_in_cents"])
        self.assertGreater(lots["expected"]["net_profit_cents"], single["expected"]["net_profit_cents"])
        self.assertLess(lots["expected"]["fees"]["total_cents"], single["expected"]["fees"]["total_cents"])

    def test_mixed_lot_costs_both_batches(self):
        b = dict(BOX, mix_batches={2: OTHER})
        r = calc.run_format("bundles", dict(fixed("lot_price", 900), packs_per_lot=2,
                                            mix=[{"batch_id": 2, "packs": 1}]), b, FEES, runs=200)
        self.assertEqual(r["stats"]["lot_cost_cents"], 2 * 300 + 200)        # $3.00 and $2.00 a pack
        self.assertEqual(r["stats"]["lots"], 12)                              # 24 packs of A, 2 a lot
        self.assertEqual(r["expected"]["packs_used"], 36)
        self.assertTrue(any("mixed lot" in w for w in r["warnings"]))

    def test_mix_refusals(self):
        with self.assertRaises(calc.ValidationError):        # not one of the owner's batches
            calc.run_format("bundles", {"mix": [{"batch_id": 9, "packs": 1}]}, BOX, FEES, runs=50)
        with self.assertRaises(calc.ValidationError):        # the same batch twice
            calc.run_format("bundles", {"mix": [{"batch_id": 2, "packs": 1}, {"batch_id": 2, "packs": 2}]},
                            dict(BOX, mix_batches={2: OTHER}), FEES, runs=50)
        with self.assertRaises(calc.ValidationError):        # more lots than the packs make
            calc.run_format("bundles", {"packs_per_lot": 5, "lots": 5}, BOX, FEES, runs=50)
        with self.assertRaises(calc.ValidationError):        # an empty lot
            calc.run_format("bundles", {"packs_per_lot": 0}, BOX, FEES, runs=50)


class Finder(unittest.TestCase):
    def test_ranked_per_pack_and_capped(self):
        out = calc.find_formats(dict(BOX, mix_batches={2: OTHER}), FEES, {"packs_per_box": 24},
                                {"pack_cents": 250, "box_cents": 6000, "others": {2: 220}}, runs=200)
        per = [i["per_pack_cents"] for i in out["items"]]
        self.assertEqual(per, sorted(per, reverse=True))
        self.assertTrue(out["market_known"])
        self.assertGreater(out["tried"], len(out["items"]))
        for it in out["items"]:
            # no price above 150% of the market (the top of the starting guess)
            for k, v in it["params"].items():
                if k.startswith("price_") and k.endswith("_cents"):
                    self.assertLessEqual(v, 375 + 1)
                if k.startswith("slot_price_") and k.endswith("_cents"):
                    self.assertLessEqual(v, 375 + 1)
        self.assertLessEqual(max(sum(1 for i in out["items"] if i["format"] == f) for f in
                                 {i["format"] for i in out["items"]}), 2)

    def test_mixed_lots_are_tried(self):
        out = calc.find_formats(dict(BOX, mix_batches={2: OTHER}), FEES, None, {"pack_cents": 250}, runs=100)
        self.assertGreater(out["tried"], 0)
        # a mixed-lot idea, when shown, says mixing doesn't change what a pack is worth
        for it in out["items"]:
            if it["params"].get("mix"):
                self.assertIn("Mixing doesn't make a pack worth more", it["text"])

    def test_no_market_price_says_so(self):
        out = calc.find_formats(BOX, FEES, None, {}, runs=100)
        self.assertFalse(out["market_known"])
        self.assertIn("No market price", out["price_cap"])
        self.assertIn("no market price is saved", out["note"])
        self.assertNotIn("The best makes", out["note"])

    def test_losing_batch_points_to_hold(self):
        dear = dict(BOX, price_paid_cents=40000)                             # $16.67 a pack against $2.50
        out = calc.find_formats(dear, FEES, None, {"pack_cents": 250}, runs=100)
        self.assertLess(out["items"][0]["per_pack_cents"], 0)
        self.assertIn("none reaches break-even", out["note"])


def fake_sets(n_core=16, n_special=16, months=34):
    """Core sets lose 2% a month, special sets gain 2%: the learner must tell them apart."""
    sets = []
    for i in range(n_core + n_special):
        kind = "core" if i < n_core else "special"
        pts, price = [], 6000 + 100 * i
        for k in range(months):
            y, m = 2024 + (1 + k) // 12, 1 + (1 + k) % 12
            pts.append(("%04d-%02d-01" % (y, m), int(price)))
            price *= 0.98 if kind == "core" else 1.02
            price *= 1.0 + (0.01 if (i + k) % 2 else -0.01)                  # a little noise
        sets.append({"code": "S%02d" % i, "name": "Set %d" % i, "published": "2023-06-01", "kind": kind,
                     "points": pts})
    return sets


class HoldLearning(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.model = calc.learn_hold(fake_sets(), as_of="2026-07-03")

    def test_backtest_trusts_a_real_signal(self):
        for h in calc.HOLD_HORIZONS:
            bt = self.model["backtest"][h]
            self.assertGreaterEqual(bt["right_bps"], 9000, h)
            self.assertTrue(bt["trusted"], h)

    def test_special_hold_core_sell(self):
        sp = calc.hold_advice(self.model, "S20", "special", 8000, today="2026-07-03", published="2023-06-01")
        co = calc.hold_advice(self.model, "S01", "core", 8000, today="2026-07-03", published="2023-06-01")
        self.assertEqual(sp["verdict"], "hold")
        self.assertEqual(co["verdict"], "sell")
        self.assertEqual(sp["best_months"], 12)
        for r in sp["rows"]:
            self.assertLessEqual(r["price_low_cents"], r["price_median_cents"])
            self.assertLessEqual(r["price_median_cents"], r["price_high_cents"])
        self.assertTrue(sp["set_in_history"])
        self.assertIn("not a promise", sp["text"])

    def test_own_set_left_out(self):
        rows = calc.hold_advice(self.model, "S20", "special", 8000)["rows"]
        other = calc.hold_advice(self.model, "NEW", "special", 8000)["rows"]
        self.assertLess(rows[0]["cases"], other[0]["cases"])

    def test_no_signal_is_not_trusted(self):
        # every set moves the same way whatever its kind: kind can't predict, so no firm call
        sets = fake_sets()
        for s in sets:
            s["kind"] = "special" if int(s["code"][1:]) % 2 else "core"
            s["points"] = [(d, 6000 + (300 if (int(s["code"][1:]) + i) % 2 else -300))
                           for i, (d, _c) in enumerate(s["points"])]
        m = calc.learn_hold(sets, as_of="2026-07-03")
        a = calc.hold_advice(m, "X", "core", 6000)
        self.assertEqual(a["verdict"], "unclear")

    def test_walk_forward_never_peeks(self):
        # set 0's case starts in month 10; set 1's cases end in month 14, after it: they can't be used
        cases = [(0, "core", 10, 3, 1.2)] + [(1, "core", 11, 3, 0.8)] * calc.HOLD_MIN_TRAIN
        self.assertEqual(calc._walk_forward(cases)["cases"], 0)
        # starting in month 20, set 1's outcomes are known: set 0 is judged (and called "lower", wrongly)
        later = [(0, "core", 20, 3, 1.2)] + [(1, "core", 11, 3, 0.8)] * calc.HOLD_MIN_TRAIN
        bt = calc._walk_forward(later)
        self.assertEqual(bt["cases"], 1)
        self.assertEqual(bt["right_bps"], 0)

    def test_refusals(self):
        with self.assertRaises(calc.ValidationError):
            calc.hold_advice({}, "S01", "core", 5000)
        with self.assertRaises(calc.ValidationError):
            calc.hold_advice(self.model, "S01", "core", 0)


class History(unittest.TestCase):
    def test_days_wanted(self):
        days = history.days_wanted(date(2024, 5, 2))
        self.assertEqual(days, ["2024-02-08", "2024-03-01", "2024-04-01", "2024-05-01"])
        self.assertEqual(history.days_wanted(date(2024, 5, 1))[-1], "2024-04-01")    # today's isn't out yet

    def test_wanted_groups(self):
        groups = [{"groupId": 1, "name": "Beyond the Brave", "abbreviation": "betb", "publishedOn": "2026-10-09T00"},
                  {"groupId": 2, "name": "Structure Deck: HERO Force", "abbreviation": "SDHF", "publishedOn": "2026-10-01"},
                  {"groupId": 3, "name": "Rarity Collection 5", "abbreviation": "RA05", "publishedOn": "2026-04-17"},
                  {"groupId": 4, "name": "Old Set", "abbreviation": "OLD", "publishedOn": "2019-01-01"},
                  {"groupId": 5, "name": "Far Future", "abbreviation": "FAR", "publishedOn": "2028-01-01"}]
        got = history.wanted_groups(groups, date(2026, 12, 3))
        self.assertEqual([g[0] for g in got], [1, 3])
        self.assertEqual(got[0][1], "BETB")
        self.assertEqual(history.set_kind("Rarity Collection 5"), "special")
        self.assertEqual(history.set_kind("Beyond the Brave"), "core")

    def test_update_downloads_each_archive_once(self):
        import tempfile
        groups = {"results": [{"groupId": 7, "name": "Test Set", "abbreviation": "TST", "publishedOn": "2024-01-05"}]}
        products = {"results": [{"productId": 70, "name": "Test Set Booster Box", "extendedData": []},
                                {"productId": 71, "name": "Card", "extendedData": [{"name": "Number", "value": "1"}]}]}
        asked = []

        def transport(url, headers, timeout):
            asked.append(url)
            self.assertEqual(headers["User-Agent"], prices.USER_AGENT)
            if url == prices.GROUPS_URL:
                return 200, {}, json.dumps(groups).encode()
            if url.endswith("/7/products"):
                return 200, {}, json.dumps(products).encode()
            if "/archive/" in url:
                return 200, {}, b"archive bytes"
            return 404, {}, b""

        def reader(path, day, gids):
            self.assertTrue(Path(path).exists())
            return {7: [{"productId": 70, "marketPrice": 50.0 + int(day[5:7])}, {"productId": 71, "marketPrice": 1}]}

        f = prices.Fetcher(transport=transport, sleep=lambda s: None)
        with tempfile.TemporaryDirectory() as tmp:
            out = history.update(tmp, fetcher=f, archive_fetcher=f, today=date(2024, 4, 15), reader=reader)
            self.assertEqual(out["new_archives"], 3)
            again = history.update(tmp, fetcher=f, archive_fetcher=f, today=date(2024, 4, 15), reader=reader)
            self.assertEqual(again["new_archives"], 0)
            self.assertEqual(sum("/archive/" in u for u in asked), 3)                  # never twice
            s = history.series(tmp)
            self.assertEqual(len(s), 1)
            self.assertEqual(s[0]["points"], [("2024-02-08", 5200), ("2024-03-01", 5300), ("2024-04-01", 5400)])
            self.assertEqual(history.set_info(tmp, "tst")["published"], "2024-01-05")
            self.assertTrue(history.status(tmp)["learned"])

    def test_only_tcgcsv_is_fetched(self):
        f = prices.Fetcher(transport=lambda *a: (200, {}, b""), sleep=lambda s: None)
        with self.assertRaises(prices.FetchError):
            f.get("https://example.com/archive.7z")


def seed_history(data_dir):
    """A learned history in a test data folder: the fake sets, written straight into history.db."""
    con = history.connect(data_dir)
    try:
        with con:
            for i, s in enumerate(fake_sets()):
                gid, pid = 100 + i, 1000 + i
                code = "TST" if i == 0 else s["code"]
                con.execute("INSERT INTO groups VALUES (?, ?, ?, ?, ?, ?)",
                            (gid, code, s["name"], s["published"], s["kind"], "2026-07-01"))
                con.execute("INSERT INTO products VALUES (?, ?, ?, ?)", (pid, gid, s["name"] + " Booster Box", "box"))
                for day, cents in s["points"]:
                    con.execute("INSERT INTO points VALUES (?, ?, ?)", (pid, day, cents))
                    con.execute("INSERT OR IGNORE INTO read_days VALUES (?, ?)", (day, gid))
    finally:
        con.close()


class FindServer(test_server.ServerCase):
    CALC = calc
    PORT, PHONE_PORT = 5485, 0

    def batch(self, **changes):
        return self.ok("POST", "/api/batches", dict(test_server.BATCH, **changes))

    def test_find(self):
        b = self.batch()
        self.batch(name="Other box")
        out = self.ok("POST", "/api/find", {"batch_id": b["id"]})
        self.assertTrue(out["items"])
        self.assertIn("note", out)
        self.refused("POST", "/api/find", {"batch_id": b["id"], "extra": 1})

    def test_bundles_plan_with_a_mix(self):
        a, o = self.batch(), self.batch(name="Other box")
        out = self.ok("POST", "/api/plan", {"batch_id": a["id"], "format": "bundles",
                                            "params": {"packs_per_lot": 2, "mix": [{"batch_id": o["id"], "packs": 1}]}})
        res = out.get("result") or out
        self.assertIn("Other box", res["stats"]["lot_contents"])

    def test_hold_before_and_after_learning(self):
        b = self.batch(set_code="TST")
        out = self.ok("POST", "/api/hold", {"batch_id": b["id"]})
        self.assertFalse(out["learned"])
        self.assertIn("can_read_archives", out)
        seed_history(self.data)
        out = self.ok("POST", "/api/hold", {"batch_id": b["id"]})
        self.assertTrue(out["learned"])
        self.assertIn(out["advice"]["verdict"], ("hold", "sell", "unclear"))
        self.assertEqual(out["advice"]["kind"], "core")
        status = self.ok("GET", "/api/history")
        self.assertTrue(status["status"]["learned"])


if __name__ == "__main__":
    unittest.main()
