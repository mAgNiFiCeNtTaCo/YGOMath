# Report: Server station (2026-12-03)

The first Server station built everything below and stopped on an API error before writing this report. The
"Finish: Server" station (2026-12-03) checked it against CONTRACT.md §2 and the original brief, filled in two gaps
(the market-based price guess and the refund's `new_buyer` field), ran the live price check and wrote this.

## What is built (Server's files only)
| File | What it does |
|---|---|
| `ygomath/server.py` | Every endpoint of CONTRACT.md §2, the page from `web/`, the phone listener (Tailscale address only, 6-digit PIN), JSON errors in plain words, the starting price guess |
| `ygomath/db.py` | SQLite `data/ygomath.db`, schema and migrations in code, safe to start twice |
| `ygomath/prices.py` | TCGCSV fetch (sealed + singles), NewsBot read-only, offline fallback with dates, prices you type yourself |
| `ygomath/pullrates.py` + `pull_rates.json` | 21 products from `research/pull_rates.json` (source + confirmed flag on every rate), plus your own overrides per set |
| `ygomath/paths.py`, `ygomath/__init__.py` | Folders (`data/` or `YGOMATH_DATA`), version 1.0.0 |
| `launch.pyw` | Starts the server with no window, logs to `data/server.log`, opens the browser; `--stop`, `--restart`, `--quiet` |
| `tools/install.py` | Desktop + Start menu "YGOMath" and "Stop YGOMath" shortcuts (`--check`, `--remove`). **Not run.** |
| `tools/phone_firewall.py` | Prints the one admin command for the firewall rule (port 5481, Tailscale addresses only); runs nothing as admin |
| `tests/test_server.py`, `test_db.py`, `test_prices.py`, `tests/fixtures/` | Real HTTP on ports 5482-5489, temp folders, no internet (a fake transport; any real web call fails the test) |

## Endpoints (all money in cents; refusals are `400 {"error": "<plain words>", "field"?: "<param key>"}`)
Checked one by one against CONTRACT.md §2: all present.
- `GET /api/state`: settings, fees, fees_age_days, fees_warning, formats (`calc.format_specs()`), batches (with
  `market_box_cents` / `market_pack_cents`), sets (code, name, product, packs_per_box, has_rates), version, plus
  `defaults` (defaults.json: fee sources/dates, hit tiers) and `client` ("pc" / "phone").
- `POST /api/batches`, `PUT /api/batches/<id>` (also `packs_left` to correct the count), `DELETE /api/batches/<id>` (archive).
- `POST /api/plan`, `POST /api/compare`: see "Price basis" below.
- `POST /api/sessions` (stores params, prediction, **fees snapshot**, the batch as it was, cost per pack),
  `GET /api/sessions` (history: predicted vs real), `GET /api/sessions/<id>` (events + live summary),
  `POST /api/sessions/<id>/events`, `DELETE /api/sessions/<id>/events/<seq>` (undo), `POST /api/sessions/<id>/end`
  (`{"reopen": true}` undoes a mis-tapped End), `GET /api/sessions/<id>/csv`.
- `GET/PUT /api/settings`, `POST /api/settings/fees-checked`.
- `GET /api/prices?set_code=`, `POST /api/prices/update`, `PUT /api/prices/manual`.
- `GET /api/pullrates`, `GET/PUT /api/pullrates/<code>` (`{"reset": true}` goes back to the built-in rates), `GET /api/tuning?set_code=`.
- Phone: `/login`, `POST /api/login {pin}`, `POST /api/logout`. PC only: `POST /api/settings/new-pin`, `POST /api/quit`
  (used by `launch.pyw --stop`).

Every change to a live session uses the session's own saved fees, so a fee change later never moves an old session
(tested: commission set to 0% mid-session, the session still charges 8%).

## Events: stored as given
- The refund event takes the optional `"new_buyer": true|false` (default false), for the Fix: Calc station's
  refund maths and its new toggle in the page. **Added in this pass**: before, the server refused the field.
- Fields the server doesn't know are now **kept** instead of refused (a newer page may send more than this file
  lists): up to 10 extra fields per event, lower-case names, plain values (yes/no, number, text up to 200
  letters, empty). Nested objects and odd names are refused in plain words. The maths module ignores what it
  doesn't use. Test: `test_events_are_stored_as_given`.

