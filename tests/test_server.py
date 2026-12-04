"""Tests for ygomath/server.py over real HTTP, on ports 5482-5487 with temp data folders (never data/, never
5480/5481, never the internet, never the real News Bot database).

    python -m unittest tests.test_server -v

StandInTests run the server with tests/fixtures/fake_calc.py (exact, made-up numbers, so what the server passes and
stores can be checked to the cent). RealCalcTests run the same server with the real ygomath/calc.py and check the
shapes CONTRACT.md promises; they are skipped while that module does not import.
"""
import csv
import http.client
import io
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests" / "fixtures"))

import fake_calc  # noqa: E402
from ygomath import db, prices, server  # noqa: E402

try:
    from ygomath import calc as real_calc
except Exception:                      # noqa: BLE001  (not written yet, or broken: the stand-in tests still run)
    real_calc = None

PC, PHONE = 5482, 5483
REAL_PC = 5484
LAUNCH_PORT = 5486
FIX = ROOT / "tests" / "fixtures" / "tcgcsv"
BATCH = {"name": "Beyond the Brave, 2 boxes", "set_code": "BETB", "kind": "box", "quantity": 2, "packs_per_unit": 24,
         "price_paid_cents": 10042, "tax_paid_cents": 828, "shipping_in_cents": 0}
# total 10870 cents / 48 packs = 226.46 -> 226 cents a pack


def _no_web(*a, **k):
    raise AssertionError("a test tried to use the real internet")


class FakeWeb:
    def __init__(self):
        self.calls, self.fail = [], None
        self.bodies = {prices.LAST_UPDATED_URL: (FIX / "last-updated.txt").read_bytes(),
                       prices.GROUPS_URL: (FIX / "groups.json").read_bytes(),
                       prices.PRODUCTS_URL.format(group=24815): (FIX / "products_24815.json").read_bytes(),
                       prices.PRICES_URL.format(group=24815): (FIX / "prices_24815.json").read_bytes()}

    def transport(self, url, headers, timeout):
        self.calls.append(url)
        if self.fail:
            raise self.fail
        return (200, {}, self.bodies[url]) if url in self.bodies else (404, {}, b"")


def call(port, method, path, body=None, headers=None, host=None, raw=None):
    """-> (status, headers dict, parsed JSON or bytes)."""
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=60)
    try:
        h = {"Host": host or "127.0.0.1:%d" % port}
        data = raw
        if body is not None:
            data = json.dumps(body).encode("utf-8")
            h["Content-Type"] = "application/json"
        h.update(headers or {})
        c.request(method, path, data, h)
        r = c.getresponse()
        payload = r.read()
        rh = {k.lower(): v for k, v in r.getheaders()}
        if rh.get("content-type", "").startswith("application/json"):
            payload = json.loads(payload)
        return r.status, rh, payload
    finally:
        c.close()


class ServerCase(unittest.TestCase):
    CALC = fake_calc
    PORT, PHONE_PORT = PC, PHONE

    @classmethod
    def setUpClass(cls):
        cls._real_transport = prices._urllib_transport
        prices._urllib_transport = _no_web
        cls.tmp = tempfile.TemporaryDirectory(prefix="ygomath_server_")
        cls.data = Path(cls.tmp.name)
        cls.web = FakeWeb()
        cls.logs = []
        cls.httpd = server.start(cls.data, cls.PORT, cls.PHONE_PORT, phone_host="127.0.0.1" if cls.PHONE_PORT else None,
                                 log=cls.logs.append, calc=cls.CALC,
                                 fetcher=prices.Fetcher(transport=cls.web.transport, sleep=lambda s: None),
                                 newsbot_db="auto")
        cls.app = cls.httpd.app
        import threading
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()
        if cls.PHONE_PORT:
            for _ in range(100):
                if cls.app.phone.status()["up"]:
                    break
                time.sleep(0.05)
            else:
                raise RuntimeError("the phone listener did not come up: %s" % cls.app.phone.status()["note"])

    @classmethod
    def tearDownClass(cls):
        cls.httpd.stop_phone.set()
        cls.httpd.shutdown()
        cls.httpd.server_close()
        prices._urllib_transport = cls._real_transport
        time.sleep(0.2)
        cls.tmp.cleanup()

    def pc(self, method, path, body=None, **kw):
        return call(self.PORT, method, path, body, **kw)

    def ok(self, method, path, body=None, **kw):
        status, _h, out = self.pc(method, path, body, **kw)
        self.assertEqual(status, 200, out)
        return out

    def refused(self, method, path, body=None, status=400, **kw):
        got, _h, out = self.pc(method, path, body, **kw)
        self.assertEqual(got, status, out)
        self.assertIsInstance(out, dict)
        self.assertIsInstance(out.get("error"), str)
        self.assertTrue(out["error"].strip())
        for word in ("Traceback", "Error:", "NaN", "Infinity", "undefined", "None", "sqlite"):
            self.assertNotIn(word, out["error"])
        return out["error"]

    def new_batch(self, **changes):
        return self.ok("POST", "/api/batches", dict(BATCH, **changes))


