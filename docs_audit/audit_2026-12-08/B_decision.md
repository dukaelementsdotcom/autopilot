# B. Decision path audit (entries, exits, sizing, grading, accounts)

Audit date 2026-12-08. Code HEAD 87d15a1, state clone `memory.json` at commit c271be1 (2026-12-08 11:36 UTC). Read-only. Builds on `docs_audit/FULL_AUDIT_2026-12-06.md` section 3.

## Scope covered / not covered
Covered by reading code: `referee.py` (all), `challengers.py` (registry, sync, fit_heads, fit_statebar, promote, review), `shorts.py` (all, incl. blitz/blitz-smart/rotate/sniper), `blitz.py`, `wide.py`, `demo.py`, `guard.py`, `fast.py`, `features.py`, `witnesses.py`, `tide.py`, `account.py`, `regime_vote.py`, `growth.py`, `planner.py`, parts of `livew.py`, `longs.py`, `specialists.py`, `compass.py` (the `_cl` lines), `collect.py` (macro), `.github/workflows/fast.yml` and `research.yml` (save steps).
Covered by data: every shadow account in `memory.json` reconciled against its own trade list; demo log and closed trades; model exam records.
NOT covered: `integrity.py` (kill switch, recal, audit), `bocpd.py`, `judge.py` internals beyond window definitions, `evo/`, the rest of `challengers.evaluate` (the sequential test), `longs.py` and `specialists.py` entry rules in detail (only their fee/exit math), no live exchange calls, no re-running of any model.
Status of 6 Dec items: Blitz now reads the champion config: FIXED (`shorts.py:_entry_cfg`, VERIFIED). Short margin at grid ceiling: STILL PRESENT (0.15, VERIFIED below). Demo -4130: the visible error is now `-2021 Order would immediately trigger` and it is sticky (see H3). Parking of duplicates: working, but see M8.

## Inventory (what each account really does)
All accounts are paper (start $500) except the demo mirror. FEE = 0.1% of notional round trip (`config.py:12`), charged in `_close` (`referee.py:737`). No funding anywhere. Stop fills are exactly at the stop price, targets exactly at the target price (no slippage, no gaps).

