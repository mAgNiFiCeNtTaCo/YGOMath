"""One-time setup so the iPhone can open YGOMath as a secure (https) home-screen app.

    python tools\\phone_setup.py           print the line to paste (it asks Windows for admin, you click Yes)
    python tools\\phone_setup.py --check   only say whether the setup is in place (changes nothing)

What the setup does (tools\\phone_setup.ps1): `tailscale serve --bg --https=5481 http://127.0.0.1:5481`, so
https://<this PC>.<tailnet>.ts.net:5481/ reaches YGOMath's phone listener, only from your own Tailscale devices, and
it removes the old "YGOMath phone page" firewall rules of the earlier plain-http phone page. This script itself runs
nothing as admin. Run it after YGOMath has been restarted with the new version (the old one held port 5481 on the
Tailscale address, which the setup now needs for Tailscale's own https).
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from ygomath import server  # noqa: E402

SCRIPT = ROOT / "tools" / "phone_setup.ps1"


def check():
    dns = server.tailscale_dns_name()
    if not dns:
        print("Tailscale is off or not installed on this PC, so there is nothing to check.")
        return 1
    served = server.tailscale_serving(dns, server.PHONE_PORT)
    if served:
        print("Phone setup OK: https://%s:%d/ goes to YGOMath (your Tailscale devices only)." % (dns, server.PHONE_PORT))
        return 0
    print("The phone setup is not in place yet. Run  python tools\\phone_setup.py  for the line to paste.")
    return 1


def main(argv):
    if "--check" in argv:
        return check()
    print("Paste this line into any PowerShell window. Windows asks for permission: click Yes.\n")
    print("Start-Process powershell -Verb RunAs -ArgumentList '-NoProfile','-ExecutionPolicy','Bypass','-File',"
          "'\"%s\"'" % SCRIPT)
    print("\nAfterwards  python tools\\phone_setup.py --check  says whether it worked.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
