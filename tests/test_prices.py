"""Tests for ygomath/prices.py. NO network: the real web transport is swapped for one that fails the test if it is
ever called, and every fetch goes through a fake that serves tests/fixtures/tcgcsv/. Temp folders only.

    python -m unittest tests.test_prices -v
"""
import hashlib
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ygomath import db, prices  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "tcgcsv"
T0 = "2026-12-03T02:00:00Z"
URLS = {
    prices.LAST_UPDATED_URL: "last-updated.txt",
    prices.GROUPS_URL: "groups.json",
    prices.PRODUCTS_URL.format(group=24815): "products_24815.json",
    prices.PRICES_URL.format(group=24815): "prices_24815.json",
}


class FakeWeb:
    """Serves the fixtures and remembers every request. No real time passes: sleep() moves the fake clock."""

    def __init__(self):
        self.calls, self.headers, self.sleeps = [], [], []
        self.now = 1000.0
        self.bodies = {url: (FIX / name).read_bytes() for url, name in URLS.items()}
        self.fail = None          # an exception to raise instead of answering
        self.statuses = []        # statuses to answer first (then 200)

    def transport(self, url, headers, timeout):
        self.calls.append(url)
        self.headers.append(dict(headers))
        if self.fail:
            raise self.fail
        if self.statuses:
            return self.statuses.pop(0), {}, b""
        if url not in self.bodies:
            return 404, {}, b""
        return 200, {"content-type": "application/json"}, self.bodies[url]

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.sleeps.append(seconds)
        self.now += seconds

    def fetcher(self, **kw):
        return prices.Fetcher(transport=self.transport, clock=self.clock, sleep=self.sleep, **kw)


def _no_web(*a, **k):
    raise AssertionError("a test tried to use the real internet")


class PricesCase(unittest.TestCase):
    def setUp(self):
        self._real = prices._urllib_transport
        prices._urllib_transport = _no_web
        self.addCleanup(setattr, prices, "_urllib_transport", self._real)
        self.tmp = tempfile.TemporaryDirectory(prefix="ygomath_prices_")
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        db.init(self.data)
        self.con = db.connect(self.data)
        self.addCleanup(self.con.close)
        self.web = FakeWeb()
        self.fetcher = self.web.fetcher()

    def update(self, code="BETB", now=T0, group_id=24815, **kw):
        return prices.update_set(self.con, code, group_id=group_id, fetcher=self.fetcher, now=now, **kw)


