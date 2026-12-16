# Testing tab audit, 2026-12-16 (read-only; no code changed)

Checked at about 09:10 UTC against the newest state commit 7a2dba1 (research run finished 08:20 UTC).

## How the evidence was gathered (limits)
- The `state` branch is ONE squashed commit (history is not kept), so "newest vs 24 h vs 72 h earlier" snapshots do not exist in git.
  Instead, every number below is dated from the data itself (row timestamps in the parquet files and in memory.json), which gives the
  same answer: rows/entries in the last 24 h compared with rows/entries 24-72 h ago, plus the age of the newest row.
- Hourly run list (memory.json runs): 24 runs and 11,500 ideas tested in the last 24 h; 37 runs and 18,500 ideas in the 24-72 h window.
  Only one gap (1.5 h on Dec 15, 08:19 to 09:50). Latest research.yml runs (08:17 and 08:05 UTC) succeeded; the only error line in the
  15-minute run log is `stables mints eth: etherscan rate limit (3/sec)`. No Python exception, no '*Error' key that matters.
- "Age" = hours since the newest row; "24h / 24-72h" = rows or entries dated inside those windows.

## Table (the Testing tab, top to bottom)

| Item (as shown) | live / finished | What it collects | Evidence now vs 24 h vs 72 h | Verdict | Fix needed |
|---|---|---|---|---|---|
| Racing into the Arbiter: the 19-row contestant table | live | The Arbiter's own calls (R.ledger) graded for each contestant (cp column) | Ledger newest call 3.2 h old; new calls 320 in last 24 h, 640 in 24-72 h. Every contestant has a probability on 300/300 of the newest rows. Grading lags about 2 days by design (newest graded call is 51 h old, oldest ungraded 45 h), so "separate market moves" grows in 2-day steps. Bets: online-fast 110, climate-side 12, witness-flows 18, full-data 18, book 17, liq 17, recorder 17, news 17, defidaily 17, sig-orb/donchian/plumbing 5, onchain/sectors/mood/3 evo 4 | HEALTHY | none |
| witness-whales (new Dec 16 06:12) | live, just started | Hyperliquid top-50 account positions | Row shows state "starting" and no score; probabilities present on the newest 80 rows only (born 3 h ago); hl_whales.parquet grows 3,979 rows/24 h vs 8,297 in 24-72 h (newest 1.2 h) | HEALTHY (new; first graded result in about 2 days) | none |
| climate-side (account-type contestant in the lane) | live | Paper account switching sides by the climate forecast | 12 closed trades, lastT 2.2 h old, 1 open trade | HEALTHY | none |
| Outside-data witnesses (collapsed list) | live | Per-witness exam state (macro, global, shock marked failed, retried at the weekly retrain Dec 17) | Text only; "failed" is the stored real result | HEALTHY | none |
| Not admitted yet / Promotions held back | status text | Reasons from R.chalRejected (flow-confirm, shock, doubt) | Reasons present and consistent with the flow lab and layers data | HEALTHY | none |
| Data families: layered odds, the 17 racing rows | live | Each family tested vs the whole Arbiter, one vote per market move | Every test stamped 08:12 (1.0 h old). Moves: sig-donchian/orb/plumbing 29, state-weights 29, book 27, liq 27, flows 21, mood 24, sectors 24, onchain 19, evo 8-12, defidaily 9, recorder 6, news 3, whales 0 (new) | HEALTHY on freshness. MISLABELLED column: header says "Days judged" but the number is market moves (6-hour votes) | Cosmetic: rename column to "Market moves judged" |
| Layered odds: leftover test 'full-data' (moves 0, stamped Dec 13 07:34, 73 h old) | finished (stopped racing Dec 13) | nothing | Not in the racing list, so not shown; stale record kept in memory.json | HEALTHY (hidden) | optional cleanup of the stale key |
| The stack ("nothing stacked yet") and "without X" check | live, empty by design | A family only appears after it passes and you approve | stack = [], without = {} | EMPTY by design (correct) | none |
| The brain's own families (decay check, 9 rows) | live | with-vs-without test of the 9 brain groups | 23 moves each; rows have no timestamp ('at' is null), so freshness cannot be proven from the data | HEALTHY (not independently dated) | optional: store 'at' so it can be checked |
| Family x market state grid | live | Weights per family per state | short and long: 10 families; states down-calm 14 days, down-wild 32 days, up-calm 0, up-wild 0 (market has not been rising) | HEALTHY (up states legitimately empty) | none |
| Left the race | finished list | retired families | empty ({}) | EMPTY (none retired yet) | none |
| Exit tests, arm blitz_control | live | Today's exits on the Arbiter's best call | Closed 23, equity 538.09, lastT 2.2 h; entries 7 in 24 h vs 13 in 24-72 h | HEALTHY | none |
| Exit tests, arm wide | live | Wider stop, 48 h limit | Closed 3, 1 open since 25 h ago (48 h hold), entries 0 in 24 h vs 3 | HEALTHY (zero new entries only because it is still holding its one trade) | none |
| Exit tests, arm flash_scalp | live | Short scalp exits | Closed 8; entries 3 vs 3 | HEALTHY | none |
| Exit tests, arm vol_target | live | Volatility-scaled exits | Closed 14; entries 4 vs 8 | HEALTHY | none |
| Exit tests, arm wait_see (new Dec 14) | live | Enter only if first 15 min move our way | Closed 8, open 1, skipped 15 (nSkipped 15; first skip Dec 14 10:00, latest Dec 16 02:00), pending 0; 15/15 skipped, 8/8 closed and the open trade carry the 5/10/15/30-minute move records; entries 4 in 24 h vs 5 in 24-72 h. `nDropped` key is absent because it is only created when a trade is dropped for no minute data (none dropped) | HEALTHY | none (all arms still under 20 closed trades, shown as "too few to judge") |
| Exit search ("n combinations of target, stop, time limit") | live, weekly | Replay on the Arbiter's exam months | Last run Dec 12 22:29 (data to Dec 9); re-runs after the weekly retrain (next about Dec 17); says nothing beat Blitz's exits | HEALTHY (weekly cadence) | none |
| Open test positions | live | Each arm's open trade | 5 open, entry times 2-25 h old | HEALTHY | none |
| Market climate (1, 3, 7 days) | live | Daily fit, judged on unseen days | fitAt Dec 15 20:14 (13 h old, daily); forecast stamped 2.2 h ago; 1,900 / 1,898 / 1,894 unseen days; verdict "not proven yet" | HEALTHY | none |
| Scheduled market movers (events table) | live | Event calendar | events.parquet 2,955 rows (56 new in 24 h, 3 in 24-72 h), 'impact' weights present | HEALTHY | none |
| Shock alarm: now (quiet) | live | Hourly score from 5 witnesses | Stamped 1.0 h ago, hour 2.2 h ago; fresh hours for liq, gap, stable, news all 2.2 h | HEALTHY | none |
| Shock witness: liquidation spike | live | liq data from Binance and Coinalyze | sources: binance 540, coinalyze 2,632; bybit 0 and okx 0 (those two venues add nothing) | HEALTHY (but 2 of 4 liq sources contribute zero) | check later why bybit/okx liq give 0 (not urgent) |
| Shock witness: order book thinning | live, still warming up | Money within 0.5% of the price, from rec_depth | Reads 0 hours, score "no data yet". rec_depth.parquet is growing (1,704 rows/day, 71 coins) but the usable 0.5% field (d05c) only exists for 182 hours (since about Dec 8) and the witness needs 168 scored hours; about 158 are scored, so it should switch on within about 10 hours | EMPTY (expected to start today) | none; re-check tomorrow |
| Shock witness: price gap | live | BTC hourly gaps | 54,081 hours of history, 293 episodes | HEALTHY | none |
| Shock witness: stablecoin off $1 | live | stable_px.parquet | 44 new rows/24 h vs 96 in 24-72 h, newest 2.2 h; 0 alarm episodes (nothing has depegged) | HEALTHY | none |
| Shock witness: hack/ban headlines | live | news feeds | collect/news daily file present; coindesk feed returns HTTP 429 each run, 7 other feeds work; 5 episodes | HEALTHY (one feed failing) | none |
| What followed past alarms (study table) | live, mostly history | Outcomes of alarms | 299 episodes, 267 days, but 0 live ones; shock_episodes.parquet newest row is 237 h (10 days) old, 0 new in 24 h and 24-72 h (quiet market, level 0 throughout) | HEALTHY, but note: the live detector has never yet recorded a real live alarm, so its live path is unproven | none |
| After-shock study (20 situations) | live | Bounce vs continuation after alarms | Stamped 1.0 h ago; counts static (e.g. down/4h 170) because no new alarms in 10 days; none proven | HEALTHY | none |
| Flow lab, data kl (1-min candles to 5-min bars) | live | Binance klines | rec5m_kl.parquet 414,708 rows, newest 1.2 h, 3,300 rows in 24 h vs 6,912 in 24-72 h (12 coins), 119 days | HEALTHY | none |
| Flow lab, data book | live | order-book imbalance | rec5m_book 524,750 rows; 13,750 in 24 h vs 28,800 in 24-72 h; newest 1.2 h; 36 days, 50 coins | HEALTHY | none |
| Flow lab, data prem | live | futures premium | rec5m_prem 535,245 rows; 14,025 vs 29,376; newest 1.2 h; 36 days, 51 coins | HEALTHY | none |
| Flow lab, data read (hourly readings) | live | hourly readings for every coin the Arbiter scans | rec5m_read 140,229 rows; 1,127 vs 2,352; newest 1.2 h; 49 coins, 119 days | HEALTHY | none |
| Flow lab, data liq (new Dec 15) | live, collecting but can never become "ready" | liquidation money per 5 minutes | File IS growing: rec5m_liq 103,562 rows, 2,529 rows in 24 h vs 4,914 in 24-72 h, newest 1.2 h, 50 coins every day since Nov 10. But the card says "collecting, 0 coins, best 1 complete days". Cause: rm/flowlab.py `readiness()` counts a day as complete only with 80% of 288 bars (about 230 rows/coin/day), while liquidation rows only exist when a liquidation happened (about 50 rows/coin/day). So liq will never reach "ready" and the liq-fade and liq-follow tests will never run | BROKEN (data collects fine; the readiness test is wrong for sparse data) | YES, not fixed (changes research test gating, not tiny): for kind "liq" count a day complete when the coin's kline day is complete (zero-fill is already done in `frame()`) |
| Flow lab, tests (ignition, book, prem-fade) | live, weekly | Pre-registered rule tests | Last test Dec 10 22:27 (5.4 days ago, retest every 7 days so due Dec 17); results: ignition not proven (loses after costs), book and prem-fade "not enough trades to choose a setting" (tested when those sources had under 30 days) | HEALTHY (due for retest tomorrow; book/prem/read have become ready since) | none |
| Flow lab, bridge (flow-confirm exam) | live, not racing | Exam on the Arbiter's near-the-bar calls | 1,355 calls, 18 train days, 7 test days, verdict "not proven: too few calls on the unseen days", looks 1 | HEALTHY | none |
| Research rules: ideas tested | live | Idea search | total 1,525,648; 24 runs and 11,500 ideas in 24 h vs 37 runs and 18,500 in 24-72 h (500 per run) | HEALTHY | none |
| Research rules: champions (5), waiting for final exam (40), near misses (40) | live | rule discovery | validated 52 total, champions 5 (4 admissible by the haircut test) | HEALTHY | none |
| Research rules: signals in last 3 h | live | entries fired by champion rules | 0 signals now (normal; rules fire rarely) | HEALTHY | none |
| Research rules: research trades (320 shown) | live | paper trades of champion rules | newest trade 9.2 h old; 12 in 24 h vs 56 in 24-72 h | HEALTHY | none |
| Invented measurements (16 in use) | live | AI-invented formulas | 16 blocks in use, retired list 37 KB | HEALTHY | none |