## Price basis (the starting guess when sale prices are left empty)
**Was missing**: calc fills empty prices at 100 / 130 / 150% of the **cost** per pack and ignored the market prices
the server put in the batch. PLAN.md says market-based. Now, when the typical price is left empty, the server
picks the basis, in this order:
1. **History**: 5 or more real single-pack sales of this set (`calc.tune_prices`): low / typical / high = the
   10th / 50th / 90th percentile of what your packs really sold for.
2. **Market**: the saved TCGCSV (or typed) price, not a pre-order: box market / packs per box (pack market for a
   pack batch, or when no box price is saved). Low / typical / high = 100 / 130 / 150% of that (from defaults.json).
3. **Cost**: nothing of the above (no set code, or no price saved yet): calc's own guess, as before.

The arithmetic stays in calc: the server runs the format once with the per-pack basis standing in for the cost
per pack (one simulated show, a few ms), takes calc's filled-in prices, then makes the real run with those prices
as if typed. So run prices (rip til you hit: price x average packs per run) and spot prices (price x packs / spots)
come out exactly as calc would make them. For single packs, slots and per-pack chases, History prices are used
as they are.

The result carries `price_basis` (`basis`, the per-pack price, product, `taken_at`, source, or `n` sales) and, first
in `warnings`, one line saying which basis was used and the price's date, for example:
> The prices per pack are a starting guess from the market price, $2.09 a pack (Beyond the Brave Booster Box [1st
> Edition], $50.21 for 24 packs on TCGplayer; price of 2026-12-03, from TCGCSV): low / typical / high = 100% /
> 130% / 150% of it. Starting guess from sports and Pokemon break guides, not Yu-Gi-Oh data. ...

With no basis the line says why ("No market price is saved for BETB yet (press Update prices on the Settings
tab). So the starting guess uses your cost per pack instead."), and calc's own "130% of your cost" line follows.
Compare does the same per format. A session keeps the prices and basis it was planned with.
Effect on a 2-box BETB batch ($108.70, $2.26 a pack): typical single-pack guess $2.94 on cost, $2.72 on market.
Tests: `test_price_guess_from_the_market_price`, `test_price_guess_from_real_sales`.

## Data folder (`data/`, gitignored; tests never touch it, and it was not created in this pass)
| File | What |
|---|---|
| `ygomath.db` | batches, sessions (format, params, prediction JSON, fees snapshot JSON, batch copy, started, ended), events (session, seq, JSON, time), prices (every fetched/typed price, kept on change, `taken_at` / `seen_at` / `data_from`), settings (fees, TCGCSV state), pull_overrides |
| `phone.json` | The phone PIN. **Secret: never printed, logged or sent to the phone.** |
| `server.log` | Starts, stops, errors (no PINs, no request bodies) |
| `ygomath.ico` | Made by tools/install.py |

## Live check (2026-12-03, the one allowed)
Through `ygomath/prices.py` itself, into a temp folder (not `data/`), Beyond the Brave, TCGCSV group 24815:
| # | Request | Answer | Time after the first |
|---|---|---|---|
| 1 | `https://tcgcsv.com/last-updated.txt` | 200, 24 bytes | 0 s |
| 2 | `.../tcgplayer/2/24815/products` | 200, 22,276 bytes | +0.41 s |
| 3 | `.../tcgplayer/2/24815/prices` | 200, 2,285 bytes | +0.56 s |

