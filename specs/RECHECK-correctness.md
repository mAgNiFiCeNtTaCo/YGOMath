# Re-check: correctness lens, "Fix: Calc" (2026-12-03)

Reviewer: verification panel, correctness lens. Question: does `specs/FIX-calc.md` really fix every finding in
`specs/VERDICT-calc.md`, and did the fixes add new bugs? I changed no project file. Probes ran from my scratchpad
against the live checkout, and the mutants ran on a scratch copy.

**Verdict: all 7 verdict findings are fixed. The fixes added two new bugs, both small (below).**

## What I re-ran

| Check | Result |
|---|---|
| `tests.test_calc` (on a copy) | `Ran 67 tests ... OK` |
| The fixer's mutant harness (`mutate_all.py`), re-run on a fresh copy of today's code: the reviewer's 32 mutants (M1-M33, no M29) plus N1-N10 | **42 mutants, 0 survived, none skipped** (no `SKIP` line, so every pattern still matched the code). The copy was restored afterwards and matches `calc.py`. |
| VERDICT #1, open more: `manual 0.001, runs 50` / `runs 5000, target 100` | `ValidationError(field='runs')` in 0.00 s, both |
| VERDICT #2, one box at 1 in 12 (true average 12) | `avg_packs_per_run 11.94` (was 7.15); 12-box case 11.99 |
| VERDICT #3, typed chances `9.99e-7`, `1e-17`, `1e-310`, both rip-til-you-hit formats | `ValidationError(field='manual_per_pack')`; `1e-6` and `1e-5` run |
| VERDICT #4, live sale $5.00 to a new buyer, then refunded as a new buyer | live net -511 = the simulation's 511 |
| VERDICT #5, the reviewer's full grid: fixed price, cost 50-2,999, 1 and 24 per buyer, against brute force from `order_fees` | **5,900 cases, 0 wrong** (were 11 wrong) |
| Break-even with random prices, a low price of 1 cent, and 30% / 60% refunds (360 cases, cost 30-1,190) against a brute-force scan of the same `mean_profit_at` | 0 differ |
| VERDICT #7, "Secret and up" per-pack chance | 0.09625 (= 2/24 + 0.31/24) |
| One foil slot: exact `expected_packs_to_hit` against 40,000 simulated fresh boxes | 7.7240 exact, 7.6980 ± 0.0800 (3 SE) |
| `web/app.js` Refund sheet | checkbox defaults to off and sends `new_buyer: true/false`; `server.py:95` accepts the field and `live_summary` rejects anything that isn't true/false |

I also checked the claim that counting the cut-off run at its full length gives an unbiased average. It holds
for chance-only hits: "keep starting runs until the stock runs out" is a stopping rule, so by Wald's identity
the total packs over the expected number of runs is exactly 1/p.

## New findings

### 1. A tiny chance in a pull-rate row still crashes, now inside the new `_finish_run` (low)
`calc.py:1435`: `gap()` computes `math.floor(math.log(1.0 - rng.random()) / step)`. For a chance below about
5e-309, `step = log1p(-p)` is a tiny negative number, not 0, so the division gives `inf`, and `math.floor(inf)`
raises. The fix for VERDICT #3 kept `_geometric_hits` in floats for exactly this reason (`calc.py:329-342`), but
the new `gap()` doesn't. The manual chance is now guarded by `MIN_CHANCE`. A data row is not: `_guard_chance`
looks only at the combined chance, and the pull-rate editor accepts any value from 0 to 1
(`pullrates.py:106`).

```
rows: Secret Rare per_pack 0.0833 confirmed, Ghost Rare per_pack 1e-320 confirmed; hit_rarities both
rtyh_one_price -> OverflowError: cannot convert float infinity to integer
rtyh_per_pack  -> OverflowError   (calc.py:1436 nxt = [opened + gap(p) ...] -> 1435)
same with 1e-300 or 1e-17 -> runs fine; single_packs -> runs fine
```
It needs an absurd typed rate, the same class of input as VERDICT #3, and it still breaks CONTRACT.md §1.4/§1.5
(a server error instead of a field message).

### 2. "Open more" with runs = 0 is now refused or cut short when the stock is near the 5,000-pack maximum (low, a regression)
`MAX_SHOW_PACKS = MAX_PACKS` (`calc.py:26`), and the stock itself may be up to `MAX_PACKS` (`_fill_packs`,
`calc.py:899`). So with `runs = 0` there is no room left to open extra packs for the last run. The up-front
check (`calc.py:1497-1504`, `need = stock + guess`) refuses any stock above about 5,000 minus one average run.
When it lets the input through, the in-run limit (`calc.py:1540-1542`) refunds the last run in a share of shows,
even though the seller chose "open more".

```
4,992 packs, manual 1/12, runs 0, open_more
  new code -> ValidationError(field='out_of_stock'): Finishing the last run would take about 5,004 packs ...
  old calc.py (reviewer's untouched copy) -> packs_opened_mean 5002.5, extra_packs_mean 10.5   [2.06 s]
4,968 packs, same -> runs, but p_show_pack_limit 0.054 (5.4% of shows refund the last run)
4,800 packs, same -> p_show_pack_limit 0.0
```
This input used to work quickly, and it is not the runaway case VERDICT #1 was about: only one run goes past
the stock. The message also tells the seller to "Sell fewer runs" when runs is 0 (`calc.py:1503`).

## Not findings
- My full test suite run on the copy had 4 failures (`test_db` x2, `test_server` x2). All of them come from
  files I didn't copy (`research/`, `tools/`, `launch.pyw`, `web/`), not from calc. The fixer's own run on the
  real folder reported 176 OK.
- `rtyh_per_pack` on one box gives `avg_packs_per_chase` 9.69 against 1/p = 10.39. That matches the
  fresh-box model (the first chase in a box averages 7.72), so it is not a bias.