## Dec 14-15 additions, checked (several are on other tabs, checked because you asked)

| Item | Evidence | Verdict |
|---|---|---|
| Blitz Lab arm wait_see | see table above | HEALTHY |
| R['blitzSkipReal'] | 3 records (Dec 14 18:20, Dec 14 21:20, Dec 16 07:00 approx.), all "too small for Binance, $50 minimum", newest 3.2 h old | HEALTHY |
| R['btcRule'] | BTC on:true, stamped 2.2 h ago, wallet 6.59 vs need 20.32 | HEALTHY |
| mem['runTiming'] | start 08:06:35, end 08:19:47 (792 s, trading done at 374 s), overwritten each run | HEALTHY |
| Squeeze guard | checked 08:12 today ("no squeeze wave"). Its monthly "record" is from Dec 9 (by design re-tested monthly) and shows 0 short calls in waves and 0 wave days, so the record has no proof the guard helps | HEALTHY, note: no evidence yet either way |
| Voters dissent | n 10,813 calls, 90 days, built from live ledger plus archive; archive (to Dec 4 00:00) joins the live ledger (from Dec 4 00:00) with no gap | HEALTHY |
| collect/rec5m_liq.parquet | grows (see Flow lab liq above) | HEALTHY as data, BROKEN as readiness |