class StandInTests(ServerCase):
    # -- start-up -----------------------------------------------------------------------------
    def test_a_second_copy_cannot_take_the_port_and_never_reaches_the_database(self):
        other = tempfile.TemporaryDirectory(prefix="ygomath_second_")
        self.addCleanup(other.cleanup)
        with self.assertRaises(OSError):
            server.start(other.name, self.PORT, 0, log=lambda m: None, calc=fake_calc)
        self.assertFalse((Path(other.name) / "ygomath.db").exists())          # port first, database after

    def test_a_test_server_never_reads_the_real_newsbot_database(self):
        self.assertIsNone(self.app.newsbot_db)
        self.assertEqual(self.app.data, self.data)

    def test_ping_and_server_name(self):
        status, h, out = self.pc("GET", "/api/ping")
        self.assertEqual((status, out["app"]), (200, "YGOMath"))
        self.assertTrue(h["server"].startswith("YGOMath"))
        self.assertNotIn("access-control-allow-origin", h)

    # -- the page -----------------------------------------------------------------------------
    def test_static_files(self):
        status, h, body = self.pc("GET", "/")
        self.assertEqual(status, 200)
        self.assertTrue(h["content-type"].startswith("text/html"))
        self.assertIn("frame-ancestors 'none'", h["content-security-policy"])
        self.assertEqual(h["x-content-type-options"], "nosniff")
        self.assertEqual(h["referrer-policy"], "same-origin")
        self.assertIn(b"YGOMath", body)
        if (ROOT / "web" / "app.js").exists():
            status, h, _b = self.pc("GET", "/app.js")
            self.assertEqual((status, h["content-type"]), (200, "text/javascript; charset=utf-8"))

    def test_only_files_from_the_web_folder(self):
        for path in ("/../ygomath/server.py", "/..%2Fygomath%2Fserver.py", "/%2e%2e/CONTRACT.md", "/data/phone.json",
                     "/..\\data\\phone.json", "/phone.json", "/app.js/", "/.gitignore", "/nothing.html", "//etc/passwd",
                     "/index.html%00.js"):
            status, _h, body = self.pc("GET", path)
            self.assertEqual(status, 404, path)
            self.assertNotIn(b"pin", body.lower() if isinstance(body, bytes) else b"")

    def test_host_header_must_be_ours(self):
        for host in ("evil.example", "evil.example:%d" % self.PORT, "127.0.0.1", "127.0.0.1:1", "127.0.0.1.evil.example:%d" % self.PORT):
            status, _h, _b = self.pc("GET", "/api/state", host=host)
            self.assertEqual(status, 403, host)
        self.assertEqual(self.pc("GET", "/api/ping", host="localhost:%d" % self.PORT)[0], 200)

    def test_changes_only_from_our_own_page(self):
        before = len(self.ok("GET", "/api/state")["batches"])
        for headers in ({"Origin": "https://evil.example"}, {"Origin": "null"}, {"Origin": "http://127.0.0.1:9999"},
                        {"Sec-Fetch-Site": "cross-site"}, {"Sec-Fetch-Site": "same-site"}):
            self.refused("POST", "/api/batches", BATCH, status=403, headers=headers)
        # a plain cross-site form can only send these content types: refused before anything is read as JSON
        for ctype in ("text/plain", "application/x-www-form-urlencoded", "multipart/form-data"):
            self.refused("POST", "/api/batches", raw=json.dumps(BATCH).encode(), headers={"Content-Type": ctype})
        self.assertEqual(len(self.ok("GET", "/api/state")["batches"]), before)
        good = {"Origin": "http://127.0.0.1:%d" % self.PORT, "Sec-Fetch-Site": "same-origin"}
        b = self.ok("POST", "/api/batches", BATCH, headers=good)
        self.ok("DELETE", "/api/batches/%d" % b["id"], headers=good)

    def test_bad_bodies(self):
        for raw, words in ((b"{not json", "not valid JSON"), (b"[1, 2]", "JSON object"), (b'{"a": NaN}', "not allowed"),
                           (b'{"a": Infinity}', "not allowed"), (b"\xff\xfe", "not valid JSON")):
            err = self.refused("POST", "/api/plan", raw=raw, headers={"Content-Type": "application/json"})
            self.assertIn(words, err)
        self.refused("POST", "/api/plan", raw=b"{}", headers={"Content-Type": "application/json", "Content-Length": "-1"})
        self.refused("POST", "/api/plan", raw=b"{}", headers={"Content-Type": "application/json",
                                                              "Content-Length": str(server.JSON_MAX + 1)})

    def test_unknown_paths_and_methods(self):
        self.refused("GET", "/api/nothing", status=404)
        self.refused("POST", "/api/state", {}, status=405)
        self.refused("DELETE", "/api/sessions/1", status=405)
        self.refused("POST", "/index.html", {}, status=404)
        self.refused("POST", "/api/login", {"pin": "000000"}, status=404)       # the PIN login is the phone's only

    # -- state and batches --------------------------------------------------------------------
    def test_state(self):
        s = self.ok("GET", "/api/state")
        for key in ("settings", "fees", "fees_age_days", "fees_warning", "formats", "batches", "sets", "version"):
            self.assertIn(key, s)
        self.assertEqual(s["fees"]["commission_bps"], 800)
        self.assertEqual([f["id"] for f in s["formats"]], ["single_packs", "pack_battle"])
        self.assertEqual(len(s["sets"]), 21)
        betb = next(x for x in s["sets"] if x["code"] == "BETB")
        self.assertEqual((betb["name"], betb["product"], betb["packs_per_box"], betb["has_rates"]),
                         ("Beyond the Brave", "booster box", 24, True))
        self.assertFalse(next(x for x in s["sets"] if x["code"] == "L26P")["has_rates"])
        self.assertEqual(s["client"], "pc")
        phone = s["settings"]["phone"]
        self.assertRegex(phone["pin"], r"^\d{6}$")                               # the PC page shows the PIN
        self.assertEqual(phone["url"], "http://127.0.0.1:%d/" % PHONE)

    def test_batch_add_change_archive(self):
        b = self.new_batch()
        self.assertEqual((b["total_cost_cents"], b["packs"], b["cost_per_pack_cents"], b["packs_left"], b["packs_used"]),
                         (10870, 48, 226, 48, 0))
        self.assertRegex(b["created"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ$")
        # the page may send the whole batch back, read-only fields included
        changed = self.ok("PUT", "/api/batches/%d" % b["id"], dict(b, price_paid_cents=9000, name="  Renamed   box "))
        self.assertEqual((changed["name"], changed["total_cost_cents"], changed["tax_paid_cents"]), ("Renamed box", 9828, 828))
        one = self.ok("PUT", "/api/batches/%d" % b["id"], {"shipping_in_cents": 600})        # or just one field
        self.assertEqual((one["total_cost_cents"], one["price_paid_cents"]), (10428, 9000))
        left = self.ok("PUT", "/api/batches/%d" % b["id"], {"packs_left": 40})               # opened 8 off stream
        self.assertEqual(left["packs_left"], 40)
        self.assertIn(b["id"], [x["id"] for x in self.ok("GET", "/api/state")["batches"]])
        self.assertEqual(self.ok("DELETE", "/api/batches/%d" % b["id"]), {"ok": True})
        self.assertNotIn(b["id"], [x["id"] for x in self.ok("GET", "/api/state")["batches"]])
        self.refused("DELETE", "/api/batches/99999", status=404)
        self.refused("PUT", "/api/batches/99999", {"quantity": 1}, status=404)

    def test_batch_defaults(self):
        b = self.ok("POST", "/api/batches", {"set_code": "betb", "quantity": 1, "packs_per_unit": 24, "price_paid_cents": 5021})
        self.assertEqual((b["name"], b["set_code"], b["kind"], b["tax_paid_cents"], b["shipping_in_cents"]),
                         ("Beyond the Brave box", "BETB", "box", 0, 0))
        free = self.ok("POST", "/api/batches", {"name": "Prize support", "kind": "pack", "quantity": 10, "packs_per_unit": 1,
                                                "price_paid_cents": 0})
        self.assertEqual((free["set_code"], free["cost_per_pack_cents"]), ("", 0))

    def test_bad_batches_get_plain_messages(self):
        cases = [
            ({"price_paid_cents": -1}, "Price paid can't be negative"),
            ({"price_paid_cents": "100.42"}, "Price paid must be a whole number"),
            ({"price_paid_cents": 100.5}, "Price paid must be a whole number"),
            ({"price_paid_cents": None}, "Price paid must be a whole number"),
            ({"price_paid_cents": True}, "Price paid must be a whole number"),
            ({"price_paid_cents": 10 ** 12}, "Price paid is too big"),
            ({"quantity": 0}, "Quantity can't be less than 1"),
            ({"quantity": 1.5}, "Quantity must be a whole number"),
            ({"packs_per_unit": 0}, "Packs per box can't be less than 1"),
            ({"tax_paid_cents": -5}, "Sales tax paid can't be negative"),
            ({"shipping_in_cents": -5}, "Shipping cost can't be negative"),
            ({"kind": "crate"}, "Pick what you bought"),
            ({"set_code": "not a code!"}, "set code"),
            ({"name": "x" * 81}, "80 letters"),
            ({"__proto__": {"x": 1}}, "Unknown field"),
            ({"profit": 1}, "Unknown field"),
        ]
        before = len(self.ok("GET", "/api/state")["batches"])
        for change, words in cases:
            self.assertIn(words, self.refused("POST", "/api/batches", dict(BATCH, **change)), change)
        self.assertIn("how many you bought", self.refused("POST", "/api/batches", {"name": "x", "price_paid_cents": 1}))
        self.assertIn("price you paid", self.refused("POST", "/api/batches", {"quantity": 1, "packs_per_unit": 24}))
        self.assertEqual(len(self.ok("GET", "/api/state")["batches"]), before)
        b = self.new_batch()
        self.assertIn("Packs left", self.refused("PUT", "/api/batches/%d" % b["id"], {"packs_left": 49}))
        self.assertIn("Quantity", self.refused("PUT", "/api/batches/%d" % b["id"], {"quantity": 0}))
        self.assertEqual(self.ok("PUT", "/api/batches/%d" % b["id"], {})["quantity"], 2)

    # -- plan and compare ---------------------------------------------------------------------
    def test_plan_hands_the_batch_fees_and_pull_rates_to_the_maths(self):
        b = self.new_batch()
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {"price_typical_cents": 500}})
        self.assertEqual(r["expected"]["net_profit_cents"], 48 * (500 - 226))
        self.assertEqual(r["saw"], {"commission_bps": 800, "pull_code": "BETB", "pull_rarities": 6, "market_pack_cents": None,
                                    "market_box_cents": None, "packs_left": 48})
        none = self.new_batch(set_code="")
        r = self.ok("POST", "/api/plan", {"batch_id": none["id"], "format": "single_packs", "params": {"price_typical_cents": 500}})
        self.assertIsNone(r["saw"]["pull_code"])                # no set: the maths gets no pull rates and asks for one

    def test_plan_errors(self):
        b = self.new_batch()
        st, _h, out = self.pc("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {}})
        self.assertEqual((st, out["field"]), (400, "price_typical_cents"))                  # which box it belongs to
        self.assertIn("Typical price is missing", out["error"])
        self.assertIn("at least $0.01", self.refused("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs",
                                                                        "params": {"price_typical_cents": 0}}))
        self.assertIn("isn't known", self.refused("POST", "/api/plan", {"batch_id": b["id"], "format": "made_up"}))
        self.assertIn("Pick a batch", self.refused("POST", "/api/plan", {"format": "single_packs"}))
        self.assertIn("Pick a batch", self.refused("POST", "/api/plan", {"batch_id": "1", "format": "single_packs"}))
        self.assertIn("no longer exists", self.refused("POST", "/api/plan", {"batch_id": 99999, "format": "single_packs"}))
        self.assertIn("Pick a format", self.refused("POST", "/api/plan", {"batch_id": b["id"]}))
        self.assertIn("as an object", self.refused("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs",
                                                                       "params": [1]}))

    def test_a_bug_in_the_maths_is_a_plain_json_500_never_a_traceback(self):
        b = self.new_batch()
        err = self.refused("POST", "/api/plan", {"batch_id": b["id"], "format": "boom"}, status=500)
        self.assertIn("Something went wrong", err)
        self.assertTrue(any("a bug inside the maths module" in line for line in self.logs))    # the detail is in the log
        err = self.refused("POST", "/api/plan", {"batch_id": b["id"], "format": "nan"}, status=500)
        self.assertIn("can't show", err)
        self.assertEqual(self.pc("GET", "/api/ping")[0], 200)                                # and the server lives on

    def test_not_allowed_format_comes_back_greyed_not_as_an_error(self):
        b = self.new_batch()
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "pack_battle"})
        self.assertFalse(r["allowed"])
        self.assertIn("isn't allowed on Whatnot", self.refused("POST", "/api/sessions", {"batch_id": b["id"], "format": "pack_battle"}))

    def test_compare(self):
        b = self.new_batch()
        r = self.ok("POST", "/api/compare", {"batch_id": b["id"], "params_by_format": {
            "single_packs": {"price_typical_cents": 400}, "pack_battle": None}})
        self.assertEqual([x["format"] for x in r["results"]], ["single_packs", "pack_battle"])
        self.assertEqual((r["best_expected"], r["saw_runs"], r["saw_seed"]), ("single_packs", 10000, 20261202))
        self.assertIn("as an object", self.refused("POST", "/api/compare", {"batch_id": b["id"], "params_by_format": {"single_packs": 5}}))

    # -- sessions, live events, history -------------------------------------------------------
    def start_session(self, **batch_changes):
        b = self.new_batch(**batch_changes)
        s = self.ok("POST", "/api/sessions", {"batch_id": b["id"], "format": "single_packs",
                                              "params": {"packs": 24, "price_typical_cents": 500}})
        return b, s

    def event(self, sid, ev):
        return self.ok("POST", "/api/sessions/%d/events" % sid, {"event": ev})

    def test_live_session_from_start_to_csv(self):
        b, s = self.start_session()
        sid = s["id"]
        self.assertEqual((s["batch_id"], s["batch_name"], s["set_code"], s["format"], s["ended"], s["events"]),
                         (b["id"], BATCH["name"], "BETB", "single_packs", None, []))
        self.assertEqual((s["predicted_profit_cents"], s["real_profit_cents"], s["cost_per_pack_cents"]),
                         (24 * 274, 0, 226))
        self.assertEqual(s["fees"]["commission_bps"], 800)                    # the snapshot
        self.assertEqual(s["predicted"]["p_loss"], 0.25)

        s = self.event(sid, {"type": "sale", "price_cents": 500, "new_buyer": True})
        self.assertEqual(s["events"][0]["event"], {"type": "sale", "price_cents": 500, "new_buyer": True, "packs": 1})
        self.assertEqual(s["events"][0]["seq"], 1)
        s = self.event(sid, {"type": "sale", "price_cents": 400})             # defaults filled in
        self.assertEqual(s["events"][1]["event"], {"type": "sale", "price_cents": 400, "new_buyer": False, "packs": 1})
        s = self.event(sid, {"type": "hit", "rarity": "  Secret   Rare "})
        self.assertEqual(s["events"][2]["event"]["rarity"], "Secret Rare")
        s = self.event(sid, {"type": "giveaway", "prize_cents": 226})         # ships alone unless said otherwise
        self.assertTrue(s["events"][3]["event"]["shipped_alone"])
        s = self.ok("POST", "/api/sessions/%d/events" % sid, {"type": "promo", "cents": 1000, "note": "boost"})   # bare event
        # money 900; fees 8% of 500 + 8% of 400 = 40 + 32 = 72; packs 3 (2 sold + 1 given) x 226 = 678;
        # giveaway 226 + 447 label = 673; promo 1000 -> costs 2351; net 900 - 72 - 2351 = -1523
        self.assertEqual(s["summary"], {"money_in_cents": 900, "fees_cents": 72, "costs_cents": 2351, "net_profit_cents": -1523,
                                        "packs_used": 3, "hits": 1, "orders": 2, "shipments": 1,
                                        "predicted_profit_so_far_cents": 3 * 274, "difference_cents": -1523 - 822,
                                        "avg_sale_cents": 450})
        self.assertEqual(s["real_profit_cents"], -1523)
        self.assertEqual([e["seq"] for e in s["events"]], [1, 2, 3, 4, 5])

        # the batch now has 3 packs fewer
        mine = next(x for x in self.ok("GET", "/api/state")["batches"] if x["id"] == b["id"])
        self.assertEqual((mine["packs_used"], mine["packs_left"]), (3, 45))

        # undo the promo (and an undo of the same thing twice is a clear 404, not a crash)
        s = self.ok("DELETE", "/api/sessions/%d/events/5" % sid)
        self.assertEqual((s["summary"]["net_profit_cents"], [e["seq"] for e in s["events"]]), (-523, [1, 2, 3, 4]))
        self.refused("DELETE", "/api/sessions/%d/events/5" % sid, status=404)
        s = self.event(sid, {"type": "refund", "price_cents": 400})
        self.assertEqual(s["events"][-1]["seq"], 6)                           # 5 is not reused
        rev = s["rev"]

        got = self.ok("GET", "/api/sessions/%d" % sid)
        self.assertEqual((got["summary"], got["rev"]), (s["summary"], rev))   # polling changes nothing

        # the fees change AFTER the session started: its numbers must not move
        self.ok("PUT", "/api/settings", {"fees": {"commission_bps": 0}})
        try:
            s2 = self.event(sid, {"type": "sale", "price_cents": 1000})
            self.assertEqual(s2["fees"]["commission_bps"], 800)
            self.assertEqual(s2["summary"]["fees_cents"], 72 + 80)            # still 8%
        finally:
            self.ok("PUT", "/api/settings", {"fees": {"commission_bps": 800}})

        ended = self.ok("POST", "/api/sessions/%d/end" % sid)
        self.assertRegex(ended["ended"], r"Z$")
        self.assertIn("has ended", self.refused("POST", "/api/sessions/%d/events" % sid, {"event": {"type": "hit", "rarity": "x"}}))
        self.assertIn("has ended", self.refused("DELETE", "/api/sessions/%d/events/1" % sid))
        self.assertIsNone(self.ok("POST", "/api/sessions/%d/end" % sid, {"reopen": True})["ended"])     # mis-tap on End
        self.event(sid, {"type": "kept", "packs": 2})
        self.ok("POST", "/api/sessions/%d/end" % sid, {})

        history = self.ok("GET", "/api/sessions")["sessions"]
        row = next(x for x in history if x["id"] == sid)
        self.assertEqual((row["predicted_profit_cents"], row["real_profit_cents"], row["batch_name"]),
                         (24 * 274, row["summary"]["net_profit_cents"], BATCH["name"]))
        self.assertEqual(len(row["events"]), 7)

        status, h, body = self.pc("GET", "/api/sessions/%d/csv" % sid)
        self.assertEqual(status, 200)
        self.assertTrue(h["content-type"].startswith("text/csv"))
        self.assertIn('filename="ygomath-session-%d-' % sid, h["content-disposition"])
        rows = list(csv.reader(io.StringIO(body.decode("utf-8-sig"))))
        self.assertEqual(rows[0], ["YGOMath rip session", str(sid)])
        flat = {r[0]: r[1] for r in rows if len(r) == 2}
        self.assertEqual((flat["Batch"], flat["Cost per pack"], flat["Expected profit"], flat["Chance of a loss"]),
                         (BATCH["name"], "2.26", "65.76", "25.0%"))
        self.assertEqual(flat["Commission (%)"], "8.00")                      # the session's own fee, as a percent
        self.assertEqual(flat["Net profit"], "%.2f" % (row["summary"]["net_profit_cents"] / 100))
        head = rows.index(["#", "Time (UTC)", "What", "Price", "New buyer", "Packs", "Rarity", "Ships alone", "Note"])
        events = rows[head + 1:]
        self.assertEqual(len(events), 7)
        self.assertEqual(events[0][2:6], ["sale", "5.00", "yes", "1"])
        self.assertEqual(events[2][2:7], ["hit", "", "", "", "Secret Rare"])
        self.assertEqual(events[3][2:8], ["giveaway", "2.26", "", "", "", "yes"])

    def test_bad_events_are_refused_and_nothing_is_stored(self):
        _b, s = self.start_session()
        sid = s["id"]
        cases = [
            ({"type": "sale"}, "The price is missing"),
            ({"type": "sale", "price_cents": 0}, "at least $0.01"),
            ({"type": "sale", "price_cents": -500}, "at least $0.01"),
            ({"type": "sale", "price_cents": 4.5}, "whole number"),
            ({"type": "sale", "price_cents": "500"}, "whole number"),
            ({"type": "sale", "price_cents": 500, "new_buyer": "yes"}, "yes or no"),
            ({"type": "sale", "price_cents": 500, "packs": 0}, "Packs can't be less than 1"),
            ({"type": "sale", "price_cents": 10 ** 12}, "too big"),
            ({"type": "sale", "price_cents": 500, "tip": {"x": 1}}, "short plain value"),    # extra fields: plain only
            ({"type": "sale", "price_cents": 500, "Tip Jar": 1}, "Unknown event field"),
            ({"type": "sale", "price_cents": 500, **{"x%d" % i: 1 for i in range(11)}}, "at most 10 extra"),
            ({"type": "refund", "price_cents": 400, "new_buyer": "yes"}, "yes or no"),
            ({"type": "sale", "price_cents": 500, "note": "x" * 201}, "200 letters"),
            ({"type": "hit"}, "The rarity is missing"),
            ({"type": "hit", "rarity": "   "}, "short text"),
            ({"type": "giveaway"}, "The prize cost is missing"),
            ({"type": "giveaway", "prize_cents": -1}, "can't be negative"),
            ({"type": "refund", "price_cents": 0}, "at least $0.01"),
            ({"type": "run", "price_cents": 3000}, "Packs opened is missing"),
            ({"type": "kept", "packs": 0}, "less than 1"),
            ({"type": "promo", "cents": -1}, "can't be negative"),
            ({"type": "pack_battle"}, "Unknown kind of event"),
            ({"type": ["sale"]}, "Unknown kind of event"),
            ({}, "Unknown kind of event"),
            ({"type": "sale", "price_cents": 66600}, "can't be used"),          # refused by the maths module itself
        ]
        for ev, words in cases:
            self.assertIn(words, self.refused("POST", "/api/sessions/%d/events" % sid, {"event": ev}), ev)
        got = self.ok("GET", "/api/sessions/%d" % sid)
        self.assertEqual((got["events"], got["rev"], got["summary"]["money_in_cents"]), ([], 1, 0))
        self.refused("GET", "/api/sessions/99999", status=404)
        self.refused("POST", "/api/sessions/99999/events", {"event": {"type": "hit", "rarity": "x"}}, status=404)
        self.refused("POST", "/api/sessions/99999/end", status=404)
        self.refused("GET", "/api/sessions/99999/csv", status=404)
        self.assertIn("true or false", self.refused("POST", "/api/sessions/%d/end" % sid, {"reopen": "yes"}))

    def test_events_are_stored_as_given(self):
        _b, s = self.start_session(set_code="ZZEVT")          # its own set: its sales don't tune BETB's prices
        sid = s["id"]
        s = self.event(sid, {"type": "refund", "price_cents": 400, "new_buyer": True})
        self.assertEqual(s["events"][-1]["event"], {"type": "refund", "price_cents": 400, "new_buyer": True})
        s = self.event(sid, {"type": "refund", "price_cents": 400})
        self.assertEqual(s["events"][-1]["event"], {"type": "refund", "price_cents": 400, "new_buyer": False})
        s = self.event(sid, {"type": "sale", "price_cents": 500, "tip": 100, "via": "phone", "spot": None})
        self.assertEqual(s["events"][-1]["event"], {"type": "sale", "price_cents": 500, "new_buyer": False, "packs": 1,
                                                    "tip": 100, "via": "phone", "spot": None})
        got = self.ok("GET", "/api/sessions/%d" % sid)                        # what was stored, read back
        self.assertEqual([e["event"].get("new_buyer") for e in got["events"]], [True, False, False])
        self.assertEqual(got["events"][-1]["event"]["tip"], 100)

    def test_csv_cells_cannot_become_formulas(self):
        b, s = self.start_session(name="=HYPERLINK(\"http://evil.example\")")
        self.event(s["id"], {"type": "hit", "rarity": "@SUM(A1)"})
        self.event(s["id"], {"type": "sale", "price_cents": 100, "note": "+1 buyer"})
        _st, _h, body = self.pc("GET", "/api/sessions/%d/csv" % s["id"])
        text = body.decode("utf-8-sig")
        for line in text.splitlines():
            for cell in next(csv.reader([line]), []):
                self.assertFalse(cell[:1] in ("=", "+", "@"), cell)
        self.assertIn("'=HYPERLINK", text)

    def test_two_devices_tapping_at_once(self):
        import threading
        _b, s = self.start_session()
        sid, errors = s["id"], []

        def tap():
            try:
                for _ in range(10):
                    st, _h, out = self.pc("POST", "/api/sessions/%d/events" % sid, {"event": {"type": "sale", "price_cents": 100}})
                    if st != 200:
                        errors.append(out)
            except Exception as e:              # noqa: BLE001
                errors.append(repr(e))
        threads = [threading.Thread(target=tap) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(errors, [])
        got = self.ok("GET", "/api/sessions/%d" % sid)
        self.assertEqual([e["seq"] for e in got["events"]], list(range(1, 41)))
        self.assertEqual((got["summary"]["money_in_cents"], got["summary"]["orders"], got["summary"]["packs_used"]), (4000, 40, 40))

    # -- settings and fees --------------------------------------------------------------------
    def test_fees_change_check_and_warning(self):
        s = self.ok("GET", "/api/settings")
        self.assertEqual((s["fees"]["processing_bps"], s["fee_check_days"], s["checked_on"]), (290, 30, "2026-12-02"))
        age = (date.today() - date(2026, 12, 2)).days
        self.assertEqual((s["fees_age_days"], s["fees_warning"]), (age, age > 30))
        try:
            old = (date.today() - timedelta(days=41)).isoformat()
            s = self.ok("PUT", "/api/settings", {"fees": {"checked_on": old, "commission_bps": 775, "fixed_fee_mode": "per_buyer"},
                                                 "fee_check_days": 30})
            self.assertTrue(s["ok"])
            self.assertEqual((s["fees"]["commission_bps"], s["fees"]["fixed_fee_mode"], s["fees_age_days"], s["fees_warning"]),
                             (775, "per_buyer", 41, True))
            state = self.ok("GET", "/api/state")
            self.assertEqual((state["fees"]["commission_bps"], state["fees_warning"], state["fees_age_days"]), (775, True, 41))
            self.assertEqual(state["fees"]["processing_bps"], 290)              # untouched fees stay
            s = self.ok("PUT", "/api/settings", {"fee_check_days": 60})
            self.assertEqual((s["fees_warning"], s["fees"]["fee_check_days"]), (False, 60))
            s = self.ok("POST", "/api/settings/fees-checked")
            self.assertEqual((s["checked_on"], s["fees_age_days"], s["fees_warning"]), (date.today().isoformat(), 0, False))
        finally:
            self.ok("PUT", "/api/settings", {"fees": {"checked_on": "2026-12-02", "commission_bps": 800,
                                                      "fixed_fee_mode": "per_order"}, "fee_check_days": 30})

    def test_bad_fees(self):
        cases = [
            ({"fees": {"commission_bps": 10001}}, "between 0% and 100%"),
            ({"fees": {"commission_bps": -1}}, "between 0% and 100%"),
            ({"fees": {"commission_bps": "8"}}, "between 0% and 100%"),
            ({"fees": {"commission_bps": 8.5}}, "whole number"),
            ({"fees": {"commission_bps": 6000}}, "can't be above 50%"),           # the maths module's own rule
            ({"fees": {"processing_fixed_cents": -30}}, "can't be negative"),
            ({"fees": {"fixed_fee_mode": "per_show"}}, "must be one of"),
            ({"fees": {"checked_on": "last week"}}, "date like"),
            ({"fees": {"made_up_fee_bps": 5}}, "Unknown fee"),
            ({"fees": [800]}, "as an object"),
            ({"fee_check_days": 0}, "less than 1"),
            ({"pin": "123456"}, "Unknown setting"),
            ({}, "Nothing to change"),
        ]
        for body, words in cases:
            self.assertIn(words, self.refused("PUT", "/api/settings", body), body)
        self.assertEqual(self.ok("GET", "/api/settings")["fees"]["commission_bps"], 800)

    # -- prices -------------------------------------------------------------------------------
    def test_prices_update_offline_and_typed(self):
        empty = self.ok("GET", "/api/prices?set_code=BETB")
        self.assertEqual(empty["prices"], [])
        self.assertIn("No prices are saved", empty["message"])
        self.web.fail = OSError("offline")
        try:
            st, _h, out = self.pc("POST", "/api/prices/update", {"set_code": "BETB"})
            self.assertEqual((st, out["offline"], out["updated"], out["prices"]), (400, True, False, []))
            self.assertIn("Couldn't get new prices", out["error"])
        finally:
            self.web.fail = None
        self.web.calls.clear()
        up = self.ok("POST", "/api/prices/update", {"set_code": "betb"})
        self.assertEqual((up["updated"], up["requests"]), (True, 3))           # the group id comes from pull_rates.json
        self.assertEqual(self.web.calls[0], prices.LAST_UPDATED_URL)
        self.assertEqual((up["best"]["box"]["market_cents"], up["best"]["pack"]["market_cents"]), (5021, 220))
        row = next(r for r in up["prices"] if r["kind"] == "box")
        self.assertEqual({k: row[k] for k in ("set_code", "kind", "name", "market_cents", "low_cents", "source")},
                         {"set_code": "BETB", "kind": "box", "name": "Beyond the Brave Booster Box [1st Edition]",
                          "market_cents": 5021, "low_cents": 4197, "source": "TCGCSV"})
        self.assertRegex(row["taken_at"], r"^\d{4}-\d\d-\d\dT")
        self.assertEqual(up["singles"][0]["number"], "BETB-EN001")
        again = self.ok("POST", "/api/prices/update", {"set_code": "BETB"})
        self.assertEqual((again["updated"], again["requests"]), (False, 0))    # once a day
        self.assertIn("already checked", again["message"])

        b = self.new_batch()                                                   # a batch now carries the market prices
        self.assertEqual((b["market_box_cents"], b["market_pack_cents"]), (5021, 220))
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {"price_typical_cents": 500}})
        self.assertEqual(r["saw"]["market_pack_cents"], 220)

        typed = self.ok("PUT", "/api/prices/manual", {"set_code": "BETB", "kind": "box", "market_cents": 4600})
        self.assertEqual((typed["best"]["box"]["market_cents"], typed["best"]["box"]["source"]), (4600, "typed by you"))
        back = self.ok("PUT", "/api/prices/manual", {"set_code": "BETB", "kind": "box", "market_cents": None})
        self.assertEqual(back["best"]["box"]["market_cents"], 5021)
        everything = self.ok("GET", "/api/prices")
        self.assertIn("BETB", {r["set_code"] for r in everything["prices"]})

        for body, words in (({"set_code": "BETB", "kind": "box", "market_cents": 0}, "at least $0.01"),
                            ({"set_code": "BETB", "kind": "box", "market_cents": "46"}, "at least $0.01"),
                            ({"set_code": "BETB", "kind": "crate", "market_cents": 100}, "box, pack, case, tin or other"),
                            ({"set_code": "", "kind": "box", "market_cents": 100}, "Pick a set"),
                            ({"set_code": "BETB", "kind": "box", "market_cents": 100, "extra": 1}, "Unknown field")):
            self.assertIn(words, self.refused("PUT", "/api/prices/manual", body), body)
        self.assertIn("Pick a set", self.refused("POST", "/api/prices/update", {}))
        self.assertIn("Pick a set", self.refused("GET", "/api/prices?set_code=%27%20OR%201=1"))

    def test_tuning_needs_five_real_sales(self):
        b = self.new_batch(set_code="DOOD")
        s = self.ok("POST", "/api/sessions", {"batch_id": b["id"], "format": "single_packs", "params": {"price_typical_cents": 500}})
        for price in (300, 500, 400):
            self.event(s["id"], {"type": "sale", "price_cents": price})
        t = self.ok("GET", "/api/tuning?set_code=DOOD")
        self.assertEqual((t["n"], t["typical_cents"], t["sales"], t["set_code"]), (3, None, 3, "DOOD"))
        self.assertIn("Only 3 real sales", t["reason"])
        for price in (600, 450):
            self.event(s["id"], {"type": "sale", "price_cents": price})
        t = self.ok("GET", "/api/tuning?set_code=dood")
        self.assertEqual((t["low_cents"], t["typical_cents"], t["high_cents"], t["n"]), (300, 450, 600, 5))
        self.assertEqual(t["market"]["pack_cents"], None)
        self.assertGreaterEqual(self.ok("GET", "/api/tuning")["n"], 5)          # every set together

    # -- pull rates ---------------------------------------------------------------------------
    def test_pull_rates_read_override_reset(self):
        e = self.ok("GET", "/api/pullrates/BLZD")
        self.assertEqual((e["code"], e["packs_per_box"], len(e["rarities"]), e["overridden"]), ("BLZD", 24, 4, False))
        self.assertTrue(all("source" in r and "confirmed" in r for r in e["rarities"]))
        e = self.ok("PUT", "/api/pullrates/blzd", {"rarities": [{"rarity": "Secret Rare", "per_box": 2, "per_pack": None,
                                                                 "text": "my boxes", "source": "", "confirmed": False}]})
        self.assertEqual((e["ok"], e["overridden"], len(e["rarities"]), e["rarities"][0]["source"]), (True, True, 1, "Your own entry"))
        b = self.new_batch(set_code="BLZD")
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {"price_typical_cents": 500}})
        self.assertEqual(r["saw"]["pull_rarities"], 1)                          # the maths gets the user's rates
        self.assertIn("from 0 to 1", self.refused("PUT", "/api/pullrates/BLZD", {"rarities": [{"rarity": "X", "per_pack": 2}]}))
        e = self.ok("PUT", "/api/pullrates/BLZD", {"reset": True})
        self.assertEqual((e["overridden"], len(e["rarities"])), (False, 4))
        self.refused("GET", "/api/pullrates/ZZZZ", status=404)
        allsets = self.ok("GET", "/api/pullrates")
        self.assertEqual((len(allsets["sets"]), allsets["checked"]), (21, "2026-12-02"))


