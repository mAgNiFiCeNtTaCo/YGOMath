"""Build dist\\YGOMath-<version>.zip: YGOMath for any Windows 10/11 PC, nothing to install.

    python tools\\build_portable.py            build the zip and test it (unpacked into a temp folder)
    python tools\\build_portable.py --no-test  build only

Unzip it anywhere you can write (Documents, Desktop; not Program Files) and double-click "Start YGOMath".

Why a zip with python.org's Python and not one .exe or a setup program (the same choice as Webcam and Shipping):
antivirus programs and browsers often call a new, unsigned one-file .exe a virus, and Windows SmartScreen stops
an unsigned setup program ("Windows protected your PC") until it has a reputation; a code-signing certificate
costs money every year. Here the only programs are python.exe and pythonw.exe from python.org's "embeddable"
package, signed by the Python Software Foundation (checked below), and YGOMath itself is plain .py, .html, .js
and .css text. The start files are three-line .cmd files anyone can read.

Nothing of this PC goes in: no data folder (batches, PIN, prices), no card art or own icons, no tests, specs or
research notes, no compiled files, and the build stops if any file holds this PC's Windows user folder.

Inside the zip:
    YGOMath/
        Start YGOMath.cmd               double-click this (opens YGOMath in its own window)
        Stop YGOMath.cmd                stops the program running in the background
        Add Desktop and Start menu shortcuts.cmd
        READ ME FIRST.txt               the steps above in plain words
        README.md, HOW_TO_USE.md, RESEARCH.md (where every fee and pull rate comes from)
        launch.pyw, ygomath/, web/, tools/ (install.py, phone_setup.py + .ps1)
        python/                         python.org's embeddable Python (same version as the PC that builds)
    The data folder (YGOMath/data) is made on first start.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BUILD = ROOT / "build"
DIST = ROOT / "dist"
FOLDER = "YGOMath"

# SHA-256 of python.org's file for each version (from python.org's release API, as Webcam's build_portable.py has it).
EMBED_SHA256 = {"3.14.10": "90905e64a840557d8c1bc4f5b74db3d7ee85e3ffb217611cac1c7813acea4159"}
PSF = "Python Software Foundation"

APP_FILES = ["launch.pyw", "README.md", "HOW_TO_USE.md", "RESEARCH.md",
             "tools/install.py", "tools/phone_setup.py", "tools/phone_setup.ps1"]
APP_DIRS = ["ygomath", "web"]
SKIP = shutil.ignore_patterns("__pycache__", "*.pyc", "*.bak*", "*.tmp", "*.log")

START_CMD = '@echo off\r\ncd /d "%~dp0"\r\nstart "" "python\\pythonw.exe" launch.pyw\r\n'
STOP_CMD = '@echo off\r\ncd /d "%~dp0"\r\nstart "" "python\\pythonw.exe" launch.pyw --stop\r\n'
SHORTCUTS_CMD = ('@echo off\r\ncd /d "%~dp0"\r\n"python\\python.exe" tools\\install.py\r\n'
                 'echo.\r\npause\r\n')
README_FIRST = """YGOMath {version}: rip profit calculator for Yu-Gi-Oh! Whatnot streams
============================================================================

1. Unzip this folder somewhere you can write to, like Documents (not Program Files).
   Tip: before unzipping, right-click the zip > Properties > tick "Unblock" > OK, so Windows doesn't ask
   about every file.
2. Double-click "Start YGOMath". It opens in its own window (Microsoft Edge app mode).
   If Windows asks whether to run it, choose Run.
