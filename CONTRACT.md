# YGOMath build contract (2026-12-03)

The rulebook every build station follows. Read PLAN.md (what the user approved) and RESEARCH.md (the facts) first.
If something here is wrong or missing, write it in your report (`specs/REPORT-<station>.md`) and do the closest
sensible thing; never silently change another station's files.

## Ground rules
- Python 3.14 standard library only (no pip installs). Vanilla HTML/CSS/JS, no CDN, no frameworks.
- Follow `D:\ClaudeProjects\CLAUDE.md`: never open secret files (here: `data/phone.json` holds the PIN; never print
  it), never change other projects. Yugioh_NewsBot's `newsbot.db` may be opened READ-ONLY (`?mode=ro`); nothing
  else in that data folder may be opened.
- **Money is integer cents everywhere** (`*_cents` fields). Rates are integer basis points (`*_bps`: 8% = 800,
  2.9% = 290, 6.6% = 660). Probabilities are floats 0..1. The UI converts to "$1.23" / "8.00%" for display only.
- All maths lives in ONE module, `ygomath/calc.py`. The server and the page never do money maths themselves
  (the page may add up nothing; it shows what the API returns).
- User-facing text: plain words, no jargon without a one-line explanation, never "guaranteed profit". Every
  estimate shows its range and chance of a loss.
- Ports: PC 127.0.0.1:5480, phone on the Tailscale address :5481. Tests use 5482-5489.
- Live data folder: `data/` in the project (gitignored). Tests use temp folders, never `data/`.

## File ownership
| Station | Owns |
|---|---|
| Calc | `ygomath/calc.py`, `ygomath/defaults.json`, `tests/test_calc.py`, `specs/REPORT-calc.md` |
| Server | `ygomath/__init__.py`, `ygomath/paths.py`, `ygomath/db.py`, `ygomath/prices.py`, `ygomath/pullrates.py`, `ygomath/server.py`, `ygomath/pull_rates.json`, `launch.pyw`, `tools/`, `tests/test_server.py`, `tests/test_db.py`, `tests/test_prices.py`, `tests/fixtures/`, `specs/REPORT-server.md` |
| UI | `web/` (index.html, app.js, app.css, icon.svg, login.html), `specs/REPORT-ui.md` |
| Orchestrator | CONTRACT.md, PLAN.md, RESEARCH.md, README.md, HOW_TO_USE.md, `.gitignore` |

## 1. `ygomath/calc.py` (Calc station)

### 1.1 Rounding
`pct(amount_cents, bps) = (amount_cents * bps + 5000) // 10000` (half up), for non-negative amounts. Every fee is
rounded to the cent on its own, per order, the way a receipt shows it.

### 1.2 Fees (`ygomath/defaults.json` holds the defaults with source URL + date read for each)
```
FeeSettings fields (dict in JSON, dataclass in Python; from_dict/to_dict):
  commission_bps            800    # TCG standard tier
  commission_cap_cents      150000 # 0% commission on the part of one order above $1,500 (0 = no cap)
  processing_bps            290
  processing_fixed_cents    30
  fixed_fee_mode            "per_order"   # or "per_buyer" (the $0.30 once per shipment)
  fee_tax_bps               660    # Texas: sales tax on the processing fee (local 8.25% x 0.8)
  buyer_tax_bps             825    # buyer's sales tax, on item + buyer-paid shipping (only moves processing)
  buyer_shipping_cents      447    # what the buyer pays on their FIRST purchase of the show
  seller_shipping_cents     0      # what the seller pays per shipment (free-shipping shows)
  supplies_cents            0      # seller's supplies per shipment (top loader, envelope, etc.)
  giveaway_label_cents      447    # label the seller pays per giveaway that ships alone
  checked_on                "2026-12-02"
  fee_check_days            30
```
`order_fees(item_cents, fees, first_in_shipment) -> dict(commission_cents, processing_cents, fee_tax_cents,
total_fees_cents, buyer_paid_cents, seller_keeps_cents)`:
- commission = pct(min(item, cap) if cap else item, commission_bps)
- buyer_paid = item + pct(item, buyer_tax) + (shipping + pct(shipping, buyer_tax) if first_in_shipment else 0)
- processing = pct(buyer_paid, processing_bps) + (fixed if per_order or first_in_shipment else 0)
- fee_tax = pct(processing, fee_tax_bps)
- seller_keeps = item - commission - processing - fee_tax (seller_shipping and supplies are costs, counted per
  shipment by the format, not here)

