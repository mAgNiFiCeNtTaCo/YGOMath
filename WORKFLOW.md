# YGOMath: how it was built

Transcripts live in `~/.claude/projects/D--ClaudeProjects-YGOMath/<id>*.jsonl`. `WORKFLOW.html` is the picture of
the same record (drawn from `workflow.json` by `_brain/workflow.py` on each /save-progress).

Codex transcripts live under `~/.codex/sessions`.

## 2026-12-13 Millennium Vault

One Codex session (codex-2026-12-13-0346, 03:46–04:11 Central) reviewed the screens and received owner approval.
It saved a rollback branch, captured sample screens, updated the web interface and guide, and tested the portable build.
All 289 tests passed in the project and in the zip. Run the browser checks separately to avoid test port collisions.

The artwork follow-up (12:33–12:40 Central) replaced the missing-set emblem with official card art.
Checked the desktop and phone layouts, missing images and the 1.4.1 portable build.

## 2026-12-02 to 2026-12-03: research, plan, build, two review rounds

### At a glance
18 sessions: 1 orchestrator, 3 research stations, 3 build stations, 2 stations that never started (usage limit),
2 Opus stations (fix + server finish), 2 review panels (3 + 2 reviewers, 2 judges).

```
orchestrator 478f7494
  -> research: fees+formats 6c656fbe, pull rates 45b66894, prices 4f20fd12  -> RESEARCH.md, PLAN.md (owner OK)
  -> CONTRACT.md -> build: calc 8b0a096d, server ad348940, UI 29f32b09
       calc -> review panel: correctness e4730cfe, probability 809a33e4, tests 5f9846f6 -> judge b05ba65a
       -> fix (Fable a7a2b2fe, never ran) => fix (Opus 507e1fd8) -> re-check: correctness 83fc6a11, tests c9501360
          -> judge 7132bdfc -> orchestrator fixes the follow-ups
       server -> finish (Fable badb7ed5, never ran) => finish (Opus e3b88d86)
  -> orchestrator: end-to-end check, slop check, docs, install, save
```

### Timeline (local time, Central)
| Time | What happened |
|---|---|
| 12-02 23:00 | Owner's brief ("Build with Nodeterm orchestration", Fable for agents, no worktrees) |
| 23:03-23:18 | Three research stations; owner answers platform, products, shipping, formats |
| ~23:20 | RESEARCH.md + PLAN.md; owner approves the plan and NewsBot read-only access |
| 12-03 00:40 | CONTRACT.md; build team of three opened; review panel armed behind calc |
| 00:55 | Calc done (46 tests); panel starts |
| 01:00 | Fable usage limit: server and UI stations stop at their last step (UI's work complete, server's report missing) |
| 01:02 | Judge's verdict: 7 findings |
| 01:03 | Fix and server-finish stations opened on Fable: limit hit before their first turn |
| 01:04 | Owner asks Fable or Opus; orchestrator recommends Opus; owner: "go" |
| 01:06-01:37 | Fix (Opus) and server finish (Opus) |
| 01:37-01:47 | Re-check panel: all 7 fixed, small follow-ups |
| 01:47-01:57 | Orchestrator fixes follow-ups, end-to-end check 41/41, slop check, docs, shortcuts, app started |