class ReadingTests(unittest.TestCase):
    def test_dollars_to_whole_cents(self):
        cases = [(50.21, 5021), (2.2, 220), (31.49, 3149), ("4.47", 447), (0.01, 1), (19.999, 2000), (0.005, 1),
                 (0.004, None),       # rounds to 0 cents: "no price", never $0
                 (1, 100), (252.89, 25289), (8.97, 897)]
        for dollars, cents in cases:
            got = prices.to_cents(dollars)
            self.assertEqual(got if got else None, cents, dollars)
        for bad in (None, 0, 0.0, -1, float("nan"), float("inf"), "abc", "", True, [], {}):
            self.assertIsNone(prices.to_cents(bad), repr(bad))

    def test_no_float_drift(self):
        # 0.1 + 0.2 style traps: these are exact because the text of the number is read, not its binary value
        self.assertEqual(prices.to_cents(1.005), 101)
        self.assertEqual(prices.to_cents(2.675), 268)
        self.assertEqual(prices.to_cents(0.29), 29)

    def test_what_kind_of_product(self):
        cases = {"Beyond the Brave Booster Box [1st Edition]": "box", "Beyond the Brave Booster Pack [1st Edition]": "pack",
                 "Beyond the Brave Tuck Box (Retail Exclusive)": "other", "Beyond the Brave Booster Box Case [1st Edition]": "case",
                 "Magnificent Monsters Display": "case", "Magnificent Monsters Box": "box", "2025 Mega-Pack Tin": "tin",
                 "25th Anniversary Tin: Dueling Mirrors Case": "case", "Rarity Collection V Booster Pack": "pack",
                 "Legendary Modern Decks 2026": "other", "Glorious Victors Blister Pack": "pack", "": "other",
                 "Paradox Mini Box": "other"}
        for name, kind in cases.items():
            self.assertEqual(prices.classify(name), kind, name)

    def test_last_updated_stamp(self):
        self.assertEqual(prices.parse_updated("2026-12-02T20:05:44+0000\n"), "2026-12-02T20:05:44Z")
        self.assertEqual(prices.parse_updated("2026-12-02T15:05:44-0500"), "2026-12-02T20:05:44Z")
        self.assertIsNone(prices.parse_updated("<html>maintenance</html>"))
        self.assertIsNone(prices.parse_updated(""))

    def test_join_products_and_prices(self):
        import json
        products = json.loads((FIX / "products_24815.json").read_text(encoding="utf-8"))["results"]
        price_rows = json.loads((FIX / "prices_24815.json").read_text(encoding="utf-8"))["results"]
        rows = {r["name"]: r for r in prices.parse_products(products, price_rows, "BETB")}
        self.assertEqual(len(rows), 6)            # the unpriced Common and the unknown product 999999 are left out
        box = rows["Beyond the Brave Booster Box [1st Edition]"]
        self.assertEqual((box["kind"], box["market_cents"], box["low_cents"], box["presale"], box["product_id"]),
                         ("box", 5021, 4197, False, 711263))
        pack = rows["Beyond the Brave Booster Pack [1st Edition]"]
        self.assertEqual((pack["kind"], pack["market_cents"], pack["low_cents"]), ("pack", 220, 195))
        case = rows["Beyond the Brave Booster Box Case [1st Edition]"]
        self.assertEqual((case["kind"], case["market_cents"], case["low_cents"]), ("case", None, 60000))
        self.assertEqual(rows["Beyond the Brave Tuck Box (Retail Exclusive)"]["kind"], "other")
        card = rows["The Great Gallant Bandit"]
        self.assertEqual((card["kind"], card["number"], card["rarity"], card["sub_type"], card["market_cents"]),
                         ("single", "BETB-EN027", "Secret Rare", "1st Edition", 1234))
        self.assertNotIn("A Common Nobody Sells", rows)

    def test_join_survives_odd_data(self):
        products = [{"productId": "x"}, {"name": "no id"}, {"productId": 1, "name": "", "extendedData": None},
                    {"productId": 2, "name": "Preorder Booster Box", "presaleInfo": {"isPresale": True}, "extendedData": "junk"},
                    {"productId": 3, "name": "Card with a number only", "extendedData": [{"name": "Number", "value": "X-1"}]}]
        price_rows = [{"productId": None}, {"productId": 1, "marketPrice": 5}, {"productId": 2, "marketPrice": "56.11"},
                      {"productId": 3, "marketPrice": 1.0}, {}]
        rows = prices.parse_products(products, price_rows, "GLVI")
        self.assertEqual([(r["name"], r["kind"], r["market_cents"], r["presale"]) for r in rows],
                         [("Preorder Booster Box", "box", 5611, True)])

    def test_find_group(self):
        import json
        groups = json.loads((FIX / "groups.json").read_text(encoding="utf-8"))["results"]
        self.assertEqual(prices.find_group(groups, "betb"), (24815, "Beyond the Brave"))
        self.assertEqual(prices.find_group(groups, "RA05", "Rarity Collection V"), (23999, "Rarity Collection V"))
        self.assertIsNone(prices.find_group(groups, "RA05"))
        self.assertIsNone(prices.find_group(groups, "ZZZZ", "No Such Set"))


