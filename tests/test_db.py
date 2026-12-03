"""Tests for ygomath/db.py and ygomath/pullrates.py. Every test uses its own temp folder, never data/.

    python -m unittest tests.test_db -v
"""
import json
import os
import sqlite3
import sys
import tempfile
import threading
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ygomath import db, paths, pullrates  # noqa: E402

BATCH = {"name": "Beyond the Brave, 2 boxes", "set_code": "BETB", "kind": "box", "quantity": 2, "packs_per_unit": 24,
         "price_paid_cents": 10042, "tax_paid_cents": 828, "shipping_in_cents": 0}


class DbCase(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ygomath_db_")
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        db.init(self.data)
        self.con = db.connect(self.data)
        self.addCleanup(self.con.close)

    def session(self, batch_id, packs_used=0):
        sid = db.create_session(self.con, batch_id, "single_packs", {"packs": 24}, {"expected": {}},
                                {"commission_bps": 800}, dict(BATCH, id=batch_id), 226, {"packs_used": 0})
        if packs_used:
            db.add_event(self.con, sid, {"type": "sale", "price_cents": 500, "packs": packs_used}, {"packs_used": packs_used},
                         packs_used)
        return sid


class InitTests(DbCase):
    def test_paths_never_default_to_live_folder_in_tests(self):
        self.assertFalse(paths.is_live(self.data))
        self.assertTrue(paths.is_live(paths.live_data_dir()))
        self.assertEqual(paths.db_path(self.data), self.data / "ygomath.db")

    def test_env_variable_picks_the_data_folder(self):
        old = os.environ.get("YGOMATH_DATA")
        os.environ["YGOMATH_DATA"] = str(self.data / "from_env")
        try:
            self.assertEqual(paths.data_dir(), self.data / "from_env")
            self.assertEqual(paths.data_dir(self.data), self.data)          # an explicit folder wins
        finally:
            if old is None:
                del os.environ["YGOMATH_DATA"]
            else:
                os.environ["YGOMATH_DATA"] = old

    def test_init_twice_is_safe_and_keeps_data(self):
        bid = db.add_batch(self.con, BATCH)
        self.assertEqual(db.init(self.data), db.SCHEMA_VERSION)
        self.assertEqual(db.init(self.data), db.SCHEMA_VERSION)
        self.assertEqual(db.get_batch(self.con, bid)["name"], BATCH["name"])
        self.assertEqual(self.con.execute("PRAGMA user_version").fetchone()[0], db.SCHEMA_VERSION)

    def test_two_starts_at_the_same_moment(self):
        fresh = self.data / "race"
        fresh.mkdir()
        errors = []

        def go():
            try:
                db.init(fresh)
            except Exception as e:          # noqa: BLE001
                errors.append(e)
        threads = [threading.Thread(target=go) for _ in range(6)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        con = db.connect(fresh)
        try:
            tables = {r[0] for r in con.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        finally:
            con.close()
        self.assertTrue({"batches", "sessions", "events", "prices", "settings", "pull_overrides"} <= tables)

    def test_a_newer_database_is_refused_not_downgraded(self):
        self.con.execute("PRAGMA user_version = %d" % (db.SCHEMA_VERSION + 1))
        with self.assertRaises(RuntimeError) as cm:
            db.init(self.data)
        self.assertIn("newer YGOMath", str(cm.exception))

    def test_a_failed_change_is_rolled_back_whole(self):
        with self.assertRaises(sqlite3.IntegrityError):
            with db.tx(self.con):
                db.set_setting(self.con, "a", 1)
                self.con.execute("INSERT INTO events (session_id, seq, json, at) VALUES (999, 1, '{}', 'x')")
        self.assertIsNone(db.get_setting(self.con, "a"))

    def test_a_failed_migration_leaves_no_half_made_tables(self):
        fresh = self.data / "broken"
        fresh.mkdir()
        good = db.MIGRATIONS[1]
        db.MIGRATIONS[1] = good + "; CREATE TABLE batches (again INTEGER)"
        try:
            with self.assertRaises(sqlite3.Error):
                db.init(fresh)
        finally:
            db.MIGRATIONS[1] = good
        con = db.connect(fresh)
        try:
            self.assertEqual(con.execute("SELECT COUNT(*) FROM sqlite_master WHERE type = 'table' AND name = 'batches'")
                             .fetchone()[0], 0)
            self.assertEqual(con.execute("PRAGMA user_version").fetchone()[0], 0)
        finally:
            con.close()
        self.assertEqual(db.init(fresh), db.SCHEMA_VERSION)       # and the next start works

    def test_times(self):
        self.assertEqual(db.now_iso(db.parse_iso("2026-12-03T12:30:00-06:00")), "2026-12-03T18:30:00Z")
        self.assertEqual(db.now_iso(db.parse_iso("2026-12-03")), "2026-12-03T00:00:00Z")
        self.assertIsNone(db.parse_iso("yesterday"))
        self.assertIsNone(db.parse_iso(None))


class BatchTests(DbCase):
    def test_add_change_archive(self):
        bid = db.add_batch(self.con, BATCH, now="2026-12-03T18:00:00Z")
        b = db.get_batch(self.con, bid)
        self.assertEqual((b["quantity"], b["price_paid_cents"], b["created"], b["archived"], b["packs_used"]),
                         (2, 10042, "2026-12-03T18:00:00Z", None, 0))
        self.assertTrue(db.update_batch(self.con, bid, {"price_paid_cents": 9000, "ignored": 1}))
        self.assertEqual(db.get_batch(self.con, bid)["price_paid_cents"], 9000)
        self.assertFalse(db.update_batch(self.con, 999, {"price_paid_cents": 1}))
        self.assertEqual([x["id"] for x in db.list_batches(self.con)], [bid])
        self.assertTrue(db.archive_batch(self.con, bid, now="2026-12-04T00:00:00Z"))
        self.assertEqual(db.list_batches(self.con), [])
        self.assertEqual(len(db.list_batches(self.con, include_archived=True)), 1)       # nothing is deleted
        self.assertFalse(db.archive_batch(self.con, 999))

    def test_packs_used_adds_up_over_sessions(self):
        bid = db.add_batch(self.con, BATCH)
        self.session(bid, packs_used=5)
        self.session(bid, packs_used=7)
        other = db.add_batch(self.con, dict(BATCH, name="other"))
        self.session(other, packs_used=3)
        self.assertEqual(db.get_batch(self.con, bid)["packs_used"], 12)
        self.assertEqual(db.get_batch(self.con, other)["packs_used"], 3)


class SessionTests(DbCase):
    def test_session_keeps_its_fees_snapshot_and_json(self):
        bid = db.add_batch(self.con, BATCH)
        sid = self.session(bid)
        s = db.get_session(self.con, sid)
        self.assertEqual(s["fees"], {"commission_bps": 800})
        self.assertEqual(s["params"], {"packs": 24})
        self.assertEqual(s["batch"]["name"], BATCH["name"])
        self.assertEqual((s["cost_per_pack_cents"], s["ended"], s["rev"]), (226, None, 1))
        self.assertIsNone(db.get_session(self.con, 999))

    def test_events_in_order_and_numbers_never_reused(self):
        bid = db.add_batch(self.con, BATCH)
        sid = self.session(bid)
        a = db.add_event(self.con, sid, {"type": "sale", "price_cents": 500}, {"n": 1}, 1, now="2026-12-03T19:00:00Z")
        b = db.add_event(self.con, sid, {"type": "hit", "rarity": "Secret Rare"}, {"n": 2}, 1)
        self.assertEqual((a, b), (1, 2))
        self.assertTrue(db.delete_event(self.con, sid, b, {"n": 1}, 1))
        self.assertFalse(db.delete_event(self.con, sid, b, {"n": 1}, 1))          # already gone
        c = db.add_event(self.con, sid, {"type": "sale", "price_cents": 400}, {"n": 2}, 2)
        self.assertEqual(c, 3)                                                    # 2 is not handed out again
        rows = db.list_events(self.con, sid)
        self.assertEqual([r[0] for r in rows], [1, 3])
        self.assertEqual(rows[0][1], "2026-12-03T19:00:00Z")
        self.assertEqual(rows[1][2], {"type": "sale", "price_cents": 400})
        s = db.get_session(self.con, sid)
        self.assertEqual((s["summary"], s["packs_used"], s["rev"]), ({"n": 2}, 2, 5))

    def test_end_and_reopen(self):
        bid = db.add_batch(self.con, BATCH)
        sid = self.session(bid)
        self.assertTrue(db.end_session(self.con, sid, now="2026-12-03T21:00:00Z"))
        self.assertTrue(db.end_session(self.con, sid, now="2026-12-03T23:00:00Z"))      # the first end time stays
        self.assertEqual(db.get_session(self.con, sid)["ended"], "2026-12-03T21:00:00Z")
        self.assertTrue(db.end_session(self.con, sid, ended=False))
        self.assertIsNone(db.get_session(self.con, sid)["ended"])
        self.assertFalse(db.end_session(self.con, 999))

    def test_list_sessions_newest_first_with_event_counts(self):
        bid = db.add_batch(self.con, BATCH)
        first, second = self.session(bid, packs_used=1), self.session(bid)
        rows = db.list_sessions(self.con)
        self.assertEqual([(r["id"], r["event_count"]) for r in rows], [(second, 0), (first, 1)])
        self.assertEqual(len(db.list_sessions(self.con, batch_id=999)), 0)

    def test_sale_prices_for_tuning(self):
        betb = db.add_batch(self.con, BATCH)
        ra05 = db.add_batch(self.con, dict(BATCH, set_code="RA05"))
        s1, s2 = self.session(betb), self.session(ra05)
        for sid, ev in ((s1, {"type": "sale", "price_cents": 500, "packs": 1}),
                        (s1, {"type": "sale", "price_cents": 1200, "packs": 3}),        # a bundle: not a per-pack price
                        (s1, {"type": "run", "price_cents": 4000, "packs_opened": 9}),  # a run: not a per-pack price
                        (s1, {"type": "refund", "price_cents": 500}),
                        (s1, {"type": "sale", "price_cents": 450}),
                        (s2, {"type": "sale", "price_cents": 900, "packs": 1})):
            db.add_event(self.con, sid, ev, {}, 0)
        self.assertEqual(db.sale_prices(self.con, "BETB"), [500, 450])
        self.assertEqual(sorted(db.sale_prices(self.con)), [450, 500, 900])


class PriceStoreTests(DbCase):
    ROW = {"set_code": "BETB", "source": "tcgcsv", "kind": "box", "name": "Beyond the Brave Booster Box [1st Edition]",
           "sub_type": "Normal", "product_id": 711263, "market_cents": 5021, "low_cents": 4197, "data_from": "d1"}

    def test_stored_on_change_and_seen_again(self):
        with db.tx(self.con):
            self.assertTrue(db.put_price(self.con, self.ROW, "2026-12-01T00:00:00Z"))
            self.assertFalse(db.put_price(self.con, dict(self.ROW, data_from="d2"), "2026-12-02T00:00:00Z"))   # same price
            self.assertTrue(db.put_price(self.con, dict(self.ROW, market_cents=5100), "2026-12-03T00:00:00Z"))
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM prices").fetchone()[0], 2)     # the history is kept
        first = self.con.execute("SELECT taken_at, seen_at, data_from FROM prices ORDER BY id LIMIT 1").fetchone()
        self.assertEqual(tuple(first), ("2026-12-01T00:00:00Z", "2026-12-02T00:00:00Z", "d2"))
        latest = db.latest_prices(self.con, "BETB")
        self.assertEqual([(r["market_cents"], r["taken_at"]) for r in latest], [(5100, "2026-12-03T00:00:00Z")])

    def test_a_missing_market_price_stays_missing(self):
        with db.tx(self.con):
            db.put_price(self.con, dict(self.ROW, market_cents=None), "2026-12-01T00:00:00Z")
        self.assertIsNone(db.latest_prices(self.con, "BETB")[0]["market_cents"])

    def test_latest_filters(self):
        single = dict(self.ROW, kind="single", name="The Great Gallant Bandit", number="BETB-EN027", rarity="Secret Rare",
                      sub_type="1st Edition", market_cents=1234)
        manual = {"set_code": "BETB", "source": "manual", "kind": "box", "name": "", "market_cents": 4800}
        with db.tx(self.con):
            for r in (self.ROW, single, manual, dict(self.ROW, set_code="GLVI")):
                db.put_price(self.con, r)
        self.assertEqual(len(db.latest_prices(self.con)), 4)
        self.assertEqual(len(db.latest_prices(self.con, "BETB")), 3)
        self.assertEqual([r["kind"] for r in db.latest_prices(self.con, "BETB", singles=True)], ["single"])
        self.assertEqual(sorted(r["source"] for r in db.latest_prices(self.con, "BETB", singles=False)), ["manual", "tcgcsv"])
        with db.tx(self.con):
            self.assertEqual(db.delete_prices(self.con, "BETB", "manual", "box"), 1)
        self.assertEqual(len(db.latest_prices(self.con, "BETB", source="manual")), 0)


class SettingsTests(DbCase):
    def test_settings_round_trip(self):
        self.assertEqual(db.get_setting(self.con, "fees", {"x": 1}), {"x": 1})
        with db.tx(self.con):
            db.set_setting(self.con, "fees", {"commission_bps": 775})
            db.set_setting(self.con, "fees", {"commission_bps": 750})
        self.assertEqual(db.get_setting(self.con, "fees"), {"commission_bps": 750})


class PullRateTests(DbCase):
    def test_built_in_file_matches_the_research(self):
        research = json.loads((ROOT / "research" / "pull_rates.json").read_text(encoding="utf-8"))
        built = pullrates.builtin()
        self.assertEqual([s["code"] for s in built["sets"]], [s["code"] for s in research["sets"]])
        self.assertEqual(len(built["sets"]), 21)
        for s in built["sets"]:
            names = [r["rarity"] for r in s["rarities"]]
            self.assertEqual(len(names), len(set(names)), "%s lists a rarity twice" % s["code"])
            for r in s["rarities"]:
                self.assertIn("source", r)
                self.assertIsInstance(r["confirmed"], bool)
                self.assertTrue(r["per_pack"] is None or 0 <= r["per_pack"] <= 1)
        betb = pullrates.entry(self.con, "betb")
        secret = next(r for r in betb["rarities"] if r["rarity"] == "Secret Rare")
        self.assertEqual((betb["packs_per_box"], betb["cards_per_pack"], betb["boxes_per_case"], betb["packs_per_case"]),
                         (24, 9, 12, 288))
        self.assertEqual((secret["per_box"], secret["per_pack"], secret["confirmed"]), (2, 0.0833, False))
        self.assertTrue(betb["has_rates"])
        self.assertFalse(betb["overridden"])

    def test_the_build_tool_output_is_current(self):
        sys.path.insert(0, str(ROOT / "tools"))
        try:
            import build_pull_rates
        finally:
            sys.path.pop(0)
        research = json.loads((ROOT / "research" / "pull_rates.json").read_text(encoding="utf-8"))
        self.assertEqual(build_pull_rates.render(build_pull_rates.build(research)), paths.PULL_RATES.read_bytes())

    def test_generic_starlight_fills_core_sets_without_a_tally(self):
        star = next(r for r in pullrates.entry(self.con, "CORI")["rarities"] if r["rarity"] == "Starlight Rare")
        self.assertEqual((star["per_pack"], star["derived_from"], star["confirmed"]), (0.0145, "CORE-GENERIC", False))
        self.assertEqual(star["other_sources"][0]["per_pack"], None)          # the research's own row is kept
        glvi = next(r for r in pullrates.entry(self.con, "GLVI")["rarities"] if r["rarity"] == "Starlight Rare")
        self.assertIsNone(glvi["per_pack"])                                    # a 7-card side set is not a core set

    def test_no_rates_and_unknown_sets(self):
        self.assertFalse(pullrates.entry(self.con, "L26P")["has_rates"])
        self.assertIsNone(pullrates.entry(self.con, "ZZZZ"))
        self.assertIsNone(pullrates.entry(self.con, ""))
        self.assertIsNone(pullrates.entry(self.con, "not a code!"))

    def test_override_and_reset(self):
        e = pullrates.save_override(self.con, "betb", {"rarities": [
            {"rarity": "Secret Rare", "per_box": 2, "per_pack": None},
            {"rarity": "Starlight Rare", "per_pack": 0.02, "source": "my 20 boxes", "confirmed": False}]})
        self.assertTrue(e["overridden"])
        self.assertEqual([r["rarity"] for r in e["rarities"]], ["Secret Rare", "Starlight Rare"])
        self.assertEqual(e["rarities"][0]["source"], pullrates.OWN_SOURCE)
        self.assertEqual(e["rarities"][1]["source"], "my 20 boxes")
        self.assertEqual(e["packs_per_box"], 24)                               # what wasn't sent stays
        e = pullrates.save_override(self.con, "BETB", {"packs_per_box": 20})
        self.assertEqual((e["packs_per_box"], len(e["rarities"])), (20, 2))    # a second change adds to the first
        e = pullrates.save_override(self.con, "BETB", {"reset": True})
        self.assertFalse(e["overridden"])
        self.assertEqual(len(e["rarities"]), 6)

    def test_a_set_of_the_users_own(self):
        with self.assertRaises(pullrates.BadRates):
            pullrates.save_override(self.con, "MINE", {"packs_per_box": 24})
        e = pullrates.save_override(self.con, "MINE", {"name": "My mystery box", "packs_per_box": 10,
                                                       "rarities": [{"rarity": "Hit", "per_pack": 0.1}]})
        self.assertEqual((e["name"], e["packs_per_box"], e["has_rates"], e["own_set"]), ("My mystery box", 10, True, True))
        self.assertEqual(pullrates.all_sets(self.con)[-1]["code"], "MINE")
        self.assertIsNone(pullrates.save_override(self.con, "MINE", {"reset": True}))

    def test_bad_rates_are_refused_in_plain_words(self):
        bad = [
            ({"rarities": [{"rarity": "Secret Rare", "per_pack": 1.5}]}, "from 0 to 1"),
            ({"rarities": [{"rarity": "Secret Rare", "per_pack": -0.1}]}, "from 0 to 1"),
            ({"rarities": [{"rarity": "Secret Rare", "per_pack": float("nan")}]}, "from 0 to 1"),
            ({"rarities": [{"rarity": "Secret Rare", "per_box": "two"}]}, "number per box"),
            ({"rarities": [{"rarity": "", "per_box": 2}]}, "needs a name"),
            ({"rarities": [{"rarity": "A", "per_box": 1}, {"rarity": "a", "per_box": 1}]}, "listed twice"),
            ({"rarities": [{"rarity": "A", "per_box": 1, "__proto__": 1}]}, "Unknown rarity field"),
            ({"rarities": "all of them"}, "as a list"),
            ({"packs_per_box": 0}, "whole number"),
            ({"packs_per_box": True}, "whole number"),
            ({"surprise": 1}, "Unknown field"),
            ({}, "Nothing to change"),
            ({"reset": True, "packs_per_box": 3}, "only reset"),
        ]
        for body, words in bad:
            with self.assertRaises(pullrates.BadRates, msg=str(body)) as cm:
                pullrates.save_override(self.con, "BETB", body)
            self.assertIn(words, str(cm.exception))
        with self.assertRaises(pullrates.BadRates):
            pullrates.save_override(self.con, "x", {"packs_per_box": 24})
        self.assertFalse(pullrates.entry(self.con, "BETB")["overridden"])


if __name__ == "__main__":
    unittest.main()