class CaseRateTests(ServerCase):
    """GET / PUT /api/case-rates/<set>: the hits per case the rip-and-sell-singles format uses."""
    CALC = real_calc
    PORT, PHONE_PORT = REAL_PC, 0

    def test_own_rows_are_saved_checked_and_reset(self):
        start = self.ok("GET", "/api/case-rates/GLVI")
        self.assertEqual((start["code"], start["own"], start["packs_per_case"]), ("GLVI", False, 288))
        rows = [{"rarities": ["Starlight Rare", "Collector's Rare"], "per": "case", "min": 6, "max": 7}]
        got = self.ok("PUT", "/api/case-rates/GLVI", {"rows": rows})
        self.assertTrue(got["own"])
        self.assertEqual(self.ok("GET", "/api/pullrates/GLVI")["overridden"], False)   # Konami's rates untouched
        self.refused("PUT", "/api/case-rates/GLVI", {"rows": [dict(rows[0], min=8)]})
        self.refused("PUT", "/api/case-rates/GLVI", {"rows": rows + [{"rarities": ["Starlight Rare"], "min": 1, "max": 1}]})
        self.refused("PUT", "/api/case-rates/GLVI", {"rows": [dict(rows[0], per="pack")]})
        self.refused("PUT", "/api/case-rates/GLVI", {"rows": rows, "extra": 1})
        self.assertTrue(self.ok("GET", "/api/case-rates/GLVI")["own"])                  # refusals changed nothing
        self.assertFalse(self.ok("PUT", "/api/case-rates/GLVI", {"reset": True})["own"])
        self.assertEqual(self.pc("GET", "/api/case-rates/NOPE1")[0], 404)

    def test_plan_without_card_prices_says_what_to_do(self):
        b = self.new_batch()
        err = self.refused("POST", "/api/plan", {"batch_id": b["id"], "format": "rip_singles", "params": {}})
        self.assertIn("Update prices", err)