class FetcherTests(PricesCase):
    def test_only_tcgcsv_over_https(self):
        for url in ("http://tcgcsv.com/last-updated.txt", "https://example.com/x", "https://tcgcsv.com.evil.example/x",
                    "file:///C:/Windows/win.ini", "https://user@tcgcsv.com/x"):
            with self.assertRaises(prices.FetchError, msg=url):
                self.fetcher.get(url)
        self.assertEqual(self.web.calls, [])

    def test_redirects_are_not_followed(self):
        with self.assertRaises(prices.FetchError):
            prices._NoRedirects().redirect_request(None, None, 302, "Found", {}, "http://127.0.0.1:5480/api/quit")

    def test_user_agent_and_pause_on_every_request(self):
        for _ in range(3):
            self.fetcher.get(prices.LAST_UPDATED_URL)
        self.assertEqual([h["User-Agent"] for h in self.web.headers], ["YGOMath/1.0 (personal seller tool)"] * 3)
        self.assertEqual(len(self.web.sleeps), 2)                           # none before the first, one before each next
        for s in self.web.sleeps:
            self.assertAlmostEqual(s, prices.MIN_INTERVAL, places=6)
        self.assertGreaterEqual(prices.MIN_INTERVAL, 0.1)                   # TCGCSV asks for 100 ms

    def test_retries_then_gives_up_in_plain_words(self):
        self.web.fail = TimeoutError("timed out")
        with self.assertRaises(prices.FetchError) as cm:
            self.fetcher.get(prices.LAST_UPDATED_URL)
        self.assertEqual(len(self.web.calls), 3)                            # first try + 2 retries
        self.assertIn("could not reach tcgcsv.com", str(cm.exception))

    def test_a_busy_site_is_tried_again(self):
        self.web.statuses = [429, 503]
        self.assertTrue(self.fetcher.get_text(prices.LAST_UPDATED_URL).startswith("2026-12-02"))
        self.assertEqual(len(self.web.calls), 3)

    def test_an_error_page_is_an_error(self):
        self.web.statuses = [403]
        with self.assertRaises(prices.FetchError) as cm:
            self.fetcher.get(prices.LAST_UPDATED_URL)
        self.assertIn("403", str(cm.exception))

    def test_gzip_and_bad_shapes(self):
        import gzip
        self.web.bodies[prices.GROUPS_URL] = gzip.compress(self.web.bodies[prices.GROUPS_URL])
        self.assertEqual(len(self.fetcher.get_results(prices.GROUPS_URL, "set")), 4)
        self.web.bodies[prices.GROUPS_URL] = b"<html>down for maintenance</html>"
        with self.assertRaises(prices.FetchError):
            self.fetcher.get_results(prices.GROUPS_URL, "set")
        self.web.bodies[prices.GROUPS_URL] = b'{"results": "none"}'
        with self.assertRaises(prices.FetchError):
            self.fetcher.get_results(prices.GROUPS_URL, "set")


