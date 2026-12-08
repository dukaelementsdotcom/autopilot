# Every contestant, reviewed (8 Dec 2026, state of 20:13 UTC)

64 contestants race the Arbiter (plus 43 parked records). Two kinds:
- **Odds contestants** are scored on odds accuracy ("odds error", lower is better), Grade-A calls per day and profit per day, against the Arbiter's on the same candidates. To graduate, the lead must reach **+4.1** (the bar is that high because 64 are racing; luck must not win).
- **Account contestants** run their own $500 paper account and need 20 closed trades and +3 points of growth over the champion with no worse drawdown. Promotion now waits for the owner's Approve button.

Verdicts: **KEEP** (promising or needed), **WATCH** (too early), **FIX** (looks broken), **RETIRE** (clearly losing or redundant; the record is kept), **MERGE** (answered better by the full-data Arbiter).

## A. Smarter versions of the Arbiter itself (odds)
| Contestant | What it changes | Evidence | Verdict |
|---|---|---|---|
| recal | corrects odds by what really happened at each odds level | odds error 0.630 vs 0.643, Grade A 7.5/day vs 0.8, profit/day 5.7% vs 0.9%, lead +0.89 | **KEEP**: strongest of all; the 4.1 bar blocks it |
| online-fast | re-learns continuously, forgets fast | 0.639 vs 0.643, 2.7 A/day, 4.6%/day, lead +0.50 | **KEEP** |
| online-slow | same, forgets slowly | 0.639, lead +0.55 (near-identical to online-fast) | **KEEP one of the two** (twins) |
| full-data | every collected source gets a learned vote | registered tonight, no score yet | **KEEP** (new) |
| lowbar | half the safety margin | no better odds, 2.3 A/day but less profit/day; paused losing -0.2% | **RETIRE** (the cost fix makes a lower bar worse) |
| bestofday | bar eases through the day | lead -0.39, less profit | **RETIRE** |
| statebar | bar per trend state | lead -1.0, 0 Grade-A calls | **WATCH** (16 bets) |
| shape | target grows with the stop | lead 0.0, 16 bets | **WATCH** |

## B. Subtraction tests (Arbiter minus one input)
| Contestant | Lead | Meaning | Verdict |
|---|---|---|---|
| without-trend | -1.20 (near futility) | removing trend hurts: **trend matters** | **MERGE** |
| without-volatility | -1.46 (near futility) | removing volatility hurts: it matters most | **MERGE** |
| without-mood | -0.45 | mood helps a little | **MERGE** |
| without-similar | +0.02 | "similar past moments" adds nothing | **MERGE** |
| without-flow | +0.68 | flow may be noise | **MERGE** |
All five answer "does this input matter?"; the full-data Arbiter's learned weights answer that for every input at once.

## C. Data witnesses (the Arbiter plus one data source)
| Witness | Lead (bets) | Verdict |
|---|---|---|
| book (order-book history) | **+3.26** (15) | **KEEP**: closest to graduating |
| flows (stablecoins, now richer) | **+2.36** (15) | **KEEP** |
| liq (liquidations) | +0.74 (14) | **KEEP** |
| sectors, onchain, global, mood | -0.26 to -1.0 (15) | **MERGE** into full-data |
| cvd, xoi, shock | -1.05 to -1.54 (14) | **MERGE** |
| whales | -1.52; odds error 0.78 vs 0.63, "28 A-calls/day, -50%/day" | **FIX**: wildly overconfident, looks broken |
| auto-cftc | 2 bets; odds error 1.12 vs 0.68, -41.6%/day | **FIX**: broken the same way |
| auto-defidaily, recorder | 1-2 bets | **WATCH** (recorder restarted today) |
| evo4f9d8652, evo69be3c12, evo7a91d02f (evolved voters) | -0.25 to -0.40 (13) | **MERGE** (full-data includes evolved voters) |

## D. Account strategies (own paper account; equity of $500 start)
| Contestant | Idea | Result | Verdict |
|---|---|---|---|
| blitz | owner's 20x risk design | +401%, drawdown 20.8%, 57 trades | **KEEP** as the owner's separate experiment (costs now 2.5x: expect lower) |
| blitz-smart | blitz with smart exits | +116%, drawdown 24.6%, 30 trades | **KEEP** (same) |
| alloc | daily-goal allocator, 2-4 uncorrelated coins | +30% vs +12.5%, 15 of 20 trades; part of the growth is restored cash | **KEEP, FIX accounting** before any approval |
| active | Arbiter without the one-a-day cap | +9.7% vs +10.6%, 33 trades, behind | **WATCH** |
| weekpace | unused daily trades carry over in the week | +8.3%, 9 trades | **WATCH** |
| kelly | size by proven edge | +5.6%, drawdown only 2.6%, 6 trades | **KEEP** (best risk control) |
| guard | correlation and tail-risk guard | +2.5%, 10 trades | **KEEP** (needed for real money) |
| tide | shorts only when falling, longs only when rising | +2.2%, 5 trades | **WATCH** (climate-model relative) |
| trend2 | compass trend reader, 5 market states | +0.6%, 13 trades | **KEEP**: becomes part of the market climate model |
| range | sideways-market range trades | +1.8%, 11 trades | **WATCH** |
| news | ride the move after a market shock | +0.3%, 6 trades | **WATCH** |
| sniper | limit-order entries | -0.2%, paused losing | **WATCH** (entry cost matters more now) |
| lock | profit lock | -0.8%, 3 trades | **WATCH** |
| tide-mix | weekly market-type mix | -1.7%, 8 trades | **RETIRE** (tide covers it) |
| noregime | ignores the on/off switch per market state | -1.9%, 7 trades | **RETIRE** (confirms the switch helps) |
| shorts-only | never takes longs | -4.0%, 5 trades | **RETIRE** (the side gate already does this) |
| plumbing-long | owner's liquidity checklist, long BTC/ETH | -4.0%, 2 trades | **WATCH** (needs a rising market) |
| tiers | conviction-sized probes | -7.4%, 5 trades | **RETIRE** |
| timestop | close after 24h without progress | -6.1%, 3 trades | **RETIRE** |
| exhaust-short | owner's buyer-exhaustion short | -6.3%, paused losing | **RETIRE** |
| exhaust-short-wide | same, bigger targets | -7.3%, paused losing | **RETIRE** |
| shorts-12h | shorts closed within 12h | -7.9%, paused losing | **RETIRE** |
| shorts-active | shorts at the active pace | -4.0%, paused losing | **RETIRE** |
| pairs | long best / short worst related coin | -24.2%, drawdown 27.5% | **RETIRE** |
| runner | pyramid long winners | -26.8% | **RETIRE** |

## E. Long-only ideas waiting for a rising market (stalled: no trade in 14 days)
confluence-long, flushlong, leader, pullback, spotled, squeeze. They cannot be judged in a falling market. **PARK until the market climate model says "rising"**, then let them race again; do not count them in the race meanwhile.

## F. Already parked as exact duplicates
bocpd-gate, bold, steps (identical trade history to tiers). Nothing to do.

## Summary
- Keep about 15: recal, online-fast (or slow), full-data, book, flows, liq, blitz, blitz-smart, alloc (after fixing accounting), kelly, guard, trend2, and the WATCH group while they collect trades.
- Retire about 15 clear losers, merge the 5 subtraction tests and 10 weak witnesses into the full-data Arbiter, park the 6 long-only ideas until the climate turns.
- Fix the whales and auto-cftc witnesses (absurd odds).
- Fewer racers lowers the +4.1 bar, so the real winners (recal, online learning, book) can finally reach the owner's Approve button.