class BrandIconTests(ServerCase):
    """Icons made from card art (tools/make_icons.py --art) live in <data>/brand and replace the committed ones."""

    def test_own_icon_wins_and_only_for_icon_names(self):
        status, _h, committed = self.pc("GET", "/icon-180.png")
        self.assertEqual(status, 200)
        brand = self.data / "brand"
        brand.mkdir(exist_ok=True)
        (brand / "icon-180.png").write_bytes(b"own icon")
        (brand / "app.js").write_bytes(b"not served from brand")
        try:
            status, _h, got = self.pc("GET", "/icon-180.png")
            self.assertEqual((status, got), (200, b"own icon"))
            status, _h, page_js = self.pc("GET", "/app.js")
            self.assertNotEqual(page_js, b"not served from brand")
            status, _h, other = self.pc("GET", "/icon-192.png")     # no own copy: the committed one
            self.assertEqual(status, 200)
            self.assertNotEqual(other, b"own icon")
        finally:
            for f in brand.iterdir():
                f.unlink()
            brand.rmdir()
        self.assertEqual(self.pc("GET", "/icon-180.png")[2], committed)


class PhoneTests(ServerCase):
    """The phone listener (here on 127.0.0.1:5483 instead of the Tailscale address)."""

    def phone(self, method, path, body=None, cookie=None, **kw):
        headers = dict(kw.pop("headers", {}) or {})
        if cookie:
            headers["Cookie"] = cookie
        return call(PHONE, method, path, body, headers=headers, **kw)

    def login(self):
        st, h, out = self.phone("POST", "/api/login", {"pin": self.app.phone.pin})
        self.assertEqual((st, out), (200, {"ok": True}))
        cookie = h["set-cookie"]
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        return cookie.split(";")[0]

    def setUp(self):
        self.app.phone.new_pin()          # fresh PIN, no lockout, nobody logged in

    def test_nothing_without_the_pin(self):
        for path in ("/api/state", "/api/sessions", "/api/settings", "/api/ping", "/api/prices", "/api/sessions/1/csv"):
            st, _h, out = self.phone("GET", path)
            self.assertEqual((st, out.get("login")), (401, True), path)
        st, _h, out = self.phone("POST", "/api/batches", BATCH)
        self.assertEqual(st, 401)
        self.assertEqual(self.phone("POST", "/api/quit", {})[0], 401)
        self.assertEqual(self.phone("GET", "/app.js")[0], 404)                  # the app itself is behind the PIN too
        st, h, body = self.phone("GET", "/")
        self.assertEqual(st, 200)                                               # the login page (or its stand-in)
        if (ROOT / "web" / "login.html").exists():
            self.assertEqual(body, (ROOT / "web" / "login.html").read_bytes())
            self.assertEqual(self.phone("GET", "/login")[2], body)
        self.assertEqual(self.phone("GET", "/api/state", cookie="%s=guess" % server.COOKIE)[0], 401)

    def test_login_then_the_same_api_without_the_pin_shown(self):
        cookie = self.login()
        s = self.phone("GET", "/api/state", cookie=cookie)[2]
        self.assertEqual(s["client"], "phone")
        self.assertNotIn("pin", s["settings"]["phone"])
        self.assertNotIn("data_folder", s["settings"])
        self.assertNotIn(self.app.phone.pin, json.dumps(s))
        self.assertNotIn(self.app.phone.pin, json.dumps(self.phone("GET", "/api/settings", cookie=cookie)[2]))
        st, _h, b = self.phone("POST", "/api/batches", BATCH, cookie=cookie)     # the phone can work, not only look
        self.assertEqual((st, b["packs"]), (200, 48))
        self.assertIn(b["id"], [x["id"] for x in self.ok("GET", "/api/state")["batches"]])   # the PC sees it at once
        self.assertEqual(self.phone("GET", "/login", cookie=cookie)[0], 303)
        if (ROOT / "web" / "app.js").exists():
            self.assertEqual(self.phone("GET", "/app.js", cookie=cookie)[0], 200)

    def test_pc_only_things_stay_pc_only(self):
        cookie = self.login()
        self.assertEqual(self.phone("POST", "/api/quit", {}, cookie=cookie)[0], 404)
        self.assertEqual(self.phone("POST", "/api/settings/new-pin", {}, cookie=cookie)[0], 404)
        self.assertEqual(self.pc("GET", "/api/ping")[0], 200)                    # still running

    def test_logout(self):
        cookie = self.login()
        st, h, _out = self.phone("POST", "/api/logout", {}, cookie=cookie)
        self.assertEqual(st, 200)
        self.assertIn("Max-Age=0", h["set-cookie"])
        self.assertEqual(self.phone("GET", "/api/state", cookie=cookie)[0], 401)

    def test_five_wrong_pins_lock_the_login_and_a_new_pin_unlocks(self):
        real = self.app.phone.pin
        wrong = "%06d" % ((int(real) + 1) % 10 ** 6)
        for _ in range(4):
            st, _h, out = self.phone("POST", "/api/login", {"pin": wrong})
            self.assertEqual((st, out["error"]), (401, "Wrong PIN."))
        st, _h, out = self.phone("POST", "/api/login", {"pin": wrong})
        self.assertEqual(st, 429)
        self.assertIn("Too many wrong PINs", out["error"])
        self.assertEqual(self.phone("POST", "/api/login", {"pin": real})[0], 429)        # even the right one, while locked
        self.assertTrue(self.ok("GET", "/api/settings")["phone"]["locked"])
        new = self.ok("POST", "/api/settings/new-pin")["phone"]
        self.assertRegex(new["pin"], r"^\d{6}$")
        self.assertFalse(new["locked"])
        self.assertEqual(self.phone("POST", "/api/login", {"pin": new["pin"]})[0], 200)

    def test_a_new_pin_logs_every_phone_out(self):
        cookie = self.login()
        self.ok("POST", "/api/settings/new-pin")
        self.assertEqual(self.phone("GET", "/api/state", cookie=cookie)[0], 401)

    def test_odd_logins(self):
        for body in ({"pin": 123456}, {"pin": "1" * 21}, {}, {"pin": "123456", "also": 1}, {"pin": None}):
            self.assertEqual(self.phone("POST", "/api/login", body)[0], 400, body)
        self.assertEqual(self.app.phone.fails, 0)                                # malformed tries are not PIN guesses
        self.assertEqual(self.phone("POST", "/api/login", {"pin": self.app.phone.pin}, headers={"Origin": "https://evil.example"})[0], 403)
        self.assertEqual(self.phone("GET", "/api/state", host="evil.example:%d" % PHONE)[0], 403)

    def test_the_pin_file_and_the_log_never_leak(self):
        pin = self.app.phone.pin
        self.assertEqual(json.loads((self.data / "phone.json").read_text(encoding="utf-8")), {"pin": pin})
        self.assertFalse(any(pin in str(line) for line in self.logs))
        self.assertEqual(self.pc("GET", "/phone.json")[0], 404)
        self.assertEqual(self.pc("GET", "/data/phone.json")[0], 404)

    def test_tailscale_address_check(self):
        for ip, want in (("100.64.0.1", True), ("100.127.255.254", True), ("100.63.0.1", False), ("100.128.0.1", False),
                         ("192.168.1.5", False), ("127.0.0.1", False), ("", False), (None, False), ("abc", False)):
            self.assertEqual(server.is_tailscale(ip), want, ip)


