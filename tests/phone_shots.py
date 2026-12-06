"""Screenshots of the real app at true iPhone size (390 x 844, 3x), driven through Edge's DevTools protocol.

    python tests\\phone_shots.py

Starts the server on test port 5488 with a throwaway data folder (card art copied from specs/shots/art-cache, which
tests\\e2e_check.py fills), adds a batch, works out a plan, opens a live session, taps a hit, and saves
specs/shots/phone-*.png. Standard library only (a tiny WebSocket client below). Never changes data/: the learned
price history (data/history/history.db, public TCGCSV prices only) is copied in when there is one.
"""
import base64
import http.client
import json
import os
import shutil
import socket
import struct
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SHOTS = ROOT / "specs" / "shots"
EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
PORT, DEBUG = 5488, 9341
BASE = "http://127.0.0.1:%d" % PORT


def call(method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=60)
    try:
        h = {"Host": "127.0.0.1:%d" % PORT}
        data = None
        if body is not None:
            data, h["Content-Type"] = json.dumps(body).encode(), "application/json"
        c.request(method, path, data, h)
        r = c.getresponse()
        raw = r.read()
        return r.status, (json.loads(raw) if raw[:1] in (b"{", b"[") else raw)
    finally:
        c.close()


class WS:
    """Just enough of a WebSocket client for the DevTools protocol (text frames, client masking)."""

    def __init__(self, url):
        host, _, path = url[len("ws://"):].partition("/")
        h, _, p = host.partition(":")
        self.s = socket.create_connection((h, int(p)), timeout=30)
        key = base64.b64encode(os.urandom(16)).decode()
        self.s.sendall(("GET /%s HTTP/1.1\r\nHost: %s\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                        "Sec-WebSocket-Key: %s\r\nSec-WebSocket-Version: 13\r\n\r\n" % (path, host, key)).encode())
        buf = b""
        while b"\r\n\r\n" not in buf:
            buf += self.s.recv(4096)
        self.extra = buf.split(b"\r\n\r\n", 1)[1]
        self.n = 0

    def _read(self, n):
        while len(self.extra) < n:
            chunk = self.s.recv(65536)
            if not chunk:
                raise ConnectionError("DevTools closed")
            self.extra += chunk
        out, self.extra = self.extra[:n], self.extra[n:]
        return out

    def send(self, obj):
        data = json.dumps(obj).encode()
        head = bytes([0x81])
        n = len(data)
        head += bytes([0x80 | n]) if n < 126 else bytes([0x80 | 126]) + struct.pack(">H", n) if n < 65536 \
            else bytes([0x80 | 127]) + struct.pack(">Q", n)
        mask = os.urandom(4)
        self.s.sendall(head + mask + bytes(b ^ mask[i % 4] for i, b in enumerate(data)))

    def recv(self):
        msg = b""
        while True:
            b1, b2 = self._read(2)
            n = b2 & 0x7F
            if n == 126:
                n = struct.unpack(">H", self._read(2))[0]
            elif n == 127:
                n = struct.unpack(">Q", self._read(8))[0]
            msg += self._read(n)
            if b1 & 0x80:
                return json.loads(msg)

    def cmd(self, method, **params):
        self.n += 1
        self.send({"id": self.n, "method": method, "params": params})
        while True:
            m = self.recv()
            if m.get("id") == self.n:
                if "error" in m:
                    raise RuntimeError("%s: %s" % (method, m["error"]))
                return m.get("result", {})


def main():
    data = Path(tempfile.mkdtemp(prefix="ygomath-shots-"))
    prof = Path(tempfile.mkdtemp(prefix="ygomath-edge-"))
    if (SHOTS / "art-cache").is_dir():
        shutil.copytree(SHOTS / "art-cache", data / "art", dirs_exist_ok=True)
    learned = ROOT / "data" / "history" / "history.db"
    if learned.is_file():
        (data / "history").mkdir()
        shutil.copy2(learned, data / "history" / "history.db")
    sys.path.insert(0, str(ROOT))
    from ygomath import db as ydb                       # a few card prices (made up) for the Pulls tab
    ydb.init(data)
    con = ydb.connect(data)
    with ydb.tx(con):
        for number, name, rarity, cents in (("BETB-EN001", "Brave Dragon", "Starlight Rare", 18500),
                                            ("BETB-EN001", "Brave Dragon", "Secret Rare", 4200),
                                            ("BETB-EN014", "Valiant Knight", "Ultra Rare", 650),
                                            ("BETB-EN030", "Shield Maiden", "Super Rare", 120),
                                            ("BETB-EN060", "Common Guy", "Common", 8)):
            ydb.put_price(con, {"set_code": "BETB", "source": "tcgcsv", "kind": "single", "name": name,
                                "number": number, "rarity": rarity, "market_cents": cents, "low_cents": cents})
    con.close()
    srv = subprocess.Popen([sys.executable, "-m", "ygomath.server", "--port", str(PORT), "--no-phone", "--data", str(data)],
                           cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    edge = None
    try:
        for _ in range(60):
            try:
                if call("GET", "/api/ping")[0] == 200:
                    break
            except OSError:
                time.sleep(0.25)
        call("PUT", "/api/prices/manual", {"set_code": "BETB", "kind": "box", "market_cents": 5021})
        st, b = call("POST", "/api/batches", {"name": "Beyond the Brave", "set_code": "BETB", "kind": "box", "quantity": 2,
                                              "packs_per_unit": 24, "price_paid_cents": 10000, "tax_paid_cents": 826})
        call("POST", "/api/batches", {"name": "Glorious Victors", "set_code": "GLVI", "kind": "box", "quantity": 1,
                                      "packs_per_unit": 24, "price_paid_cents": 6000, "tax_paid_cents": 0})
        st, sess = call("POST", "/api/sessions", {"batch_id": b["id"], "format": "single_packs",
                                                  "params": {"price_typical_cents": 400}})
        for ev in ({"type": "sale", "price_cents": 450, "new_buyer": True, "packs": 1},
                   {"type": "sale", "price_cents": 400, "new_buyer": False, "packs": 1},
                   {"type": "hit", "rarity": "Starlight Rare"},
                   {"type": "sale", "price_cents": 500, "new_buyer": True, "packs": 1}):
            call("POST", "/api/sessions/%s/events" % sess["id"], {"event": ev})
        for _ in range(60):
            if call("GET", "/api/art/BETB")[1].get("state") != "fetching":
                break
            time.sleep(0.5)

        edge = subprocess.Popen([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                                 "--remote-debugging-port=%d" % DEBUG, "--user-data-dir=" + str(prof), "about:blank"],
                                stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(80):
            try:
                c = http.client.HTTPConnection("127.0.0.1", DEBUG, timeout=5)
                c.request("GET", "/json/list")
                pages = [t for t in json.loads(c.getresponse().read()) if t.get("type") == "page"]
                if pages:
                    break
            except OSError:
                pass
            time.sleep(0.25)
        ws = WS(pages[0]["webSocketDebuggerUrl"])
        ws.cmd("Page.enable")
        ws.cmd("Emulation.setDeviceMetricsOverride", width=390, height=844, deviceScaleFactor=3, mobile=True)
        ws.cmd("Emulation.setTouchEmulationEnabled", enabled=True)

        def go(url, wait=2.5):
            ws.cmd("Page.navigate", url=url)
            time.sleep(wait)

        def js(expr):
            return ws.cmd("Runtime.evaluate", expression=expr, awaitPromise=True, returnByValue=True).get("result", {}).get("value")

        def shot(name, full=False):
            params = {"format": "png"}
            if full:
                h = js("Math.min(document.documentElement.scrollHeight, 2600)") or 844
                params.update(captureBeyondViewport=True, clip={"x": 0, "y": 0, "width": 390, "height": h, "scale": 1})
            png = base64.b64decode(ws.cmd("Page.captureScreenshot", **params)["data"])
            (SHOTS / ("phone-%s.png" % name)).write_bytes(png)
            print("saved phone-%s.png" % name)

        go(BASE + "/")
        js("localStorage.setItem('ygomath.live.id', '%s')" % sess["id"])
        go(BASE + "/#inventory")
        shot("inventory")
        go(BASE + "/#plan")
        js("[...document.querySelectorAll('button')].find(b => b.textContent === 'Work it out').click()")
        time.sleep(4)
        js("document.querySelector('#plan-out').scrollIntoView()")
        time.sleep(0.4)
        shot("plan-result")
        js("window.scrollTo(0, 0)")
        shot("plan", full=True)
        go(BASE + "/#live", 3)
        shot("live")
        js("[...document.querySelectorAll('.btn.hit')][0].click()")
        time.sleep(0.45)
        shot("live-hit")
        go(BASE + "/#compare", 1)
        js("[...document.querySelectorAll('button')].find(b => /compare/i.test(b.textContent))?.click()")
        time.sleep(6)
        shot("compare")
        go(BASE + "/#pulls", 2)
        js("document.querySelector('#tab-pulls select').value = 'BETB'; document.querySelector('#tab-pulls select').dispatchEvent(new Event('change'))")
        time.sleep(3)
        for i in (0, 1, 1, 2):
            js("document.querySelectorAll('.pick-card')[%d].click()" % i)
            time.sleep(0.8)
        js("[...document.querySelectorAll('button')].find(b => b.textContent === 'Add bulk').click()")
        time.sleep(1)
        st, pv = call("GET", "/api/pulls")
        dragon = next(r for r in pv["rows"] if r["name"] == "Brave Dragon")
        call("POST", "/api/pulls/%d/sold" % dragon["id"], {"qty": 1, "price_cents": 3800})
        call("PUT", "/api/pulls/cost", {"set_code": "BETB", "batch_id": b["id"], "packs": 4})
        go(BASE + "/#live", 1.5)
        go(BASE + "/#pulls", 2.5)
        js("(function(){var f=[...document.querySelectorAll('details.sold')][0]; f.open=true; f.querySelector('input.num-m').value='1.50'; f.querySelector('button.primary').click();})()")
        time.sleep(1.5)
        st, pv = call("GET", "/api/pulls")
        assert [(s["name"], s["price_cents"]) for s in pv["sales"]][0] == ("Shield Maiden", 150), pv["sales"]
        print("Mark sold button works")
        go(BASE + "/#live", 1.5)
        go(BASE + "/#pulls", 2.5)
        shot("pulls", full=True)
        st, sv = call("PUT", "/api/surprise", {"items": [
            {"name": "Brave Dragon (Secret Rare)", "qty": 1, "paid_cents": 4000, "market_cents": 4200},
            {"name": "Beyond the Brave pack", "qty": 10, "paid_cents": 226, "market_cents": 209},
            {"name": "Valiant Knight (Ultra Rare)", "qty": 4, "paid_cents": 500, "market_cents": 650},
            {"name": "Holo from bulk", "qty": 15, "paid_cents": 50, "market_cents": 100}]})
        assert st == 200, sv
        go(BASE + "/#surprise", 2.5)
        n_before = sv["result"]["pulls"]
        js("(function(){[...document.querySelectorAll('#tab-surprise button')].filter(function(x){return x.textContent==='Add packs';})[0].click();})()")
        time.sleep(1.5)
        st, sv = call("GET", "/api/surprise")
        assert sv["result"]["pulls"] == n_before + 1, (n_before, sv["result"]["pulls"])
        print("Add packs button works")
        shot("surprise", full=True)
        js("(function(){var b=[...document.querySelectorAll('#tab-surprise button')].filter(function(x){return x.textContent==='Work out the rate';})[0]; b.click();})()")
        time.sleep(1.5)
        n_use = js("[...document.querySelectorAll('#tab-surprise button')].filter(function(x){return x.textContent==='Use this';}).length")
        assert n_use and n_use >= 2, n_use
        js("(function(){var h=[...document.querySelectorAll('#tab-surprise h3')].filter(function(x){return x.textContent.indexOf('Build it')===0;})[0]; h.scrollIntoView();})()")
        shot("surprise-build", full=True)
        js("window.confirm=function(){return true;}; [...document.querySelectorAll('#tab-surprise button')].filter(function(x){return x.textContent==='Use this';})[0].click()")
        time.sleep(1.5)
        st, sv = call("GET", "/api/surprise")
        assert sv["set"]["price_cents"] == 500 and len(sv["set"]["items"]) == 2 and sv["result"]["sold_out"]["profit_cents"] >= 0, sv["set"]
        print("Builder works:", [(x["qty"], x["name"]) for x in sv["set"]["items"]], sv["result"]["sold_out"]["profit_cents"])
        go(BASE + "/#compare", 1)
        js("[...document.querySelectorAll('button')].find(b => /compare/i.test(b.textContent))?.click()")
        time.sleep(5)
        js("[...document.querySelectorAll('button')].find(b => b.textContent === 'Find a format').click()")
        time.sleep(6)
        js("[...document.querySelectorAll('button')].find(b => b.textContent === 'Hold or sell?').click()")
        time.sleep(4)
        js("document.querySelector('.card.hold').scrollIntoView()")
        time.sleep(0.4)
        shot("hold")
        js("[...document.querySelectorAll('h3')].find(h => h.textContent === 'Find a format').scrollIntoView()")
        time.sleep(0.4)
        shot("find")
        return 0
    finally:
        if edge:
            edge.kill()
        try:
            call("POST", "/api/quit", {})
        except OSError:
            pass
        try:
            srv.wait(timeout=10)
        except subprocess.TimeoutExpired:
            srv.kill()
        time.sleep(0.5)
        shutil.rmtree(data, ignore_errors=True)
        shutil.rmtree(prof, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(main())
