# TIMING: quick trades inside the day (Dec 24 2026, Opus 5.6). Written BEFORE any result was read
Owner: "it's all about timing ... quick entry exit trades ... sessions, how they interact ... a new supply and demand concept, a Camarilla type you create ... no settling for less than 1% and less than 10x ... what's fixed is the 30% ... we are trading 50+ coins so one of them will always have it."

Data: 51 coins of config.COINS, 5-minute bars with aggressive buying, open positions, order-book depth, Dec 2022 to Dec 23 2026. Sessions (UTC): ASIA 00-07, LONDON 07-13, NEW YORK 13-21, LATE 21-24.

1. **REGRET WALLS** (own supply and demand). A level matters because of people, not because price once turned there. Positions opened in the last 3 days (open interest rose in that bar), by the side that was in a hurry (aggressive buying or selling), are kept with their price. Buyers now under water want out at break-even: their entry prices are a wall ABOVE the market. Trapped sellers are a floor BELOW it. Wall = the 0.25% price step with the most trapped positions within 0.7% to 4%. First touch: fade it. If price stands beyond it for 30 minutes the wall is eaten: go with the break.
2. **BREATH LINES** (own Camarilla). Each coin breathes a certain distance from the open of each session. Expected breath = its middle distance over the last 20 same sessions x square root of (how wild the previous session was against its own normal). Lines at 1.5 and at 2.5 breaths. Touching 1.5: out of breath, fade. Reaching 2.5: something else is breathing, go with it.
3. **INHERITANCE**. A session leaves its crowd's average price to the next one. First return to the previous session's average price during the new session: the old crowd defends it, trade away from it.
4. **THE OVERRULED SESSION**. Asia went one way, London clearly the other (each at least 0.7 of a normal session move). At 13:00 Asia's crowd is trapped: New York finishes the job in London's direction. Same at 07:00 for Late/New York against Asia.
5. **THE CHOSEN ONE**. In the first 30 minutes of a session one of the 50 coins gets the crowd: the largest volume against its own normal for these 30 minutes, with its own move against the choir. One coin per session. Follow or fade: decided on the explore years.
6. **JAM + TIMING**. The coin is jammed (shorts losing, narrow door, strength 2 or more). WHEN to buy: at once, on a 1% dip from the 2-hour high, or on a new 4-hour high.
7. **THE CONDUCTOR**. All these readings, plus time of day, go to one learner (gradient-boosted trees) that must say every 30 minutes for every coin: will it make +1.5% before -1.5% within 8 hours, long or short? Then only its strongest calls of the day are traded.

## Test
- Entry at the open of the bar AFTER the signal (0.05% fee + 0.02% slippage); target by limit order (0.02% fee), stop and time exit by market (0.05% + 0.02%). If target and stop fall into one bar the stop counts.
- First look per concept: average move the right way after 1, 4 and 8 h before costs. Less than 0.15% = dropped. The rest gets three exits only: +1.5/-1.0, +1/-2, +3/-1.5 (%), 8 h limit.
- EXPLORE 2023-2024. Freeze, commit, open 2025 to Dec 23 2026 ONCE. The Conductor trains on 2023, is tuned on 2024, frozen, judged on 2025-2026 (retrained every 3 months on the past only).
- PASS = Holm over all judged, one-sided p <= 5% on weekly sums, 2026 above zero.

## Explore results of concepts 1-6 (2023-2024)
Regret walls, overruled session, inheritance: no usable move. Breath lines: a coin beyond its line returns within the hour, more the further it went (2 breaths +12 bp, 3 +34, 4 +66, 6 +154, first hour, next-open entry), gone 15 minutes later; but as trades with a target it loses its edge (net about 0), because the losses sit in the days when the whole market falls. A first table with "limit on the line" was wrong (it could count prices of the touch bar from before the touch) and is withdrawn. Jam with intraday timing: +22 bp after 4 h, a fixed 1-3% exit earns nothing after costs.
None of 1-6 is frozen as a trade. They go into the Conductor as readings.

## THE CONDUCTOR, explore (cond_explore.out.txt, cond_wf.out.txt)
Trained on 2023 only, 2024 unseen: the more selective, the better, for all three exits; +3%/-3% within 8 h is the best. Walked forward by quarters with a bar made of past scores only, 2024: see cond_wf.out.txt.
## FROZEN (committed before 2025 was opened by this learner)
59 readings (cond.table), LightGBM with the settings P, 300 trees, mean of 3 seeds, target = long result minus short result of a +3%/-3%/8 h trade after costs, a new model each quarter trained on everything before it. A call = |score| at or above a percentile of all scores of the last 90 days. One coin at most once per 8 h, strongest first, at most 3 open.
- CONDUCTOR: the 1% strongest. - CONDUCTOR SHARP: the 0.1% strongest.
Judge Jan 1 2025 to Dec 23 2026, once, Holm over 2, pass rule as above (weekly sums, one-sided 5%, 2026 above zero). Shown as well, not judged: 10 open, entries 5 minutes later with 0.05% worse prices, longs and shorts apart.

## JUDGE (cond_judge.out.txt, once): CONDUCTOR +0.237% a trade, 780 trades, 2025 +0.38%, 2026 +0.11%, p 0.037, Holm 0.075: just misses. SHARP -0.46%: fails.
Fills 5 minutes later and 0.05% worse: +0.11%. Nov and Dec 2026 negative.
## LIVE VERSION (cond_live.out.txt, chosen on 2024 only): 44 readings from price, volume and aggressive buying (no open positions, no depth), the 2% strongest calls, at most 3 open. 2024: 989 trades, +0.34%. Its look at 2025-2026 (cond_b.out.txt) is information, not a judgement: the years were already opened for its big brother.

Look at the live version on 2025-2026 (cond_b.out.txt): -0.05% (top 2%) and +0.01% (top 1%) a trade: NOTHING. The skill of the Conductor sits in open positions and order-book depth; without them it must not be built.
