"""Tests for ygomath/art.py. NO network: the real web transport is swapped for one that fails the test if it is
ever called, and every fetch goes through a fake that serves tests/fixtures/art/ and tiny fake JPEG bytes.
Temp folders only.

    python -m unittest tests.test_art -v
"""
import json
import sys
import tempfile
import threading
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ygomath import art  # noqa: E402

FIX = ROOT / "tests" / "fixtures" / "art"
T0 = datetime(2026, 12, 3, 10, 0, 0, tzinfo=timezone.utc)
NAME_URL = art.CARDINFO_URL.format(name="Beyond%20the%20Brave")
UNPRICED_TOP8 = [10000001, 10000002, 10000003, 10000004, 10000008, 10000005, 10000009, 10000010]


def jpeg(tag):
    return b"\xff\xd8\xff\xe0" + str(tag).encode() + b"\xff\xd9"


class FakeWeb:
    """Serves the fixtures and remembers every request. No real time passes: sleep() moves the fake clock."""

    def __init__(self):
        self.calls, self.times, self.headers = [], [], []
        self.now = 1000.0
        self.bodies = {NAME_URL: (FIX / "cardinfo_BETB.json").read_bytes(),
                       art.CARDSETS_URL: (FIX / "cardsets.json").read_bytes(),
                       art.SET_IMG_URL.format(code="BETB"): jpeg("set")}
        self.missing = set()      # urls answered with 404
        self.fail = None          # an exception to raise instead of answering
        self.gate = None          # a threading.Event every request waits for
        self.lock = threading.Lock()

    def transport(self, url, headers, timeout):
        with self.lock:
            self.calls.append(url)
            self.times.append(self.now)
            self.headers.append(dict(headers))
        if self.gate is not None:
            self.gate.wait(10)
        if self.fail:
            raise self.fail
        if url in self.missing:
            return 404, {}, b""
        if url in self.bodies:
            return 200, {}, self.bodies[url]
        if url.startswith("https://images.ygoprodeck.com/images/cards_cropped/"):
            return 200, {"content-type": "image/jpeg"}, jpeg(url.rsplit("/", 1)[1])
        if url.startswith("https://db.ygoprodeck.com/api/v7/cardinfo.php"):
            return 400, {}, b'{"error":"No card matching your query was found in the database."}'
        return 404, {}, b""

    def clock(self):
        return self.now

    def sleep(self, seconds):
        with self.lock:
            self.now += seconds

    def fetcher(self, **kw):
        return art.Fetcher(transport=self.transport, clock=self.clock, sleep=self.sleep, **kw)


def _no_web(*a, **k):
    raise AssertionError("a test tried to use the real internet")


def candidate(name, *rarities, id_=None):
    return {"name": name, "id": id_ or abs(hash(name)) % 10 ** 8 + 1,
            "printings": [["BETB-EN%03d" % (i + 1), r] for i, r in enumerate(rarities)]}


