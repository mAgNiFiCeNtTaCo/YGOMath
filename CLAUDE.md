# YGOMath

Rip profit calculator for the owner's Yu-Gi-Oh! Whatnot streams: product cost in, every allowed rip format out as
expected profit, range, chance of a loss and break-even after Whatnot's fees; Live mode on the iPhone during a
stream; History of real against predicted. The owner is not a programmer: explain in plain words, finish end to end.

## Read first
- `PROGRESS.md` (log + where it stands), `WORKFLOW.md` (who built what). `WORKFLOW.html` is the picture of how the
  project was built, drawn from `workflow.json` by `_brain/workflow.py` on each /save-progress: edit the JSON, never
  the HTML.
- `CONTRACT.md` (file layout, integer cents, basis points, API, result shape), `PLAN.md` (what the owner approved),
  `RESEARCH.md` (every fee, pull rate and price source with URL and date), `HOW_TO_USE.md`, `README.md`.
- `specs/`: briefs, station reports, review verdicts and fixes (VERDICT-calc, FIX-calc, RECHECK-*).

## Layout
- `ygomath/calc.py`: ALL maths (fees per order, hit model, every format, Monte Carlo, break-even, live summary).
- `ygomath/server.py` (API + phone listener), `db.py` (SQLite), `prices.py` (TCGCSV + NewsBot read-only),
  `pullrates.py` + `pull_rates.json` (21 products), `defaults.json` (fees with source + date), `paths.py`,
  `addons.py` (the hook for local add-ons: screens kept on this PC only in the gitignored `private/<name>/`
  folder: routes, page files at `/addons/<name>/`, tests run by `tests/test_addons.py`; read `private/*/README.md`),
  `history.py` (TCGCSV monthly price archives -> box price per set, for Hold or sell; the maths is `calc.learn_hold`
  / `calc.hold_advice`; the format finder is `calc.find_formats`).
- `web/`: the page (vanilla JS, no libraries); `mock.js` = canned answers for `?mock=1`. Screens: Home, Inventory, Plan,
  Compare, Live, Pulls (cards already ripped: `calc.pulls_value`, table `pulls`; sold cards `pull_sales`, schema 3;
  compared with what you paid: `calc.pulls_compare`), Surprise (price a Surprise Set from item costs:
  `calc.surprise_set`, builder `calc.surprise_mix`, saved as setting `surprise`; wheels stay greyed out), Party (a Party
  Purchase's tiers of rewards against what they cost: `calc.party_plan`, `calc.party_suggest`, setting `party`; "Send to the stream" posts the rewards to the owner's stream overlay on 127.0.0.1:7790, `server.party_send`), History, Settings, Help.
  Millennium Vault navigation and the tour live in app.js. Theme variables in theme.css also style login and offline.
  Bump the shell version in sw.js and match the versioned CSS/JS URLs there and in index.html on page changes.
  Run unit, browser and portable tests separately because the test ports overlap.
- `launch.pyw` (no-window start/stop), `tools/install.py` (shortcuts), `tools/phone_setup.py` (+ `.ps1`: one-time admin
  `tailscale serve --https=5481`; `--check`), `tools/make_icons.py` (drawn icons into web/, needs Pillow, dev only; `--art <jpg>` makes the owner's icons from card art into `data/brand/`, which the server serves instead), `tools/logo_art.py` + `tools/paint_logo.py` (logo candidates into gitignored `specs/logo/`), `tools/build_pull_rates.py` (research JSON -> `ygomath/pull_rates.json`), `tools/build_portable.py` (the download:
  `dist/YGOMath-<version>.zip` with python.org's signed embeddable Python; checks nothing personal is inside, then tests
  the unpacked copy; `build/` and `dist/` are gitignored; version in `ygomath/__init__.py`).
- `data/` (not shared): `ygomath.db`, `phone.json` (PIN), `server.log`, `ygomath.ico`, `art/` (card art cache), `brand/` (Pot of Greed app icons, from card art), `history/` (`archives/` one TCGCSV `.ppmd.7z` a month since
  2024-02-08, never downloaded twice; `history.db`).
- `research/` full research notes; `tests/` unit tests + `e2e_check.py`.

## Commands
- Start / stop: Desktop "YGOMath" (or `pythonw launch.pyw`), Start menu "Stop YGOMath" (`pythonw launch.pyw --stop`),
  after code changes `pythonw launch.pyw --restart` (ask the owner first: it may be in use on a stream).
