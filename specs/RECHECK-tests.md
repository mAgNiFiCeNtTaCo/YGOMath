# Re-check, tests lens: "Fix: Calc" (`specs/FIX-calc.md`), 2026-12-03

Question: do the new tests prove what they claim, and do they cover the paths the fixes added?
Nothing in the project was changed. All mutants ran on a scratch copy in
`C:\Users\RUBENN~1\AppData\Local\Temp\claude\s\186346495971\scratchpad\mut`.

## What holds up
- **Tests:** `python -m unittest discover -s tests` → `Ran 177 tests ... OK`. That is one more than the fix
  report's 176; the extra one is the Server station's `test_refund_of_a_first_order_through_the_real_maths`.
- **The 32 mutants from REVIEW-tests.md plus the fixer's 10:** I re-ran the fixer's harness on my own copy:
  **42 mutants, 0 survived, none skipped** (M29 was a placeholder in the reviewer's list and never ran). Each
  of the 19 that used to survive is now caught by the test that FIX-calc.md names.
- **The verdict's probes, re-run (`my_probes.py`):**
  - F1, open more with 0.001 and 50 runs: refused at once, field `runs`.
  - F2, one box at 1 in 12: `avg_packs_per_run` 11.94 (was 7.15).
  - F3, chances of 1e-17, 1e-310 and 9.99e-7: a field message in both formats, no crash.
  - F4, live refund to a new buyer: -511, the same as the simulation's 511.
  - F5, cost 221: break-even 301.
  - F7, "Secret and up" per pack: 0.09625.
- **Break-even brute force:**
  - REVIEW-correctness probe 2 in full (`be_full.py`: cost 50-2,999, 1 and 24 packs per buyer): 0 of 5,900 wrong.
    It was 11.
  - Random-price and refund shows (`be_probe.py`, single packs and per pack): 0 of 480 wrong.
  - Fixed-order shows with refunds and cancellations (`mx_probe.py X7`): 0 of 20,992 wrong.

## Findings

### 1. The packs-per-run fix (finding 2) is tested only for typed chances, not for real set data
`_finish_run` has two paths. The tested one is chances only. The other, for hits fixed per box
(`calc.py:1447-1456`), is the one every core set's own data takes (the default `hit_tier` `secret_up`). That path
runs only in tests that check the result's shape and that it has no NaN (`test_compare`,
`test_result_shape_and_adding_up`, ...). No test checks a number from it. The new test
(`test_calc.py:712-728`) uses `manual_per_pack: 1/12` with no pack minimum or maximum.

Two of my mutants survive all 177 tests and change "Average packs opened per run" (`web/app.js:492`):
- **X10:** the fixed-hits path ignores the pack maximum (`calc.py:1422`, `pmax` dropped). Input: one box,
  `hit_tier secret_up`, `pack_max 30`, `target_hits 3`. `avg_packs_per_run` goes from 26.11 to **28.9**, and
  `longest_run_packs` from 30 to **59**, above the pack maximum the seller set.
- **X3:** a cut-off run that already has its hits but not its pack minimum reports the packs so far
  (`calc.py:1426`). Input: one box, `manual_per_pack 1/12`, `pack_min 30`. `avg_packs_per_run` goes from 30.96
  to **25.72**, below the minimum.

### 2. The "set a pack maximum" way out of the open-more refusal (finding 1) is untested
The refusal message tells the seller to "set a pack maximum". Whether that works depends on `calc.py:1492-1493`
(`guess = min(guess, pmax)`).
- **X4:** remove those two lines, and all 177 tests still pass.
- Input: `manual_per_pack 0.001`, `runs 50`, `pack_max 50`, `out_of_stock open_more`.
  - Live code: allowed, `packs_opened_mean` 2,438.73.
  - Mutant: refused with "about 50,000 packs".

So the one fix the message offers could break with no failing test.

### 3. The one-foil-slot fallback (finding 7) is never reached by a test
The docstring says slot chances act as independent chances when the scaled chance would pass 100%
(`calc.py:391`). I put a `raise` on that branch and all tests still passed (`reach.py`, R4).
- **X6:** remove the fallback, and the tests still pass.
- Input: rows A 23.9 per box and B 0.9 per box, box of 24.
  - Live code: usable, 0.9614 a pack.
  - Mutant: "Every pack of this product holds one of the rarities you picked".

This needs unusual data, so it is minor.

### 4. `cut_off_run_packs_opened_mean` is checked only as "< 24"
`test_calc.py:724` is the only check.
- **X1:** never record the packs opened (`calc.py:1569`), and the stat reads 0.0 instead of 10.56 with every
  test passing.
- Neither the page nor `server.py` shows this stat, so today it is API-only.

### 5. The Refund sheet's "New buyer" box has no test, and the mock ignores it
- `web/app.js:1200-1208` sends `new_buyer: first.raw() === true`, and the event list shows "· new buyer" (`:963`).
- No test runs app.js. `test_server.py` only checks that the file is served (`:172`, `:697`). The fixer's
  transcript shows only `node --check web/app.js`.
- The server half is tested (`test_server.py:899-912`).
- `web/mock.js:184` handles a refund as `money -= e.price_cents` only. It doesn't read `new_buyer` and returns no
  `refund_shipping_cents`, so in mock mode the box has no visible effect.

Nothing shows the box sends `true` when ticked.

## Checked, nothing to report
- **X2** (pack minimum ignored in the chances path) moved the average only from 30.96 to 30.82.
- **X5** (the outer 5,000-pack check removed) gave identical results on the stop-at-the-limit input.
- **X7-X9** change how far below its first answer the break-even search checks: half the rounding allowance, a
  1-cent check when refunds outweigh sales, cancellations left out. They gave the right break-even on all
  20,992 brute-forced shows. They survive the tests, but I found no input where they give a wrong answer.
- **X11-X15** were caught. They covered the size of the refusal limit, the `new_buyer` type check, the
  first-order refund at the limit, the guard on tiny chances from data, and the one-foil-slot placement.

Scripts are all in `C:\Users\RUBENN~1\AppData\Local\Temp\claude\s\186346495971\scratchpad\`:
`mutate_extra.py` (X1-X15), `mx_probe.py` (live vs mutant outputs above), `reach.py`, `my_probes.py`,
`be_full.py` and `be_probe.py`.
