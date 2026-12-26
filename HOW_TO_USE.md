# How to use YGOMath

YGOMath tells you, before a stream, whether a rip is likely to make money after Whatnot's fees, and how likely
it is to lose. Every number is an estimate from 10,000 simulated shows. Real shows vary.

## Finding a tool

Home shows your batches, recent shows and a shortcut to any open show. On the PC, use the left menu.
On the iPhone, tap **More** for all screens. Use the magnifying glass or **Ctrl + K** to find a batch,
format or tool. Open **Help** for the tour and shortcuts. If a live session is saved on this device,
YGOMath opens it when you return.

## Before the stream (on the PC)
1. **Inventory:** add what you bought: the set, box / case / packs / tin, how many, what you paid, the sales tax
   you paid, and what shipping it cost to get to you. YGOMath works out your **cost per pack**.
2. **Plan:** pick the batch, pick a format, fill in your prices (or leave them empty to use the starting guess),
   and press **Work it out**.
3. **Compare:** every allowed format side by side for the same batch. **★ Best expected profit** is the one that
   makes the most on an average show. **◆ Lowest risk** is the one least likely to lose money. When **every**
   format you ticked loses money, a card on top lists what could help, each worked out with the same maths: a
   higher price (with how much higher), singles at a higher share of market, or selling the boxes sealed. Only
   changes that lose less **per pack** than your best format are listed (per pack, because a break of one box and
   single packs of the whole batch use different numbers of packs). **Try it on Plan** copies the suggested prices into
   that format's numbers. A higher price only helps if buyers really pay it.
4. **Settings:** check the fees once a month (a red banner reminds you after 30 days), then press
   **Mark fees as checked**. Press **Update prices** for a set to get the latest TCGplayer market prices.

## During the stream (on the iPhone)
The first time: open the https address shown in Settings in Safari (Tailscale must be on, on the PC and the
phone), type the PIN, then tap Share > **Add to Home Screen**. After that, tap the YGOMath icon: it opens full
screen like an app and stays logged in for 30 days.