`shipment_fees(item_cents_list, fees) -> dict` (one buyer, several packs in one show: the first item carries
shipping): totals of the above plus per-item rows. This is the "combined order" function.

### 1.3 Inventory
`batch_cost(price_paid_cents, tax_paid_cents, shipping_in_cents, quantity, packs_per_unit) -> dict(total_cost_cents,
packs, cost_per_pack_cents)`; cost_per_pack rounded half up; profit maths always uses total cost for whole-batch
results and exact `total/packs` (float) internally per pack, rounding only results.

### 1.4 Validation
`ValidationError(ValueError)` with a plain-words message naming the field (e.g. "Price paid can't be negative.").
Rules: cents >= 0; sale prices >= 1 cent; quantities and packs integers >= 1; bps 0..10000; probabilities 0..1;
low <= typical <= high. Functions never return NaN/Infinity: guard every division.

### 1.5 Hit model (pull rates)
A product's pull entry (shape of `ygomath/pull_rates.json`, built by Server from `research/pull_rates.json`):
`{"code","name","product","packs_per_box","cards_per_pack","boxes_per_case","rarities":[{"rarity","per_pack"|null,
"per_box"|null,"text","source","confirmed"}],"notes"}`.
`hit_model(entry_rarities, chosen_rarities, packs_per_box, manual_per_pack=None) -> HitModel`:
- rarities with `per_box`: the integer part is placed in that many distinct random packs of each box (without
  replacement); a fractional remainder becomes a per-pack chance remainder/packs_per_box.
- rarities with `per_pack`: an independent chance in every pack.
- no usable data (no chosen rarity has a rate, or the combined chance is 0 or 1): `HitModel.warning` says so and
  the format result asks for `manual_per_pack` (0 < p < 1).
- `HitModel.per_pack_chance()`: average chance a pack has at least one hit.
- `HitModel.expected_packs_to_hit()`: independent model: 1/p (geometric mean); fixed per-box model from a fresh
  box with k hits in n packs: (n+1)/(k+1).

### 1.6 Formats
`format_specs() -> list` for the UI to draw forms: `{"id","name","allowed":bool,"rule"(if not allowed: quote +
source URL),"summary","params":[{"key","label","help","type":"cents|int|bps|choice|bool|prob","default","min",
"max","choices"}]}`. Format ids:
- `single_packs`: auction or buy-it-now. Params: packs (int), price_low/typical/high_cents, mode
  (auction|bin), sell_through_bps (bin: chance a listed pack sells; unsold packs are kept), packs_per_buyer (avg),
  kept_packs, giveaways, giveaway_prize_cents (default = cost per pack), giveaway_bundled_bps, refund_bps,
  promo_cents.
- `rtyh_one_price`: buyer pays one price per run; seller opens packs until `target_hits` hits. Params:
  run_price_low/typical/high_cents, hit_rarities (list), manual_per_pack, target_hits (1), pack_min (0),
  pack_max (0 = none; at the max the run ends, buyer keeps what was opened), runs (int; 0 = keep selling runs until
  the product runs out), out_of_stock (refund|open_more), extra_pack_cents (cost of a pack bought to finish a
  run, default cost per pack), runs_per_buyer, seller_keeps_value_cents (value per pack of cards the seller keeps,
  default 0), plus giveaways/refund/promo as above.
- `rtyh_per_pack`: buyer pays per pack and chases a hit; same pull params; price_low/typical/high_cents; packs
  (stock to use); shows packs per chase.
- `pack_break`: box sold as slots, each buyer gets one pack. Params: slots (default packs), slot_price_low/
  typical/high_cents, mode (random|pick), sell_through_bps, unsold (keep|cancel), slots_per_buyer, + extras.
- `type_break`: attribute/type/archetype spots. Params: spots, spot_price_low/typical/high_cents,
  sell_through_bps, unsold_value_cents, spots_per_buyer, + extras.
