# Verdict: verification panel on "Build: Calc (maths + tests)" (2026-12-03)

Judge's merge of `REVIEW-correctness.md`, `REVIEW-probability.md` and `REVIEW-tests.md`. Nothing was changed.
Every lens found something real; no lens came back empty. Findings 1, 2 and 3 were re-run by the judge
against the live checkout (outputs below). The rest are confirmed by reading the cited code, or, for the
break-even finding, by two reviewers who got the same numbers independently.

Ranked by what each would cost if it shipped as is.

## 1. "Open more packs" plus a set number of runs has no cap, so it can hang the server (correctness #2 + probability #4)
`calc.py:1351` lifts the stock limit when `out_of_stock = open_more` and `runs > 0`, and the inner loop
(`calc.py:1358-1363`) buys packs until the hits arrive. Nothing caps it (`MAX_PACKS` is bypassed), and `hits` keeps growing.
Judge re-run: `manual_per_pack 0.001, runs 50, open_more`: 100 shows took 0.8 s, so about 80 s at the default
10,000 shows, before the break-even search. Reviewers measured about 5 million to 500 million packs per show at the allowed maximums.
Realistic inputs (a 1-in-12-boxes chase with 50 runs) are in that range. **Cost: a server hang from ordinary input.**

## 2. "Average packs per run" reads low because the run cut off by running out of product is dropped (probability #2)
`calc.py:1380-1382` counts only finished runs. Those feed `avg_packs_per_run`, `p95_packs_per_run`,
`p_run_over_2x_avg` and `product_cost_per_run_cents` (`calc.py:1418`), and the page shows the first as "Average packs
opened per run" (`web/app.js:492`).
Judge re-run: one box, `manual_per_pack = 1/12` (true average 12): `avg_packs_per_run 7.15, p_out_of_stock 0.92`.
**Cost: a headline number about 40% low on a one-box rip. Money totals are unaffected.**

## 3. A very small typed hit chance crashes instead of giving a field message (correctness #1 + probability #1)
`hit_model` returns early for a manual chance (`calc.py:445-447`) and skips the 0-or-1 guard the data path
has (`calc.py:503-510`). Below about 1e-16 the per-pack chance becomes 0.0 while the model still counts as usable.
Judge re-run with `manual_per_pack 1e-17`: `rtyh_one_price ZeroDivisionError` (`calc.py:1324`),
`rtyh_per_pack TypeError ... NoneType` (`calc.py:1305`). Below about 1e-309 it raises `OverflowError` in `new_box` (`calc.py:407`).
This breaks CONTRACT.md §1.4 and §1.5. **Cost: a server error instead of a field message. Needs an absurd input, so it is unlikely in practice.**

## 4. A refund in a live session is $4.47 cheaper than the same refund in the prediction (correctness #4)
The simulation charges a refunded first order the processing fee, its tax and the buyer's shipping (`calc.py:862-863`,
matching RESEARCH.md §1). `live_summary`'s refund branch (`calc.py:1667-1672`) takes back only the price and the commission,
and the refund event has no `new_buyer` field. **Cost: the live and predicted totals disagree by the shipping on every
refunded first order, and `difference_cents` reports that gap as real.**

## 5. Break-even can be 2 cents above the lowest break-even price (correctness #3 + probability #3)
`_break_even_price` (`calc.py:1074-1090`) bisects, which assumes profit only rises as the price rises. Because each
fee is rounded on its own, the seller's take sometimes drops by a cent when the price rises (for example keep(301) = 221,
keep(302) = 220). Both reviewers found cost 221 reported as 303 when the true lowest is 301. Brute force over 5,900
cases: 11 were wrong, each by 2 cents. **Cost: small, but it is a wrong number on a case someone could check by hand (CONTRACT §1.6).**

## 6. Tests miss whole areas: 19 of 32 deliberate bugs passed all 46 tests (tests #1-#7)
Each surviving mutant is named with its line in `REVIEW-tests.md`. The ones that matter most:
- The "simulation matches exact" test (`test_calc.py:396-424`) compares against `_exact_simple`, which shares the
  fee tables, so wrong shared rules pass: sell-through ignored (M26), later-order refund free (M25), package count
  floored (M1), default giveaway prize 0 (M23).
- Open-more money is never asserted (M3 extra packs free, M16 charged twice). `rtyh_per_pack` ignores `pack_max`
  and `target_hits` without a test failing (M7, M8). `runs_per_buyer` and `seller_keeps_value_cents` are untested (M12, M4).
- Break-even for refunds and cancellations isn't checked (M9, M10). The risk card isn't pinned: p10 shown as the median (M27),
  zero profit counted as a loss and shown as a "100% chance of a loss" (M28), wrong p95 and 2× numbers (M30, M31).
- The branch where fixed hits outnumber packs never runs (M5, M6).
- The tests also miss findings 2, 3 and 5: the tiny-chance test stops at 1e-6, and the break-even test uses cost 240,
  which happens to be a safe price.
**Cost: no wrong output today by itself, but later changes to these rules would ship without a failing test.**

## 7. A chance-based hit can share a pack with a fixed hit, against the code's own one-foil-slot rule (probability #5)
The `HitModel` docstring (`calc.py:330-331`) says one foil slot per pack, but chance rows are drawn on top of fixed-hit packs
(`calc.py:404-410`). On "Secret and up" the per-pack chance comes out 0.09517 against 0.09625, about 1% low.
`test_two_tiers_combine` locks in the independent version. **Cost: about 1% on one tier. It is mostly a choice to make: either fix the docstring or the model.**

## Dropped
- `default_fees()` silently falls back to the built-in values (correctness, "not a finding"): there is no effect today, because the file matches the built-ins.
- Some Monte Carlo tolerances are about 3.5-4 standard errors rather than 3 (probability): the reviewer says they are not wrong, and no failure was shown.

## Checked and sound, by more than one lens
Fee maths and the three RESEARCH.md worked examples, integer cents, `pct` rounding half up, the box-placement formulas
((n+1)/(k+1), 1/p), the geometric-gap sampler, the triangular draw against the exact price table, seed determinism
(the same hash across processes), and the 3-standard-error tolerances the tests claim.
