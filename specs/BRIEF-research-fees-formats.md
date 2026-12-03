# Research brief: Whatnot fees + rip formats (station "Fees & Formats")

Project: YGOMath, D:\ClaudeProjects\YGOMath. An app that tells a Yu-Gi-Oh! Whatnot seller whether a pack rip
will make money before running it. Today is 2026-12-02. You are a research station: do NOT write app code.
Read D:\ClaudeProjects\CLAUDE.md rules first (never open secrets; never change other projects).

Write your findings to `D:\ClaudeProjects\YGOMath\research\fees_formats.md`. Every number needs its source URL and
the date you read it (2026-12-02). Write "not confirmed" when a figure can't be confirmed from a primary or
well-sourced page. Prefer Whatnot's own help center / seller pages (help.whatnot.com, whatnot.com). If a page blocks
fetching, try the Zendesk JSON API form (`https://help.whatnot.com/api/v2/help_center/en-us/articles/<id>.json` or
the search endpoint `.../articles/search.json?query=fees`), which has worked before on this PC.

## Part A: Whatnot seller fees (US)
1. Commission (selling fee) percentage. Has it changed recently? Is there a cap or a different rate for some
   categories (TCG / trading cards / sports cards / high-value items)? Any minimum fee?
2. Payment processing: percent + fixed fee. Is it charged on item price only, or item + shipping + tax?
   Is the fixed fee per ORDER (one checkout) or per item? How are several items bought by one buyer in one
   show billed (combined / bundled orders, "shipping once per show")?
3. Fees on giveaways, tips, buyer appreciation; any cost for a giveaway's shipping label (who pays it).
4. Shipping: who buys the label, Whatnot's flat/weight-based shipping profiles, typical cost for a TCG pack
   (ounces), does the seller ever pay shipping, free-shipping promotions, the "shipping covered by seller" options.
5. Boost / promotion / "Promote show" / marketing costs, if any.
6. Seller-funded discounts, coupons, and refund/return handling (who pays fees on a refund; are fees refunded).
7. Payout timing and any payout/withdrawal fee. Sales tax: does Whatnot collect it (marketplace facilitator), is
   commission charged on it.
Give a final table: fee name | rate | applies to | per order or per item | source URL | date | confirmed?

## Part B: Yu-Gi-Oh rip formats on Whatnot
For each format, describe in plain words (the reader isn't a programmer): how it runs, who pays what, what the
buyer gets, what the seller risks, and the numbers a calculator needs as inputs. Include where you saw it
(Whatnot help/policy pages, seller guides, Reddit r/whatnotapp or r/yugioh threads, YouTube descriptions) with URL.
- Single packs: auction (starting price, e.g. $1 starts) and buy-it-now.
- Rip til you hit (RTYH): buyer buys pack after pack until a "hit"; what counts as a hit; variants (seller sets
  a price per pack; the hit goes to the buyer; "chase" bonus).
- Box breaks: random slots vs chosen slots (pick your pack / pick your attribute / type / archetype breaks),
  "pack slots" in a box.
- Pack battles (two+ buyers, best pull wins all cards).
- Hit-or-refund / guaranteed-hit style offers (and whether Whatnot rules allow them).
- Giveaways to keep viewers (buyer-appreciation giveaways, follower giveaways) and their real cost.
- Other common formats (mystery packs, "pulls" with prize tiers, wheel spins, bounty/chase card, "rip and ship"
  vs ship sealed).
- Whatnot rules that limit formats: gambling/lottery rules, random-item ("mystery") rules, chase disclosures.
  Quote the relevant policy page.

When done: put a 10-line summary at the top of the file, then run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
