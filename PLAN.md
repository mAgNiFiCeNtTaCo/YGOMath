# YGOMath plan (2026-12-02, waiting for the user's OK)

## Where it runs
A small program on the PC (Python, already installed; nothing new to install). You open it in the browser on the PC
to plan a rip. During the stream your iPhone opens the same app over Tailscale behind a 6-digit PIN (the same
setup as your News Bot and stream launcher), so Live mode is in your hand and everything is saved on the PC.
Desktop + Start menu shortcut "YGOMath". Ports: 5480 (PC), 5481 (phone).

## Screens
1. **Inventory**: what you bought. Product, set, quantity, price paid, sales tax paid, shipping-in cost, packs per box
   (filled in from the set list, editable). Shows cost per pack. Remembers each batch and how many packs are left.
2. **Plan a rip**: pick a batch, pick a format, adjust its settings, see the result card + profit chart.
3. **Compare**: every allowed format for the same batch side by side, with "best expected profit" and
   "lowest risk" marked.
4. **Live**: big buttons for the stream: "Pack sold" (price, new buyer or same buyer), "Hit!" (which rarity),
   "Giveaway", "Refund". Shows running profit against the estimate.
5. **History**: every rip session, predicted vs real, export to CSV. Your real sale prices tune the "typical"
   price for next time.
6. **Settings**: every fee rate with its source and date, a "fees last checked" warning after 30 days (editable),
   pull rates per set (editable, with source), prices (with their date), phone PIN.

## Inputs and outputs (every format)
In: the batch's cost per pack, packs used, fee settings, your supplies cost per shipment (top loader, envelope),
average packs per buyer, promotion spend, giveaways.
Out: money in, Whatnot fees, other costs, net profit, profit per pack, margin %, break-even price per pack, chance
of losing money, and best / typical / worst case (10th / 50th / 90th percentile) from 10,000 simulated shows with a
fixed seed (same inputs = same answer every time), plus a bar chart of the profit spread. Each result says it is an
estimate. Example line:
"Rip til you hit, 1 box of Beyond the Brave at $30: expected profit $X (range $B to $C), 18% chance of a loss,
break-even $D. Whatnot fees $E of $F sold."

## Formats and how each is worked out
- **Single packs** (auction or buy-it-now): each pack's price drawn from your low / typical / high; fees per order;
  packs given away or kept count as cost with no sale. Auction mode also shows the "$1 start, nobody bids" floor.
- **Rip til you hit, one price** (what real listings do): buyer pays one price; the app opens simulated packs
  until a hit. Hit chance per pack from the pull rates; expected packs until a hit = 1 / chance, with the spread
  (how often it runs past 2x, 3x the average). Options: pack minimum, pack maximum, the buyer keeping lesser hits,
  and what happens when the product runs out first (you open another box, or refund the buyer), shown as
  "how often" and "what it costs". Also: hits coming too fast (many short runs) and several hits in one pack.
- **Rip til you hit, per pack**: buyer pays per pack until a hit. Same pull maths, but the risk is on the buyer;
  shows how many packs a typical chase sells.
- **Pack break** (24 slots, random or pick-your-number) and **attribute / type / archetype break** (your number of
  spots and prices): fees per spot, unsold spots, number of different buyers (shipments).
- **Giveaways**: prize cost + label + supplies, and the share of winners who also bought (then no extra label).
  Can be added to any format as a cost.
- **Pack battles and hit-or-refund**: against Whatnot's rules (quoted), so they show greyed out with the rule.
  No calculator for them.

How the hits are simulated: common hit tiers (Secret in a core box: about 2 per box) are placed at random inside
each box; rare tiers (Starlight: about 1 pack in 69) are a chance per pack. That matches the box tallies better
than treating every pack as a coin flip. A set with no pull-rate data, or a rate of 0% or 100%, asks you for a rate.

## Where numbers come from, and how you update them
- **Fees:** Whatnot's help pages, read 2026-12-02 (RESEARCH.md). Editable in Settings; the warning appears after
  30 days. Each saved session keeps the fee rates it used, so old sessions stay correct if fees change.
- **Pull rates:** `research/pull_rates.json` (21 products, each with source + "confirmed" flag), editable per set.
- **Prices:** TCGCSV (a free daily copy of TCGplayer's market prices, for single cards and sealed boxes and
  packs). The app fetches a set's prices when you press "Update prices" (at most once a day; TCGCSV's rules
  allowed). If it's offline, the last saved prices are used with their date, and you can type any price yourself.
- **Typical sale price per pack:** a labelled starting guess (130% of box market / packs) until your own History
  replaces it.

## Assumptions (all changeable in Settings)
- Commission 8%, processing 2.9% + $0.30 per pack won (each pack is its own order), Texas tax on the processing
  fee at 6.6%, buyer sales tax 8.25% (it only moves the processing fee by cents), buyer pays shipping; the first
  purchase's shipping is part of the processing fee.
- Money is counted in whole cents inside the app; shown as dollars with 2 decimals.

## Edge cases handled
Prices 0 or more; quantities whole numbers 1 or more; sale prices at least $0.01; percentages 0 to 100; clear
messages for empty or bad fields (never NaN or Infinity on screen); 0% / 100% / missing pull rate asks for a
manual rate; product running out before a hit; a hit on the first pack; several hits in one pack; giveaways,
unsold packs, packs kept for later, refunds; one buyer buying several packs (the $0.30 per pack, shipping once);
fees that change between sessions; a price source that is offline or old.

## How it gets built (after your OK)
Three stations on the canvas (Fable model): the maths module + its tests, the server + data (inventory, history,
prices, phone page), and the screens. Then a review panel checks the money maths before anything is called done.
Tests with hand-worked examples: fees on one order and combined orders, cost per pack, break-even, packs until a
hit, and the simulation matching the exact average within a stated tolerance.
Files: README.md (install + run), HOW_TO_USE.md (one page, each format's numbers in plain words), tests + results.
