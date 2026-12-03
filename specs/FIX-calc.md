# Fix: maths review findings (station "Fix: Calc", 2026-12-03)

Every finding in `specs/VERDICT-calc.md` is fixed in `ygomath/calc.py` and `tests/test_calc.py`, plus the small
refund change in `web/app.js`. `ygomath/server.py` was left to the "Finish: Server" station, which asked to make
the refund-event change itself (it now accepts `new_buyer` on a refund and passes it through).

**Tests:** `python -m unittest discover -s tests` → `Ran 176 tests ... OK` (2026-12-03, Python 3.14.10).
`tests/test_calc.py` went from 46 to 67 tests.
**Mutants:** the reviewer's harness, re-run on a scratch copy with the 32 mutants from `REVIEW-tests.md` plus
10 new ones for these fixes: **42 mutants, 0 survived** (before: 19 of 32 survived). M6, M18, M19 and M33
were re-pointed at the code they test, which moved (`_geometric_hits`, `slot_chances`, `box_maker`).

## 1. "Open more packs" had no limit → a limit per show and a check up front
- New `MAX_SHOW_PACKS = MAX_PACKS` (5,000): packs opened in one simulated show, stock and extra packs together.
- Before simulating, `rtyh_one_price` with `out_of_stock = open_more` works out the average packs one show would
  need (runs × packs a run needs on average, or stock + one run when `runs = 0`). Over 5,000 gives a
  `ValidationError` (field `runs`, or `out_of_stock` when runs is 0) at once, nothing simulated.
- A show that still reaches 5,000 packs (bad luck on an allowed input) stops there: the run still going is
  refunded, no more runs are sold, and a warning says how often it happened. New stat `p_show_pack_limit`.
- **Proof:** `test_open_more_that_would_take_too_many_packs_is_refused` (the judge's input, answered in under
  1 s), `test_a_show_stops_at_the_pack_limit`; mutants N1, N2. Probe:
  ```
  manual_per_pack 0.001, runs 50, open_more
    -> ValidationError(field='runs'): Finishing 50 runs would take about 50,000 packs in one show (a run needs
       about 1,000 packs on average), more than the 5,000 packs one show can open here. Sell fewer runs, set a
       pack maximum, or refund the buyer when the product runs out.   [0.00 s]
  manual_per_pack 0.001, runs 5000, target 100, open_more -> ValidationError (about 500,000,000 packs)  [0.00 s]
  manual 0.002, runs 9, open_more (4,500 on average, allowed) -> packs_opened_mean 4109, p_show_pack_limit 0.34  [7.0 s]
  ```

## 2. Packs per run left out the run cut off by running out → it counts, at its full length
- When the product runs out mid-run, `_finish_run` keeps opening packs *for the statistics only* (nothing
  charged, nothing counted as used) to see how long that run would have been, and that length goes into the
  run lengths. So `avg_packs_per_run`, `p95_packs_per_run`, `p_run_over_2x_avg`, `p_run_over_3x_avg`,
  `longest_run_packs` and `product_cost_per_run_cents` describe every run that was started. Counting the
  cut-off run at the packs it got to would still read low (24 packs over 2.9 runs, about 8.2 on one box); its full length gives 12.
  With chances only it jumps from hit to hit, so even 1 hit in 1,000,000 packs costs nothing.
- Reported separately: `cut_off_runs_mean` (cut-off runs per show) and `cut_off_run_packs_opened_mean` (packs
  such a run had opened when it stopped).
- The same fix for `rtyh_per_pack`: the chase the product cuts off counts at its full length in
  `avg_packs_per_chase` (it had the same bias).
