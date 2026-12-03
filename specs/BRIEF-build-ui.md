# Build brief: the screens (station "UI")

You are a senior front-end developer building the screens of YGOMath, a Whatnot rip-profit calculator for a
Yu-Gi-Oh! seller who is not a programmer and will use Live mode on an iPhone DURING a live stream. Working folder:
`D:\ClaudeProjects\YGOMath` (shared with two other stations working at the same time; touch ONLY `web/` and
`specs/REPORT-ui.md`).

Read first: `D:\ClaudeProjects\CLAUDE.md`, `PLAN.md`, `CONTRACT.md` (section 3 is your spec; section 2 is the API you
call; section 1.6 is the result shape you show), `D:\ClaudeProjects\_brain\INDEX.md` "Shared lessons" (phone
lists must not redraw under a thumb; sticky + body overflow; etc.). Load the `dataviz` skill before the chart.

Do:
1. `web/index.html`, `web/app.js`, `web/app.css`, `web/icon.svg`, `web/login.html` (phone PIN page, posts to
   `/api/login`). Vanilla JS, no libraries, no CDN, works offline from the PC. Plain-words labels with one-line
   help; never "guaranteed"; every result shows range + chance of a loss and says it's an estimate.
2. Dollar/percent fields: friendly typing ("4.5", "$4.50", "8%"), converted to cents/bps; empty or bad fields get a
   clear message next to the field; the API's `error` text shown when it refuses. Never show NaN, Infinity,
   undefined or a blank number.
3. Live tab: huge buttons, running profit vs estimate in large type, undo, polling every 3 s without redrawing
   lists under the thumb; works at 390 px wide.
4. A mock mode for your own testing: `web/app.js` with `?mock=1` uses canned API answers you write in
   `web/mock.js` (shapes from CONTRACT §1.6 and §2), so you can check every screen before the server exists.
   Check it with headless Edge (`C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe --headless
   --screenshot ...`, temp profile; see the shared lesson about downloads) at 390x844 and 1366x900, look at the
   screenshots, and fix what's off. Keep screenshots in `specs/shots/`.
5. When `ygomath/server.py` and `ygomath/calc.py` exist (other stations are writing them), start the server on a
   test port (e.g. `python -m ygomath.server --port 5488 --no-phone --data <temp dir>` or whatever its `--help`
   says), check the real flow once (add batch -> plan -> compare -> live -> history), stop it, and note any
   mismatch with the contract in your report. Don't edit their files.
6. `specs/REPORT-ui.md`: screens built, screenshots taken, mismatches found.

When done, run
`sh "%APPDATA%\node-terminal\canvas-control\nodeterm.sh" report-outcome --outcome succeeded --note "<one line>"`
(or `--outcome failed --note "<why>"`).