3. Optional: double-click "Add Desktop and Start menu shortcuts" for a YGOMath icon.
4. "Stop YGOMath" stops it. Your batches, sessions and prices stay in the "data" folder next to this file:
   keep that folder when you update (copy it into the new version's folder).

What is inside: YGOMath is plain text files you can read (.py, .html, .js, .css). The only programs are
python.exe and pythonw.exe in the "python" folder: the official Python from python.org, digitally signed by the
Python Software Foundation. Nothing is installed into Windows, and no administrator rights are needed.

Phone (iPhone home-screen app): see "Phone" in README.md. It needs Tailscale on the PC and the phone.
How to use it: HOW_TO_USE.md. Where every fee and pull rate comes from: RESEARCH.md.
Every result is an estimate with a range and a chance of a loss, never a promise.
"""


def log(text):
    print(text, flush=True)


def app_version():
    m = re.search(r'__version__\s*=\s*"([^"]+)"', (ROOT / "ygomath" / "__init__.py").read_text(encoding="utf-8"))
    return m.group(1)


def sha256_of(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def embed_zip():
    """python.org's embeddable Python for this PC's version, checked against its known SHA-256."""
    v = sys.version_info
    ver = f"{v.major}.{v.minor}.{v.micro}"
    name = f"python-{ver}-embed-amd64.zip"
    want = EMBED_SHA256.get(ver)
    if want is None:
        raise SystemExit(f"No known checksum for {name}: add python.org's SHA-256 to EMBED_SHA256 first.")
    dest = BUILD / name
    if dest.is_file() and sha256_of(dest) == want:
        return dest
    url = f"https://www.python.org/ftp/python/{ver}/{name}"
    log(f"downloading {url}")
    BUILD.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    req = urllib.request.Request(url, headers={"User-Agent": "YGOMath-build/1.0"})
    with urllib.request.urlopen(req, timeout=180) as r, open(tmp, "wb") as f:
        shutil.copyfileobj(r, f)
    got = sha256_of(tmp)
    if got != want:
        tmp.unlink()
        raise SystemExit(f"{name} from python.org is not the known file (SHA-256 {got[:16]}...): stopping")
    tmp.replace(dest)
    return dest


def signer(path):
    ps = f"$s = Get-AuthenticodeSignature -LiteralPath '{path}'; \"$($s.Status)|$($s.SignerCertificate.Subject)\""
    out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True).stdout.strip()
    status, _, subject = out.partition("|")
    return status, subject


def must_be_signed_by_psf(path):
    status, subject = signer(path)
    if status != "Valid" or PSF not in subject:
        raise SystemExit(f"{path.name} is not signed by the {PSF} ({status}): stopping")
    log(f"{path.name}: signed by the {PSF}")


def builder_marks():
    """Byte strings that give away the PC that builds: its Windows user folder, as text and as UTF-16."""
    user = (os.environ.get("USERNAME") or "").strip()
    marks = []
    if user:
        for form in ("\\users\\" + user.lower(), "/users/" + user.lower()):
            marks += [form.encode("utf-8"), form.encode("utf-16-le")]
    return marks


def files_with_builder_marks(folder, marks=None):
    marks = builder_marks() if marks is None else marks
    found = []
    for p in sorted(Path(folder).rglob("*")):
        if p.is_file() and marks and any(m in p.read_bytes().lower() for m in marks):
            found.append(p.relative_to(folder).as_posix())
    return found


FORBIDDEN = re.compile(r"(^|/)(data|specs|research|tests|build|dist|private|\.git)(/|$)|phone\.json$|\.db$|__pycache__|\.pyc$",
                       re.I)


def forbidden_files(folder):
    """App files that must never ship (the owner's data, tests, notes, compiled files). python/ is python.org's."""
    out = []
    for p in sorted(Path(folder).rglob("*")):
        rel = p.relative_to(folder).as_posix()
        if p.is_file() and not rel.startswith("python/") and FORBIDDEN.search(rel):
            out.append(rel)
    return out


def stage(top, embed):
    """Lay out the YGOMath folder in `top` from the project and the embeddable Python zip."""
    if top.exists():
        shutil.rmtree(top)
    py = top / "python"
    py.mkdir(parents=True)
    with zipfile.ZipFile(embed) as z:
        z.extractall(py)
    pth = next(py.glob("python3*._pth"))
    lines = [ln for ln in pth.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
    if ".." not in lines:
        lines.append("..")                   # the YGOMath folder, so "import ygomath" and "-m ygomath.server" work
    pth.write_text("\n".join(lines) + "\n", encoding="utf-8")
    for d in APP_DIRS:
        shutil.copytree(ROOT / d, top / d, ignore=SKIP)
    for f in APP_FILES:
        (top / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(ROOT / f, top / f)
    (top / "Start YGOMath.cmd").write_bytes(START_CMD.encode("ascii"))
    (top / "Stop YGOMath.cmd").write_bytes(STOP_CMD.encode("ascii"))
    (top / "Add Desktop and Start menu shortcuts.cmd").write_bytes(SHORTCUTS_CMD.encode("ascii"))
    (top / "READ ME FIRST.txt").write_text(README_FIRST.format(version=app_version()).replace("\n", "\r\n"),
                                           encoding="utf-8", newline="")
    return top


def check(top):
    bad = forbidden_files(top)
    if bad:
        raise SystemExit("Files that must not ship: " + ", ".join(bad[:8]) + ": stopping")
    found = files_with_builder_marks(top)
    if found:
        raise SystemExit(f"{len(found)} file(s) hold this PC's Windows user folder, for example "
                         + ", ".join(found[:5]) + ": stopping")
    log("checked: no data, tests or notes inside, and no file holds this PC's Windows user folder")


def make_zip(top, dest):
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(".part")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(top.rglob("*")):
            if p.is_file():
                z.write(p, Path(FOLDER) / p.relative_to(top))
    tmp.replace(dest)
    return dest


def _get(port, path, timeout=5):
    import http.client
    c = http.client.HTTPConnection("127.0.0.1", port, timeout=timeout)
    try:
        c.request("GET", path, headers={"Host": "127.0.0.1:%d" % port})
        r = c.getresponse()
        return r.status, r.read()
    finally:
        c.close()


def test(zip_path):
    """Unpack the zip into a temp folder and run it there with its own Python: the unit tests, then the real
    launcher on a test port (never 5480, the owner's copy) with a throwaway data folder."""
    tmp = Path(tempfile.mkdtemp(prefix="ygomath-portable-"))
    try:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(tmp)
        top = tmp / FOLDER
        py, pyw = top / "python" / "python.exe", top / "python" / "pythonw.exe"
        must_be_signed_by_psf(py)
        must_be_signed_by_psf(pyw)
        # the tests run against the unpacked copy; two of them also read repo-only files, copied in for the run
        test_only = [top / "tests", top / "research", top / "tools" / "build_pull_rates.py",
                     top / "tools" / "build_portable.py"]
        shutil.copytree(ROOT / "tests", top / "tests", ignore=SKIP)
        (top / "research").mkdir()
        shutil.copyfile(ROOT / "research" / "pull_rates.json", top / "research" / "pull_rates.json")
        shutil.copyfile(ROOT / "tools" / "build_pull_rates.py", top / "tools" / "build_pull_rates.py")
        shutil.copyfile(ROOT / "tools" / "build_portable.py", top / "tools" / "build_portable.py")
        log("unit tests with the bundled Python...")
        r = subprocess.run([str(py), "-m", "unittest", "discover", "-s", "tests"], cwd=top,
                           capture_output=True, text=True, timeout=900)
        tail = (r.stderr or r.stdout).strip().splitlines()[-3:]
        log("   " + " | ".join(tail))
        if r.returncode != 0:
            raise SystemExit("The unit tests fail with the bundled Python: stopping")
        for t in test_only:
            shutil.rmtree(t) if t.is_dir() else t.unlink()
        data = tmp / "data-test"
        port = 5488
        env = dict(os.environ, YGOMATH_PORT=str(port), YGOMATH_DATA=str(data), YGOMATH_NO_DIALOG="1")
        log("launcher: start (quiet) on a test port...")
        subprocess.run([str(pyw), "launch.pyw", "--quiet"], cwd=top, env=env, timeout=60)
        ok = False
        for _ in range(60):
            try:
                st, body = _get(port, "/api/state")
                if st == 200 and "rip_singles" in body.decode("utf-8"):
                    ok = True
                    break
            except OSError:
                pass
            time.sleep(0.5)
        st, page = _get(port, "/")
        subprocess.run([str(pyw), "launch.pyw", "--stop"], cwd=top, env=env, timeout=60)
        if not ok or st != 200 or b"YGO" not in page:
            raise SystemExit("The unpacked copy did not start and serve the page: stopping")
        log(f"launcher: the unpacked copy served its page and every format, then stopped")
        if (top / "data").exists():
            raise SystemExit("The test run wrote into the app's own data folder: stopping")
    finally:
        time.sleep(1)
        shutil.rmtree(tmp, ignore_errors=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--no-test", action="store_true")
    a = ap.parse_args()
    version = app_version()
    top = stage(BUILD / "portable" / FOLDER, embed_zip())
    check(top)
    dest = make_zip(top, DIST / f"YGOMath-{version}.zip")
    size = dest.stat().st_size / 1e6
    log(f"built {dest.relative_to(ROOT)} ({size:.1f} MB), SHA-256 {sha256_of(dest)}")
    if not a.no_test:
        test(dest)
        log("all checks passed")
    return 0


if __name__ == "__main__":
    sys.exit(main())
