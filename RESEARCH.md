# YGOMath research

Everything the calculator relies on, with sources. All pages were read on **2026-12-02** unless a line says
otherwise. "Not confirmed" means no primary or well-sourced page backed the figure.
The full notes, with every quote, are in `research/`:
- `research/fees_formats.md`: Whatnot fees and formats (station "Fees & Formats")
- `research/pull_rates.md` + `research/pull_rates.json`: pull rates for 21 products (station "Pull Rates")
- `research/prices.md`: price sources and the user's own data (station "Prices")

---

## 1. Whatnot seller fees (US, Trading Card Games)

| Fee | Rate | Charged on | How often | Source | Confirmed? |
|---|---|---|---|---|---|
| Commission, standard tier | **8.00%** | Item price after any seller coupon. Not shipping, not tax | Per order | [Whatnot seller fees](https://help.whatnot.com/hc/en-us/articles/4847069165965-Whatnot-seller-fees) | Yes |
| Commission, higher tiers | 7.75% / 7.50% / 7.25% / 7.00% / 6.75% / 6.50% at $15k / $35k / $50k / $100k / $250k / $500k of sales in the previous 4 weeks (new system since 2026-09-21) | same | Per order | same | Yes |
| Commission above $1,500 on one order | 0% on the part above $1,500 ("limited-time") | same | Per order | [High-value orders](https://help.whatnot.com/hc/en-us/articles/27912945518733-Reduced-Commission-on-High-Value-Orders) | Yes |
| Promotions | e.g. 0% commission on Black Friday 2026-11-27 | — | — | [Black Friday promo](https://help.whatnot.com/hc/en-us/articles/50085926560141-Black-Friday-Weekend-Live-Seller-Commission-Promotions) | Yes |
| Payment processing | **2.9% + $0.30** | Everything the buyer paid: item + buyer-paid shipping + sales tax | **Per order** | [seller fees](https://help.whatnot.com/hc/en-us/articles/4847069165965-Whatnot-seller-fees), [whatnot.com/seller/fees](https://www.whatnot.com/seller/fees), [orders report](https://help.whatnot.com/hc/en-us/articles/36772664621837-Seller-Weekly-Orders-Report) | "Per order": yes. "Each item won live = its own order": inferred from three Whatnot pages, not said in one sentence |
| Sales tax on the processing fee (Texas seller) | local rate x 0.8 (Houston 8.25% -> 6.6%) | the processing fee | Per order | [Taxes on fees](https://help.whatnot.com/hc/en-us/articles/32083195713421-Taxes-on-Whatnot-commissions-and-fees) | Yes |
| Giveaways | no commission, no processing ($0 order); **seller pays the shipping label** | — | Per giveaway | [About giveaways](https://help.whatnot.com/hc/en-us/articles/11329417780365-About-giveaways-on-Whatnot) | Who pays: yes. Exact label price: not confirmed |
| Tips | seller gets 100%, no commission | — | Per tip | [Tips](https://help.whatnot.com/hc/en-us/articles/15296059461005-Receive-tips-as-a-seller) | Yes |
| Seller coupon | seller pays the discount; fees on the lower price | — | Per order | [Coupons](https://help.whatnot.com/hc/en-us/articles/15668196466189-Create-and-manage-coupons-for-your-shows) | Yes |
| Seller-caused cancellation | $3 or 3% of the order, whichever is higher (first one waived) | — | Per order | [Cancel an order](https://help.whatnot.com/hc/en-us/articles/360061603971-Cancel-an-order-before-you-ship) | Yes |
| Refund after shipping (seller handles it) | seller gives back earnings + the buyer's shipping + **loses the processing fee**; commission is not charged unless Whatnot steps in | — | Per order | [Seller-provided support](https://help.whatnot.com/hc/en-us/articles/26528358542349-Seller-Provided-Support-for-Sellers) | Yes |
| Signature confirmation | $4.36, automatic on orders of $500+ | — | Per shipment | [US seller shipping](https://help.whatnot.com/hc/en-us/articles/46768886074765-Shipping-for-sellers-in-the-US) | Yes |
| Promote / Boost | whatever budget the seller sets | — | Per show | [Promote tools](https://help.whatnot.com/hc/en-us/articles/34443991672589-Promote-Tools) | Price not confirmed (it's the user's own spend) |
| Payout to bank | no fee mentioned | — | — | [Payouts](https://help.whatnot.com/hc/en-us/articles/360061604151-Set-up-and-request-payouts) | Not confirmed |

**Combined orders.** Several packs won by one buyer in one show ship together, but each pack won is its own order.
So each pack pays its own $0.30. Shipping is charged on the buyer's first purchase only (later purchases add
only a weight step, if any), so only the first order's 2.9% includes shipping. A buy-it-now listing with quantity
5 bought in one go: one order or five is **not confirmed**. One third-party blog says the $0.30 is charged once
per buyer per show; it cites nothing and goes against Whatnot's pages. The app lets the user switch "fixed fee per
pack" / "fixed fee per buyer" in Settings.
**Check this once in Seller Hub:** Orders, then two orders from the same buyer in one show, then "Receipt and
earnings details".

**Shipping (buyer pays by default).** Rates from 2026-07-31, including Whatnot's handling fee
([US seller shipping](https://help.whatnot.com/hc/en-us/articles/46768886074765-Shipping-for-sellers-in-the-US),
[plain envelope](https://help.whatnot.com/hc/en-us/articles/23014988889229-USPS-First-Class-Mail-Letter-FCML-shipping-for-sellers)):
- Plain envelope: $0.78 up to 1 oz, $1.09 up to 2 oz, $1.39 up to 3 oz. Only for live TCG sales of 5 or fewer
  items, 3 oz or less, worth $20 or less, and only if switched on before the show.
- Ground Advantage: $4.47 under 4 oz, $4.85 under 8 oz, $5.25 under 12 oz, $6.75 under 16 oz, $7.75 for 1 to 5 lb.
  The buyer's shipping still raises the processing fee (2.9% of it), so it is part of the maths.

**Worked example** (8% commission, 8.25% buyer tax, Houston seller): a $1 pack keeps $0.42 if it is the buyer's
first purchase with $4.47 shipping, and $0.57 if it is a later purchase. A $5 later purchase keeps $4.11.
Rule of thumb: fees are about 11% of the price plus 30 to 35 cents per item.

## 2. Formats and Whatnot's rules

Whatnot's [Gambling and Purchase-Based Prize Policy](https://help.whatnot.com/hc/en-us/articles/4410443596813-Gambling-and-Purchase-Based-Prize-Policy)
and [Card Breaks Policy](https://help.whatnot.com/hc/en-us/articles/34107485220237-Card-Breaks-Policy) set the
limits (quotes in `research/fees_formats.md`, Part B).

| Format | How it works, who pays | Seller's risk | Whatnot rule |
|---|---|---|---|
| Single packs, auction | Seller starts a pack at a price (often $1); the highest bid wins; the buyer pays the bid + shipping (first purchase) + tax | Selling under cost when bidding is quiet. No pull risk: the cards are the buyer's | Allowed |
| Single packs, buy-it-now | Fixed price per pack | Packs that don't sell | Allowed |
| Rip til you hit, one price | The buyer pays ONE price. The seller opens packs until the named rarity shows up. Seen on real listings at $28 to $105, with "no pack minimum", "skip" rarities, or "pack minimum" | **All on the seller**: a long dry run eats packs | Not named in any policy (not confirmed either way). Fits "personals" and "guaranteed disclosed rewards". Breaks the rules if a bonus or prize rides on it |
| Rip til you hit, per pack | The buyer pays per pack and keeps buying until a hit | On the buyer; the seller just sells packs | Same as single packs. No listing wording found (not confirmed) |
| Pack break (pack slots) | A box sold as 24 numbered slots, random or pick-your-number; each buyer gets their pack | Unsold slots; slots auctioned under cost | Allowed under the Card Breaks Policy (rules in Show Notes, on camera, opened in the same show, every buyer gets at least one card) |
| Pick-your-attribute / type / archetype break | Spots are DARK, Dragon, an archetype...; every matching card goes to that spot | Same; plus mailing many small shipments | Allowed, same policy. Wheels are banned; Whatnot's Breaks tool randomizes |
| Pack battles / product wars | Buyers compete with their pulls for a prize | — | **Not allowed** ("'Wars' or 'Product wars'") |
| Hit-or-refund, guaranteed-hit, bounty, best-pull prize, wheel, raffle, golden ticket | Extra prize or refund tied to the pull | — | **Not allowed** (purchase-based prizes; break guarantees). A money-back promise on one buyer's own pack isn't named: not confirmed, risky |
| Giveaways | Free entry; Whatnot picks a winner | Prize cost + label (about $4.47 if it ships alone; little or nothing extra if the winner also bought) + supplies | Allowed. No purchase may be required; no wheels |
| Surprise Sets | A seller-made pool handed out at random | — | Allowed only with the Surprise Sets format, a full checklist, and no floor/ceiling talk |

Surprise tab (added 2026-12-05): prices a Surprise Set under the Surprise Sets Policy row above (checklist, one
listing per item, no floor / ceiling / average talk, no wheels; read 2026-12-03). The starting profit goal of 30%
of the set's cost is **not confirmed**: it is a round number for the owner to change, not a market figure. Wheel
games are not priced: the Gambling and Card Breaks policies ban wheels, physical or digital.

Rip and sell singles (added 2026-12-03): no rule names it; opening your own product and selling the cards as
singles is ordinary selling on Whatnot. The default sale share of 70 / 85 / 100% of TCGplayer market is **not
confirmed**: no public data on what Yu-Gi-Oh singles sell for on Whatnot was found; the owner replaces it with
their own. Hits per case that change from case to case (for example Glorious Victors Starlight + Collector's Rare,
6 to 7 per case, the owner's figure of 2026-12-03, not confirmed by Konami) are entered by the owner per set.

Sell sealed (added 2026-12-03): selling sealed product is ordinary selling on Whatnot. The starting price of
90 / 100 / 110% of the box market price (TCGCSV) is **not confirmed**: sealed boxes are assumed to sell near their
market price, unlike packs opened live; the owner replaces it with their own prices. The break guide's policy
points (rules in the Show Notes, product on camera, opened in the same show, every buyer gets at least one card,
no wheels) come from the Card Breaks Policy row in section 2.

### Party Purchase (beta, read 2026-12-24)
Sources: [How Party Purchase works](https://help.whatnot.com/hc/en-us/articles/47808284488973-How-Party-Purchase-works)
and [Party Purchase Terms & Conditions](https://help.whatnot.com/hc/en-us/articles/47940655712141). Both pages
answered 403 to a fetch on 2026-12-24, so the lines below come from search summaries of them, and from the owner's
account of Whatnot's seller video ("Party Purchase Guide on Whatnot Seller Hub", which would not load either).

| What | Value | Confirmed |
|---|---|---|
| Who has it | A beta for selected sellers, with a waitlist. Buyers on the web can't join | From the summaries |
| What takes part | Buy It Now items the seller picks, with a goal and a time limit (1 to 3 minutes suggested) | From the summaries |
| Rewards | Dollars or percent off, coupons, giveaways; in tiers that unlock as sales add up (owner's account) | Partly |
| A purchase when nothing unlocks | Still goes through at the list price | From the summaries |
| Several discounts | They do not add together | From the summaries |
| Does a discount reach buyers from before it unlocked? | **Not confirmed.** The Party screen works out both cases | No |
| Who pays for a discount or coupon | **Not confirmed.** Counted as the seller's | No |
| Fees on a discounted sale | **Not confirmed.** Counted on the lower price | No |
| A tier giveaway | Prize plus label, as any giveaway (see the Giveaways row above) | By analogy |

## 3. Pull rates

Konami **publishes no odds for core booster sets**. Official odds exist only for the Rarity Collection /
Quarter Century family. Fixed-content products need no odds.

| Product | Box | Per box (average) | Source | Confirmed? |
|---|---|---|---|---|
| Core set (DOOD, BPRO, BLZD, CORI, BETB) | 24 packs x 9 cards (8 Commons + 1 foil); 12 boxes per case (retailers) | **2 Secret, 4 Ultra, 18 Super**; tallies say Secrets land at 2 per box very steadily | Yugipedia "Core Booster" (via API); [tcgtalk BETB](https://tcgtalk.com/guides/beyond-the-brave-yugioh-pull-rates) (13 boxes: Secret 11/144 packs = 7.6%); [tcgtalk BLZD](https://tcgtalk.com/guides/blazing-dominion-yugioh-pull-rates); [cambridgetcg](https://cambridgetcg.com/pulls/yu-gi-oh) | Community, consistent |
| Core set Starlight Rare (2025-26) | — | about **1 per 3 boxes** (8 in 552 packs = 1 pack in 69) | tcgtalk BETB (4 in 312 packs) + BLZD (4 in 240 packs) | Small samples: not confirmed |
| Core set Overframe (extended art) Ultra | — | about 1 per 3.3 boxes (4 in 312 packs) | tcgtalk BETB | Small sample |
| Quarter Century Secret in core sets | — | ended with Alliance Insight (2025-05-02); guesses from 1 per 4 boxes to 1 per 12 boxes | cardshows.gg, cambridgetcg, archivedrops | Not confirmed |
| Rarity Collection V (RA05) | 24 packs x 5 cards | every pack: 1 variant art (Ultra or Starlight), 1 Super, 2 Ultras (each **1 in 6** Ultimate or Collector's), 1 Secret (**1 in 4** Platinum or Starlight). Per box: 6 upgraded Secrets, 8 Ultimate/Collector's (averages) | [Konami RA05](https://www.yugioh-card.com/eu/product/rarity-collection-5/) | **Official** |
| Quarter Century Bonanza / Stampede | 24 x 5 | same slot odds; plus 1 "Luxury" Secret per pack (always Platinum or QCSR) | [Konami Bonanza](https://www.yugioh-card.com/eu/product/quarter-century-bonanza/) | Official |
| Phantom Revenge, Glorious Victors (60-card sets) | 24 x 7 (6 Rares + 1 foil) | foil split (Collector's, Starlight, Secret): **not confirmed** | [Konami GLVI](https://www.yugioh-card.com/en/products/glvi/) | Pack contents official, odds not |
| Maze of Muertos | 24 x 7 (1 foil) | Secret ~2 per box, Ultra ~4, Collector's ~4 per case, Starlight ~1 per case | [YGOrganization](https://ygorganization.com/a-guide-to-maze-of-muertos-pull-rates/), [tcgtalk](https://tcgtalk.com/guides/maze-of-muertos-yugioh-pull-rates) (8 boxes) | Community; the two differ on cards per pack |
| Battles of Legend (Glorious Gallery) | 24 x 5 | **every pack 1 Secret + 4 Ultras**; Starlight odds not confirmed | [Konami BLGG](https://www.yugioh-card.com/en/products/blgg/) | Official (contents) |
| Magnificent Monsters / Maestros | 3 packs x 5 Ultras + 3 bonus Secrets per box; 10 boxes per display | Starlight about 1 per 3.17 boxes (8,400 boxes, one Reddit post) | [Konami MAMO](https://www.yugioh-card.com/en/products/mamo/), [Ultima Supply summary](https://ultimasupply.com/blogs/news/yu-gi-oh-magnificent-monsters-pull-rates-what-8-400-mini-boxes-revealed) | Contents official; tally unverified |
| 2025 Mega-Pack Tin | 3 Mega-Packs x 13 cards | every Mega-Pack: 1 Starlight + 1 Prismatic Secret + 3 Ultras | [Konami MP25](https://www.yugioh-card.com/en/products/mp25/) | Official |

**What is a "hit"?** No written standard. The user's own hit counter counts Ultra, Secret, Overframe, Starlight
and Starlight Overframe. The app lets the seller pick: Ultra and up, Secret and up, or chase only (Starlight,
Collector's, QCSR, Platinum, Ultimate).

**Modelling rule from the tallies.** A whole core box holds close to a fixed number of Secrets (2), not 24
independent coin flips. With independent 1-in-12 packs a box would have no Secret 12% of the time, which the
tallies don't show. So the app models common hit tiers as "k per box, placed at random among the box's
packs", and rare tiers (Starlight, Collector's) as a per-pack chance.

## 4. Prices

| Source | What it gives | Terms | Verdict |
|---|---|---|---|
| [TCGCSV](https://tcgcsv.com/docs) | Daily copy of TCGplayer's data: market price for every printing AND sealed boxes/packs (Yu-Gi-Oh = category 2) | Free, no key; custom User-Agent; 100 ms between requests; check `last-updated.txt` first; under 10,000 requests a day; save to disk; "Permission is implicit" ([FAQ](https://tcgcsv.com/faq)) | **Primary** |
| Yugioh_NewsBot's database | TCGCSV per-printing prices, synced daily on this PC (57,389 printings, 2026-12-03 02:00Z) | Read-only open of `newsbot.db`; no sealed prices stored | Optional shortcut for single-card values (asks the user first: it ties YGOMath to that project's schema) |
| TCGplayer API | — | "no longer granting new API access" ([docs](https://docs.tcgplayer.com/docs/getting-started)) | Closed |
| YGOPRODeck | card list, sets, images | 20 requests/s; `set_price` often 0 or stale; no sealed | Card names only, not prices |
| PriceCharting | eBay prices | $49/month, internal use only | Skip |

Live check on 2026-12-02 (TCGCSV): Beyond the Brave booster box market **$50.21**, pack **$2.20**; Glorious
Victors box $56.11 (pre-order, unreliable).

**Price history for Hold or sell (read 2026-12-03).** TCGCSV's daily archives
(`https://tcgcsv.com/archive/tcgplayer/prices-YYYY-MM-DD.ppmd.7z`, since 2024-02-08, [FAQ](https://tcgcsv.com/faq):
"Please do not download an archive again once you have it") hold prices only; product names come from each set's
`/products` list. YGOMath keeps one archive a month (35 so far, 2024-02-08 to 2026-12-01, about 4 MB each) and
the booster box market price of 86 booster sets published since 2020: 7,442 cases of "box price h months later /
price then" for h = 3, 6, 9, 12. What the history showed (box market prices, TCGplayer, these 35 months):
- Core booster sets (46 sets): 12 months later the box was higher in 36% of cases, middle case -6%.
- Special sets (36 sets: Rarity Collection, Battles of Legend, Legendary Duelists, 25th Anniversary reprints, Maze
  sets and similar): higher in 66% of cases, middle case +9%.
- Set age and the price trend of the 3 or 6 months before predicted nothing (walk-forward check, no better than a
  coin toss), so they aren't used.
- Walk-forward check of "same kind of set": right 56% / 59% / 60% / 63% of the time at 3 / 6 / 9 / 12 months
  (2,055 / 1,632 / 1,207 / 781 cases), against 50% / 47% / 44% / 42% without the kind of set.
This is one market period (2024 to 2026) and one price source; it says nothing about reprints or ban lists ahead.

**What packs really sell for on Whatnot: no Yu-Gi-Oh data exists publicly.** Defaults are labelled guesses
from sports and Pokemon break guides ([pregradecards](https://pregradecards.com/blog/how-to-buy-cards-whatnot-2026-live-breaks-avoid-scams):
spots total 1.3 to 1.5x box cost; [grand-screen](https://grand-screen.com/tools/break-slot-value-calculator/):
20 to 35% breaker margin):
pack sold live = 100% / 130% / 150% of (box market / packs per box) for low / typical / high, labelled
"Starting guess, not Yu-Gi-Oh data. Replace it with your own Whatnot history." The app's History screen learns
the real numbers from the user's own shows.

## 5. Open questions for the user (from Seller Hub, a few minutes each)
0. Party Purchase, once you have it: does a discount go back to buyers from before it unlocked, and does the order
   list show which sales were party sales?
1. Two orders from one buyer in one show: does each show its own $0.30? (Expected: yes.)
2. One past giveaway in the Ledger: what was the label charge, envelope or package?
3. The current commission tier shown on the Seller Hub home page.
4. Weight of one packed Yu-Gi-Oh pack (decides envelope $0.78-$1.39 vs package $4.47).
