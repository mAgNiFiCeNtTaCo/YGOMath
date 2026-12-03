# Review: correctness — `ygomath/calc.py` + `tests/test_calc.py` (2026-12-03)

Reviewer: verification panel, correctness lens. Read against CONTRACT.md §1 and RESEARCH.md §1.
Nothing was changed; every finding below was reproduced with a script (scripts kept in the reviewer's scratchpad,
the commands and outputs are quoted).

`python -m unittest tests.test_calc` → `Ran 46 tests in 2.101s  OK` (Python 3.14.10).

Checked and found right (no finding): the three RESEARCH.md worked examples ($0.42 / $0.57 / $4.11), commission on
the item only with the $1,500 cap, 2.9% on item + buyer tax + shipping (first order only), the $0.30 per order vs per
buyer switch, 6.6% tax on the processing fee, one rounding per fee (`pct` half up), integer cents in every reported
money field, per-box placement without replacement and the (n+1)/(k+1) and 1/p formulas, the mixed-model sum,
geometric-gap placement of per-pack chances, several hits in one pack, pack minimum / maximum, refund and open_more
out of stock, the triangular draw and its exact price table, seed determinism, and the 3-standard-error tolerance
claims in the tests (they are stated and hold).

---

## 1. A very small typed hit chance crashes the calculator instead of giving a field message (medium)

`hit_model` returns early for a manual chance (`calc.py:445-447`) without the "combined chance is 0 or 1" check that
CONTRACT.md §1.5 asks for and that the data path does (`calc.py:503-510`). `_prob(..., open_interval=True)` accepts
any float above 0, but below about 1.1e-16 `1.0 - p` rounds to exactly 1.0, so `per_pack_chance()` comes back 0.0
and `expected_packs_to_hit()` comes back None while `model.usable` is still True. Below about 5e-309 the
geometric-gap step in `new_box` overflows.

| Input | Where it breaks | Error |
|---|---|---|
| `rtyh_one_price`, `manual_per_pack: 1e-17` | `calc.py:1324` `long_run = target / model.per_pack_chance()` | `ZeroDivisionError: division by zero` |
| `rtyh_one_price`, `manual_per_pack: 1e-310` | same line | `ZeroDivisionError` |
| `rtyh_per_pack`, `manual_per_pack: 1e-17` | `calc.py:1305` `_r(model.expected_packs_to_hit(), 4)` with None | `TypeError: must be real number, not NoneType` |
| `rtyh_per_pack`, `manual_per_pack: 1e-310` | `calc.py:407`/`410` `int(math.log(...) / step)` | `OverflowError: cannot convert float infinity to integer` |

Probe output: `manual 1e-17: usable True per_pack_chance 0.0 expected None`.
None of these are `ValidationError`, so the page gets a server error rather than "Your own chance of a hit per
pack must be…". This also breaks CONTRACT.md §1.4 ("guard every division"). The test
`test_odd_inputs_never_give_nan_or_infinity` only tries `0.000001`, which is still large enough to work.

## 2. "Open more packs" with a set number of runs has no limit: one request can run for minutes or hours (medium)

`calc.py:1349-1366`: with `out_of_stock: "open_more"` and `runs > 0`, the outer loop never stops on stock
(`if pos >= stock and not (open_more and n_runs)`) and the inner loop keeps buying extra packs until the hits come.
Nothing caps the extra packs per show, so `MAX_PACKS` (5,000, "packs in one rip") is bypassed, and every show also
keeps all those packs in the `hits` list.

Measured (`probe3.py`, one $50 box, default 10,000 shows extrapolated from fewer):
- `hit_tier: "chase"`, `runs: 10`, open_more: 779 packs opened per show (755 bought extra), about 2 s. Fine.
- `manual_per_pack: 0.001`, `runs: 50`, open_more: **49,679 packs opened per show**, 1.0 s per 100 shows, so
  **about 95 s** for the default 10,000 shows, before the break-even search.
- The allowed maximum (`runs: 5000`, `target_hits: 100`, `manual_per_pack: 0.001`) is about 500 million packs per
  show: the request never finishes in practice.

A real rate like a Quarter Century Secret at 1 per 12 boxes (about 0.0035 a pack) with 50 runs is in the same
range. The result would also be meaningless (buying ~50,000 packs to finish runs from one box) and nothing warns about it.

## 3. The break-even price is sometimes not the lowest one: 2 cents too high (low)

`_break_even_price` (`calc.py:1074-1090`) uses bisection, which assumes profit only rises as the price rises.
It doesn't always: because each fee is rounded on its own, what the seller keeps from one order sometimes drops by
a cent when the price goes up by a cent (`probe1.py`: keeps go down at 86 of the prices $0.01–$200 for a first
purchase, e.g. $3.01 keeps 221 but $3.02 keeps 220; 90 prices for a later purchase, e.g. $1.43 → 96, $1.44 → 95).
Bisection can then land on a crossing above the lowest one.

`probe2.py` compared the reported break-even with a brute-force search for fixed-price single packs (buy it now,
cost per pack 50–2,999 cents, 1 or 24 packs per buyer). **11 of 5,900 cases** are wrong, always by 2 cents, e.g.:

| Cost per pack | Packs per buyer | Reported | True lowest | Show profit at true lowest |
|---|---|---|---|---|
| 221 | 1 | 303 | 301 | 0 |
| 1012 | 1 | 1195 | 1193 | 0 |
| 95 | 24 | 145 | 143 | +8 |
| 405 | 24 | 495 | 493 | +8 |

CONTRACT.md §1.6 says "the lowest typical price". The error is small, but it is a wrong number on a hand-checkable
case. The test `test_break_even_fixed_price_by_hand` uses cost 240, which happens not to hit a bad spot.

## 4. A refund in a live session costs less than the same refund in the prediction (low)

The simulation charges a refunded first order the processing fee + its tax + **the buyer's shipping**
(`calc.py:862-863`, matching RESEARCH.md §1: the seller "gives back earnings + the buyer's shipping + loses the
processing fee"). `live_summary` (`calc.py:1667-1672`) gives back the price and the commission but never takes off
the buyer's shipping, and the refund event has no `new_buyer` field to tell. So a refund of a buyer's only order
shows $4.47 (default shipping) better in the live totals than the prediction it is compared with
(`difference_cents`). Example: events `sale 500 new_buyer=True`, `refund 500`: live net = −(60 + 4) processing and tax
−product; the sim's cost for the same order is 60 + 4 + 447.

---

Not findings, for the record: `default_fees()` (`calc.py:211-216`) falls back silently to the built-in values if
`defaults.json` fails validation. Today the file matches the built-ins exactly, so there is no effect.
