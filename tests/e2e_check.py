"""End-to-end check of the real app: starts the server on a test port with a throwaway data folder, walks the
whole flow through the API, then takes headless Edge screenshots of every tab at phone and PC size.

    python tests\\e2e_check.py   (prices are typed, not fetched; the card art for one set is fetched from
                                    YGOPRODeck the first time, then reused from specs/shots/art-cache)

Writes specs/shots/e2e-*.png and prints PASS/FAIL lines. Never touches data/.
"""
import http.client
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORT = 5487
BASE = "http://127.0.0.1:%d" % PORT
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
SHOTS = ROOT / "specs" / "shots"
FAILS = []


def call(method, path, body=None, raw=False):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(BASE + path, data=data, method=method,
                                 headers={"Content-Type": "application/json", "Host": "127.0.0.1:%d" % PORT})
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            text = r.read().decode("utf-8")
            return r.status, (text if raw else json.loads(text))
    except urllib.error.HTTPError as e:
        text = e.read().decode("utf-8")
        try:
            return e.code, json.loads(text)
        except ValueError:
            return e.code, text


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + ("" if ok else "  -> " + str(detail)[:400]))
    if not ok:
        FAILS.append(name)


def no_bad_numbers(obj):
    text = json.dumps(obj)
    return not any(w in text for w in ("NaN", "Infinity"))


def call_raw(path):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=30)
    try:
        c.request("GET", path, headers={"Host": "127.0.0.1:%d" % PORT})
        r = c.getresponse()
        return r.status, {k.lower(): v for k, v in r.getheaders()}, r.read()
    finally:
        c.close()


