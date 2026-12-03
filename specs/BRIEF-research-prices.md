# Research brief: card + pack price sources (station "Prices")

Project: YGOMath, D:\ClaudeProjects\YGOMath. An app that tells a Yu-Gi-Oh! Whatnot seller whether a pack rip
will make money. Today is 2026-12-02. You are a research station: do NOT write app code, and do NOT change any
other project. Read D:\ClaudeProjects\CLAUDE.md rules first: never open secret files (tokens, keys, `.env`,
`data/discord_webhook.txt`, `data/phone.json`, `data/whatnot-token.txt`, `data/remote.json` etc.).

Write findings to `D:\ClaudeProjects\YGOMath\research\prices.md` (URL + date 2026-12-02 for every claim;
"not confirmed" where needed).

## Part A: legal, reliable price sources
For each: what it gives (per-card market price, per-printing/rarity, sealed product prices, history), cost,
whether a key/account is needed, rate limits, and what the terms allow (quote the terms). No scraping that breaks
terms.
- TCGplayer API (is it still open to new developers? affiliate route?), TCGplayer market price.
- TCGCSV (tcgcsv.com): daily TCGplayer price dumps; terms; Yu-Gi-Oh category id; group (set) ids; sealed products.
- YGOPRODeck API (`db.ygoprodeck.com/api/v7/cardinfo.php`, `cardsets.php`): per-set `set_price`, card_prices;
  rate limit 20 req/s; image rules. Known issue: set_price can be stale or 0 for new sets.
- Any other (PriceCharting, Cardmarket API = EU only?).
Recommend ONE primary source + a fallback, with reasons.

## Part B: the user's own projects (read only)
1. `D:\ClaudeProjects\Yugioh_NewsBot`: read its CLAUDE.md, CONTRACT.md, README.md, `newsbot/schema.sql`,
   research/SOURCES.md and the code that fetches prices (find it). Report: which price sources it uses (TCGCSV?),
   where its live database lives (card says `%LOCALAPPDATA%\Yugioh_NewsBot\data`), the tables/columns holding
   per-printing prices + dates, whether it stores sealed product prices, and how YGOMath could READ it (read-only
   sqlite open `file:...?mode=ro`) or copy the fetch code. Give exact file paths + function names to copy.
2. `D:\ClaudeProjects\YGO_Website`: does it hold sealed product data / set lists worth copying? (read README,
   CONTRACT.md, research/). Report paths.
3. `D:\ClaudeProjects\Whatnot_Borders`: only the card's notes + `arena.py` (YGOPRODeck use) — NEVER open
   `data/whatnot-token.txt`. Anything reusable (set lists, chase card ranking by rarity)? Report paths.
4. Also check `D:\ClaudeProjects\Card_Business` if it exists (inventory/purchases) — read-only, report only.

## Part C: real sale prices on Whatnot
What do sealed Yu-Gi-Oh packs actually sell for on Whatnot live vs TCGplayer market (auction discount/premium)?
Is there any public data (Whatnot sold listings are not public via API; maybe articles, Reddit threads, seller
YouTube). Give ranges with sources, or "not confirmed". The app will let the user enter low/typical/high and learn
from history, so this is only to set labelled defaults.

When done: a short summary at the top of prices.md, then run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
