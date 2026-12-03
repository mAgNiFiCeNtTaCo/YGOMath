# Price sources for YGOMath (station "Prices")

Researched 2026-12-02. Every web claim below was read on 2026-12-02 unless another date is given. "Not confirmed"
means I could not read the source myself today.

## Summary

- **Primary source: TCGCSV** (https://tcgcsv.com). Free, no key, a daily copy of TCGplayer's own data, and it has
  what YGOMath needs in one place: TCGplayer market price for every printing (set code + rarity + edition) AND for
  sealed boxes and packs. Checked live today: Beyond the Brave booster box market $50.21, booster pack $2.20.
- **Fallback:** the last prices YGOMath saved itself (shown with their age) plus typing a price by hand. YGOPRODeck
  is only a rough last resort: its per-printing `set_price` is stale or 0 and it has no sealed prices.
- **Shortcut already on this PC:** Yugioh_NewsBot syncs TCGCSV every day into
  `%LOCALAPPDATA%\Yugioh_NewsBot\data\newsbot.db` (57,389 per-printing prices, last sync 2026-12-03T02:00Z).
  YGOMath can read it read-only for singles and make zero extra web requests. It does **not** store sealed
  prices (the code skips them), so YGOMath must fetch sealed itself: 2 small requests per set.
- **TCGplayer's own API is closed** to new developers; its affiliate program gives links, not data. PriceCharting
  costs $49/month and forbids use in an app others use. Cardmarket is euros/Europe and not taking API applications.
- **Whatnot sale prices: no Yu-Gi-Oh data exists publicly.** Defaults below are guesses from sports/Pokemon break
  guides and must be labelled as such. The real answer is the user's own order history (Whatnot Seller API or
  Seller Hub export).
- The one real risk with TCGCSV: it is one person's hobby project and could stop. Keep every fetched price on disk.

---

## Part A: price sources

### A1. TCGCSV (recommended primary)