### Every session
| Stage | Session | Role (canvas node) | Time | Changed | Did | Outcome |
|---|---|---|---|---|---|---|
| Lead | 478f7494 | Orchestrator (Whatnot rip profit calculator app) | 23:00-02:00 | RESEARCH.md, PLAN.md, CONTRACT.md, specs/BRIEF-*, README, HOW_TO_USE, TEST_RESULTS, tests/e2e_check.py, ReCheckFixes in tests/test_calc.py, 4 small calc.py fixes, pullrates.py guard | Planned, briefed, merged research, judged reports, fixed re-check follow-ups, slop check, install | done |
| Research | 6c656fbe | Research: Fees & Formats | 23:03-23:11 | research/fees_formats.md | Whatnot fees from the help-center API, format rules quoted | done |
| Research | 45b66894 | Research: Pull Rates | 23:03-23:18 | research/pull_rates.md, .json | 21 products; core odds unofficial; per-box modelling advice | done |
| Research | 4f20fd12 | Research: Prices | 23:03-23:08 | research/prices.md | TCGCSV primary; NewsBot DB readable; no Whatnot YGO data | done |
| Build | 8b0a096d | Build: Calc (maths + tests) | 00:40-00:55 | ygomath/calc.py, defaults.json, tests/test_calc.py | All maths, 46 tests, 0.8-1.5 s per 10,000 shows | done |
| Build | ad348940 | Build: Server + data | 00:40-01:00 | ygomath/ server, db, prices, pullrates, paths, launch.pyw, tools/, server/db/prices tests | Everything but its report and live check | stopped by usage limit |
| Build | 29f32b09 | Build: UI screens | 00:40-01:00 | web/, specs/REPORT-ui.md | Six screens + PIN page, 42 screenshots, real-server flow clean, own slop check | done (limit hit at the very end; its helper scripts were left empty) |
| Review | e4730cfe | Verify: correctness | 00:55-01:00 | specs/REVIEW-correctness.md | Tiny-chance crash, unbounded open-more, refund gap, break-even 2 cents | done |
| Review | 809a33e4 | Verify: probability | 00:55-00:59 | specs/REVIEW-probability.md | Packs-per-run 40% low, one-foil-slot breach, same crash and loop | done |
| Review | 5f9846f6 | Verify: tests | 00:55-01:01 | specs/REVIEW-tests.md | 19 of 32 mutants survive | done |
| Judge | b05ba65a | Verify: verdict | 01:01-01:02 | specs/VERDICT-calc.md | 7 ranked findings, probes re-run | done |
| Fix | a7a2b2fe | Fix: Calc (review findings), Fable | 01:03 | - | Usage limit before its first turn | superseded (closed) |
| Finish | badb7ed5 | Finish: Server, Fable | 01:03 | - | Usage limit before its first turn | superseded (closed) |
| Fix | 507e1fd8 | Fix: Calc (Opus) | 01:06-01:37 | calc.py, tests/test_calc.py, web/app.js (refund toggle), specs/FIX-calc.md | All 7 fixed, 176 tests, 42/42 mutants | done |
| Finish | e3b88d86 | Finish: Server (Opus) | 01:06-01:37 | server.py, tests/test_server.py, specs/REPORT-server.md | Market-based price guess, refund new_buyer, live TCGCSV + NewsBot checks | done |
| Re-check | 83fc6a11 | Verify: correctness | 01:37-01:45 | specs/RECHECK-correctness.md | Open-more refuses near-limit stock; 1e-320 rate still crashes | done |
| Re-check | c9501360 | Verify: tests | 01:37-01:46 | specs/RECHECK-tests.md | Test gaps on real set data, pack max path, cut-off packs | done |
| Judge | 7132bdfc | Verify: verdict | 01:46-01:47 | - (verdict in its reply) | All 7 fixed; 7 small follow-ups, none blocking | done |

### What went wrong, and the lesson
- **Every `--prompt-file` brief arrived cut off at its first double quote** (`(station "Pull Rates")` became
  `(station Pull`): nodeterm types `claude "$(cat file)"`. The stations found the full brief in `specs/` on their
  own. Lesson: no double quotes in a brief passed with `--prompt-file`, and name the brief's own path in it.
- **The Fable usage limit** stopped three stations at 01:00 and two more before they started. Closing the stuck
  stations and reopening on Opus with the same briefs lost no work; the re-check panel had to be re-armed.
- **Help text drifted from behaviour** after a later station changed where defaults come from; caught by reading
  in the slop check, not by any test.
- The review panels paid off: 7 real maths bugs before anything shipped, then 2 more on the re-check.
