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

# WHY IT LOSES (autopsy.out.txt, 2024 only)
50 of 131 trading days lost. The worst days are one wrong opinion repeated: Aug 5 (32 longs into a 19% swing), Mar 19 (18 longs), Jul 5 (12), Apr 12 (9), Jul 15-16 and Nov 13 the same on the short side. Losers go against the trade from the first 15 minutes (median -0.16%, -0.38% after an hour; winners +0.14%, +0.53%). New York, Asia and late hours earn a quarter of what London earns; a coin in a frenzy (volume far above its habit) is worse.
Remedies, all tried on 2024, then ONE set is frozen and looked at on Jul 2024 - Dec 2026 calls of the quarterly models from 2025 on:
R1 ONE STRIKE: after a stop, no new trade in that direction for 8 h (or the rest of the day). R2 BAIL OUT: leave after 60 minutes if the trade is 1% or more against us. R3 NO FRENZY: skip a coin whose last half hour was more than e^1 = 2.7 times its habit. R4 at most 2 open in one direction.

Remedies on 2024 (remedy.out.txt): R1 (8 h) + R3 together: +0.505% a trade (was +0.378%), 60% won, deepest fall 66% instead of 94%. FROZEN as the remedy set. R2, R4 and the 24 h version are not used.

# THE SILENT DAYS (written before it was run)
The Conductor's bar is only passed on wild days. For the other days a SPECIALIST: trained only on hours when the market is no wilder than usual (24 h movement of the middle coin at most its 7-day normal), a trade = +1.5%/-1.5% or +1%/-2% within 8 h, target = result, walked forward by quarters, bar = the strongest calls of the last 14 days so that it finds something nearly every day. Two forms: A learns the whole result; B learns only which coin does better than the average coin at that moment (choice of coin, not of market). Also C: the Conductor itself with a 5-day bar on the silent days. Judged on 2024 days WITHOUT a Conductor trade: at least +0.10% a trade and t above 1.5, or it is dropped.

Result (calm.out.txt): passed the bar on 2024: C with the 0.3% strongest (129 trades on 43 silent days, +0.74%, t 2.0) and A with +1%/-2% and the 0.3% strongest (140 trades on 48 silent days, +0.23%, t 1.6). B (choice of coin) is worthless.
## THE CREW, FROZEN (one look at Jan 2025 - Dec 23 2026)
Seat 1: Conductor, 90-day bar, 1% strongest, remedies R1 (8 h) + R3. Seat 2: the same learner with a 5-day bar, 0.3% strongest, same remedies. Seat 3: calm specialist A, +1%/-2%, 0.3% strongest of 14 days, R1. In the study seats 2 and 3 only traded on days without seat 1; live nobody knows that at breakfast, so here they trade whenever their bar is passed and no other seat holds the coin. One shared account, at most 3 open, 30% margin, 10x.
Pass: the crew's average trade above 0 with one-sided p <= 5% by week, and 2026 above 0. The years were opened for the Conductor before, the remedies and seats 2 and 3 are new.
Also counted: on how many days there is at least one trade, with and without the Jammed Door.

# RESULT OF THE CREW (crew.out.txt, crew_why.out.txt, cover.out.txt), Jan 2025 - Dec 23 2026
- 1,311 trades, 57% won, +0.156% a trade after costs (2025 +0.19%, 2026 +0.12%), p 0.044 by week: passes the written bar BY A HAIR. Read it as "near", because: these years had already been opened for seat 1; entered 5 minutes late it is +0.105% (t 1.15); the best 10 days carry 168 of the 205 points; November and December 2026 lost 62 points.
- $500 at 30% margin and 10x, up to 3 open: $12,412 with a 92% fall on the way; entered 5 minutes late $1,743 with a 96% fall.
- Days with a trade: seat 1 alone 176, crew 347, crew plus Jammed Door 529 of 722 (73%). NOT daily.
- The remedies: worst day -21% -> -16%, but losing days 44% -> 47% and the average trade +0.24% -> +0.26%. The lesson of 2024 did NOT cure the losing days.
- Why the 12 worst days lost: 6 of 12 had five or more shorts and no more than one long, sold into a rebound, with 4 to 7 stops. Up to 3 trades open together are hit together, so ONE STRIKE comes too late. Longs earn +0.05%, shorts +0.20%.
- calm.py, seats 2 and 3 were each the best of several forms tried on 2024 (10 forms).
- A script error after the first look (printing only) was repaired; no rule was changed.

