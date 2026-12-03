# REPORT: UI station (2026-12-03)

Outcome: the six screens and the phone PIN page are built in `web/`, checked in mock mode and against the real
server and maths module. The real flow (add batch -> plan every format -> compare -> live -> history -> settings)
ran clean in headless Edge at 390x844 and 1366x900: no JS errors, no "NaN / Infinity / undefined / null" on screen,
no sideways scrolling.

## Files (all in `web/`)
| File | What it is |
|---|---|
| `index.html` | The one page: six tabs (bottom bar on a phone, top bar on the PC) |
| `app.js` | All screen logic. No libraries. Converts typed text to cents / bps and shows what the API returns; no money maths |
| `app.css` | Dark, high-contrast theme, phone first |
| `login.html` + `login.js` | Phone PIN page, posts `{pin}` to `/api/login`. The script is its own file because the server's CSP is `script-src 'self'` (an inline script would be blocked); styles are inline, so the page needs only `login.js` and `icon.svg` before login |
| `icon.svg` | App icon |
| `mock.js` | Canned API answers for `?mock=1`, plus a click-through driver `&demo=<name>` for screenshots. Loaded only in mock mode |

## Screens
- **Inventory**: batch cards (cost per pack, packs left, total cost), add / edit form, set picker fills "packs in each one"
  for a box, two-tap Remove (no pop-up boxes anywhere).
- **Plan**: 1 batch, 2 format, 3 numbers. Forms are drawn from `formats[].params` (cents, bps, int, decimal, prob,
  choice, bool, rarities). Extras sit under "Giveaways, refunds and promotion". Typed values are remembered per format.
  Not-allowed formats are greyed, struck through, with Whatnot's rule and a "Read the rule" link.
- **Result card**: summary line, expected profit + chance of a loss, bad / typical / good show (p10 / p50 / p90),
  histogram, money table (money in, fees with their three parts, costs with their parts, net, per pack, margin,
  break-even with its note), warnings, format stats, "Estimate from 10,000 simulated shows. Real shows vary, and
  nothing here is a promise."