## Other findings that touch the Testing tab
- growth.jsonl 'scored' stays at 3,360 every day since Nov 23: it is the size of the rolling 4,000-call ledger window (3,360 graded plus 640 waiting), not a count of how many calls were ever scored. MISLABELLED as a growth measure.
- Stablecoin mints (feeds the stablecoin witness): the Ethereum part fails every hour with an etherscan rate limit and Tron is rate limited; stables_mints.parquet still grows (19 rows in 24 h vs 48 in 24-72 h, newest 5.2 h). A TRONGRID_KEY secret would remove the limit. Partly degraded.
- etf_flows.parquet is 15 days old on purpose (parked by the owner Dec 8). cftc.parquet is 109 h old (weekly data, normal).
- aggflow.parquet newest day is Dec 15 (daily archive files, so about 10 h behind by design; 72 days, BTC and ETH).
- One non-fatal warning in the run log: "Cache save failed" (referee models).

## Count
Items audited: 40 rows in the Testing tab table. HEALTHY: 36 (several with a note; one of them, the layered-odds racing table, also has the cosmetic "Days judged" mislabel). EMPTY: 3 (stack/without by design, Left the race by design, order-book thinning witness warming up). BROKEN: 1 (flow lab liq readiness). STALLED: 0. Also mislabelled outside the table: growth.jsonl 'scored'.

