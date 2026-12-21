# Planned builds: master checklist (owner, Dec 17: "make no mistake that we don't miss any of the planned builds, nothing skipped")

MODEL RULE (owner Dec 17): reviews of live-trading changes use the most intelligent model (Agent model 'fable'), even where a prompt says Opus; the Dec 21 tick job runs on Fable itself.

RULE FOR EVERY SESSION: before you stop, tick your items below: `[x] done <date> (result, file/commit)`, or
`[ ] NOT DONE <date>: <why, what is left>`. Never delete an item. A study that FAILS its test still counts as done (record the verdict).
Anything left NOT DONE is picked up by the catch-up session (Thu Dec 24) and, if still open, rescheduled with the owner told.

## Fri Dec 18 10:12 Nairobi: week watch 2 (data collection only)
- [x] done Dec 18 (read-only week watch, see HANDOVER 'WEEK WATCH Fri Dec 18': collection healthy, nothing failed) All collectors and racing families healthy; fix collection failures only
- [x] done Dec 18/21 (archive tradesnap 122, path 70, exit 70 rows; used in JOB 5 Dec 21) Trade snapshot recorder (rm/tradesnap.py, Dec 17): entry/path/exit records being written; backfill progressing

## Sat Dec 19 23:21 Nairobi: real-account money tracking
- [x] done Dec 19 (rm/realcopy.py track_transfers; card shows started / added / withdrawn / trading result) Deposits/withdrawals from Binance TRANSFER income not counted as wins/losses; card "started / added / trading result"
- [x] done Dec 19 (kill_floor; Opus review in ESCALATIONS, critical fixed; Fable refused: no credits) Dynamic kill-switch floor = half of money put in (start + net deposits); Resume flow unchanged; Opus review

## Sun Dec 20 10:12 Nairobi: Blitz real-fill target + witness back-fill
- [x] done Dec 20 (docs_audit/studies/blitz_fill_target_2026-12-20.md: NOT a win, +0.2% on margin per trade on 52 real fills, CI touches 0; nothing built, re-check at ~100 real fills) Blitz target from the actual fill
- [x] VERIFIED Dec 21 (R.layers.witBack: hist 25,440 rows done Dec 20 08:12, wit rows for 12 families, live whales/poly/defidaily, fail {}; no health problem; archive ledger_wit + ledger_hist present) BUILT + Opus-reviewed + pushed Dec 20 (rm/witback.py, hook in referee.step after signals.backfill); NOT VERIFIED on live data: check the next hourly runs' log lines 'witness back-fill', R.layers.witBack, archive ledger_wit/ledger_hist; then tick. Witness history back-fill into archive ledger_wit

## Sun Dec 20 11:42 Nairobi: events + bounce-day test
- [x] Events: stand clear before high-impact events / aftermath read (archive test, ~2 years) - DONE Dec 20: stand-clear 2 h = candidate (newer half proven, older not; costs good calls), aftermath FAIL; not built (studies/events_bounce_2026-12-20.md)
- [x] Bounce-day: shorts after a >= 4% down day with >= 6% range; 'trend leads while volatility does not' - DONE Dec 20: pattern real in ledger graded shorts (both halves) but ~0 trades above the bar to save; bounce longs no edge (results for 2b in the study); not built

