# Yu-Gi-Oh! TCG pull rates (English product)

Checked 2026-12-02 by the "Pull Rates" research station. Machine-readable copy: `pull_rates.json` (same folder).
Every source below was read on 2026-12-02.

## Summary

- **Konami publishes no odds for core booster sets.** Its pages give the set list (how many cards exist in each
  rarity) and, for some products, what is in each pack. Real odds exist only for the Rarity Collection /
  Quarter Century family ("1 in 4" Secret slot, "1 in 6" Ultra slot) and for fixed-content products.
- **Core set box (100-card sets): 24 packs x 9 cards, 12 boxes per case.** One foil per pack. The foil is a
  Secret Rare about 1 pack in 12, an Ultra Rare about 1 in 6, otherwise a Super Rare. That averages **2 Secret,
  4 Ultra, 18 Super per box**. These are averages, not a guarantee: nobody documents a fixed count per box.
- **Starlight Rare in 2025-2026 core sets: roughly 1 per 3 boxes** (two small tallies: 4 in 13 boxes and 4 in
  10 boxes; 8 Starlights in 552 packs together, about 1 pack in 69). Each core set has 25 Starlight cards, so a
  specific one is about 1 in 1,700 packs. Treat as a rough estimate.
- **Quarter Century Secret Rare (QCSR) is gone from core sets.** It ran from Duelist Nexus (July 2023) to
  Alliance Insight (May 2025). Starlight replaced it "at about the same rate" (Konami's words). Published QCSR
  guesses range from 1 per 4 boxes to 1 per 12 boxes, none with a sample. Not confirmed.
- **December "small" sets (Phantom Revenge, Glorious Victors): 24 packs x 7 cards**, 1 foil + 6 Rares per pack.
  Odds inside the foil slot (Collector's Rare, Starlight, Secret): not confirmed, no tally found.
- **Rarity Collection V (RA05, the best-selling set of 2026): 24 packs x 5 cards.** Every pack: 1 variant-art
  card, 1 Super, 2 Ultras (each 1 in 6 to be Ultimate or Collector's), 1 Secret (1 in 4 to be Platinum or
  Starlight). These odds are official.
- **Fixed-content products need no odds maths:** Battles of Legend (1 Secret + 4 Ultras in every pack), 2025
  Mega-Pack Tin (1 Starlight + 1 Prismatic Secret + 3 Ultras in every Mega-Pack), Magnificent Monsters /
  Maestros (3 packs + 3 Secret Rares per box, each Secret with a chance to become a Starlight).
- **Magnificent Monsters has the only large tally found:** 8,400 mini boxes, Starlight in about 1 box in 3.17,
  zero Grand Master Rares (serial-numbered, 100 of each of 18 cards). It is one unverified Reddit post.
- **"Hit" has no written standard.** Whatnot's break policy leaves it to each seller's show notes. This owner's
  own hit counter (the Whatnot project) counts Ultra, Secret, Overframe, Starlight and Starlight Overframe. The
  app should let the seller choose the hit tier.
- **Box guarantee vs per-pack odds:** apart from the fixed-content products above, nothing is guaranteed per
  box. But Secrets are not spread like independent coin flips either (tallies say "2 per box consistently"),
  so the app should model Secret/Ultra counts per box as close to fixed and only the top tier (Starlight,
  Collector's) as a per-pack chance.

Could not be read: Yugipedia pages (blocked; a helper read some through its API), Reddit, Whatnot listings,
misprint.com, dacardworld.com.

## How to read "confirmed"

- **Official** = stated on a Konami page (yugioh-card.com) or a Konami-sponsored article. `confirmed: true`.
- **Structure** = follows from official pack contents (for example 24 packs x 1 Secret = 24 Secrets per box).
  `confirmed: true` when the box size has a retailer source.
- **Community** = box-opening tallies and wiki text. `confirmed: false`, sample size given where the source has one.
- "Derived" marks arithmetic done here from a source's own numbers.

## 1. Product formats

| Product type | Example (code) | Packs per box | Cards per pack | Boxes per case | Source |
|---|---|---|---|---|---|
| Core booster, 100 cards | Beyond the Brave (BETB) | 24 | 9 (8 Commons + 1 foil) | 12 | Yugipedia "Core Booster" and set pages via API; retailers for the case |
| Core-slot small set, 60 cards | Phantom Revenge (PHRE), Glorious Victors (GLVI) | 24 | 7 (6 Rares + 1 foil) | 12 | Konami + midwestcards.com spec line |
| Maze sets | Maze of Muertos (MZMU) | 24 | 7 (6 Rares + 1 foil), official; a YGOrganization guide's case maths implies 5 | 12 | Konami; YGOrganization |
| Battles of Legend | Glorious Gallery (BLGG) | 24 | 5 (4 Ultra + 1 Secret) | not confirmed | Konami; Best Buy listing title for 24 |
| Rarity Collection / Quarter Century | RA05, Bonanza, Stampede | 24 | 5 | 12 | Konami; tcgtalk; YGOrganization |
| 25th Anniversary Rarity Collection II | RA02 | not confirmed | 9 | not confirmed | Konami |
| Magnificent Monsters / Maestros | MAMO, MAMS | 3 packs + 3 bonus Secrets per box; 10 boxes per display; 4 displays per case | 5 | see left | Konami; Steel City Collectibles; madal.com |
| Mega-Pack Tin | 2025 Mega-Pack Tin (MP25) | 3 Mega-Packs per tin | 13 | 12 tins (one listing title only) | Konami; rarewaves listing |
| Legendary decks sets | Legendary Modern Decks 2026, Legendary Arc-V Decks | 3 fixed decks + 3 bonus cards | n/a | not confirmed | Konami; ICv2 |
| Mass-market mini boxes | Retro Pack 2 (2025): four 9-card packs; Beyond the Brave mini box: 4 packs + token | 4 | 9 | not confirmed | Konami; tcgtalk |
| Limited Pack World Championship 2026 | L26P | not confirmed | 4 | not confirmed | Konami |

Notes:
- "12 boxes per case" comes from retailer listings only (midwestcards.com, Blowout, dacardworld snippets). Konami
  does not state it.
- There is **no 2026 Mega-Pack Tin** on Konami's tins page or in ICv2's 2026 calendar. Magnificent Monsters
  took the September slot. A "Mega Tin 2026" appears only on unverified blogs: not confirmed.
- Core packs in Oceania have 5 cards (Yugipedia, Beyond the Brave). Not relevant for a US seller.

Sources: https://www.yugioh-card.com/en/products/booster-pack/ , https://www.yugioh-card.com/en/products/tins/ ,
https://www.midwestcards.com/products/yu-gi-oh-phantom-revenge-booster-1st-edition-12-box-case ,
https://www.blowoutcards.com/yugioh-phantom-revenge-booster-12-box-case.html ,
https://www.steelcitycollectibles.com/i/yu-gi-oh--magnificent-monsters-10-box-display ,
https://www.rarewaves.com/products/4012927193051-yu-gi-oh-mega-pack-tin-2025-12-count

## 2. Release list (what is current on 2026-12-02)

Dates are Konami's US launch dates (https://www.yugioh-card.com/en/products/booster-pack/). ICv2's calendar
(https://icv2.com/articles/news/view/61069/yu-gi-oh-tcg-2026-product-release-calendar, posted 2025-11-20) differs
on two: Burst Protocol (ICv2: January 26) and Limited Pack WCS 2026 (ICv2: August 8).

| Date | Product | Kind |
|---|---|---|
| 2025-07-04 | Duelist's Advance (DUAD) | core, first with Starlights back |
| 2025-09-05 | 2025 Mega-Pack Tin / Bundle (MP25) | tin |
| 2025-09-26 | Doom of Dimensions (DOOD) | core |
| 2025-12-19 | Phantom Revenge (PHRE) | 60-card set |
| 2026-02-06 | Burst Protocol (BPRO) | core |
| 2026-02-20 | Maze of Muertos (MZMU) | side set |
| 2026-03-13 | Legendary Modern Decks 2026 (L26D) | decks |
| 2026-04-17 | Rarity Collection V (RA05) | rarity collection |
| 2026-05-08 | Blazing Dominion (BLZD) | core |
| 2026-06-05 | Battles of Legend: Glorious Gallery (BLGG) | side set |
| 2026-07-03 | Chaos Origins (CORI) | core, "Starlight 2.0" look |
| 2026-08-07 | Legendary Arc-V Decks Collector's Set | decks (date from ICv2; tcgtalk says August 6) |
| 2026-08-29 | Limited Pack World Championship 2026 (L26P) | event / OTS pack |
| 2026-09-04 | Magnificent Monsters (MAMO) | 3-pack boxes, serial-numbered chase |
| 2026-10-09 | Beyond the Brave (BETB) | core |
| 2026-11-13 | Magnificent Maestros (MAMS) | 3-pack boxes |
| 2026-12-04 | Glorious Victors (GLVI) | 60-card set, in stores this week |
| 2027-01-29 | Immortal Phoenix (IMPH) | core, upcoming |
| 2027-03-19 | Maze of Machines (MZMC) | side set, upcoming |

What sells (TCGplayer seller blog, read by a helper):
- Rarity Collection V: "far and away the bestselling Yu-Gi-Oh! set of 2026" (April 2026 report, search snippet).
- Chaos Origins boxes were #2 and #4 in July 2026 (search snippet).
- Magnificent Monsters: display #3 by sales value, box #2 by quantity in September 2026
  (https://seller.tcgplayer.com/blog/top-selling-sealed-products-september-2026).
- Beyond the Brave booster box: #2 by quantity in October 2026, average $56.94
  (https://seller.tcgplayer.com/blog/top-selling-sealed-products-october-2026).
- November 2026 report: not published yet. Whatnot's own listings could not be read.

## 3. Core booster sets (100 cards)

### What Konami states (official, no odds)

All five have "$4.49 per Pack", set size 100: "10 Secret Rares", "14 Ultra Rares", "26 Super Rares", "50 Commons".

| Set | Launch | Starlight wording on Konami's page | Page |
|---|---|---|---|
| Doom of Dimensions | 2025-09-26 | "(25 cards available as Starlight Rares!)" | https://www.yugioh-card.com/en/products/dood/ |
| Burst Protocol | 2026-02-06 | "(25 cards available as Starlight Rares!)" | https://www.yugioh-card.com/en/products/bpro/ |
| Blazing Dominion | 2026-05-08 | "(25 cards available as Starlight Rares!)" | https://www.yugioh-card.com/en/products/blzd/ |
| Chaos Origins | 2026-07-03 | "5 cards available as extended art Ultra Rares and Starlight Rares" + "20 additional cards available as Starlight Rares" | https://www.yugioh-card.com/en/products/cori/ |
| Beyond the Brave | 2026-10-09 | same 5 + 20 wording | https://www.yugioh-card.com/en/products/betb/ |
| Immortal Phoenix (upcoming) | 2027-01-29 | same 5 + 20 wording | https://www.yugioh-card.com/en/products/imph/ |

- From Chaos Origins on, 5 cards also exist as **extended art ("Overframe") Ultra Rares**, and those 5 have
  Starlight versions too.
- "Starlight 2.0" (Chaos Origins on) is a new look, "just a description, not a new name or rarity"
  (https://www.yugioh-card.com/eu/the-gates-of-chaos-open-the-yu-gi-oh-trading-card-game-unleashes-chaos-origins-with-a-new-visual-change-to-starlight-rares/).
- The only official rate wording: Duelist's Advance says Starlights return "that you'll be able to find at about
  the same rate that you could find Quarter Century Secret Rares" (https://www.yugioh-card.com/en/products/duad/).
  No number was ever given for QCSRs either.

### Foil slot odds (community, not official)

Yugipedia "Core Booster" (read through its API by a helper): TCG core packs have 9 cards; since Eternity Code
(2020) that is 8 Commons + 1 foil; the foil has a 1/12 chance of Secret Rare, 1/6 of Ultra Rare, otherwise
(3/4) Super Rare. No source is cited there for the odds.

| Rarity | Per pack | Per 24-pack box (average) | Per 12-box case (derived) |
|---|---|---|---|
| Super Rare | 3/4 | 18 | 216 |
| Ultra Rare | 1/6 | 4 | 48 |
| Secret Rare | 1/12 | 2 | 24 |

Other sources on the same numbers:
- GitHub gist citing Yugipedia: "you pull 18 Super, 4 Ultra, 2 Secret per box"
  (https://gist.github.com/daominah/b292d5a78279ae42ccbb6f1b0595518e).
- tcgtalk, Beyond the Brave, 13 boxes + 38 loose packs: Secret 11 in 144 packs (7.6%, "~1.8" per box), Ultra
  "8 / 48" (16.7%, 4 per box), Super-only packs 75.7% (https://tcgtalk.com/guides/beyond-the-brave-yugioh-pull-rates).
- tcgtalk, Blazing Dominion, 10 boxes: Secret "~1 in 12", "~2 per box"; Ultra "~1 in 6", "~3–4 per box"; Super
  "~1 in 3", "~7–8 per box" (https://tcgtalk.com/guides/blazing-dominion-yugioh-pull-rates). The Super figure
  cannot be right for a pack with one guaranteed foil; the other sources say about 18.
- cambridgetcg.com: Secret "~2 per box (occasionally 3)", Ultra "~3-4 per 24-pack box"
  (https://cambridgetcg.com/pulls/yu-gi-oh).
- cardshows.gg: Secret "~1-2 per box", Ultra "~2 per box", no sample
  (https://cardshows.gg/resources/understanding-card-pack-odds).
- Outliers, do not use: archivedrops.com ("one Secret Rare, one Ultra Rare, and three Super Rares" per box) and
  tcgpricelookup.com (Secret "Roughly 1 per box"). Samurai Sword Tokyo's figures are for Japanese boxes.

Chance of one named card, derived from the table (pack odds divided by cards in that rarity):
- a specific Secret Rare (10 in set): 1 pack in 120, or 0.2 per box
- a specific Ultra Rare (14 in set): 1 pack in 84, or about 0.29 per box
- a specific Super Rare (26 in set): about 1 pack in 35, or about 0.69 per box
These assume every card of a rarity is equally common. Short prints exist (YGOrganization documents them in
Maze of Muertos), so a single card can be rarer.

### Starlight Rare in core sets (community, small samples)

| Set | Tally | Figure as written | Source |
|---|---|---|---|
| Beyond the Brave | 4 Starlights in 312 box packs (13 boxes) | 1.28% per pack, "≈1 in 3.3 boxes"; standard frame 3/312, Over-frame Starlight 1/312 ("a single observation, not a rate") | https://tcgtalk.com/guides/beyond-the-brave-yugioh-pull-rates |
| Beyond the Brave | Over-frame (extended art) Ultra: 4 in 312 packs | 1.28%, "≈1 in 3.3 boxes" | same |
| Blazing Dominion | 4 Starlights in 10 boxes (240 packs) | page says "~1 in 72", "~1 per 3 boxes"; its own counts give 1 per 2.5 boxes | https://tcgtalk.com/guides/blazing-dominion-yugioh-pull-rates |
| Both together (derived) | 8 in 552 packs | about 1 pack in 69, about 0.35 per box, about 4 per case | arithmetic here |
| Doom of Dimensions, Burst Protocol, Chaos Origins | no English tally found | not confirmed | - |

Older eras, for context only:
- Starlight 2019-2023 (4-5 Starlight cards per set): "~1 in 24 boxes" (cardshows.gg), "about 1 per case"
  (cambridgetcg.com), "1 per 2 cases" (archivedrops.com). No samples.
- QCSR in core sets, July 2023 to May 2025 (25 QCSR cards per set): "~1 in 4 boxes" (cardshows.gg), "roughly 1
  per 4-6 boxes" (cambridgetcg.com, which adds "No large public EN sample located"), "Approximately 1 in 12
  boxes" (archivedrops.com), "Roughly 1 per case on average." (tcgpricelookup.com). Not confirmed.
- Alliance Insight (2025-05-02) was "Last call for Quarter Century Secret Rares!"
  (https://www.yugioh-card.com/en/products/alin/).

Ghost Rare, Ultimate Rare, Platinum Secret and Prismatic rarities are **not** in current core sets. Ultimate,
Collector's and Platinum Secret appear in the Rarity Collection family (section 5); Collector's Rare also in
the 60-card sets and Maze sets; Prismatic Secret in Mega-Packs. No current Ghost Rare product was found.

## 4. The 60-card December sets

| | Phantom Revenge (PHRE) | Glorious Victors (GLVI) |
|---|---|---|
| Launch | 2025-12-19 | 2026-12-04 (stores from 2026-12-02 at Official Tournament Stores) |
| Pack | "Each pack contains 7 cards:" "1 foil card per pack", "6 Rare cards per pack" | same wording |
| Price | "$4.49 per Pack" | "$4.49 per Pack" |
| Set | "10 Ultra Rares", "10 Super Rares", "40 Rares (some also available as Super Rare upgrades)" | "3 Secret Rares", "10 Ultra Rares", "10 Super Rares", "37 Rares (some also available as Super Rare upgrades)" |
| Chase | "15 cards also available as Collector's Rares", "10 cards also available as Starlight Rares" | same wording |
| Box | 24 packs, 12 boxes per case (midwestcards.com: "7Cards per pack×24 packs/box×12 boxes/case") | 24 per display (Asmodee listing title "Booster Display (24 un.)") |
| Odds | not stated; no tally found | not stated; set is two days old |

Sources: https://www.yugioh-card.com/en/products/phre/ , https://www.yugioh-card.com/en/products/glvi/ ,
https://icv2.com/articles/sponsored/view/63885/sponsored-yu-gi-oh-tcgs-glorious-victors-brings-new-strategies-premium-rarities-this-december ,
https://shop.asmodee.ca/en/kon87340 . Yugipedia (API) adds for Phantom Revenge: "19 Rare cards are also
available as Super Rare."

What is certain: 24 foils per box. How the foil splits between Super, Ultra, Secret, Collector's and Starlight
is **not confirmed** for either set.

## 5. Rarity Collection and Quarter Century sets (official slot odds)

Konami says insert rates are the same across this family (Rarity Collection 5 EU page).

| Set | Launch | Pack | Slots and odds (Konami's wording) | Source |
|---|---|---|---|---|
| 25th Anniversary Rarity Collection (RA01) | 2023-11-03 | 5 cards, $4.99 | "2 Super Rares"; "1 Secret Rare (with a 1-in-4 chance of being upgraded to a Platinum Secret Rare or Quarter Century Secret Rare)"; "2 Ultra Rares (each of which has an individual 1-in-6 chance of being upgraded to a new "Prismatic" style Collector's Rare or new "Prismatic" style Ultimate Rare)" | https://www.yugioh-card.com/en/products/ra01/ |
| 25th Anniversary Rarity Collection II (RA02) | 2024-05-24 | 9 cards, $9.99 | "2 Secret Rares (each with an individual 1-in-4 chance ...)"; "4 Ultra Rares (each with an individual 1-in-6 chance ...)"; "3 Super Rares"; "about two-thirds of packs should have at least one "luxury rare" this time, and around a third should have more than one." | https://www.yugioh-card.com/en/products/ra02/ |
| Quarter Century Bonanza (RA03) | 2024-11-08 | 5 cards, $5.99 | "Luxury Secret Rare": "Always Platinum or Quarter Century"; "Super Rare": "Always Super"; "Ultra Rare" (two slots): "1 in 6 chance to be Ultimate or Collector's"; "Secret Rare": "1 in 4 chance to be Platinum or Quarter Century" | https://www.yugioh-card.com/eu/product/quarter-century-bonanza/ , https://www.yugioh-card.com/en/products/qcb/ |
| Quarter Century Stampede (RA04) | 2025-04-10 (EU date) | 5 cards | same chart as Bonanza | https://www.yugioh-card.com/eu/product/quarter-century-stampede/ |
| Rarity Collection V (RA05) | 2026-04-17 | 5 cards, $5.99 | "Special Variant Art Card": "Always Ultra or Starlight"; "Super Rare": "Always Super"; "Ultra Rare" (two slots): "1 in 6 chance to be Ultimate or Collector's"; "Secret Rare": "1 in 4 chance to be Platinum or Starlight" | https://www.yugioh-card.com/eu/product/rarity-collection-5/ , https://www.yugioh-card.com/en/products/ra05/ |

Notes:
- RA05 has **no Quarter Century Secret Rare**; Starlight took its place. Its fifth slot draws from 58 variant
  art cards plus 10 extended art cards.
- Konami gives the Secret upgrade as one combined 1-in-4. YGOrganization reads it as "a 1 in 8 chance for
  either" Platinum or Quarter Century, and Ultimate / Collector's as "a 1 in 12 chance for either"
  (https://ygorganization.com/various-contents-of-quarter-century-bonanza-tcg/). The even split is community.
- The US pages for RA03 and RA04 under `/products/ra03/` and `/ra04/` do not exist (404); Bonanza is at `/qcb/`.

Per 24-pack box, derived from the official slot odds (averages, not guarantees):

| Set | Plain Secret | Upgraded Secret (Platinum or QCSR / Starlight) | Plain Ultra | Ultimate or Collector's | Super | Always-slot |
|---|---|---|---|---|---|---|
| RA01 (5 cards, if 24 packs) | 18 | 6 | 40 | 8 | 48 | - |
| Bonanza / Stampede | 18 | 6 | 40 | 8 | 24 | 24 nostalgia-pool cards, each Platinum or QCSR |
| RA05 | 18 | 6 (Platinum or Starlight) | 40 | 8 | 24 | 24 variant-art cards, Ultra or Starlight |

Community tallies:
- Bonanza, early YouTube openings (YGOrganization): per box "you can expect (but aren't guaranteed) roughly:"
  "24 Super Rares", "18 Secret Rares", "3 Quarter Century Secret Rares", "3 Platinum Secret Rares", "40 Ultra
  Rares", "4 Ultimate Rares", "24 'Nostalgia' cards"; on the nostalgia slot, "So far it seems to be once per
  box that it upgrades to Quarter Century Secret Rare."
- RA05, 6 boxes / 144 packs (https://tcgtalk.com/guides/yugioh-rarity-collection-5-pull-rates): Starlight
  "3–6 per box", Platinum "1–2 per box", Collector "1–2 per box", Ultimate "2–4 per box", Extended Art
  "~0.8–1.2 per box" (5 seen in 6 boxes), stamped card "~20–23 per box". Its Platinum and Collector ranges are
  lower than the official slot odds imply; the sample is small.
- Stampede, RA01, RA02: no tally found. Packs per box for RA01 and RA02: not confirmed in this pass.

## 6. Side sets

### Battles of Legend (every pack: 1 Secret + 4 Ultras)

- Glorious Gallery (2026-06-05): "$4.49 per Pack (5 cards per pack)", set size 146, "every Battles of Legend
  pack is all-foil (4 Ultra Rares + 1 Secret Rare)"; 10 extended art cards "are available in Ultra Rare and
  Starlight Rare versions" (https://www.yugioh-card.com/en/products/blgg/). Yugipedia (API): "53 Secret Rares",
  "83 Ultra Rares", "10 Extended art Ultra Rares", "35 cards are also available as Starlight Rare."
- Monster Mayhem (2025-06-13): 1 Secret, "1 emblazoned Ultra Rare", "3 other Ultra Rares"; "Overall set size is
  177 (52 Secret Rares, 51 emblazoned Ultra Rares, and 74 other Ultra Rares)"; 25 also Starlight, "at about the
  same rate" as QCSRs were (https://www.yugioh-card.com/en/products/blmm/).
- Terminal Revenge (2024-06-21): "Each 5-card pack contains 4 Ultra Rares and 1 Secret Rare."
  (https://www.yugioh-card.com/en/products/bltr/).
- A 24-pack box is therefore 24 Secrets + 96 Ultras by construction (24 packs per retailer listings).
- Starlight / QCSR / extended art odds: **not confirmed** for any of the three.

### Maze sets (7 cards: 6 Rares + 1 foil)

Maze of Muertos (2026-02-20), https://www.yugioh-card.com/en/products/mzmu/ : "Each Maze of Muertos booster pack
contains 7 cards:" "1 Foil card per pack", "6 Rare cards per pack". Set size "TBD", no rarity counts, no odds.

Two community sources, listed side by side:

| Rarity | YGOrganization (https://ygorganization.com/a-guide-to-maze-of-muertos-pull-rates/, 2026-02-25, uses "75 cases from Europe" for Ultra splits) | tcgtalk (https://tcgtalk.com/guides/maze-of-muertos-yugioh-pull-rates, 8 boxes / 192 packs) |
|---|---|---|
| Case | "Each Case (12 Boxes) contain: 288 Packs, which contains 1440 total cards (1152 Rares and 288 Holo Foil)" (that is 5 cards per pack, against Konami's 7) | 24 packs per box |
| Secret Rare | "48 total Secret Rares as these are split into 2 pools" (main and chibi) per case = 4 per box derived; European boxes had "only 2 Secret Rares per box" from a packaging error | "~1 in 12", "~2 per box"; plus Chibi Art "2 per box (first pack each side)" |
| Ultra Rare | 19 Ultras; per case about 4-5 alternate arts, 5 Timaeus, 2 each of the short-printed Dominus Purge and Dominus Impulse, "36 of the other 10 Ultra Rares, or 3.6 of each one" | "~1 in 6", "~4 per box" |
| Collector's Rare | "About 4 Collector's Rare can appear per case" | "~1 in 70–90", "~0.3–0.4 per box" |
| Starlight Rare | "1 Starlight Rare Alternate Artwork of Uria, Lord of Searing Flames can appear per case." | "Far less than 1 per case" |

Maze of the Master (2025-03-14), https://www.yugioh-card.com/en/products/mztm/ : 112 cards; "6 Secret Rares,"
"13 Ultra Rares," "21 Super Rares," "70 Rares," "2 Quarter Century Secret Rares", "(16 of these cards are also
available as Collector's Rares)"; 7-card packs, 1 foil. Odds not confirmed.

### Magnificent Monsters (MAMO, 2026-09-04) and Magnificent Maestros (MAMS, 2026-11-13)

- Monsters, https://www.yugioh-card.com/en/products/mamo/ : "Each box of Magnificent Monsters has 3 packs, with
  5 Ultra Rare cards per pack." plus "3 extra cards (like in our Legendary Decks releases) as Secret Rare, with
  a chance to upgrade to Starlight." Set size 126, MSRP $34.99. "Each of the 18 'reimagined' cards will get 100
  Grand Master Rares."; "Grand Master Rares will be EXTREMELY rare."
- Maestros, https://www.yugioh-card.com/eu/product/magnificent-maestros/ : "Each box of Magnificent Maestros
  contains: 3 x 5-card packs; 3 Secret Rares with a chance to upgrade to Starlight Rare". "That's 1800 Grand
  Master Rare Cards printed". Pack breakdown is only in images on the page.
- Per box, fixed: 15 pack cards + 3 Secret-or-Starlight cards. 10 boxes per display.
- Monsters tally, 8,400 mini boxes (one Reddit post, unverified;
  https://ultimasupply.com/blogs/news/yu-gi-oh-magnificent-monsters-pull-rates-what-8-400-mini-boxes-revealed):

| Pull | Count | Rate |
|---|---|---|
| Starlight | 2,651 | 31.56 per 100 boxes, about 1 per 3.17 boxes |
| Regular Overframe (extended art) | 1,104 | about 1 per 7.61 boxes |
| Starlight Overframe | 8 | about 1 per 1,050 boxes |
| Grand Master Rare | 0 | none in 8,400 boxes |

- Maestros: no tally found. Starlight and Grand Master odds not confirmed.

### Deck sets with a bonus card

- Legendary Modern Decks 2026 (2026-03-13, "$31.99 per Set"): three 55-card decks "(1 Secret Rare, 6 Ultra
  Rares, 48 Commons)" plus "3 bonus Secret Rares, with a chance to upgrade to Starlight Rare instead!"
  (https://www.yugioh-card.com/en/products/l26d/). No odds.
- Legendary Arc-V Decks (August 2026): three guaranteed Secret Rares per box; Starlight upgrade "~1 per 5–6
  boxes (~17%)", "2 Starlights observed across ~11 boxes"
  (https://tcgtalk.com/guides/legendary-arc-v-decks-pull-rates).

### Other

- 2025 Mega-Pack Tin / Bundle (2025-09-05): "3 Mega-Packs, each containing 1 Starlight Rare, 1 Prismatic Secret
  Rare, 3 Ultra Rares, and 8 Common cards, per Mega-Pack"; "$23.99 per Mega-Pack Tin", "$20.99 per Mega-Pack
  Bundle" (https://www.yugioh-card.com/en/products/mp25/). All guaranteed.
- 25th Anniversary Tin: Dueling Mirrors (2024-09-20): 3 Mega-Packs; per tin "3 Quarter Century Secret Rares",
  "3 Prismatic Secret Rares", "9 Ultra Rares", "24 Commons"; "$21.99 Per Tin"
  (https://www.yugioh-card.com/en/products/2024tin). All guaranteed. Retailers list 12-tin cases.
- Limited Pack World Championship 2026 (2026-08-29): "$4.99 per Pack (4 cards per pack)"; "This set includes
  21 cards. 20 are available as Ultra Rares and Secret Rares, and the 21st card is avaliable as Secret Rare and
  Starlight Rare." (https://www.yugioh-card.com/en/products/l26p/). Odds not confirmed.
- Retro Pack 2 (2025-08-29): "$17.96 per Box (Four 9-card packs per box)"; 101 cards: "48 Commons," "24 Rares,"
  "10 Super Rares," "8 Ultra Rares," "11 Secret Rares"; "doubled the drop rate for foil cards" against the 2009
  original, whose listed odds were Super 1:5, Ultra 1:12 (https://www.yugioh-card.com/en/products/rp02_2025/).
  2025 odds not confirmed.

## 7. What counts as a "hit"

No written Yu-Gi-Oh standard was found. Reddit and Whatnot listings could not be read.

- Whatnot's Card Breaks Policy leaves it to the seller's show notes; its example reads "hits and inserts that
  match the team are sent to the purchasers. Bulk cards are not sent."
  (https://help.whatnot.com/hc/en-us/articles/34107485220237-Card-Breaks-Policy, search snippet only).
- tcgtalk's Rarity Collection 5 guide uses "hit" for Extended Arts and Starlights.
- The owner's own stream hit counter (`D:\ClaudeProjects\Whatnot\README.md`, hotkeys 1-5) counts: Ultra,
  Secret, Overframe, Starlight, Starlight Overframe; the two Starlight kinds get the "CHASE PULL" banner.
- No dollar threshold appears in any source.

Suggestion for the app (this station's reading, not a sourced fact): three selectable tiers.
1. Foil hit: Ultra Rare and up (matches the owner's counter).
2. Good hit: Secret Rare and up, plus Overframe.
3. Chase: Starlight, Collector's, Quarter Century Secret, Platinum Secret, Ultimate, Grand Master.
A dollar-value rule ("worth more than the pack price") needs the prices research, not this file.

## 8. Guarantees vs per-pack odds (matters for the maths)

Guaranteed by pack design (official):
- Core, Maze and 60-card sets: exactly 1 foil per pack, so 24 foils per box.
- Battles of Legend: 1 Secret + 4 Ultras per pack.
- Rarity Collection family: every slot fixed by rarity; only the upgrades are chance.
- Mega-Packs, Magnificent boxes, Legendary deck sets: fixed counts (see above).

Not guaranteed anywhere:
- Secret, Ultra or Starlight counts per core box. Konami states none. Tallies say Secrets land at 2 per box
  very steadily ("no box across any documented session produced fewer than 2", Blazing Dominion, 10 boxes;
  "no documented box produced fewer than one", Beyond the Brave, 13 boxes). cambridgetcg.com: "~2 per box
  (occasionally 3)".
- Whether modern boxes can be "mapped" (hit position predicted): no source either way. tcgtalk reports Maze of
  Muertos chibi cards in the "first pack each side" of a box.

For the app:
- A **whole box**: use per-box counts (2 Secret, 4 Ultra, 18 Super), not 24 independent packs. With independent
  packs at 1/12, a box would have zero Secrets about 12% of the time (derived: (11/12)^24); the tallies do not
  show that.
- **Single packs sold from an open box** are not independent either: once a box's two Secrets are out, the
  remaining packs are worth less. Loose packs from unknown boxes can use the per-pack odds.
- **Starlight / Collector's**: too rare for a per-box count; use a per-pack chance (about 1 in 69 for core
  Starlight) and say the sample is small.

## 9. Not confirmed (gaps)

- Starlight rate for Doom of Dimensions, Burst Protocol and Chaos Origins (English). No tally found.
- Foil-slot odds for Phantom Revenge and Glorious Victors (Collector's Rare, Starlight, Secret).
- Collector's Rare rate in general: the only figures are Maze of Muertos ("About 4 ... per case", "~1 in 70–90").
- Starlight odds in Battles of Legend sets, Limited Pack WCS 2026, Magnificent Maestros.
- QCSR rate in 2023-2025 core sets (1 per 4 to 1 per 12 boxes, no samples).
- Packs per box for RA01, RA02, Limited Pack WCS 2026; boxes per case for Battles of Legend.
- Any Ghost Rare product in the current line-up.
- A written definition of "hit" from Whatnot sellers.
- Quotes marked "search snippet" or "via API" were read by a helper through a search result or Yugipedia's API,
  not on the page itself; spot-check before printing them as exact quotes.
