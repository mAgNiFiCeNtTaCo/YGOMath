# Finish brief: server report + live check (station "Finish: Server")

The first Server station built everything in `ygomath/` (server, db, prices, pullrates, paths), `launch.pyw`,
`tools/` and its tests, then stopped on an API error before writing its report. Folder `D:\ClaudeProjects\YGOMath`.
Read `D:\ClaudeProjects\CLAUDE.md` (never open secret files; `data/phone.json` holds a PIN), `CONTRACT.md` §2 and
`specs/BRIEF-build-server.md` (the original brief), `specs/REPORT-calc.md` and `specs/REPORT-ui.md` (what the other
stations built and the contract additions they made).

A "Fix: Calc" station is editing `ygomath/calc.py`, `tests/test_calc.py` and one small part of `web/app.js` right now.
Don't touch those. You own the Server files listed in CONTRACT.md.

Do:
1. Check the server against CONTRACT.md §2 endpoint by endpoint and against the brief's items 1-6; finish anything
   missing. In particular:
   - Starting price guesses: when the user leaves sale prices empty, does the server pass market-based guesses to
     calc (100/130/150% of TCGCSV box market / packs per box, or the tuned prices from History when there are 5+
     real sales), or does calc fall back to 130% of COST? Market-based is what PLAN.md says; implement it if
     missing, and make the result's warning say which basis was used and the price date.
   - Every session stores its fees snapshot; CSV export works; offline price fallback shows dates.
   - Events are stored as given (the refund event gains an optional `new_buyer` field; don't drop unknown fields).
2. Run the ONE live TCGCSV check from the original brief (Beyond the Brave, group 24815; TCGCSV rules: custom
   User-Agent, last-updated.txt first, 100 ms between requests), and one read-only read of NewsBot's
   `newsbot.db` for BETB singles. Record results (prices + dates), never anything from secret files.
3. `python -m unittest discover -s tests` green (re-run at the end; calc may be changing under you, so if a calc
   test fails, say so rather than editing calc).
4. Write `specs/REPORT-server.md`: what is built, endpoints, data folder layout, the price basis, the live check,
   test output, assumptions, contract differences. Do not run `tools/install.py`; don't leave a server running.

When done, run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