class RankingTests(unittest.TestCase):
    def test_rarity_order_and_spelling_quirks(self):
        names = list(art.RARITIES)
        cards = [candidate("Card %02d" % i, r.replace("Platinum", "PLatinum"), id_=i + 1) for i, r in enumerate(names)]
        got = art.choose(list(reversed(cards)), limit=None)
        self.assertEqual([c["rarity"] for c in got], names)
        self.assertEqual(art.rarity_name("PLatinum Secret Rare"), "Platinum Secret Rare")
        self.assertEqual(art.rarity_name("Super Rare (1st Edition)"), "Super Rare")
        self.assertEqual(art.rarity_name("Collectors Rare"), "Collector's Rare")
        self.assertIsNone(art.rarity_name("Mystery Foil"))
        self.assertEqual(art.rarity_rank("Mystery Foil"), len(art.RARITIES))

    def test_price_beats_rarity(self):
        cards = [candidate("Shiny", "Starlight Rare", id_=1), candidate("Pricey", "Super Rare", id_=2),
                 candidate("Cheap", "Ultra Rare", id_=3)]
        prices = [{"name": "Pricey", "rarity": "Super Rare", "market_cents": 4000},
                  {"name": "Cheap", "rarity": "Ultra Rare", "market_cents": 50}]
        got = art.choose(cards, prices)
        self.assertEqual([c["id"] for c in got], [2, 3, 1])
        self.assertEqual([c["market_cents"] for c in got], [4000, 50, None])

    def test_best_printing_per_card(self):
        card = candidate("Dragon", "Common", "Starlight Rare", "Ultra Rare", id_=7)
        got = art.choose([card])
        self.assertEqual(len(got), 1)
        self.assertEqual((got[0]["rarity"], got[0]["number"]), ("Starlight Rare", "BETB-EN002"))
        # a known price picks its printing over an unpriced better rarity
        got = art.choose([card], [{"name": "Dragon", "rarity": "Ultra Rare", "market_cents": 900}])
        self.assertEqual((got[0]["rarity"], got[0]["market_cents"]), ("Ultra Rare", 900))
        # the higher of two priced printings
        got = art.choose([card], [{"name": "Dragon", "rarity": "Ultra Rare", "market_cents": 900},
                                  {"name": "Dragon", "rarity": "Starlight Rare", "market_cents": 25000}])
        self.assertEqual((got[0]["rarity"], got[0]["market_cents"]), ("Starlight Rare", 25000))

    def test_eight_at_most_super_rare_floor_and_fallback(self):
        srs = [candidate("SR %d" % i, "Super Rare", id_=i + 1) for i in range(9)]
        common = candidate("Pricey Common", "Common", id_=100)
        prices = [{"name": "Pricey Common", "rarity": "Common", "market_cents": 99999}]
        got = art.choose(srs + [common], prices)
        self.assertEqual(len(got), 8)
        self.assertNotIn(100, [c["id"] for c in got])
        # too few Super Rares and better: the rest fill up, priced first
        few = srs[:3] + [common, candidate("Plain Rare", "Rare", id_=101)]
        got = art.choose(few, prices)
        self.assertEqual([c["id"] for c in got], [1, 2, 3, 100, 101])

    def test_price_names_with_suffixes(self):
        cards = [candidate("Blue-Eyes Brave Dragon", "Super Rare", "Starlight Rare", id_=1),
                 candidate("Aster", "Ultra Rare", "Quarter Century Secret Rare", id_=2),
                 candidate("Lonely", "Secret Rare", id_=3)]
        prices = [
            {"name": "BLUE-EYES brave dragon (Starlight Rare)", "rarity": "", "market_cents": 30000},
            {"name": "Aster (Quarter Century Secret Rare)", "rarity": "Quarter Century Secret Rare (1st Edition)",
             "market_cents": 1200},
            {"name": "Aster", "rarity": "Ultra Rare (Unlimited)", "market_cents": 80},
            {"name": "Lonely (Alternate Art)", "rarity": "Ultra Rare", "market_cents": 700},   # one printing: name only
            {"name": "Nobody", "rarity": "Common", "market_cents": 5},
            {"name": "Bad", "rarity": "Common", "market_cents": 1.5},
            "not a dict"]
        got = {c["id"]: c for c in art.choose(cards, prices)}
        self.assertEqual((got[1]["rarity"], got[1]["market_cents"]), ("Starlight Rare", 30000))
        self.assertEqual((got[2]["rarity"], got[2]["market_cents"]), ("Quarter Century Secret Rare", 1200))
        self.assertEqual(got[3]["market_cents"], 700)
        self.assertEqual(art.norm_name("Dark Magician (Quarter Century Secret Rare) (Alternate Art)"), "dark magician")

    def test_parse_cards_keeps_this_set_only(self):
        data = json.loads((FIX / "cardinfo_BETB.json").read_text(encoding="utf-8"))
        cards = {c["name"]: c for c in art.parse_cards(data, "BETB")}
        self.assertNotIn("Reprint Elsewhere", cards)
        self.assertEqual(len(cards), 14)
        aster = cards["Brave Knight Aster"]
        self.assertEqual(aster["printings"], [["BETB-EN002", "Super Rare"], ["BETB-EN002", "Quarter Century Secret Rare"]])
        self.assertEqual(cards["Brave Dragon of Light"]["id"], 10000001)       # the first picture, not the alternate
        self.assertEqual([c["id"] for c in art.choose(list(cards.values()))], UNPRICED_TOP8)
        with self.assertRaises(art.FetchError):
            art.parse_cards({"oops": 1}, "BETB")


