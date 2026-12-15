# The "examine" rows: are they real warnings? (study, Dec 15)

Read-only study. Nothing in the brain, Blitz or the Arbiter was changed. Script: `rm/dissent_study.py`. Full numbers: `/tmp/dissent/result.json`.

## Bottom line first

- Most of the flagged rows are real in the full pile of 10,573 graded calls (34 days, Nov 10 to Dec 13, falling market only). Positioning-short is the strongest.
- But 96% to 99% of the "disagree" calls are already stopped by the grade bar. Among calls Blitz could actually take, only 8 (positioning), 15 (volatility) and 25 (trend) short calls have a disagreeing group. That is far too few to judge.
- Skipping those calls changes profit per day by about +0.2 points, -0.1 or less, and the sign flips between the two halves. It does not clear your rule (a filter must make more per day).
- No row earns USE. Recommended next step is at the bottom.

I reproduced the dashboard exactly (10,573 calls; positioning short 183; trend long 1,522; volatility short 1,608) before going on. The dashboard flags 6 rows, which are exactly the ones you listed.

## Per row

Loss rate = how often the +2% call hit its stop. "Others" = the same side's other calls. Interval = 90% range of the gap, resampled by whole days (calls on one day lose together).

| Row | Cases / days | Loses when it disagrees | Others | Gap (90% range) | 1st half / 2nd half gap | Calm-down only | Gets worse with stronger dissent? | Gap with same confidence |
|---|---|---|---|---|---|---|---|---|
| positioning short | 183 / 34 | 43.7% | 25.0% | +18.8 pts (+10.7 to +26.5) | +22 / +15 (both clear) | +9 (36 cases) | Not testable: 181 of 183 are the weakest bucket | +17.6 (clear) |
| volatility short | 1,608 / 34 | 29.5% | 23.9% | +5.7 (+2.0 to +9.4) | +7.8 / +3.6 (2nd not clear) | +8.8 (283) | Yes, mildly: +3.5, +5.6, +6.3 | +11.1 (clear) |
| trend short | 1,951 / 34 | 29.3% | 23.4% | +5.9 (0.0 to +12.4) | +8.2 / +3.4 (2nd not clear) | +2.8 (not clear) | No, backwards: +9.4, +7.4, +2.8 | +4.8 (not clear) |
| trend long | 1,522 / 34 | 56.4% | 44.0% | +12.4 (+2.9 to +20.8) | +21 / +10 | +17 | Yes: +10, +11, +22 | +12.7 (clear) |
| volatility long | 1,502 / 34 | 52.8% | 45.5% | +7.3 (+0.7 to +13.4) | +5.9 / +9.6 | +12 | Yes, from +0 to +10 | +9.5 (clear) |
| leverage long | 240 / 24 | 59.2% | 47.0% | +12.2 (+5.1 to +21.8) | +9 / only 17 cases left | +39 (44 cases) | No | +9.5 (clear) |

"Gap with same confidence" compares each disagreeing call with other calls that had the same stated win chance, so it is not just "weaker calls lose more".

## What the grade bar already does (the part that matters for Blitz)

Decision set = calls the Arbiter graded A or B at the time (grade stored in the ledger). Shorts: 463 calls (about 14 a day). Longs: only 27.

| Row | Disagree cases | Already blocked by grade bar | Left in decision set | Loss with vs without (in the decision set) |
|---|---|---|---|---|
| positioning short | 183 | 95.6% | 8 | 12.5% vs 25.1% (the opposite way) |
| volatility short | 1,608 | 99.1% | 15 | 46.7% vs 24.1% (range crosses zero) |
| trend short | 1,951 | 98.7% | 25 | 36.0% vs 24.2% (range crosses zero) |
| trend / volatility / leverage long | | 99.8% to 100% | 0 to 3 | nothing to test |

The grade bar is already doing this job. The warnings mostly describe calls that never reach Blitz.

## Money test in the decision set (shorts, skip calls where the group disagrees)

