# Report: Calc station (2026-12-03)

## What was built
- `ygomath/calc.py` (about 1,700 lines, standard library only): everything in CONTRACT.md section 1.
  - `pct`, `FeeSettings` (`from_dict` / `to_dict`), `default_fees()`, `load_defaults()`, `order_fees`,
    `shipment_fees`, `batch_cost`, `ValidationError` (plain-words message + `.field` = the key at fault).
  - `hit_model(...) -> HitModel` (`per_pack_chance()`, `expected_packs_to_hit()`, `new_box(rng)`, `warning`,
    `to_dict()`), `simulate_packs_to_hit(model, sims, seed, target_hits)`.
  - `format_specs()`, `run_format(...)`, `compare(...)`, `live_summary(...)`, `tune_prices(...)`.
- `ygomath/defaults.json`: every fee default with `source` + `read_on` 2026-12-02 + `confirmed`, the labelled
  price guess (100 / 130 / 150%), the three hit tiers as rarity-name lists, simulation settings.
- `tests/test_calc.py`: 46 tests, hand-worked arithmetic in comments.
- `ygomath/__init__.py` already existed (Server station made it); I did not touch it.

## Tests
`python -m unittest tests.test_calc -v` on 2026-12-03, Python 3.14.10: **46 run, 46 passed, 0 failed** (2.2 s).
Covered: rounding; one order (the three RESEARCH.md examples: $0.42, $0.57, $4.11); combined order (3 packs,
one shipping, three $0.30); per-buyer mode; the $1,500 commission cap; cost per pack; break-even by hand
($3.24 on a $2.40 pack) and on random prices; packs until a hit (1/p, (n+1)/(k+1), mixed); boxes always hold
the fixed count; simulation against exact values; validation messages; p = 0, p = 1, missing data, manual
rate; out of stock (refund and open more); hit in the first pack; two hits in one pack; no NaN / Infinity on
13 odd inputs; same seed = same answer; compare; live summary by hand; price tuning.

**Monte Carlo tolerance:** a simulated average must be within 3 standard errors of the exact value (standard
error = spread of single results / square root of the number simulated; a correct simulation lands inside
99.7% of the time; fixed seed, so the test never flickers). Money comparisons add 2 cents for the rounding of
the reported parts.

## Timings (this PC, 10,000 simulated shows, break-even included)
| Case | Time |
|---|---|
| Rip til you hit (one price), 12-box case = 288 packs | 0.82 s |
| Single packs, 288 packs | 0.96 s |
| Rip til you hit (per pack), 288 packs | 1.49 s |
| Pack break 24 slots / type break / giveaways | 0.12 s / 0.07 s / 0.03 s |
| Compare, all formats, one box | 0.6 s |

The break-even search costs almost nothing: it re-prices a tally of the first 2,000 shows' orders instead of
simulating again (same seed, same shows, as the contract asks).

## Things added that CONTRACT.md does not list (Server and UI: please read)
1. **Two extra param types** in `format_specs()`: `"decimal"` (a plain number such as 1.5; used for
   packs / runs / slots / spots / chases per buyer, which the contract calls "avg") and `"rarities"` (a list of
   rarity names; `hit_rarities`). The contract's type list had no way to carry either.
2. **`hit_tier`** (choice: `ultra_up`, `secret_up`, `chase`; default `secret_up`) on both rip-til-you-hit
   formats. `hit_rarities` (default empty) replaces it when filled. A page that only draws `hit_tier` works.
3. **Missing pull rates raise `ValidationError`** (field `manual_per_pack`) instead of returning a half-empty
   result: the server's HTTP 400 shows "Type your own chance of a hit per pack" next to the form. In `compare`
   that format's entry is `{"format", "allowed", "label", "error", "error_field"}`; the others still run.
4. Price params default to `null` = "use the starting guess". `run_format` fills them (100 / 130 / 150% of the
   **cost** per pack, since calc gets no market price), returns the filled values in `result["params"]` and
   adds a warning carrying the guess label. The server can pass market-based or tuned prices instead.
5. `FeeSettings` has two more fields: `cancel_fee_bps` (300) and `cancel_fee_min_cents` (300), Whatnot's
   seller-caused cancellation fee (RESEARCH.md section 1). Used only by pack break with `unsold = cancel`.
6. Extra params: `packs` on `rtyh_one_price` and `type_break` (stock to use / packs opened),
   `auction_start_cents` on `single_packs` (the "$1 start, nobody bids" floor, in
   `stats.auction_floor_profit_cents`), `pack_max` + `chases_per_buyer` on `rtyh_per_pack`.
