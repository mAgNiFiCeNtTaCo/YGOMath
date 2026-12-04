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
2. For the phone (once, after YGOMath is running): `python tools\phone_setup.py` prints one line. Paste it into
   PowerShell and click Yes on the Windows box. It asks Tailscale to put a secure https address in front of the
   phone page (`tailscale serve`, only your own Tailscale devices can open it). `--check` says whether it worked.

## Run
- Double-click **YGOMath** on the Desktop. The program starts in the background and opens
  http://127.0.0.1:5480/ in a window of its own (Microsoft Edge's app mode).
- Phone: with Tailscale on, open the https address shown on the Settings tab in Safari, type the PIN shown there,
  then Share > **Add to Home Screen**. From then on YGOMath opens like an app: full screen, its own icon.
- Stop it: Start menu, **Stop YGOMath** (or `pythonw launch.pyw --stop`). After an update:
  `pythonw launch.pyw --restart`.
- By hand, with a console: `python -m ygomath.server` (`--port`, `--phone-port`, `--no-phone`, `--data`).

## Where things are
- `ygomath/calc.py`: all the maths (fees, pull model, every format, the 10,000-run simulation). Money is whole
  cents everywhere.
- `ygomath/server.py`, `db.py`, `prices.py`, `pullrates.py`: the server, the database, prices, pull rates.
- `ygomath/defaults.json`: fee defaults, each with its source and the date it was read.
  `ygomath/pull_rates.json`: pull rates per set, each with its source.
- `web/`: the page and the home-screen app files (`manifest.webmanifest`, `sw.js`, icons drawn by
  `tools/make_icons.py`). `data/` (not shared): the database `ygomath.db`, the phone PIN `phone.json`, the log,
  and `art/` (card pictures).
- Card art: the chase cards and booster picture of each set come from YGOPRODeck (https://ygoprodeck.com,
  thanks to them), downloaded once to `data/art/` and shown from there. The card art belongs to Konami; it stays
  on this PC and is never part of this repository.
- Prices come from TCGCSV (a free daily copy of TCGplayer's prices; https://tcgcsv.com, thanks to its maker) and,
  read-only, from the Yugioh_NewsBot price database on this PC.

## Tests
`python -m unittest discover -s tests` (no internet needed). Results: [TEST_RESULTS.md](TEST_RESULTS.md).