- `giveaway_plan`: just the cost of N giveaways (prize, label, bundled share, supplies) for a show.
- Not allowed (allowed=false, no calculator): `pack_battle`, `hit_or_refund`. Rule text quoted from RESEARCH.md §2.

`run_format(format_id, params, batch, fees, pull_entry, runs=10000, seed=20261202) -> Result` (dict):
```
{"format","allowed","label", "params" (validated, defaults filled),
 "expected": {"money_in_cents","fees":{"commission_cents","processing_cents","fee_tax_cents","total_cents"},
   "costs":{"product_cents","shipping_cents","supplies_cents","giveaways_cents","promo_cents","refunds_cents",
            "total_cents"},
   "net_profit_cents","profit_per_pack_cents","margin_bps","packs_used"},
 "exact": {... analytic expected values where the format has them, else null},
 "break_even": {"price_cents","unit":"per pack|per run|per slot|per spot","note"},
 "sim": {"runs","seed","p_loss","p10_cents","p50_cents","p90_cents","min_cents","max_cents","mean_cents",
         "histogram":[{"from_cents","to_cents","count"}] (20 bins)},
 "stats": {format-specific, e.g. rtyh: avg_packs_per_run, p_first_pack_hit, p_run_over_2x_avg, p95_packs_per_run,
           p_out_of_stock, out_of_stock_cost_cents, runs_completed_mean, multi_hit_packs_mean},
 "warnings":[...], "summary": "one plain line like PLAN.md's example"}
```
- Sale prices are drawn from a triangular distribution (low, typical, high), rounded to the cent, at least 1.
- Uses `random.Random(seed)`: the same inputs give the same answer.
- Expected values in "expected" are the simulation means (consistent with the range); "exact" holds closed
  forms used by the tests (e.g. single packs at fixed price: exact; rtyh: expected packs per run).
- Break-even: the lowest typical price (cents, low/high moved by the same amount) at which the simulated mean
  profit is >= 0, found by bisection on a smaller run count (2,000) with the same seed.
- margin_bps = net_profit / money_in (0 when money_in is 0).
- The product cost counted is the cost of the packs used (opened, sold, given away or refunded); kept/unsold
  packs are not a cost of this rip and are reported in stats.

Rip and sell singles (`rip_singles`, added 2026-12-03): the packs are opened and every card valued at its market
price (pull entry key `singles`: the set's card prices, which the server adds). `case_table(entry)` gives the counts
per rarity: the owner's `case_hits` rows first (`{"rarities": [...], "per": "case"|"box", "min", "max"}`, a uniform
whole number in between per case or box, part of a unit by binomial thinning), then research rows whose rarity name
matches a priced rarity (whole per_box -> fixed per box; fractional per_box or per_pack -> chance per pack), then
in sets with a foil slot the Super Rares as the rest of it. Priced rarities with none are listed as `unknown` and
count as none (warning). Each pulled card is a uniform pick among the priced cards of its row; a card whose typical
sale (market x sell_typical_bps) is under `min_single_cents` goes to bulk (`bulk_cents` each, kept value); the
rest sell at market x a triangular share (sell_low/typical/high_bps), each an order under the usual fee rules.
`break_even` = `{"price_cents": null, "unit": "share of market", "market_share_bps", "note"}`: the lowest typical
share at which the first 2,000 shows' mean profit is >= 0.

Sell sealed (`sell_sealed`, added 2026-12-03): whole boxes sold unopened, each box one order at a triangular
price (`box_price_low/typical/high_cents`; the spec's `price_guess_bps` [9000, 10000, 11000] is the starting guess
on the price of a box; the server prices it from the box market, never from single-pack sales). Product cost =
boxes sold x packs per box x cost per pack. Refused for loose packs (packs_per_unit < 2).

Bundles / mixed lots (`bundles`, added 2026-12-03): `packs_per_lot` of this batch plus `mix` = [{"batch_id",
"packs"}] of the owner's other batches (param type `mix`, at most 5 batches, each once) in every lot; `lots`
(empty = as many as the packs allow); auction or bin; triangular `lot_price_*_cents`; one order per lot. The other
batches come in `batch["mix_batches"]` = {id: batch view} (the server adds the ones the mix names). Lot cost = the
sum of each part's cost per pack x packs; packs used = lots sold x packs per lot.

