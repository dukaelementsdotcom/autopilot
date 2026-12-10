# Ideas 7 and 10, Dec 10 2026

## Idea 7, flip reliable losers: no candidate
Every retired / parked / running contestant with at least 15 trades (only 4 qualify: most retired ones made fewer than 15),
average price move per trade BEFORE costs, 90% interval bootstrapped by day:
pairs -0.41% [-1.01, +0.21] (mirror after 0.25% costs: +0.16%, not reliable); active-before-recal +0.16%; blitz +0.50% [+0.32, +0.66];
blitz-smart +0.59%. None loses reliably by more than the costs, so no mirror is worth testing.

## Idea 10, survival of the real setup (Blitz copied at 30% margin x 20x = a position 6x the wallet)
1. Blitz's corrected record (72 trades, Nov 28 - Dec 10, after the Dec 10 re-grade): +0.50% price move per trade before costs, worst
   -2.51%: it has never hit its full 4% stop. Replayed at the real sizing (10,000 futures of 100 trades): median wallet x2.1 at 0.35%
   costs, kill floor (-50%) touched in 3% of futures. But that record is one calm, falling month.
2. Crashes and squeezes, minute by minute (random short and long entries with Blitz's exits: 4% stop, +1.1% target, 5 h limit;
   BTC ETH SOL DOGE XRP LINK AVAX; script survival_stress_2026-12-10.py). A stop-market fills past its price in fast minutes:
   worst slip 5.7% (FTX), 4.3% (May 2021), 4.7% (DOGE squeeze Jan 2021), about 1% in calmer shocks. At 6x the wallet one such stop
   costs 50-62% of the wallet: the kill floor in ONE trade. Liquidation was never reached (the stop always fires first), so cross
   margin itself is not the danger; the size is.
3. Break-even: with +1.1% wins, a -4% stop and 0.35% costs, Blitz stays profitable only while fewer than ~15% of its trades end at
   the full stop (about 1 in 7). If 10% of trades are full stops, it loses at any size:

| kill floor reached in 100 trades / median wallet | 6x wallet (now) | 3x | 2x |
|---|---|---|---|
| Blitz's record as it is | 3% / x2.07 | 0% / x1.50 | 0% / x1.32 |
| + a full 4% stop in 10% of trades | 97% / x0.10 | 80% / x0.36 | 51% / x0.52 |
| + also a crash stop (4% + 1-6% slip) in 2% of trades | 100% / x0.03 | 95% / x0.21 | 82% / x0.37 |

Reading: survival depends on (a) how often Blitz's full stop is hit, which its record cannot show yet, and (b) the size per trade.
Candidates for the owner's pass rules: at least 30 real-or-paper trades with fewer than 15% full stops; and a size where one crash
stop cannot reach the kill floor (at 2-3x the wallet a 10% crash stop costs 20-30%, at 6x it costs 60%).
