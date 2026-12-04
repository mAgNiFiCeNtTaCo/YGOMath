# YGOMath: progress log

Rip profit calculator for the owner's Yu-Gi-Oh! Whatnot streams: enter what the product cost, pick a format, and
see the expected profit after Whatnot's fees, its range, the chance of a loss and the break-even price; Live mode on
the iPhone during a stream; History of real against predicted.

## Where it stands (2026-12-03, evening)
- Built, tested and installed on the PC; a home-screen app on the iPhone. Desktop + Start menu "YGOMath" opens it in
  its own Edge app window; "Stop YGOMath" in the Start menu. PC http://127.0.0.1:5480/; phone
  https://taco.tail060b61.ts.net:5481/ through `tailscale serve` (set up 2026-12-03 with `tools\phone_setup.py`,
  checked with `--check`), behind a 6-digit PIN (Settings tab). Safari: Share, Add to Home Screen.
- Look: dark duel-arena theme (`web/theme.css`), real card art per product from YGOPRODeck (chase-card strip,
  booster picture, art behind the Live profit, a card flash on each hit), app icon Pot of Greed made from the
  real card art (kept in `data/brand/`, never committed; the repo keeps a drawn gold emblem).
- Download for other PCs: `python tools\build_portable.py` -> `dist/YGOMath-<version>.zip` (1.1.2 built; 1.1.1 published).
- Tests: 230 pass (`python -m unittest discover -s tests`); end to end `python tests\e2e_check.py` all checks
  pass (art included); phone-size screenshots `python tests\phone_shots.py` -> `specs/shots/phone-*.png`.
- Formats: single packs (auction / buy it now), rip til you hit (one price, and per pack), pack break (slots),
  attribute / type / archetype break, giveaways; pack battles and hit-or-refund greyed out (Whatnot's rules).
- Sources: fees from Whatnot's help pages (read 2026-12-02), pull rates for 21 products, prices from TCGCSV and
  read-only from Yugioh_NewsBot's database. All in RESEARCH.md with URLs and dates.

## Log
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
