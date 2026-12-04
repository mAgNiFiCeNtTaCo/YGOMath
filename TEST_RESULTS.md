# YGOMath test results

Run on 2026-12-03, Python 3.14.10, Windows 11, no internet: `python -m unittest discover -s tests`

| File | Tests | Result | What it covers |
|---|---|---|---|
| `tests/test_calc.py` | 75 | all pass (6 s) | the maths: fees, cost per pack, break-even, pull model, every format, simulation, live summary, price tuning |
| `tests/test_server.py` | 55 | all pass (14 s) | every API endpoint over real HTTP, the phone PIN login (https host and origin only, Secure cookie), tailscale serve status, own icons from data/brand, fee snapshots, CSV, plain-words errors |
| `tests/test_db.py` | 26 | all pass | database, safe second start, sessions and events |
| `tests/test_prices.py` | 36 | all pass | TCGCSV and News Bot price reading from saved files, offline fallback with dates, typed prices |
| `tests/test_singles.py` | 10 | all pass | rip and sell singles: hits-per-case table, exact profit and break-even share, ranges per case, part of a case, foil slot rest, bulk, unsold cards, refusals |
| `tests/test_portable.py` | 3 | all pass | the download zip: layout, nothing private inside, builder's user folder found |
| `tests/test_art.py` | 23 | all pass | card art: set lookup, chase ranking, saved pictures, refresh, back-off, safe file names, allowed hosts |
| **Total** | **230** | **all pass** (2026-12-03 night) | |

End to end: `python tests\e2e_check.py` starts the real server on a test port with a throwaway data folder,
adds a box, plans every format, compares, runs a live session (sales, a hit, a giveaway, a refund of a first
purchase, undo), checks a fee change doesn't move a running session, ends it, reads History and the CSV, and takes
screenshots of every tab at phone and PC size, and (since the evening of 2026-12-03) fetches a set's card art and
checks a path-escape is refused: **all checks passed** (2026-12-03 evening). `python tests\phone_shots.py` takes
true iPhone-size screenshots (390 x 844, 3x) to specs/shots/phone-*.png.

## Hand-worked examples the maths tests check

The arithmetic is written out in comments in `tests/test_calc.py`.

- **One order** (RESEARCH.md section 1): a $1 pack as the buyer's first purchase with $4.47 shipping leaves
  **$0.42**: commission 8% of $1.00 = $0.08; the buyer paid $1.00 + $0.08 tax + $4.47 + $0.37 tax = $5.92;
  processing 2.9% of $5.92 = $0.17 + $0.30 = $0.47; Texas tax on that 6.6% = $0.03; $1.00 - 0.08 - 0.47 - 0.03.
  A later purchase by the same buyer leaves **$0.57**; a $5 later purchase **$4.11**.
- **Combined order:** 3 packs, one buyer, one show: shipping once (on the first), three $0.30 fixed fees. With the
  setting "once per buyer" the $0.30 is charged once.
- **Commission cap:** nothing above $1,500 on one order.
- **Cost per pack:** price + tax + shipping in, divided by packs; profit uses the exact cost, not the rounded one.
- **Break-even:** fixed-price single packs worked out by hand ($3.24 on a $2.40 pack); it is the lowest price,
  checked against brute force over 5,900 cases.
- **Packs until a hit:** 1 / p for independent packs (1 in 12 gives 12); (n + 1) / (k + 1) from a fresh box with k
  hits in n packs (2 Secrets in 24 gives 8.33); with a pack maximum of 30, (1 - q^30) / p = 24.99; with a pack
  minimum of 30, 30 + q^30 / p = 82.42.
- **Simulation vs exact:** every simulated average must sit within 3 standard errors of the exact value (a correct
  simulation lands there 99.7% of the time; the seed is fixed, so the tests never flicker). Money results get 2
  cents on top for the rounding of the reported parts.
- **Edge cases:** 0% and 100% pull rates, missing pull data, tiny typed chances (a message, never a crash), a hit
  on the first pack, two hits in one pack, running out mid-run (refund or open more), the per-show pack limit,
  giveaways, refunds of a first purchase, fees changed mid-session, no NaN or Infinity on 13 odd inputs.

## Reviews

The maths was reviewed by a panel of three reviewers (correctness, probability, tests) plus a judge
(`specs/VERDICT-calc.md`): 7 findings, all fixed (`specs/FIX-calc.md`). A second panel re-checked the fixes
(`specs/RECHECK-*.md`); its small follow-ups were fixed on 2026-12-03 (the `ReCheckFixes` tests). The tests
catch all 42 deliberately planted bugs from the first review.