class UpdateTests(PricesCase):
    def test_first_update_fetches_and_saves(self):
        res = self.update()
        self.assertEqual((res["fetched"], res["offline"], res["requests"]), (True, False, 3))
        self.assertEqual(self.web.calls, [prices.LAST_UPDATED_URL, prices.PRODUCTS_URL.format(group=24815),
                                          prices.PRICES_URL.format(group=24815)])      # last-updated.txt first
        self.assertIn("4 sealed products and 2 single cards", res["message"])
        o = prices.overview(self.con, "BETB", now=T0)
        self.assertEqual((o["best"]["box"]["market_cents"], o["best"]["box"]["low_cents"]), (5021, 4197))
        self.assertEqual(o["best"]["pack"]["market_cents"], 220)
        self.assertTrue(o["best"]["case"]["no_market_price"])
        self.assertEqual(o["data_from"], "2026-12-02T20:05:44Z")
        self.assertEqual(o["message"], "")
        self.assertFalse(o["can_update_now"])
        self.assertEqual([c["number"] for c in o["singles"]], ["BETB-EN001", "BETB-EN027"])   # most valuable first
        self.assertEqual(o["singles_info"]["source"], "tcgcsv")

    def test_group_looked_up_once_when_unknown(self):
        res = self.update(group_id=None)
        self.assertTrue(res["fetched"])
        self.assertEqual(self.web.calls[1], prices.GROUPS_URL)
        self.assertEqual(res["requests"], 4)
        state = db.get_setting(self.con, prices.STATE_KEY)
        self.assertEqual(state["sets"]["BETB"]["group_id"], 24815)
        self.assertEqual(state["groups"]["by_code"]["GLVI"], [24822, "Glorious Victors"])
        self.assertEqual(state["requests"], {"2026-12-03": 4})

    def test_at_most_once_a_day(self):
        self.update()
        again = self.update(now="2026-12-03T10:00:00Z")           # 8 hours later
        self.assertEqual((again["fetched"], again["requests"]), (False, 0))
        self.assertIn("already checked", again["message"])
        self.assertEqual(len(self.web.calls), 3)                  # nothing was asked

    def test_next_day_same_data_costs_one_request(self):
        self.update()
        res = self.update(now="2026-12-04T03:00:00Z")             # 25 hours later, the site has nothing newer
        self.assertEqual((res["fetched"], res["requests"]), (False, 1))
        self.assertEqual(self.web.calls[3:], [prices.LAST_UPDATED_URL])
        self.assertIn("No new prices yet", res["message"])
        self.assertFalse(prices.overview(self.con, "BETB", now="2026-12-04T03:00:00Z")["can_update_now"])

    def test_new_data_is_fetched_and_stored_on_change(self):
        self.update()
        self.web.bodies[prices.LAST_UPDATED_URL] = b"2026-12-03T20:04:00+0000"
        self.web.bodies[prices.PRICES_URL.format(group=24815)] = self.web.bodies[
            prices.PRICES_URL.format(group=24815)].replace(b'"marketPrice": 50.21', b'"marketPrice": 48.5')
        res = self.update(now="2026-12-04T03:00:00Z")
        self.assertEqual((res["fetched"], res["requests"]), (True, 3))
        o = prices.overview(self.con, "BETB", now="2026-12-04T03:00:00Z")
        self.assertEqual(o["best"]["box"]["market_cents"], 4850)
        self.assertEqual(o["best"]["box"]["first_seen_at"], "2026-12-04T03:00:00Z")
        self.assertEqual(o["best"]["pack"]["first_seen_at"], T0)                 # unchanged: first seen stays
        self.assertEqual(o["best"]["pack"]["taken_at"], "2026-12-04T03:00:00Z")  # ...and it was confirmed again
        boxes = self.con.execute("SELECT market_cents FROM prices WHERE kind = 'box' ORDER BY id").fetchall()
        self.assertEqual([r[0] for r in boxes], [5021, 4850])                    # the old price is kept as history

    def test_offline_keeps_the_saved_prices_and_says_their_date(self):
        self.update()
        self.web.fail = OSError("no internet")
        res = self.update(now="2026-12-06T03:00:00Z")
        self.assertEqual((res["fetched"], res["offline"]), (False, True))
        self.assertIn("Couldn't get new prices", res["message"])
        self.assertIn("Showing the prices saved on 2026-12-0", res["message"])
        o = prices.overview(self.con, "BETB", now="2026-12-06T03:00:00Z")
        self.assertEqual(o["best"]["box"]["market_cents"], 5021)
        self.assertEqual((o["best"]["box"]["age_days"], o["best"]["box"]["old"]), (3, True))
        self.assertIn("3 days old", o["message"])
        self.assertTrue(o["can_update_now"])                                     # a failed try is not "checked"

    def test_offline_with_nothing_saved(self):
        self.web.fail = OSError("no internet")
        res = self.update()
        self.assertTrue(res["offline"])
        self.assertIn("type them by hand", res["message"])
        o = prices.overview(self.con, "BETB", now=T0)
        self.assertEqual((o["sealed"], o["best"], o["singles"]), ([], {}, []))
        self.assertIn("No prices are saved for BETB yet", o["message"])

    def test_a_changed_format_stores_nothing(self):
        self.web.bodies[prices.PRICES_URL.format(group=24815)] = b'{"oops": true}'
        res = self.update()
        self.assertTrue(res["offline"])
        self.assertIn("new shape", res["message"])
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM prices").fetchone()[0], 0)

    def test_unknown_set(self):
        res = self.update(code="ZZZZ", group_id=None)
        self.assertEqual((res["fetched"], res["offline"]), (False, False))
        self.assertIn("no set with the code ZZZZ", res["message"])
        calls = len(self.web.calls)
        self.update(code="ZZZZ", group_id=None, now="2026-12-03T03:00:00Z")
        self.assertEqual(len(self.web.calls) - calls, 1)        # only last-updated.txt: the set list is not re-read

    def test_daily_request_limit(self):
        with db.tx(self.con):
            db.set_setting(self.con, prices.STATE_KEY, {"requests": {"2026-12-03": prices.MAX_REQUESTS_PER_DAY}})
        res = self.update()
        self.assertTrue(res["offline"])
        self.assertIn("limit", res["message"])
        self.assertEqual(self.web.calls, [])
        self.assertTrue(self.update(now="2026-12-04T02:00:00Z")["fetched"])     # a new day

    def test_preorder_prices_are_flagged(self):
        url = prices.PRODUCTS_URL.format(group=24815)
        self.web.bodies[url] = self.web.bodies[url].replace(b'"isPresale": false', b'"isPresale": true')
        self.update()
        o = prices.overview(self.con, "BETB", now=T0)
        self.assertTrue(o["best"]["box"]["presale"])
        self.assertIn("pre-order", o["message"])


