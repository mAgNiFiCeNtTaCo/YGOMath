"""Windows Firewall and the YGOMath phone page (port 5481, Tailscale only).

    python tools\\phone_firewall.py           print the command that adds the rules (this script runs nothing as admin)
    python tools\\phone_firewall.py --check   only say whether the rules are there (changes nothing)
    python tools\\phone_firewall.py --remove  print the command that takes the rules away

Why: the first time the phone connects, Windows may block it or show an "allow access?" popup. Two rules, one for
python.exe and one for pythonw.exe (the shortcut uses pythonw), both named "YGOMath phone page": inbound TCP 5481,
only from Tailscale addresses (100.64.0.0/10) and only on the Tailscale adapter. Nothing on your Wi-Fi or the
internet can reach it.

Adding a firewall rule needs administrator permission, so YOU run the printed command: open the Start menu, type
PowerShell, right-click "Windows PowerShell", choose "Run as administrator", paste, press Enter.

Pattern: Yugioh_NewsBot's tools\\phone_firewall.py (that one starts the admin prompt itself; this one only prints).
"""
import json
import os
import subprocess
import sys
from pathlib import Path

NAME = "YGOMath phone page"
PORT = 5481
PROGRAMS = [Path(sys.executable).with_name("python.exe"), Path(sys.executable).with_name("pythonw.exe")]


def remove_command() -> str:
    return "Remove-NetFirewallRule -DisplayName '%s' -ErrorAction SilentlyContinue" % NAME


def add_command() -> str:
    lines = [remove_command()]                       # renew: no duplicates when it is run twice
    for exe in PROGRAMS:
        lines.append("New-NetFirewallRule -DisplayName '%s' -Description 'Phone page of YGOMath (ygomath.server). "
                     "Tailscale only.' -Direction Inbound -Action Allow -Protocol TCP -LocalPort %d "
                     "-RemoteAddress 100.64.0.0/10 -InterfaceAlias 'Tailscale' -Program '%s' | Out-Null"
                     % (NAME, PORT, str(exe).replace("'", "''")))
    return "; ".join(lines)


def rules() -> list:
    """The rules that exist now. Reading them needs no administrator permission."""
    exe = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "WindowsPowerShell", "v1.0", "powershell.exe")
    out = subprocess.run([exe, "-NoProfile", "-NonInteractive", "-Command",
                          "Get-NetFirewallRule -DisplayName '%s' -ErrorAction SilentlyContinue | ForEach-Object { "
                          "$a = $_ | Get-NetFirewallApplicationFilter; $p = $_ | Get-NetFirewallPortFilter; "
                          "$r = $_ | Get-NetFirewallAddressFilter; $i = $_ | Get-NetFirewallInterfaceFilter; "
                          "[pscustomobject]@{program=$a.Program; port=[string]$p.LocalPort; remote=[string]$r.RemoteAddress; "
                          "iface=[string]$i.InterfaceAlias; enabled=[string]$_.Enabled; action=[string]$_.Action; "
                          "direction=[string]$_.Direction} } | ConvertTo-Json -Compress" % NAME],
                         capture_output=True, text=True).stdout.strip()
    if not out:
        return []
    try:
        data = json.loads(out)
    except ValueError:
        return []
    return data if isinstance(data, list) else [data]


def ok(found: list) -> bool:
    want = {str(p).lower() for p in PROGRAMS}
    have = {str(r.get("program", "")).lower() for r in found
            if r.get("port") == str(PORT) and r.get("enabled") == "True" and r.get("action") == "Allow"
            and r.get("direction") == "Inbound" and r.get("iface") == "Tailscale"
            and str(r.get("remote", "")).startswith("100.64.0.0")}
    return want <= have


def main() -> int:
    args = sys.argv[1:]
    if "--check" in args:
        found = rules()
        for r in found:
            print("  rule: %s  port %s  from %s  on %s  %s" % (r.get("program"), r.get("port"), r.get("remote"),
                                                               r.get("iface"), r.get("action")))
        if ok(found):
            print("Firewall OK: your phone can reach YGOMath over Tailscale (port %d)." % PORT)
            return 0
        print("The firewall rules are missing. Run  python tools\\phone_firewall.py  to see the command that adds them.")
        return 1
    if "--remove" in args:
        print("To take the rules away, paste this into a PowerShell window opened with \"Run as administrator\":\n")
        print(remove_command())
        return 0
    print("This script changes nothing. To let your phone reach YGOMath (port %d, Tailscale only), paste this one line" % PORT)
    print("into a PowerShell window opened with \"Run as administrator\" (Start menu, type PowerShell, right-click it):\n")
    print(add_command())
    print("\nAfterwards  python tools\\phone_firewall.py --check  says whether it worked.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
