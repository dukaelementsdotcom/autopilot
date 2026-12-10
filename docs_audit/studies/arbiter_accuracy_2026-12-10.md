# Where the Arbiter's accuracy comes from (owner, Dec 10: "the issue is the inaccuracy of the arbiter")

Data: 8,742 scored Arbiter calls Nov 9 - Dec 10 (ledger + archive); outcome = +2% before the stop within 48h. Plus one year of
hourly prices for 23 coins (OKX) for day-level tests. Scripts: accuracy.py, dayruns.py, stack.py, daymodel.py.

1. The day decides, and the Arbiter cannot see it. Shorts: the share of winning calls swings 23%-99% from day to day; the
   correlation between the Arbiter's average odds that day and the real hit rate is +0.02 (none). Longs +0.29 (weak).
2. Picking coins within a day is near a coin flip: the Arbiter's odds rank winners at 0.54 (0.5 = random). On unseen days the
   top quarter of its short calls returned +0.55% vs +0.57% for all short calls: coin selection adds nothing measurable.
3. Combining the better-looking witnesses (DeFi daily 0.62, macro 0.60 in-sample) did not beat the Arbiter's own odds on 14 unseen
   days (0.53 vs 0.53 shorts, 0.55 vs 0.57 longs).
4. Good days come in weak runs: after a good week for shorts 65% vs 59% after a bad week (corr ~0.1-0.15) - roughly what the
   live-record side switch already uses.
5. A day forecast from simple market features (BTC 1d/7d return, volatility, breadth, dispersion), walk-forward on 225 unseen days:
   no skill (corr -0.01 shorts, 0.00 longs). Same as the market climate model (1,894 days, not proven).
6. Calibration: shorts were under-confident this month (rated 65%, won 77%), longs over-confident (rated 63%, won 56%).

Conclusion: with today's evidence the 48-hour direction of a coin is close to unpredictable, both across days and between coins.
Re-weighting the same evidence will not make the Arbiter accurate. Where accuracy can come from: (a) shorter horizons and
order-flow data (order book, liquidations, funding flips: recorded on the own server since Dec 8, testable once ~3-4 weeks
exist), (b) predicting the size of the move rather than its direction (volatility is predictable: the vol-target contestant),
(c) honest odds (calibration) so the bar and the size match the real chance.