class ManualTests(PricesCase):
    def test_a_typed_price_wins_and_can_be_taken_away(self):
        self.update()
        prices.set_manual(self.con, "BETB", "box", 4600, now=T0)
        o = prices.overview(self.con, "BETB", now=T0)
        self.assertEqual((o["best"]["box"]["market_cents"], o["best"]["box"]["manual"], o["best"]["box"]["old"]),
                         (4600, True, False))
        self.assertEqual(o["best"]["pack"]["market_cents"], 220)
        self.assertEqual(len(o["sealed"]), 5)                     # the fetched box price is still listed
        prices.set_manual(self.con, "BETB", "box", None)
        self.assertEqual(prices.overview(self.con, "BETB", now=T0)["best"]["box"]["market_cents"], 5021)

    def test_typed_price_for_a_set_with_no_data(self):
        prices.set_manual(self.con, "MINE", "pack", 399, name="Mystery pack", now=T0)
        o = prices.overview(self.con, "MINE", now="2026-12-30T00:00:00Z")
        self.assertEqual((o["best"]["pack"]["market_cents"], o["best"]["pack"]["name"]), (399, "Mystery pack"))
        self.assertFalse(o["best"]["pack"]["old"])                # your own price never goes "old"
        self.assertEqual(o["message"], "")

    def test_bad_typed_prices(self):
        for kind, cents in (("box", 0), ("box", -5), ("box", 4.5), ("box", "46"), ("box", True), ("single", 100),
                            ("crate", 100), ("box", 10 ** 12)):
            with self.assertRaises(prices.BadPrice, msg=(kind, cents)):
                prices.set_manual(self.con, "BETB", kind, cents)
        with self.assertRaises(prices.BadPrice):
            prices.set_manual(self.con, "BETB", "box", 100, name="x" * 201)
        self.assertEqual(self.con.execute("SELECT COUNT(*) FROM prices").fetchone()[0], 0)

    def test_all_sets_list(self):
        self.update()
        prices.set_manual(self.con, "RA05", "box", 9000, now=T0)
        o = prices.overview(self.con, None, now=T0)
        self.assertEqual(sorted({r["set_code"] for r in o["sealed"]}), ["BETB", "RA05"])
        self.assertNotIn("singles", o)
        self.assertEqual(o["checked"]["BETB"]["data_from"], "2026-12-02T20:05:44Z")


