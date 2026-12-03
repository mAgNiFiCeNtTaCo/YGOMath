# Review: tests lens — `ygomath/calc.py` + `tests/test_calc.py` (2026-12-03)

Reviewer: verification panel, "tests" lens. Question asked: do the tests prove what they claim?

## Method
- Baseline: `python -m unittest tests.test_calc` → `Ran 46 tests ... OK`.
- Mutation testing on a **scratch copy** (project files not touched): one small deliberate bug at a time in
  `calc.py`, then the full test file run against it. A mutant that "survives" is a bug the 46 tests can't see.
  Harness: `C:\Users\RUBENN~1\AppData\Local\Temp\claude\s\370348591889\scratchpad\mutate.py` and `mutate2.py`.
- Out of 32 mutants, 13 were caught and 19 survived. The survivors are listed below under the finding they support.

## Findings

### 1. The "simulation matches the exact value" test checks the simulation against a formula that shares its fee model
`tests/test_calc.py:396-424` compares `expected` with `exact`. But `exact` comes from `_exact_simple`
(`calc.py:1142-1174`), which uses the same `_FeeTables`, `_shipments`, `_Giveaways.expected()` and refund
table as the simulation. So the test proves the random draws average out correctly. It can't catch a wrong
rule that both sides share. Each of these mutants passes all 46 tests:
- **M26** `calc.py:1102` `st = 1.0` (buy-it-now sell-through ignored, so every listed pack sells). Case 2 of the test
  uses `sell_through_bps: 8000`, but both sides change together. No other test sets a sell-through between 0
  and 100%.
- **M25** `calc.py:862`: the refund table for a **later** order returns 0, so refunding it costs nothing.
  Only the first-order refund is pinned by hand (`test_out_of_stock_refund`, -1186).
- **M1** `calc.py:924` `int(orders / per_buyer)` (floor) instead of rounding. For example, 24 packs at 2.5 per
  buyer gives 9 packages instead of 10. No test checks the number of packages for a non-whole packs-per-buyer.
- **M23** `calc.py:972`: default giveaway prize set to 0. The contract's default is the cost per pack. Only explicit prizes are
  tested.

### 2. Rip til you hit, "open more" when stock runs out: the cost side isn't asserted
`tests/test_calc.py:512-522` passes `extra_pack_cents: 400` but checks only counts (runs completed, chance
of running out, extra packs, average packs). No money figure is checked. Both of these survive:
- **M3** `calc.py:1403`: extra packs cost nothing (`extra * extra_cost` dropped).
- **M16** `calc.py:1387` `from_stock = pos`: extra packs are charged twice, once as stock and again as bought packs.

### 3. Rip til you hit (per pack): only the defaults are tested
`tests/test_calc.py:524-532` runs with `target_hits` 1 and no pack maximum. Surviving mutants:
- **M7** `calc.py:1472`: `pack_max` ignored, so a chase never gives up.
- **M8** `calc.py:1469` `got >= 1`: `target_hits` ignored.
- **M32** `calc.py:1479`: packages counted by packs sold instead of by chases. This changes shipping and the $0.30 count.

### 4. Rip til you hit (one price): two money params have no test
- **M12** `calc.py:1388`: `runs_per_buyer` ignored (always 1 run per buyer).
- **M4** `calc.py:1404`: `seller_keeps_value_cents` ignored.

### 5. Hit model: when fixed hits outnumber the packs, that code is never run
When a box's fixed hits add up to more than its packs, the hits have to share packs: `calc.py:494-495` sets
`exclusive = False`, then `calc.py:367` (exact chance) and `calc.py:400-403` (box drawing) run. No test reaches this.
- **M5**: the exact formula treats it as exclusive anyway. It survives.
- **M6**: `new_box` places only the first rarity. It survives.

### 6. Break-even is only checked for fixed-price and random-price single packs with no refunds or cancellations
`test_break_even_fixed_price_by_hand` ($3.24) is solid. The other formats get at most a check of
`break_even["unit"]` (`tests/test_calc.py:471`). Surviving mutants in the break-even search:
- **M9** `calc.py:1063`: refunded orders aren't re-priced when the price moves.
- **M10** `calc.py:1067`: cancellation fees are left out of break-even altogether. `test_pack_break_cancel`
  (`tests/test_calc.py:542-548`) has a case where the break gets cancelled but never asserts its break-even.

### 7. The risk numbers on the result card are barely pinned
- **M27** `calc.py:1567`: `p10` reported as the median. It survives. The only check is the ordering
  `min <= p10 <= p50 <= p90 <= max` (`tests/test_calc.py:441`), and a wrong p10 still satisfies it. Elsewhere
  p10/p90 are only checked where every show has the same result (`:349-350`).
- **M28** `calc.py:1566`: a profit of exactly 0 counted as a loss. It survives. `test_break_even_fixed_price_by_hand`
  produces a 0-profit show (`tests/test_calc.py:379`) but doesn't assert its `p_loss`, which should be 0.0. With this bug it
  would be 1.0, shown as "100% chance of a loss".
- **M30** (`p95_packs_per_run` = the longest run) and **M31** (`p_run_over_2x_avg` counting runs over 3×) both
  survive. `tests/test_calc.py:445-448` only checks that these keys exist.

## What held up (killed mutants, checked claims)
- Fee arithmetic is pinned by hand: ignoring the commission cap, ignoring the per-buyer $0.30 setting, and
  taxing commission + processing instead of processing alone are each caught (M20-M22; M22 fails 15 tests). The three RESEARCH.md examples ($0.42 / $0.57 / $4.11) are asserted exactly.
- Out of stock with refund: the hand-worked -1186 catches a missing shipping refund and a first/later mix-up (M13, M14).
- Hit model: dropping the fractional chance, an off-by-one in the per-pack chance and dropping the pack minimum are all
  caught (M17-M19, M33). Hits in the first pack and two hits in one pack are covered.
- Seed determinism: `compare(...)` over all formats gives an identical result hash across separate processes with
  `PYTHONHASHSEED` = 0, 1, 12345 (`b4d0f799bb5f794e` each time).
- The tolerance claim (3 standard errors) is applied as stated in the packs-until-a-hit and money tests.

## Not covered by this lens
Whether the modelling choices are right (one foil slot per pack, refund rules, rounding of the number of packages) is for the correctness and
probability reviews. This review only says whether the tests would catch a change to them.
