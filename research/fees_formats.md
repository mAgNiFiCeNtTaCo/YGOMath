# Whatnot fees + Yu-Gi-Oh rip formats (research for YGOMath)

## Summary (read this first)
1. **Commission (US, Trading Card Games): 8.00%** of the item's sale price only (not shipping, not tax). It drops with 4-week sales: 7.75% at $15,000, 7.50% at $35,000, 7.25% at $50,000, 7.00% at $100,000, 6.75% at $250,000, 6.50% at $500,000+. New structure since 2026-09-21. No minimum commission.
2. **Payment processing: 2.9% + $0.30 per order**, charged on everything the buyer paid: item + buyer-paid shipping + sales tax. In a live show every item won is its own order, so the $0.30 is paid **per item sold** (inferred from three official pages, see A2; check one real receipt).
3. **Texas sellers also pay sales tax on the processing fee** (local rate reduced by 20%, about 6.6% of the fee in Houston). Small, but real.
4. **A $1 pack leaves the seller about $0.42 to $0.57** after fees (worked examples at the end of Part A). The $0.30 fixed fee is the reason $1 starts lose money unless bidding lifts the price.
5. **Shipping is paid by the buyer by default**, once per shipment: the first purchase carries the shipping charge, later purchases in the same show are added to the same package. A pack ships for $0.78 to $1.39 in a plain envelope (if the seller switched that on before the show) or $4.47 as a tracked package under 4 oz.
6. **Giveaways cost the seller the prize plus the shipping label.** No commission or processing fee (it is a $0 order). The label is taken from the seller's balance the moment the giveaway runs.
7. **Not allowed on Whatnot (quoted in Part B):** pack battles / "product wars", wheels, bounties and chase bonuses, guess games, prizes for best pull, any purchase that carries a chance at an extra prize, and breaks with guarantees tied to outcomes.
8. **Allowed:** single packs (auction or buy-it-now), rip-and-ship or ship-sealed "personals", card breaks under the Card Breaks Policy (every buyer gets at least one card per purchase, rules written in the listing or Show Notes, product on camera the whole time), Surprise Sets with a full item list, free giveaways.
9. **"Rip til you hit" is not named in any Whatnot policy page** (not confirmed either way). It is widely listed on Whatnot. On real listings it is ONE purchase at a fixed price; the seller keeps opening packs until the stated rarity shows up. The seller carries the whole risk of a long dry run.
10. **Not confirmed:** payout fee (none is mentioned anywhere), the price of Promote/Boost (the seller picks a budget), the exact label price charged for a giveaway, and whether hit-or-refund offers on a single buyer's packs are allowed.

All pages below were read on **2026-12-02**. Help center pages were read through Whatnot's public help API (`https://help.whatnot.com/api/v2/help_center/en-us/articles.json`); the links are the normal page addresses.

---

## Part A: Whatnot seller fees (US)