## Plain-English summary for the owner
Almost everything on the Testing tab really is collecting. All the recorder data (order book, liquidations, premium, 5-minute candles, funding, whales) has rows from the last 70 minutes, and each file added about as much in the last 24 hours as in a normal day. The research engine ran every hour, 24 times in the last day, testing 500 ideas each time. The Arbiter's contestants get a fresh call every hour; they are only graded about 2 days after a call, which is why their "separate market moves" count moves in small steps. The exit tests (including the new wait-and-see arm) are all trading and recording the 5, 10, 15 and 30-minute moves, with 15 skipped and 8 closed trades so far.

Three things are not what the card says. (1) The flow lab's liquidation data is collecting fine, but the card says "0 coins, 1 day" and will say so forever, because the "is there enough data" check wrongly expects a liquidation row in every 5-minute slot; liquidations are rare, so the two liquidation tests will never start until that check is changed. (2) The order-book thinning alarm shows "no data yet": it needs a week of one particular reading that only began about Dec 8, so it should switch on within about 10 hours on its own. (3) The shock alarm and after-shock study have recorded no new live shocks for 10 days because the market was calm, so their counts look frozen; that is correct, but it also means their live detection has never been proven on a real shock. One column header says "Days judged" while it really counts market moves; harmless.

Nothing was changed in the code.