- **Proof:** `test_packs_per_run_counts_the_run_cut_off_by_running_out` (12 within 3 standard errors; the cut-off
  share is exactly 11/12, finished runs exactly 2); mutants N3, N10. Probe (judge's re-run, true average 12):
  ```
  one box  -> avg_packs_per_run 11.94 (was 7.15), p_out_of_stock 0.92, runs_completed_mean 2.01,
              cut_off_runs_mean 0.92, cut_off_run_packs_opened_mean 10.51
  12-box case -> avg_packs_per_run 11.99
  ```

## 3. A tiny typed chance crashed → a field message
- `hit_model`: a manual chance below `MIN_CHANCE` (1e-6, the smallest the page can type) raises
  `ValidationError("That chance is too small to work with: type at least 0.0001%.", "manual_per_pack")`, and
  the manual path now runs the same 0%-or-100% check as the data path (`_guard_chance`). Data whose combined
  chance comes to less than 0.0001% a pack asks for your own chance too.
- The pack-by-pack draw (`_geometric_hits`) stays in floating point until it compares with the box size, so no
  chance, however small, can reach `int(infinity)`.
- **Proof:** `test_a_tiny_typed_chance_gives_a_message_not_a_crash`, `test_tiny_chances_from_data_ask_for_your_own`;
  mutant N4. Probe: `9.99e-7`, `1e-17`, `1e-310` → `ValidationError(field='manual_per_pack')` in both
  formats; `1e-5` and `1e-6` → results, 0.1-0.2 s each.

## 4. A live refund was $4.47 cheaper than in the prediction → `new_buyer` on the refund event
- `live_summary`: a refund event takes an optional `"new_buyer": bool` (default false; `None` counts as false,
  anything else that isn't true/false is a field error). When true, the buyer's shipping goes back too
  (`refund_shipping_cents`, added to `costs_cents`). The processing fee and its tax were already counted with
  the sale and stay lost; the money and commission come back. This is exactly what the simulation charges a
  refunded order: `_FeeTables.refund` (processing + its tax, + shipping on a first order).
- `web/app.js`: the Refund sheet has a "New buyer (first purchase)" checkbox (off by default) and sends
  `new_buyer`; the event list shows "Refund $5.00 · new buyer". Nothing else in app.js changed.
- **Proof:** `test_live_refund_of_a_first_purchase_matches_the_simulation`; mutant N9. Probe: sale $5.00 to a new
  buyer, then refunded as a new buyer: live net **-511** = the simulation's 511 (processing 60 + tax 4 +
  shipping 447). A later purchase: -49 = the simulation's 49.

## 5. Break-even could be 2 cents high → the lowest price
- After the bisection, `_break_even_price` checks the prices just below its answer one by one and keeps the
  lowest that breaks even. How far down to look is worked out, not guessed (`_break_even_window`): over d
  cents the show's profit moves by at least d × (the slope of the unrounded fees) minus the rounding (at
  most 3 cents per order each way), so below that distance every price loses. Default fees, no refunds: 7 cents.
  With refunds or cancellation fees it is wider; where those outweigh sales it is `BREAK_EVEN_SCAN_MAX` (2,000).
  Refunds are what make it matter: a 1-cent scan gets 299 of a grid of refund shows wrong (searched by brute
  force); the full version matched brute force on all of them.
- **Proof:** `test_break_even_is_the_lowest_price_cost_221` (cost 221 → **301**, keeps 221 / 220 / 221 at
  $3.01 / $3.02 / $3.03 worked by hand), `test_break_even_matches_brute_force_on_fixed_prices` (every cost 50-1,500
  in 7-cent steps, 1 and 24 packs per buyer), `test_break_even_with_refunds_scans_far_enough`,
  `test_break_even_reprices_refunds_and_cancellations`; mutants N7, N8, M9, M10.

## 6. Tests missed whole areas → one test per surviving mutant
| Mutant | Killed by |
|---|---|
| M1 packages floored, M23 giveaway prize 0, M25 later refund free, M26 sell-through ignored | `test_simulated_money_against_an_independent_exact_value` (exact value from `order_fees` and binomial chances, not from `_exact_simple` or the fee tables) |
| M3 extra packs free, M16 extra packs charged twice | `test_open_more_money` (exact mean and spread of the geometric run, 3 SE) |
| M4 kept value ignored, M12 runs per buyer ignored | `test_runs_per_buyer_and_kept_value` (16,540 by hand) |
| M5, M6 fixed hits outnumbering packs | `test_fixed_hits_that_outnumber_the_packs` |
| M7 per-pack `pack_max`, M8 `target_hits`, M32 packages by packs | `test_rtyh_per_pack_pack_max`, `test_rtyh_per_pack_target_hits`, `test_rtyh_per_pack_packages_follow_the_chases` |
| M9, M10 break-even with refunds and cancellations | `test_break_even_reprices_refunds_and_cancellations` (brute force from `order_fees`) |
| M27 p10 as the median, M28 zero counted as a loss | `test_risk_card_numbers` (p10/p50/p90 = -3129/-2235/-1341 from Binomial(10, 1/2); p_loss 1023/1024), and `p_loss == 0.0` at break-even in `test_break_even_fixed_price_by_hand` |
| M30 p95, M31 2× share | `test_run_length_tail_numbers` (p95 = 29 at 1 in 10; 0.93^28 at 1 in 0.07) |