| Account | Entry | Exit | Sizing | Data in | Forward test? |
|---|---|---|---|---|---|
| Arbiter champion (`R.acct`) | Brain prob >= breakeven (relaxedBar since Nov 30: margin 0), >=2 families for, <=1 against, one trade/UTC day, grade B all day (`referee.py:518-533`, `challengers.py:94`). Fill = spot ticker "live price" at run time, else hour open (`referee.py:597-602`) | Stop 1.25x daily vol clipped 1.5-4%; half off at +2% then break-even + trailing by exit model; add-on at +1% if exit model >=0.6; max 72h; guard server books target/stop "to the minute" | Risk 4% (A) / 2% (B) of cash at the stop, margin cap 20% easing to 10%, lev = `lev_for` (stop-based, 2-20x). `eq = A["cash"]`, not equity | Hourly bars, positioning, flow, mood, witnesses | Yes, paper forward since Nov 7. 17 closed, all SHORT, 14 won |
| Active (`chal.active`) | Same brain, no daily cap, B all day, 30% margin budget, 10% per trade | Same | Same | Same | Yes. 33 closed, all SHORT, 29 grade B. +48.54 |
| Blitz (`chal.blitz`) | Best EV graded call of the champion config (`shorts.py:_blitz`), one at a time | Full exit at +1.125% price (+22.5% on margin), stop = Arbiter stop, hold cap 4-12h by session, no trailing | 30% margin at fixed 20x, `_nocap`, `_risk 10.0` (`shorts.py:~262`). Notional ~6x equity | Same stream | Yes (paper). $2,370, 56 closed, 42 won. See H2 |
| blitz-smart | Same entries | Same plus hourly "smart" exits (`shorts.smart_reason`) | Same | Same | Yes. $1,019, 29 closed |
| blitz-rotate | Parked (identical to blitz) | | | | Record only |
| Blitz Lab (`mem.blitz.arms`, `blitz.py`) | Top signal of `R.blitzStream`, entry = close of newest completed bar (not live price) | Grid: +1.125/+2/+5% targets; own stop; replays next bars | 20/50/90% of cash; lev = min(20, 0.35 // stop) | Same stream | Yes, but 9 grid arms are only 3 distinct trade sets per exit (m20/m50/m90 identical trades, only scaled) |
| wide (`R.wide`) | Champion config on 22 extra coins, own panel | Same | Same | `features.build_extra`; ranks vs core coins | Yes. $683.5, 12 closed, all SHORT. One APE trade (+88.82 on 72h time exit) is 48% of its profit |
| exhaust-short(+wide), sniper | Rule checklist 3-of-4 (`shorts._exhaust`); sniper = limit at key level, fill modelled at the level | Full +2% / +5%; sniper +2% | Same `_open` | Bars, flow, funding | Yes. Both below start (-31.70, -32.88, -10.28) |
| Policy clones (guard, lock, kelly, tiers, bestofday, weekpace, alloc, doubt, lowbar, shape, statebar, tide, tide-mix, noregime, trend2, timestop, shorts-*) | Champion entries with one setting changed (`registry()`) | Per setting | Per setting | Same | Yes, but 10 accounts do not reconcile (H4) |
| Long specialists, pairs, runner, news, range, flushlong | Own rules (`longs.py`, `specialists.py`) | Own | Own | Bars + w_ columns | Yes. pairs -127, runner -73; long rules stalled and auto-parked |
| Binance demo mirror (`demo.py`) | Market order when paper opens, same qty/lev, isolated | Exchange STOP_MARKET (algo order) and TAKE_PROFIT_MARKET; closed when paper closes | 1:1 coin amount | Demo exchange fills | Real execution rehearsal, but paper stays the record. Wallet 604.95 vs paper cash 612.88 (gap -7.93, -1.3%) |
| Best-rule account (`account.py`) | Champion research rule | Rule exit | 10% margin 10x | | RETIRED Nov 13 (`run.py:~278`); file is dead code |
| Research rules (`judge.py`) | Event rules on hourly features | Exit menu (`config.EXITS`) | None (stats only) | Panel | Discovery/validation/exam = backtest; live record per rule |

## Findings

### HIGH

**H1. Costs assumed (0.1% round trip, no funding) are well below what the system itself measured, and the measurement is never used.** VERIFIED.
- `config.py:12` FEE 0.001. Demo entry slippage vs paper (`R.demo.log`, `slipLog`): 12 fills, +0.06% to +0.35%, mean about +0.15% on the entry alone (BCH 0.196, CRV 0.351, ENA 0.336, FET 0.335, DOT 0.204). `R.costs` records `avgEntrySlip 0.294`, `default roundTrip 0.0035`, but `grep` finds no code that reads or writes `costs`, `roundTrip`, `avgEntrySlip` (the writer is not in HEAD). All grading, breakeven, sizing and exams still use 0.001.
- Funding is never charged. The paper holds up to 72h; demo `_income` includes `FUNDING_FEE` but paper does not.
- Impact on the live bar: since Nov 30 the champion trades at prob >= breakeven with no margin (`challengers.py:94`). Example open trade XRP SHORT: prob 0.688 vs breakeven 0.683. EV = (p - be) x (target + stop) = 0.005 x 0.06 = 0.03% of notional, which is smaller than the entry slippage alone. Grade B is 9 of 17 champion trades and 29 of 33 Active trades.
- Hint: charge a measured round trip (>= 0.35%) in `C.FEE` and add funding per 8h to `_close`.

**H2. Blitz and blitz-smart headline results depend on leverage that sits at the liquidation line, and on a leverage rule the Blitz Lab does not use.** VERIFIED (code and data).
- `shorts.py` `_blitz` forces `_lev 20` and `_nocap`; `referee._open` takes `lev = cfg["_lev"] or lev_for(stp)` (`referee.py:~613`), so the safe rule "liquidation >= 2.5x stop" (`lev_for`, `referee.py:~565`) is bypassed. The last four Blitz trades all have stopPct 0.04 at 20x. `_mark` puts liquidation at 1/20 - 0.5% = 4.5% from entry, so a 4% stop is 0.5% inside it; any real maintenance-margin tier or gap makes the stop unreachable. In paper the stop always fills at its price and liquidation is never simulated.
- Same entry stream, same +1.125% target, Blitz Lab arms with leverage `0.35 // stop` (8x for a 4% stop): m20_scalp $450, m50_scalp $329, m90_scalp $130, all below $500, with 22 TP / 6 SL / 5 time of 33. The Blitz contestant: $2,370 from 56 trades (36 target, 1 stop). The edge difference is mostly leverage and hold cap, not entry skill.
- Position size: margin 706-796 on a $2,370 account, notional about $15k (6x equity) on small alts; no liquidity or slippage model.
- Hint: show Blitz as "paper, 20x, stop at liquidation line" and run one Blitz arm with `lev_for`.

**H3. Demo mirror: sticky error, lost side effects, and a paper/demo mismatch on a closed trade.**
- Sticky error. VERIFIED. `fast.py:17` sets `R.demo.error`; nothing ever clears it (`grep` in demo.py, fast.py, run.py, report.py finds no `pop("error")`). `overseer.py:144` turns it into the WARN "Binance demo copy in sync" ("-2021 Order would immediately trigger", demo vs paper -1.31%). The mirror is currently working (XRP opened 12-08 01:53 with stop and target placed, `sync.ok = True`), so the WARN may be stale. The 6 Dec -4130 text is gone; -2021 is a different failure (a trigger already past the market) and `cond()` does not catch it (`demo.py:~85`), so the whole `mirror()` call aborts and the account refresh (`D["acct"]`, `D["sync"]`, curve) is skipped for that call.
- Side effects on the exchange are not transactional. SUSPECTED, plausible root cause of the old -4130. `fast.yml` runs `demo.mirror` before it checks whether the state branch moved; if the hourly run saved meanwhile it discards its own memory ("the next fast run books it again", `fast.yml:~52`) but the orders it placed (stop ids, TP ids, a new position) stay on the exchange. Next run does not know the stop ids and places a second close-all order, which is exactly what error -4130 means (`demo.py:~72-85` tries to clean up).
- Mismatch. VERIFIED. HBAR SHORT (entry 12-05 or 12-06): paper +12.18 ("break-even / trailing stop (to the minute)", fill "hour open"), demo -1.01 ("Binance filled its stop before the Arbiter closed it"). Paper booked a half at the target and trailing; the demo did not take the half. Of 12 demo closed trades, 2 have no paper counterpart.
- Also: `live_prices()` uses the Binance SPOT ticker as the perp fill price (`account.py:~95`), so basis is ignored; on any exception it returns `{}` and entries silently become "hour open" (a 1-2h-old price). HBAR (paper +12.18) and one Active trade were filled that way.

**H4. Ten shadow accounts do not reconcile with their own trade lists.** VERIFIED (computed: cash - (500 + sum of closed usd + realised part of open trades)).

| Account | cash | start + trades | difference | cause |
|---|---|---|---|---|
| alloc | 650.25 | 546.55 | +103.70 | `carried` growth 20.74% from a Nov 16 dashboard figure (`restore_1328.json`), scaled cash only |
| runner | 366.12 | 427.12 | -61.00 | carried -12.2% |
| shorts-12h | 460.31 | 501.02 | -40.71 | auto-restore from a park record (`restoredFrom`) |
| weekpace | 541.38 | 503.32 | +38.06 | auto-restore |
| range | 477.92 | 499.47 | -21.55 | carried |
| tiers | 463.23 | 476.38 | -13.15 | auto-restore |
| news | 501.70 | 512.15 | -10.45 | carried |
| trend2 | 503.04 | 494.28 | +8.76 | carried |
| pairs | 378.85 | 372.90 | +5.95 | carried |
| guard / kelly | 512.38 / 527.85 | 516.33 / 524.15 | -3.95 / +3.70 | carried / auto-restore |

Reconciles exactly: champion (612.88), Active, blitz, blitz-smart, wide, sniper, bestofday, doubt, tide, lock, timestop, shape, others. `alloc` ranks second of the contestants and about two thirds of its gain is not in any trade list. The dashboard shows equity, not this split. Restores rewrite `cash` (`referee.py:~262`, `~245`) and keep only the last 60 closed trades. Challenger `closed` is also cut to 200 (`referee.py:~340`) so a count on the dashboard is not the account's history.
- Hint: keep an explicit `adjustments` ledger entry for every restore, and show it.

### MEDIUM

**M1. Signals are scored as if entered at the hour open; trades are entered one to two hours later.** VERIFIED. Panel row t is the last COMPLETE bar (the relay removes the unfinished hour, `relay/api/live.js:3`), features use hours <= t-1 (`features.py:~148`, `shift(1)`), the model and every exam assume entry at `J.O` = open of t. The run (cron :17, `research.yml:4`) enters at the live price after bar t has already closed, and `_trade` accepts rows t = newest or newest-1h (`referee.py:~519`). So 1 to 2 hours of price move happen between the evidence and the fill. The shadow book, ledger, calibration, `adapt`, kill-switch drift and `measure_drift` all resolve at the hour open (`_shadow_resolve`, `px = J.O[i]`), so they test a different trade from the one the account makes.
- Related: `_manage` starts at `lastBar + H` = the bar in progress at entry, so the first replayed bar includes the minutes BEFORE the entry (about 17+ minutes). A target or stop touched before the fill counts. For Blitz (target only 1.125% away) this favours the target. SUSPECTED size, VERIFIED mechanism (`referee.py:~627` `lastBar`, `~766` `searchsorted`). The guard server removes this for trades it sees "to the minute", not for the hourly replay.
- Sniper: `lastBar = filled`, so the first two bars after the touch are not managed at all (`shorts.py:~120`, `referee.py:_manage`). LOW impact, optimistic.

**M2. Look-ahead of one hour through `_cl` in trend/tide readers and the `p_mtrend` panel column.** VERIFIED (code), SUSPECTED size.
`features.py:162` documents `_cl` as "ONLY for replaying exits, never a feature". But `compass.trend_panel` (`compass.py:236`) builds `p_mtrend` from BTC `_cl` at row T with no shift (the column is available to research rules, `witnesses.py:~120` comment), `tide.daily_state` (`tide.py:31`) uses BTC `_cl`, 24h move, and breadth from `_cl` at row t, and `labtest_tide.py:31` does the same. Backtests that enter at the open of t therefore know the close of hour t. The affected claims are the "+3.4%/month, 6 of 7 periods" for gate and tide-mix and the trend2 and statebar challengers (they use `compass.states_for`). The champion path (`regimes()` uses shifted `tr50`, `p_vol24`) is clean. In live trading the hour is complete, so live behaves differently from the backtest.

**M3. Macro features use FRED daily values one day too early.** VERIFIED (code), SUSPECTED size. `collect.py:64` takes all macro from FRED (NASDAQ100, SP500, VIXCLS, DGS10, DTWEXBGS). `witnesses._daily_to_hourly(lag_days=1)` assumes the value for date d is known at 00:00 UTC of d+1; FRED posts it later that day (US morning). DTWEXBGS (broad dollar) is published with about a week's delay, so `w_dxy5` leaks up to a week in training. The live panel simply holds an older value, which creates train/serve skew (health shows "newest macro day 1.5 days ago").

**M4. The "final exam" is thin, reused weekly, and not the policy that trades.** VERIFIED.
- Short exam: 6 trades (`R.model.short.exam`), 66.7% win, margin 0.15 (top of the grid 0.02-0.15, `referee.py:112-113`), `live: False, why "too few exam trades (6)"`. Exam history: long 58, 62, 83, 41, 33, 24 trades with monthly -15.7, -16.4, -22.4, -7.0, +1.36 (flag live=True), -4.03 (`R.trainings`). Windows overlap about 94% week to week, so the same 120 days are reused as an exam every week.
- `train()` fits the combiner on the validation year and then picks the margin on the same rows (`referee.py:~110-118`). `fit_heads` does the same for k and margin (`challengers.py:~190`). In-sample, 7-8 choices, minimum 30 picks.
- Witness gate `admit()`: `valLL <= champValLL` compares a combiner refit on the validation rows (one more input) against the champion's: nested in-sample fit, it passes almost by construction. Only `holdLL` (the same 120 days) decides, with tolerance `+1e-4` and no required improvement, over about 18 witnesses. Also `witnesses.fit` trains on `J.val0` of today but combines on Hd's validation rows from an earlier fit, so up to a week of rows are both in training and in the combiner fit (about 2% overlap, LOW).
- The exam picks `prob >= breakeven + margin` on every candidate, with no family-agreement rule, no grade B, no one-trade-a-day on live ordering, and it ignores the relaxed bar the champion now trades with. The `_policy` docstring says "exactly as live". It is not. `_policy` also caps exposure at 2x (`MAX_MARGIN x LEV`), live allows up to 20% x 20x = 4x.
- Live shorts are enabled by `override` from the shadow record (60 calls, 16 independent moves, hit 83%), not by the exam.

**M5. All live evidence comes from one falling market.** VERIFIED. Every closed trade of the champion (17), Active (33) and wide (12) is a SHORT. Calibration regimes: `down-calm` 1,044 and `down-wild` 2,314 candidates only. Longs: shadow record 25 calls hit 52% vs 62% needed, `adapt` raises the long bar +10 points. Short side never saw a rising regime. A reversal is untested, and the 83% hit rate cannot be extrapolated.

**M6. Fill price source.** See H3: spot ticker used for perp fills; failure falls back to a stale hour open. `relay` bars are Binance futures; spot ticker for 1000x coins is rescaled (`account.py:~100`). KAS is not on spot (health: "not on spot: KAS").

**M7. Exits are robust to a late run, but not to a missing coin or a half-run.** Mostly VERIFIED fine: `_manage` replays from `lastBar` for every missed bar, stop checked first, so a delayed hourly run still books the stop at the stop price (paper) and the demo has exchange orders. Gaps:
- `_manage` only advances while bars exist (`referee.py:~766`). If a coin's relay data stops (delisting, relay gap), the trade stays open with no stop and no 72h cap.
- `referee.step` is not transactional. Exceptions are swallowed by `safe()` (`run.py:~292`), `lastT` is advanced only at the end (`referee.py:~330`), and `research.yml:~112` pushes memory with `if: always()`. Archive appends (`archive.keep` in `_close`) are written immediately and pushed with the state even when the run later fails. SUSPECTED: duplicate rows in `tradefeatures` on retry. In the current file 9 of 236 rows share coin, entry hour, side and exit hour; several are different contestants with identical config (rows carry no account name, so a duplicated contestant counts the same trade twice in `tradePatterns`).
- Fast lane vs hourly: separate concurrency groups, both `git push -f` the whole state. Mitigated by the "hourly in progress" check and a SHA compare before push (`fast.yml:~40-52`). The window between check and push, and the exchange effects in H3, remain.

**M8. Multiple-testing load on the promotion race.** 69 contestants racing, 30 with accounts; challengers promoted by the sequential judge need z >= 4.11 at 69 racing (`R.obs.judge`) which is reasonable, but contestants that are the same trades (guard/lock/pace; bold/steps/bocpd-gate = tiers) are parked only after the duplicate shows. Several "different" accounts have identical histories at one time (PARKED list).

**M9. Exits and P&L details.**
- `hitTarget` is `bool(p["half"])` in `A["closed"]` (`referee.py:752`) but `half or how.startswith("target")` in the archive (`:745`). Full-exit accounts (Blitz) therefore show `hitTarget False` for every target hit in `closed`. The kill switch reads it only for the champion (no full exits), so no effect now.
- After the add-on, break-even is set to the FIRST entry (`referee.py:~810`), while the average entry is worse, so the add-on is closed at a loss at "break-even".
- Entry stop-and-target in the same hourly bar: stop first (conservative) in all replay code. Server events fix the true order when they exist.
- `_open` sizes from `A["cash"]` (realised), not equity.

### LOW

- L1. `blitz.py` enters at the CLOSE of the newest completed bar (`df["Cl"].iloc[-1]`), up to 20 minutes before the run, with no slippage. Time exit fires at the bar open of hold+1 (`timed = bt - t >= hold*H`), then exits at that bar's close, so the real hold is one hour longer than labelled. LOW.
- L2. `regime_vote.py` is display only. Its IC floor is `max(0.01, pol * c)`, so a factor whose sign is wrong still gets positive weight; "Composite Bullishness odds %" is not calibrated. Causality of the IC window checked and fine.
- L3. `liq` and `w_h` zero-fill (already in the 6 Dec audit, #11) feed the liquidation witness. Live recorder features lagged one hour (`livew.py:~52`): clean.
- L4. `features._coin`: `alive` (hour volume > 0) uses the hour's own volume to blank feature rows (`features.py:~160`); trades are skipped in hours with no market, mild selection on the future. LOW.
- L5. `crash_rehearsal` marks shocks before the exam as "in training: optimistic" but still shows the result. Fine, flagged.
- L6. `guard.learn` threshold chosen on the validation year from two values (0.5, 0.75); outcome "no rule beats holding" so shock exits are off. Fine.
- L7. `planner.py`, `growth.py`: no decision effect. `planner.py` fetches health.json from the public page; if unreachable the plan stays. Fine.

## Look-ahead and leakage summary
Clean (VERIFIED): all `_coin` features shifted by 1 (`features.py:148`); Fear and Greed, stablecoin supply lagged one day (`fetch_ext.py:72-76`); hourly Coinbase/DVOL lagged one hour (`:77-81`); live recorder features lagged one hour (`livew.py:52`); `p_` ranks are rolling backward (2160h); x_ ranks use shifted features; kNN, HGB and the exit model trained only on discovery rows; validation and exam rows are strictly after discovery (no purge of the 48h horizon, LOW).
Leaky or optimistic: M2 (`_cl`), M3 (FRED lag), M4 (in-sample margin and gates, repeated exam), M1 (backtest entry at the open vs live fill).

## Owner questions
1. Do you want costs set from the measurements (about 0.15% per side entry slippage, funding)? That will remove most relaxedBar B-grade trades (edge 0.5 points).
2. Should Blitz keep fixed 20x with a 4% stop at the liquidation line, or use `lev_for` like the Arbiter? It decides whether +374% means anything.
3. Do you accept restore adjustments (alloc +103.70, runner -61) inside the cash numbers, or should they be shown separately?
4. Demo: clear the sticky error and make `fast.py` skip exchange actions when it cannot save, or accept double orders?
5. Is a 6-trade exam enough to keep shorts "live", given the short bar is at the grid ceiling and the evidence is one falling market?
6. Do you want the trend/tide/gate backtest claims re-run with a shifted `_cl` before they appear on the dashboard?

## Memory-sourced context
None used. (User memory holds personal finance items unrelated to this audit.)
