# YGOMath: progress log

Rip profit calculator for the owner's Yu-Gi-Oh! Whatnot streams: enter what the product cost, pick a format, and
see the expected profit after Whatnot's fees, its range, the chance of a loss and the break-even price; Live mode on
the iPhone during a stream; History of real against predicted.

## Where it stands (2026-12-26)
- Built, tested and installed on the PC; a home-screen app on the iPhone. Desktop + Start menu "YGOMath" opens it in
  its own Edge app window; "Stop YGOMath" in the Start menu. PC http://127.0.0.1:5480/; phone
  https://taco.tail060b61.ts.net:5481/ through `tailscale serve` (set up 2026-12-03 with `tools\phone_setup.py`,
  checked with `--check`), behind a 6-digit PIN (Settings tab). Safari: Share, Add to Home Screen.
- Look: Millennium Vault with Home, Help, PC sidebar, phone dock, tool search and a skippable tour (`web/theme.css`), real card art per product from YGOPRODeck (chase-card strip,
  booster picture, art behind the Live profit, a card flash on each hit), app icon Pot of Greed made from the
  real card art (kept in `data/brand/`, never committed; the repo keeps a drawn gold emblem).
- Download for other PCs: `python tools\build_portable.py` -> `dist/YGOMath-<version>.zip` (1.6.0 built and tested 2026-12-26; 1.1.1 published).
- Tests: 311 pass in a download copy, 323 on this PC with its local add-on (`python -m unittest discover -s tests`); end to end `python tests\e2e_check.py` all checks
  pass (art included); phone-size screenshots `python tests\phone_shots.py` -> `specs/shots/phone-*.png`.
