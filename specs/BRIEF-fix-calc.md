# Fix brief: maths review findings (station "Fix: Calc")

You are a senior developer with a strong grasp of probability. Folder `D:\ClaudeProjects\YGOMath`. Read
`D:\ClaudeProjects\CLAUDE.md`, `CONTRACT.md` §1, `specs/REPORT-calc.md`, then `specs/VERDICT-calc.md` (the judge's
ranked findings) and the three reviews it merges (`specs/REVIEW-correctness.md`, `REVIEW-probability.md`,
`REVIEW-tests.md`, with exact lines, probe inputs and the 32 named mutants).

Fix every finding in VERDICT-calc.md, in `ygomath/calc.py` and `tests/test_calc.py`:
1. Cap "open more packs": a hard limit on packs opened per show (e.g. MAX_PACKS for the whole show including
   extra packs) and a plain-words ValidationError or a warning + stop when the inputs would exceed it; a request
   must never run longer than a few seconds. Test it with the judge's input (manual_per_pack 0.001, runs 50).
2. Packs-per-run stats must include the run cut off by running out (report it separately too, e.g.
   `cut_off_runs_mean`), so "average packs opened per run" is right on a one-box rip (judge's re-run: true 12).
3. Manual chance: the same 0-or-1 guard as the data path; reject chances so small the maths breaks (e.g. below
   1e-6, with a message like "That chance is too small to work with: type at least 0.0001%"), never a crash.
4. Live refunds: the refund event takes an optional `"new_buyer": bool` (default false). When true, take off the
   buyer's shipping + its tax share and the lost processing fee exactly as the simulation does. Also make the
   page offer it: in `web/app.js`, add a "New buyer (first purchase)" toggle to the Refund sheet that sends
   `new_buyer` (a small, careful change; keep everything else in app.js as is). Server stores events as given:
   check `ygomath/server.py` passes the field through; if it filters fields, add it there (minimal edit).
5. Break-even: return the LOWEST price with mean profit >= 0 (after bisection, step down while the price below
   still breaks even, or scan the last few cents). Test with cost 221 -> 301.
6. Tests: add tests that kill the surviving mutants listed in REVIEW-tests.md (each new test names the mutant it
   kills in a comment), including an exact independent check of the simulation money (not via the shared
   `_exact_simple` tables), open-more money, rtyh_per_pack pack_max and target_hits, runs_per_buyer,
   seller_keeps_value_cents, break-even with refunds and cancellations, the risk card (p10 vs p50, zero profit is
   not a loss, p95, 2x numbers), and fixed hits outnumbering packs.
7. One foil slot (core, Maze, 60-card sets, i.e. sets where the hit rarities all come from the one foil slot):
   chance hits go only into packs that hold no fixed hit, with the per-pack chance scaled so the average stays
   the stated rate (p' = p * n / (n - k)); sets with several upgrade slots (Rarity Collection) stay independent, so
   two hits in one pack still happen there. Update the docstring and `test_two_tiers_combine`, and keep a test for
   two hits in one pack on a multi-slot set.

Keep the public API in CONTRACT.md §1 (additions are fine; list them). Run the WHOLE suite
`python -m unittest discover -s tests` until green (server tests call calc too). Re-run the judge's probes from
VERDICT-calc.md and paste the new outputs. Measure timings again (case of 288 packs, 10,000 shows).
Write `specs/FIX-calc.md`: each finding -> what changed -> proof (test name / probe output).

When done, run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