## Mon Dec 21 10:12 Nairobi: TICK DATA FIRST, then decisions UI
- STORAGE RULE for 1a-1c (owner Dec 18): never store raw ticks in the repo, state branch or caches. Download one day at a time on the runner, aggregate to compact 1-minute / 1-hour features (trade-level CVD, burst/tick velocity, absorption, large-print counts, spread and book imbalance where the archive has bookTicker, intra-hour volume profile/POC), keep only those features (MBs, not GBs), delete the raw files. A live service (1c) summarises in memory the same way.
- [x] done Dec 21: FAIL, tick work STOPPED as pre-registered (aggTrades Nov 19-Dec 19, ZEC LTC NEAR ATOM, 958 graded calls + 48 Blitz trades; best pre-call feature newer AUC 0.504). studies/tick_trial_2026-12-21.* + mon_tests_2026-12-21.md. 1a TICK: order flow & aggression family from Binance aggTrades archive -> add-on test, door into the Arbiter (TOP PRIORITY)
- [x] done Dec 21: no fix worth it (52 real fills: fill vs decision price ~0.00%; vs hour close +0.02% adverse after Dec 14, ~2% of the 1.125% target; entering at the hour's open instead is NOT better: 48% vs 52% hits). mon_tests_2026-12-21.md. 1b TICK: true execution price (decision price vs real fill, before/after the :11 change, spread + first-minutes drift); entry-tweak proposal if it recovers the gap
- [x] done Dec 21: not applicable (1a failed; no live tick service). 1c TICK: live summarising service plan + Needs-you card ONLY if 1a passes
- [x] done Dec 21: FAIL as a six-reading family (newer log-loss worse; a 1-hour timing leak was found and fixed before the verdict). One reading, LIQUIDATION LEAN, consistent in both halves (+14/+10 pts top vs bottom third) but picked after looking -> NEW item below. right_now_2026-12-21.*. 2a RIGHT-NOW market reading (owner Dec 18): last 15-60 min market-wide (BTC, breadth, liquidation and taker bursts, event within 1 h) as a data family on BOTH sides (lower short odds in up-bursts, can raise long odds)
- [x] done Dec 21 (commit ecdd904, merged + pushed; Sonnet build, Opus review x2 in ESCALATIONS; 526 tests): approvals apply at the next hourly run, own before/after record + 7-day trade-count notice, changes within 7 days judged together, Decline/Reverse applies next run (promotions restored from champ history). 3b APPROVALS GO LIVE AT ONCE (owner Dec 20: "approved changes should go live immediately"): replaces the Dec 13 weekly Monday release (rm/releases.py). DECIDED (owner Dec 20 'make the reasonable decision'): an Approve applies at the next hourly run, no waiting. Each change gets its own before/after record from its go-live hour (calls/trades per day, hit vs predicted, result per trade, trade-count re-check after 7 days -> Needs-you notice if trades fell without more profit). If two changes go live within 7 days of each other, the record says so and judges them together. A Decline/Reverse also applies at the next hourly run. Same code area as JOB 3 (Reverse button); review by Opus (it switches live flags).
- [x] done Dec 21 (right_now_2026-12-21.out.txt): longs hit 54.7% at odds 0.589 (calibrated), odds almost never >0.70, bar ~0.81 -> cleared 4/6,254; the bar is not the blocker, there is no long evidence above ~60%; bounce longs with Blitz exits FAIL (bounce_long_blitz_2026-12-21.*). Long families (reclaim+crowd short, short-liq bursts, BTC rel. strength) NOT built: see the owner's long-model item below. 2b LONG-SIDE review (owner Dec 18: 2 longs in 126 trades): why long odds never clear the bar (calibration by odds bucket, break-even/margin, regime/recal), plus common long evidence as families (oversold bounce, crowd short + negative funding, level reclaim/breakout, BTC relative strength, short-liquidation bursts, stablecoin inflows)
- [x] done Dec 21 (same commit as 3b): queued + standing approvals out of the Needs-you count, 'Your decisions in force' with Reverse (Decline path), real:resume stays while paused, truth.py agrees. 2 Decisions UI: approved standing decisions leave the Needs-you count; "Your decisions in force" with a working Reverse button; Opus review
- [x] done Dec 21: losers Dec 16-18 = shorts after the coin had already fallen with OI falling; as a skip rule on the 93 earlier trades it FAILS (those won 30/41). mon_tests_2026-12-21.md. 4 Read the trade snapshots (rm.tradesnap.load()) for the losing streak since Dec 16: which indicators differed for losers (analysis; any build follows the normal test path)
- [x] done Dec 21 (see Sun Dec 20 item). 6 MINOR: verify the Dec 20 witness back-fill on live data (log 'witness back-fill', R.layers.witBack, archive ledger_wit/ledger_hist sizes, no health problem) and tick the Sun Dec 20 item
- [x] done Dec 21. 6 MINOR: tick the Fri Dec 18 week-watch items from the handover's WEEK WATCH Fri Dec 18 note (done read-only that day)
- [x] done Dec 21 (2nd pass): already removed. The one-a-day account was retired Dec 14 20:12 (R.acctRetired; data kept in archive/retired_account.jsonl.gz + referee_trades/curve/decisions). The Arbiter runs as the Active Arbiter (cfg active=true, no daily cap). 'pace: daily1' is only a leftover label in the settings and changes nothing; it is left alone on purpose (renaming it would alter the settings that promotions compare). 6 MINOR (owner Dec 21, moved here): Remove the one-trade-a-day Arbiter trading (champion daily1 paper trading), keeping all its data; verify whether already done (owner decision Dec 11)
- [x] done Dec 21 (first verdict, 22 trades): NOT better than Blitz control (wait_see -$9.5/trade, 12/22 won vs control -$5.1/trade, 25/41); keep racing, compare 5/10/15/30-min windows at 40 trades. 6 MINOR (owner Dec 21, moved here): Wait-and-see contestant (Dec 14): first verdict once it has 20+ trades; compare 5/10/15/30-min windows
- [x] done Dec 21 (2nd pass): still NOT PROVEN with 42 days / 7 test blocks (gain -0.32%/day, 90% interval -1.67% to +0.84%, better in 3 of 7 blocks). One trade at a time it looked better (+2.47% vs -0.75% of price), but the written pass rule fails. studies/flash_checker_2026-12-21.md. Not built. 6 MINOR (owner Dec 21, moved here): Flash checker re-run with the new days (Dec 14 study, NOT PROVEN)
- [x] done Dec 21: both started and were tested by flowlab (testedAt Dec 16 10:12): passed False, no trades kept; ignition also failed (test -0.32%/trade). 6 MINOR (owner Dec 21, moved here): Liquidation tests liq-fade / liq-follow (unblocked Dec 16): confirm they started and record results
- [x] done Dec 21 (2nd pass): switched on. shocks.now.witnesses.thin scores every hour (score -1.58, level quiet at 08:00 UTC). 6 MINOR (owner Dec 21, moved here): Order-book thinning shock witness (needed a week of data, Dec 16): confirm it switched on
- [x] done Dec 21 (2nd pass): the input came back by itself. witness-evo69be3c12 gives odds on every ledger call Dec 18-21 (320/day), and its back-fill ran Dec 20 17:13. The Dec 19 gap was a temporary data hole, and the Dec 19 fix kept it from causing errors. 6 MINOR (owner Dec 21, moved here): Find why evolved voter evo69be3c12 lost an input column on Dec 19 11:11 (likely the chips series in compass_mkt.parquet or vix in macro.parquet missing/short); the door no longer errors (Dec 19 fix) but the input itself should be restored

- [x] FIRST CHECK done Dec 21: climate-side went live 06:13 UTC (R.decisions 'applied 2026-12-21 06:13', R.releases batch 06:00); health 'earned promotions happen' OK ('none due') from the 07:18 run
- [x] JOB 1a cut dead trades early: FAIL (best 'exit at entry after 90 min' +2.8%/day newer, low bound -4.9) studies/blitz_cut_gate_2026-12-21.*
- [x] JOB 1b trade only where Blitz wins (state gate): FAIL (cuts 55 winners for 27 losers; Blitz is net positive in every state on its own record)
- [x] JOB 1c bounce longs with Blitz exits: FAIL (break-even ~83%, newer pick -0.27%/trade) studies/bounce_long_blitz_2026-12-21.*
- [x] Extra: longer hold 12/24/48 h: not a winner (24 h better on newer, worse on older; overall +33.7 vs +36 %/day) studies/blitz_hold_2026-12-21.py
- [x] JOB 2b small tick trial: FAIL -> tick work stopped (no gradual plan written, as pre-registered)
- [ ] NEW (Dec 21, for a later session): LIQUIDATION LEAN single-reading add-on test, pre-registered, on graded calls AFTER Dec 19 only (reading = last-hour liquidations of the other side's positions, all coins, signed by side; ends at the open of the call hour). Path if it passes: family door in rm/layers.py -> add-on test -> Needs you -> Opus review
- [ ] NEW (Dec 21): re-test the 24 h hold on Blitz trades after Dec 18 (same script) once >= 40 new trades exist
- [ ] NEW minor (Opus review Dec 21, JOB 4): truth.unreversed notice never clears by itself; chained A-B-C changes judged pairwise; approved_waiting ignores the 14-day expiry for one run; first truth check after deploy may be red once
- [x] BUILT Dec 21 (owner asked; Opus-reviewed, ESCALATIONS): sig-rule232 + sig-rule439 race from the next hourly run, back-filled once on the scored ledger; a pass comes to Needs you as a layer card. CHECK next session: contestants appear on the Testing tab, 'signals: back-filled N ledger rows for rule232, rule439' in the hourly log, no door error in health. Was: NEW (owner pages audit Dec 21, docs_audit/PAGES_AUDIT_2026-12-21.md): RACE THE RESEARCH CHAMPION RULES AS DATA FAMILIES (sig-rule232, sig-rule439 like sig-orb: +1 when the rule fires for a coin), through the add-on test in rm/layers.py -> Needs you -> Opus review. They are the strongest long evidence (#232: 43/46 live paper wins, +2.65%/trade), but all of it comes from one week (Dec 11-16). Also check Dec 24: voters importance filled after the retrain.
- [ ] OWNER IDEA (Dec 18/21, do NOT build yet): a FAST shorts-off brake in the 5-minute fast lane / server guard on up-bursts; and a SEPARATE LONG MODEL trained on 2 years incl. the 2024-25 rising markets, with longs switched on more slowly than shorts switch off. Dec 21 long review supports it: today's brain has no long evidence above ~60%

## Tue Dec 22 10:12 Nairobi: JOB 1 = LONG-EDGE TOURNAMENT (owner Dec 21, first job), then gatekeeper step 2
- [ ] LONG-EDGE TOURNAMENT (owner Dec 21: "add all of them ... whichever passes becomes a contestant used as a long signal; more than one winner is good: different ones for different market conditions"). Archive test on 2 years of free Binance futures data (data.binance.vision; 24+ coins, 5m/1h, funding; the Dec 20/21 download scripts in docs_audit/studies/), settings picked on older months, judged ONCE on unseen months that include the 2024-25 rising markets. Every idea gets LONG-STYLE exits (its own small stop + a target that runs / trails; Blitz size stays 30%/20x, only long exits differ, shorts unchanged) next to Blitz's current exits. Ideas (all of them, even if tried before, because the earlier tries were never judged fairly in a rising market):
  1 buy the dip in an uptrend (pullback to a rising average while BTC is above its 50-day average; was the 'pullback' contestant)
  2 breakout with the trend (orb / donchian / 20-day high, only in rising markets, long-style exits; Dec 10 test used the short shape)
  3 strongest coins first (relative strength vs BTC, weekly; was 'leader'; labtest_xs*)
  4 short squeeze (negative funding / crowd short + price rising; short-liquidation bursts; liquidation lean from Dec 21; was 'squeeze' / 'flushlong')
  5 shorts failing in a row = turn signal (the Arbiter's confident shorts losing, e.g. Dec 19-21) -> switch longs on fast  [NEW]
  6 BTC leads, others follow (alts that have not moved yet after a BTC breakout)  [NEW]
  7 new stablecoin money arriving while price is low (research rules #232 / #439; also racing live as sig-rule232 / sig-rule439)
  8 US buyers paying more (Coinbase premium rising; research rule #551)
  9 confluence-long (owner's checklist) and spot-led buying ('spotled'), the other parked long contestants
  plus the bull lab test's asymmetric exit and bull gates (rm/labtest_bull.py, results never written down: re-run and record).
  PASS RULE (write into the script before looking): profit per trade after 0.25% costs > 0 on the unseen months with a day-block bootstrap 5% low bound > 0, positive in most unseen periods, enough trades (>= 30 separate days); the bar is corrected for the number of ideas tested (Holm), so testing many does not let a lucky one through. Report each winner BY MARKET STATE (rising calm / rising wild / falling / sideways) so different winners can cover different conditions, and check two winners are not the same signal twice (overlap of their entries).
  PATH for each winner: a data family / long contestant in the Arbiter lane (like sig-orb) + its own long exit as an Arbiter exit rule -> live race -> Needs you -> owner Approve -> Opus review -> live. The parked long contestants must NOT wait for the climate model (never proven): judge them on history instead.

## Tue Dec 22 10:12 Nairobi: gatekeeper step 2
- [ ] Move a judgement gate into the odds only if its record proves it is evidence; one gate at a time; Opus review

## Tue weekly from Dec 22 10:47 Nairobi: evidence check (counts first)
- [ ] Volatility-short dissent (>= 40 decision-set cases over >= 10 days)
- [ ] Squeeze fix 1 (5-min wave at entry) and fix 2 (exit when a wave starts), incl. the 'building' 2.5x/60% variant (>= 10 episodes, >= 4 per half)

## Wed Dec 23 10:12 Nairobi: accuracy ideas for the existing voters
- [ ] (3) coin vs market features
- [ ] (6) recency weighting + de-duplicating overlapping samples at retrain
- [ ] (7) several models per group / 12h-24h-48h horizons
- [ ] (2) better volatility and trend inputs
- [ ] Voters board: sub-voter importance check; 'invented' formulas re-home/remove cards (END STATE: no 'invented' group)

## Older planned items with no session yet (the catch-up session schedules or does them)
- [ ] Give climate / events / shock-voice their own family doors, then delete full-data (handover, Dec 13)
- [ ] One "Market climate" dashboard panel: Weather / Calendar / Alarms
- [ ] liqh (hourly liquidations witness, Coinalyze, ~90 days history) can never train under witnesses.fit's discovery-years rule: turn it into a live-style witness (rm/livew.py LIVE: warm-up then train on the recorded window, like poly/recorder) so it races (found Dec 17)
- [ ] Weekly retrain (Thu ~01:20 UTC) invalidates every witness model: they leave the race and their paper accounts restart while 3 per hour are refitted (~8 h of cp gaps). Make witness refits keep continuity (born dates fixed Dec 17; accounts and cp gaps still open)
- [ ] Owner-only: real-money pass rules (he sets them when ready); (Jan 2 reminder switched off Dec 20: plan superseded)

## Thu Dec 24 10:33 Nairobi: CATCH-UP
- [ ] (scheduled: trigger created Dec 17) Every item above ticked or explicitly NOT DONE with a reason; do the NOT DONE ones that fit, schedule the rest, tell the owner the full list
