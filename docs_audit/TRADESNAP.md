# Trade snapshots (rm/tradesnap.py), Dec 17

Record only. Nothing here feeds a decision, a stop, a size or an order. It runs once per hourly run, right after the trading pass and the memory
checkpoint (rm/run.py, inside `safe()`), within 18 seconds, and a failure inside it only shows as a note on the Health tab.

Every Blitz paper trade and every real trade gets the same key, `COIN|signal-hour` (for example `SOL|1796864400`), so the paper trade and the real copy link up.
Three permanent files in `state/archive/` (append-only, never trimmed):

| File | Written | What it holds (plain English) |
|---|---|---|
| `tradesnap` | the run the trade opens (one record for Blitz, one for the real trade) | what the trade was (coin, side, stop, target, hold limit, odds, break-even, grade, how many witnesses for / against, regime); for the real trade also its fill and the slippage against Blitz's decision price (`slipAdversePct`, + = we paid worse); the **whole panel row** of that coin at the signal hour (every measurement the machine has, raw and ranked, NaN = null; only the future outcome labels are left out); the market around it (see below); the Arbiter's view |
| `tradesnap_path` | once 60 full minutes of 1-minute prices exist (about 1 h 2 min after entry) | how far the price moved our way at minutes 1, 5, 15, 30, 60 (+ = our way, both for longs and shorts); the best and worst point of the first hour and the minute each happened; the minute a stop or target would first have been touched; what the `wait_see` arm did with the same signal |
| `tradesnap_exit` | when the trade has closed (waits up to 3 h for the other account) | how it ended (target / stop / time limit), exit price, dollars, hours held for paper and real; best and worst point of the whole hold, minute by minute |

**Market context in `ctx`**: squeeze guard (liquidation multiple, short share, wave, Fed window), liquidations of the last 3 h for the coin and market-wide
(5-minute buckets, hourly as a second source), order book (5-minute imbalance, hourly depth, spread, imbalance bands), Binance funding and premium
(the coin, the market median, the coin's rank), spot vs futures (basis, spot share, spot taker imbalance, CVD divergence, Hyperliquid premium / funding;
also in the full panel row), BTC 1 h / 4 h / 24 h moves, breadth (share of coins up over 1 / 4 / 24 h), next and previous high-impact event with hours to / since, hour, weekday, session.
**Arbiter view in `arbiter`**: each family's odds, each family's push on this call (`pushes`, the combiner's own formula) and the top voter, the ledger row
(odds, grade, break-even, voters for / against), the champion's, every contestant's and every witness's odds for the same coin / hour (`contestantOdds`), B-bar state, BTC rule state.

**Reading it on Dec 21**
```python
from rm import tradesnap
df = tradesnap.load()        # one row per (trade id, account); columns: entry fields, panel.<column>, ctx.<...>, arbiter.<...>, path_<...>, exit_<...>
df[["id", "account", "grade", "prob", "path_moves.m15", "path_maxAdvPct", "exit_paper.usd", "exit_real.usd"]]
```
Useful first cuts: winners vs losers by `path_moves.m5` / `path_moves.m15` (does the early move decide the trade?), `ctx.liquidations.coin1h`, `ctx.book.imbLatest`,
`ctx.funding.binanceFr`, `ctx.events.marketNext.hours`, `slipAdversePct`, `arbiter.topVoter`. `backfill == True` rows were rebuilt later (below). `lateMin` > 10 means the
snapshot was taken that many minutes after entry (the fast lane can open a real trade between hourly runs); recorder data is still read as of the entry moment.

**Honest limits**
- Backfilled trades (Dec 9 onwards, from the saved Blitz and real trade lists, the trade archive and the recorder files) have the full panel row, recorder context, events, odds
  from the ledger and the 1-minute path, but not the squeeze-guard / regime / B-bar / BTC-rule state of that hour (it was not saved): those are null.
- 1-minute prices come from Binance futures, or spot when futures answers HTTP 451 (GitHub's US runners), then put on the entry price's scale (`scaledToRef`).
- Real order-book state at the fill, and the exchange's own fill timestamps beyond the order moment, are not collected.
- Health check "trade snapshots complete" (warn, never fail): every entry of the last 48 h has a snapshot; every trade closed > 2 h ago has its path and exit record.