Costs: config.FEE 0.25% per round trip. "Points per day" = return per call in % of position, added up per day (not dollars). Rule fixed in advance, no tuning.

| Rule | Calls/day before to after | Win rate | Avg per call | Points/day all | 1st half | 2nd half | Down-calm only |
|---|---|---|---|---|---|---|---|
| skip if positioning disagrees | 20.1 to 19.8 | 75.2% to 75.4% | +0.417 to +0.407 | 8.39 to 8.04 | 4.38 to 4.44 | 12.07 to 11.34 | no change |
| skip if volatility disagrees | 20.1 to 19.5 | | +0.417 to +0.440 | 8.39 to 8.57 | 4.38 to 4.36 | 12.07 to 12.44 | 2.74 to 2.72 |
| skip if trend disagrees | 20.1 to 19.0 | | +0.417 to +0.446 | 8.39 to 8.49 | 4.38 to 4.98 | 12.07 to 11.71 | 2.74 to 2.70 |
| skip if ANY of the three | 20.1 to 18.0 | 75.2% to 76.4% | +0.417 to +0.462 | 8.39 to 8.33 | 4.38 to 5.03 | 12.07 to 11.35 | 2.74 to 2.68 |

Second view, closer to how Blitz works (one best call per scan, a skipped call is replaced by the next best): volatility changes nothing at all; trend makes it worse (0.61 to 0.28 points/day; second half goes negative); the combined rule is worse (0.61 to 0.46); positioning slightly better only because of one swap in the first half. Scans are every 6 hours, so these are small counts (59 picks).

Blitz's own 87 closed trades (today's weights): volatility disagreed on 4 (1 won, -$160), positioning on 1, trend on 2. Too few to say anything.

Combined rule: the three flags do not fire on the same calls much (overlap correlation: volatility with trend 0.25, positioning with the others 0.10 to 0.12; inside the decision set about 0). 102 shorts have all three disagreeing. In the decision set the combined rule skips 48 calls (10%), and it fails your rule: points per day 8.39 to 8.33, up in the first half, down in the second.

## Verdicts

- positioning short: WATCH. Real and strong (+19 pts, both halves, survives the same-confidence check), but 96% already blocked, and the 8 that pass actually lost less. No money to add.
- volatility short: WATCH. Real (+5.7 pts, grows with strength, holds in down-calm), only 15 decision-set cases, money about +0.2 points/day with the first half flat. Best of the lot, still not enough cases.
- trend short: NOISE for use. Barely clear overall, second half not clear, gets weaker as dissent gets stronger, skipping hurts in the replacement view.
- trend long: WATCH. Real and graded strongly, but longs are not traded and only 3 calls are in the decision set.
- volatility long: WATCH. Same reason.
- leverage long: WATCH, weakest. Mostly the first 24 days only (17 cases in the second half), no dose effect.
- Combined skip (positioning or volatility or trend): NOISE. Fails the more-per-day rule.

The unflagged rows for contrast (all short unless noted): flow +2.5 pts (not clear), realmoney -9.0 (fewer losses, 42 cases), mood -4.0 (not clear; its 83 decision-set cases lose only 7% vs 29%, so mood disagreeing may be a GOOD sign), similar -2.2, flow long -1.7, realmoney long +1.8, invented long +2.9 (none clear), similar long -5.5 (disagreeing calls lose less, clear).

## Honest limits

90 days is really 34 days of graded calls with factor data, one falling market (down-calm and down-wild only). Grade is the one stored in the ledger, which is close to but not exactly Blitz's live pick (the plain rule "familiar, 2+ for, at most 2 against, at or above the B bar" matches only 127 of the 490 graded calls, because the live Arbiter uses recalibrated odds). Weights are today's, applied to older calls.

## One recommended next step

Do not add anything now. Re-run this same study (nothing to build) in about three weeks, when the decision set has roughly 3 times the cases, and look only at volatility short. If its decision-set gap stays above +15 points with at least 40 cases and the skip adds points per day in both halves, send it through the usual path: add-on test, your Approve, Monday release, Opus review (it changes Blitz entries).