PhoneTests.PORT, PhoneTests.PHONE_PORT = PC, PHONE


class ServedPhoneTests(unittest.TestCase):
    """The real phone set-up: the listener on 127.0.0.1 only answers requests that arrive through `tailscale serve`
    (Host = this PC's exact ts.net name), sets a Secure cookie, and accepts only the https origin."""
    DNS = "pc.tail1234.ts.net"
    PORT = 5489

    @classmethod
    def setUpClass(cls):
        import threading
        cls.tmp = tempfile.TemporaryDirectory(prefix="ygomath_served_")
        app = server.App(Path(cls.tmp.name), fake_calc, lambda m: None)
        app.phone = server.Phone(cls.tmp.name, cls.PORT)
        cls.httpd = server.Server(("127.0.0.1", cls.PORT), server.PhoneHandler)
        cls.httpd.app, cls.httpd.dns_name = app, cls.DNS
        cls.app = app
        threading.Thread(target=cls.httpd.serve_forever, daemon=True).start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        cls.tmp.cleanup()

    def host(self):
        return "%s:%d" % (self.DNS, self.PORT)

    def test_plain_local_requests_are_refused(self):
        self.assertEqual(call(self.PORT, "GET", "/")[0], 403)                          # Host 127.0.0.1:port
        self.assertEqual(call(self.PORT, "GET", "/", host="localhost:%d" % self.PORT)[0], 403)
        self.assertEqual(call(self.PORT, "GET", "/", host="other.tail1234.ts.net:%d" % self.PORT)[0], 403)

    def test_through_serve_login_sets_a_secure_cookie(self):
        st, _h, body = call(self.PORT, "GET", "/", host=self.host())
        self.assertEqual(st, 200)                                                     # the login page
        st, h, out = call(self.PORT, "POST", "/api/login", {"pin": self.app.phone.pin}, host=self.host(),
                          headers={"Origin": "https://" + self.host()})
        self.assertEqual((st, out), (200, {"ok": True}))
        self.assertIn("; Secure", h["set-cookie"])
        cookie = h["set-cookie"].split(";")[0]
        self.assertEqual(call(self.PORT, "GET", "/api/ping", host=self.host(), headers={"Cookie": cookie})[0], 200)

    def test_http_origin_is_refused(self):
        st = call(self.PORT, "POST", "/api/login", {"pin": self.app.phone.pin}, host=self.host(),
                  headers={"Origin": "http://" + self.host()})[0]
        self.assertEqual(st, 403)

    def test_install_files_open_before_the_pin(self):
        for name in ("manifest.webmanifest", "icon-180.png", "icon-512.png"):
            if (ROOT / "web" / name).exists():
                self.assertEqual(call(self.PORT, "GET", "/" + name, host=self.host())[0], 200, name)
        self.assertEqual(call(self.PORT, "GET", "/app.js", host=self.host())[0], 404)    # the app stays behind the PIN
        self.assertEqual(call(self.PORT, "GET", "/art/c-1.jpg", host=self.host())[0], 404)

    def test_status_shows_the_https_address_only_when_served(self):
        ph = self.app.phone
        ph.set("127.0.0.1", "", self.DNS, False)
        self.assertEqual(ph.status()["url"], "")
        ph.set("127.0.0.1", "", self.DNS, True)
        self.assertEqual(ph.status()["url"], "https://%s:%d/" % (self.DNS, self.PORT))


