"""Make (or remove) the YGOMath shortcuts for the current Windows user. No admin, nothing is copied anywhere.

    python tools\\install.py            make the Desktop and Start menu shortcut "YGOMath"
    python tools\\install.py --check    only say whether they are there (changes nothing)
    python tools\\install.py --remove   take the shortcuts away again (never the data)

The shortcut runs  pythonw launch.pyw  from this project folder: no black window, the server starts in the
background and the page opens in the browser. A second Start menu shortcut, "Stop YGOMath", turns it off.
The icon (the owner's card-art icon from data\\brand, else a gold Y drawn here) is saved as
data\\ygomath-<fingerprint>.ico: a new picture gets a new file name, because Windows keeps showing the picture
it remembers for a file name it has seen before (Pot of Greed stayed the old Y on the Desktop, 2026-12-03).

Pattern: Yugioh_NewsBot's tools\\install.py and tools\\make_shortcut.py. Unlike the News Bot nothing runs on a
schedule, so the code is not copied to a per-user install folder: the shortcut points at this folder.
"""
import argparse
import hashlib
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "YGOMath"
STOP_NAME = "Stop YGOMath"
DATA = ROOT / "data"
ICON = DATA / "ygomath.ico"            # older name, removed when the shortcuts are made again

# One PowerShell script for every job. Paths arrive in environment variables, never pasted into the script text.
PS = r"""
$ErrorActionPreference = 'Stop'
$desk = [Environment]::GetFolderPath('Desktop')
$menu = Join-Path ([Environment]::GetFolderPath('Programs')) $env:YGO_NAME
$main = Join-Path $desk ($env:YGO_NAME + '.lnk')
$menuMain = Join-Path $menu ($env:YGO_NAME + '.lnk')
$menuStop = Join-Path $menu ($env:YGO_STOP + '.lnk')
function Make-Link($path, $arguments, $description) {
    $s = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
    $s.TargetPath = $env:YGO_PYTHONW
    $s.Arguments = $arguments
    $s.WorkingDirectory = $env:YGO_ROOT
    $s.IconLocation = $env:YGO_ICON
    $s.Description = $description
    $s.Save()
}
if ($env:YGO_JOB -eq 'make') {
    New-Item -ItemType Directory -Force $menu | Out-Null
    $launch = '"' + (Join-Path $env:YGO_ROOT 'launch.pyw') + '"'
    Make-Link $main $launch 'Open YGOMath, the rip profit calculator'
    Make-Link $menuMain $launch 'Open YGOMath, the rip profit calculator'
    Make-Link $menuStop ($launch + ' --stop') 'Turn YGOMath off (everything is saved)'
}
if ($env:YGO_JOB -eq 'remove') {
    foreach ($p in @($main, $menuMain, $menuStop)) { if (Test-Path -LiteralPath $p) { Remove-Item -LiteralPath $p -Force } }
    if ((Test-Path -LiteralPath $menu) -and -not (Get-ChildItem -LiteralPath $menu -Force)) { Remove-Item -LiteralPath $menu -Force }
}
'desktop=' + [int](Test-Path -LiteralPath $main)
'start_menu=' + [int](Test-Path -LiteralPath $menuMain)
'stop=' + [int](Test-Path -LiteralPath $menuStop)
"""


def pythonw() -> Path:
    exe = Path(sys.executable)
    w = exe.with_name("pythonw.exe")
    return w if w.exists() else exe


def icon_bytes(size: int = 48) -> bytes:
    """A small .ico: a dark rounded square with a gold Y. 32-bit picture, drawn pixel by pixel."""
    dark, gold, clear = (0x2B, 0x1F, 0x1B, 0xFF), (0x3C, 0xB4, 0xF2, 0xFF), (0, 0, 0, 0)      # blue, green, red, alpha
    radius, mid, stroke = size // 6, (size - 1) / 2, size / 12

    def inside(x, y):
        cx = min(max(x, radius), size - 1 - radius)
        cy = min(max(y, radius), size - 1 - radius)
        return (x - cx) ** 2 + (y - cy) ** 2 <= radius ** 2

    def on_y(x, y):
        top, fork, bottom = size * 0.2, size * 0.52, size * 0.82
        if fork <= y <= bottom:
            return abs(x - mid) <= stroke
        if top <= y < fork:
            reach = (fork - y) / (fork - top) * size * 0.27          # the two arms open towards the top
            return abs(abs(x - mid) - reach) <= stroke
        return False

    rows = []
    for y in range(size - 1, -1, -1):                                 # a .ico picture is stored bottom row first
        rows.append(b"".join(bytes(gold if on_y(x, y) else dark) if inside(x, y) else bytes(clear) for x in range(size)))
    pixels = b"".join(rows)
    mask = b"\x00" * (((size + 31) // 32) * 4 * size)
    header = struct.pack("<IiiHHIIiiII", 40, size, size * 2, 1, 32, 0, len(pixels) + len(mask), 0, 0, 0, 0)
    image = header + pixels + mask
    return struct.pack("<HHH", 0, 1, 1) + struct.pack("<BBBBHHII", size, size, 0, 0, 1, 32, len(image), 22) + image


def icon_files():
    return sorted(DATA.glob("ygomath*.ico"))


def save_icon() -> Path:
    """The icon file the shortcuts use, named after its picture; older icon files go."""
    brand = DATA / "brand" / "ygomath.ico"      # made by tools/make_icons.py --art
    data = brand.read_bytes() if brand.is_file() else icon_bytes()
    path = DATA / ("ygomath-%s.ico" % hashlib.sha256(data).hexdigest()[:8])
    DATA.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    for old in icon_files():
        if old != path:
            try:
                old.unlink()
            except OSError:
                pass
    return path


def powershell(job: str, icon: Path = ICON) -> dict:
    env = dict(os.environ, YGO_JOB=job, YGO_NAME=NAME, YGO_STOP=STOP_NAME, YGO_ROOT=str(ROOT), YGO_ICON=str(icon),
               YGO_PYTHONW=str(pythonw()))
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    r = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command", PS], env=env, capture_output=True, text=True,
                       creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    if r.returncode != 0:
        raise SystemExit("Windows could not do it: %s" % (r.stderr.strip() or r.stdout.strip()))
    return {k: v == "1" for k, _, v in (line.strip().partition("=") for line in r.stdout.splitlines()) if k}


def report(found: dict) -> None:
    print("Shortcuts: Desktop %s, Start menu %s." % ("yes" if found.get("desktop") else "no",
                                                    "yes" if found.get("start_menu") else "no"))


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Make, check or remove the YGOMath shortcuts (current user, no admin).")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--check", action="store_true", help="only say whether the shortcuts are there")
    g.add_argument("--remove", action="store_true", help="remove the shortcuts (never the data)")
    a = ap.parse_args(argv)
    if a.check:
        found = powershell("check")
        report(found)
        return 0 if found.get("desktop") and found.get("start_menu") else 1
    if a.remove:
        report(powershell("remove"))
        for old in icon_files():
            try:
                old.unlink()
            except OSError:
                pass
        print("Removed. Your batches, sessions and prices in the data folder are kept.")
        return 0
    if not (ROOT / "launch.pyw").exists():
        raise SystemExit("launch.pyw is missing from %s." % ROOT)
    found = powershell("make", save_icon())
    report(found)
    if not (found.get("desktop") and found.get("start_menu")):
        print("Something is missing: run this again, or tell Claude what the line above says.")
        return 1
    print('Done. Double-click "YGOMath" on the Desktop. "Stop YGOMath" in the Start menu turns it off.')
    print("If this project folder is ever moved, run this again so the shortcuts point at the new place.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