class ArtCase(unittest.TestCase):
    def setUp(self):
        self._real = art._urllib_transport
        art._urllib_transport = _no_web
        self.addCleanup(setattr, art, "_urllib_transport", self._real)
        self.tmp = tempfile.TemporaryDirectory(prefix="ygomath_art_")
        self.addCleanup(self.tmp.cleanup)
        self.data = Path(self.tmp.name)
        self.web = FakeWeb()
        self.clock = [T0]
        self.logs = []
        self.art = self.make()

    def make(self):
        return art.Art(self.data, fetcher=self.web.fetcher(), log=self.logs.append, now=lambda: self.clock[0])

    def later(self, **kw):
        self.clock[0] = self.clock[0] + timedelta(**kw)

    def ensure_and_wait(self, *a, **kw):
        out = self.art.ensure(*a, **kw)
        self.assertTrue(self.art.wait(timeout=10))
        return out


class StatusTests(ArtCase):
    def test_status_before_and_after(self):
        s = self.art.status("BETB")
        self.assertEqual((s["state"], s["cards"], s["set_image"], s["fetched_at"]), ("missing", [], None, None))
        self.assertEqual(self.web.calls, [])
        s = self.art.refresh_now("BETB", "Beyond the Brave")
        self.assertEqual(s["state"], "ready")
        self.assertEqual(s["set_name"], "Beyond the Brave")
        self.assertEqual(s["set_image"], "/art/set-BETB.jpg")
        self.assertEqual(s["fetched_at"], "2026-12-03T10:00:00Z")
        self.assertIn("saved 2026-12-03", s["note"])
        self.assertEqual([c["id"] for c in s["cards"]], UNPRICED_TOP8)
        first = s["cards"][0]
        self.assertEqual((first["name"], first["rarity"], first["img"], first["market_cents"]),
                         ("Brave Dragon of Light", "Starlight Rare", "/art/c-10000001.jpg", None))
        self.assertEqual(s["cards"][2]["rarity"], "Platinum Secret Rare")
        json.dumps(s, allow_nan=False)
        # what was fetched: the card list, the set picture, 8 art crops; all to YGOPRODeck over https
        self.assertEqual(self.web.calls[0], NAME_URL)
        self.assertEqual(len(self.web.calls), 10)
        self.assertTrue(all(art.allowed(u) for u in self.web.calls))
        self.assertTrue(all(h["User-Agent"] == art.USER_AGENT for h in self.web.headers))
        # files and the JSON on disk; a fresh Art reads them without the network
        self.assertEqual(self.art.file("c-10000001.jpg").read_bytes(), jpeg("10000001.jpg"))
        doc = json.loads((self.data / "art" / "BETB.json").read_text(encoding="utf-8"))
        self.assertEqual([c["id"] for c in doc["cards"]], UNPRICED_TOP8)
        self.assertEqual(list((self.data / "art").glob("*.tmp")), [])
        calls = len(self.web.calls)
        again = self.make().status("BETB")
        self.assertEqual(again, s)
        self.assertEqual(len(self.web.calls), calls)

    def test_no_set_code(self):
        for code in (None, "", "bad code!", "TOOLONGCODE", "../x"):
            s = self.art.ensure(code, "Something")
            self.assertEqual(s["state"], "none", code)
            self.assertEqual(s["cards"], [])
            json.dumps(s, allow_nan=False)
        self.assertEqual(self.web.calls, [])
        self.assertEqual(self.art.status("betb")["code"], "BETB")

    def test_set_without_picture_still_works(self):
        self.web.missing.add(art.SET_IMG_URL.format(code="BETB"))
        s = self.art.refresh_now("BETB", "Beyond the Brave")
        self.assertEqual((s["state"], s["set_image"], len(s["cards"])), ("ready", None, 8))
        # the missing set picture is not asked for again on an images-only run
        n = len(self.web.calls)
        (self.data / "art" / "img" / "c-10000010.jpg").unlink()
        self.later(hours=2)
        self.ensure_and_wait("BETB", "Beyond the Brave")
        self.assertEqual(self.web.calls[n:], [art.CARD_IMG_URL.format(id=10000010)])

    def test_partial_image_failure(self):
        self.web.missing.add(art.CARD_IMG_URL.format(id=10000002))
        self.web.bodies[art.CARD_IMG_URL.format(id=10000004)] = b"<html>not a picture</html>"
        s = self.art.refresh_now("BETB", "Beyond the Brave")
        self.assertEqual(s["state"], "ready")
        ids = [c["id"] for c in s["cards"]]
        self.assertEqual(len(ids), 8)
        self.assertNotIn(10000002, ids)
        self.assertNotIn(10000004, ids)
        self.assertEqual(ids[-2:], [10000007, 10000015])        # the next best filled up
        self.assertIsNone(self.art.file("c-10000002.jpg"))
        self.assertIsNone(self.art.file("c-10000004.jpg"))
        # those two are not retried on every call
        n = len(self.web.calls)
        for _ in range(5):
            self.ensure_and_wait("BETB", "Beyond the Brave")
        self.assertEqual(len(self.web.calls), n)

    def test_failed_update_keeps_what_is_saved(self):
        self.art.refresh_now("BETB", "Beyond the Brave")
        self.later(days=8)
        self.web.fail = OSError("down")
        s = self.ensure_and_wait("BETB", "Beyond the Brave")
        s = self.art.status("BETB")
        self.assertEqual(s["state"], "ready")
        self.assertEqual(len(s["cards"]), 8)
        self.assertIn("last try to update it failed", s["note"])


