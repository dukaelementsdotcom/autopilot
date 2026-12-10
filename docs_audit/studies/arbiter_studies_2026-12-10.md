# Arbiter studies, Dec 10 2026 (ideas 3, 4, 6 of the ideas doc)

Data: every scored Arbiter call, Nov 9 - Dec 10 2026 (live ledger + archive/ledger.jsonl.gz): 8,662 calls with the main Arbiter,
fast-learner and slow-learner odds; outcome = +2% target before the stop within 48h. Intervals: 90%, bootstrapped by day (calls on
the same day move together). One mostly falling month: every result below is about shorts in a falling market.

## Idea 6, a jury of three judges: no
- The 86 short calls the main Arbiter would trade hit the target first 94% of the time (+1.55% a call); all short calls 77%.
- On all 86 the other two judges agreed: there is never a split to act on, so a jury changes nothing.
- Over all short calls, agreement did not rank outcomes: 3 of 3 above break-even 79.7%, 0 of 3 79.6% (the falling market lifted
  everything).

## Idea 3, a model of when the Arbiter is wrong: not inside a day; maybe across days
- Trained on the first 14 days, tested on the last 14. Ranking coins within the same day (0.5 = no skill): Arbiter's own odds
  0.53 (shorts), error model 0.51. No help choosing between coins.
- Across days it separated good and bad days for shorts (vetoed quarter +0.23% a call vs kept +0.68%): a market-climate signal,
  14 test days, unproven. Longs: no edge either way.

## Idea 4, targets from the options market: no; volatility-sized targets: promising
Replay of 2,406 short calls (23 coins with hourly OKX prices), same stop, 48h, full exit at the target, 0.25% cost, no leverage:

| target | all short calls | calls the Arbiter would trade (47) |
|---|---|---|
| fixed +2% (the Arbiter) | +0.37% | +1.37% |
| fixed +1.1% (Blitz) | +0.16% | +0.74% |
| 1.0 x options-implied daily move | +0.62% | +2.33% |
| 1.0 x the coin's own daily move (past week) | +0.67% | +2.50% |
| 1.5 x the coin's own daily move | +0.94% | +3.02% |

- The options market adds nothing over the coin's own recent volatility.
- Volatility-sized targets beat fixed ones in this month; Blitz's +1.1% was the weakest. Bigger targets pay in trends and cost in
  chop: a falling month cannot tell which. Racing as contestant "vol-target" (1.0x the daily move, the Arbiter's own half-and-trail exits).

## Idea 2 (separate file): maker entries save nothing (maker_entry_2026-12-10.md)
## Idea 1: complete. After the entry hour, 61 of 62 stop/target exits are already booked minute by minute by the own server; the
entry hour was the only hole and was fixed this morning.