| | |
|---|---|
| What it is | "a public entrypoint for information from TCGplayer's API including categories, groups, products, and prices" (https://tcgcsv.com/) |
| Cost / key | No cost or key is mentioned anywhere on the site. Funded by Patreon: "become a member on Patreon to help keep the lights on" (https://tcgcsv.com/) |
| Yu-Gi-Oh category | `categoryId` 2, name "YuGiOh" (https://tcgcsv.com/tcgplayer/categories) |
| Sets ("groups") | https://tcgcsv.com/tcgplayer/2/groups : 661 groups today. Fields: `groupId, name, abbreviation, isSupplemental, publishedOn, modifiedOn, categoryId` |
| Products of a set | `https://tcgcsv.com/tcgplayer/2/{groupId}/products` : `productId, name, cleanName, imageUrl, url, modifiedOn, presaleInfo, extendedData` |
| Prices of a set | `https://tcgcsv.com/tcgplayer/2/{groupId}/prices` : `productId, lowPrice, midPrice, highPrice, marketPrice, directLowPrice, subTypeName` (USD) |
| Updates | "All content updates everyday around 20:00:00 UTC" (home); "updated exactly once per day. There is no benefit to polling the files more frequently." (https://tcgcsv.com/docs). Today's stamp: `2026-12-02T20:05:44+0000` (https://tcgcsv.com/last-updated.txt) |
| History | Daily archives since 2024-02-08: `https://tcgcsv.com/archive/tcgplayer/prices-YYYY-MM-DD.ppmd.7z`, 2-4 MB a day, needs 7-Zip (https://tcgcsv.com/faq) |

**Newest groups today** (groupId, name, code, release): 24960 Structure Deck: HERO Force SDHF 2027-02-26;
24944 Immortal Phoenix IMPH 2027-01-29; 24822 Glorious Victors GLVI 2026-12-04; 24808 Magnificent Maestros MAMS
2026-11-13; 24806 Ultimate Tournament Pack 2 UP02 2026-11-04; 24815 Beyond the Brave BETB 2026-10-09; 24707
Magnificent Monsters MAMO 2026-09-04; 24679 Legendary Arc-V Decks LAVD 2026-08-07; 24675 Chaos Origins CORI
2026-07-03; 24621 Battles of Legend: Glorious Gallery BLGG 2026-06-05; 24581 Blazing Dominion BLZD 2026-05-08
(https://tcgcsv.com/tcgplayer/2/groups).

**Sealed products are in the same lists.** "TCGplayer uses products to represent sealed boxes, packs, code cards,
individual trading cards, and more!" (https://tcgcsv.com/docs). There is no sealed/single flag. A card has
`extendedData` entries `Number` (set code) and `Rarity`; a sealed item has neither (it has `Description` and
`UPC`). Checked live today with 4 requests:

| Set (group) | Product | productId | low | mid | market | high | Pre-order |
|---|---|---|---|---|---|---|---|
| Beyond the Brave (24815) | Booster Box [1st Edition] | 711263 | 41.97 | 59.46 | **50.21** | 129.31 | no |
| | Booster Pack [1st Edition] | 711264 | 1.95 | 4.06 | **2.20** | 5.99 | no |
| | Tuck Box (Retail Exclusive) | 725351 | 25.00 | 30.99 | **31.49** | 59.00 | no |
| Glorious Victors (24822) | Booster Pack [1st Edition] | 713237 | 3.20 | 6.63 | **8.97** | 6.64 | yes |
| | Booster Box [1st Edition] | 713238 | 50.00 | 62.88 | **56.11** | 76.71 | yes |

Sources: `https://tcgcsv.com/tcgplayer/2/24815/products` + `/prices`, `https://tcgcsv.com/tcgplayer/2/24822/products`
+ `/prices`. Sealed rows use `subTypeName` "Normal". Things this shows:
- Box market / 24 packs = $2.09 for Beyond the Brave, close to the pack's own market price ($2.20).
- Pre-order prices are unreliable: the Glorious Victors pack shows a market price ($8.97) above its own high
  listing ($6.64). Label anything with `presaleInfo.isPresale` and don't trust it for profit math.
- Packs per box is only in the free-text `Description` ("Each Box contains 24 ... Booster Packs"), not a field.

**What the price fields mean** (https://tcgcsv.com/docs): `lowPrice` "The lowest listed price of a card sans
condition. Does not include shipping."; `midPrice` "Median listing price."; `marketPrice` can be empty: "Extremely
low sales volume will result in the market price yielding null or behaving slowly."; a price row must be joined on
`productId` plus `subTypeName` ("1st Edition", "Unlimited", "Limited", "Normal"). No per-condition prices. Use
`marketPrice`; the FAQ says "the highPrice isn't very useful" (https://tcgcsv.com/faq, as recorded in
`D:\ClaudeProjects\Yugioh_NewsBot\research\SOURCES.md` on 2026-11-02).

**Rules** (all https://tcgcsv.com/docs unless noted):
- "Set a custom User-Agent header for all requests" / "Requests with generic or missing User-Agents may be blocked."
- "Include a time.sleep(100ms) in your update loop." / "If you exceed a reasonable request-per-second threshold,
  your IP will be temporarily throttled for 10 minutes."
- "Applications that make more than 10,000 requests in a 24 hour period may be banned."
- "Check last-updated.txt first." / "Only trigger a full sync if the timestamp is newer than your last successful pull."
- "Save the responses to disk, store the results in a DB, etc." / "Don't make requests to TCGCSV directly from
  user-facing applications." (So: the app's server fetches and stores; the page reads the app's own copy. A browser
  can't call it anyway: "TCGCSV is unfortunately configured with a restrictive CORS policy.")
- Archives: "Please do not download an archive again once you have it."
- Permission (https://tcgcsv.com/faq): "How do I get permission to use TCGCSV? You don't. Permission is implicit."
  Attribution: "Nope. A link thanking TCGCSV is always appreciated."
- There is no licence or terms page. The nearest wording on money (https://tcgcsv.com/faq): "You must be very
  careful in this space if you are seeking to profit." and "Self-serving digital products seeking to profiteer or
  needlessly seek rent from the community in any fashion are generally shutdown." A private tool for the owner's
  own selling is not that; selling YGOMath or its price data to others would need a fresh look.
- Who runs it: "This website is just a hobby and a one-man show." (FAQ). No promise about how long it will run.
- TCGplayer's view of TCGCSV: not stated anywhere on the site. Not confirmed.

### A2. TCGplayer API and "market price"

- Closed: "We are no longer granting new API access at this time. Existing users must adhere to the terms of
  service that govern the use of our API" (https://docs.tcgplayer.com/docs/getting-started). No date given.
- Affiliate route gives links only: "Our Affiliate Program currently operates through the Impact Affiliate
  Program"; affiliates "can create links to specific products or tools on TCGplayer and earn a commission"
  (https://docs.tcgplayer.com/docs/tcgplayer-affiliate-program). Nothing there grants pricing data.
- Market price = recent real sales: "the average price of recent sales through TCGplayer for a specific product in
  a specific condition" (https://help.tcgplayer.com/hc/en-us/articles/201914668-Pricing-Guidelines, from a search
  result summary; the page itself refused my reader, so treat the exact wording as not confirmed). The window and
  weighting are not published.
- Scraping tcgplayer.com: its Terms of Service pages answered 403 to my reader. NewsBot's notes quote, second-hand,
  "You agree not to crawl, scrape or spider any of our websites without express permission from us"
  (`D:\ClaudeProjects\Yugioh_NewsBot\research\SOURCES.md` line 33, 2026-11-02). Not confirmed first-hand. Don't
  scrape it; the Apify "TCGplayer scraper" tools that searches turn up are exactly that.
- Rate limits and API terms: pages returned 404/403. Not confirmed (and moot, with no new keys).

### A3. YGOPRODeck API

Source for all quotes: https://ygoprodeck.com/api-guide/
- Free, no key mentioned: "our API is and always will be completely free to use".
- "The rate limit is 20 requests per 1 second" / "If you exceed this, you are blocked from accessing the API for 1 hour."
- Images: "Do not continually hotlink images directly from this site. Please download and re-host the images
  yourself. Failure to do so will result in an IP blacklist." / "Please only pull an image once and then store it locally."
- Data: "Please download and store all data pulled from this API locally". `cardinfo.php` is "cached for 2 days".
- Prices: `card_prices` (cardmarket in €, tcgplayer, ebay, amazon, coolstuffinc in $) is "the lowest price found
  across multiple versions of that card", so it is the cheapest printing, never the chase one. `card_sets[]` has
  `set_name, set_code, set_rarity, set_rarity_code, set_price`. How often prices update: not stated.
- `cardsets.php`: `set_name, set_code, num_of_cards, tcg_date`. `cardsetsinfo.php?setcode=` : one printing.
- Sealed product prices: none. `tcgplayer_data` "has been removed" (changelog, 3 September 2026).
- Commercial use / attribution: not stated. No terms page (https://ygoprodeck.com/terms-of-service/ is a 404).
- Known problem, measured by NewsBot on 2026-11-02: `set_price` was 0 for most printings and wrong for others
  (Called by the Grave DUDE-EN044 $3.68 there vs $1.57 TCGplayer market)
  (`D:\ClaudeProjects\Yugioh_NewsBot\research\SOURCES.md` lines 62-65).
- Use for YGOMath: the card list, set list, release dates and pictures. Not prices.

### A4. PriceCharting

- "You must have a paid subscription to access the API." Legendary tier "$49 /month" has "Full access"; Collector
  "$6 /month" has "No access" (https://www.pricecharting.com/api-documentation,
  https://www.pricecharting.com/pricecharting-pro).
- "The API is limited to 1 call every second." / "Historic prices and historic sales are not supported."
- Prices come from eBay: "We monitor every eBay sale for YuGiOh Cards." (https://www.pricecharting.com/category/yugioh-cards)
- "The API and CSV data are licensed for internal use only." / "Price Data cannot be used in any software,
  application, or system that is accessible to third parties" without written permission
  (https://www.pricecharting.com/page/terms-of-service). Data "must be purged after your subscription has ended."
- Sealed Yu-Gi-Oh boxes in the API: not confirmed.
- Verdict: paid, eBay-based, more restrictive, no gain over TCGCSV. Skip.

### A5. Cardmarket

- Europe, prices in euros. API: "not currently accepting applications" and access is "restricted to professional
  sellers" (https://help.cardmarket.com/en/cardmarket-api and https://api.cardmarket.com/ws/documentation, from a
  search result summary; every Cardmarket page refused my reader today with 403/404/410). Not confirmed first-hand.
- Free daily price-guide files exist (`https://downloads.s3.cardmarket.com/productCatalog/priceGuide/price_guide_3.json`,
  seen by NewsBot 2026-11-03) but have no set code or rarity, and their terms have never been read
  (`D:\ClaudeProjects\Yugioh_NewsBot\research\SOURCES.md` lines 232-241).
- Verdict: wrong market for a US Whatnot seller. Skip.

### A6. Others seen

- "TCG API" (tcgapi.dev): a third-party paid service that says it covers Yu-Gi-Oh including sealed, free tier 100
  requests/day "for non-commercial use", paid from $9.99/month (https://tcgapi-site.pages.dev/games/yugioh, search
  result summary only). Where it gets TCGplayer data and on what terms: not confirmed. Not recommended.
- eBay sold listings: automated access banned by eBay's user agreement (NewsBot SOURCES.md line 40, 2026-11-02).
- YugiohPrices.com: domain dead (NewsBot SOURCES.md line 47, 2026-11-02).

### Recommendation

1. **Primary: TCGCSV `marketPrice`**, for singles and sealed. Reasons: it is TCGplayer's own recent-sales price
   (the number US buyers and sellers quote), it is the only allowed source with per-printing AND sealed prices,
   free, no key, and NewsBot has run it daily since 2026-11-03 without trouble.
2. **Fallback, in order:** (a) YGOMath's own last saved price, shown with its date; (b) a price the user types;
   (c) YGOPRODeck card-level `tcgplayer_price`, marked "rough: cheapest printing".
3. Show `lowPrice` next to market for sealed: what a box could be re-bought for today matters to a rip decision.
4. Flag pre-order rows and empty market prices instead of filling them in.

---

## Part B: the user's own projects (read only, nothing changed)

### B1. Yugioh_NewsBot

**Sources it uses for prices**
- TCGCSV for per-printing USD prices, stored with `source='tcgplayer'`
  (`D:\ClaudeProjects\Yugioh_NewsBot\newsbot\sources\tcgcsv.py`; CONTRACT.md "Decision 1", line 108).
- YGOPRODeck `card_prices` for card-level prices (`set_code=''`), sources `tcgplayer` and `coolstuffinc`
  (`newsbot\sources\ygoprodeck_cards.py`). eBay/Amazon asking prices are not stored.

**Live database**: `%LOCALAPPDATA%\Yugioh_NewsBot\data\newsbot.db` (160.8 MB, SQLite, WAL mode). Path logic:
`newsbot\paths.py` `live_data_dir()`, `db_path()`. Opened read-only today:

| | |
|---|---|
| cards / printings / sets | 14,735 / 62,304 / 1,057 |
| `price_last`, tcgplayer per printing | 57,389 rows, last seen 2026-12-03T02:00:01Z |
| `price_last`, tcgplayer card-level | 14,176 rows |
| `prices` history, tcgplayer | 542,594 rows, from 2026-11-03T06:16:13Z |
| last TCGCSV sync | data stamp 2026-12-02T20:05:44Z, run 2026-12-03T02:00Z, OK (57,154 items) |

The same folder holds secrets (`discord_webhook.txt`, `phone.json`): open only `newsbot.db`.

**Tables** (`D:\ClaudeProjects\Yugioh_NewsBot\newsbot\schema.sql`):
- `price_last(card_id, set_code, rarity, source, price_usd, taken_at, stored_at)`: newest price per printing. This
  is the one to read. `taken_at` = when last seen.
- `prices(id, taken_at, card_id, set_code, rarity, source, price_usd)`: history, a row only when the price changed
  (plus one every 7 days).
- `printings(set_code, rarity, card_id, set_name, rarity_code)`; `cards(card_id, name, ...)`;
  `sets(set_name, set_prefix, tcg_date, num_cards, kind, ...)`.
- `meta` key `tcgcsv_tcgplayer_presale`: JSON list of sets still on pre-order (prefix, group_id, release_date).

**Gotchas when reading it**
- `rarity` carries the edition: "Ultra Rare" = 1st Edition (or the only edition), "Ultra Rare (Unlimited)" when
  both are sold, "(Extended Art)" etc. for variants (docstring of `tcgcsv.py`, rules in `newsbot\sources\_rarity.py`).
- TCGplayer and YGOPRODeck name some rarities differently (`RARITY_ALIASES` in `tcgcsv.py`).
- A missing or 0 price is never stored (`db.clean_price`), so "no row" means unknown, not free.
- **Sealed products are not stored.** `tcgcsv.py` lines 236-240: a product with no `Number` or `Rarity` is counted
  as `sealed_skipped` and dropped. The schema has no sealed table.
- Card-level rows (`set_code=''`) are the cheapest printing. For pack math use only rows with a set code.

**How YGOMath can read it** (no web requests, always a day fresh while the NewsBot task runs):

```python
con = sqlite3.connect("file:" + db_path.as_posix() + "?mode=ro", uri=True, timeout=10)
con.execute("""SELECT p.set_code, p.rarity, c.name, p.price_usd, p.taken_at
               FROM price_last p JOIN cards c USING (card_id)
               WHERE p.source='tcgplayer' AND p.set_code LIKE 'BETB-%'""")
```

Tested today; top rows for BETB: The Great Gallant Bandit Starlight Rare (Extended Art) $252.89, Red-Eyes Black
Dragon Exceed Starlight Rare (Extended Art) $249.68. Check `taken_at` and the `tcgcsv_tcgplayer_synced_at` meta
value, and fall back to YGOMath's own fetch when they are old or the file is missing. This makes YGOMath depend on
another project's schema: NewsBot's CONTRACT.md says the schema changes only by agreement, so name YGOMath there as
a reader (ask first; that is a change to another project).

**Code worth copying if YGOMath fetches for itself** (all in `D:\ClaudeProjects\Yugioh_NewsBot\newsbot\`):
- `http.py` class `Fetcher` (`get`, `_wait_turn`, `_request`): custom User-Agent, per-host delay
  (`HOST_INTERVALS`, tcgcsv.com 0.2 s), disk cache with ETag, retries, robots check. Standard library only.
- `sources\tcgcsv.py`: `fetch()` (last-updated check, 20-hour minimum, daily request cap, products only when a
  group's `modifiedOn` changed), `_ext()` (extendedData to dict), `_parse_updated()`, `_results()`, class `_Join`.
  For sealed, flip the test at lines 236-240: keep the products that have no `Number`.
- `sources\_rarity.py`: `base_rarity`, `variants`, `rarity_key`, `plain_edition`, `strip_variants`.
- `db.py`: `clean_price()`, class `PriceStore` (store on change).
- Test fixtures: `tests\fixtures\sources\tcgcsv_tcgplayer.{groups,products,prices}.json`, `.last-updated.txt`.

### B2. YGO_Website

- No price data and no sealed price list. By its own rule nothing is invented: prices are typed by the owner.
- Worth copying: `D:\ClaudeProjects\YGO_Website\research\konami.md` section B3 (lines 220-253): where sealed facts
  come from, with worked examples. Konami product pages give MSRP, set size and pull wording (Glorious Victors:
  "MSRP $4.49 per Pack", "Each pack contains 7 cards: 1 foil card per pack, 6 Rare cards per pack"), TCGCSV gives
  product ids and UPCs (GLVI box 713238, pack 713237; MAMS box 715296, display 711214, pack 715297). It also warns
  that TCGCSV UPCs can be wrong.
- `D:\ClaudeProjects\YGO_Website\db\seed_upcoming.sql`: upcoming US releases with dates and MSRP.
- `D:\ClaudeProjects\YGO_Website\tools\carddata.py` and `data\cache\cardinfo.json`, `cardsets.json`: a YGOPRODeck
  download and its cached copy (set list with codes and dates).

### B3. Whatnot_Borders (`arena.py` and the card only; token file not opened)

- `D:\ClaudeProjects\Whatnot_Borders\arena.py`: `RARITIES` / `RANK` (lines 51-69), a best-first rarity order from
  Quarter Century Secret Rare down to Common, and `rarity_id()` (line 72), which maps YGOPRODeck's rarity wording
  to those ids. Handy for sorting a set's hits in YGOMath.
- `Arena.set_cards()` / `_set_cards()` (lines 367-385): every card of a set, ranked by rarity first and price
  second, because YGOPRODeck's price is 0 for new sets. `Arena.update_db()` (line 215) downloads the card list
  from `cardinfo.php` and `cardsets.php` to disk.
- No prices worth reusing: it only has YGOPRODeck's card-level number.
- From the brain's shared lessons (2026-11-08): the Whatnot Seller API gives a seller their own orders and order
  items. That is the route to real sold prices for Part C. The token lives in a secret file; YGOMath needs the
  user's OK and its own setup to use it.

### B4. Card_Business (report only)

- The owner's own bookkeeping database (private; its figures are left out of this public copy).
- `purchases` table (CONTRACT.md lines 56-71): `date, item` (e.g. "Rarity Collection 5"), `product_line`,
  `item_type` (`Booster box`, `Case`, `Packs`, ...), `source`, `quantity`, `cost_cents`, `shipping_cents`,
  `tax_paid_cents`, `total_cents`, `status` (`In stock`, `Opened/ripped on stream`, `Sold`). This is the user's
  true cost per box: better than any market price for "what did this rip cost me".
- `sales` table (lines 73-89): `kind` (`payout`/`sale`), `gross_cents`, `platform_fees_cents`, `net_cents`,
  `show_name`, `description`. Whether the sale rows name the product sold per pack: not checked (I did not
  open the database). `docs\WHATNOT_EXPORTS.md` describes Whatnot's export files.
- YGOMath could read it read-only for box costs, with the user's OK. Not needed for a first version.

---

## Part C: what packs really sell for on Whatnot

**No Yu-Gi-Oh data found.** About 20 searches turned up nothing that compares Whatnot sold prices for Yu-Gi-Oh
sealed product with TCGplayer. Reddit did not surface. Whatnot "doesn't publish sold prices by card"
(https://www.underpriced.app/blog/selling-pokemon-cards-on-whatnot-guide-2026), and "A card sold in a live break
or live auction never touches a comp database the way an eBay sale does."
(https://thecardshopfinder.com/blog/live-selling-card-market-data/). Scraper tools for Whatnot exist; they break
its terms and are not used here.

Nearest evidence, none of it Yu-Gi-Oh (quotes were pulled by a page reader, not checked by eye):

| Claim | Source | Kind |
|---|---|---|
| "A break sells for more than the box costs — that gap is the breaker's fee, and it is usually 20–35%." | https://grand-screen.com/tools/break-slot-value-calculator/ | calculator site, no data |
| "Total spot prices should = Box cost × 1.3 to 1.5"; over 2x is a red flag | https://pregradecards.com/blog/how-to-buy-cards-whatnot-2026-live-breaks-avoid-scams | buyer guide, sports |
| "start auctions at 60–70% of eBay sold comp"; "The live format will push the final price toward or above comp." | same page | advice, sports |
| Break prices "on average, 40% higher than" the top comparable; singles "57% above comps" | https://breaksandtakes.substack.com/p/the-problem-with-whatnot-and-what | one author, small sample, sports |
| "The team debated the risk of $1 starts on sealed product, knowing they might make losses." | https://selleracademy.whatnot.com/aamintcards-seller-spotlight | Whatnot's own seller story, sports, no numbers |
| "If you need $5 to profit on a pack but only get $4, that dollar isn't lost..." | https://selleracademy.whatnot.com/collectibletags-seller-spotlight | Pokemon seller, made-up example |
| A $1 start "means one bid sells the card for $1" | https://www.underpriced.app/blog/selling-pokemon-cards-on-whatnot-guide-2026 | Pokemon guide |

**Suggested starting defaults** (buyer's winning price, before fees and shipping):

| Setting | Low | Typical | High | Confidence |
|---|---|---|---|---|
| Sealed booster box sold at auction, % of TCGplayer market | 70% | 95% | 110% | Not confirmed (judgement) |
| One pack sold in a live rip, % of (box market price / packs per box) | 100% | 130% | 150% | Weak: by analogy with sports breaks, not confirmed for Yu-Gi-Oh |

Reasoning: a sealed box has a price anyone can look up, so the big sports premiums should not carry over; the low
end is a $1 start in a quiet room. Pack rips sell entertainment as well as cardboard, which is where the 1.3-1.5x
figures come from. Yu-Gi-Oh rooms may be smaller and cheaper than sports rooms: unknown.

Label to show in the app: "Starting guess from sports and Pokemon break guides. No Yu-Gi-Oh data was found.
Replace it with your own Whatnot history."

Fees: the official Whatnot fee pages returned 403 today; third parties agree on 8% + 2.9% + $0.30. Not confirmed
here; the fees station owns that number.

---

## Not confirmed / open

- TCGplayer Terms of Service wording on scraping, and the exact market-price definition (pages blocked my reader).
- Cardmarket API status and price-guide terms (all pages blocked).
- Any Yu-Gi-Oh-specific Whatnot price ratio.
- TCGCSV has no written licence; its future is one person's goodwill.
- Whether NewsBot should start storing sealed prices itself (a change to that project: ask the user).