class EnsureTests(ArtCase):
    def test_ensure_starts_only_one_thread(self):
        self.web.gate = threading.Event()
        before = threading.active_count()
        results = []

        def call():
            results.append(self.art.ensure("BETB", "Beyond the Brave")["state"])

        callers = [threading.Thread(target=call) for _ in range(20)]
        for t in callers:
            t.start()
        for t in callers:
            t.join(10)
        self.assertEqual(results, ["fetching"] * 20)
        self.assertLessEqual(threading.active_count(), before + 1)
        self.assertEqual(self.art.status("BETB")["state"], "fetching")
        self.web.gate.set()
        self.assertTrue(self.art.wait("BETB", timeout=10))
        self.assertEqual(self.web.calls.count(NAME_URL), 1)
        self.assertEqual(len(self.web.calls), 10)
        self.assertEqual(self.art.status("BETB")["state"], "ready")

    def test_cache_age_seven_days(self):
        self.ensure_and_wait("BETB", "Beyond the Brave")
        self.assertEqual(self.web.calls.count(NAME_URL), 1)
        n = len(self.web.calls)
        self.later(days=6, hours=23)
        s = self.ensure_and_wait("BETB", "Beyond the Brave")
        self.assertEqual((s["state"], len(self.web.calls)), ("ready", n))
        self.later(hours=2)                     # now older than 7 days
        self.ensure_and_wait("BETB", "Beyond the Brave")
        self.assertEqual(self.web.calls[n:], [NAME_URL])        # pictures already on disk are not fetched again
        s = self.art.status("BETB")
        self.assertEqual(s["fetched_at"], "2026-12-10T11:00:00Z")

    def test_failure_back_off(self):
        self.web.fail = OSError("no network")
        s = self.ensure_and_wait("BETB", "Beyond the Brave")
        s = self.art.status("BETB")
        self.assertEqual(s["state"], "error")
        self.assertIn("Couldn't get the card art", s["note"])
        self.assertIn("try again after", s["note"])
        n = len(self.web.calls)
        self.assertEqual(n, 3)                  # the first try and two retries
        for minutes in (1, 30, 59):
            self.clock[0] = T0 + timedelta(minutes=minutes)
            self.ensure_and_wait("BETB", "Beyond the Brave")
        self.assertEqual(len(self.web.calls), n)
        self.web.fail = None
        self.clock[0] = T0 + timedelta(minutes=61)
        s = self.ensure_and_wait("BETB", "Beyond the Brave")
        self.assertEqual(self.art.status("BETB")["state"], "ready")
        self.assertNotIn("failed", self.art.status("BETB")["note"])

    def test_unknown_set(self):
        s = self.art.refresh_now("NOPE", "No Such Set")
        self.assertEqual(s["state"], "error")
        self.assertIn("no set with the code NOPE", s["note"])
        self.assertEqual(self.web.calls, [art.CARDINFO_URL.format(name="No%20Such%20Set"), art.CARDSETS_URL])
        n = len(self.web.calls)
        for _ in range(5):
            self.later(minutes=5)
            self.ensure_and_wait("NOPE", "No Such Set")
        self.assertEqual(len(self.web.calls), n)
        # an hour later it looks again, but the set list is not fetched again within the week
        self.later(hours=1)
        self.ensure_and_wait("NOPE", "No Such Set")
        self.assertEqual(self.web.calls[n:], [art.CARDINFO_URL.format(name="No%20Such%20Set")])

    def test_fallback_through_the_set_list(self):
        s = self.art.refresh_now("BETB", "Beyond The Brave Booster")
        self.assertEqual(s["state"], "ready")
        self.assertEqual(s["set_name"], "Beyond the Brave")
        self.assertEqual(self.web.calls[:3], [art.CARDINFO_URL.format(name="Beyond%20The%20Brave%20Booster"),
                                              art.CARDSETS_URL, NAME_URL])
        cache = json.loads((self.data / "art" / "cardsets.json").read_text(encoding="utf-8"))
        self.assertEqual(cache["sets"]["BETB"], ["Beyond the Brave", "Beyond the Brave: Sneak Peek"])
        # no set name at all works too, and the set list is reused (one fetch a week at most)
        n = len(self.web.calls)
        s = self.art.refresh_now("BETB", None)
        self.assertEqual(s["state"], "ready")
        self.assertEqual(self.web.calls[n:], [NAME_URL])

    def test_new_prices_rerank_without_the_network(self):
        self.art.refresh_now("BETB", "Beyond the Brave")
        n = len(self.web.calls)
        prices = [{"name": "Bold Sparrow (Super Rare)", "rarity": "Super Rare", "market_cents": 2500}]
        s = self.art.ensure("BETB", "Beyond the Brave", prices)
        self.assertEqual(s["state"], "ready")
        self.assertEqual((s["cards"][0]["id"], s["cards"][0]["market_cents"]), (10000010, 2500))
        self.assertEqual(len(self.web.calls), n)
        # a price that brings in a card with no picture yet: one images-only download
        prices.append({"name": "Spirit of Valor", "rarity": "Super Rare", "market_cents": 4000})
        self.ensure_and_wait("BETB", "Beyond the Brave", prices)
        self.assertEqual(self.web.calls[n:], [art.CARD_IMG_URL.format(id=10000015)])
        s = self.art.status("BETB")
        self.assertEqual([c["id"] for c in s["cards"]][:2], [10000015, 10000010])
        self.assertEqual(len(s["cards"]), 8)