Each new test names the mutant it kills in a comment. Monte Carlo tolerances are 3 standard errors, worked out in
the comments (plus 2 cents for the rounding of reported money parts, as before).

## 7. A chance hit could share a pack with a fixed hit → one foil slot
- `HitModel` now keeps two kinds of chance: `chances` (Konami's own slot odds, as in Rarity Collection, and typed
  rates: independent, so two hits in one pack still happen) and `slot_chances` (the fraction left over from a
  per-box count, e.g. Starlight 0.31 a box, in core sets, Maze and 60-card sets). A slot chance only goes into
  a pack with no fixed hit, one per pack, at p' = p × n / (n − k), so the average stays the stated rate. If that
  can't fit (no free pack, the scaled chances add past 100%, fixed hits sharing packs) they act as independent
  chances, as before. Docstring updated.
- **Proof:** `test_two_tiers_combine` (updated: 2/24 + 0.31/24 = 0.09625, and the exact packs-until-a-hit sum
  with (1 − p')^t), `test_one_foil_slot_never_puts_two_hits_in_a_pack` (4,000 boxes, never 2, 2.31 hits a box
  within 3 SE), `test_several_upgrade_slots_can_put_two_hits_in_one_pack` (Rarity Collection style, kept), the
  existing `test_simulated_packs_until_a_hit_match_the_exact_average`; mutants N5, N6, M18.
  Probe: "Secret and up" per-pack chance **0.09625** (was 0.09517).

## API additions (CONTRACT.md §1 kept; these are new)
- Constants `MAX_SHOW_PACKS` (5,000), `MIN_CHANCE` (1e-6), `BREAK_EVEN_SCAN_MAX` (2,000).
- `HitModel.slot_chances`, `HitModel.hits_per_pack()`, `HitModel.box_maker()` (a fast `new_box` for one
  simulation); `HitModel.to_dict()` adds `foil_slot_chances` and `one_foil_slot`.
- `rtyh_one_price` stats: `cut_off_runs_mean`, `cut_off_run_packs_opened_mean`, `p_show_pack_limit`.
- Live refund event: optional `new_buyer`; `live_summary` adds `refund_shipping_cents` (inside `costs_cents`).
- New messages: "That chance is too small to work with: type at least 0.0001%." and the open-more "Finishing ...
  would take about N packs in one show ..." (both `ValidationError`, so the server shows them by the field).

## Timings (10,000 simulated shows, break-even included; this PC, 2026-12-03, other sessions running)
| Case | Old calc.py, same PC, same hour | Now |
|---|---|---|
| Rip til you hit (one price), 12-box case = 288 packs | 0.83 s | 0.94 s |
| Single packs, 288 packs | 0.96 s | 0.96 s |
| Rip til you hit (per pack), 288 packs | 1.51 s | 1.59 s |
| Open more, chase tier, 10 runs, one box | 1.37 s | 1.5-3.1 s (varies with load) |
| Compare, all formats, one box | – | 0.80 s |

The small extra is the cut-off run's full length (one extra short run per show) and the foil-slot placement;
a first version cost about 0.3 s more, so `box_maker()` now works out the per-box constants once.

**Not "a few seconds" at the very top of the allowed range:** a show near the 5,000-pack limit takes about
7 s, and so does the limit that was already there: a batch of 5,000 packs in stock with "refund" takes 8.6 s
(10.9 s before the `box_maker` speed-up; that path is otherwise the same as before these fixes). Nothing hangs any more, since every show stops at 5,000 packs. Holding every
request to 2-3 s would mean a lower `MAX_PACKS` (about 1,500 packs, 5 cases) or fewer simulated shows for big
rips. That is a product decision, so I didn't make it.

## Not done / for others
- `simulate_packs_to_hit` (public, not used by the server) still opens pack by pack: with a 1-in-a-million
  chance and 10,000 sims it would be slow. Only the tests call it.
- `/slop-check` was not run on the new messages (calc text reaches the page through errors and warnings).
- No git commit: the project has no repository yet.