`find_formats(batch, fees, pull_entry, market, runs=2000, seed) -> {"tried", "note", "price_cap", "market_known",
"items": [{"format", "label", "params", "words", "text", "expected_cents", "per_pack_cents", "packs_used",
"p_loss", "p10_cents", "p90_cents", "break_even", "mix_note"}]}`: market = {"pack_cents", "box_cents", "others":
{batch_id: market cents per pack}}. Candidates: single packs at the 4 guess shares, bundles of 2/3/5/10 at
130/150%, pack break at 100/130/150%, rip singles at 85/100% of market, sealed at 100/110% of the box, mixed lots
1+1, 2+1, 1+2 with every other batch at 130%; all priced from the market per pack (cost when unknown), never above
the guess top. Ranked by profit per pack, at most 2 per format, 6 in all.

`learn_hold(sets, as_of) -> model` and `hold_advice(model, code, kind, price_now_cents, today, set_name,
published) -> {"verdict": "hold"|"sell"|"unclear", "best_months", "text", "rows": [{"months", "median_bps",
"low_bps", "high_bps", "share_up_bps", "cases", "sets", "trusted", "price_low/median/high_cents", "backtest",
"text"}], "kind", "kind_words", "age_months", "price_now_cents", "set_in_history", "tested_out", "history"}`.
A case = (set, kind, month, h, box price h months later / price then) for h in 3/6/9/12, from the release month on.
Matched by kind of set only (core / special); set age and the 3- and 6-month trend were tested on the history and
predicted nothing. The set itself is left out. Backtest: walk-forward (only cases whose outcome was known by the
case's month, other sets, same kind, at least 20); a wait length is `trusted` at >= 55% right on >= 200 cases.
"hold" = a trusted wait with middle case >= +5% and >= 60% higher; "sell" = every trusted wait lower in the middle
case and < 50% higher; else "unclear".

Pack and type breaks carry `guide` = `{"title", "unit": "slot"|"spot", "rows": [{"label", "cents"} or {"label",
"text"}, "total"?], "steps": [str]}`: the money of one slot/spot at the typical price (fees averaged over a
buyer's first and later orders) and the steps with this rip's numbers.

`compare(batch, fees, pull_entry, params_by_format, runs, seed, suggest_params=None) -> {"results":[...],
"best_expected": id, "lowest_risk": id, "suggestions": null | {"all_lose": true, "least_loss": id, "note",
"items": [{"kind": "price"|"share"|"format", "format", "label", "params", "expected_cents", "p_loss", "p10_cents",
"p90_cents", "text", "from_cents"/"to_cents" | "from_bps"/"to_bps"}]}}`; lowest risk = smallest p_loss, ties broken
by highest p10. Suggestions only when every ranked format loses: each priced format at its break-even x 1.1
rounded up to 25 cents (low/high scaled with it), singles at break-even share + 5 points, and Sell sealed with
`suggest_params["sell_sealed"]` when it wasn't compared; listed when they don't lose, or lose less per pack than
the best format (text starts "Loses less per pack: "), at most 5. The smallest loss (`least_loss`) is judged by
profit per pack: formats may use different numbers of packs. The server passes the market-priced sealed params.

### 1.7 Live + history
Event dicts (stored by Server, in order): `{"type":"sale","price_cents","new_buyer":bool,"packs":1}`,
`{"type":"hit","rarity"}`, `{"type":"giveaway","prize_cents","shipped_alone":bool}`, `{"type":"refund",
"price_cents"}`, `{"type":"kept","packs"}`, `{"type":"promo","cents"}`, `{"type":"run","price_cents","new_buyer",
"packs_opened"}` (one rip-til-you-hit run).
`live_summary(events, fees, cost_per_pack_cents, prediction) -> dict(money_in_cents, fees_cents, costs_cents,
net_profit_cents, packs_used, hits, orders, shipments, predicted_profit_so_far_cents (prediction's profit per
pack x packs used), difference_cents, avg_sale_cents)`. Uses the FEES SNAPSHOT saved with the session.
`tune_prices(sale_prices_cents, market_pack_cents=None) -> {"low_cents","typical_cents","high_cents","n",
"ratio_bps"}` from real sales (10th/50th/90th percentile; needs n >= 5, else null with a reason).

### 1.8 Tests (`tests/test_calc.py`, `python -m unittest discover -s tests`)
Hand-worked examples with the arithmetic in comments: one order; combined order (3 packs one buyer: one
shipping, three $0.30); per_buyer mode; cost per pack; break-even (fixed-price single packs, checkable by hand);
expected packs until a hit (geometric 1/p and box (n+1)/(k+1)); Monte Carlo mean within a stated tolerance of
the exact value (state it: e.g. within 3 standard errors); validation messages; edge cases (p=0, p=1, missing
data, out of stock, hit in first pack, two hits in one pack). RESEARCH.md §1 worked example: $1 pack, first
purchase, $4.47 shipping -> keeps $0.42; later purchase -> $0.57; $5 later -> $4.11.

## 2. Server (Server station) — `python -m ygomath.server` (also `launch.pyw`)
- Pattern to copy (read-only): `D:\ClaudeProjects\Yugioh_NewsBot\newsbot\server.py` (PC listener + phone
  listener on the Tailscale address only, 6-digit PIN in `data/phone.json`, cookie sessions, lockout after 5
  wrong PINs, `is_tailscale`, `tailscale_ip`, `tailscale_dns_name`, Host header check) and `newsbot\http.py`
  `Fetcher`, `newsbot\sources\tcgcsv.py` (keep products with no `Number` for sealed). Copy, don't import.
- SQLite `data/ygomath.db`: batches, sessions (format, params, prediction JSON, **fees snapshot JSON**, started,
  ended), events (session_id, seq, json, at), prices (set_code, product kind/name, market/low cents, taken_at,
  source), settings (key/value JSON), pull overrides.
- Prices: TCGCSV with a custom User-Agent ("YGOMath/1.0 (personal seller tool)"), 100 ms between requests,
  `last-updated.txt` first, at most once a day per set, everything saved; offline -> last saved with its date;
  manual price entry. Singles from NewsBot's `newsbot.db` read-only (`price_last` where source='tcgplayer' and
  set_code like '<CODE>-%'), falling back to TCGCSV products when missing or older than 3 days.
- JSON API (all money in cents). Errors: HTTP 400 `{"error": "<plain words>"}` from ValidationError; never 500
  text to the page.
  - `GET /api/state` -> {settings, fees, fees_age_days, fees_warning, formats: calc.format_specs(), batches, sets
    (code, name, product, packs_per_box, has_rates), version}
  - `POST /api/batches`, `PUT /api/batches/<id>`, `DELETE /api/batches/<id>` (archive). Batch fields: id, name,
    set_code, kind (box|case|pack|tin|other), quantity, packs_per_unit, price_paid_cents, tax_paid_cents,
    shipping_in_cents, created, packs_left, + calc.batch_cost output.
  - `POST /api/plan` {batch_id, format, params} -> calc.run_format result
  - `POST /api/compare` {batch_id, params_by_format} -> calc.compare
  - `POST /api/sessions` {batch_id, format, params} -> session (stores prediction + fees snapshot)
  - `GET /api/sessions` (history: predicted vs real per session), `GET /api/sessions/<id>` (events + live_summary)
  - `POST /api/sessions/<id>/events` {event}, `DELETE /api/sessions/<id>/events/<seq>` (undo),
    `POST /api/sessions/<id>/end`, `GET /api/sessions/<id>/csv`
  - `GET /api/settings`, `PUT /api/settings` {fees, fee_check_days}, `POST /api/settings/fees-checked`
  - `GET /api/prices?set_code=`, `POST /api/prices/update` {set_code}, `PUT /api/prices/manual`
  - `PUT /api/pullrates/<code>` (override a set's rates), `GET /api/tuning?set_code=`
  - Phone: `/login` + `POST /api/login` {pin}; the PC page shows the PIN on Settings (PC only).
- `tools/install.py`: Desktop + Start menu shortcut "YGOMath" (runs `launch.pyw`, opens the browser);
  `tools/phone_setup.py` like NewsBot's (prints the one admin command, runs nothing as admin itself).

## 3. UI (UI station) — `web/`
- One page, tabs: Inventory, Plan, Compare, Live, History, Settings. Phone first: readable at 390 px wide, buttons
  at least 56 px tall in Live, few taps. Dark theme fits the stream setup but keep contrast high.
- Forms are drawn from `formats[].params` (labels, help, defaults). Dollars typed as "4.50", percents as "8";
  converted to cents/bps before sending; the API's error message shown next to the form, never a crash, never
  "NaN"/"Infinity"/"undefined" on screen.
- Result card: the one-line summary, money in / fees / costs / net profit / per pack / margin / break-even, chance
  of a loss, best-typical-worst (p90/p50/p10), the profit-spread chart (inline SVG histogram, loss bars and profit
  bars in two colours, zero line), warnings, stats. Label: "Estimate from 10,000 simulated shows".
- Not-allowed formats shown greyed with the rule and its source link.
- Live: pick or start a session, big "Pack sold" (price field remembers last price; toggle "new buyer"), "Hit!"
  (rarity buttons), "Giveaway", "Refund", "Undo"; running profit vs estimate in large type; polling every 3 s so
  PC and phone stay in step; lists must not redraw under the user's thumb.
- Settings: fee fields with source link + date; red banner when fees are older than fee_check_days; "I checked the
  fees today" button; price list with dates and manual entry; pull rates per set with source/confirmed flags.
- Read the `dataviz` skill before drawing the chart.

## Added 2026-12-24: Party screen (a Party Purchase planned from costs)
- `calc.party_plan(items, tiers, fees, settings)`: items `[{name, qty, paid_cents, price_cents}]`, tiers `[{at, kind:
  percent|dollars|coupon|giveaway, bps | cents | name + cost_cents}]`. Returns `result` / `result_other` (the chosen
  discount rule and the other one: `full_cents`, `worst_cents`, `worst_at`, `best_cents`, `loss_ranges`,
  `loss_stops`), `stops` (each reward's sale and the one before), `curve`, `per_sale`, `break_even {bps,
  prices_cents, safe_bps, safe_prices_cents}` (a share of the entered prices), `rewards_cost_full_cents`,
  `give_back_bps`, `notes`, `warnings`, `text`. Sales are an even blend of the items by quantity.
- `calc.party_stream_rewards(tiers)` -> `[{at, kind, label, sub}]` (no costs); `POST /api/party/send {}` posts them as
  `{"tiers": [...]}` to the stream overlay on this PC (`server.OVERLAY_PARTY_URL`, header `X-SRG-Hit: 1`) and answers
  `{sent, rewards}`; 400 with a plain reason when there are no rewards, the overlay is off or it refuses them.
- `calc.party_suggest(items, prizes, fees, settings)`: prices for items without one, and a ladder inside
  `give_back_bps` of what `goal` sales earn with no rewards.
- Settings (`calc.PARTY_DEFAULTS`): `discount_rule` later|all, `sales_per_buyer`, `coupon_use_bps`,
  `giveaway_ships_alone`, `target_bps`, `give_back_bps`, `goal`.
- `GET /api/party` -> {party, result, sources {batches}}; `PUT /api/party` saves any of name, items, tiers and the
  settings (setting `party`); `POST /api/party/suggest` saves nothing.

## Added 2026-12-24: local add-ons
- `ygomath/addons.py` loads what is in `private/<name>/` next to the app (gitignored, never in the zip): `routes.py`
  with `ROUTES = [(method, pattern, func)]` (pattern starts with `/api/`; `func(handler, *groups)` returns data or
  `handler.kit.Reply`; `handler.kit` is the running server module, never import `ygomath.server` in an add-on;
  `handler.read_body(limit)` gives a raw body), `web/page.js` (a module that calls `window.YGOMathAddon({name, title,
  icon, before, show(section, kit)})`), `web/page.css`, `tests/test_*.py` (run by `tests/test_addons.py`).
- `GET /api/addons` -> {addons: [{name, script, style}]} (the phone gets none). `/addons/<name>/<file>` serves the
  add-on's `web/` folder, PC only. Add-on routes are tried after the app's own and are PC only. The server now takes
  PATCH too (same origin check as every changing request). Alt + 1 to 9 stay on the built-in screens.
- A copy without `private/` has no add-ons and behaves as before.

## Added 2026-12-04: Pulls tab
- Schema 2 adds table `pulls` (id, set_code, number, name, rarity, bulk 0/1, qty, own_price_cents, price_seen_cents,
  added, updated; unique on set_code + number + rarity + name + bulk: adding the same card again adds to its qty).
- `calc.pulls_value(rows, fees, settings) -> {"rows": [{"qty", "market_cents", "own_price_cents", "kind": "single" |
  "to_bulk" | "bulk" | "unpriced", "price_cents", "net_cents", "net_each_cents", + for singles "fees_cents",
  "shipping_cents", "net_low_cents", "net_high_cents", "source"}], "totals": {"cards", "sold_cards", "bulk_cards",
  "unpriced_cards", "market_cents", "sale_cents", "fees_cents", "shipping_cents", "bulk_value_cents",
  "net_low_cents", "net_cents", "net_high_cents"}, "settings"}`; settings (`calc.PULLS_DEFAULTS`): sell_low/typical/
  high_bps 7000/8500/10000, min_single_cents 100, bulk_cents 0, cards_per_buyer 1. Fees per card are
  `_avg_order_fees` (a buyer's first and later orders); the seller's shipping + supplies are split over
  cards_per_buyer.
- `GET /api/pulls` -> {rows (with id, set_code, number, name, rarity, bulk, market_from "today" | "last seen"),
  totals, by_set: [{set_code, name, totals, prices}], settings}. Market price per card: the set's singles today
  (number + rarity, else name + rarity, else a unique number), else the price seen when it was added.
- `GET /api/pulls/cards?set_code=&q=` -> {cards: [{number, name, rarity, market_cents, presale}] (60 at most, most
  valuable first, every word of q in name/number/rarity), count, prices}.
- `POST /api/pulls` {set_code, number, name, rarity, qty=1, own_price_cents} or {set_code, bulk: true, qty};
  a card with no known price needs own_price_cents. `PUT /api/pulls/<id>` {qty, own_price_cents (null clears)},
  `DELETE /api/pulls/<id>`, `POST /api/pulls/clear` {set_code?}, `PUT /api/pulls/settings` {...}. All answer the
  full `GET /api/pulls` view.

## Added 2026-12-04 (later): sold cards and what you paid
- Schema 3 adds table `pull_sales` (id, set_code, number, name, rarity, bulk, qty, price_cents, whatnot 0/1,
  fees_cents, shipping_cents, net_cents, sold_at): money is a snapshot at the time of the sale.
- `calc.pull_sale(qty, price_cents, fees, settings, whatnot=True)` -> {qty, price_cents, gross_cents, fees_cents,
  shipping_cents, net_cents}: on Whatnot the same per-card fees as `pulls_value`; elsewhere nothing comes off.
- `calc.packs_cost(total_cost_cents, packs_total, packs_opened)`: the batch's cost shared evenly over its packs.
- `calc.pulls_compare(paid_cents, sold_net_cents, held_totals)` -> {paid, sold, held low/typical/high,
  result_low/result/result_high_cents (sold + held - paid), result_so_far_cents, back_bps, still_needed_cents,
  text}.
- `POST /api/pulls/<id>/sold` {qty, price_cents, whatnot}; `DELETE /api/pulls/sales/<id>` (undo: the cards go back);
  `POST /api/pulls/sales/clear` {set_code?}; `PUT /api/pulls/cost` {set_code, batch_id, packs?} or {set_code, cents}
  or {set_code} alone to forget it (setting `pulls_cost`).
- `GET /api/pulls` also returns `sold` {cards, gross_cents, fees_cents, net_cents}, `sales` (latest 200, newest
  first), `sales_count`, and per set in `by_set`: `sold`, `cost` {paid_cents, words, batch_id, packs, packs_total |
  cents | note}, `compare` (or null with no cost), `batches` (the set's batches, archived too).

## Added 2026-12-05: Surprise tab
- `calc.surprise_set(items, fees, price_cents=None, settings=None, runs, seed)`; items `[{name, qty, paid_cents,
  market_cents | None}]` (200 rows, 2,000 pulls at most); settings `SURPRISE_DEFAULTS` {target_bps 3000,
  pulls_per_buyer 1.0}. -> {pulls, cost_cents, break_even_cents, target_cents, target_profit_cents,
  suggested_cents (target rounded up to a dollar), price_cents, price_from "suggested" | "yours", per_pull {price,
  fees, shipping, net, cost, profit}, sold_out {sales, fees, shipping, cost, profit_cents, profit_bps},
  pulls_to_cover, items [+ chance_bps, result_cents, buyer_bps], private {market_cents, average, lowest, highest,
  under_price_pulls, under_price_bps, sales_vs_market_bps}, partial [{share_bps, pulls, take_cents, p5/p50/p95_cents,
  loss_bps, cash_vs_set_cents}], warnings, text, rules, policy_url, wheel_note}. Sold out is exact; `partial` is a
  seeded shuffle (2,000 runs). Break-even scans down after bisection, like the formats.
- `GET /api/surprise` -> {set {name, items, price_cents, target_bps, pulls_per_buyer}, result, sources {batches
  [{id, name, set_code, packs_left, cost_per_pack_cents, market_pack_cents}], pulls [{name, rarity, set_code, qty,
  market_cents}]}}. `PUT /api/surprise` with any of the set's keys saves it (setting `surprise`) and answers the
  same view; a refused save changes nothing. Adding to a set does not change batches or Pulls.
- `calc.surprise_mix(price_cents, top, filler, fees, settings, top_qty=1)` -> {possible, price_cents, net_cents,
  filler_margin_cents, min_price_cents, top, filler, top_qty, options [{goal_bps (0, 1500, 3000, 5000 + your goal),
  fillers | None, pulls, odds, cost_cents, profit_cents, profit_bps, pulls_to_cover, items}], text}: the fewest
  fillers per big item whose exact sold-out profit reaches each goal. `POST /api/surprise/suggest` {price_cents,
  top, top_qty, fillers [1-20]} -> {rows (one per filler, fewest pulls for your goal first), target_bps}. Sources'
  batches also carry packs_per_box, cost_per_box_cents, market_box_cents.

## Added 2026-12-03 (late): format finder, price history, Hold or sell
- `POST /api/find` {batch_id} -> calc.find_formats (the owner's other batches with packs left go in for mixed lots;
  market prices from the price basis, history=False).
- `GET /api/history` -> {status: {learned, archives, sets, updated_at}, progress: {state, step, done, total, error,
  finished_at}, can_read_archives}; `POST /api/history/learn` starts the background run (refused when py7zr is
  missing); after the first run it checks once a day for a new month.
- `POST /api/hold` {batch_id} -> {learned, advice (calc.hold_advice), box_now_cents, box_now_from, sealed_now,
  sealed_later: {expected_cents, per_pack_cents, p10_cents, p90_cents, p_loss, summary, params, months}} or
  {learned: false, status, progress, can_read_archives}. The box price now is today's market box price, else the
  history's last month.
- `ygomath/history.py`: `data/history/archives/prices-YYYY-MM-DD.ppmd.7z` (one per month since 2024-02-08, each
  downloaded once, kept) and `data/history/history.db` (groups, products = sealed box/pack/case names from each set's
  products list, points = monthly market cents, read_days). Booster sets published since 2020-01-01, by name.

## Added 2026-12-03 (evening)
- Phone: `tailscale serve --https=5481` forwards to a listener on 127.0.0.1:5481; only the MagicDNS host and its https origin are accepted, cookies are Secure.
- `GET /api/art/<set>` -> `{code, state, set_name, set_image, cards: [{name, rarity, market_cents, img, id, number}], fetched_at, note}`; `GET /art/<name>.jpg` serves a saved picture (both behind the PIN on the phone).
- `GET /api/case-rates/<set>` -> `{code, name, packs_per_box, boxes_per_case, packs_per_case, rows: [{rarities, per,
  min, max | chance | rest_of_foil, source, confirmed, cards_priced, top_cents, average_cents}], unknown,
  priced_rarities, own, prices: {source, taken_at, count, presale}}`; `PUT` with `{"rows": [...]}` or
  `{"reset": true}` stores the owner's rows (`case_hits` in the set's pull override; Konami's rates stay as they
  are).
- Icons `/icon-180.png` `/icon-192.png` `/icon-512.png` `/icon-maskable.png` come from `<data>/brand/` when present, else `web/`.
