# F_code: Code inventory and hygiene (READ-ONLY)

Repo: dukaelementsdotcom/autopilot, main at 87d15a1 (2026-12-06). Local clone at /home/claude/autopilot matches origin/main. Checked 2026-12-08.

## Scope covered / not covered

- Covered: every file under rm/ (incl. rm/evo/, rm/agent_ideas/, rm/plans/, rm/studies/), relay/, relay-render/; all 22 workflows; import graph (static grep, incl. indented imports); branches via `git ls-remote` and `gh api`; requirements.txt versus imports; secret-name scan (names only, no values printed).
- Method: LIVE = reachable by import chain from the scheduled entry points (rm.run via research.yml hourly, rm.fast via fast.yml every 5 min, rm.vault via vault.yml daily, rm.agent_team and rm.planner via agent_team.yml weekly, rm.evo.run via evolve.yml which research.yml dispatches at 01 UTC). Result: 50 modules.
- Status legend: LIVE = in that closure. STUDY = run only by its own manual study workflow, writes rm/studies/. LAB = labtest_* run only by labtest.yml (any module name) or read only by other lab code. MANUAL = manual workflow, not a study (walkforward via audit.yml; collect_more also has a manual one-off). DEAD = no importer and no workflow.
- Not covered: the logic of each module (other auditors own the decision path); running any test or script (not run; "tests" below are read-only). Not checked: GitHub repo settings, Render/Vercel dashboards, whether RELAY_KEY is set on Render (cannot be read from repo).
- Prior audits: docs_audit/INVENTORY.md section 7 already lists the unreferenced labs and test_gate; that is still true (see table). Not re-verified: FULL_AUDIT item 22 (deribit/liq dead collection).

## Inventory