7. Extra result keys: `expected.kept_value_cents` (cards the seller keeps: `seller_keeps_value_cents`,
   `unsold_value_cents`; net profit = money in - fees - costs + kept value), `sim.sd_cents`, and for formats
   that aren't allowed `rule` + `rule_source`. `format_specs()` entries also carry `unit` and `rule_source`.
8. `live_summary` also returns `product_cost_cents`, `giveaways_cents`, `promo_cents`, `refunds`, `packs_kept`.
9. Limits: 5,000 packs per rip, $1,000,000 per money field, 100,000 simulated shows.

## Assumptions I had to make
**Fees**
- A refunded order (`refund_bps`): no money in, no commission; the seller loses the processing fee and its
  tax, the buyer's shipping if it was their first order, and the product. These go under
  `costs.refunds_cents`, not under fees. (RESEARCH.md: refund after shipping.)
- Shipments: `orders / average per buyer`, rounded, at least 1 and at most the number of orders. That many
  orders carry the shipping charge; seller shipping and supplies are charged once per shipment.
- Giveaways are a cost on their own (prize + label and supplies when the winner bought nothing). They do
  not take packs out of the stock being sold; the default prize is the cost of one pack.
- Live refunds: the event has no "first purchase" flag, so it is treated as a later purchase and the buyer's
  shipping is not counted.

**Pull rates**
- A row with `per_box` uses it (whole part placed in random packs of every box, fraction / packs per box as a
  chance per pack). **Exception:** a row marked `confirmed` with a per-pack chance between 0 and 1 is treated
  as an independent chance per pack, because those are Konami's stated slot odds (Rarity Collection), not box
  counts. Community rows (core sets) stay "k per box".
- Fixed hits of different rarities never share a pack (one foil slot per pack) as long as they fit in the
  box; this makes "Ultra and up" in a core box exactly 6 hit packs, (24+1)/(6+1) = 3.57 packs from a fresh
  box. Per-pack chances (Starlight) are independent, so two hits in one pack still happen.
- A rarity name listed twice in a set (Maze of Muertos "Collector's Rare") uses the first row with a number.
- Two different averages for "packs per run", both reported: from a fresh box ((n+1)/(k+1) = 8.33 for 2
  Secrets) and when runs follow each other through the boxes (1 / chance per pack = 12). The second is the
  one that decides profit on a whole case. Run-price defaults use it.
- The hit tiers are written for core sets. In Rarity Collection / Bonanza / tins every pack holds a Secret or
  Ultra, so "Ultra and up" and "Secret and up" correctly ask for a manual rate there; "Chase only" uses the
  upgrade slots. Rarity Collection V on "Secret and up" says "no data" rather than "every pack": pick Chase.
- Overframe Ultra counts in "Ultra and up" only.

**Formats**
- Rip til you hit, `runs = 0`: runs are sold until the stock is gone, so the last run is usually cut off
  (about 9 shows in 10 on a case) and that buyer is refunded or extra packs are opened. The result warns and
  suggests a set number of runs or a pack maximum. `runs = N` with `refund`: selling stops when the stock ends.
- A hit counts by card: a pack with two hits gives 2 towards `target_hits`.
- Pack break `mode` (random / pick) does not change the money. `unsold = cancel`: unless every slot sells, the
  whole break is cancelled and each sold slot costs the cancellation fee (the "first one waived" is ignored).
- Type break opens all its packs whether or not the spots sell.
- Break-even is `null` (with a note) when nothing is sold or no price up to $1,000,000 covers the costs.
- `expected` figures are simulation means, each rounded to the cent; net profit is built from the rounded
  parts so the card adds up exactly, and `sim.mean_cents` is that same number.
- Percentiles are nearest-rank; `p10` is the bad case, `p90` the good one.

## Issues found in CONTRACT.md
- 1.6 type list (`cents|int|bps|choice|bool|prob`) cannot express `hit_rarities` (a list) or the "avg" per-buyer
  values. See additions 1 and 2.
- 1.5 does not say which number wins when a row has both `per_pack` and `per_box` (most do). See above.
- 1.5 `(n+1)/(k+1)` only describes the first run from a fresh box. Later runs start mid-box and average
  n/k overall. Both are in `exact`.
- 1.6 `type_break` has no way to say how much product is opened; added `packs`.
- 1.6 "the format result asks for manual_per_pack": done as an error message, see addition 3.
- Not a contract fault, worth knowing: with the default guess (130% of cost) single packs at one pack per
  buyer **lose money** on a $50 box ($2.71 a pack keeps about $1.88 after the $0.30 and the shipping share of
  processing; break-even is about $2.95). The numbers are right; the starting guess is just low for packs.

## Not done
- `/slop-check` was not run on the labels and help texts in `calc.py` / `defaults.json` (they reach the page
  through `format_specs()`); worth doing with the UI text before shipping.
- No git commit (the project has no repository yet).
