# YGOMath: progress log

Rip profit calculator for the owner's Yu-Gi-Oh! Whatnot streams: enter what the product cost, pick a format, and
see the expected profit after Whatnot's fees, its range, the chance of a loss and the break-even price; Live mode on
the iPhone during a stream; History of real against predicted.

## Where it stands (2026-12-03)
- Built, tested and installed on the PC. Desktop + Start menu shortcut "YGOMath" (`tools\install.py` run
  2026-12-03), "Stop YGOMath" in the Start menu. PC page http://127.0.0.1:5480/, phone page on the Tailscale
  address port 5481 behind a 6-digit PIN (shown on the PC's Settings tab). Running since 2026-12-03 01:55.
- **Phone needs one step from the owner:** the Windows Firewall rule (admin): `python tools\phone_firewall.py`
  prints the line to paste into PowerShell as administrator.
- Tests: 185 pass (`python -m unittest discover -s tests`, calc 75 / server 48 / db 26 / prices 36);
  end to end `python tests\e2e_check.py`: 41/41. See TEST_RESULTS.md.
- Formats: single packs (auction / buy it now), rip til you hit (one price, and per pack), pack break (slots),
  attribute / type / archetype break, giveaways; pack battles and hit-or-refund greyed out (Whatnot's rules).
- Sources: fees from Whatnot's help pages (read 2026-12-02), pull rates for 21 products, prices from TCGCSV and
  read-only from Yugioh_NewsBot's database. All in RESEARCH.md with URLs and dates.

## Log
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