class FileTests(ArtCase):
    def test_file_names(self):
        self.art.refresh_now("BETB", "Beyond the Brave")
        self.assertEqual(self.art.file("set-BETB.jpg"), self.data / "art" / "img" / "set-BETB.jpg")
        self.assertIsNotNone(self.art.file("c-10000001.jpg"))
        self.assertIsNone(self.art.file("c-99999999.jpg"))          # fine name, no such file
        (self.data / "art" / "secret.jpg").write_bytes(b"x")
        for bad in ("../secret.jpg", "..\\secret.jpg", "set-betb.jpg", "c-1.png", "c-12345678901.jpg",
                    "set-BETB.jpg/../../secret.jpg", "C:\\Windows\\win.ini", "c-1.jpg\x00", "c-1.jpg.", " c-1.jpg",
                    "/art/c-10000001.jpg", "BETB.json", "", None, 5, b"c-1.jpg"):
            self.assertIsNone(self.art.file(bad), repr(bad))


class FetcherTests(unittest.TestCase):
    def setUp(self):
        self._real = art._urllib_transport
        art._urllib_transport = _no_web
        self.addCleanup(setattr, art, "_urllib_transport", self._real)
        self.web = FakeWeb()

    def test_only_ygoprodeck_over_https(self):
        f = self.web.fetcher()
        for url in ("http://db.ygoprodeck.com/api/v7/cardsets.php", "https://evil.example/x.jpg",
                    "https://db.ygoprodeck.com.evil.example/", "https://user@db.ygoprodeck.com/",
                    "https://db.ygoprodeck.com:8443/", "ftp://images.ygoprodeck.com/x.jpg", "file:///C:/x", ""):
            with self.assertRaises(art.FetchError, msg=url):
                f.get(url)
        self.assertEqual(self.web.calls, [])
        self.assertTrue(art.allowed("https://IMAGES.ygoprodeck.com/images/sets/BETB.jpg"))

    def test_redirects_are_not_followed(self):
        with self.assertRaises(art.FetchError):
            art._NoRedirects().redirect_request(None, None, 302, "Found", {}, "https://evil.example/")

    def test_spacing_between_requests(self):
        f = self.web.fetcher()
        for i in range(6):
            f.get(art.CARD_IMG_URL.format(id=i + 1))
        gaps = [b - a for a, b in zip(self.web.times, self.web.times[1:])]
        self.assertTrue(all(g >= 0.1 - 1e-9 for g in gaps), gaps)
        self.assertGreaterEqual(art.MIN_INTERVAL, 0.1)
        self.assertEqual(f.requests, 6)

    def test_spacing_in_a_whole_refresh(self):
        with tempfile.TemporaryDirectory(prefix="ygomath_art_") as d:
            a = art.Art(d, fetcher=self.web.fetcher(), now=lambda: T0)
            a.refresh_now("BETB", "Beyond the Brave")
        gaps = [b - a for a, b in zip(self.web.times, self.web.times[1:])]
        self.assertEqual(len(self.web.times), 10)
        self.assertTrue(all(g >= 0.1 - 1e-9 for g in gaps), gaps)

    def test_retries_then_not_found(self):
        f = self.web.fetcher()
        statuses = [503, 200]
        real = self.web.transport

        def flaky(url, headers, timeout):
            s = statuses.pop(0)
            return (s, {}, b"") if s != 200 else real(url, headers, timeout)
        f.transport = flaky
        self.assertEqual(f.get(art.CARD_IMG_URL.format(id=5)), jpeg("5.jpg"))
        f.transport = self.web.transport
        n = len(self.web.calls)
        self.web.missing.add(art.CARD_IMG_URL.format(id=6))
        with self.assertRaises(art.NotFound):
            f.get(art.CARD_IMG_URL.format(id=6))
        self.assertEqual(len(self.web.calls), n + 1)     # 404 is not retried


if __name__ == "__main__":
    unittest.main()