- Tests: `python -m unittest discover -s tests` (323 on this PC with its local add-on, 311 in a download copy, no internet); `python tests\e2e_check.py` (real server on port
  5487, throwaway data folder, screenshots to `specs/shots/e2e-*.png`).
- PC http://127.0.0.1:5480/, phone at https://<MagicDNS name>:5481/ through `tailscale serve` (listener on 127.0.0.1:5481). Test ports 5482-5489.

## Rules
- Money is integer cents, rates integer basis points, everywhere; maths only in `calc.py`, the page shows what the
  API returns. Every result shows its range and chance of a loss; never "guaranteed profit".
- Never open or print `data/phone.json` (the PIN). NewsBot's database is opened read-only (`?mode=ro`), nothing else
  in its data folder. Never log in to or automate the owner's Whatnot account.
- TCGCSV rules: custom User-Agent, check `last-updated.txt` first, 100 ms between requests, once a day per set.
- Every fee, pull rate and price default needs a cited source and date (RESEARCH.md); unknowns say "not confirmed".
- Patch scripts: write files as bytes (or `newline=""`): `Path.write_text` on Windows turned LF files into CRLF.
- Artwork preference (owner, 2026-12-13). For Yu-Gi-Oh! projects, use official artwork or original fan art of
  established characters. Use the official card art available here for banners and empty states. Avoid geometric
  emblems and generic placeholder drawings. Keep ordinary icons for controls. Only show matching cards as product art.
- Art source (owner, 2026-12-24, every project): imagery, backdrops and animated scenes use the official art in
  `D:\ClaudeProjects\Whatnot_Borders\data\arena\art` and `...\data\arena\cards` as the source or reference; pick the
  best fitting cards unless the owner names them, and say which were used. No paid generation (fal, Runway) before
  the owner has seen a free local mock and said yes (the last paid backdrops were not liked and not refundable).
- Who makes art (owner, 2026-12-25): artwork, imagery and animation are made by the Codex window (GPT-6.3-Astra)
  from a written brief; Claude does logic, the brief, review, tests and saving. One Codex window per project.
- Konami card art (art cache, `data/brand` icons, `specs/logo/`) never goes in the public repo: check `git status` before committing.
- Nothing from `private/` goes public (the owner's choice, 2026-12-24): never commit it, never put it in the zip,
  never name what it holds in a public file (README, HOW_TO_USE, PROGRESS, CONTRACT, code, tests). Shared files only
  get general hooks. An add-on never imports `ygomath.server` (started with -m it is `__main__`): use `handler.kit`.
- Pack battles, hit-or-refund and wheel games stay greyed out (Whatnot's Gambling and Card Breaks policies).

## On /save-progress
- If anything in `ygomath/`, `web/`, `launch.pyw` or the shipped tools changed since the last zip, bump the version in
  `ygomath/__init__.py` and run `python tools\build_portable.py`. Publishing a GitHub release stays the owner's call.

## Gotchas
- Each fee is rounded on its own, so the seller's take can drop a cent when the price rises: break-even scans down
  after bisection. Don't "simplify" it back to plain bisection.
- Rip and sell singles: counts come from `calc.case_table` (owner's `case_hits` rows, then research rows whose name matches a priced rarity, then the foil slot's rest as Super Rares); research slot names like 'Ultra-slot upgrade' never match a priced rarity. Break-even is a share of market, not a price.
- Core sets: Secrets/Ultras are k per box placed in random packs (one foil slot), Starlight a per-pack chance;
  Rarity Collection odds are official per-slot chances and stay independent.
- Per-show pack limit is 2 x the stock limit (10,000), so open-more can finish a full stock's last run.
- After changing how a default is chosen (server) re-read the help lines in `calc.format_specs()`: they drifted once.
- Briefs passed with nodeterm `--prompt-file` are cut at the first double quote: keep quotes out of briefs.
- Hold or sell matches sets by kind (core / special) only: set age and recent trend were tested on the history and
  did worse than a coin toss. Judge any new feature with the walk-forward check (`calc._walk_forward`), never a
  leave-one-set-out check: market-wide swings make that one look better than it is.
- py7zr loads the Cryptodome package at import even for plain archives; `history.load_py7zr` puts stand-ins in its
  place (nothing is installed). The portable zip has no py7zr: its Hold card says so.
- Never `sed -i` a CRLF file here: Git Bash's sed rewrote all of calc.py to LF (2026-12-03), and sw.js again
  (2026-12-04). Use a Python byte replace.
- CSS class names are global: `.pull-card` is Plan's chase-cards box; the Pulls tab's card buttons are `.pick-card`.
  Grep a new class name in web/ before using it.
