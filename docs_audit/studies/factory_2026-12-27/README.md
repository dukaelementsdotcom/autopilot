# THE FACTORY: new kinds of moments, one recipe (Dec 27 2026, Opus 5.6; owner: "combine 5 or 6 strategies ... challenge yourself")
Written before any result. Goal: strategies two, three, ... for the team, as good as the Sheriff and winning on other days. The recipe that worked: a rare moment on EVERY coin -> who holds the coin -> a learner chooses long, short or nothing -> always with the shield of ten.
**Moments** (first hour in 48 h, coin traded $20M or more in 24 h, 72 h old; none of them needs a large price move, so they are not the Sheriff's):
1. LOADED: open positions (in coins) up 20% or more in 24 h while the price moved less than 5%. Somebody builds up and the crowd has not noticed.
2. EMPTIED: open positions down 20% or more in 24 h while the price moved less than 5%. The hands have changed or left without a noise.
3. CROWD TURN: the long/short ratio of all accounts changed by 35% or more (up or down) in 24 h while the price moved less than 5%.
4. SPLIT: the largest traders and the crowd moved apart: log(top positions / all accounts) changed by 0.40 or more in 24 h, price less than 5%.
Same readings (44), same learner, same six trades, shield, tolls and 0.35% costs as the Sheriff (deep.py / shield.py). Walk-forward by quarter.
LEARN: 2023-2024 decide which moments live (week t 2 or more at the learner's 1% bar, eight places, at least 1 trade a week) and nothing else is chosen. JUDGE once: 2025 - Nov 2026, Holm over the survivors. PASS = after costs +0.5% or more a trade, Holm p < 0.05, both years above zero, AND its weeks correlate less than 0.4 with the Sheriff's. A pass earns a paper lane and a place in the team. 2025-26 was used for the Sheriff, never for these moments (the open-interest panel of 2025-26 was used on Dec 24 for other rules).

## Round 1 (learn.out.txt): none of the four passes the learning years (week t -1.3 to +0.7). 2025-26 stays closed for them. Lesson: positions alone, without a violent price move, say almost nothing.
## Round 2 (written before its result): stay where something violent happened, or look for the extremes over all coins at once
5. SECOND DAY: exactly 24 hours after a jump of 15% or more (the Sheriff's moments). The first trade is over; who holds the coin NOW? New readings, new decision. The jump itself is told to the learner as "step".
6. TOLL SHOCK: the first hour in 48 in which holding the coin costs or pays 0.30% or more in 24 hours of funding (either side), whatever the price did. One side is paying dearly and will not do so for long.
7. THE DRAFT: every day at 00:00 and 12:00 UTC the learner reads EVERY live coin ($20M a day) and may take the surest ones; no moment at all, only the extremes of the whole market (one seed instead of three, for time).
Same readings, same six trades, same bars and rules as round 1.

## Round 2 on the learning years (learn2.out.txt): SECOND DAY +0.36%, week t 1.9 (short of 2: out). TOLL SHOCK nothing. THE DRAFT +0.68%, week t 2.8, 11.4 trades a week, both years above zero, correlation of its weeks with the Sheriff's 0.06: the only survivor.
FROZEN before 2025-26 was opened: THE DRAFT exactly as written: 00:00 and 12:00 UTC, every live coin, learner re-taught every quarter on all drafts before, one seed, 1% bar, eight places, shield, 0.35% costs. One survivor, so no Holm. Reported beside it: the 0.5% bar; a placebo (results shuffled among the coins of the same draft: the market stays, the choice of the coin is lost); one account together with the Sheriff.

## JUDGE, opened once (judge.out.txt): THE DRAFT PASSES
2025 to Nov 2026, 1% bar as frozen: 425 trades, 4.3 a week, won 56%, +1.05% a trade after 0.35% costs, week t 2.6, p 0.006; 2025 +0.72%, 2026 +1.60%. Shuffling the coin inside the same draft: +0.04, -0.48, -0.05%. Correlation of its weeks with the Sheriff's: 0.0.
The 0.5% bar (reported beside, NOT the frozen rule): 2,480 trades, 24.8 a week on 5.9 days a week, +0.70%, week t 4.2.
Weak spots: nearly all of it comes from the shorts (long +0.09%); one seed; costs are assumed, not measured. One account with the Sheriff, 10x, eight places each: +13.1% a month, deepest fall 31% (this account sum is a past test, not a forecast).

## INDEPENDENT REVIEW (Opus 5.6, Dec 27): the signal is real, WEAKER THAN CLAIMED. Corrections to the section above
- The judge silently stopped on Sep 30 2026 (date_range drops the last, unfinished quarter): "to Nov 2026" above is WRONG. October and November, scored afterwards with six seeds: 0.5% bar -0.44% a trade, 1% bar +0.17% (both within noise).
- The one seed was a lucky one. Six seeds, October and November included: 1% bar +0.81% on average (averaged into one learner +0.62%, week t 1.5: NOT proven); 0.5% bar +0.57% (averaged +0.60%, week t 3.5).
- No look-ahead; all 2,905 trades recomputed from raw files, all equal. Without the best 5 coins, weeks or month the 0.5% bar keeps +0.54 to +0.60%. With 0.8% costs +0.25%. Entered one hour later +0.42%: speed matters.
- The learner never sees the coin's own 24-hour move (stored as 0; "rel24" is minus the market's move). No leak; the lane must copy it.
- The account sum with the Sheriff was 60% margin in all (16 places); at 30% margin in all: +6.6% a month, deepest fall 16%, before October and November.
- Reviewer's own expectation after real fills: 0.5% bar about +0.3% a trade (0 to +0.5), 1% bar about +0.45% (-0.2 to +0.9).
DECISION: the 0.5% bar goes on paper, five seeds averaged, entered within minutes, the 1% calls marked inside the same lane.

## THE LIVE LANE (rm/draft.py, branch "draft"), checked before it started (live_twin.out.txt)
Only readings the lane can have (without order size, age and tolls), five seeds averaged, January 2025 to November 2026: 0.5% bar 2,455 trades, 24.6 a week on 6.1 days, won 52%, +0.62% a trade, week t 3.6 (October and November alone +0.07%); 1% bar +1.12%, week t 2.5. One account, 30% margin in all, 10x: +11.8% a month, deepest fall 41%; 5x: +6.0%, 22%. These years had already been seen once, so this is a check of the lane, not new proof.
A real draft on live data took 43 seconds, all 37 readings present (Dec 27).