class NewsBotTests(PricesCase):
    def make_newsbot(self, taken_at):
        path = self.data / "newsbot_copy" / "newsbot.db"
        path.parent.mkdir(exist_ok=True)
        con = sqlite3.connect(path)
        con.executescript("""
            CREATE TABLE cards (card_id INTEGER PRIMARY KEY, name TEXT);
            CREATE TABLE price_last (card_id INTEGER, set_code TEXT, rarity TEXT, source TEXT, price_usd REAL,
                                     taken_at TEXT, stored_at TEXT);
        """)
        con.executemany("INSERT INTO cards VALUES (?, ?)", [(1, "The Great Gallant Bandit"), (2, "Red-Eyes Black Dragon Exceed"),
                                                           (3, "Somebody Else")])
        con.executemany("INSERT INTO price_last VALUES (?, ?, ?, ?, ?, ?, ?)", [
            (1, "BETB-EN027", "Starlight Rare (Extended Art)", "tcgplayer", 252.89, taken_at, taken_at),
            (2, "BETB-EN001", "Starlight Rare (Extended Art)", "tcgplayer", 249.68, taken_at, taken_at),
            (2, "BETB-EN001", "Secret Rare", "coolstuffinc", 5.0, taken_at, taken_at),       # another shop: not used
            (2, "", "", "tcgplayer", 1.0, taken_at, taken_at),                               # card-level: not used
            (3, "BETBX-EN001", "Common", "tcgplayer", 9.0, taken_at, taken_at),              # another set
            (3, "GLVI-EN001", "Secret Rare", "tcgplayer", 30.0, taken_at, taken_at),
        ])
        con.commit()
        con.close()
        return path

    def test_reads_one_sets_printings_in_cents(self):
        path = self.make_newsbot("2026-12-03T02:00:01Z")
        rows = prices.newsbot_singles(path, "BETB")
        self.assertEqual(sorted((r["number"], r["market_cents"]) for r in rows),
                         [("BETB-EN001", 24968), ("BETB-EN027", 25289)])
        self.assertEqual(rows[0]["source"], "newsbot")

    def test_the_file_is_never_changed(self):
        path = self.make_newsbot("2026-12-03T02:00:01Z")
        before = (hashlib.sha256(path.read_bytes()).hexdigest(), sorted(p.name for p in path.parent.iterdir()))
        prices.newsbot_singles(path, "BETB")
        prices.singles(self.con, "BETB", newsbot_db=path, now=T0)
        after = (hashlib.sha256(path.read_bytes()).hexdigest(), sorted(p.name for p in path.parent.iterdir()))
        self.assertEqual(before, after)             # same bytes, and no journal or other file left beside it
        ro = sqlite3.connect("file:" + path.as_posix() + "?mode=ro", uri=True)
        try:
            with self.assertRaises(sqlite3.OperationalError):       # the way it is opened can't write at all
                ro.execute("DELETE FROM price_last")
        finally:
            ro.close()

    def test_missing_broken_or_odd_files_mean_no_newsbot(self):
        self.assertIsNone(prices.newsbot_singles(None, "BETB"))
        self.assertIsNone(prices.newsbot_singles(self.data / "nope.db", "BETB"))
        self.assertFalse((self.data / "nope.db").exists())          # asking must not create it
        junk = self.data / "junk.db"
        junk.write_bytes(b"this is not a database")
        self.assertIsNone(prices.newsbot_singles(junk, "BETB"))
        empty = self.data / "empty.db"
        sqlite3.connect(empty).close()
        self.assertIsNone(prices.newsbot_singles(empty, "BETB"))    # no such tables
        path = self.make_newsbot("2026-12-03T02:00:01Z")
        for code in ("", "BE%", "BETB' OR 1=1 --", "betb", "CORE-GENERIC"):
            self.assertIsNone(prices.newsbot_singles(path, code), code)

    def test_fresh_newsbot_is_used_first(self):
        self.update()
        path = self.make_newsbot("2026-12-01T20:00:00Z")            # 1 day and 6 hours old
        rows, info = prices.singles(self.con, "BETB", newsbot_db=path, now=T0)
        self.assertEqual((info["source"], info["age_days"], info["old"], info["count"]), ("newsbot", 1, False, 2))
        self.assertEqual(rows[0]["market_cents"], 25289)

    def test_newsbot_older_than_3_days_falls_back_to_our_own_copy(self):
        self.update()
        path = self.make_newsbot("2026-11-28T02:00:01Z")            # 5 days old
        rows, info = prices.singles(self.con, "BETB", newsbot_db=path, now=T0)
        self.assertEqual((info["source"], info["old"]), ("tcgcsv", False))
        self.assertEqual([r["market_cents"] for r in rows], [24968, 1234])
        self.assertEqual(rows[1]["rarity"], "Secret Rare (1st Edition)")

    def test_old_newsbot_is_still_better_than_nothing(self):
        path = self.make_newsbot("2026-11-28T02:00:01Z")
        rows, info = prices.singles(self.con, "BETB", newsbot_db=path, now=T0)
        self.assertEqual((info["source"], info["old"], len(rows)), ("newsbot", True, 2))

    def test_no_newsbot_no_own_copy(self):
        rows, info = prices.singles(self.con, "BETB", newsbot_db=None, now=T0)
        self.assertEqual((rows, info["source"], info["count"]), ([], None, 0))


if __name__ == "__main__":
    unittest.main()