| file | lines | purpose | imported by | run by | status |
|---|---:|---|---|---|---|
| rm/__init__.py | 0 | Empty package marker. | none | none | n/a (package marker) |
| rm/account.py | 175 | The $500 account: trades ONLY the machine's current best rule ("champion of champions"), compounding, forward in time. | referee, run | via research.yml (rm.run) import chain | LIVE |
| rm/agent_rule.py | 66 | AGENT TEAM, the safe tester. The AI never writes code: it writes ONE true/false rule over a fixed list of past-only me... | none | none | DEAD |
| rm/agent_team.py | 172 | Agent Team: Reads health.json, invents a valid DSL/Judge hypothesis via Gemini or Groq, | none | agent_team.yml (weekly) | LIVE |
| rm/aggflow.py | 77 | TRADE-LEVEL AGGRESSOR FLOW (owner, Dec 3: the game-changer data candidate). | collect_more | via research.yml (rm.run) import chain | LIVE |
| rm/arbiter_study.py | 74 | ARBITER SHARPNESS STUDY (owner, Dec 3): can the Arbiter be made sharper? Tested the same way as every other change: wa... | none | arbiter_study.yml | STUDY |
| rm/arbiter_windows.py | 59 | ARBITER WINDOWS CHECK (owner, Dec 3): do the candidate changes from arbiter_study hold across different time periods? | none | arbiter_windows.yml | STUDY |
| rm/archive.py | 28 | PERMANENT MEMORY: nothing the referee experienced is ever thrown away. | account, challengers, health +4 | via research.yml (rm.run) import chain | LIVE |
| rm/blitz.py | 109 | BLITZ LAB v3 (owner's idea, rebuilt Nov 27): aggressive paper experiments, nothing off the table, but a FAIR compariso... | run, sweep | via research.yml (rm.run) import chain | LIVE |
| rm/blitz_backtest.py | 73 | BLITZ BACKTEST ON THE ARBITER'S OWN DECISIONS (owner's process, Nov 23): before a contestant races live, replay it on ... | short_sweep, sweep | blitz_backtest.yml | STUDY |
| rm/blocks.py | 77 | Invented building blocks. The AI may propose NEW measurements as small formulas. They are never run as code: | features, ideas | via research.yml (rm.run) import chain | LIVE |
| rm/bocpd.py | 58 | BAYESIAN ONLINE CHANGEPOINT DETECTION (Adams & MacKay 2007) over the whole history, on complete 6-hour blocks of two s... | referee | via research.yml (rm.run) import chain | LIVE |
| rm/book.py | 120 | ORDER-BOOK HISTORY: Binance's free public archive of the futures order book (how much money is waiting to buy and to s... | collect, witnesses | via research.yml (rm.run) import chain | LIVE |
| rm/challengers.py | 525 | CHALLENGERS: every new ability is a clone of the referee that differs by exactly ONE thing. | blitz_backtest, integrity, labtest_gates +8 | via research.yml (rm.run) import chain | LIVE |
| rm/collect.py | 174 | COLLECTORS: data gathered NOW so it has history when the next build starts using it. | aggflow, collect_more, run | via research.yml (rm.run) import chain | LIVE |
| rm/collect_more.py | 181 | MORE COLLECTORS (owner, Nov 24): the free sources from the data wish-list. Nothing here changes a decision; it only bu... | collect | collect_test.yml (manual one-off) | LIVE (also manual) |
| rm/compass.py | 270 | COMPASS: the market-intelligence engine. It reads the whole world and hands the Arbiter evidence (witnesses), never de... | challengers, collect, collect_more +7 | via research.yml (rm.run) import chain | LIVE |
| rm/config.py | 61 | Settings for the Research Machine. Everything else adapts automatically. | account, agent_rule, agent_team +61 | via research.yml (rm.run) import chain | LIVE |
| rm/demo.py | 250 | BINANCE DEMO ACCOUNT: the Arbiter's trades mirrored as real orders on Binance's free futures demo (fake money, real or... | fast, labtest_demo, labtest_demoread +1 | via research.yml (rm.run) import chain | LIVE |
| rm/deribit.py | 82 | DERIBIT OPTIONS RECORDER (storage only, for the January bull-market build; NOT a witness, used by nothing yet). | collect | via research.yml (rm.run) import chain | LIVE |
| rm/exit_policy_study.py | 97 | LEARNED EXIT POLICY (owner, Dec 2): replace the clock with a situational decision. Goal: smaller drawdowns, and profit... | none | exit_policy.yml | STUDY |
| rm/fast.py | 48 | FAST LANE (every few minutes, takes seconds): books what the own server saw to the minute on open trades (target reach... | none | fast.yml (every 5 min) | LIVE |
| rm/features.py | 241 | Hourly panel: for every coin and hour, what was known at the START of that hour (features) and what happened | arbiter_study, arbiter_windows, blitz_backtest +30 | via research.yml (rm.run) import chain | LIVE |
| rm/fetch.py | 200 | Incremental downloader for Binance's free public archive (data.binance.vision). | book, fetch_more, labtest_universe +1 | via research.yml (rm.run) import chain | LIVE |
| rm/fetch_ext.py | 96 | Extra free data the machine can 'see' beyond Binance (all public, no keys). Each source is optional: | features, labtest_bull, run | via research.yml (rm.run) import chain | LIVE |
| rm/fetch_more.py | 153 | More free data, chosen for the goal (catching 2-10% moves): | run | via research.yml (rm.run) import chain | LIVE |
| rm/growth.py | 39 | VOLVOX GROWTH: one small snapshot a day of the measurable signs of learning, so the dashboard can draw REAL curves. | report | via research.yml (rm.run) import chain | LIVE |
| rm/guard.py | 99 | SERVER GUARD + SHOCK MEMORY. GitHub does the thinking, the always-on server does the reacting. | fast, referee | via research.yml (rm.run) import chain | LIVE |
| rm/health.py | 201 | HEALTH REPORT: one downloadable file (docs/health.json) that says whether the machine is working properly, overnight i... | run | via research.yml (rm.run) import chain | LIVE |
| rm/ideas.py | 451 | Where ideas come from — no human needed: | compass, labtest_ai, planner +1 | via research.yml (rm.run) import chain | LIVE |
| rm/integrity.py | 204 | INTEGRITY: the parts that keep the evidence honest and make the learning visible. | account, challengers, fast +2 | via research.yml (rm.run) import chain | LIVE |
| rm/judge.py | 592 | The judge. Turns a hypothesis into trades on the hourly panel and grades it on three separate stretches of time: | account, arbiter_study, arbiter_windows +31 | via research.yml (rm.run) import chain | LIVE |
| rm/lab.py | 48 | Gambling lab: the same trades, different betting systems. Casinos know the betting system cannot change the odds of ea... | none | none | DEAD |
| rm/labtest_ai.py | 24 | LAB TEST: the AI clients. Gemini Flash and Pro directly, Groq as usual, the automatic fallback (Groq key removed), the... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_bull.py | 179 | LAB TEST: a bull-market LONG edge (research only; the live system is not touched). | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_deepseek.py | 55 | SECOND OPINION (owner's request, Nov 16): ask a DeepSeek reasoning model on Groq the same design question Fable answer... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_demo.py | 22 | LAB TEST (no docstring): places a tiny DOGEUSDT order on the Binance demo, sets stop and target, reads back. | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_demoread.py | 14 | READ-ONLY: what the Binance demo holds right now (positions, normal and conditional orders). Changes nothing. | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_exits.py | 129 | LAB TEST: exits and trade slots on the Arbiter's OWN picks (entries and odds identical; research only, nothing live ch... | labtest_exits2 | labtest.yml (manual, any module) | LAB |
| rm/labtest_exits2.py | 101 | LAB TEST 2: the owner's three-step exit on the Arbiter's own picks (same entries, same odds, same day slot; research o... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_gates.py | 46 | LAB TEST (on demand): across the walk-forward periods (brain retrained for each, tested on the following unseen 120 da... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_gold.py | 116 | LAB TEST: gold (and silver) as a contestant. Daily gold futures history from Yahoo (GC=F, SI=F, ~25 years) plus the dr... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_liq.py | 14 | LAB TEST: does the liquidation collector work with the key, and what does the data look like? | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_long.py | 69 | LAB TEST: a long side with its OWN question. Walk-forward (each 120-day window unseen; trained on the years before, ba... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_newwit.py | 41 | LAB TEST: the two new witnesses (cvd, xoi) - backfill, NO-LOOK-AHEAD check (values identical when the later history is... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_pace.py | 58 | LAB TEST: is one trade a day the right cap? Walk-forward (the brain retrained before each 120-day window it never saw)... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_pyramid.py | 65 | LAB TEST (on demand): does holding / pyramiding the Arbiter's signals beat the +2% target? And how often does a 20% mo... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_reading.py | 37 | LAB TEST: how accurate can a market reading be, and at what cost in coverage? Bitcoin's direction over the next 1, 3 a... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_scalp.py | 63 | LAB TEST: small targets at high leverage. For the current brain's graded calls on its unseen exam window (newest ~120 ... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_tide.py | 105 | LAB TEST (owner, Nov 17): MARKET TYPE -> which side may trade. Walk-forward: for each past period the whole brain is r... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_universe.py | 48 | LAB TEST: would a wider coin universe give the Arbiter more real Grade A setups? The CURRENT brain (unchanged) grades ... | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_xs.py | 83 | LAB TEST (on demand), two new approaches, walk-forward over past periods (trained only on earlier data): | labtest_xs2, labtest_xs3 | labtest.yml (manual, any module) | LAB |
| rm/labtest_xs2.py | 77 | LAB TEST cycle 2. A: screened composite ranking: for each period, every measurement is scored on PAST data only as a | none | labtest.yml (manual, any module) | LAB |
| rm/labtest_xs3.py | 52 | LAB TEST cycle 3: is the edge at SHORT horizons? Every 4 hours: predict which coins beat / lag the others over the nex... | none | labtest.yml (manual, any module) | LAB |
| rm/level_study.py | 66 | KEY-LEVEL + HOLD-TIME STUDY (owner request Nov 23). Still no signal and no brain: raw questions on all the history we ... | none | level_study.yml | STUDY |
| rm/liq.py | 122 | LIQUIDATION HISTORY (Coinalyze, free API key in the COINALYZE_KEY secret): forced closures of longs and of shorts, per... | collect, labtest_liq, witnesses +1 | via research.yml (rm.run) import chain | LIVE |
| rm/livew.py | 324 | LIVE-HISTORY WITNESSES: evidence we record ourselves (it cannot be downloaded for past years), so it can never take th... | overseer, witnesses | via research.yml (rm.run) import chain | LIVE |
| rm/longs.py | 169 | LONG CONTESTANTS (owner, Nov 17): each idea races live in its own $500 shadow account, trading LONGS only, one new tra... | challengers, shorts, specialists | via research.yml (rm.run) import chain | LIVE |
| rm/loss_cap_study.py | 81 | LOSS-CAP AND MARGIN SWEEP (owner, Dec 2): less drawdown and the most profit, with no single loss allowed to dominate. | none | loss_cap.yml | STUDY |
| rm/overseer.py | 313 | THE OVERSEER: one part whose only job is to watch all the others, so nobody has to check the dashboard every day. | health | via research.yml (rm.run) import chain | LIVE |
| rm/pattern_lab.py | 71 | PATTERN LAB (owner, Dec 3): forge and test trading patterns on the full history, not on the three days of trades. | none | pattern_lab.yml | STUDY |
| rm/planner.py | 64 | WEEKLY PLANNER (owner approved Nov 22): ONE AI call that reads where Volvox stands and writes a ranked 'what to test n... | none | agent_team.yml (weekly) | LIVE |
| rm/profit_stop_study.py | 92 | PROFIT-TAKING AND STOP STUDY (owner, Dec 2): blitz stays at 30% margin, 20x, full target at +22.5% on margin (the maxi... | none | profit_stop.yml | STUDY |
| rm/referee.py | 1206 | THE REFEREE: one brain that weighs every kind of evidence, picks at most ONE trade a day, and manages it by evidence. | agent_rule, arbiter_study, arbiter_windows +33 | via research.yml (rm.run) import chain | LIVE |
| rm/regime_backtest.py | 109 | REGIME COMPOSITE BACKTEST (owner request Nov 27): does the macro/micro vote (rm/regime_vote.py) predict anything, on a... | none | regime_backtest.yml | STUDY |
| rm/regime_vote.py | 244 | REGIME VOTE: Dynamic Macro & Micro Voting Engine with Rolling IC & Time-Decay. | regime_backtest, run | via research.yml (rm.run) import chain | LIVE |
| rm/report.py | 994 | Writes the dashboard (docs/index.html — one static page, data embedded) and sends Telegram notes. | fast, health, overseer +1 | via research.yml (rm.run) import chain | LIVE |
| rm/run.py | 318 | One research day. Run by GitHub Actions every day (or by hand):  python -m rm.run | none | research.yml (hourly) | LIVE |
| rm/session_study.py | 101 | SESSION + ENTRY STUDY (owner request Nov 23). No signals, no brain: it asks the raw questions behind the 'blitz' idea ... | blitz_backtest, level_study | session_study.yml | STUDY |
| rm/short_sweep.py | 184 | SHORT-FIRST SWEEP (owner, Nov 30; revised Nov 30 after the first run): find one fixed, tradeable way to short, sized a... | none | short_sweep.yml | STUDY |
| rm/shorts.py | 238 | SHORT CONTESTANTS + SNIPER (owner, Nov 22). Each races live in its own $500 shadow account, one new trade a UTC day, a... | challengers, exit_policy_study, loss_cap_study +4 | via research.yml (rm.run) import chain | LIVE |
| rm/smart_study.py | 87 | SMART-EXIT STUDY (owner, Dec 2): do the blitz-smart exit rules beat a fixed target and the session hold cap, on the sc... | none | smart_study.yml | STUDY |
| rm/specialists.py | 194 | WILD-MARKET SPECIALISTS: different tools for the days the main policy sits out. Each runs as a challenger with its own... | referee | via research.yml (rm.run) import chain | LIVE |
| rm/study_exits.py | 172 | EXIT-TIMING STUDY on the live scored-call ledger (owner, Nov 30): learn how long a trade should be held and when a tim... | none | study_exits.yml | STUDY |
| rm/sweep.py | 111 | UNIVERSAL BLITZ SWEEP (owner, Nov 28): find ONE fixed way to size, lever, stop and exit that could trade anything, and... | none | sweep.yml | STUDY |
| rm/test_gate.py | 5 | one-line test of the side gate: a long is rejected while its side is off and accepted once its condition is met | none | none | DEAD (test, not run) |
| rm/tide.py | 93 | MARKET TYPE READER 'tide' (owner, Nov 17): which way is the market going, from a few grouped readings, so shorts trade... | referee | via research.yml (rm.run) import chain | LIVE |
| rm/tradepatterns.py | 38 | Pattern mining over every closed trade (archive kind "tradefeatures"): which entry conditions, regimes, grades, rules ... | referee | via research.yml (rm.run) import chain | LIVE |
| rm/vault.py | 41 | DATA VAULT: an append-only backup of the recordings that can never be downloaded again (own-server order book, funding... | none | vault.yml (daily) | LIVE |
| rm/walkforward.py | 60 | WALK-FORWARD AUDIT (run on demand, never inside the hourly run): is the Arbiter's edge real, or one lucky window? | agent_rule, labtest_gates, labtest_tide | audit.yml (manual) | MANUAL |
| rm/wide.py | 47 | THE WIDER-UNIVERSE CONTESTANT: the Arbiter exactly as it is (same brain, same grading, same one-trade-a-day policy, sa... | run | via research.yml (rm.run) import chain | LIVE |
| rm/witnesses.py | 273 | NEW WITNESSES: new kinds of evidence, each trained as one extra family and entered as a challenger. | book, challengers, compass +7 | via research.yml (rm.run) import chain | LIVE |
| rm/xoi.py | 93 | CROSS-EXCHANGE OPEN INTEREST AND FUNDING (Coinalyze, the same free key as the liquidations): per coin, summed over the | collect, labtest_newwit, witnesses | via research.yml (rm.run) import chain | LIVE |
| rm/evo/__init__.py | 8 | EVIDENCE FACTORY package docstring: evolution engine that stages evolved voters as Arbiter upgrades. | none | none | n/a (package marker) |
| rm/evo/archive.py | 61 | MAP-ELITES ARCHIVE. Instead of one ranking (which breeds twins of the same winner), the archive keeps the best strateg... | evo/run | via evolve.yml import chain | LIVE |
| rm/evo/dsl.py | 145 | STRICTLY CAUSAL DSL. An expression is a JSON list (an AST): ["op", args...]. Leaves read only columns that are already... | evo/generator, evo/run, evo/stage | via research.yml (rm.run) import chain | LIVE |
| rm/evo/generator.py | 193 | GENERATOR: genetic programming on strategy genomes + an LLM hook (FunSearch-style) that reads the best elites and the ... | evo/oracle, evo/run | via evolve.yml import chain | LIVE |
| rm/evo/guard.py | 19 | MULTIPLE-TESTING GUARDRAIL. With N strategies tried, the best t-stat of N worthless ideas is about sqrt(2 ln N): a luc... | evo/run | via evolve.yml import chain | LIVE |
| rm/evo/oracle.py | 131 | THE ARBITER'S OWN ERRORS, OUT OF SAMPLE. Candidates are scored by how much they lower the Arbiter's odds error, so we ... | evo/run | via evolve.yml import chain | LIVE |
| rm/evo/run.py | 179 | THE NIGHTLY EVOLUTION LOOP (python -m rm.evo.run). Time-budgeted; the archive, the trial counter and the staged voters... | none | evolve.yml (dispatched nightly by research.yml) | LIVE |
| rm/evo/stage.py | 45 | STAGING QUEUE: a strategy that survived every gate becomes ONE extra voter for the Arbiter. It enters exactly like a n... | evo/run, features, witnesses | via research.yml (rm.run) import chain | LIVE |
| rm/data_wishlist.json | 89 | Data wish-list read by report.py:906 and planner.py:36 | report.py, planner.py | none (read at build time) | LIVE (read) |
| rm/goals.json | 36 | Goal ladder wording read by report.py:906 | report.py:906 | none | LIVE (read) |
| rm/idea_board.json | 18 | Strategy ideas waiting to be tested; shown on dashboard | report.py:958 | none | LIVE (read) |
| rm/agent_ideas/*.json (4 files) | - | Saved AI-idea records, globbed by report.py:912 (last 12) | report.py:912 | none | LIVE (read) |
| rm/plans/plan.json | 38 | Weekly planner output shown on dashboard | written by planner.py, read report.py:914 | agent_team.yml | LIVE (read) |
| rm/restore_1328.json | 122 | One-time restore data for shadow accounts wiped Nov 16; still read on every run | referee.py:216 (applied once per contestant) | none | LIVE (read-once; stale) |
| rm/fable_design.txt | 29 | Design brief text sent to a DeepSeek second-opinion lab | labtest_deepseek.py:44 | labtest.yml (manual) | LAB |
| rm/studies/*.json (14 files, incl. short_sweep.json 1.36 MB) | - | Saved outputs of study workflows (results only) | none (read by no code) | written by the study workflows | STUDY (output only) |
| rm/studies/exit_curve.json | 1102 | Output of study_exits.py (no producer workflow beyond study_exits.yml) | none | study_exits.yml | STUDY (output only) |
| .heartbeat (repo root) | - | Monthly heartbeat timestamp written by research.yml; read by no code | none | research.yml (1st of month) | STUDY-like stray (tracked on main) |
| relay/api/live.js | 79 | Vercel function: price relay (identical copy of relay-render/live.js) | none (HTTP via rm/config.py:38) | Vercel deploy (ignoreCommand in vercel.json) | LIVE (served) |
| relay/package.json | 1 | Package manifest for the Vercel relay (no deps) | n/a | Vercel | LIVE (config) |
| relay/vercel.json | 12 | Vercel config: fra1 region, 60 s function limit | n/a | Vercel | LIVE (config) |
| relay-render/server.js | 227 | Own-server / Render relay: /api/live, minute recorder, guard and demo forwarder (no deps) | none (HTTP from rm/fetch.py, rm/guard.py, rm/demo.py) | Render (render.yaml) and own EC2 | LIVE (served) |
| relay-render/live.js | 79 | Price-relay handler required by server.js (identical copy of relay/api/live.js) | server.js:10 | with server.js | LIVE (served) |
| relay-render/package.json | 2 | Package manifest for the Render relay (no deps) | n/a | Render | LIVE (config) |
| relay-render/render.yaml | 12 | Render service definition (frankfurt, free plan, startCommand node server.js) | n/a | Render | LIVE (config) |
| relay-render/aws-setup.sh | 53 | One-time EC2 setup: installs node, writes systemd unit with RELAY_KEY, daily self-update cron | n/a | none (operator runs by hand) | MANUAL |

Notes on the table: "imported by" is the direct importer set from grep (names shortened, rm. prefix dropped). Status for rm/studies JSON and relay config is by role, not import.

## Duplicates, near-duplicates and stray files

The brief's suspected duplicates are topical families, not copies. Line-level similarity (difflib, same file pair) is low:

| pair | line similarity | verdict |
|---|---:|---|
| labtest_exits vs labtest_exits2 | 0.17 | chained: labtest_exits2 imports labtest_exits; both LAB |
| labtest_xs / xs2 / xs3 | 0.24-0.29 | chained: xs2 and xs3 import xs; all LAB |
| fetch / fetch_more / fetch_ext | 0.05-0.10 | different sources; fetch_more imports fetch; all LIVE |
| study_exits vs exit_policy_study | 0.17 | different ledgers and outputs (exit_curve.json vs exit_policy_study.json); both STUDY |
| loss_cap_study vs profit_stop_study | 0.47 | highest pair; separate studies, separate outputs; both STUDY |
| collect vs collect_more | 0.10 | collect_more is imported by collect (LIVE) |
| labtest_tide vs tide | 0.30 | tide is LIVE; labtest_tide is LAB and imports compass, not tide |
| rm/guard.py vs rm/evo/guard.py; rm/archive.py vs rm/evo/archive.py; rm/run.py vs rm/evo/run.py | 0.05-0.11 | same file names, different packages; relative imports work, but grep and logs are confusing (LOW) |
| relay/api/live.js vs relay-render/live.js | identical (diff empty) | VERIFIED true duplicate |

Stray or odd files:
- `.heartbeat` (repo root, tracked): written monthly by research.yml ("monthly heartbeat" step); no code reads it.
- `rm/restore_1328.json`: one-time shadow-account restore (referee.py:211-222, 261). All 15 entries are recorded as applied in the live memory (restored1328 list, 15 names; checked against autopilot-state/memory.json). The file is now a no-op that is still read on every hourly run.
- `rm/fable_design.txt`: NOT stray. Read by labtest_deepseek.py:44.
- `rm/studies/*.json` (14 files, 1.36 MB short_sweep.json): study outputs committed to main by the study workflows. No code reads them.
- `newjs.js`: not present.

## Tests

- Only test file in the repo: rm/test_gate.py (5 lines). It asserts one function, side_live (test_gate.py:2-4). Verified by reading; not executed.
- No workflow runs it. grep of .github/workflows for test_gate, pytest, unittest: no hits. requirements.txt has no pytest.
- No test exists for: referee.py (1206 lines; exit and trade logic in step() and the account code), rm/guard.py (apply/sync of stops and half-takes, called every 5 min by fast.py:13), rm/fast.py itself, rm/demo.py (the Binance demo mirror), rm/account.py (175 lines), rm/judge.py (592 lines, grading).

## Branches

| branch | last commit (UTC) | last message | ahead/behind main | used by | verdict |
|---|---|---|---|---|---|
| main | 2026-12-06 14:56 | "Audit 6 Dec: data layer and APIs complete..." | (HEAD) | all code | code branch |
| evo | 2026-12-08 03:34 | "evolution 2026-12-08" | no common ancestor (orphan) | research.yml:74-75 and evolve.yml:36-47 (restore and save archive) | LIVE data branch, not code |
| vault | 2026-12-07 13:50 | "vault: 2026-12-07" | no common ancestor (orphan) | vault.yml:34-45 | LIVE data branch, not code |
| state | 2026-12-08 11:36 | "memory 2026-12-08" | no common ancestor (orphan) | research, fast, study workflows | LIVE data branch, not code |
| referee-stage1 | 2026-11-07 20:06 | "Health report (downloadable self-check)..." | 0 ahead / 328 behind | no workflow, no code reference | STALE, abandoned |
| stage2-data | 2026-11-07 21:14 | "Fix: Coinbase premium used archive-only BTC prices..." | 0 ahead / 316 behind | no workflow, no code reference | STALE, abandoned |

## requirements.txt

- Pinned (exact): numpy 2.5.3, pandas 3.0.5, pyarrow 26.0.0, requests 2.34.2, scikit-learn 1.9.1, joblib 1.6.0. All are imported by rm/ (sklearn 23 import sites, numpy 15, pandas 6, joblib 6, pyarrow 4, requests 2).
- Unpinned: `lxml` (last line). No import of lxml anywhere in rm/ (only xml.etree at collect.py:137). Unused.
- Missing: `scipy`. Imported by the LIVE path at rm/bocpd.py:9 (`from scipy.special import gammaln`), reached from referee.py. Probably installed only as a transitive dependency of scikit-learn (SUSPECTED; not checked in the installed env).
- vault.yml:27 installs `pip install pandas pyarrow` with no pins and no requirements.txt.

## Findings

### HIGH

H1. Trade and exit logic runs with no automated check. VERIFIED. The only test (rm/test_gate.py) covers one gate function and no workflow runs it. Changes to referee.py, guard.py, fast.py or demo.py ship with no test run (see Tests). Risk class: money/trade logic. Build on: prior audit called the decision path "partial". No evidence here of a wrong result, only that nothing would catch one.

### MEDIUM

M1. Evolved code is auto-staged into the live feature panel. VERIFIED path: evo/run.py:161 calls ST.stage_arbiter_upgrade when the gates pass; stage.py:8 caps staged voters at CAP = 3; stage.py writes staged.json; the hourly run restores the evo branch (research.yml:74-75); witnesses.py:48-51 and features.py:198-202 add the staged columns to every run. The gates are statistical (evo/run.py:154-158: validation t >= 1.5, exam gain, causality probe, leak check). No human sign-off step exists in code. The LLM hook in generator.py writes filters that pass through the DSL. SUSPECTED: whether a staged voter changes live trades depends on the promotion test, which belongs to the decision-path auditor.

M2. Relay accepts the shared secret in the URL. VERIFIED: relay-render/server.js:12 `u.searchParams.get("key") === KEY`. A key in a query string lands in access logs and browser history. Also: `okKey` returns true for every request when RELAY_KEY is unset (server.js:12, `!KEY ||`). SUSPECTED exposure: if the Render service has no RELAY_KEY, the guard set, recorder and demo forwarder at server.js:179-215 are open. The repo cannot show whether Render has the key set.

### LOW

L1. aws-setup.sh writes RELAY_KEY into a systemd unit (line 29) and installs a daily cron that pulls server.js, live.js and package.json from main and restarts the relay on any change (lines 40-50). VERIFIED. Any push to main reaches the relay host without review. Single host, so LOW.

L2. Stale branches referee-stage1 (328 behind) and stage2-data (316 behind), both last touched 2026-11-07, no reference in code or workflows. VERIFIED.

L3. Dead code: rm/agent_rule.py (no importer, no workflow). It evaluates AI-written rule text with eval(code, {"__builtins__": {}}, e) at line 41, guarded by an AST whitelist (lines 12-38). If wired in later, that eval needs review. rm/lab.py (48 lines) is also dead. VERIFIED.

L4. Unused constant: rm/demo.py:7 defines REAL = "https://fapi.binance.com" next to the demo BASE. REAL is never used (grep). VERIFIED. A future edit could point at mainnet by mistake.

L5. Lab module places orders on the Binance demo: rm/labtest_demo.py:9 and :17 (POST /fapi/v1/order). labtest.yml:5-6 and :45 runs `python -m ${{ inputs.module }}` for any module name chosen at dispatch. Owner-only dispatch, demo money only. VERIFIED.

L6. Duplicated relay file: relay/api/live.js and relay-render/live.js are identical today, with no sync check. VERIFIED.

L7. Dependency hygiene: lxml unpinned and unused; scipy undeclared (see requirements.txt); vault.yml unpinned. VERIFIED.

L8. Repo growth and writes to main: 14 study workflows and others commit results straight to main (e.g. sweep.yml:40-48, `git pull --rebase origin main && git push origin HEAD:main`). rm/studies JSON (1.36 MB) and .heartbeat sit on the code branch. VERIFIED.

L9. restore_1328.json is a finished one-time credit still read on every hourly run (referee.py:211-222). All 15 entries are already recorded as applied, so it is a no-op now. The risk: if memory.json is ever reset to an older copy, the 15 restores would be applied again to the paper accounts. SUSPECTED (reset scenario not tested).

## Prior audit items still present

- docs_audit/INVENTORY.md section 7: unreferenced lab modules and test_gate are still unreferenced (still true; table above).
- Not re-verified: FULL_AUDIT item 22 (deribit/liq recorded but not read). deribit.py is still imported by collect.py (LIVE), so the collection still runs.

## Owner questions

1. Should an evolved voter be staged (evo/run.py:161) without a human sign-off?
2. Is RELAY_KEY set on the Render service? If not, server.js:12 opens the guard and recorder endpoints.
3. May referee-stage1 and stage2-data be deleted (both are stale and unreferenced)?
4. May rm/restore_1328.json be deleted now that all 15 restores are recorded?
5. Do you want a test runner in CI, starting with the exit and stop logic in guard.py and fast.py?
6. Should labtest.yml keep accepting any module name at dispatch?
