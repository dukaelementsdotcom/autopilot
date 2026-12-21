# Planned builds: master checklist (owner, Dec 17: "make no mistake that we don't miss any of the planned builds, nothing skipped")

MODEL RULE (owner Dec 17): reviews of live-trading changes use the most intelligent model (Agent model 'fable'), even where a prompt says Opus; the Dec 21 tick job runs on Fable itself.

RULE FOR EVERY SESSION: before you stop, tick your items below: `[x] done <date> (result, file/commit)`, or
`[ ] NOT DONE <date>: <why, what is left>`. Never delete an item. A study that FAILS its test still counts as done (record the verdict).
Anything left NOT DONE is picked up by the catch-up session (Thu Dec 24) and, if still open, rescheduled with the owner told.

## Fri Dec 18 10:12 Nairobi: week watch 2 (data collection only)
- [ ] All collectors and racing families healthy; fix collection failures only
- [ ] Trade snapshot recorder (rm/tradesnap.py, Dec 17): entry/path/exit records being written; backfill progressing

## Sat Dec 19 23:21 Nairobi: real-account money tracking
- [x] done Dec 19 (rm/realcopy.py track_transfers; card shows started / added / withdrawn / trading result) Deposits/withdrawals from Binance TRANSFER income not counted as wins/losses; card "started / added / trading result"
- [x] done Dec 19 (kill_floor; Opus review in ESCALATIONS, critical fixed; Fable refused: no credits) Dynamic kill-switch floor = half of money put in (start + net deposits); Resume flow unchanged; Opus review

## Sun Dec 20 10:12 Nairobi: Blitz real-fill target + witness back-fill
- [x] done Dec 20 (docs_audit/studies/blitz_fill_target_2026-12-20.md: NOT a win, +0.2% on margin per trade on 52 real fills, CI touches 0; nothing built, re-check at ~100 real fills) Blitz target from the actual fill
- [ ] BUILT + Opus-reviewed + pushed Dec 20 (rm/witback.py, hook in referee.step after signals.backfill); NOT VERIFIED on live data: check the next hourly runs' log lines 'witness back-fill', R.layers.witBack, archive ledger_wit/ledger_hist; then tick. Witness history back-fill into archive ledger_wit

## Sun Dec 20 11:42 Nairobi: events + bounce-day test
- [x] Events: stand clear before high-impact events / aftermath read (archive test, ~2 years) - DONE Dec 20: stand-clear 2 h = candidate (newer half proven, older not; costs good calls), aftermath FAIL; not built (studies/events_bounce_2026-12-20.md)
- [x] Bounce-day: shorts after a >= 4% down day with >= 6% range; 'trend leads while volatility does not' - DONE Dec 20: pattern real in ledger graded shorts (both halves) but ~0 trades above the bar to save; bounce longs no edge (results for 2b in the study); not built

## Mon Dec 21 10:12 Nairobi: TICK DATA FIRST, then decisions UI
- STORAGE RULE for 1a-1c (owner Dec 18): never store raw ticks in the repo, state branch or caches. Download one day at a time on the runner, aggregate to compact 1-minute / 1-hour features (trade-level CVD, burst/tick velocity, absorption, large-print counts, spread and book imbalance where the archive has bookTicker, intra-hour volume profile/POC), keep only those features (MBs, not GBs), delete the raw files. A live service (1c) summarises in memory the same way.
- [ ] 1a TICK: order flow & aggression family from Binance aggTrades archive -> add-on test, door into the Arbiter (TOP PRIORITY)
- [ ] 1b TICK: true execution price (decision price vs real fill, before/after the :11 change, spread + first-minutes drift); entry-tweak proposal if it recovers the gap
- [ ] 1c TICK: live summarising service plan + Needs-you card ONLY if 1a passes
- [ ] 2a RIGHT-NOW market reading (owner Dec 18): last 15-60 min market-wide (BTC, breadth, liquidation and taker bursts, event within 1 h) as a data family on BOTH sides (lower short odds in up-bursts, can raise long odds)
- [ ] 3b APPROVALS GO LIVE AT ONCE (owner Dec 20: "approved changes should go live immediately"): replaces the Dec 13 weekly Monday release (rm/releases.py). DECIDED (owner Dec 20 'make the reasonable decision'): an Approve applies at the next hourly run, no waiting. Each change gets its own before/after record from its go-live hour (calls/trades per day, hit vs predicted, result per trade, trade-count re-check after 7 days -> Needs-you notice if trades fell without more profit). If two changes go live within 7 days of each other, the record says so and judges them together. A Decline/Reverse also applies at the next hourly run. Same code area as JOB 3 (Reverse button); review by Opus (it switches live flags).
- [ ] 2b LONG-SIDE review (owner Dec 18: 2 longs in 126 trades): why long odds never clear the bar (calibration by odds bucket, break-even/margin, regime/recal), plus common long evidence as families (oversold bounce, crowd short + negative funding, level reclaim/breakout, BTC relative strength, short-liquidation bursts, stablecoin inflows)
- [ ] 2 Decisions UI: approved standing decisions leave the Needs-you count; "Your decisions in force" with a working Reverse button; Opus review
- [ ] 4 Read the trade snapshots (rm.tradesnap.load()) for the losing streak since Dec 16: which indicators differed for losers (analysis; any build follows the normal test path)
- [ ] 6 MINOR: verify the Dec 20 witness back-fill on live data (log 'witness back-fill', R.layers.witBack, archive ledger_wit/ledger_hist sizes, no health problem) and tick the Sun Dec 20 item
- [ ] 6 MINOR: tick the Fri Dec 18 week-watch items from the handover's WEEK WATCH Fri Dec 18 note (done read-only that day)
- [ ] 6 MINOR (owner Dec 21, moved here): Remove the one-trade-a-day Arbiter trading (champion daily1 paper trading), keeping all its data; verify whether already done (owner decision Dec 11)
- [ ] 6 MINOR (owner Dec 21, moved here): Wait-and-see contestant (Dec 14): first verdict once it has 20+ trades; compare 5/10/15/30-min windows
- [ ] 6 MINOR (owner Dec 21, moved here): Flash checker re-run with the new days (Dec 14 study, NOT PROVEN)
- [ ] 6 MINOR (owner Dec 21, moved here): Liquidation tests liq-fade / liq-follow (unblocked Dec 16): confirm they started and record results
- [ ] 6 MINOR (owner Dec 21, moved here): Order-book thinning shock witness (needed a week of data, Dec 16): confirm it switched on
- [ ] 6 MINOR (owner Dec 21, moved here): Find why evolved voter evo69be3c12 lost an input column on Dec 19 11:11 (likely the chips series in compass_mkt.parquet or vix in macro.parquet missing/short); the door no longer errors (Dec 19 fix) but the input itself should be restored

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
