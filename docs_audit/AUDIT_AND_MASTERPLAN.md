# Volvox audit and master plan

Audit as of 2026-11-28, state build 21:28 UTC (figures unchanged after a 21:29 state push). Repo main at 7f2a8fb. Read-only: no tracked file changed, nothing pushed, no workflow dispatched.

## A. Verdict

The plumbing works: hourly runs land, the server guard and the Binance demo mirror run, and the contestant promotion test (family-wise z, `rm/integrity.py:16-30`) is the most defensible bar in the code. The Arbiter's headline (+11.4%, equity $557.01) rests on 9 closed trades (7 won, +$54.18, one-sided sign test p of about 0.09), with no confidence interval on the page. Shorts show a positive but unproven ledger record (1,678 calls, but from 11 days; 71% hit vs 67% break-even; mean +0.30% per call; day-clustered t 0.74), and longs show a negative ledger (53.8% hit, mean -0.76% per call), while the shadow long record is 1 hit in 9. The rule pool is at its cap of 30 champions, only 7 have any live trade, certification has passed 0 of 30, and the system's own haircut admits 13; the Blitz design, run as a backtest on the Arbiter's decisions, was negative in 6 of 6 folds (average -37.6% per month, worst drawdown 100%). There is no verified edge today on either side; the system is a well-instrumented hypothesis generator, and its dashboard presents more certainty than its samples support.

## B. Component map