Each product shows its chase cards (the best pulls, with market prices when known). The art is fetched once
per set the first time you open it, so give it a few seconds.
On **Live**, start a session from your plan, then:
- **Pack sold:** type the price once; it stays for the next pack. Tap **New buyer** when it's someone's first
  purchase of the show (their shipping is part of Whatnot's 2.9%), **Same buyer** when it ships with an earlier order.
- **Hit!** tap the rarity (a chase card of that rarity flips in for a second; it never blocks the next tap). **Giveaway**, **Refund**, and **Undo** for a wrong tap.
- The big number is your profit so far; under it, what the estimate expected by now.

## After the stream
**History** shows each session, estimate against real, and exports it to CSV. After 5 or more real sales,
"What your packs really sell for" replaces the starting guess with your own prices.

## What the numbers on a result mean
- **Money in:** what buyers paid for the items (not their shipping or tax).
- **Whatnot fees:** 8% commission on the item, 2.9% + $0.30 processing on everything the buyer paid (item,
  their shipping, tax), and Texas sales tax on the processing fee. The $0.30 is charged on every pack won, even
  when one buyer wins several.
- **Your costs:** the packs used, supplies, giveaways, promotion, refunds.
- **Net profit, profit per pack, margin** (profit as a share of money in).
- **Break-even:** the lowest typical price at which an average show stops losing money.
- **Chance of a loss:** how many of the 10,000 simulated shows lost money.
- **Bad / Typical / Good show:** 1 show in 10 does worse than "Bad", half do better than "Typical", 1 in 10 does
  better than "Good". The chart shows all 10,000: red bars lost money, green bars made money.

## Each format in plain words
- **Single packs:** each pack sold on its own, by auction or buy it now. No pull risk: the cards are the
  buyer's. The risk is a quiet room: the result also shows what you keep if a pack goes for the auction start price.
  Cheap packs lose a lot to the $0.30 per order.
- **Rip til you hit, one price:** the buyer pays once, you open packs until the hit. **The dry run is your cost.**
  Watch "Average packs opened per run" against your price, and "A long run" (1 run in 20 is longer than that).
  Set a **pack maximum** to cap the risk, and say it in the listing. If the product runs out mid-run, choose
  **Refund the buyer** or **Open more product**; the result shows how often that happens and what it costs.
- **Rip til you hit, per pack:** the buyer pays for each pack and chases the hit. The risk is the buyer's; for you
  it's selling packs at your price, with one shipment per chase.
- **Pack break (slots):** the box sold as numbered slots, one pack each. The risk is slots that don't sell.
  Under the result, **How to run this break** shows the money of one slot (price, Whatnot fees, your pack, what
  is left) and the steps with your numbers: the Show Notes rules Whatnot's Card Breaks Policy asks for, the slot
  price, what happens to unsold slots, opening and shipping.
- **Attribute / type / archetype break:** spots like DARK or Dragon. You open everything even if a spot doesn't
  sell, so unsold spots cost you. Its **How to run this break** also says how many spots must sell to pay for
  the packs.
- **Sell sealed:** the boxes sold unopened. No ripping, so no pull luck. The starting price is the market
  price of a box (90 / 100 / 110% for low / typical / high, a guess: type what your boxes really sell for).
  A case is sold as its boxes (when the set's box size is known). Loose packs are sold with Single packs.
- **Rip and sell singles:** you open the packs (a box, a case, or any number) and sell the cards one by one on
  Whatnot at a share of their TCGplayer market price. Cards cheaper than your cutoff go to bulk. Use it with
  **Compare** to see whether ripping beats selling the packs. It needs two things:
  - **Card prices:** press **Update prices** on the Settings tab first. Right after a release these are
    pre-release prices, which often drop: update them again a few weeks later.
  - **Hits per case:** the card that appears on Plan when you pick this format. It starts from the pull-rate
    research; add your own rows for what isn't known. A number that changes from case to case gets a lowest and a
    highest (for example **Starlight Rare + Collector's Rare, 6 to 7 per case**: tick both rarities in **Add a
    row**, so they share one count). Every simulated show picks a number in between. Rarities still marked
    "no pull rate yet" count as none, so the result is too low until you add them. Press **Save hits per case**;
    the phone and the PC share them.
  The break-even here is a share of market: "singles must sell for 90% of market" means at less than that, the
  average show loses money. The sale share (70 / 85 / 100% of market) is a starting guess: change it to what your
  singles really go for.
- **Bundles / mixed lots:** several sealed packs sold as one listing, for example 3 packs for one bid. One
  order per lot, so Whatnot's $0.30 per order is paid once for the whole lot. A lot can also mix packs of your
  other batches (**Packs of your other batches per lot**: type how many of each). Every lot holds the same packs;
  write what is in it in the listing. Mixing doesn't make a pack worth more: a lot only does as well as the packs
  in it, at the price buyers pay for them together.
- **Giveaways:** the prize plus the shipping label (Whatnot charges no fee, but you pay the label, unless the
  winner also bought and it ships in their package).
- **Pack battles** and **hit-or-refund** offers are greyed out: Whatnot's rules don't allow them.

## Pulls tab: what the cards you ripped are worth
A running total of the singles you pulled, kept on the PC and the phone alike.
- Pick the set, then tap a card each time you pull one (the list starts with the most valuable; type a name,
  number or rarity to find others). Use **−** and **+** to fix a count; a count going to 0 removes the card.
- **Add bulk** counts commons and cheap cards in one go. A card that isn't in the list (no price saved yet, or
  a new set) goes in under **A card that isn't in the list**, with what you think it sells for.
- **Set your own price** on any card when you know what it really goes for; it then ignores the market price.
- The top shows what you'd take home: each card at 85% of its TCGplayer market price (or your price) minus
  Whatnot's fees on that sale, with a range from 70% to 100% of market. A card that would sell under $1 goes to
  bulk. Change these under **How the total is worked out**; they're the same starting guesses as Rip and sell
  singles. It's an estimate, not a promise: it assumes every card sells.
- When a card sells, open **Sold** under it: how many, the price each, and whether it sold on Whatnot (its fees
  and shipping come off) or somewhere else (a bulk buyer or a shop: nothing comes off). It moves from the cards
  you hold to the **Sold** list, with what you took home. **Undo** puts it back. The top total counts only the
  cards you still hold; what sold is shown under it.
- **Compared with what you paid** (one box per set): pick the batch you ripped and how many of its packs you
  opened (empty = all of them; the batch's cost with tax and shipping is shared evenly over its packs), or type
  an amount. It shows what you paid, what sales brought back so far, what the cards you still hold would bring,
  and where you'd end up if the rest sells, with its range.
- **Clear all pulls** empties the list of cards you hold; **Clear the sold list** empties the sales (both ask
  first).

## Surprise tab: a price for a Surprise Set
A Surprise Set is a pool of items handed out at random, one listing per item, every pull the same price.
- Add what goes in: packs from a batch (their cost per pack is filled in), a card from your Pulls (type what it
  cost you), or anything else with a name, how many and what you paid for one. Market value is optional.
- The top shows the price per pull: the lowest price that reaches the profit you want (30% of what the set cost,
  change it there), rounded up to a whole dollar, after Whatnot's fees on every pull. Type your own price to see
  its numbers. Break-even price, what you keep per pull, and the sold-out profit are in the table. Sold out, the
  profit is exact, because every item leaves.
- **In the set** shows, per item, how often it comes up and your result on that pull (a chase card loses on its
  own pull; the cheap items pay for it).
- **If it doesn't sell out**: which items leave first is luck, so this shows the middle result, the range 9
  times in 10 and the chance of a loss when a quarter, half or three quarters of the pulls sell.
- **For your eyes only**: market value of the set, average, lowest and highest pull. Whatnot doesn't let you tell
  buyers the floor, ceiling or average, so keep these off the stream.
- **Checklist for the listing**: the item list Whatnot wants in the description; add conditions before posting.
- **Build it from a starting price**: type what a pull starts at (like $5.00), pick the big item (a box of one
  of your batches, or something else with its cost) and what the other pulls are (packs of a batch, all your
  batches compared, or something else). It gives the rate for break-even and for 15 / 30 / 50% profit, like 33
  packs to 1 box, and **Use this** builds that set at that price. If a filler pull loses money at your price it
  says so and names the lowest starting price that works. With an auction, the profit shown is for every pull
  selling at the start; higher bids are extra.
- Wheel games are not priced: Whatnot bans wheels, physical or digital.

## Party tab: plan a Party Purchase
Party Purchase is a Whatnot beta: you pick Buy It Now items, and rewards unlock for the room as sales add up.

1. Under **Buy It Now items in the party**, pick a pack or box from a batch (its cost is filled in) or type something
   else, then how many and the Buy It Now price.
2. Under **Rewards**, add each one with the number of sales that unlocks it: percent off, dollars off, a coupon, or a
   giveaway with its prize.
3. Read the top card. It shows your profit with everything sold, the range over every point the party could stop
   at, and the stopping points that lose money. The table lists each reward's sale and the one just before it: a
   giveaway takes its whole cost at once, so the sale that unlocks it is where a party dips.
4. **Suggest prices and rewards** does it for you: say what you sell, the profit you want and the share of the profit
   you are willing to give back. It prices the item and builds a ladder from the prizes you tick. "Use this plan"
   saves it.
5. **Send to the stream** (under Rewards) puts the rewards in your stream overlay's party scene on this PC, so you
   type them once. Only the unlock numbers and the reward names go over, never a cost. The overlay has to be running.

What it can't tell you: how many people will buy. There is no chance of a loss on this screen for that reason, only
"you lose money if it stops between these sales". Two things Whatnot has not confirmed are settings under **How it is
counted**: whether a discount also goes to buyers from before it unlocked (both cases are shown), and whether a
giveaway prize ships alone.

## Find a format and Hold or sell (Compare tab)
- **Find a format** tries about 20 ways to sell the batch and lists the best by profit per pack: single packs at
  several prices, bundles of 2, 3, 5 and 10 packs, lots mixed with each of your other batches, pack breaks, rip and
  sell singles, and sealed boxes. Prices go from the market price of a pack up to 150% of it (the top of the
  starting guess), never higher; with no market price saved, your cost per pack stands in, and it says so.
  **Try it on Plan** puts all of that idea's numbers into the Plan form, ready to work out. When nothing reaches
  break-even, it says so instead of making one up.
- **Hold or sell?** says whether a box of this set is likely to be worth more in 3, 6, 9 or 12 months. The first
  time, press **Learn from price history**: YGOMath downloads one TCGCSV price archive per month since February
  2024 (about 140 MB in all, a few minutes, each archive only once) and after that checks once a day for a new
  month, so it keeps learning by itself. It compares your set with how boxes of the same kind of set moved before:
  **core booster sets** (they mostly got cheaper) or **special sets** like Rarity Collection, Battles of Legend and
  Legendary Duelists (they mostly gained). Each wait shows the middle case, the range and how many past cases it
  rests on, plus what selling the batch sealed would make now and after the best wait. It only says "hold" or
  "sell" for a wait length where its own check on past prices was right at least 55% of the time; otherwise it
  says there's no clear answer. It's a guide from the past, not a promise: a reprint or a ban list can move any
  set. The portable zip can't open the archives (they need the py7zr package), so this card says so there.

## What a "hit" is
Pick **Ultra and up**, **Secret and up**, or **Chase only** (Starlight, Collector's, Quarter Century, Platinum,
Ultimate), or tick rarities yourself. Pull rates come from Konami where it publishes them (Rarity Collection) and
from box-opening counts otherwise (core sets: about 2 Secrets a box, Starlight about 1 per 3 boxes). Settings shows
each rate's source and whether it's official. If a set has no rate, type your own.

## Things to check once in Seller Hub
1. Two orders from the same buyer in one show: does each show its own $0.30? (YGOMath assumes yes; switch it in
   Settings if not.)
2. Your commission tier on the Seller Hub home page (8% until $15,000 of sales in 4 weeks).
3. What a past giveaway's label cost you.
