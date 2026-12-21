# Long edge + sharper shorts + voters by market (Dec 22 2026, Opus 5.6; two independent Opus reviews)

## 1. Why nothing trades, and why no long ever could
Both sides are OFF (side switch). Shorts keep being graded (about 49 a day), so they can come back. The long side was a ONE-WAY DOOR: 1 of the last 2,000 long candidates had odds above break-even, so its live record cannot grow.
Correction of an earlier answer: Blitz was idle because of the side switch, not only because of the bar.

## 2. Voters by side and market (voters_by_state, 37,946 calls, Aug 21 - Dec 19, rising and falling markets)
Top third minus bottom third of a voter's own ranking inside the same hour, after costs. About 1 cell in 10 is marked by luck.
- LONGS: no voter picks better coins in any market. POSITIONING points the wrong way in all four (-0.13 to -0.25% a trade). The brain already gives it a slightly negative long weight.
- SHORTS: the odds pick winners only in falling-and-calm (+0.31%; trend +0.25, volatility +0.21). Leverage helps in rising-calm (+0.15) and falling-wild (+0.13).
- All short candidates: falling-calm +0.67%, falling-wild +0.1%, rising -0.2%. Over 4 years the state alone does not pay (edge3_states).
Live on the Arbiter tab, refreshed daily (rm/votermap.py).

## 3. Failed first: "trapped shorts" (negative funding + breakout). Frozen, judged once on untouched data: +0.15% a trade, p 0.33. FAIL.

## 4. CALM TREND (contestant, both sides)
At 20x a stop cannot be wider than ~4%; in a wild coin that is daily noise. In a calm coin (daily move <= 2.5%) it is not, so a trailed trade can ride a trend.
Exploration (24 coins, 2023-26): 91% of 704 long and 87% of 656 short settings positive. One centre setting per side frozen and committed (0b0edd3), then judged once:
| | trades | mean after costs | raw p | corrected |
|---|---|---|---|---|
| long, futures 2020-22 + other coins 2023-26 (no oil) | 87 | +2.03% | 0.125 | |
| long, spot 2017-20 | 24 | +1.75% | 0.18 | |
| long pooled | 111 | +1.97% | 0.052 | 0.26 |
| short (no oil) | 52 | +3.41% | 0.019 | 0.08 |
The calmness ladder repeated (long: calm +2.0, then +0.24, -0.17, -0.57% as coins get wilder; short +3.1, +1.3, +0.9, +0.4).
WEAK SPOTS: 83% of the long futures profit came from one 28-day block (July 2020); without it +0.39%. The "other coins" trade at the same times as the explored coins, so they are new coins, not independent evidence. The short lost in its last period (its 3-of-4-periods check failed); without its best block +2.56%.
VERDICT: neither side passed. Raced on paper, not live. SIZE: at Blitz's 30% x 20 the 2020-26 replay fell 99% at its worst (edge3_account_replay; includes explored data). It needs its own size.

## 5. Built (paper only; no path to Blitz, demo or real trades)
rm/calmtrend.py (forward only, $500, 2% risk at the stop, 5 open at most), rm/votermap.py, Arbiter tab: "right now" line, Calm trend, voter map. Recorder keeps the settlement hour (11 live coins settle every 4 h).
Exam: looks at 40, 80, 120 closed trades of a side, 8+ weeks, p <= 0.02 (a zero-edge rule passes 5% of the time over 160 trades) -> Needs you -> Approve -> reviewed build with its own size.