class ServeStatusTests(unittest.TestCase):
    """tailscale_serving(): reads `tailscale serve status --json`."""

    def answer(self, conf):
        from unittest import mock
        out = mock.Mock(stdout=json.dumps(conf))
        with mock.patch.object(server, "_tailscale_exe", return_value="tailscale.exe"), \
                mock.patch.object(server.subprocess, "run", return_value=out):
            return server.tailscale_serving("pc.tail1234.ts.net", 5481)

    def test_serving(self):
        web = {"pc.tail1234.ts.net:5481": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:5481"}}}}
        self.assertTrue(self.answer({"TCP": {"5481": {"HTTPS": True}}, "Web": web}))
        self.assertFalse(self.answer({"TCP": {"5481": {"HTTPS": True}},
                                      "Web": {"pc.tail1234.ts.net:5481": {"Handlers": {"/": {"Proxy": "http://127.0.0.1:9999"}}}}}))
        self.assertFalse(self.answer({"TCP": {"5481": {"HTTPS": True}},
                                      "Web": {"pc.tail1234.ts.net:5481": {"Handlers": {"/": {"Path": "C:\\web"}}}}}))
        self.assertFalse(self.answer({"TCP": {}, "Web": web}))
        self.assertFalse(self.answer({}))
        self.assertFalse(self.answer([]))


@unittest.skipIf(real_calc is None, "ygomath/calc.py does not import yet")
class RealCalcTests(ServerCase):
    """The same server with the real maths module: the shapes CONTRACT.md promises."""
    CALC = real_calc
    PORT, PHONE_PORT = REAL_PC, 0

    def test_state_formats(self):
        s = self.ok("GET", "/api/state")
        ids = {f["id"]: f for f in s["formats"]}
        for fid in ("single_packs", "rtyh_one_price", "rtyh_per_pack", "pack_break", "type_break", "giveaway_plan"):
            self.assertTrue(ids[fid]["allowed"], fid)
            for p in ids[fid]["params"]:
                for key in ("key", "label", "help", "type", "default"):
                    self.assertIn(key, p, (fid, p.get("key")))
        for fid in ("pack_battle", "hit_or_refund"):
            self.assertFalse(ids[fid]["allowed"])
            self.assertTrue(ids[fid]["rule"])
        for key in ("commission_bps", "commission_cap_cents", "processing_bps", "processing_fixed_cents", "fixed_fee_mode",
                    "fee_tax_bps", "buyer_tax_bps", "buyer_shipping_cents", "seller_shipping_cents", "supplies_cents",
                    "giveaway_label_cents", "checked_on", "fee_check_days"):
            self.assertIn(key, s["fees"])
        self.assertEqual((s["fees"]["commission_bps"], s["fees"]["processing_bps"], s["fees"]["fee_tax_bps"]), (800, 290, 660))
        self.assertIn("hit_tiers", s["defaults"])
        self.assertFalse(s["settings"]["phone"]["enabled"])

    def check_result(self, r):
        for key in ("format", "allowed", "label", "params", "expected", "exact", "break_even", "sim", "stats", "warnings", "summary"):
            self.assertIn(key, r)
        e = r["expected"]
        for key in ("money_in_cents", "fees", "costs", "net_profit_cents", "profit_per_pack_cents", "margin_bps", "packs_used"):
            self.assertIn(key, e)
        self.assertEqual(set(e["fees"]), {"commission_cents", "processing_cents", "fee_tax_cents", "total_cents"})
        for key in ("product_cents", "shipping_cents", "supplies_cents", "giveaways_cents", "promo_cents", "refunds_cents", "total_cents"):
            self.assertIn(key, e["costs"])
        sim = r["sim"]
        for key in ("runs", "seed", "p_loss", "p10_cents", "p50_cents", "p90_cents", "min_cents", "max_cents", "mean_cents", "histogram"):
            self.assertIn(key, sim)
        self.assertEqual((sim["runs"], sim["seed"], len(sim["histogram"])), (10000, 20261202, 20))
        self.assertEqual(sum(b["count"] for b in sim["histogram"]), 10000)
        self.assertTrue(0 <= sim["p_loss"] <= 1)
        self.assertLessEqual(sim["p10_cents"], sim["p90_cents"])
        self.assertIsInstance(e["net_profit_cents"], int)
        self.assertIn("estimate", r["summary"].lower())
        self.assertNotIn("guaranteed", json.dumps(r).lower())

    def test_plan_every_allowed_format(self):
        b = self.new_batch()
        price = {"single_packs": "price", "rtyh_per_pack": "price", "rtyh_one_price": "run_price", "pack_break": "slot_price",
                 "type_break": "spot_price"}
        for fid, prefix in price.items():
            typical = 3000 if fid == "rtyh_one_price" else 500
            r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": fid, "params": {
                prefix + "_low_cents": typical - 100, prefix + "_typical_cents": typical, prefix + "_high_cents": typical + 300}})
            self.check_result(r)
            self.assertEqual(r["format"], fid)
            again = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": fid, "params": {
                prefix + "_low_cents": typical - 100, prefix + "_typical_cents": typical, prefix + "_high_cents": typical + 300}})
            self.assertEqual(again, r, fid)                     # the same inputs give the same answer, every time
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "giveaway_plan", "params": {"giveaways": 3}})
        self.assertLess(r["expected"]["net_profit_cents"], 0)
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "pack_battle"})
        self.assertFalse(r["allowed"])

    def test_empty_prices_use_the_labelled_starting_guess(self):
        b = self.new_batch()
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {}})
        self.check_result(r)
        self.assertIsInstance(r["params"]["price_typical_cents"], int)
        self.assertTrue(any("starting guess" in w.lower() for w in r["warnings"]))

    def test_price_guess_from_the_market_price(self):
        no_set = self.new_batch(set_code="")
        r = self.ok("POST", "/api/plan", {"batch_id": no_set["id"], "format": "single_packs", "params": {}})
        self.assertEqual(r["price_basis"]["basis"], "cost")
        self.assertIn("no set code", r["warnings"][0])
        early = self.new_batch()                                              # BETB, before any price is saved
        cost_based = {}
        for fid, key in (("single_packs", "price"), ("rtyh_one_price", "run_price"), ("type_break", "spot_price")):
            r = self.ok("POST", "/api/plan", {"batch_id": early["id"], "format": fid, "params": {"hit_tier": "secret_up"}
                                              if fid == "rtyh_one_price" else {}})
            self.assertEqual(r["price_basis"]["basis"], "cost")
            self.assertIn("No market price is saved for BETB", r["warnings"][0])
            self.assertTrue(any("of your cost" in w for w in r["warnings"]))  # calc's own guess, from the cost
            cost_based[fid] = r["params"][key + "_typical_cents"]
        self.assertEqual(cost_based["single_packs"], 294)                     # 10870 / 48 = 226.46 x 130% = 294.4

        self.ok("POST", "/api/prices/update", {"set_code": "BETB"})          # fixture: box $50.21, pack $2.20
        b = self.new_batch()
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {}})
        self.check_result(r)
        # box market / 24 packs = 5021 / 24 = 209.2 -> 209 cents; 100% / 130% / 150% = 209 / 271.7 / 313.5
        self.assertEqual((r["params"]["price_low_cents"], r["params"]["price_typical_cents"],
                          r["params"]["price_high_cents"]), (209, 272, 314))
        basis = r["price_basis"]
        self.assertEqual((basis["basis"], basis["pack_cents"], basis["from"], basis["product_cents"]), ("market", 209, "box", 5021))
        self.assertIn("$2.09 a pack", r["warnings"][0])
        self.assertIn(basis["taken_at"][:10], r["warnings"][0])                # the price's date
        self.assertIn("starting guess", r["warnings"][0])
        self.assertFalse(any("of your cost" in w for w in r["warnings"]))     # calc's cost guess was not used
        # run and spot prices scale with the per-pack basis exactly as calc's own guess does
        for fid, key in (("rtyh_one_price", "run_price"), ("type_break", "spot_price")):
            r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": fid, "params": {"hit_tier": "secret_up"}
                                              if fid == "rtyh_one_price" else {}})
            want = cost_based[fid] * 209 / (10870 / 48)
            self.assertLessEqual(abs(r["params"][key + "_typical_cents"] - want), 1.5, fid)
            self.assertEqual(r["price_basis"]["basis"], "market", fid)
        # a typed price is left alone, with no basis line
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {"price_typical_cents": 400}})
        self.assertNotIn("price_basis", r)
        self.assertEqual(r["params"]["price_typical_cents"], 400)
        # compare: each format that guessed carries its basis
        c = self.ok("POST", "/api/compare", {"batch_id": b["id"], "params_by_format": {
            "single_packs": {}, "pack_break": {}, "rtyh_per_pack": {"price_typical_cents": 300, "hit_tier": "secret_up"}}})
        got = {x["format"]: x for x in c["results"]}
        self.assertEqual(got["single_packs"]["params"]["price_typical_cents"], 272)
        self.assertEqual(got["pack_break"]["price_basis"]["basis"], "market")
        self.assertNotIn("price_basis", got["rtyh_per_pack"])
        # a session keeps the prices and the basis it was planned with
        s = self.ok("POST", "/api/sessions", {"batch_id": b["id"], "format": "single_packs", "params": {}})
        self.assertEqual((s["params"]["price_typical_cents"], s["prediction"]["price_basis"]["basis"]), (272, "market"))

    def test_price_guess_from_real_sales(self):
        b = self.new_batch(set_code="ZZHIST", name="History test box")
        s = self.ok("POST", "/api/sessions", {"batch_id": b["id"], "format": "single_packs",
                                              "params": {"price_typical_cents": 340}})
        for i, price in enumerate((300, 320, 340, 360)):
            self.ok("POST", "/api/sessions/%d/events" % s["id"], {"event": {"type": "sale", "price_cents": price,
                                                                             "new_buyer": i == 0}})
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {}})
        self.assertEqual(r["price_basis"]["basis"], "cost")                   # 4 sales: not enough yet
        self.ok("POST", "/api/sessions/%d/events" % s["id"], {"event": {"type": "sale", "price_cents": 380}})
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "single_packs", "params": {}})
        # 10th / 50th / 90th percentile of 300..380: 308 / 340 / 372
        self.assertEqual((r["params"]["price_low_cents"], r["params"]["price_typical_cents"],
                          r["params"]["price_high_cents"]), (308, 340, 372))
        self.assertEqual((r["price_basis"]["basis"], r["price_basis"]["n"]), ("history", 5))
        self.assertIn("your own History: 5 real", r["warnings"][0])
        r = self.ok("POST", "/api/plan", {"batch_id": b["id"], "format": "type_break", "params": {}})
        p = r["params"]
        self.assertLessEqual(abs(p["spot_price_typical_cents"] - 340 * p["packs"] / p["spots"]), 1.5)
        self.assertEqual(r["price_basis"]["basis"], "history")

    def test_refund_of_a_first_order_through_the_real_maths(self):
        b = self.new_batch(set_code="ZZREF")                   # its own set: this sale doesn't tune BETB's prices
        s = self.ok("POST", "/api/sessions", {"batch_id": b["id"], "format": "single_packs",
                                              "params": {"price_typical_cents": 500}})
        url = "/api/sessions/%d/events" % s["id"]
        self.ok("POST", url, {"event": {"type": "sale", "price_cents": 500, "new_buyer": True}})
        later = self.ok("POST", url, {"event": {"type": "refund", "price_cents": 500}})["summary"]
        self.ok("DELETE", "/api/sessions/%d/events/2" % s["id"])
        first = self.ok("POST", url, {"event": {"type": "refund", "price_cents": 500, "new_buyer": True}})
        self.assertIs(first["events"][-1]["event"]["new_buyer"], True)                # stored as sent
        self.assertGreater(first["summary"]["refund_shipping_cents"], 0)
        self.assertEqual(first["summary"]["costs_cents"] - later["costs_cents"], first["summary"]["refund_shipping_cents"])

    def test_validation_errors_are_400_in_plain_words(self):
        b = self.new_batch()
        cases = [
            ({"batch_id": b["id"], "format": "single_packs", "params": {"price_low_cents": 900, "price_typical_cents": 500,
                                                                         "price_high_cents": 800}}, None),
            ({"batch_id": b["id"], "format": "single_packs", "params": {"price_typical_cents": -5}}, None),
            ({"batch_id": b["id"], "format": "single_packs", "params": {"packs": 49, "price_typical_cents": 500}}, None),
            ({"batch_id": b["id"], "format": "single_packs", "params": {"packs": "many", "price_typical_cents": 500}}, None),
            ({"batch_id": b["id"], "format": "no_such_format", "params": {}}, None),
            ({"batch_id": b["id"], "format": "single_packs", "params": {"sell_through_bps": 20000, "price_typical_cents": 500}}, None),
        ]
        for body, _ in cases:
            self.refused("POST", "/api/plan", body)
        glvi = self.new_batch(set_code="GLVI", name="Glorious Victors box")       # no pull rates for hits yet
        st, _h, out = self.pc("POST", "/api/plan", {"batch_id": glvi["id"], "format": "rtyh_one_price",
                                                    "params": {"run_price_typical_cents": 3000, "hit_tier": "chase"}})
        self.assertEqual((st, out.get("field")), (400, "manual_per_pack"), out)
        r = self.ok("POST", "/api/plan", {"batch_id": glvi["id"], "format": "rtyh_one_price",
                                          "params": {"run_price_typical_cents": 3000, "hit_tier": "chase", "manual_per_pack": 0.05}})
        self.check_result(r)
        self.assertIn("Price paid", self.refused("POST", "/api/batches", dict(BATCH, price_paid_cents=-1)))
        self.assertIn("Commission", self.refused("PUT", "/api/settings", {"fees": {"commission_bps": 10001}}))

    def test_compare(self):
        b = self.new_batch()
        r = self.ok("POST", "/api/compare", {"batch_id": b["id"], "params_by_format": {
            "single_packs": {"price_typical_cents": 500}, "pack_break": {"slot_price_typical_cents": 500},
            "rtyh_one_price": {"run_price_typical_cents": 3000}}})
        self.assertEqual([x["format"] for x in r["results"]], ["single_packs", "pack_break", "rtyh_one_price"])
        self.assertIn(r["best_expected"], ("single_packs", "pack_break", "rtyh_one_price"))
        self.assertIn(r["lowest_risk"], ("single_packs", "pack_break", "rtyh_one_price"))
        for x in r["results"]:
            self.check_result(x)

    def test_research_worked_example_through_a_live_session(self):
        """RESEARCH.md section 1: a $1 pack keeps $0.42 as a first purchase ($4.47 shipping), $0.57 as a later one;
        a $5 later purchase keeps $4.11. Checked here end to end with a batch that cost nothing."""
        b = self.ok("POST", "/api/batches", {"name": "Free packs", "kind": "pack", "quantity": 10, "packs_per_unit": 1,
                                             "price_paid_cents": 0})
        s = self.ok("POST", "/api/sessions", {"batch_id": b["id"], "format": "single_packs", "params": {"price_typical_cents": 100}})
        sid = s["id"]
        self.assertEqual(s["fees"]["commission_bps"], 800)
        one = self.ok("POST", "/api/sessions/%d/events" % sid, {"event": {"type": "sale", "price_cents": 100, "new_buyer": True}})
        self.assertEqual(one["summary"]["net_profit_cents"], 42)
        two = self.ok("POST", "/api/sessions/%d/events" % sid, {"event": {"type": "sale", "price_cents": 100, "new_buyer": False}})
        self.assertEqual(two["summary"]["net_profit_cents"], 42 + 57)
        three = self.ok("POST", "/api/sessions/%d/events" % sid, {"event": {"type": "sale", "price_cents": 500}})
        self.assertEqual(three["summary"]["net_profit_cents"], 42 + 57 + 411)
        summ = three["summary"]
        for key in ("money_in_cents", "fees_cents", "costs_cents", "net_profit_cents", "packs_used", "hits", "orders", "shipments",
                    "predicted_profit_so_far_cents", "difference_cents", "avg_sale_cents"):
            self.assertIn(key, summ)
        self.assertEqual((summ["money_in_cents"], summ["orders"], summ["shipments"], summ["packs_used"]), (700, 3, 1, 3))
        # every other kind of event is taken by the real module too
        for ev in ({"type": "hit", "rarity": "Secret Rare"}, {"type": "giveaway", "prize_cents": 0, "shipped_alone": False},
                   {"type": "refund", "price_cents": 100}, {"type": "kept", "packs": 1}, {"type": "promo", "cents": 500},
                   {"type": "run", "price_cents": 3000, "new_buyer": True, "packs_opened": 4}):
            self.ok("POST", "/api/sessions/%d/events" % sid, {"event": ev})
        self.assertEqual(self.pc("GET", "/api/sessions/%d/csv" % sid)[0], 200)
        hist = self.ok("GET", "/api/sessions")["sessions"]
        self.assertEqual(hist[0]["id"], sid)

    def test_tuning(self):
        t = self.ok("GET", "/api/tuning?set_code=RA05")
        for key in ("low_cents", "typical_cents", "high_cents", "n", "ratio_bps"):
            self.assertIn(key, t)
        self.assertEqual((t["n"], t["typical_cents"]), (0, None))