- **Chart** (dataviz skill): inline SVG, 20 bars, loss bars red `#eb6263` and profit bars blue `#338ced` (validated
  with the skill's script on this surface: colour-blind separation 20.7, contrast pass), a bar that straddles $0 is
  split at the line, $0 line and label, legend, hover / tap / keyboard tooltip per bar, and a "Show the chart as a
  table" view.
- **Compare**: every allowed format ticked, each using its last numbers from Plan; cards with "★ Best expected
  profit" / "◆ Lowest risk"; a format the maths refuses shows its own message and a "Fix its numbers on Plan" button.
- **Live**: session picker or the running session. Profit so far in 52 px type against "Estimate by now", price
  field that remembers the last price, New buyer / Same buyer toggle, "Pack sold" 84 px tall (Run / Slot / Spot sold
  by format; a run also asks packs opened), gold rarity buttons for a hit, Giveaway and Refund sheets, Undo that says
  what it will remove, two-tap End session. Every Live button is 60 px or taller. Buttons lock while a tap is being
  saved, so a double tap can't log two sales.
- **Polling**: every 3 s while the Live tab is showing and the screen is on. It updates text in place, adds new rows
  at the top of the list and removes undone ones; nothing is rebuilt, and the list sits below every button, so
  nothing moves under a thumb. Checked: a sale posted from "another device" appeared within a poll and the existing
  rows were the same DOM nodes.
- **History**: per session estimate vs real, Details (totals + every entry), Export CSV, and "What your packs
  really sell for" from `/api/tuning`.
- **Settings**: red banner on every tab when `fees_warning` is true; each fee with help, its source link and read
  date from `state.defaults.fees`; "I checked the fees today"; prices per set with dates, Update prices and manual
  entry; pull rates per set with source and "Official odds" / "Community tally, not confirmed" flags, editable, with
  "Back to the built-in rates"; phone address + PIN (PC only) and "Make a new PIN".

## Input rules
- Dollars: `4.5`, `$4.50`, `4`, `.5`, `1,250.00`. More than 2 decimals, letters or a minus sign get a message under
  the field. Converted with whole-number arithmetic (no floats).
- Percent: `8`, `8%`, `2.9` -> basis points. Chances: percent with up to 4 decimals -> 0..1.
- An emptied field that has a default: "Type a number here." An empty optional field is left out of the request
  (the maths module fills it in). Low above typical or high below typical is said at the field before sending.
- The API's `error` text is shown next to the button; when the answer names a `field`, that field is marked too.
- Every number goes through one formatter that prints "—" for anything that is not a finite number.

## Screenshots (`specs/shots/`, 42 pictures)
- `phone-*.png`, `pc-*.png`: mock mode (headless Edge `--screenshot`; phone ones in a 390 px frame because an Edge
  window can't be narrower than about 500 px).
- `real-phone-*.png`, `real-pc-*.png`: the real server, driven click by click through Edge's DevTools with true
  390x844 phone emulation.
- `specs/shots/scripts/`: `shots.py` (mock shots), `cdp.py` + `flow.py` (real flow), `phone.py` (PIN page).

## Real-server check (2026-12-03)
Server on port 5488, temp data folder, stopped afterwards; `data/` was never created or touched.
`flow.py`: "No problems found" on two full runs. `phone.py` against a test phone listener (`--phone-host 127.0.0.1
--phone-port 5489`, test PIN from the temp folder, never printed): empty PIN and wrong PIN show a message, the right
PIN opens the app, and the phone's Settings shows no PIN.

## Mismatches with CONTRACT.md (all handled in the page; none blocks)
1. **CSP**: `script-src 'self'`, so `login.html` needs `login.js` (the contract lists only login.html). The server's
   open-file list already allows it.
2. **Param types** beyond the contract: `decimal` (per-buyer averages), `rarities` (hit_rarities), and a new choice
   `hit_tier` (ultra_up / secret_up / chase). Drawn; tier names come from `state.defaults.hit_tiers`.
3. **Price fields default to null** = the maths module's starting guess (with a warning line in the result). The
   page shows "starting guess" as the placeholder and omits empty prices.
4. `/api/tuning` gave no suggestion on a fresh database (no market price saved), so the "Use these prices" hint did
   not appear in the real run; it is only exercised in mock mode.
5. **Not-allowed formats**: `rule` is one string plus `rule_source` (the contract says "quote + source URL"). Both
   forms are read.
6. **Fee sources** arrive as `state.defaults.fees[key] = {label, help, source, read_on, confirmed}`; two extra fees
   (`cancel_fee_bps`, `cancel_fee_min_cents`) are drawn from that data.
7. **Sessions**: `{…, summary, prediction, events: [{seq, at, event}]}` and every change answers with the whole
   session, so no second request is needed. `POST /api/settings/new-pin` and `PUT /api/pullrates/<code> {reset: true}`
   exist beyond the contract and are used.
8. `compare` can return `{format, error, error_field}` entries: handled, but not seen in the real run (the test set
   has pull rates).
9. For the Calc station: two help lines name raw option ids ("refund: …", "open_more: …") while the buttons say
   "Refund the buyer" / "Open more product". Wording only.

## Not done / not tested
- No Live buttons for the `kept` and `promo` events (the contract's Live list doesn't name them); they show in
  the list if another client adds them.
- Not tried on a real iPhone or over real Tailscale; "Update prices" was not pressed against the real TCGCSV.
- A giveaways-only plan shows "Expected cost" (the API's `costs.total_cents`) instead of a profit and a chance of a
  loss, because it has no sales.
- Slop check of `web/`: 0 scanner hits; report in `AI_SlopAgent/reports/2026-12-03-YGOMath.md`.
