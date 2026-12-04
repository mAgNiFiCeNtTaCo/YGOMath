"""YGOMath: start the server with no window and open the page.

    pythonw launch.pyw            start the server in the background (if it isn't running) and open YGOMath
    pythonw launch.pyw --stop     stop it
    pythonw launch.pyw --restart  stop, then start again (after an update)
    pythonw launch.pyw --quiet    start without opening the window

The page opens in its own app window (Microsoft Edge's app mode: no tabs or address bar), or in the default
browser when Edge isn't there.

The server's messages go to <data folder>\\server.log (the data folder is the project's data folder).
Tests set YGOMATH_PORT (never 5480) and YGOMATH_DATA, and YGOMATH_NO_DIALOG=1 to print instead of showing boxes.
Shortcuts: tools\\install.py. Pattern: Yugioh_NewsBot's launch.pyw.
"""
import ctypes
import http.client
import json
import os
import subprocess
import sys
import time
import webbrowser

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
from ygomath import paths  # noqa: E402

LIVE_PORT = 5480
PORT = int(os.environ.get("YGOMATH_PORT", str(LIVE_PORT)))
DATA = str(paths.data_dir(os.environ.get("YGOMATH_DATA") or None))
LOG = os.path.join(DATA, "server.log")
URL = "http://127.0.0.1:%d/" % PORT
TITLE = "YGOMath"
LOG_MAX = 2 * 1024 * 1024


def message(text, error=False):
    if os.environ.get("YGOMATH_NO_DIALOG"):
        print(("ERROR: " if error else "") + text)
        return
    ctypes.windll.user32.MessageBoxW(None, text, TITLE, 0x10 if error else 0x40)


def ask(method, path, body=None):
    """(status, server name) from our port, or (None, None) when nothing answers."""
    try:
        c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=3)
        headers = {"Host": "127.0.0.1:%d" % PORT}
        if body is not None:
            headers["Content-Type"] = "application/json"
        c.request(method, path, json.dumps(body) if body is not None else None, headers)
        r = c.getresponse()
        r.read()
        return r.status, r.getheader("Server") or ""
    except OSError:
        return None, None


def running():
    """True = our server answers, False = something else holds the port, None = nothing there."""
    status, server = ask("GET", "/api/ping")
    if status is None:
        return None
    return server.startswith("YGOMath")


def rotate_log():
    try:
        if os.path.getsize(LOG) > LOG_MAX:
            os.replace(LOG, LOG + ".1")
    except OSError:
        pass


def start():
    os.makedirs(os.path.dirname(LOG), exist_ok=True)
    rotate_log()
    exe = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
    if not os.path.exists(exe):
        exe = sys.executable
    cmd = [exe, "-u", "-m", "ygomath.server", "--data", DATA, "--port", str(PORT)]
    if PORT != LIVE_PORT:
        cmd.append("--no-phone")          # a test copy never opens the phone listener
    with open(LOG, "a", encoding="utf-8") as log:
        log.write("\n--- started %s ---\n" % time.strftime("%Y-%m-%d %H:%M:%S"))
        log.flush()
        subprocess.Popen(cmd, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL, close_fds=True,
                         creationflags=subprocess.CREATE_NO_WINDOW | subprocess.DETACHED_PROCESS
                         | subprocess.CREATE_NEW_PROCESS_GROUP)
    for _ in range(60):
        time.sleep(0.25)
        if running():
            return True
    return False


def stop():
    """True when it was running and has stopped."""
    if not running():
        return False
    ask("POST", "/api/quit", {})
    for _ in range(40):
        time.sleep(0.25)
        if running() is None:
            return True
    return False


def log_tail():
    try:
        with open(LOG, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-6:]).strip()
    except OSError:
        return ""


def edge():
    for base in (os.environ.get("ProgramFiles(x86)"), os.environ.get("ProgramFiles"), os.environ.get("LOCALAPPDATA")):
        if base:
            exe = os.path.join(base, "Microsoft", "Edge", "Application", "msedge.exe")
            if os.path.isfile(exe):
                return exe
    return None


def open_window():
    """YGOMath in an app window of its own; the default browser if Edge is missing or fails."""
    exe = edge()
    if exe:
        try:
            subprocess.Popen([exe, "--app=" + URL, "--window-size=1280,900"], close_fds=True,
                             creationflags=getattr(subprocess, "DETACHED_PROCESS", 0))
            return
        except OSError:
            pass
    webbrowser.open(URL)


def main():
    args = sys.argv[1:]
    if "--stop" in args:
        state = running()
        if state is None:
            message("YGOMath was not running.")
        elif state is False:
            message("Another program is using port %d, so there is nothing of ours to stop." % PORT, error=True)
        elif stop():
            message("Stopped. YGOMath and its phone page are off until you open YGOMath again. Everything is saved.")
        else:
            message("It did not stop. Try again in a minute.", error=True)
        return
    if "--restart" in args:
        stop()
    state = running()
    if state is False:
        message("Port %d is used by another program, so YGOMath can't start." % PORT, error=True)
        return
    if state is None and not start():
        message("YGOMath did not start.\n\n" + log_tail(), error=True)
        return
    if "--quiet" not in args:
        open_window()


if __name__ == "__main__":
    main()