class LaunchTests(unittest.TestCase):
    """launch.pyw really starts the server with no window and really stops it (port 5486, temp folder)."""

    @unittest.skipIf(real_calc is None, "ygomath/calc.py does not import yet")
    def test_start_is_idempotent_and_stop_works(self):
        tmp = tempfile.TemporaryDirectory(prefix="ygomath_launch_")
        self.addCleanup(tmp.cleanup)
        env = dict(os.environ, YGOMATH_PORT=str(LAUNCH_PORT), YGOMATH_DATA=tmp.name, YGOMATH_NO_DIALOG="1")

        def launch(*args):
            return subprocess.run([sys.executable, str(ROOT / "launch.pyw"), *args], env=env, capture_output=True, text=True,
                                  timeout=120)
        try:
            first = launch("--quiet")
            self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
            st, h, out = call(LAUNCH_PORT, "GET", "/api/ping")
            self.assertEqual((st, out["app"]), (200, "YGOMath"))
            self.assertFalse(call(LAUNCH_PORT, "GET", "/api/state")[2]["settings"]["phone"]["enabled"])   # a test copy: no phone
            second = launch("--quiet")                                      # already running: nothing new, no error
            self.assertEqual(second.returncode, 0, second.stdout + second.stderr)
            self.assertNotIn("ERROR", second.stdout)
            log = (Path(tmp.name) / "server.log").read_text(encoding="utf-8")
            self.assertEqual(log.count("--- started"), 1)
            self.assertIn("http://127.0.0.1:%d/" % LAUNCH_PORT, log)
        finally:
            stopped = launch("--stop")
        self.assertIn("Stopped", stopped.stdout)
        with self.assertRaises(OSError):
            socket.create_connection(("127.0.0.1", LAUNCH_PORT), timeout=3).close()
        time.sleep(0.3)             # let the stopped server let go of its log file before the folder is removed


if __name__ == "__main__":
    unittest.main()