# DAILY BY CONSTRUCTION (written before it was run)
Why the Conductor is silent on most days: its ruler is fixed. A coin that moves 2% a day cannot reach 3%, so all calls fall on wild days.
- THE RUBBER RULER: target = 0.8 x what this coin has moved in a typical 8 h over the last 24 h, never below 1%, never above 6%. The learner learns the result measured in targets, so a quiet day and a wild day speak the same language. Stop = 1 target (form a) or 2 targets (form b).
- THE DEADLINE (the marriage problem of mathematics: when to stop looking): each half hour the best call of the 51 coins is compared with the best call that usually still comes before the deadline (median of the last 30 days, same clock time). As good or better: take it. The bar falls by itself towards the end, so there is always one trade. One a day (deadline midnight UTC) or one per 8-hour shift (three a day).
- EVERY result here enters 5 minutes AFTER the call, so nothing depends on a perfect fill.
Also tried with the deadline: the old Conductor score, and the mean rank of old and new. Explore 2024. The best form (by weekly t, at least 330 days traded) is frozen and looked at once on 2025-2026.

2024 (daily.out.txt): the deadline gives a trade on 365 of 365 days. Best of 18 forms: OLD Conductor score picks the coin and side, deadline once a day, elastic target with an equal stop (form a): 365 trades, 58% won, +0.385% a trade after costs entered 5 minutes late, weekly t 2.2, $500 -> $9,504 at 30% x 10 with a 73% fall. Three a day earns nothing.
FROZEN as DAILY ONE. One look at Jan 2025 - Dec 23 2026. Pass: average above 0 with one-sided weekly p <= 5%, both years above 0. (These years were opened before for the same score; the deadline and the ruler are new.) Printed beside it for information only: the same with the fixed 3%/3%.

RESULT of DAILY ONE on 2025-2026 (daily_judge.out.txt): 721 trades on 721 days, 49% won, -0.011% a trade: NOTHING. Forcing a trade on every day from the same 51 coins removes the edge. Dropped.

# MORE COINS INSTEAD OF WEAKER TRADES: THE WIDE DOOR (written before any of these coins was loaded)
The Jammed Door (concepts_2026-12-24) had its threshold and side chosen after both halves of its 51 coins were seen. 535 other Binance perpetuals had $20 million or more a day at some time in 2025-2026 (wide_pick.py, liquidity as known at the time). Nobody ever looked at the door on them: a truly unseen exam, and three times the chances per day.
Rule UNCHANGED: longs only, enter when the score is 2 or more, leave when it is below 1, looked at every 8 h, at most 3 days, traded 5 minutes after the reading. Share, metal, oil, index and dollar contracts are left out (crypto only). Cost 0.25% a round trip (smaller coins), 0.14% beside it. January 2025 to November 2026.
PASS: mean above 0 with one-sided weekly p <= 5% AND better than the average live new coin over the same hours AND both years above 0. Coins are loaded in random order (seed 1); if time runs out the coins loaded so far are the sample.

RESULT of THE WIDE DOOR (wide_judge.out.txt; loader checked against the original scores, largest difference 0.000006): 2,122 trades on 445 unseen coins, -0.10% a trade after 0.25% (+0.01% after 0.14%), p 0.55, 2026 -0.59%. FAILED. The Jammed Door's record on the first 51 coins does not carry over. Its paper race goes on as registered, but nothing is built on it.

# THE WIDE CONDUCTOR (written before it was run)
Same learner, same 59 readings, same quarterly models trained ONLY on the original 51 coins; "the market" stays the middle of the original 51. New: it may also call the 488 unseen crypto coins while they trade $20 million a day. Entry 5 minutes after the call. Costs: as before plus 0.10% a trade on the new coins.
W1: calls above the same bar (1% strongest of the original coins, last 90 days), at most 3 open, a coin once per 8 h, +3%/-3%/8 h, all 539 coins together.
W2: DEADLINE one a day over all 539 coins, same trade.
Also shown: W1 on the unseen coins alone (the clean exam of the learner itself).
January 2025 to November 2026. PASS: mean above 0 with Holm-corrected one-sided weekly p <= 5% over W1 and W2, both years above 0.

RESULT of THE WIDE CONDUCTOR (wide_cond_judge.out.txt; W2 starts Feb 1 2025 because the deadline needs 31 days of scores): FAILED. W1 -0.10% a trade (1,381 trades, 289 of 699 days, p 0.82); W2, one a day, -0.28% (668 of 668 days, t -2.7); the 488 unseen coins alone -0.12% with 3 open and -0.01% on all 7,226 calls (roughly +0.2% before costs, 2026 much less). The original 51 coins alone, 5 minutes late: +0.23% (171 days, 2026 only +0.06%). The learner's skill does not carry over to other coins, so its result on the 51 is weaker evidence than it looked, and the CREW built on it should not get a paper lane.
What four daily attempts have in common (Daily One, W2, three a day, Wide Door): the more days are forced, the closer to minus the costs.