User-Agent `YGOMath/1.0 (personal seller tool)` on all three; the date stamp first; at least 150 ms between
requests (TCGCSV asks for 100). TCGCSV's data was from 2026-12-02 20:05 UTC. Result: 3 sealed products and 136
single-card prices.
| Product | Market | Low |
|---|---|---|
| Beyond the Brave Booster Box [1st Edition] | $50.21 | $41.97 |
| Beyond the Brave Booster Pack [1st Edition] | $2.20 | $1.95 |
| Beyond the Brave Tuck Box (Retail Exclusive) (kind "other") | $31.49 | $25.00 |
Top singles: The Great Gallant Bandit (Starlight, Extended Art) $252.89; Red-Eyes Black Dragon Exceed (Starlight,
Extended Art) $249.68; Hey, Space Trunade! (Starlight) $118.67.

**NewsBot read-only read** (`%LOCALAPPDATA%\Yugioh_NewsBot\data\newsbot.db`, `file:...?mode=ro`, nothing else in that
folder opened): 131 BETB TCGplayer rows, all from 2026-12-03 02:00 UTC; the top five match TCGCSV to the cent
(e.g. Great Gallant Bandit Starlight $252.89). NewsBot is younger than 3 days, so it is the singles source on the PC.

## Tests (2026-12-03, Python 3.14)
- `tests.test_db` 26 OK, `tests.test_prices` 36 OK, `tests.test_server` 47 OK (stand-in calc and the real calc,
  including 3 new tests).
- After Fix: Calc finished (refund `new_buyer` in `live_summary`, new key `refund_shipping_cents`), one more test
  runs a first-order refund through the server and the real maths: `test_refund_of_a_first_order_through_the_real_maths`
  (stored as sent; the costs go up by exactly `refund_shipping_cents`).
- Whole suite `python -m unittest discover -s tests`, final run: **177 run, all OK** (21 s).
- Before that, with the older calc: 157 run, all OK (18 s). A run a few minutes
  earlier had 2 failures in `test_calc.py` (`test_fraction_of_a_box_becomes_a_chance_per_pack`,
  `test_two_tiers_combine`) while the Fix: Calc station was mid-way through its one-foil-slot change; they passed
  once it finished. I didn't touch calc.
- Once, a server test run could not take its port because the Fix: Calc station ran the same suite at the same
  moment (both use 5482-5489). It passed on a re-run. Two stations should not run the suite at once.

## Assumptions
- The market basis divides the box price by the set's packs per box from `pull_rates.json` (the batch's own
  packs per box when the set has no entry and the batch is a box), rounded to the cent. That is a division of a
  price for display and input, not profit maths; the percentages and everything after are calc's.
- The price date shown is when the price was last confirmed (`seen_at`); TCGCSV's own data date is in
  `/api/prices` (`data_from`).
- History pricing needs the batch's set code and counts only single-pack `sale` events of that set (as
  `/api/tuning` does).
- A typed typical price always wins; when only low or high is typed, the guess fills the rest (calc's rule).

## Differences from CONTRACT.md
- Additions: `price_basis` in plan/compare results; refund `new_buyer`; unknown event fields kept; `state.defaults`,
  `state.client`; `POST /api/settings/new-pin`, `POST /api/quit`, `POST /api/logout`, `GET /api/pullrates[/<code>]`,
  `{"reset": true}` on pull-rate overrides, `{"reopen": true}` on End; a 400 from calc's ValidationError carries
  `field`; session answers are the whole session (`events: [{seq, at, event}]`).
- An unexpected server problem answers `500 {"error": "<plain words>"}` (the contract says never 500 text: it is
  JSON, never a traceback; the details go to `data/server.log`). A busy database answers 503.
- Prices are checked at most once per 20 hours per set (the contract says once a day).

## Not done
- `tools/install.py` not run (the orchestrator decides). No server left running.
- Not tried on a real iPhone over Tailscale.
- No git commit (the project has no repository yet).