### A1. Commission (selling fee)
Source: [Whatnot seller fees](https://help.whatnot.com/hc/en-us/articles/4847069165965-Whatnot-seller-fees) (page updated 2026-12-02).

- **Recent change: yes.** "Our new commission rate structure took effect September 21, 2026 for existing sellers." Sellers who joined later start on the Monday after they get access.
- **How it works:** total sales in a 4-week (28-day) period, all categories added together, set the tier. The tier sets the rate for the NEXT 4-week period. The rate is locked for the whole period. Every period starts from zero.
- **US rates for TCG** (Yu-Gi-Oh is in Trading Card Games):

| Tier | 4-week sales | TCG commission |
|---|---|---|
| Standard | $0 to $14,999 | 8.00% |
| Tier 1 | $15,000 to $34,999 | 7.75% |
| Tier 2 | $35,000 to $49,999 | 7.50% |
| Tier 3 | $50,000 to $99,999 | 7.25% |
| Tier 4 | $100,000 to $249,999 | 7.00% |
| Tier 5 | $250,000 to $499,999 | 6.75% |
| Tier 6 | $500,000+ | 6.50% |

  Sports cards have the same rates as TCG. Other US categories for comparison: Coins 4.00% down to 3.50%; Fashion 8.00% down to 4.50%; Other Collectibles 8.00% down to 5.00%; Other 8.00% down to 4.00%.
- **What it is charged on:** "Whatnot calculates commission on Gross Merchandise Value (GMV), which is the sale price of the item. Shipping and taxes paid by the buyer are not included." Whatnot's own example: $10 item + $4.99 shipping + $0.85 tax = $0.80 commission.
- **Which rate applies:** "For live sales: the rate is based on the category of the show." For shop (non-live) sales, the category of the product. Picking a wrong category to pay less is "fee avoidance" and gets enforcement.
- **Minimum fee:** none stated on the page (confirmed absent on the page; the only fixed amount is the $0.30 in processing).
- **Cap / high-value orders:** 0% commission on the part of a single order's price above $1,500, in Trading Card Games among other categories. Processing still applies to the full amount. Called a "limited-time promotion" that Whatnot can end at any time. Example from the page: $2,000 item = 8% of $1,500 = $120 commission. Source: [Reduced Commission on High-Value Orders](https://help.whatnot.com/hc/en-us/articles/27912945518733-Reduced-Commission-on-High-Value-Orders) (updated 2026-11-21).
- **"As low as 3%":** custom rates for the biggest sellers with an account manager. Not something a seller can apply for.
- **Premier Shop discount:** the old 10% commission discount ended 2026-11-01 in the US.
- **Promotional rates exist** and override the normal rate while they run (new-seller 0% offers, event days). Example: Black Friday 2026-11-27 was 0% commission for all sellers; processing still applied. Source: [Black Friday Weekend Live](https://help.whatnot.com/hc/en-us/articles/50085926560141-Black-Friday-Weekend-Live-Seller-Commission-Promotions). The calculator should let the user type the commission rate.
- **Private shows, local pickup and cancelled orders** do not count toward the tier total.

### A2. Payment processing
Sources: [Whatnot seller fees](https://help.whatnot.com/hc/en-us/articles/4847069165965-Whatnot-seller-fees), [whatnot.com/seller/fees](https://www.whatnot.com/seller/fees), [Seller Weekly Orders Report](https://help.whatnot.com/hc/en-us/articles/36772664621837-Seller-Weekly-Orders-Report).

- **Rate (US, Canada, Australia): 2.9% + $0.30.**
- **Charged on:** "Payment processing fees are calculated on the total order value paid by the buyer, including the item price, buyer-paid shipping, and taxes, plus a fixed transaction fee." The orders report defines the base as "Buyer Paid: ... the sum of the final sale price (after any seller-generated coupons applied), buyer-paid taxes, and buyer-paid shipping."
- **Per order or per item:** Whatnot's public fee page says "2.9% on total order value + $0.30 per order". In a live show each item won is its own order:
  - Orders report: "A shipment can contain multiple orders (i.e., multiple Order IDs)."
  - [Cancel an order before you ship](https://help.whatnot.com/hc/en-us/articles/360061603971-Cancel-an-order-before-you-ship): "Orders must be canceled one item at a time. To cancel an entire bundle, repeat the steps below for each item."
  - [Shipping for buyers in the US](https://help.whatnot.com/hc/en-us/articles/16369289657741-Shipping-for-buyers-in-the-US): "Shipping is calculated and charged as you purchase each item."

  So five $1 packs won by the same buyer in one show = five orders = five $0.30 fees. **Confirmed as "per order"; "each item is one order" is inferred from the three quotes above, not stated in one sentence by Whatnot.** One third-party blog claims the $0.30 is charged once per buyer per show; it cites nothing and conflicts with the pages above. The user can settle it in a minute: Seller Hub > Orders > open two orders from the same buyer in one show > "Receipt and earnings details".
- **Several items, one buyer, one show:** they ship together (see A4) and the buyer pays shipping on the first purchase, then only any increase. For fees this means the first order's processing fee is worked out on item + shipping + tax, and later orders on item + tax only.
- **Listing with quantity (buy-it-now, quantity 5 bought at once):** whether that is one order or five is **not confirmed**.

### A3. Giveaways, tips, buyer appreciation
Sources: [About giveaways on Whatnot](https://help.whatnot.com/hc/en-us/articles/11329417780365-About-giveaways-on-Whatnot) (updated 2026-12-02), [Start a giveaway during your show](https://help.whatnot.com/hc/en-us/articles/11329612850317-Start-a-giveaway-during-your-show), [Seller Weekly Orders Report](https://help.whatnot.com/hc/en-us/articles/36772664621837-Seller-Weekly-Orders-Report), [Receive tips as a seller](https://help.whatnot.com/hc/en-us/articles/15296059461005-Receive-tips-as-a-seller), [Tips Terms and Conditions](https://help.whatnot.com/hc/en-us/articles/15503013555085-Tips-Terms-and-Conditions).

- **Giveaway fees:** no commission and no processing fee are described. A giveaway is a $0 order: "your earnings for this order will always be negative given seller-paid shipping costs are deducted from the $0 price."
- **Giveaway shipping: the seller pays.** "Giveaway shipping costs are deducted directly from the Seller's Whatnot balance when the Giveaway is run. If the Seller's balance doesn't cover the shipping cost, the balance may become negative." "Whatnot doesn't reimburse giveaway shipping costs."
- **How much:** set by the shipping profile (weight) chosen for the giveaway listing. The exact label price charged to the seller is **not confirmed**; the published table in A4 is the best estimate ($4.47 for a package under 4 oz). Whether a giveaway can go in a plain envelope ($0.78) is **not confirmed**.
- **Bundling:** "The item may ship separately or be bundled with the recipient's other purchases." So a giveaway won by someone who already bought can cost little or nothing extra to ship; one won by a non-buyer costs a full label. The seller's free/discounted shipping settings "don't apply to Giveaways".
- **Three giveaway types:** standard (anyone in the show), follower-only, Buyer Appreciation (people who bought after the giveaway was created, plus a free web-form entry in the US and Canada).
- **Rules that cost money if broken:** the prize must be shipped whoever wins; it cannot be downgraded for a non-buyer; unfulfilled giveaways can be billed back at the prize's estimated value.
- **Tips:** "Sellers receive 100% of the tip amount. Whatnot doesn't charge sellers a commission on tips." The tipper pays the processing fee on top. $1 to $100 per tip. Tips cannot be used to sell products or dodge fees (ban risk). Available 3 days after the tip in the US.

### A4. Shipping
Sources: [Shipping for sellers in the US](https://help.whatnot.com/hc/en-us/articles/46768886074765-Shipping-for-sellers-in-the-US) (updated 2026-11-20), [Shipping for buyers in the US](https://help.whatnot.com/hc/en-us/articles/16369289657741-Shipping-for-buyers-in-the-US), [USPS First-Class Mail Letter for sellers](https://help.whatnot.com/hc/en-us/articles/23014988889229-USPS-First-Class-Mail-Letter-FCML-shipping-for-sellers) (updated 2026-12-02), [How Smart Bundling works](https://help.whatnot.com/hc/en-us/articles/16285911553677-How-Smart-Bundling-works), [Offer free or discounted shipping](https://help.whatnot.com/hc/en-us/articles/15788140338957-Offer-free-or-discounted-shipping).

- **Who buys the label:** Whatnot makes a prepaid label for every order; "buyers pay the shipping rates shown below at checkout." The seller prints it and ships within 2 business days. "By default, buyers pay for shipping on Whatnot."
- **Rates are by weight, not distance, up to 5 lb.** What the buyer pays (rates effective 2026-07-31, they "include Whatnot's handling fee"):

| Service | Packed weight | Buyer pays |
|---|---|---|
| Plain envelope (First-Class Mail Letter) | up to 1 oz | $0.78 |
| Plain envelope | over 1 to 2 oz | $1.09 |
| Plain envelope | over 2 to 3 oz | $1.39 |
| Ground Advantage (tracked package) | under 4 oz | $4.47 |
| Ground Advantage | 4 oz to under 8 oz | $4.85 |
| Ground Advantage | 8 oz to under 12 oz | $5.25 |
| Ground Advantage | 12 oz to under 16 oz | $6.75 |
| Ground Advantage | 1 to 5 lb | $7.75 flat |
| Flat Rate box | up to 70 lb | $12.99 (temporary rate "until December") |

- **Plain envelope rules (matter a lot for packs):** the seller must switch it on before the show starts. A shipment qualifies only if it is in Trading Card Games (or sports/entertainment cards, stickers), sold in a live show, **5 or fewer items, 3 oz or less, and worth $20 or less** ("or up to $50 for some shipments"; Whatnot is testing two limits and the seller can't see which one a buyer has). Anything over is upgraded to Ground Advantage automatically. No real tracking, no included insurance, and payout comes 10 days after the label is made (unless the seller has Early Payout). The envelope must be flexible and no more than 1/4 inch thick, so it suits loose cards and probably one or two sealed packs, not a stack.
- **Typical weight for a TCG pack:** Whatnot's own playbook lists "Single cards 0 to 1oz; Booster packs, One slab 1 to 4oz; Booster box 3 to 4 lbs". Source: [Seller Playbook, Sports Cards](https://selleracademy.whatnot.com/seller-playbook-sports). The exact weight of one Yu-Gi-Oh booster pack is **not confirmed** here: weigh one packed.
- **Several items in one show:** purchases by the same buyer in the same show are combined automatically. For TCG items on the 0 to 1 oz profile, the first item counts its full profile weight and each extra item adds only 0.5 oz. The buyer pays shipping with the first purchase and only the difference if the package moves to a higher weight step. Whatnot's example: three clothing items totalling 3 lb 12 oz cost $7.75 once, with "no additional shipping cost" for items two and three.
- **What breaks the bundle:** making the label. "Wait until the show ends to generate labels so eligible purchases can stay bundled together." A purchase after the label starts a new shipment with a new shipping charge.
- **When the seller pays shipping:**
  - The seller's own choice per show: "Seller pays all shipping costs" or "Buyer pays up to a set shipping cost" (seller covers the rest). Not available to every seller. Applies to the lower 48 states.
  - Giveaways (always).
  - Signature confirmation, $4.36, automatic on orders with a subtotal of $500 or more: "The seller pays $4.36 per shipment."
  - Weight corrections by USPS after drop-off are charged to the seller. Using a Priority/Flat Rate box with the wrong label costs "about $20 per package".
  - Refunds (see A6).
- **Insurance:** tracked labels include cover up to $100. Plain envelopes have none.
- **Whatnot-funded free shipping** (first-time buyer offers) exists; who funds each offer is **not confirmed** here.

### A5. Promotion costs
Source: [Promote Tools](https://help.whatnot.com/hc/en-us/articles/34443991672589-Promote-Tools) (updated 2026-12-03 UTC), [Community Boost](https://help.whatnot.com/hc/en-us/articles/30706277083021-Community-Boost).

- **All optional.** Three tools: Promote Full Show (seller sets an hourly budget), Boost (seller enters a bid, lasts up to 15 minutes), Community Boost (paid by past buyers, not by the seller).
- **Price:** no fixed price is published; the seller picks the budget and the app shows a suggested range. **Rate: not confirmed** (it is whatever the user spends; make it a typed input).
- **How it is charged:** "Once your show ends, the final charge will be deducted from your Whatnot Account Balance." Only for impressions actually delivered.
- Sales tax is added to Promotion/Boost charges only for sellers in Hawaii, New Mexico and South Dakota (not Texas).

### A6. Discounts, coupons, cancellations, refunds
Sources: [Create and manage coupons](https://help.whatnot.com/hc/en-us/articles/15668196466189-Create-and-manage-coupons-for-your-shows), [Seller Coupon Terms](https://help.whatnot.com/hc/en-us/articles/15325559154573-Seller-Coupon-Terms-Conditions), [Run a Flash Sale](https://help.whatnot.com/hc/en-us/articles/32761422601869-Run-a-Flash-Sale), [Cancel an order before you ship](https://help.whatnot.com/hc/en-us/articles/360061603971-Cancel-an-order-before-you-ship), [Seller Provided Support for Sellers](https://help.whatnot.com/hc/en-us/articles/26528358542349-Seller-Provided-Support-for-Sellers).

- **Seller coupons:** "As the seller, you cover the cost of the discount." Fixed amount or percentage with a maximum. One use per buyer, one item per show. Fees are charged on the price after the coupon ("Post Coupon Price ... This is the amount on which you are charged commission").
- **Whatnot's own coupons and credits** are not a seller cost (the orders report says "Coupon Cost ... does not include any Whatnot-generated coupons").
- **Flash Sale:** a timed discount on a buy-it-now listing; the seller simply gets the lower price.
- **Seller cancels before shipping:** buyer gets a full refund, "Shipping costs are refunded to whoever paid them", pending earnings are removed. **Cancellation fee: "$3 ... or 3% of the order total, whichever is higher"** when the reason is in the seller's control; the first one is waived. No fee for buyer-requested cancellations or for a break that didn't fill (cancelled through the Break tool).
- **Refund after shipping, handled by the seller:** the seller's ledger is charged "Total payout + buyer paid shipping + payment processing fee" (plus return shipping if the item comes back). In plain words: the seller gives back what they earned, pays the buyer's shipping, and **loses the processing fee; commission is not charged** when the seller resolves it. If Whatnot has to step in, the seller "may be charged for the refund costs above and be required to cover commission."
- **Partial refund:** the seller pays the partial amount.
- Opened packs in a rip are normally sold as final by sellers ("No refunds or cancels once ripped" on real listings); Whatnot's buyer protection still applies to items that don't arrive or aren't as described.

### A7. Payouts and sales tax
Sources: [When you'll get paid for a sale](https://help.whatnot.com/hc/en-us/articles/360061604191-When-you-ll-get-paid-for-a-sale), [Set up and request payouts](https://help.whatnot.com/hc/en-us/articles/360061604151-Set-up-and-request-payouts), [Early Payout Program](https://help.whatnot.com/hc/en-us/articles/4417983584141-Early-Payout-Program), [U.S. Sales Tax Collection on Whatnot](https://help.whatnot.com/hc/en-us/articles/360061196012-U-S-Sales-Tax-Collection-on-Whatnot), [Taxes on Whatnot commissions and fees](https://help.whatnot.com/hc/en-us/articles/32083195713421-Taxes-on-Whatnot-commissions-and-fees) (updated 2026-11-23).

- **When money becomes available (US):** "Within four hours of carrier confirmed delivery." With Early Payout (earned automatically by sellers in good standing): when the label is made. Plain-envelope orders: 10 days after the label.
- **To the bank:** the seller requests a payout; it "typically arrives within one to four business days" (through Stripe).
- **Payout / withdrawal fee:** none is mentioned on any payout page. **Not confirmed as $0** (no page says "free" in so many words).
- **Sales tax:** Whatnot "calculates any applicable sales taxes ..., charges the buyer, and remits the tax owed". The seller never receives it and doesn't remit it. Texas is on the list.
- **Commission on tax:** no (commission is on item price only). **Processing fee on tax:** yes (the 2.9% is on the buyer's total, tax included).
- **Tax on Whatnot's fees, for a Texas seller:** sales tax is charged on the payment processing fee at the local rate "reduced by 20%". Whatnot's example (Houston): $100 of payments, $3.20 processing fee, 6.6% tax = $0.21. No tax on commission in Texas.

### Final fee table (US seller, Trading Card Games)

| Fee name | Rate | Applies to | Per order or per item | Source | Date read | Confirmed? |
|---|---|---|---|---|---|---|
| Commission, standard tier | 8.00% | Item sale price (after seller coupon); not shipping or tax | Per order (each item sold) | [seller fees](https://help.whatnot.com/hc/en-us/articles/4847069165965-Whatnot-seller-fees) | 2026-12-02 | Yes |
| Commission, higher tiers | 7.75% / 7.50% / 7.25% / 7.00% / 6.75% / 6.50% | Same; unlocked by 4-week sales of $15k / $35k / $50k / $100k / $250k / $500k | Per order | same | 2026-12-02 | Yes |
| Commission above $1,500 on one order | 0% on the part above $1,500 | TCG and some other categories; "limited-time" | Per order | [high-value orders](https://help.whatnot.com/hc/en-us/articles/27912945518733-Reduced-Commission-on-High-Value-Orders) | 2026-12-02 | Yes |
| Minimum commission | none | n/a | n/a | seller fees page (none listed) | 2026-12-02 | Yes (absent) |
| Payment processing, percent | 2.9% | Item price + buyer-paid shipping + sales tax | Per order | [seller fees](https://help.whatnot.com/hc/en-us/articles/4847069165965-Whatnot-seller-fees), [orders report](https://help.whatnot.com/hc/en-us/articles/36772664621837-Seller-Weekly-Orders-Report) | 2026-12-02 | Yes |
| Payment processing, fixed | $0.30 | Every order | Per order; each item won live is its own order | [whatnot.com/seller/fees](https://www.whatnot.com/seller/fees) | 2026-12-02 | "Per order" yes; "each item = one order" inferred |
| Sales tax on processing fee (Texas seller) | Local sales tax rate x 0.8 (Houston: 6.6%) | The processing fee amount | Per order | [taxes on fees](https://help.whatnot.com/hc/en-us/articles/32083195713421-Taxes-on-Whatnot-commissions-and-fees) | 2026-12-02 | Yes |
| Sales tax on buyer's purchase | Varies by buyer's address | Collected from the buyer by Whatnot; never the seller's money | Per order | [US sales tax](https://help.whatnot.com/hc/en-us/articles/360061196012-U-S-Sales-Tax-Collection-on-Whatnot) | 2026-12-02 | Yes |
| Shipping label, normal sale | $0.78 to $1.39 envelope; $4.47 under 4 oz; $7.75 for 1 to 5 lb | Paid by the buyer by default | Per shipment (one per buyer per show if labels wait until the show ends) | [US seller shipping](https://help.whatnot.com/hc/en-us/articles/46768886074765-Shipping-for-sellers-in-the-US) | 2026-12-02 | Yes |
| Seller-paid shipping (optional setting) | All of it, or the part above a cap the seller sets | Domestic show orders | Per shipment | [free or discounted shipping](https://help.whatnot.com/hc/en-us/articles/15788140338957-Offer-free-or-discounted-shipping) | 2026-12-02 | Yes |
| Giveaway shipping | Label price for the chosen weight | Paid by the seller when the giveaway runs | Per giveaway (may bundle with the winner's purchases) | [about giveaways](https://help.whatnot.com/hc/en-us/articles/11329417780365-About-giveaways-on-Whatnot) | 2026-12-02 | Who pays: yes. Exact amount: not confirmed |
| Giveaway commission / processing | none described | $0 order | n/a | [orders report](https://help.whatnot.com/hc/en-us/articles/36772664621837-Seller-Weekly-Orders-Report) | 2026-12-02 | Yes (earnings = minus shipping) |
| Tips | 0% to the seller; tipper pays processing | Tip amount | Per tip | [tips](https://help.whatnot.com/hc/en-us/articles/15296059461005-Receive-tips-as-a-seller) | 2026-12-02 | Yes |
| Seller coupon | The discount amount | Paid by the seller; fees then apply to the reduced price | Per order | [coupons](https://help.whatnot.com/hc/en-us/articles/15668196466189-Create-and-manage-coupons-for-your-shows) | 2026-12-02 | Yes |
| Seller cancellation fee | $3 or 3% of order total, whichever is higher (first one waived) | Seller-caused cancellations | Per order | [cancel an order](https://help.whatnot.com/hc/en-us/articles/360061603971-Cancel-an-order-before-you-ship) | 2026-12-02 | Yes |
| Refund after shipping | Earnings back + buyer's shipping + the processing fee (+ return label) | Seller-resolved refunds; commission also if Whatnot steps in | Per order | [seller support](https://help.whatnot.com/hc/en-us/articles/26528358542349-Seller-Provided-Support-for-Sellers) | 2026-12-02 | Yes |
| Signature confirmation | $4.36 | Orders of $500+ (automatic) | Per shipment | [US seller shipping](https://help.whatnot.com/hc/en-us/articles/46768886074765-Shipping-for-sellers-in-the-US) | 2026-12-02 | Yes |
| Promote show / Boost | Seller's own budget | Optional; taken from balance after the show | Per show / per boost | [promote tools](https://help.whatnot.com/hc/en-us/articles/34443991672589-Promote-Tools) | 2026-12-02 | Price not confirmed (variable) |
| Payout to bank | no fee mentioned | n/a | n/a | [payouts](https://help.whatnot.com/hc/en-us/articles/360061604151-Set-up-and-request-payouts) | 2026-12-02 | Not confirmed |

### The formula a calculator needs (one item sold)
```
commission      = commission_rate x item_price_after_coupon
processing      = 0.029 x (item_price_after_coupon + buyer_paid_shipping + buyer_sales_tax) + 0.30
tax_on_fee (TX) = processing x (local_sales_tax_rate x 0.8)
seller_keeps    = item_price_after_coupon - commission - processing - tax_on_fee - seller_paid_shipping
profit          = seller_keeps - cost_of_the_product - packing_supplies
```
Worked examples (8% commission, 8.25% buyer sales tax assumed on item and shipping, Houston seller; arithmetic is mine, rates are Whatnot's):

| Sale | Buyer paid | Commission | Processing | Tax on fee | Seller keeps |
|---|---|---|---|---|---|
| $1 pack, buyer's first purchase, $4.47 shipping | $5.92 | $0.08 | $0.47 | $0.03 | **$0.42** |
| $1 pack, same buyer's later purchase (no new shipping) | $1.08 | $0.08 | $0.33 | $0.02 | **$0.57** |
| $5 pack, later purchase | $5.41 | $0.40 | $0.46 | $0.03 | **$4.11** |
| $10 item + $4.99 shipping + $0.85 tax (Whatnot's own example) | $15.84 | $0.80 | $0.76 | $0.05 | **$8.39** |
| $100 rip-til-you-hit, later purchase | $108.25 | $8.00 | $3.44 | $0.23 | **$88.33** |

Rule of thumb: fees are about 11% of the price plus 30 to 35 cents per item sold.

---

## Part B: Yu-Gi-Oh rip formats on Whatnot

Note on sources: Whatnot's own pages define and limit the formats and are quoted below. For how sellers actually run them I used live Whatnot listings (linked). Web searches for Reddit threads (r/whatnotapp, r/yugioh) on these formats returned nothing usable on 2026-12-02, so no Reddit numbers are quoted. Most public rip-til-you-hit listings found were Pokemon; the mechanics are the same for Yu-Gi-Oh, only the "hit" rarities change.

### The rules that limit every format (read first)

**[Gambling and Purchase-Based Prize Policy](https://help.whatnot.com/hc/en-us/articles/4410443596813-Gambling-and-Purchase-Based-Prize-Policy)** (updated 2026-12-02). Prohibited, in Whatnot's words:
- "Raffles, races, wheels, tombolas, or other randomized results for a prize."
- "Using games for randomizing the distribution of purchases, such as through a Plinko, White Elephant, or Bingo game."
- "Distributing items through mechanisms with unequal odds, such as wheels with weighted slices."
- "Whatnot strictly prohibits sales containing purchase-based prizes, where the purchase of an item qualifies the buyer for a chance to win an additional item (or items), entry into a game, or other prizes."
- "Paid bounties, or other sales where an item purchased also carries a chance at winning an additional item or prize. For example: Offering an extra box of cards if someone gets a holographic card in the break you are conducting; Offering to purchase or trade for a product if hit within a specific show ...; Offering a break with pre-defined guarantees, or bonuses separate from the sealed product that only apply to certain assignments."
- "'Guess games,' 'mapping games,' or other sales offering a prize for someone correctly guessing the contents of a concealed purchase (such as a particular trading card in a sealed pack)."
- "'Wars' or 'Product wars,' or other games where cards or other items purchased are used to compete for a prize."
- "Offering a raffle ticket for a prize each time a buyer makes a purchase, even if no additional cost is required."
- "Adding 'golden tickets' or other items within a break or Surprise Set that further randomizes the team assigned or item received."
- "Advertising a prize for the best card pulled at the end of a day or night"; "Providing a prize for the highest bidder of a stream, triggered at random."
- Allowed: "Follower-only giveaways or other games that do not require a purchase or payment are permitted. Additionally, specific and disclosed rewards that are guaranteed upon purchase are permitted."

**[Card Breaks Policy](https://help.whatnot.com/hc/en-us/articles/34107485220237-Card-Breaks-Policy)** (updated 2026-12-01):
- Definition: "A Card Break is a sale format where the contents of sealed product(s) are split among multiple buyers."
- One buyer, whole product: "The sale of an entire sealed card product (i.e., one pack, box, or case) that is opened live on stream to a single individual must comply with the visibility requirements ... but is not otherwise subject to the remainder of this policy." These are "commonly referred to as 'personals' or 'rip-and-ship'."
- Camera: "The full display of any Card Break must be kept onscreen from the sale of an item to the end of the Break."
- "No prize: Sellers cannot include a prize in their Breaks."
- "Rules must be shared: The rules for any Card Break run must be in Show Notes or in the item listings," including what counts as bulk and how it is handed out.
- "No mechanical or wheel-based randomization ... sellers may not use randomizer wheels. This includes physical wheels, and digital wheels run through third-party websites and streaming software ... this policy applies to any use of a wheel."
- "Every buyer must receive a card: Each buyer must receive, at a minimum, one card for each Card Break purchase."
- "Breaks may not include paid bounties, guarantees, or bonus items tied to specific outcomes or assignments."
- "All product from a Card Break must be opened in the same live show." No selling spots off Whatnot. Unfilled breaks: honor refund requests.
- The seller, family, household and employees may not buy in.

**[Surprise Sets Policy](https://help.whatnot.com/hc/en-us/articles/34107510260237-Surprise-Sets-Policy)** (formerly "Mystery Games"; updated 2026-12-03 UTC): covers a seller-made pool of items handed out at random.
- The show must pick "Surprise Sets" as its primary selling format.
- "Full detailed list required: In the listing description sellers must provide a full detailed checklist of all the items" (brand, name, condition, quantity).
- "You can only sell as many Listings for Surprise Products as there are in the Surprise Set."
- "No prize: Sellers cannot include a prize in their Surprise Set. Sellers also cannot provide or describe the floor, ceiling, or average of the items in their Set."
- Same type of item only (one card game per set). No wheels or machines. Everything stays on screen and is revealed in the show.

**[Professionally Sealed Surprise Products](https://help.whatnot.com/hc/en-us/articles/39618879679757-Professionally-Sealed-Surprise-Products)**: sealed random products may be sold, broken or given away only if the maker is on Whatnot's list. **Konami is on the list**, so official Yu-Gi-Oh packs and boxes are fine. A seller's own sealed "repack" is not, unless that seller's brand is listed.

**Giveaways:** "No purchase necessary: Requiring purchase to win a giveaway is prohibited." Wheels are banned for giveaways too. Source: [About giveaways](https://help.whatnot.com/hc/en-us/articles/11329417780365-About-giveaways-on-Whatnot).

**Listing condition:** sealed packs must be listed with an honest condition (Mint, Near Mint...). Source: [Whatnot TCG Definitions](https://help.whatnot.com/hc/en-us/articles/49913520971533-Whatnot-TCG-Definitions).

### B1. Single packs: auction and buy-it-now
- **How it runs:** the seller holds up a sealed pack and either starts an auction (they choose the starting bid, often $1, and a timer of some seconds) or pins it at a fixed price. Winner chooses "rip" (opened on camera, cards mailed) or "ship sealed". Whatnot's playbook lists the personal formats as "Rip and Ship, Ship Sealed, Individual Pack Auctions" ([Seller Playbook](https://selleracademy.whatnot.com/seller-playbook-sports)). Auction timers: standard (each bid adds seconds) or Sudden Death (no extension) ([Bid on an item](https://help.whatnot.com/hc/en-us/articles/14932924544141-Bid-on-an-item-during-a-show)).
- **Who pays what:** buyer pays the winning bid + shipping (first purchase of the show only, usually) + tax. Seller pays 8% + 2.9% + $0.30 per pack.
- **Buyer gets:** every card in the pack (or the sealed pack). Many sellers mail only the "hits" and send bulk on request; that must be said up front.
- **Seller risk:** the pack selling under cost. At a $1 start the seller keeps about $0.42 to $0.57 if nobody else bids. No pull risk: whatever is in the pack belongs to the buyer.
- **Rule status:** allowed. Must stay on camera from sale to opening.
- **Calculator inputs:** cost per pack; expected or typed sale price (and the floor = starting bid); commission rate; number of packs; share of buyers who are new shipments (affects only the processing fee); plain envelope on/off; any seller-paid shipping.

### B2. Rip til you hit (RTYH)
- **How it runs (from live listings):** the buyer makes ONE purchase at a fixed price or auction. The seller then opens packs of the named set, one after another, until a card of the stated rarity or better appears, then stops.
  - "Rip til you hit an ILLUSTRATION RARE or better. Hits shipped only, bulk upon request. No pack minimum. No refunds or cancels once ripped." Listed at $105. It also lists "Stops" (rarities that end the run) and "Collect all" (lesser hits the buyer keeps along the way). [Listing](https://www.whatnot.com/listing/TGlzdGluZ05vZGU6NTg2Nzk4OTkx)
  - "Rip Til' You Hit: AR Rarity or Better! Please bid responsibly, all sales are final!!" Listed at $28, from a store with 75,000+ sales. [Listing](https://www.whatnot.com/de-DE/listing/TGlzdGluZ05vZGU6MTg2MTM4MjY1Ng==)
  - Variants seen: a pack minimum ("5 Pack Minimum!", [listing](https://www.whatnot.com/listing/TGlzdGluZ05vZGU6NTM1MzYzMzI1)); skipped rarities that don't stop the run ("Rip until you hit a ultra rare or better, skip Vs!", [listing](https://www.whatnot.com/listing/TGlzdGluZ05vZGU6NDY4NjE4NDUw)); multiple hits ("Rip till you hit any TEN Full Art, Gold or SIR! ... No pack minimum, unlimited pack maximum!", [listing](https://whatnot.com/listing/TGlzdGluZ05vZGU6MTgzMjI2NTkzOQ==)).
  - The other variant named in the brief (buyer pays per pack and keeps buying until they hit) is just B1 repeated; the buyer carries the risk and can stop any time. I found no listing describing it, so its wording is **not confirmed**.
- **For Yu-Gi-Oh:** the seller defines the hit, for example "Secret Rare or better" or "Quarter Century Secret Rare". A Yu-Gi-Oh clip on Whatnot mentions a "QCR" rip til you hit ([clip](https://www.whatnot.com/clip/b3a8ff56-0394-473b-b084-3afbafcecae8)); no Yu-Gi-Oh listing with full terms was found.
- **Who pays what:** buyer pays one price. Seller pays fees on that one price (one $0.30) and supplies however many packs it takes.
- **Buyer gets:** the hit, plus whatever the listing says about lesser hits and bulk.
- **Seller risk:** all of it. If a hit shows up in 1 pack out of 6 on average, the average run is 6 packs, but about 1 run in 3 goes past 6 packs, about 1 in 9 goes past 12 and about 1 in 26 goes past 18. Sellers also lose the valuable cards pulled along the way if the listing gives them to the buyer.
- **Rule status: not confirmed.** No Whatnot page names it. It is one buyer and sealed product opened on camera, which the Card Breaks Policy treats as a "personal". The buyer is guaranteed the stated result, which fits "specific and disclosed rewards that are guaranteed upon purchase are permitted". It becomes a violation if anything extra rides on it (a bonus for a certain pull, a prize, a wheel). One reported abuse to avoid: a seller cancelling the order after the buyer pulled a big card ([post](https://x.com/AANCollect/status/2029558088991166540), unverified).
- **Calculator inputs:** price charged; cost per pack; chance that one pack contains a stopping hit (from the Pull Rates station); pack minimum; pack maximum if the seller sets one (and what happens at the cap); which rarities are skipped; whether the buyer keeps lesser hits (their average value per pack is then a cost); commission rate. Outputs worth showing: average packs used, average profit, chance of losing money, worst reasonable case (for example the 95th-percentile run).

### B3. Box breaks
Whatnot's own definitions ([How to buy on Whatnot](https://help.whatnot.com/hc/en-us/articles/360061194792-How-to-buy-on-Whatnot)):
- "Random Spot. Buyers purchase one or more spots (through an auction or Buy It Now). After spots are sold, each spot is randomly assigned a team, character, number, or slot." Whatnot's TCG example: "'Spot 3' might receive all cards featuring Grass-type Pokemon."
- "Pick Your Spot or Pick Your Team. Buyers choose the exact spot they want ... popular teams/characters/spots usually cost more."
- "Hit Draft. The seller reveals all cards or items first. Buyers then purchase a spot in the draft ... Buyers take turns choosing cards/items based on their draft order."
- "Pack Break. Each buyer purchases a specific pack within a box before the box is opened. Once the box is opened, each buyer receives the pack they purchased. Packs are often opened one by one on camera, but some sellers may offer the option to keep your pack sealed."

For Yu-Gi-Oh that gives:
- **Pack slots (pack break):** a 24-pack box sold as 24 numbered slots, by auction or fixed price, random or pick-your-number. Simplest and safest: every buyer gets a whole pack.
- **Pick-your-attribute / type / archetype break:** spots are DARK, LIGHT, Dragon, a named archetype and so on. Every card of that kind goes to that spot's buyer. The listing must say who gets Spell and Trap cards, cards that fit two spots, and what happens to bulk. A spot that receives nothing must still be mailed at least one card per purchase.
- **How it runs in the app:** the Breaks tool makes all spots at once (up to 75 custom spots), supports "Pick Your Team breaks (Auctions or Buy it Nows) or random breaks (Auctions only)", and has a built-in randomizer. It must be managed from a computer. Source: [Breaks feature for sellers](https://help.whatnot.com/hc/en-us/articles/26596362677389-Breaks-feature-for-sellers).
- **Who pays what:** each spot is an order: 8% + 2.9% + $0.30 each. Buyers pay shipping once per show.
- **Seller risk:** spots not all selling (the box can't be opened until every card or pack is accounted for; unsold spots mean refunds on request or the seller keeps those spots' cards), spots auctioned under their share of the box cost, and mailing many small shipments. No pull risk.
- **If a high-value card goes missing in the mail** from a break, Whatnot pays the buyer market value and "may bill back the seller" ([High-Value Card Protection](https://help.whatnot.com/hc/en-us/articles/5522583677837-High-Value-Card-Protection)).
- **Calculator inputs:** box cost; number of spots; price per spot (fixed) or expected average and floor (auction); expected share of spots sold; commission rate; number of different buyers (shipments, envelopes, top loaders); bulk policy.

### B4. Pack battles
- **How it runs elsewhere:** two or more buyers each buy a pack; packs are opened; the best pull (by rarity or price) wins all the cards or a prize pack. Example rule set from a store that runs them on its own site: [Moonshot battle rules](https://moonshotgamestore.com/pages/moonshot-rips-official-battle-ruleset).
- **Rule status on Whatnot: not allowed.** "'Wars' or 'Product wars,' or other games where cards or other items purchased are used to compete for a prize."
- **Calculator:** leave it out, or show it greyed out with the rule.

### B5. Hit-or-refund and guaranteed-hit offers
- **Idea:** "if your pack has no hit, you get your money back / a free pack / a bonus card".
- **Rule status:** in a break, **not allowed** ("Breaks may not include paid bounties, guarantees, or bonus items tied to specific outcomes or assignments"; "Offering a break with pre-defined guarantees"). A bonus item when a pull misses or hits is a purchase-based prize ("an item purchased also carries a chance at winning an additional item"), so **not allowed** for single packs either. A plain money-back promise on one buyer's own pack is not named anywhere: **not confirmed**, and risky.
- **The allowed way to "guarantee" something:** a fixed, stated extra that every buyer gets ("every pack purchase comes with one holo from this stack" shown and described), or rip til you hit.
- **Calculator inputs if modelled:** price; pack cost; chance of a hit; cost of the fixed extra per sale.

### B6. Giveaways to keep viewers
- **How they run:** the seller lists a prize, starts the giveaway, viewers tap to enter, Whatnot picks the winner at random within 5 minutes. Once started it can't be paused or cancelled. Types: standard, follower-only, Buyer Appreciation (buyers plus free web-form entries). Sellers may announce targets ("giveaway at 100 viewers / at $500 in sales").
- **Real cost per giveaway:** prize cost + the shipping label (about $4.47 for a small tracked package if it ships alone; little or nothing extra if the winner also bought and it rides in their package) + envelope and top loader. No Whatnot fee.
- **Rules:** prize stated before it runs; must ship whoever wins; no purchase can be required; cannot be a raffle buyers pay into; no wheels. "Official Rules" must be posted ([Giveaway rules & requirements](https://help.whatnot.com/hc/en-us/articles/14349906179597-Giveaway-rules-requirements)).
- **Calculator inputs:** giveaways per show; prize cost each; label cost each; share of winners who also bought (bundled, so no separate label).

### B7. Other formats
| Format | What it is | Whatnot rule status |
|---|---|---|
| Rip and ship vs ship sealed | The buyer's choice after buying a pack or box. Ripping means lighter mail (hits only, often an envelope); sealed means a tracked package | Allowed |
| Mystery packs made by the seller (a pool of singles or packs handed out at random) | A Surprise Set | Allowed only with the Surprise Sets format label, a full checklist, one listing per item, no floor/ceiling/average talk |
| Pull games / "pulls" with prize tiers (pick a numbered sleeve, some hold big cards) | A Surprise Set if every pull is a listed item of the same type | The prize-tier pitch is the problem: no "prize", no floor/ceiling, no "cascading" into another game ("Games that provide a chance to receive an item from, or entry into, a different game such as 'cascading' Surprise Sets or pull games") |
| Wheel spins | Spin decides what you get | Not allowed, physical or digital |
| Bounty / chase card ("pull X and I'll buy it / add a box") | Extra reward tied to a pull | Not allowed |
| Best pull of the night prize | Reward for the top hit | Not allowed |
| Guess the pull for a prize, as a paid game | Prize for guessing a concealed purchase | Not allowed. A free guessing game in chat with no purchase and no prize tied to buying is a different thing |
| Golden ticket inserted into a break | Extra randomizer | Not allowed |
| Raffle / "razz" for a box | Paid entries for a chance | Not allowed |
| Third-party sealed repacks | Sealed mystery product by a repack company | Only brands on Whatnot's list |
| Tips | Viewers send $1 to $100 | Allowed; cannot be payment for product |
| Coupons, Flash Sales, free or capped shipping | Seller-funded discounts | Allowed; all are seller costs |

### What the calculator should treat as fixed vs typed
- **Fixed (from Whatnot, dated 2026-12-02):** 2.9% + $0.30 per order; commission base = item price; processing base = item + buyer shipping + tax; shipping table in A4; cancellation fee $3 or 3%; signature fee $4.36 at $500+.
- **Typed by the user, with these defaults:** commission rate 8% (tier or promo can change it); buyer sales tax rate about 8% (it varies by buyer; it only moves the processing fee by a few cents); seller's local sales tax rate for the Texas tax-on-fee (8.25% in Houston); plain envelope on/off; seller-paid shipping setting; promotion spend; supplies per shipment.
- **From the other stations:** pull rates per set (chance of a hit per pack), card and sealed prices.

### Open questions for the user to settle from their own Seller Hub
1. Two orders from one buyer in one show: does each show its own $0.30? (Expected: yes.)
2. One past giveaway in the Ledger: what was the label charge, and was it an envelope or a package?
3. Current tier and commission rate shown on the Seller Hub home page.
4. Is "Seller pays shipping" / "Buyer pays up to" available on this account?
