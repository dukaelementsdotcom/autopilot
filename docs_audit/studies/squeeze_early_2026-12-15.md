# Squeeze early-warning study, Dec 15 2026 (test only, nothing live changed)

**Verdict: neither fix passed the rule we set before looking. Nothing was implemented.**
Fix 1 (see the wave building, gate) = FAIL on the strict rule, and really too few separate episodes (3). Fix 2 (get out when a wave starts) = FAIL (it lost in the first half of the period).

## What was tested
- Fix 1: at the moment Blitz would open a short (signal hour + 1h10m), measure short liquidations over the last 3 hours from the 5-minute record. If it is 4x normal or more with 75% or more shorts (the same rule as the hourly guard, not tuned), skip the short.
- Fix 2: while a short is open, check every 5 minutes with the same measure. If a wave is on, close the short at that bar's close (plus the 0.25% fee).
- Pre-set second version, tested once, not tuned: "building" = 2.5x and 60% shorts.
- Pass rule, set before looking: per-day gain above 0 overall AND in both halves of the period AND the calls hit by the fix lose on average without it. Under 10 calls hit = NOT ENOUGH CASES. A fix must pass on all graded A/B calls AND in the one-trade-at-a-time Blitz simulation.
- Data: 530 A/B short calls, Nov 12 to Dec 15 (34 days), 66 look times. 5-minute prices from Binance spot. Blitz rules: +1.125% target, the call's own stop, hold limit from the session, fee 0.25%. All returns below are price moves after fee (the account moves about 6 times as much: 20x on 30% margin).
- The wave measure is on about 8% of the time (31 episodes).

## Numbers (per day = price % per day, after fee)
| Test | Calls hit (separate looks) | Hit calls, avg without fix | Gain per day: all / 1st half / 2nd half | Trades per day before > after |
|---|---|---|---|---|
| Fix 1 gate, all A/B calls | 12 (3) | -0.46% (7 won, 5 lost) | +0.16% / 0.00% / +0.33% | 15.6 > 15.2 |
| Fix 1 gate, Blitz stream | 2 (2) | +0.87% (both were winners) | -0.05% / 0.00% / -0.10% | 1.88 > 1.82 |
| Fix 2 exit, all A/B calls | 35 (8) | -1.41% (8 won, 27 lost) | +0.13% / -0.35% / +0.61% | 15.6 > 15.6 |
| Fix 2 exit, Blitz stream | 6 (6) | -0.81% | -0.05% / 0.00% / -0.10% | 1.88 > 1.91 |
| Both, all A/B calls | 35 (8) | -1.41% | +0.20% / -0.35% / +0.75% | 15.6 > 15.2 |
| Both, Blitz stream | 6 (6) | -0.81% | -0.04% / 0.00% / -0.08% | 1.88 > 1.82 |

- The 90% day-block interval of the per-day gain includes zero in every row (for example Fix 2, all calls: -0.57% to +0.93%; Fix 1: -0.36% to +0.85%). So none of this is proven.
- Fix 1's 12 calls come from only 3 moments (Dec 4 and Dec 6 where all 7 blocked calls were winners, Dec 9 where all 5 were losers). There were no blocked calls in the first half at all.
- Fix 2: the gain comes mostly from two episodes (Nov 29 and Dec 9). Others lost: exiting early on Dec 4 and Dec 6 turned winners into small losers, and Nov 16 lost 5.9 points over 2 calls.
- In the Blitz stream the fixes hit very few trades (2 and 6) and the stream got slightly worse, so the stream does not confirm either fix.
- "Building" version (2.5x / 60%, tested once): Fix 1 gate hits 19 calls (5 moments), gain +0.43% a day (first half 0.00%, second +0.86%), stream hits 4, +0.10% a day. Fix 2 exit hits 86 calls (15 moments, avg -1.18% without), gain +0.72% a day but -0.31% in the first half; stream hits 11, +0.11% a day, first half 0.00%. Most promising but it fails the rule (first half not above zero) and was not tuned. A candidate to re-test on fresh data.

## Blitz's real trades (30 real shorts Dec 9 to Dec 15, re-run from their real fill minute)
- Fix 1 would have blocked 2: SUI (would have lost 2.45% price) and ETC (would have won 0.88%). Net saved 1.57 points of price. Fix 2 would have exited 3 (SUI, ETC early with a smaller win, ZEC about the same). Only 2 to 3 cases = NOT ENOUGH CASES.

## Dec 15 replay
- **SUI (filled 10:11):** at the entry minute the wave was 6.3x with 81% shorts, so Fix 1 blocks it (zero loss instead of about -2.2% price, -289.7 USDT real). Fix 2 alone would close at 10:20 for about -0.34% instead of about -2.45% held (the real was -2.2%).
- **1000SHIB (filled 07:13):** at entry the wave was only 1.2x with 11% shorts. Fix 1 does not block it. Fix 2 (4x/75%) never fires before its 10:00 limit, so the loss stays (about -1.2%, real -1.26%). The building version would exit at 09:45 at -1.54%, slightly worse. These losses cannot be prevented with this idea.
- The 5-minute view sees the SUI wave about 1 hour earlier than the hourly guard (wave on from about 10:05 vs only known from 11:00). Real, but one case.

## Honest limits
- Few separate waves in 34 days (the 12 and 35 calls are clusters of the same few moments). Decision set has only 66 look times, so the one-at-a-time stream is thin (64 trades).
- 5-minute liquidation record covers 50 coins, the hourly one about 777, so multiples are against its own normal. Prices are spot (1000SHIB uses SHIB). A bar that touches both stop and target counts as a loss. Entry price is the open of the 5-minute bar, not the real fill.
- The sums over every call (the "all calls" rows) count the same market move many times; the stream is the realistic view.

## Next step
Nothing to release. Re-run `python3 -c "from rm import squeeze_study as S; S.main()"` after 3 to 4 more weeks of 5-minute data (needs /tmp/sq inputs from the state branch). Files: rm/squeeze_study.py, rm/test_squeeze_study.py, /tmp/sq/result.json.