| Component | File | Reads → writes | Consumers | Status |
|---|---|---|---|---|
| Hourly research day | `rm/run.py`, `research.yml` | data, state → state (force-push), docs | dashboard, health | simplify: split collect / decide / publish |
| Fast lane | `rm/fast.py`, `fast.yml` | state, server → state, docs | dashboard | merge into one accounting step |
| Server guard | `rm/guard.py`, own AWS server | server events → `R.acct` | Arbiter | keep; one writer only |
| Arbiter | `rm/referee.py` | brain, bars → `R.acct` | dashboard, demo, Blitz stream | keep as the only real account |
| Judge | `rm/judge.py` | panel → stats | run.py, certify | keep; one bar |
| Contestants (66) | `rm/challengers.py` | `R.chal`, ledger → `R.chal` | dashboard | simplify to 6 |
| Rule funnel | `run.py` promote | tests → champions | Arbiter votes (display) | simplify |
| Luck bars (certify, haircut, z-test, evo t_min, sweep) | `judge.py`, `integrity.py`, `evo/guard.py`, `sweep.py` | memory, studies | dashboard (partly) | merge into one module |
| Witnesses and auto-discovery | `witnesses.py`, `livew.py` | collect/*.parquet → models | challengers | manual wiring list |
| Evolution | `rm/evo/*` | evo branch → staged voters | witnesses | retire from trading path |
| Blitz Lab (11 arms) | `rm/blitz.py` | Arbiter stream → `blitz.arms` | dashboard | merge into one variants runner |
| Blitz v2 contestants | `challengers.py` ('blitz', 'blitz-rotate') | → `R.chal` | dashboard | retire |
| Wide universe | `rm/wide.py` | → `R.wide` | dashboard | merge as a parameter |
| Binance demo | `rm/demo.py` | exchange → `R.demo` | dashboard | keep (only real-execution check) |
| Regime (Arbiter's own) | `referee.regimes` | BTC → side permission | Arbiter | keep, rename |
| Regime composite | `regime_vote.py`, `regime_backtest.py` | factors → `regimeVotes` | dashboard | retire (display only; backtest null) |
| Retired account scorer | `rm/account.py` | | `run.py` (`_score`) | merge |
| Labtests and studies | `rm/labtest_*.py`, study scripts | main → `rm/studies/` | none automatic | archive; keep one backtest harness |
| Agent team, planner, AI analyst | `agent_team.py`, `planner.py`, `ideas.py` | LLM → main, memory | dashboard | keep idea intake; drop numeric prose |
| Health and overseer | `health.py`, `overseer.py` | all → `health.json` | dashboard | split plumbing from performance |
| Dashboard | `rm/report.py` (977 lines) | summary → docs | owner | rewrite |
| Collectors | `collect*.py`, `fetch*.py`, `xoi.py`, `liq.py`, `book.py` | APIs → state/collect | livew | keep; status per source |
| Vault | `vault.py`, `vault.yml` | state → vault branch | backup | keep |

Same thing, measured twice: account equity (`referee._mark`, `blitz._mtm`, browser `pnlOf`, the demo exchange, `judge.lev_returns`); "champion" (research rule, Arbiter config, contestant); long/short calls (ledger, shadow, calibration); the luck bar (section C item 9); regime (`referee.regimes` vs `regime_vote`); "Blitz" (three objects).

## C. Syncing problems

1. **Arbiter equity has two values.** The card and headline use `equity` 557.01 (`referee.py:737`, cash plus unrealised). The mini-curve ends at realised cash 554.18, because `_close` appends only cash (`referee.py:672-680`).
2. **Live equity is recomputed in the browser.** `report.py:401-412` re-marks every position every 5 s from Binance futures prices (fapi first, `:421`), caps a loss at the margin (`:249`), and overwrites the card. The server marks with Binance spot (`account.py:78`) and has no cap (`referee.py:732`).
3. **Sizing basis differs.** Entries are sized on `cash` (`referee.py:524`, `:551`); the risk guard uses `equity` (`:503`).
4. **Stated sizing is wrong.** `report.py:236` and `:812` say "$50 margin at 10x" (`config.py:34-35`). The Arbiter's actual margins are $33 to $84 at 9x to 14x. `renderAcct` (`report.py:378-384`) is never called and repeats older sizing text.
5. **Entry time differs by design, but the page says "identical".** The judge fills at the bar open. The Arbiter fills at live spot about 80 minutes later (`referee.py:524-530`). Blitz fills at the previous bar close (`blitz.py:63`). `report.py:103` still says "identical entries".
6. **"Blitz" is three objects.** `referee.chal['blitz']` and `['blitz-rotate']` hold the same open trade and both show 503.38; `referee.focus.blitz` repeats that; `blitz.arms` holds 11 arms with 20 closed trades in total. The Accounts card and the Regime and Blitz tab show different ones.
7. **Long and short evidence is not reconciled.** The Overview tile shows shadow shorts (76.7% of 80 calls, `report.py:184-185`) and never shows shadow longs (1 of 9). The calibration section shows 53.8% of 1,678 long candidates.
8. **"Proven" is sticky.** `run.py:144` sets the flag once and never clears it. The 28 Nov days rule (commit d720e66) is not re-applied, so four rules (495, 524, 525, 534) are labelled proven at 4 to 6 days.
9. **Six luck bars for one sample.** Validation 2.51 (`run.py:116`), certification about 5.27 (`sqrt(2 ln N)` at N = 1.06M, `judge.py` certify), haircut p (`integrity.py:90`), contestant z (`integrity.py:16-30`), evolution `t_min` (`evo/guard.py:12`), and sweep graduation at drawdown 50% (`sweep.py:100`) versus the kill switch at 30% (`config.py:47`).
10. **Graduation exists in code but not in the owner's view.** `rm/studies/sweep.json` says "GRADUATES"; the dashboard does not show it; `goals.json` says the real-money criteria are for the owner to set.
11. **The funnel is a window, unlabelled.** `report.py:11-13` sums only the last 61 runs (91,500 tests), not the 1.06M total.
12. **Narrative contradicts the data.** The AI-written lessons (`ideas.py:316`) say "only 2-3 rules survived"; the same dashboard lists 30 champions.
13. **The demo is not a clean 1:1 copy.** `demo.py:89` claims one. On four matched shorts (same coin, entry within 0.4%), paper booked +$7.34 and the demo +$5.30; demo entries were 0.14% to 0.35% worse. The health check "in sync" tolerates -0.37% on equity.
14. **Auto-wiring contradicts the docstring.** `collect.py:1-6` says nothing collected changes a decision yet. `livew.py:214-231` wires six collected tables into the judge panel automatically.
15. **The holdout is not used once.** Documented as a one-shot exam (`config.py:14`), but `promote()` recomputes it every run (`run.py:163`), and runs twice per run (`:176`, `:252`).

## D. Top 10 risks, ranked

1. **Noise read as edge.** "+11.4% after 9 closed trades" is the headline (`report.py:192`). The sign test is p of about 0.09 and no interval is shown.
2. **Multiple testing.** 1.06M ideas were tried against a validation bar of 2.51. Of the 10,973 candidates that passed discovery in the last 61 runs, 117 validated (1.1%), close to the rate chance alone gives (my estimate: 0.6 to 1%).
3. **The "unseen" pool is not unseen.** The haircut's unseen statistic includes the holdout, which promotion already used (`integrity.py:90-100`). It admits 13 of 30.
4. **Permissive graduation.** The sweep candidate has 32 test trades, +1.33% per month, drawdown 35.6%, and decays from 16.4% per month in training. The Blitz design was negative in 6 of 6 folds on 1,168 trades. The two were never reconciled.
5. **Small-sample t.** The judge's t is day-clustered (`judge.py:314`), but it is judged against normal cut-offs. With 4 to 6 days the two-sided 5% Student-t cut-off is about 2.8, not 2.0, so "proven" is not significant.
6. **Paper optimism, with a direction.** Paper and judge ignore perpetual funding. Longs pay funding in positive-funding markets, so long results are overstated. Paper fills are optimistic against the demo's measured 0.14% to 0.35% entry cost.
7. **One server carries stops and live data.** Minute stops live on one self-hosted box (`guard.py`). If it fails, stops run hourly only; the health check tests only "connected".
8. **State integrity.** The state branch is one force-pushed commit (`git rev-list` gives 1), so account history cannot be audited from git. The fast lane checks the remote SHA and then pushes (`fast.yml:51-57`), racing the hourly force-push (`research.yml:118`).
9. **Silent data entry.** Any new parquet in `collect/` becomes a judge witness (`livew.py:214-231`). Name-slug collisions could overwrite silently (`livew.py:212`; not reproduced).
10. **The owner cannot tell which number is current.** Eight tabs, a 977-line page with logic embedded in Python, numbers recomputed in the browser, and AI prose containing figures.

## E. Master plan

Principle: one account engine, one clock, one evidence standard, one scoreboard.

1. **One ledger per account.** Each account is an append-only fill ledger written only by the hourly run and the guard through one function. Equity, realised and unrealised P&L and drawdown come only from that function. Delete the copies in `blitz._mtm`, the browser `pnlOf` (`report.py:249`) and the fast-lane patching. The browser shows server numbers; any live estimate is labelled.
2. **One fill rule and one cost model.** Decide on the closed bar; fill at the first observed price after it, recording the latency; mark perpetuals at futures prices; charge fees, funding every 8 hours, and a slippage parameter measured from the demo. The judge uses the same rule.
3. **One evidence standard.** Every test is pre-registered (hypothesis, universe, exits, dates). Discovery, then a fixed validation year, then a holdout touched once and recorded in a write-once file, then live forward. A pass needs a day-clustered mean above zero with a Student-t p-value (degrees of freedom = days minus 1), corrected for total trials by a single function shared by funnel, contestants, sweep and certification.
4. **One scoreboard.** One table, one row per account: trades, distinct days, realised, unrealised, return with interval, maximum drawdown, p-value against zero, break-even hit rate, and demo gap. Rows below the graduation sample say "too early". Remove the duplicate tiles.
5. **A graduation rule for the universal setup, written before December.** One frozen configuration (hash committed). Longs and shorts reported and judged separately. Pass requires at least 100 closed trades, at least 60 distinct market days, a day-clustered t of at least 2 with Student-t, maximum drawdown at most 30% (the kill-switch level), a demo gap of at most 0.5% per trade, and no parameter change during the period.
6. **One clock.** UTC everywhere. The hourly bar is the decision clock. The fast lane only processes exits. Check cron times against real run times.
7. **One writer.** The hourly run is the only writer of state. The fast lane writes an events file that the hourly run merges. State is appended, not force-pushed.

Keep: Arbiter, judge, guard, demo mirror, collectors with per-source status, vault, health (plumbing only), and the contestant sequential test as the one contestant mechanism.

Merge: Blitz arms, wide universe, Blitz v2 and the flash and fade experiments into one variants runner of at most 6 pre-registered variants on the same engine; the contestant set from 66 to 6; certify, haircut, the funnel and the sweep into one evidence module; overseer into health.

Retire or delete: the regime composite (null result, display only); evolution from the trading path (offline study only); `account.py`; the labtest scripts (archive); AI lessons and analyst prose containing numbers (keep idea intake, and let any summary read computed tables only); auto-discovery (replace with a manual wiring list); `renderAcct`; sticky "proven" flags; the hard-coded "$50 at 10x" copy.

## F. Roadmap

- **Phase 0, 2 to 3 days (honesty only).** Put sample size and p-value beside the Arbiter headline; fix the "$50 at 10x" and "identical entries" copy; clear and recompute the proven flags under the current rule; mark the sweep "not valid, one fold"; freeze the contestant set. Exit: every number on the page shows its sample size.
- **Phase 1, 1 to 2 weeks (one engine).** Build the ledger and the single account function; reproduce every dashboard equity from the ledger to within $0.01; add funding and measured slippage; adopt one fill rule; make the hourly run the single state writer. Exit: the reproduction passes on three consecutive hourly runs, and the demo gap is measured over at least 30 matched trades.
- **Phase 2, 2 to 4 weeks (one standard).** Re-run every study (Blitz backtest, sweep, regime backtest, level and session studies) under the same evidence module, reporting every fold. Reduce contestants to at most 6. Commit the graduation rule file and get the owner's sign-off. Exit: the rule file is committed and the universal configuration hash is frozen.
- **Phase 3, from 1 December (live evidence only).** Run the frozen configuration forward with no tuning. Realism: at the Arbiter's current rate of about 0.4 closed trades per day, 100 trades takes roughly 8 months. December can only show whether the configuration is on track for the drawdown and day criteria, not whether an edge exists. Exit: 60 distinct days reached and a day-clustered t computed for longs and shorts separately.
- **Phase 4, after Phase 3 passes.** Broaden the universe or variants, and only then consider real money.

Waiting for live evidence: whether longs have any edge (the three proven long rules trade one rally window of about 4 to 6 days); whether shorts beat break-even out of sample (current sample: 11 days); whether the Blitz leverage design works (negative in 6 of 6 folds); and whether the Arbiter's +10.8% persists.

## G. What I could not verify

- The raw market cache is GitHub-only, so the judge was not re-run. All figures come from the committed JSON at build 21:28 UTC.
- The server guard's own code is not in this repo; its event semantics are inferred from `guard.py`.
- Whether the long rules' hits come from one rally was not checked against prices.
- Funding magnitude for these trades is not in the state, so its effect on the long and short asymmetry is estimated, not measured.
- The fast-lane and hourly-run race, and the auto-discovery slug collision, are inferred from code, not reproduced.
- The labtest scripts and non-core studies were not audited line by line.
- My statistics (sign test, day-clustered t, chance-rate estimate) are approximations.

Next checks: recompute the ledger statistics with a clustering script; reproduce the sweep folds (not saved in the output); run the fast-lane race against a fake remote; pull Binance funding history for the closed trades.