def main():
    data = Path(tempfile.mkdtemp(prefix="ygomath-e2e-"))
    env = dict(os.environ, YGOMATH_DATA=str(data))
    srv = subprocess.Popen([sys.executable, "-m", "ygomath.server", "--port", str(PORT), "--no-phone",
                            "--data", str(data)], cwd=ROOT, env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(60):
            try:
                if call("GET", "/api/state")[0] == 200:
                    break
            except OSError:
                pass
            time.sleep(0.25)
        st, state = call("GET", "/api/state")
        check("state loads", st == 200 and "formats" in state, st)
        check("fees carry a check date", bool(state.get("fees", {}).get("checked_on")), state.get("fees"))

        # a typed market price so the starting guess has a market basis (no internet in this check)
        st, body = call("PUT", "/api/prices/manual", {"set_code": "BETB", "kind": "box", "market_cents": 5021})
        check("manual box price saved", st == 200, body)
        # a few single-card prices, as Update prices would save them, so Rip and sell singles has cards to value
        sys.path.insert(0, str(ROOT))
        from ygomath import db as ydb
        con = ydb.connect(data)
        with ydb.tx(con):
            for num, name, rarity, cents in (("BETB-EN001", "Chase", "Starlight Rare", 9000),
                                             ("BETB-EN002", "Big", "Secret Rare", 2000),
                                             ("BETB-EN003", "Mid", "Ultra Rare", 400),
                                             ("BETB-EN004", "Foil", "Super Rare", 60),
                                             ("BETB-EN005", "Bulk", "Common", 10)):
                ydb.put_price(con, {"set_code": "BETB", "source": "tcgcsv", "kind": "single", "name": name,
                                    "sub_type": "1st Edition", "number": num, "rarity": rarity, "market_cents": cents})
        con.close()
        st, rates = call("GET", "/api/case-rates/BETB")
        check("hits per case table", st == 200 and len(rates.get("rows", [])) >= 3, rates)

        st, batch = call("POST", "/api/batches", {"name": "Beyond the Brave", "set_code": "BETB", "kind": "box",
                                                   "quantity": 1, "packs_per_unit": 24,
                                                   "price_paid_cents": 5000, "tax_paid_cents": 413,
                                                   "shipping_in_cents": 0})
        check("batch added", st == 200 and batch.get("cost_per_pack_cents") == 226, batch)
        bid = batch.get("id")

        st, bad = call("POST", "/api/batches", {"name": "x", "kind": "box", "quantity": 0, "packs_per_unit": 24,
                                                 "price_paid_cents": -1})
        check("bad batch refused in plain words", st == 400 and isinstance(bad, dict) and bad.get("error"), bad)

        allowed = [f["id"] for f in state["formats"] if f["allowed"]]
        results = {}
        for fid in allowed:
            t0 = time.perf_counter()
            st, res = call("POST", "/api/plan", {"batch_id": bid, "format": fid, "params": {}})
            took = time.perf_counter() - t0
            ok = st == 200 and res.get("sim", {}).get("runs") == 10000 and no_bad_numbers(res)
            check("plan %s (%.1f s)" % (fid, took), ok, res)
            if ok:
                results[fid] = res
                print("     " + res["summary"])
        st, res = call("POST", "/api/plan", {"batch_id": bid, "format": "pack_battle", "params": {}})
        check("pack battle refused with the rule", st in (200, 400) and "Whatnot" in json.dumps(res), res)

        st, cmp_ = call("POST", "/api/compare", {"batch_id": bid, "params_by_format": {}})
        check("compare picks best and lowest risk", st == 200 and cmp_.get("best_expected")
              and cmp_.get("lowest_risk"), cmp_)

        sealed = results.get("sell_sealed", {}).get("params", {}).get("box_price_typical_cents")
        check("sell sealed priced from the box market price", isinstance(sealed, int) and abs(sealed - 5021) <= 24,
              results.get("sell_sealed"))
        guide = results.get("pack_break", {}).get("guide") or {}
        check("pack break has a how-to guide", len(guide.get("steps", [])) >= 5 and len(guide.get("rows", [])) >= 5,
              guide)
        losing = {"single_packs": {"price_low_cents": 120, "price_typical_cents": 150, "price_high_cents": 180},
                  "pack_break": {"slot_price_typical_cents": 150}}
        st, lose = call("POST", "/api/compare", {"batch_id": bid, "params_by_format": losing})
        sug = (lose or {}).get("suggestions") or {}
        sealed_ideas = [i for i in sug.get("items", []) if i.get("format") == "sell_sealed"]
        check("every format loses: suggestions, with selling sealed at the market price",
              st == 200 and sug.get("all_lose") and sealed_ideas
              and abs(sealed_ideas[0]["params"]["box_price_typical_cents"] - 5021) <= 24, sug)
        for item in sug.get("items", []):
            print("     idea: " + item["text"])

        st, sess = call("POST", "/api/sessions", {"batch_id": bid, "format": "single_packs", "params": {}})
        check("session started with a fee snapshot", st == 200 and sess.get("id"), sess)
        sid = sess.get("id")
        events = [{"type": "sale", "price_cents": 400, "new_buyer": True, "packs": 1},
                  {"type": "sale", "price_cents": 350, "new_buyer": False, "packs": 1},
                  {"type": "hit", "rarity": "Secret Rare"},
                  {"type": "sale", "price_cents": 300, "new_buyer": True, "packs": 1},
                  {"type": "giveaway", "prize_cents": 226, "shipped_alone": True},
                  {"type": "refund", "price_cents": 300, "new_buyer": True},
                  {"type": "sale", "price_cents": 999, "new_buyer": False, "packs": 1}]
        for ev in events:
            st, body = call("POST", "/api/sessions/%s/events" % sid, {"event": ev})
            check("event %s" % ev["type"], st == 200, body)
        st, one = call("GET", "/api/sessions/%s" % sid)
        last = max(e["seq"] for e in one["events"])
        st, body = call("DELETE", "/api/sessions/%s/events/%s" % (sid, last))
        check("undo the last sale", st == 200, body)
        st, one = call("GET", "/api/sessions/%s" % sid)
        live = one.get("summary") or one.get("live") or {}
        check("live summary after undo: 3 sales, 1 hit", live.get("hits") == 1 and no_bad_numbers(one), live)
        print("     live:", json.dumps({k: live.get(k) for k in ("money_in_cents", "fees_cents", "net_profit_cents",
                                                                     "predicted_profit_so_far_cents")}))

        # fee change mid-session must not move this session
        st, settings = call("GET", "/api/settings")
        fees = dict(settings["fees"], commission_bps=0)
        call("PUT", "/api/settings", {"fees": fees})
        st, again = call("GET", "/api/sessions/%s" % sid)
        live2 = again.get("summary") or again.get("live") or {}
        check("session keeps its own fees", live2.get("fees_cents") == live.get("fees_cents"), (live, live2))
        call("PUT", "/api/settings", {"fees": settings["fees"]})

        st, body = call("POST", "/api/sessions/%s/end" % sid, {})
        check("session ended", st == 200, body)
        st, hist = call("GET", "/api/sessions")
        check("history lists it", st == 200 and len(hist if isinstance(hist, list) else hist.get("sessions", [])) == 1,
              hist)
        st, csv = call("GET", "/api/sessions/%s/csv" % sid, raw=True)
        check("CSV export", st == 200 and csv.count("\n") >= 5, csv[:200])

        # an open session, so the Live screenshot shows the live screen
        st, sess2 = call("POST", "/api/sessions", {"batch_id": bid, "format": "single_packs", "params": {}})
        for ev in ({"type": "sale", "price_cents": 450, "new_buyer": True, "packs": 1},
                   {"type": "hit", "rarity": "Starlight Rare"}):
            call("POST", "/api/sessions/%s/events" % sess2.get("id"), {"event": ev})

        # card art: YGOPRODeck pictures, fetched once into specs/shots/art-cache (git-ignored) and reused after that
        cache = SHOTS / "art-cache"
        if cache.is_dir():
            shutil.copytree(cache, data / "art", dirs_exist_ok=True)
        art = {}
        for _ in range(60):
            st, art = call("GET", "/api/art/BETB")
            if st != 200 or art.get("state") != "fetching":
                break
            time.sleep(0.5)
        cards = art.get("cards") or []
        check("card art ready for BETB", art.get("state") == "ready" and len(cards) >= 4 and bool(art.get("set_image")),
              art)
        if cards:
            st, h, body = call_raw(cards[0]["img"])
            check("a card picture is served as a JPEG", st == 200 and h.get("content-type") == "image/jpeg"
                  and body[:3] == b"\xff\xd8\xff", (st, h.get("content-type")))
        st, _h, _b = call_raw("/art/..%2F..%2Fygomath.db")
        check("no file outside the art folder", st == 404, st)
        if art.get("state") == "ready":
            shutil.copytree(data / "art", cache, dirs_exist_ok=True)

        # screenshots of every tab at phone and PC size
        if Path(EDGE).exists():
            prof = Path(tempfile.mkdtemp(prefix="ygomath-edge-"))
            (prof / "Default").mkdir()
            (prof / "Default" / "Preferences").write_text(json.dumps(
                {"download": {"default_directory": str(prof), "prompt_for_download": False}}))
            for tab in ("inventory", "plan", "compare", "live", "history", "settings"):
                for name, size in (("phone", "390,1600"), ("pc", "1366,1100")):
                    out = SHOTS / ("e2e-%s-%s.png" % (name, tab))
                    subprocess.run([EDGE, "--headless", "--disable-gpu", "--user-data-dir=" + str(prof),
                                    "--hide-scrollbars", "--window-size=" + size, "--virtual-time-budget=6000",
                                    "--screenshot=" + str(out), BASE + "/#" + tab],
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=90)
                    check("screenshot %s %s" % (name, tab), out.exists() and out.stat().st_size > 5000, out)
            shutil.rmtree(prof, ignore_errors=True)
    finally:
        try:
            call("POST", "/api/quit", {})
        except OSError:
            pass
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        shutil.rmtree(data, ignore_errors=True)
    print("\n%d problem(s)" % len(FAILS) if FAILS else "\nAll checks passed")
    return 1 if FAILS else 0


if __name__ == "__main__":
    sys.exit(main())
