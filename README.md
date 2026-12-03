# YGOMath

A rip-profit calculator for selling Yu-Gi-Oh! packs on Whatnot. Enter what the product cost, pick a format
(single packs, rip til you hit, pack or type breaks, giveaways) and see the expected profit after Whatnot's fees,
its range, the chance of a loss and the break-even price. Live mode on the phone tracks a real show against the
estimate; History keeps every show.

How to use it: [HOW_TO_USE.md](HOW_TO_USE.md). Where the fees, pull rates and prices come from:
[RESEARCH.md](RESEARCH.md).

## Install
Needs only Python 3.14 (already on this PC). Nothing else is installed.

1. Make the shortcuts (Desktop and Start menu "YGOMath", plus "Stop YGOMath"):
   `python tools\install.py`
2. For the phone (once): `python tools\phone_firewall.py` prints one command. Run it in PowerShell as
   administrator (Start menu, type PowerShell, right-click, Run as administrator, paste, Enter). It lets only
   Tailscale devices reach port 5481.

## Run
- Double-click **YGOMath** on the Desktop. The program starts in the background (no window) and opens
  http://127.0.0.1:5480/ in the browser.
- Phone: with Tailscale on, open the address shown on the Settings tab and type the PIN shown there.
- Stop it: Start menu, **Stop YGOMath** (or `pythonw launch.pyw --stop`). After an update:
  `pythonw launch.pyw --restart`.
- By hand, with a console: `python -m ygomath.server` (`--port`, `--phone-port`, `--no-phone`, `--data`).

## Where things are
- `ygomath/calc.py`: all the maths (fees, pull model, every format, the 10,000-run simulation). Money is whole
  cents everywhere.
- `ygomath/server.py`, `db.py`, `prices.py`, `pullrates.py`: the server, the database, prices, pull rates.
- `ygomath/defaults.json`: fee defaults, each with its source and the date it was read.
  `ygomath/pull_rates.json`: pull rates per set, each with its source.
- `web/`: the page. `data/` (not shared): the database `ygomath.db`, the phone PIN `phone.json`, the log.
- Prices come from TCGCSV (a free daily copy of TCGplayer's prices; https://tcgcsv.com, thanks to its maker) and,
  read-only, from the Yugioh_NewsBot price database on this PC.

## Tests
`python -m unittest discover -s tests` (no internet needed). Results: [TEST_RESULTS.md](TEST_RESULTS.md).
