# Flash checker study, re-run 2026-12-21 with the new days (offline, nothing live changed)

**Verdict: NOT PROVEN.** On days the model had never seen, taking every Blitz-eligible call made -0.52% of price per day; with the checker skipping calls it made -0.84% per day. The mean per-day gain is -0.32% (90% interval -1.67% to +0.84%), better in 3 of 7 test blocks.

## What was tested
A second opinion on the short calls Blitz would take. For every call it asks: will this really pay under Blitz's own rules (+1.125% price = +22.5% on the margin at 20x, the call's own stop, the session hold limit, entry about 30 min after the signal hour closes, cost 0.25%)? It can only skip a call, never change its size. Win = target touched first; a 5-minute bar touching both target and stop counts as a loss; otherwise the trade is closed at the hold limit.

## Data and sample
- Calls: 6574 short and 6574 long calls (longs are blocked, not used). Familiar shorts used for training: 5240 (42 days, Nov 9 to Dec 14). Coins with no price data (skipped): 1000PEPE, 1000SHIB.
- Decision set (the calls Blitz could take; my proxy: familiar, 2+ groups for, at most 2 against, odds at or above break-even): 856 calls. The ledger only holds a look about every 6 hours, so this is roughly 20 calls a day, many of them the same market move. The exact A/B grade is recorded for only 127 calls, too few to test, so the wider proxy was used.
- Take-everything on the decision set: win rate 55%, average +0.04% per call after costs. The stop is about 3 times wider than the target, so about 8 wins in 10 are needed just to break even.
- Label check against Blitz's real closed trades: I re-labelled 127 of the 128 real shorts (same time, coin and stop); my label agrees with the real outcome (target hit or not) on 110 (87%). The misses are mostly real targets that spot prices show as not reached (futures vs spot, real fill time); the label is slightly harsher than reality. Only 31 of those trades sit in the ledger set (the ledger is sparser than Blitz's hourly looks).

## Pass rule (set before looking)
Mean per-day gain above 0; bootstrap 90% lower bound above 0 (2000 resamples of whole days); gain positive in at least 3 test blocks and at least 60% of them; kept calls per day at least 30% of the take-everything number.

## Result by test block (chosen model, judged days only)
| Block | Calls | Kept | Skipped | Win kept / skipped | Avg return kept / skipped | Profit per day: all vs checker |
|---|---|---|---|---|---|---|
| Nov 25 to Nov 28 (hgb) | 75 | 75 | 0 | 57% / n/a | +0.20% / n/a | +3.73% vs +3.73% |
| Nov 29 to Dec 02 (hgb) | 125 | 84 | 41 | 43% / 59% | -0.03% / +0.15% | +0.90% vs -0.59% |
| Dec 03 to Dec 06 (hgb) | 68 | 33 | 35 | 85% / 86% | +0.10% / +0.23% | +2.78% vs +0.81% |
| Dec 07 to Dec 10 (hgb) | 96 | 96 | 0 | 28% / n/a | -0.30% / n/a | -7.26% vs -7.26% |
| Dec 11 to Dec 14 (lr) | 57 | 55 | 2 | 51% / 0% | -0.04% / -0.21% | -0.70% vs -0.60% |
| Dec 15 to Dec 18 (hgb) | 45 | 25 | 20 | 44% / 55% | -0.32% / -0.22% | -3.12% vs -2.03% |
| Dec 19 to Dec 21 (hgb) | 38 | 37 | 1 | 57% / 0% | +0.03% / -0.52% | +0.21% vs +0.38% |

- Profit per day in this table adds up every eligible call of the day, and many of those are the same market move at the same time, so it overstates what one-trade-at-a-time Blitz earns (see the next section). Use it for the checker-versus-all comparison only.
- Calls per day: 18.7 before, 15.0 after.
- Both models, same test: gradient boosting gain -0.64% per day (low bound -2.06%); plain logistic -0.08% (low bound -0.21%). The model was picked per block from training data only (out-of-fold ranking quality).
- Checks: mean>0: NO, boot_low>0: NO, folds: NO, kept>=30%: yes.

## Blitz one trade at a time (judged days only)
- Without checker: 81 trades, 60% won, total -0.75% of price (-4.5% of the account), -0.03% per day.
- With checker: 64 trades, 58% won, total +2.47% (+14.8% of the account), +0.09% per day.

## What the model looked at (permutation test: how much the ranking gets worse when an input is scrambled)
- share of coins rising over 4h: +0.020
- the mood group's odds: +0.017
- the volatility group's odds: +0.009
- the trend group's odds: +0.008
- the Arbiter's own odds: +0.007
- futures premium: +0.006
- this coin's 2nd-last call paid: +0.004
- Bitcoin last hour: +0.004

Early waiting idea (not used as an input): on average a call moves in our favour by +0.35% in the first 15 minutes and +0.48% in 30 minutes.

## Honest limits
- Five weeks, one market phase (almost all calls are in a down market), and calls on the same coin and day are close to the same event, so the real number of independent samples is far smaller than the call count.
- Prices are Binance spot, a proxy for the futures Blitz trades; 5-minute bars hide the order of touches inside a bar (we call that a loss).
- Ranking quality inside the training windows (area under the curve, 0.5 = coin flip): 0.38, 0.54, 0.59, 0.53, 0.54, 0.54, 0.53 for the five blocks (best of the two models), i.e. little stable signal.
- Two coins (1000PEPE, 1000SHIB) had no spot data and are left out.

## If it ever passes: the path into the Arbiter
A filter in referee._cands for Blitz candidates only (skip, never size) -> add-on test on live calls (shadow, calls it would skip are still tracked) -> owner Approve -> Monday release -> Opus review, because it changes Blitz's real entries.
