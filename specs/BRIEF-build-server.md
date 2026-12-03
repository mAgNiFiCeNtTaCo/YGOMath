# Build brief: server + data (station "Server")

You are a senior developer building the server side of YGOMath, a Whatnot rip-profit calculator for a
Yu-Gi-Oh! seller who is not a programmer. Working folder: `D:\ClaudeProjects\YGOMath` (shared with two other
stations working at the same time; touch ONLY your files).

Read first: `D:\ClaudeProjects\CLAUDE.md` (rules: never open secret files; never change other projects),
`PLAN.md`, `CONTRACT.md` (section 2 is your spec; section 1 shows the calc functions you call), `RESEARCH.md` §4,
`research/prices.md` (Part B lists the exact NewsBot files/functions worth copying),
`D:\ClaudeProjects\_brain\INDEX.md` "Shared lessons" lines about servers, Tailscale, phones and IndexedDB.

Your files: see CONTRACT.md "File ownership" (Server row).

Do:
1. `ygomath/pull_rates.json`: built from `research/pull_rates.json` (keep sources + confirmed flags; add
   `packs_per_box` etc.). `ygomath/pullrates.py` loads it + user overrides from the DB.
2. `ygomath/paths.py`, `ygomath/db.py` (SQLite, schema in code, migrations safe for a second start: take the port
   BEFORE touching the database, per the shared lesson), `ygomath/prices.py` (TCGCSV fetch per CONTRACT §2, sealed
   box/pack prices; NewsBot `newsbot.db` read-only for singles: `%LOCALAPPDATA%\Yugioh_NewsBot\data\newsbot.db`
   only, opened with `file:...?mode=ro`, nothing else in that folder; offline fallback with dates; manual prices).
   The user approved reading NewsBot's database read-only on 2026-12-03.
3. `ygomath/server.py`: every endpoint in CONTRACT §2, static files from `web/`, phone listener on the Tailscale
   address with PIN (copy NewsBot's pattern, credit it in a comment), JSON errors in plain words. Each session
   stores the fees snapshot it started with. CSV export of a session (events + summary).
   `ygomath/calc.py` is being written right now by the Calc station: import it, but don't edit it. Until it exists
   you may test with a tiny stand-in inside your tests only. At the end, if `calc.py` exists, run your API tests
   against the real one and report mismatches with the contract.
4. `launch.pyw` (no console window, log to `data/server.log`, opens the browser), `tools/install.py`
   (Desktop + Start menu shortcut "YGOMath"; DON'T run it, the orchestrator decides), `tools/phone_firewall.py`
   (prints the admin command only).
5. Tests: `tests/test_db.py`, `tests/test_prices.py` (fixtures, NO network in tests), `tests/test_server.py`
   (real HTTP on ports 5482-5489). `python -m unittest discover -s tests -v`.
6. Do not start a long-running server and leave it running. Do not run install.py. No network calls except, once at
   the end, ONE live TCGCSV check of a single set (Beyond the Brave, group 24815) to prove the fetch works,
   following TCGCSV's rules.
7. `specs/REPORT-server.md`: what you built, test output, the live check result, assumptions, contract issues.

When done and tests pass, run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
