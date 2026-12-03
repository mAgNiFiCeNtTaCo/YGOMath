# Review: probability lens — `ygomath/calc.py` + `tests/test_calc.py` (2026-12-03)

Reviewer: verification panel, probability lens. Read-only review: no code changed.
Checked against CONTRACT.md §1 and RESEARCH.md §1 and §3. The probe scripts were run from the reviewer's scratchpad
against the live checkout. `python -m unittest tests.test_calc` passes: 46 tests OK.

## Findings

### 1. A very small hit chance crashes the rip-til-you-hit formats (medium)
`manual_per_pack` accepts any value with 0 < p < 1 (calc.py:446, :780), but the hit model's own "0% chance" guard
(calc.py:504-507) is skipped on the manual path (calc.py:445-447 returns early). Below about 1e-16, `1 - (1 - p)`
rounds to 0.0 in floating point, so `per_pack_chance()` returns 0.0 for a model the code treats as usable.
- `rtyh_one_price`: `long_run = target / model.per_pack_chance()` (calc.py:1324) raises **ZeroDivisionError**.
- `rtyh_per_pack`: `expected_packs_to_hit()` returns None (calc.py:388), and `_r(None)` (calc.py:1305) raises
  **TypeError**.
- p = 1e-320 (a denormal) gets further: `new_box` computes `int(log(U) / log1p(-p))` = int(inf) and raises
  **OverflowError** (calc.py:407).

Command output (probe2/probe1):
```
1e-16 rtyh_one_price ok
1e-17 rtyh_one_price ZeroDivisionError division by zero
1e-17 rtyh_per_pack TypeError must be real number, not NoneType
1e-320 ... OverflowError cannot convert float infinity to integer
```
The contract asks for a ValidationError naming the field and says no division may go unguarded (§1.4). None of these
is a ValidationError, so the Server sees an unexpected exception.

### 2. "Average packs per run" leaves out the run the product cut off, so it reads low (medium)
`lengths[opened] += 1` only runs for finished runs (calc.py:1380-1382). The run that ran out of product is left out,
and it is the longest one, so `avg_packs_per_run`, `p95_packs_per_run`, `p_run_over_2x_avg` and
`product_cost_per_run_cents` (calc.py:1418) are all biased toward short runs. The money totals are right: the
cut-off run is charged as a refund. The page shows the number as "Average packs opened per run"
(web/app.js:492).

Concrete: one box (24 packs), `manual_per_pack` = 1/12 (so the true average run is 12 packs), `runs` = 0, refund:
```
{'avg_packs_per_run': 7.17, 'runs_completed_mean': 1.99, 'p_out_of_stock': 0.9173}   1/p = 12
```
On a 12-box case the bias is small (11.7 against the long-run 12, and most of that gap is the real end-of-case
effect). On one box or a small `packs` value the stat understates the cost of a run by about 40%.

### 3. Break-even bisection can miss the lowest break-even price by a few cents (minor)
`_break_even_price` (calc.py:1074-1090) bisects on the assumption that profit only rises as the price rises. The
seller's take per order does not always rise: when commission, processing and fee tax each round up by a cent at
the same price, `seller_keeps` drops by 1 cent. Over $0.01 to $200 that happens 86 times on first orders and 90
times on later ones (for example keep(301) = 221, keep(302) = 220 on a first order). On a fixed price with every pack
going to a new buyer and a cost of 221 cents a pack, bisection reports **303** while **301** already breaks even
(302 does not):
```
cost 221: bisection 303, true lowest 301, losing prices at/above lowest: [302]
```
The effect is 1 or 2 cents and only shows with a fixed or nearly fixed price. It does not match the contract's
"lowest typical price" wording.

### 4. With `open_more` and a set number of runs, the work per show has no limit (minor, performance)
With `out_of_stock = open_more` and `runs > 0`, the stock limit is lifted (calc.py:1351, :1358-1361), so one show
opens about `runs / p` packs and the `hits` list grows to match (calc.py:1362-1363). Measured: p = 1e-5, 1 run →
44,988 packs per show, so about 1 minute for the default 10,000 shows. Every valid input below that is slower:
p = 1e-7 is about 100 times as much work, and `runs` = 5,000 at p = 0.001 needs about 5 million packs per show. No
cap or warning stops a request like that from tying up the server.

### 5. A per-pack chance can land in a pack that already holds a fixed hit, which breaks the stated one-foil-slot rule (minor)
The HitModel docstring (calc.py:330-331) says fixed hits never share a pack ("one foil slot per pack"). Chance rows
are then added on top of every pack, including those that already hold a fixed hit (calc.py:404-410). On the core
"Secret and up" tier (2 Secrets per box, Starlight 0.31 per box), 0.026 packs per box hold both. The per-pack
chance comes out at 0.09517 where the one-slot model gives 2/24 + 0.31/24 = 0.09625, about 1% low.
`test_two_tiers_combine` writes the independent version into the tests. The effect is small. It is noted because
it contradicts the code's own stated rule.

## Checked and found sound
- `pct` rounds half up in integers, every fee is rounded on its own, and the three RESEARCH.md §1 worked examples
  ($0.42, $0.57, $4.11) pass.
- Box placement without replacement: P(no hit in the first t packs) = C(n−t, k)/C(n, k). Fresh-box mean
  (n+1)/(k+1) and long-run mean 1/p both check out. The rtyh simulation matches them: 20 set runs on a case give
  11.63 packs per run, against the exact 232.67/20 = 11.633.
- The geometric-gap sampler in `new_box` (`floor(log U / log(1−p))`) is a correct way to draw an independent
  per-pack chance.
- The triangular inverse-CDF draw and `_price_pmf` (cdf(c+0.5) − cdf(c−0.5)) describe the same rounded
  distribution, so the single-pack, pack-break and type-break "exact" values are exact for the simulated model.
- Determinism: the same inputs give an identical result dict twice (checked). Break-even reuses the first 2,000
  shows of the same seed.
- Monte Carlo tolerances in the tests: the "3 SE" bands are honest. For example, the first-run sd is 5.53 packs, so
  3 SE at 10,000 runs is 0.166, and the test allows 0.2. A few deltas are about 3.5-4 SE (test_calc.py:518, :521),
  looser than the file header states but not wrong.
