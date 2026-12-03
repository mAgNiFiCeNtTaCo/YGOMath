# Build brief: the maths module (station "Calc")

You are a senior developer with a strong grasp of probability, building the maths core of YGOMath, a Whatnot
rip-profit calculator for a Yu-Gi-Oh! seller who is not a programmer. Working folder:
`D:\ClaudeProjects\YGOMath` (shared with two other stations working at the same time; touch ONLY your files).

Read first, in this order: `D:\ClaudeProjects\CLAUDE.md` (rules), `PLAN.md` (what the user approved),
`CONTRACT.md` (section 1 is your spec, exact names and shapes), `RESEARCH.md` (fees + pull rates, with sources),
`research/pull_rates.json` (the data shape your hit model reads).

Your files (CONTRACT.md "File ownership"): `ygomath/calc.py`, `ygomath/defaults.json`, `tests/test_calc.py`,
`specs/REPORT-calc.md`. The Server station owns `ygomath/__init__.py`; if it doesn't exist yet when you need it,
create it empty (that's fine, say so in your report).

Do:
1. `ygomath/defaults.json`: fee defaults from RESEARCH.md §1, each with `source` URL and `read_on` "2026-12-02",
   plus the labelled price-guess defaults (pack sold live = 100/130/150% of box market / packs per box, label:
   "Starting guess from sports and Pokemon break guides, not Yu-Gi-Oh data. Replace it with your own Whatnot
   history."), and the three hit tiers (Ultra and up / Secret and up / chase only) as rarity name lists.
2. `ygomath/calc.py` exactly per CONTRACT.md §1: integer cents, bps rates, per-order fee rounding, combined orders,
   batch cost, validation with plain-words messages, hit model (per-box placement without replacement + per-pack
   chances, several hits in one pack possible), every format incl. the not-allowed ones (rule quotes), Monte
   Carlo (10,000 runs, `random.Random(seed)`, seed 20261202), exact values, break-even by bisection, compare,
   live_summary, tune_prices. Keep it fast: a 12-box case of rip-til-you-hit x 10,000 runs should finish in a few
   seconds on this PC (measure and report). No NaN/Infinity ever (guard divisions; test it).
3. `tests/test_calc.py` with the hand-worked examples listed in CONTRACT.md §1.8, arithmetic in comments. State
   the Monte Carlo tolerance you use and why (e.g. 3 standard errors of the mean). Run
   `python -m unittest tests.test_calc -v` until green.
4. `specs/REPORT-calc.md`: what you built, the test output (counts), timings, every assumption you had to make,
   anything in CONTRACT.md you found wrong.

Do not write the server or the page. Do not change CONTRACT.md (note issues in your report).
When you are done and the tests pass, run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