- Formats: single packs (auction / buy it now), rip til you hit (one price, and per pack), pack break (slots),
  attribute / type / archetype break, giveaways, rip and sell singles, sell sealed, bundles / mixed lots; pack
  battles, hit-or-refund and wheel games greyed out (Whatnot's rules). Compare finds formats that come close to break-even and
  says Hold or sell from 35 monthly price archives (86 sets). Pulls tab: cards ripped, sold, and against cost.
  Surprise tab: a price per pull for a Surprise Set from what its items cost, and a builder that works out the
  rate (packs per box) from a starting price. Party tab: a Party Purchase's rewards against what they cost, and
  "Send to the stream", which posts the rewards to the owner's stream overlay.
- Sources: fees from Whatnot's help pages (read 2026-12-02), pull rates for 21 products, prices from TCGCSV and
  read-only from Yugioh_NewsBot's database. All in RESEARCH.md with URLs and dates.

## Log
### 2026-12-26: Party tab (plan a Party Purchase, send the rewards to the stream), download 1.6.0
Work of 2026-12-24 to 2026-12-26, one session; the stream side lives in Whatnot_Borders (not committed there, see below).
- **Party tab** (new screen after Surprise): the items on offer (a batch's cost or a typed cost, Buy It Now price,
  how many), the rewards (at N sales: percent off, dollars off, coupon, giveaway with its prize cost and label), and
  the answer: profit after fees if the party stops at each reward and at every count between, the worst stopping
  point, and where it loses money. `calc.party_plan`, `calc.party_suggest` (a ladder of rewards that each cost less
  than the profit earned since the one before, from a give-back share), saved as setting `party`; routes
  `GET/PUT /api/party`, `POST /api/party/suggest`.
- **Send to the stream**: a button on the Rewards card posts the rewards (label and prize name only, no costs:
  `calc.party_stream_rewards`) to the overlay at 127.0.0.1:7790 (`server.party_send`, `POST /api/party/send`). It
  says so plainly when the overlay is off. Only tested against a stand-in overlay, not pressed against the real one.
- **Not confirmed** (Whatnot's help pages answered 403, the seller video would not load; owner has no beta access):
  whether a discount reaches earlier party buyers, who pays for it, fees on discounted sales, whether orders mark
  party sales. The planner has a setting for the discount rule and shows the worse case first. RESEARCH.md has the
  table with dates.
- **Stream side (Whatnot_Borders, the owner chose to build in both)**: `party.py`, routes in `serve.py`, a Party tab
  in the launcher, a hook in `alerts.py` that counts paid orders while a party runs and shows a Now selling line,
  `overlays/party.html`, 80 checks in `tools/test_party.py`. The OBS source "Shadow Realm Party" was added to the
  Live scene of all six collections (2026-12-25), each with its own skin (2026-12-25, backups `.bak-party-skin`).
  Those files are NOT committed: that project holds another session's unfinished work in the same files.
- **Art** (owner's rules, in memory and CLAUDE.md): imagery uses the official art in Whatnot_Borders'
  `data/arena/art` and `cards` (2026-12-24); artwork and animation are made by the Codex window on GPT-6.3-Astra,
  Claude does logic, brief, review and saving (2026-12-25). My first scene was a stand-in; Codex remade it (six
  venues, 3D Kuriboh and Marshmallon, animated DJ, reward scenes), the owner approved, it was swapped in on
  2026-12-25 (80 checks, 60 fps with 30 buyers in a test browser; OBS not measured). Round 2 (a much bigger cast,
  3D first, preview before approval) is running in the window "Codex: party art round 2", brief
  `Whatnot_Borders/specs/party-art-brief-2-2026-12-25.md`.
- Tests: 323 on this PC (17 new in `tests/test_party.py`), 311 in the download copy; `e2e_check.py` all passed;
  `dist/YGOMath-1.6.0.zip` built and tested. Page shell v17.
- Resources 2026-12-26 14:55: YGOMath 1 process, CPU 0%, RAM 23 MB, ports 5480 5481, disk 377 MB; whole PC CPU 34% of 32 threads, RAM 30.9 of 64 GB, GPU 9%.
- Open: restart YGOMath so it reports 1.6.0 (the running copy has the same code, started as 1.5.0); press Send to
  the stream once against the real overlay; a `mock.js` entry for the Party screen; reading rewards off the Whatnot
  show page waits for the owner's first real party; round 2 art review, tests and swap-in after the owner's yes;
  commit the stream side in Whatnot_Borders together with its own session.
### 2026-12-24: local add-ons (screens kept on this PC only), download 1.5.0
- **Why:** the owner asked for a feature of another of their apps inside YGOMath, kept on this PC only (asked
  2026-12-24: never on GitHub, never in the download). So the shared files got a general hook and nothing else;
  what the add-on is stays out of every public file. Its own notes are in `private/*/README.md` on this PC.
- **The hook** (f1c0233): `ygomath/addons.py` loads `private/<name>/` (gitignored): `routes.py`, page files served
  at `/addons/<name>/`, `tests/`. `GET /api/addons`; add-on routes are tried after the app's own, PC only; the server
  takes PATCH; `handler.kit` and `handler.read_body` for add-on routes. The page loads each add-on's module script
  and adds its screen to the navigation; Alt + 1 to 9 stay on the built-in screens. Page shell v15.
- **Bug found while testing:** the add-on imported `ygomath.server`, but the app is started with `-m`, so the
  running module is `__main__` and the import made a second copy with other `Reply` / `NotFound` classes: every
  add-on answer came out as error 500. Add-ons now get the running module as `handler.kit`.
- **Never public:** `.gitignore` has `private/`; `tools/build_portable.py` refuses a `private/` folder; the
  add-on's own tests fail if a public file names it or git would take it. A copy without `private/` has no add-ons
  and behaves as before.
- **Decided against:** a second, separate copy of the feature in YGOMath. The add-on passes requests on to the app
  that owns the data, so there is one set of data and nothing to keep in step; that app must be running.
- Tests 289 -> 294 (`tests/test_addons.py` 5), 306 with the add-on's 12. The zip's own run skips one check (a
  download has no ignore file or zip builder): the first build failed on it, cause found, rebuilt.
- Version 1.5.0: `dist/YGOMath-1.5.0.zip` (12.7 MB) built and tested unpacked (294 tests with the bundled Python,
  launcher on a test port), SHA-256 05384726c8923bfaa79d1c2a55c84357b22b6da2f19497d97efce4589fe03438. Not
  published (the owner's call).
- YGOMath restarted with the owner's OK 2026-12-24 20:39 (it runs the new code; it shows 1.4.1 until its next
  start, because the version was bumped after it).
- The push of f1c0233 also took up the two 2026-12-13 saves made in the Codex window (94058ee, e560530), which had
  not been pushed; checked first: no pictures, no home paths.
- Codex CLI on this PC: its start-up update failed with EBUSY while other Codex windows held `codex.exe`; with all
  of them closed (owner's OK) `npm install -g @openai/codex` took it from 0.179.0 to 0.180.0.
- Resources 2026-12-24 20:43 (YGOMath and the other app running, not on a stream): YGOMath 1 process, CPU 0%, RAM
  35 MB, ports 5480 5481, disk 364 MB; whole PC CPU 24% of 32 threads, RAM 30.4 of 64 GB, GPU 17%.
- Next: the owner tries the new screen's buttons on a draft before a show (only read-only checks were made on the
  real data); publish 1.5.0 if wanted.
### 2026-12-13: Millennium Vault interface and portable 1.4.0 and 1.4.1
- Artwork follow-up in 1.4.1. Home showed an outline whenever the batch lacked a set code. Replaced it with
  official Dark Magician artwork from the existing card cache. The selected set still supplies its featured
  cards. Inventory and Live use decorative art when set pictures are missing. Removed the geometric placeholders.
  The preference is in CLAUDE.md. A new installation needs a connection to fetch its first pictures.
- Tested in Edge at 320, 390, 1024 and 1680 pixels using sample stock. Checked empty stock, missing set code,
  failed image, selected cards, Inventory and Live with no console errors. See specs/shots/vault/art-review/.
  The live server served the v14 page and card image without a restart. The 1.4.1 zip passed the 289 tests
  and launcher check. Rollback for the artwork alone is backup/pre-card-art-2026-12-13 at 94058ee.
- The owner approved the design and navigation plan. Home shows stock and recent shows and can resume an open show.
  A saved session still opens directly in Live. Home and Help join all eight existing screens. The PC sidebar and
  phone menu share their destinations. Ctrl+K finds tools, batches and formats. Help lists shortcuts and reopens the tour.
- Reworked all screens, including sign-in, startup, offline recovery and dialogs. Shared styling in web/theme.css,
  local card art with missing-image fallbacks, reduced motion, gold stock meters and a two-column desktop estimate.
  Cache v13 uses versioned URLs for the new page. Updated HOW_TO_USE.md. No changes to the calculator, databases,
  server, ports, phone access or saved plans. The only Python change is the package version.
- Rollback branch 'backup/pre-millennium-vault-2026-12-13' points to 159d2c3. The running server served the new
  page from disk. No live restart, PIN change, push or release. A running process can still report version 1.3.0
  until a future approved restart.
- QA used sample data on a test port. Local gallery at specs/shots/vault/Review.html (33 before, 37 after,
  7 additional phone views). Edge widths 320, 390, 768, 960, 1100 and 1440. All nine formats, comparison,
  history learning failure and recovery with local data, live entries, sales, CSV, fees and pull rates checked.
  No browser exceptions or console errors in the interaction runs. Verified offline recovery, reduced motion
  and 36 main text/background pairs (minimum 6.19 to 1). Physical iPhone and live phone credentials untested.
- Run the tests separately because they share ports. After an initial port collision, 289 unit tests passed,
  tests/e2e_check.py passed, and the unpacked zip passed 289 tests and the launcher check. The packaged web files
  match the project. Diff copy check returned zero hits. Report at specs/shots/vault/Copy-check.md.
- dist/YGOMath-1.4.0.zip (12.7 MB), SHA-256 2ac8621cbe71b2650b756c970b992064144c4bc04e77cf6d33a9a0fc35701b94.
  Per the project-only instructions, the shared brain, external reports and resource history were left untouched.

### 2026-12-13: planning a real show with the app (no code changed)
- The owner planned a Whatnot stream: a break of Original Artwork Collection (Japanese OCG, code YAC1) and
  something for Beyond the Brave. All numbers came from the running app's API; nothing in the code changed, so no
  new zip. The owner's costs and results stay out of this public log.
- **Data only:** an Original Artwork Collection batch was added to Inventory with no set code (15 packs a box, 4
  cards a pack), so the app prices it from cost: it has no market price or pull rates for the set. The Surprise tab
  now holds the owner's 25-pull Beyond the Brave set (24 spots of 2 packs + 1 sealed box); it replaced a set of 24
  Glorious Victors packs.
- **YAC1, found 2026-12-13 (not in pull_rates.json yet):** 100 cards: 25 Ultra Rares, 45 Super Rares, 30
  MANGA-STYLE Ultra Rares; 38 also as Prismatic Secret, 10 as Grand Master Rare (Konami,
  https://www.yugioh-card.com/japan/products/yac1/). Per box, from Japanese opening reports with small samples
  (not confirmed): about 6 manga cards (2 mono Ultra, 2 colour Ultra, 2 Secret), about 1 Overframe, about 1
  Prismatic Secret, an Overframe Prismatic Secret about 1 box in 4 (https://tcgpro.co.jp/media/yugioh-original-artwork-collection/,
  https://yugioh-minor-labo.hatenablog.com/entry/open-yugioh-original-artwork-collection). Collector's and
  Ultimate Rare versions appear in card lists; their rates are not confirmed.
- **Advice given:** YAC1 as a rarity break of 2 boxes with 7 spots (the layout of a real sold break the owner
  showed), one fixed price, spots assigned after the fill; thin top spots need a written fallback. Beyond the Brave
  as an attribute break (rarity spots would often be empty in a core set) or as a Surprise Set with the box as one
  of the pulls.
- **Decided against:** every spot gets packs and one spot also gets a box. The Gambling policy names it ("an item
  purchased also carries a chance at winning an additional item or prize"; read 2026-12-03). The box as its own
  pull in a Surprise Set is the allowed form. Whatnot's help pages answered 403 on 2026-12-13, so nothing was
  re-read. Not confirmed: whether a Surprise Set hands out items per sale or after the set fills, and whether one
  show can hold a break and a Surprise Set.
- **Gaps the session showed (not built):** no rarity-break format with per-rarity counts; the Surprise builder
  works from a price to a rate, not from a fixed pool (24 packs + 1 box) to a price (prices were scanned through
  `/api/surprise/suggest`); a set with no code gets no market price; nothing reads cards from a photo (the owner
  asked; the Whatnot project has a camera scanner).
- YGOMath was not running (found 2026-12-13); started with `pythonw launch.pyw --quiet`.
- Resources 2026-12-13 03:30 (YGOMath running, not on a stream): YGOMath 1 process, CPU 0%, RAM 45 MB, ports 5480
  5481, disk 293 MB; whole PC CPU 18% of 32 threads, RAM 23.8 of 64 GB, GPU 45%.
- Next: after the show, type the real spot prices in so plans use them; add YAC1 to the pull rates if the owner
  keeps selling it.
### 2026-12-08: Surprise tab (price a Surprise Set, build one from a starting price), download 1.3.0
Work done 2026-12-05, saved 2026-12-08.
- **Surprise tab** (d4d9b59; owner asked for a price for a surprise set or wheel game, broken down by what was
  paid for what goes in): add packs from a batch, cards from Pulls or anything else with its cost;
  `calc.surprise_set` gives the break-even price per pull, the price for the profit wanted (30% of cost to start,
  not confirmed, the owner's to change) rounded up to a dollar, what each pull keeps after Whatnot's fees, each
  item's chance and result, the sold-out profit (exact) and, when only a quarter / half / three quarters sell, the
  range and chance of a loss (2,000 seeded shuffles). A card of market numbers is marked for the owner's eyes only,
  and a checklist is written for the listing. Saved as setting `surprise`; batches and Pulls are not changed.
- **Decided against: wheel games.** Whatnot's Gambling and Card Breaks policies ban wheels, physical or digital, so
  the wheel is shown greyed out like pack battles. Surprise Sets are allowed (checklist, one listing per item, no
  floor / ceiling / average talk, no "prize"). Not confirmed: whether Whatnot's own Surprise Sets picker is shown
  as a wheel; the owner should read the Surprise Sets Policy before a show.
- **Builder** (4bfa5e3; owner asked for it to suggest the rate from a starting price, like 30 packs to 1 box):
  `calc.surprise_mix` + `POST /api/surprise/suggest`. Starting price, the big item, the other pulls (one batch's
  packs, every batch compared, or something typed) -> how many of the others per big item to break even and for
  15 / 30 / 50% profit; Use this builds that set. The exact rounded sold-out profit has the last word. When a
  filler pull costs more than a pull keeps, it says so and gives the lowest start that works.
- **Bug found on the live check** (af56d41): a batch entered as a case was offered as "the box" at the whole
  case's cost. `_sealed_source` now offers one box of the set's size at its share of the cost.
- Live check 2026-12-05 on the owner's four batches at a $5 start: three gave a rate, one can't work at $5 (its
  packs cost more than a pull keeps) and showed the lowest start that does. The figures stay out of this public log.
- "4 ultras per box" (owner, 2026-12-05): both sets already had Ultra Rare 4 per box; nothing to change.
- Tests 277 -> 289 (test_surprise.py 12); phone shots `phone-surprise.png`, `phone-surprise-build.png`. Slop
  checks: reports 2026-12-05-YGOMath, -2. Restarted three times on 2026-12-05 with the owner's OK each time.
- Version 1.3.0: `dist/YGOMath-1.3.0.zip` (12.7 MB) built and tested unpacked (289 tests with the bundled Python,
  launcher on a test port), SHA-256 35d1574ef274772e884d5b5258ced7d166feff59429d7dc4b6954e5aa274b575. Not
  published (the owner's call).
- Resources 2026-12-08 02:24 (YGOMath running, not on a stream): YGOMath 1 process, CPU 0%, RAM 22 MB, ports 5480
  5481, disk 292 MB; whole PC CPU 10% of 32 threads, RAM 31.4 of 64 GB, GPU 25%.
- Next: the owner tries a Surprise Set on a real show; publish 1.3.0 if wanted.
### 2026-12-04: Pulls tab (ripped, sold, against cost), format finder, Hold or sell, download 1.2.0
- **Break how-to + Sell sealed + ideas when every format loses** (6934a5f, e0f0502, fc91a25): pack and type breaks
  show one slot's money and the steps (Card Breaks Policy points); new format Sell sealed (whole boxes at 90 / 100 /
  110% of box market, not confirmed; a case batch is sold as its boxes); when every ticked format loses, Compare
  shows ideas worked out with the same maths, the smallest loss judged per pack.
- **Bundles / mixed lots and Find a format** (01ea739, d609cf9; owner asked to create formats and mix sets to get
  near break-even): new format Bundles / mixed lots (several packs as one listing, one order fee, optionally with
  packs of other batches). `POST /api/find` tries about 20 formats, sizes, prices and mixes at prices up to 150% of
  market and ranks them by profit per pack; Try it on Plan carries every number. With no market price known it
  leads with a warning (it had said best makes $3.54 at 150% of cost).
- **Hold or sell** (owner asked it to learn whether a set will rise within a year): `ygomath/history.py` keeps one
  TCGCSV price archive a month since 2024-02-08 (35 so far, each downloaded once) and every booster set's box price;
  `calc.learn_hold` / `hold_advice`. Tested on the real history: set age and recent trend predicted worse than a
  coin toss (38% against 51%), so sets are matched by kind only (core / special), judged with a walk-forward check,
  and a firm call needs 55% right on 200+ cases. Found: core sets mostly fall (36% higher after 12 months), special
  sets mostly rise (66%). BETB, GLVI and MAMO show Sell or rip soon. py7zr loads without Cryptodome (stand-ins).
- **Pulls tab** (dc54779; owner asked for a running total of the singles ripped): pick a set, tap a card per pull
  (most valuable first, search), Add bulk, a card not in the list with your own price, Set your own price, minus /
  plus. Total = each card at 85% of market (range 70-100%) minus Whatnot fees per sale, under $1 to bulk; table
  `pulls` (schema 2). A clash with Plan's `.pull-card` class made each tap add the card above: renamed `.pick-card`.
- **Sold and compared with what you paid** (dc1022c; owner asked): Sold under each card (how many, price each, on
  Whatnot or elsewhere) moves it to a Sold list with what was taken home, Undo puts it back (table `pull_sales`,
  schema 3, money saved at the time of the sale). Per set: the batch and packs opened (cost shared evenly per pack)
  or a typed amount; shows paid, sold so far, still held, and the end result with its range. Phone tables were
  squeezed by long values: amounts only, detail in a line under them.
- Resources 2026-12-04 22:28 (YGOMath running, not on a stream): YGOMath 1 process, CPU 0%, RAM 34 MB, ports 5480
  5481, disk 273 MB (35 price archives); whole PC CPU 7% of 32 threads, RAM 25.2 of 64 GB, GPU 37%.
- `sed -i` turned calc.py (2026-12-03) and sw.js (2026-12-04) from CRLF to LF: fixed, gotcha in CLAUDE.md.
- Tests 230 -> 277 (test_find.py 20, test_pulls.py 13); e2e all checks pass; phone shots incl. `phone-pulls.png`
  (the script taps Mark sold). Slop checks: reports 2026-12-03-YGOMath-6, 2026-12-04-YGOMath, -2, no hits.
- YGOMath restarted with the owner's OK four times (2026-12-03 late x2, 2026-12-04 x2); the database upgraded to
  schema 3 with the 3 batches kept.
- Version 1.2.0: `dist/YGOMath-1.2.0.zip` built and tested unpacked (277 tests with the bundled Python, launcher on a
  test port), Defender: no threats, SHA-256 324c52fdfd514f69e94bc74b4f06e55a220880036da70707fd5411e97674d2e1. Not
  published (the owner's call). The zip has no py7zr, so its Hold card says it can't read price history. Hits per case checked 2026-12-04: GLVI Ultra Rare 4 per box (owner's entry), BETB Ultra Rare 4 per box
  and Starlight + Extended Art 6-8 per case (owner's entry); nothing left to enter.

### 2026-12-03 (late): Desktop icon shows Pot of Greed, download 1.1.2
- The Desktop and Start menu shortcuts still showed the old gold Y although `data/ygomath.ico` held Pot of Greed:
  Windows keeps the picture it remembers for an icon file name, and every frame of the .ico was PNG (small PNG
  frames are drawn wrong by parts of Windows). `tools/install.py` now saves `data/ygomath-<fingerprint>.ico`
  (new picture = new name) and removes older ones; `tools/make_icons.py` saves plain bitmaps; the brand .ico was
  re-saved that way. Shortcuts remade, `ie4uinit -show` run; Windows' own drawing of the Desktop shortcut checked:
  Pot of Greed.
- YGOMath restarted at the owner's request (22:47): PC page and phone address answer.
- Version 1.1.2 (install.py ships in the zip): `dist/YGOMath-1.1.2.zip` built and tested unpacked, Defender: no threats,
  SHA-256 a8a67cff79f0d4fc59a3d09927f294c8eb83db1cbf2f6d008925dc3741a4655c. Not published.
- The previous save dated its entry 2026-12-04 (the UTC date); corrected to 2026-12-03.

### 2026-12-03 (night, 2): Compare remembers ticks, page updates itself, download 1.1.1
- Compare tab keeps the formats you ticked and the batch (saved on the device, `compare.ticked` /
  `compare.batch`); a format that isn't ready keeps its tick for later. Checked in Edge: ticks survive a reload.
- Owner's phone showed "Break-even: none found" for Rip and sell singles while the API gave 147.62%: the page was
  an old cached copy (the service worker served the saved app.js first and refreshed it in the background, so the
  first start after an update ran old code; a home-screen app left open kept it longer). Now the new service worker
  takes over and the page reloads once (`controllerchange`, skipped on the very first install), the app looks for
  a new version each time it comes back to the front (`reg.update()` on visibilitychange), and install fetches
  the shell with `cache: 'reload'`. Checked in Edge on a copy of the app: a new version on the server made the open
  page reload into it by itself. Cache `ygomath-shell-v5`.
- Hero numbers shrink to fit their box (container units) and are never split mid-number; "(a loss)" stays together.
- Owner asked where hit rates are set: Plan, Rip and sell singles, Hits per case. Beyond the Brave still needs
  Starlight Rare (Extended Art) and Ultra Rare (Extended Art) rates (no public source; owner to enter).
- Version 1.1.1: `dist/YGOMath-1.1.1.zip` built and tested unpacked (230 tests with the bundled Python, launcher on a
  test port), Defender: no threats, SHA-256 31666cb8598eed995e21854f1a1149d3920d7652433e40a02e040f23341087ac. Published by the owner 2026-12-03 as release v1.1.1 (Latest); the uploaded zip matches.

### 2026-12-03 (night): rip and sell singles, Windows download 1.1.0
- New format **Rip and sell singles** (`rip_singles`): open the packs, value every card at its market price, sell
  the ones worth listing on Whatnot at a share of market (70 / 85 / 100% starting guess, not confirmed), the rest
  to bulk. Counts come from `calc.case_table`: the owner's per-set "hits per case" rows (lowest-highest per case or
  box, rarities can share a row: Glorious Victors Starlight + Collector's Rare 6 to 7 per case, owner's figure,
  saved), then research rows whose rarity name matches a priced rarity, then the foil slot's rest as Super Rares.
  Break-even is a share of market. Plan shows a Hits per case editor (`/api/case-rates/<set>`, stored as
  `case_hits` in the set's pull override; Konami's rates stay as they are). Compare puts it next to single packs.
- At pre-release prices a Glorious Victors case's cards are worth about $769 at market (about $2.67 a pack),
  under what the packs sell for; Ultra Rares per box for GLVI are still unknown (owner to add).
- Windows download: `tools/build_portable.py` -> `dist/YGOMath-1.1.0.zip` (12.7 MB): python.org's embeddable
  Python 3.14.10 (sha256-checked, signed by the PSF, checked), the app as text files, Start / Stop / shortcuts
  .cmd files, READ ME FIRST. A zip, not a setup .exe, because unsigned .exe files get flagged (Shipping and
  Webcam lessons). The build refuses data, tests, notes, compiled files and any file naming this PC's user folder,
  then tests the unpacked copy with its own Python (all unit tests) and the real launcher on a test port.
  Defender: no threats. Version 1.0.0 -> 1.1.0. Published by the owner 2026-12-03 as release v1.1.0
  (https://github.com/mAgNiFiCeNtTaCo/YGOMath/releases/tag/v1.1.0); the uploaded zip's SHA-256 matches the tested one.
- Tests: 230 (`tests/test_singles.py` 10, `tests/test_portable.py` 3, case-rate server tests 2); e2e all checks pass
  (seeds a few card prices for the singles format). Slop check: 0 hits (AI_SlopAgent reports/2026-12-03-YGOMath-4.md).
- Fixed on the way: patch scripts using `Path.write_text` turned two LF files into CRLF (restored); a bash heredoc
  turned a backslash into a control character in README (repaired).

### 2026-12-03 (evening): home-screen app, card art, Yu-Gi-Oh theme, Pot of Greed icon
- Owner asked for an app instead of a browser page, "fancy", with Yu-Gi-Oh art. Choices: home-screen app (PWA),
  real card art, full Yu-Gi-Oh theme.
- Phone over https: `tailscale serve --https=5481` -> listener on 127.0.0.1:5481 only; it accepts only the exact
  MagicDNS host and https origin, cookie Secure. `tools/phone_setup.py` (+ `.ps1`, needs admin because ServerHealth
  has a path-served entry) replaces `tools/phone_firewall.py` and removes the old firewall rule. Order matters:
  restart the app with the new code first (the old server held 100.x:5481). Owner ran it; `--check` OK.
- Home-screen app: `web/manifest.webmanifest`, `web/sw.js` (shell refreshed in the background, art cache-first,
  API and pages always from the network, offline page), icons, apple-touch-icon; PC opens Edge `--app`.
- Card art: `ygomath/art.py` (YGOPRODeck card list per set, set picture, art crops; saved in `data/art/`, refreshed
  weekly, requests spaced 100 ms+, one-hour back-off on failures), routes `/api/art/<set>` and `/art/<name>`;
  23 tests in `tests/test_art.py` with fixtures. Chase cards ranked by price, then rarity.
- Theme: `web/theme.css` (arena background, gold card frames, foil per rarity on hit buttons, card-flip on new
  results, hit flash with dim backdrop, splash). Checked at true iPhone size with `tests/phone_shots.py` (Edge
  DevTools protocol, standard library only).
- Logo: painted Millennium Puzzle tries with ImageMaker's Z-Image model (`tools/paint_logo.py`; text alone gave a
  point-up pyramid every time, so it paints over a drawn sketch, img2img). Owner wanted real Yu-Gi-Oh art instead:
  `tools/logo_art.py` fetched 14 iconic card arts, owner picked Pot of Greed. `tools/make_icons.py --art` writes the
  icons to `data/brand/` (served instead of `web/` icons, also `data/ygomath.ico` for the shortcuts);
  `specs/logo/` is gitignored. Test added (215).
- Slop check (diff): 0 scanner hits; one cute splash line put back to "Opening YGOMath…"
  (AI_SlopAgent reports/2026-12-03-YGOMath-3.md).
- Resources 2026-12-03 18:49 (running, not live): YGOMath 1 process, CPU 0%, RAM 33 MB, ports 5480 5481, disk 62 MB;
  whole PC CPU 6% of 32 threads, RAM 24.7 of 64 GB, GPU 27%.
- Open: iPhone icon updates only after removing and re-adding the home-screen icon; CONTRACT.md still describes
  the old phone listener and lacks the art routes.

### 2026-12-03: research, plan, build, two review rounds, install
- Research (3 stations, Fable): Whatnot fees (8% commission on the item; 2.9% + $0.30 per order on item +
  buyer shipping + tax; each pack won live is its own order, inferred from three Whatnot pages; Texas tax on the
  processing fee; giveaways cost prize + label), formats and Whatnot's rules (pack battles, bounties, hit-or-refund
  and wheels not allowed; rip til you hit not named in any policy), pull rates (no official core-set odds; about
  2 Secret / 4 Ultra / 18 Super per core box from tallies; Starlight about 1 per 3 boxes; Rarity Collection V
  official 1-in-4 / 1-in-6 slot odds), prices (TCGCSV primary; TCGplayer API closed; no public Whatnot Yu-Gi-Oh
  sale data). Merged into RESEARCH.md; `research/` keeps the full notes.
- Owner's choices: PC + iPhone; products: core boxes, Rarity Collection / special, side sets, tins; buyer pays
  Whatnot shipping; formats: single packs, rip til you hit, breaks, battles/giveaways (battles then shown as not
  allowed); standard fees; fee-check warning after 30 days; YGOMath may read NewsBot's price database read-only.
- PLAN.md approved, CONTRACT.md written (file ownership, integer cents, basis points, API, result shape).
- Build (3 stations, Fable): `ygomath/calc.py` (all maths, Monte Carlo 10,000 runs, seed 20261202, hit model with
  k-per-box placement + per-pack chances, one foil slot in core sets), server + SQLite + TCGCSV + NewsBot reader +
  phone PIN listener (pattern copied from Yugioh_NewsBot), six screens + PIN page (phone first, inline SVG chart).
- Review panel on the maths (correctness, probability, tests + judge): 7 findings, among them an unbounded
  "open more packs" loop, packs-per-run 40% low on one box (cut-off run left out), a crash on tiny typed chances,
  live refunds missing the first purchase's shipping, break-even up to 2 cents high (per-fee rounding makes take
  non-monotone), and weak tests (19 of 32 mutants survived). All fixed (`specs/FIX-calc.md`), 42/42 mutants caught.
- Usage limit: the Fable stations hit their limit at about 01:00; at the owner's choice the fix and server-finish
  stations were reopened on Opus. Server finish: market-based starting price guess (History sales first, then TCGCSV
  market x 100/130/150%, cost last), refund `new_buyer` stored, live TCGCSV check (BETB box $50.21, pack $2.20),
  NewsBot read-only read (131 BETB rows, match TCGCSV to the cent).
- Re-check panel: all 7 fixed; 2 small new bugs + test gaps, fixed by the orchestrator: per-show pack limit raised
  to 2 x stock limit (a full 5,000-pack stock can finish its last run), chances below 0.0001% left out of set data
  and refused by the pull-rate editor, error text without "sell fewer runs" when no runs are set, 8 new tests.
- Slop check (AI_SlopAgent reports 2026-12-03-YGOMath.md and -2.md): stale price help lines (said "130% of your
  cost" after the server switched to market prices), raw option ids in a help line, a build-team note in a comment;
  all fixed. README.md, HOW_TO_USE.md, TEST_RESULTS.md written; `tests/e2e_check.py` added.
- Finding worth knowing: at today's market ($50.21 box = $2.09 a pack), single packs at the 130% guess lose money
  in every simulated show; break-even is about $3.15 a pack (the $0.30 per order and 2.9% on the buyer's shipping).
- Brain fix: `_brain/resources.py` read PowerShell output in the console code page; a curly quote in a running
  program's command line broke the JSON. Now UTF-8 both ways.
- Resources (2026-12-03 01:57): YGOMath 1 process, 0% CPU, 33 MB RAM, ports 5480 5481, 7 MB disk; whole PC CPU 6%
  of 32 threads, RAM 27.8 of 64 GB, GPU 28%.
- Open: the owner runs the firewall line for the phone; checks in Seller Hub whether each pack won pays its own
  $0.30, their commission tier, and a past giveaway label; weighs one packed pack (envelope vs $4.47 package); presses
  "Update prices" for their sets. The phone page itself has not been opened on the iPhone yet.
