# Research brief: Yu-Gi-Oh! TCG pull rates (station "Pull Rates")

Project: YGOMath, D:\ClaudeProjects\YGOMath. An app that tells a Yu-Gi-Oh! Whatnot seller whether a pack rip
will make money. Today is 2026-12-02. You are a research station: do NOT write app code.
Read D:\ClaudeProjects\CLAUDE.md rules first (never open secrets; never change other projects).

Write findings to `D:\ClaudeProjects\YGOMath\research\pull_rates.md` AND a machine-readable
`D:\ClaudeProjects\YGOMath\research\pull_rates.json` (schema below). Every figure needs its source URL and the
date read (2026-12-02). When sources differ, list each with its figure. Write "not confirmed" where needed.
Prefer official Konami (yugioh-card.com product pages, which often state "1 in X packs" or per-box guarantees),
then well-sourced community box-opening tallies (e.g. large sample counts), YGOPRODeck set pages, TCGplayer
infinite articles. Never invent a rate.

## What to cover
1. Product formats (TCG, English): packs per box and cards per pack for core booster sets, 25th Anniversary /
   Quarter Century era sets, Rarity Collection (e.g. Rarity Collection II/Quarter Century), side sets (Battles of
   Legend, Maze sets, etc.), mega tins, booster boxes per case (usually 12), 2-pack tins, special sets.
2. Rarities and rates per pack / per box: Common, Rare, Super, Ultra, Secret, Quarter Century Secret (QCSR),
   Starlight Rare, Ghost Rare, Collector's Rare, Platinum Secret, Prismatic Ultimate, Ultimate Rare if any.
   Example: "core set 24 packs; per box ~ X Secret, 1 in Y Quarter Century Secret, Starlight about 1 per case".
3. Cover the CURRENT core sets (the most recent 4-6 core booster sets released up to Dec 2026) and the popular
   sets sellers rip now (check what's being sold on Whatnot / TCGplayer best sellers). Also the 25th anniversary
   Rarity Collection sets and the most recent Quarter Century / special products.
4. What sellers and buyers usually count as a "hit" in Yu-Gi-Oh rips (Secret+ ? QCSR/Starlight only? Ultra+?).
5. Note per-box guarantees vs per-pack odds (a box guarantee changes the maths: hits are not independent packs).

## pull_rates.json schema
```
{"checked":"2026-12-02","sets":[{"code":"ABCD","name":"...","release":"YYYY-MM-DD","product":"booster box",
 "packs_per_box":24,"cards_per_pack":9,"boxes_per_case":12,
 "rarities":[{"rarity":"Secret Rare","per_pack":0.xx | null,"per_box":2 | null,"text":"1 in 12 packs",
   "source":"https://...","confirmed":true}],
 "notes":"..."}]}
```
Use `per_pack` (probability a pack holds at least one) when the source gives odds, `per_box` when it gives a
per-box count; keep the source's own wording in `text`.

When done: put a short summary at the top of pull_rates.md, then run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
