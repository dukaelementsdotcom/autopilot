# Trading post-mortem data: 9 real Blitz-copied SHORTs, Dec 13-14 2026 (Nairobi = UTC+3)
Sources: /tmp/mem.json (R), state branch FETCH_HEAD (archive/tradefeatures, collect/rec_funding, rec_liq), Binance SPOT 1m klines via data-api.binance.vision (proxy for perp path; spot vs real fill within 0.01-0.25%). Read-only. Full numbers: /tmp/pm/data.json

## A. Trade match (real record = Blitz paper record, same prob/be; paper account was re-booked at the real prices/exits for these)
| # | coin | signal hr (UTC) | fill Nbo -> exit Nbo | hold from fill | prob / be / edge | fill -> exit | state USDT | you said | exit type |
|--|--|--|--|--|--|--|--|--|--|
| 1 | LTC | 22:00 | 02:30 -> 05:00 | 2.5h | 0.777 / 0.828 / -0.051 | 39.65 -> 40.1 | -0.549 | -0.55 | TIME LIMIT (server timer) |
| 2 | ZEC | 01:00 | 05:34 -> 06:55 | 1.34h | 0.78 / 0.821 / -0.041 | 724.02 -> 716.5 | +0.393 | +0.39 | TARGET limit |
| 3 | ZEC | 03:00 | 07:32 -> 10:00 | 2.46h | 0.779 / 0.819 / -0.040 | 720.33 -> 729.67 | -0.604 | -0.61 | TIME LIMIT (server timer) |
| 4 | LTC | 07:00 | 11:31 -> 15:04 | 3.56h | 0.772 / 0.815 / -0.043 | 40.48 -> 39.96 | +0.514 | +0.50 | TARGET limit |
| 5 | BNB | 11:00 | 15:30 -> 18:00 | 2.49h | 0.679 / 0.703 / -0.024 | 450.35 -> 451.34 | -0.089 | -0.13 | TIME LIMIT (server timer) |
| 6 | LTC | 14:00 | 18:28 -> 00:00 | 5.53h | 0.781 / 0.829 / -0.048 | 39.61 -> 40.16 | -0.611 | -0.66 | TIME LIMIT (server timer) |
| 7 | LTC | 20:00 | 00:28 -> 03:00 | 2.53h | 0.768 / 0.822 / -0.054 | 40.05 -> 40.01 | +0.041 | +0.00 | labelled "target: take-profit trigger" but price never reached target (label looks wrong: max favourable was 0.90% vs 1.05% target); it closed at the 00:00 UTC timer |
| 8 | ATOM | 23:00 | 03:29 -> 06:00 | 2.51h | 0.731 / 0.764 / -0.033 | 0.977 -> 0.986 | -0.375 | -0.42 | TIME LIMIT (server timer) |
| 9 | ONDO | 02:00 | 06:44 -> 10:00 | 3.26h | 0.767 / 0.796 / -0.029 | 0.2158 -> 0.2169 | -0.196 | -0.24 | TIME LIMIT (server timer) |
Notes: (1) No stop was hit in any of the 9 (stops 1.8-4.1% away; worst adverse move seen 2.73%). All 6 losers (#1,3,5,6,8,9) = time-limit exits; #7 (flat) = timer exit at 00:00 UTC; both clear winners (#2, #4) = target limit fills.
(2) YOUR LIST OMITS a real winner: ETC SHORT open 12-13 10:34 Nbo -> close 11:40 Nbo, 4.97451 -> 4.934, +0.2934 (target, Blitz signal 06:00 UTC, Blitz prob .746 / be .829). So the window has 10 real trades: 4W/6L, state sum -1.18 (your 9: state sum -1.47).
(3) State USDT vs your numbers: #1-4 match within 0.015; #5-#9 your numbers are ~0.04-0.05 lower each (-0.13 vs -0.089, -0.66 vs -0.611, 0.00 vs +0.041, -0.42 vs -0.375, -0.24 vs -0.196). Cause not in state (fees/funding not stored per trade). Sum: yours -1.72 vs state -1.47.
(4) Timing: the signal is the hour bar (e.g. 22:00-23:00 UTC); fill is ~30-45 min after the bar closes (1.5 h after bar open); the hold limit is counted from the SIGNAL hour (t+4h/5h, or the next session change), so effective hold from fill was only 2.5-3.5h (#6: 5.5h). Target is a +1.125% price move from the PAPER entry (1.0-1.3% from real fill).
(5) Ledger: R[ledger] holds 80 rows (40 coins x 2 sides) only for scans at 00/06/12/18 UTC (+4 stray hours). Ledger prob/be also differ systematically from the Blitz prob/be for the same call (e.g. ZEC 12-12 18:00: ledger .696/.705, Blitz .771/.827; ETC ledger .662/.708, Blitz .746/.829). None of the 9 signal hours (22,01,03,07,11,14,20,23,02 UTC) is in the ledger, so ledger prob/be/nfor/nag/cp (contestant odds)/y/ret are NOT available for these 9. The record used instead is archive/tradefeatures (per-trade family odds, regime, nFor/nAgainst, feature snapshot) + Blitz closed list. Contestant odds (cp) are not stored per trade at all.

Per-family odds at signal (tradefeatures.fams), regime for all 9 = down-calm, nFor/nAgainst, Blitz card for/against:
| # | coin | posit | flow | trend | volat | lever | realm | mood | inven | simil | nFor/nAg | card for | card against |
|--|--|--|--|--|--|--|--|--|--|--|--|--|--|
| 1 | LTC | 0.600 | 0.636 | 0.704 | 0.674 | 0.627 | 0.635 | 0.648 | 0.667 | 0.640 | 3/1 | trend,volatility,invented | positioning |
| 2 | ZEC | 0.634 | 0.621 | 0.681 | 0.694 | 0.634 | 0.635 | 0.635 | 0.618 | 0.640 | 2/0 | volatility,trend | - |
| 3 | ZEC | 0.644 | 0.630 | 0.688 | 0.678 | 0.632 | 0.631 | 0.641 | 0.630 | 0.640 | 2/0 | trend,volatility | - |
| 4 | LTC | 0.570 | 0.636 | 0.685 | 0.679 | 0.630 | 0.627 | 0.627 | 0.648 | 0.740 | 3/1 | similar,trend,volatility | positioning |
| 5 | BNB | 0.563 | 0.632 | 0.629 | 0.479 | 0.634 | 0.630 | 0.617 | 0.663 | 0.700 | 2/2 | similar,invented | positioning,volatility |
| 6 | LTC | 0.600 | 0.631 | 0.674 | 0.698 | 0.627 | 0.609 | 0.641 | 0.638 | 0.640 | 2/1 | volatility,trend | positioning |
| 7 | LTC | 0.604 | 0.637 | 0.669 | 0.673 | 0.627 | 0.643 | 0.661 | 0.605 | 0.720 | 3/0 | similar,volatility,trend | - |
| 8 | ATOM | 0.594 | 0.598 | 0.672 | 0.622 | 0.652 | 0.668 | 0.635 | 0.650 | 0.620 | 2/2 | trend,realmoney | positioning,flow |
| 9 | ONDO | 0.628 | 0.632 | 0.665 | 0.666 | 0.602 | 0.625 | 0.669 | 0.621 | 0.600 | 3/1 | mood,volatility,trend | similar |
Base rate (short model) 0.632. Arbiter calls with prob < break-even all 9 (edge -0.024 to -0.057); average edge of the 52 Blitz shorts in last 10d: winners -0.065, losers -0.047 (no separation).

## B. Voters (R[voters]; rm/voters.py). push = weight x (1-drift damp) x (logit(family odds) - logit(base)); + = FOR the short. Today's short weights (trained 12-10 00:24, i.e. before all 9 trades): vol .837, trend .454, mood .255, flow .116, positioning .061, invented .006, similar -.033, leverage -.053, realmoney -.12.
R[voters][calls] holds ONLY the live scan (9 calls now, incl. ZEC 12-14 07:30); per-trade pushes below are recomputed from stored family odds exactly as voters.build does. Sub-voter (column-level) pushes are NOT stored; sub-voter raw percentiles at entry are in data.json (subs). R[voters][groups][].subs imp = null for every sub.
| # | coin | result | posit | flow | trend | volat | lever | realm | mood | inven | simil | sum |
|--|--|--|--|--|--|--|--|--|--|--|--|--|
| 1 | LTC | -0.55 | -0.008 | +0.002 | +0.149 | +0.157 | +0.001 | -0.002 | +0.018 | +0.001 | -0.001 | +0.316 |
| 2 | ZEC | +0.39 | +0.001 | -0.005 | +0.100 | +0.234 | -0.001 | -0.002 | +0.004 | -0.000 | -0.001 | +0.329 |
| 3 | ZEC | -0.60 | +0.003 | -0.001 | +0.114 | +0.172 | -0.000 | +0.000 | +0.010 | -0.000 | -0.001 | +0.298 |
| 4 | LTC | +0.51 | -0.016 | +0.002 | +0.108 | +0.176 | +0.000 | +0.002 | -0.005 | +0.000 | -0.017 | +0.252 |
| 5 | BNB | -0.09 | -0.017 | +0.000 | -0.005 | -0.522 | -0.001 | +0.001 | -0.016 | +0.001 | -0.010 | -0.569 |
| 6 | LTC | -0.61 | -0.008 | -0.000 | +0.085 | +0.250 | +0.001 | +0.011 | +0.010 | +0.000 | -0.001 | +0.348 |
| 7 | LTC | +0.04 | -0.007 | +0.003 | +0.075 | +0.153 | +0.001 | -0.006 | +0.033 | -0.001 | -0.013 | +0.237 |
| 8 | ATOM | -0.38 | -0.010 | -0.017 | +0.081 | -0.034 | -0.005 | -0.019 | +0.004 | +0.001 | +0.002 | +0.002 |
| 9 | ONDO | -0.20 | -0.001 | +0.000 | +0.067 | +0.126 | +0.007 | +0.003 | +0.042 | -0.000 | +0.004 | +0.248 |
Per trade: most FOR / most AGAINST (push<=-0.02 = "clearly against" in voters.py): #1 vol +.157 (trend +.149) / none clear (positioning -.008); #2 vol +.234 / none; #3 vol +.172 / none; #4 vol +.176 / none clear (similar -.017, positioning -.016); #5 BNB no group above +0.001; vol -0.522 (strongly AGAINST), positioning -.017; #6 vol +.250 / none; #7 vol +.153 / none; #8 ATOM trend +.081 only; vol -.034, realmoney -.019, flow -.017 against (sum +0.002); #9 vol +.126 / none.
Gap: family sum implies prob 0.70/0.70/0.70/0.69/0.49/0.71/0.69/0.63/0.69 for #1-9 vs actual 0.777/.780/.779/.772/.679/.781/.768/.731/.767. The extra +0.08 to +0.19 (BNB +0.19) comes from parts not stored per trade (stacked outside families, online adjustment, calibration). Contribution of those is NOT available.

## C. Comparison set (short trades with usd, last 10 d, from tradefeatures; push recomputed with today weights). Winner = usd > 0.
| set (mean push) | posit | flow | trend | volat | lever | realm | mood | inven | simil |
|--|--|--|--|--|--|--|--|--|--|
| 9 trades: 6 losers (#1,3,5,6,8,9) | -0.007 | -0.003 | +0.082 | +0.025 | +0.001 | -0.001 | +0.011 | +0.000 | -0.001 |
| 9 trades: 2 winners (#2,4) | -0.007 | -0.002 | +0.104 | +0.205 | -0.000 | +0.000 | -0.001 | +0.000 | -0.009 |
| Blitz ALL 52: winners 36 | -0.002 | -0.001 | +0.123 | +0.188 | +0.003 | +0.004 | +0.014 | -0.000 | -0.001 |
| Blitz ALL 52: losers 16 | -0.004 | -0.001 | +0.104 | +0.112 | +0.001 | -0.001 | +0.017 | -0.000 | -0.003 |
| Blitz real-synced 18: winners 9 | -0.001 | -0.004 | +0.106 | +0.196 | +0.003 | +0.004 | +0.008 | -0.000 | +0.002 |
| Blitz real-synced 18: losers 9 | -0.005 | -0.001 | +0.087 | +0.076 | +0.001 | -0.002 | +0.011 | +0.000 | -0.003 |
| All strategies 176: winners 126 | -0.002 | -0.001 | +0.105 | +0.165 | +0.001 | +0.001 | +0.016 | -0.000 | -0.002 |
| All strategies 176: losers 50 | -0.003 | -0.001 | +0.098 | +0.132 | +0.000 | -0.001 | +0.015 | -0.000 | +0.001 |
Count of trades with push <= -0.005 / >= +0.005 per group: 6 losers: pos 4/0, flow 1/0, trend 1/5, vol 2/4, mood 1/4, similar 1/0; real-synced 9 losers: pos 5/0, vol 2/7, realmoney 2/1; real-synced 9 winners: pos 2/2, flow 3/0, vol 0/9.
Welch t (losers - winners) on Blitz-52: vol -1.62 (loser mean .112, median .164; winner .188), trend -1.46, realmoney -2.49 (loser -.0008 vs +.0035; tiny magnitudes), positioning -1.08, similar -.86; flow/mood/invented ~0. Vol push bucket win rate (n): <0.10: 2/5; .10-.15: 8/11; .15-.20: 11/17; .20-.30: 15/19. Trend push <.08: 4/8 won, otherwise 32/44.
Flags (small samples, no multiple-test correction): (i) VOLATILITY, the 52% weight group, pushed LESS on losers (6 losers mean +.025, +.134 excl. BNB; real-synced losers .076 vs winners .196) and was strongly AGAINST in #5 and mildly against in #8; it was never "against only" - it was FOR in 4 of 6 losers. (ii) POSITIONING pushed mildly against (-.007 to -.017, below the -.02 dissent line) in 4 of 6 losers, 5 of 9 real-synced losers (0 for), vs 2 of 9 winners; 90-day dissent table (R[voters][dissent], ledger-graded, all shorts): when positioning dissents the call lost 43.4% vs 24.1% base (n=182, z -5.9, FLAGGED; down-calm only: 31.4% vs 21.3%, n=35, not flagged). Trend dissent 28.3% vs 22.8% (flagged, down-wild only), vol dissent 28.5% vs 23.2% (flagged, down-wild). In down-calm none of the three is flagged. (iii) No group pushed FOR much harder on losers: loser means are equal or lower in every group except mood (+.011 vs -.001 in the 9; +.017 vs +.014 Blitz-52) - negligible.
Voters board own record: top-influence = volatility in 61 of 77 trades (win 72.1%), trend 14 (78.6%); R[voters][trades][examine] is empty (no group flagged).
Not available: Arbiter-record shorts (0 rows in tradefeatures last 10d with the record config); ledger-graded A/B shorts last 10d = only 2 (1W/1L), so the ledger grading rule set is too small to use. 43 of the 52 Blitz rows are mostly PAPER simulations (hourly bars, 31 wins exit at exactly "target +1.1%") dated Dec 6-12, not real fills; the real-synced subset (18, Dec 9-14) is 9W/9L.

## D. Market context
| # | coin | fill UTC dow hr | BTC 1h before fill | BTC during hold | BTC hold range | coin during hold | ETH/SOL during hold (approx) | max FAVOURABLE (min after fill) | max ADVERSE (min after fill) | touched target? | liq long/short during hold | funding (hourly samples) |
|--|--|--|--|--|--|--|--|--|--|--|--|--|
| 1 | LTC | Sat 22 Late | -1.21% | +0.60% | -0.09/+0.83 | +0.96% | +0.71/+0.75 | 0.25% (3) | 1.89% (52) | no (best 0.25 of 0.97%) | 1486/41633 | -0.00002..-0.00001 |
| 2 | ZEC | Sun 01 Asia | +0.13% | +0.12% | -0.05/+0.50 | -0.95% | +0.15/-0.05 | 1.03% (80) | 0.41% (22) | yes | 13431/6134 | +0.00001..+0.00004 |
| 3 | ZEC | Sun 03 Asia | -0.17% | +0.73% | -0.02/+1.58 | +1.09% | +0.95/+0.42 | 0.16% (3) | 2.29% (28) | no (best 0.16 of 1.01%) | 4185/249710 | +0.00001..+0.00006 |
| 4 | LTC | Sun 07 London | -0.19% | -1.82% | -1.87/+0.12 | -1.48% | -0.95/-0.83 | 1.75% (213) | 0.77% (18) | yes | 2725/25259 | -0.00002..+0.00005 |
| 5 | BNB | Sun 11 London | -0.29% | +0.65% | -0.02/+0.86 | +0.31% | +0.75/+0.51 | 0.09% (0) | 0.48% (78) | no (best 0.09 of 1.19%) | 391/16319 | +0.00000..+0.00000 |
| 6 | LTC | Sun 14 New York | -0.13% | +0.20% | -0.88/+0.63 | +1.31% | -0.18/+0.83 | 0.25% (81) | 2.73% (255) | no (best 0.25 of 1.07%) | 10111/1504 | -0.00000..+0.00006 |
| 7 | LTC | Sun 20 New York | -0.08% | -0.74% | -0.80/+0.17 | -0.15% | -0.57/-0.74 | 0.90% (57) | 0.17% (94) | no (best 0.90 of 1.05%) | 12207/253 | -0.00000..+0.00004 |
| 8 | ATOM | Mon 23 Late | +0.38% | -0.47% | -1.64/+0.04 | +0.92% | +0.03/-0.21 | 0.41% (81) | 1.43% (144) | no (best 0.41 of 1.02%) | 0/85 | -0.00019..-0.00008 |
| 9 | ONDO | Mon 02 Asia | -0.88% | -0.01% | -0.57/+0.52 | +0.23% | +0.87/+0.54 | 0.05% (131) | 1.25% (149) | no (best 0.05 of 0.99%) | 0/0 | -0.00010..+0.00005 |
(Note: dow/hr are UTC at fill; #1 is Saturday 23:30 UTC, #2-#7 Sunday UTC (Nairobi dates 12-13), #8 Mon 00:29 UTC. #2 reached 1.03% vs 1.04% target on spot and was filled at the limit 716.50 on perp. Liq units as stored (not labelled), liqS = shorts liquidated.)
Facts: (a) All 6 losers exited on the time limit; none touched stop; none got more than 0.41% in our favour (0.25, 0.16, 0.09, 0.25, 0.41, 0.05%) against a ~1.0-1.3% target; in #1,#3,#5 the best point was within 0-3 minutes of the fill, i.e. price went against the short almost at once. #6 (LTC, 5.5h hold) was worst -2.73% adverse at +255 min. The 2 winners went adverse first (0.41%, 0.77%) then reached target after 80 / 213 min. #7 reached +0.90% favourable at +57 min, then gave it back (flat).
(b) BTC drift: during the 6 losing holds BTC moved +0.60, +0.73, +0.65, +0.20 (#1,3,5,6; up in all four), -0.48 (#8), -0.01 (#9). During winners: +0.12 (#2), -1.82 (#4). Flat #7: -0.74. So 4 of 6 losers coincided with BTC rising 0.2-0.7%; none of the 3 non-losers did (+0.12, -1.82, -0.74); #8 ATOM and #9 ONDO rose on their own while BTC fell/flat. BTC net 12-13 00:00 -> 12-14 07:00 UTC: -0.60% (47625 -> 47338); 3h blocks: +0.68, +1.02, -0.40, -1.16, +0.62, +0.06, -0.11, -0.73, +0.18, -0.45, -0.43 (choppy, no one-way trend). Pre-fill 1h BTC was negative for #1 (-1.21%), #5, #9 (-0.88%): shorts were entered after a BTC dip in 3 losers.
(c) Entry state at fill (tradefeatures.snap), losers mean vs winners mean (n=6 vs 2, no weight): bbz -0.71 vs -0.09; pos24 .37 vs .53; r4 -0.99% vs +0.23%; btc_r24 +0.3% vs +1.4%; rsi 47 vs 53; x_r24 .45 vs .69. #1 and #4/#7 (LTC) entered at pos24 .77-.86, RSI 62-65 (after an up-move) and had adx 24-33; ZEC #2/#3 entered at pos24 .24-.30, bbz -1.25/-0.83 (low in range) - one won, one lost. Not separable at this n.
(d) Regime: all 9 scored down-calm (scan regime flipped down-wild -> down-calm at the 12-12 18:00 UTC scan). R[regimeNow]=down-calm, trend2 "strong down", tide 0. Regime history is per-scan in the ledger only (6-hourly). By regime (Blitz rows 10d): down-wild 42 trades 32W (+1821 paper USD) vs down-calm 13 trades 6W (-366 paper USD) per tradefeatures; real-synced 12-12 18:00 onward: 12 paper-account trades 5W/7L -531 vs 71 before 51W (72%).
(e) Side hit-rate vs predicted: calibration bySide short n=1680 hit .738 pred .645 (all-time-ish); by regime down-calm n=320 hit .606 vs pred .588; journal daily hit vs pred: 12-11 .533/.73, 12-12 .667/.756, 12-13 .867/.758, 12-14 .80/.759. adapt2 short: n=10 market moves hit .749 vs pred .747, marginAdj -0.002, WARNING "last 8 market moves of calls it would take hit 42% vs break-even 67%, avg -1.20%". adapt short: marginAdj +0.014 (n=36, hit .694 vs pred .707). killState: drift predicted .677 vs actual .633 (38 moves), drawdown 3%. regimeOverride short down-calm: live n=22 hit .901 be .609 avg +1.4 (that record is the Arbiter-call record, not the real trades). adapt2 marginAdj AT EACH ENTRY is NOT stored (only the current value).
(f) Funding all tiny (|fr| < 1.5e-4/h; ATOM/ONDO negative = shorts paying slightly). Open interest/liq: oi4 for losers -0.9% vs winners -0.3%; #3 ZEC saw 249,710 short liquidations (vs 4,185 long) in its hold = a short squeeze while it was open; #1 LTC 41.6k short vs 1.5k long; #5 BNB 16.3k vs 0.4k; #6 LTC (-0.61) the opposite (10.1k long vs 1.5k short). Winner #4 LTC also had 25k short liqs. Squeeze flag now: wave=false. Day: 12-13 (Sunday) Blitz 8 trades 3W -324 paper USD; 12-14 so far 1 trade 0W.
Not available: 1m prices for the perp (spot proxy used), adapt2 history per entry, order-book / L2 at entry, per-entry regime history finer than 6h, BTC ticks from the state (5m klines in state exist only for 12 coins, not ZEC/ATOM/ONDO).

## E. Repeats (real closed list, UTC open -> close)
LTC x4 (+ZEC x4, ETC, BNB, ATOM, ONDO = 12 real trades from 12-12 19:34 UTC): #1 L -0.55 (12-12 23:30->02:00) | #4 W +0.51 (08:40->12:05; opened 6.7h after #1 closed, 0.95% ABOVE #1 exit; 2 other trades in between) | #6 L -0.61 (15:28->21:00; 3.4h after the win, entry 0.88% below #4 exit) | #7 +0.04 (21:28->00:00; opened 28 min after the #6 LOSS closed, 0.27% below its exit 40.16).
ZEC (12-12 19:34 +0.09, 22:34 +0.43, then #2 +0.39 (02:34->03:55), #3 -0.60 (04:32->07:00; opened 37 min after #2 won, 0.53% above its exit)). So ZEC was re-shorted only after WINS (3 times in a row), LTC was re-shorted after a loss once within 30 min (#7: result +0.04 / ~flat) and once after 6.7h (#4: win). Previous ZEC loss was 12-10 (-0.26), 2 days earlier. After the #3 ZEC loss (10:00 Nbo) the next trades were ETC (win), LTC (win): different coins.
Selection: Blitz takes the single best graded call each hour (EV rank) one at a time. The current stream (07:00 UTC) is again ZEC (ev .0038, pt .772), LTC (.0037), ALGO; a ZEC SHORT is open since 12-14 07:31 UTC (fill 712.09, target 703.60, stop 740.07, timer 10:00 UTC; paper entry 711.61). No cooldown after a loss on the same coin exists in the record; per-hour candidate lists for the 9 signal hours are not stored (only the winner), so whether other coins ranked close behind is NOT available.
Outcome by coin in the 10-trade window: LTC 4 trades -0.55 +0.51 -0.61 +0.04 = -0.61; ZEC (#2,#3) +0.39 -0.60 = -0.21 (4 ZEC since 12-12 19:34: +0.09 +0.43 +0.39 -0.60 = +0.31); BNB -0.09; ATOM -0.38; ONDO -0.20; ETC +0.29.

## Main session reading (Dec 14, analysis only, nothing built)
1. Every loser was a TIME-LIMIT exit, not a stop: price never moved our way (best 0.05-0.41% vs a ~1.1% target). The odds answer "+2% before the stop"
   with no short clock, but Blitz gives a call only ~2.5-3.5 h after the fill (fill ~90 min after the signal hour, the limit counts from the signal hour).
   The question the odds answer is not the question Blitz trades. Stored be (0.70-0.83) is above prob on winners AND losers, so it does not separate them.
2. Market state: regime flipped down-wild -> down-calm at Dec 12 18:00 UTC; Blitz in down-wild 32/42 won, in down-calm 6/13. The short edge rides on
   the volatility voter (weight 0.84); on losers its push was weak (+0.03 avg, +0.13 without BNB) vs +0.21 on winners.
3. Positioning leaning against a short: lost 43% vs 24% base over 90 days (n=182). Leaned against on 4 of 6 losers. Not significant in down-calm alone (n=35).
4. ZEC #3: a short squeeze during the hold (250k short liquidations vs 4k long). BNB #5: families imply ~0.49 but the call said 0.679 (gap unexplained).
5. Small sample (6 losers); candidates only. Next: test in the Dec 23 accuracy session via the add-on test: (a) odds for Blitz's own question
   (+1.125% within the real hold from the fill), (b) "weak volatility push in calm" and positioning dissent as evidence, (c) the BNB odds gap.
