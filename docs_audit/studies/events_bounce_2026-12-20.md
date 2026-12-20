# Events + bounce-day test, Dec 20 2026 (archive only, nothing live changed)

Script: `docs_audit/studies/events_bounce_2026-12-20.py` (rules written in its header BEFORE any result was seen). Full output: `events_bounce_2026-12-20.out.txt`.
Data: Binance USD-M futures from data.binance.vision, Dec 2024 - Nov 2026, 24 liquid coins, 5-minute bars, BTC 1-minute, funding history (all free).
Calendar: state `collect/events.parquet`: 72 tier-1 releases (32 jobs reports, 23 CPI, 17 Fed decisions) and 28 earnings (crypto stocks + NVDA).
Arbiter calls: state archive `ledger_hist` + `ledger` (Aug 21 - Dec 8 2026). Costs 0.25% a round trip. Picked on events/days before 2025-12-01, judged once on the later ones.

## A. Events

**(a) Hold through vs stand clear.** Only 87 of the Arbiter's ledger calls cleared the bar, and 1 of them crossed a release, so the 2-year test uses a stand-in
stream: every coin at 00/06/12/18 UTC, on the side of its 7-day trend, with Blitz's exits (+1.125%, Arbiter stop, session limit). That stream has no edge
(-0.24% a trade), so anything that skips trades looks like a gain. The fair measure is the **excess**: the gain compared with skipping the same entry hour on
days with no event.

| | older 33 releases | newer 38 releases |
|---|---|---|
| Stand clear 2 h (picked on older; 2 h = 4 h here; keep = close) | gain +0.69%/day | **gain +1.76%/day, PASS** (5% low > 0) |
| Excess over skipping ordinary trades, per release | +1.8% (5% low -5.8%: not proven) | **+11.2% (5% low +3.6%)** |
| Excess per release by kind, older / newer | CPI +2.8 / +24.1, Fed +3.2 / +6.7, jobs +0.3 / +4.6 | |
| Good calls lost | | 1.2 a day across 24 coins |

Same result when a 5-minute bar touching both the target and the stop is counted as a win (the bar-order check). Earnings: FAIL (excess -4.1% per event).
**Reading:** trades opened in the 2 h before a CPI / jobs / Fed release do worse than trades opened at the same hour on quiet days. That held in all 6
kind-by-half cells, but it was proven only in the newer half and comes mostly from CPI. It also costs good calls (the stand-in loses 1.2 target hits a day).
On the Arbiter's own calls the effect is tiny: roughly 1 trade in 3.5 months would have been skipped. **Not built**, because the rule is that it must
clearly earn more per day without losing good calls per day. Kept as a candidate: the event-phase gate (CPI/jobs added to the existing 8 h Fed window in
rm/squeeze.py). Re-test it on the real Arbiter calls once the ledger has about 20 releases with calls above the bar near them. Path if it passes: a judgement
gate in the gatekeeper, then the add-on test, then the owner's Approve, then an Opus review (it changes Blitz/real entries).

**(b) Aftermath read vs no trade.** The settle signal (BTC's 1-minute volatility back to 1.5x normal) arrives after a median of 22 minutes (15 for earnings).
None of the 8 reaction rules makes money on the later releases. The picked rule (follow the move when it held and was >= 2x normal) gave -0.08% per release
(14 releases). Earnings: -0.42%. **FAIL, not built.** This matches the Dec 10 finding (no edge in following or fading the release move).

## B. Bounce days (coin's own day <= -4% with a >= 6% range: 2,014 coin-days on 305 dates; 18 BTC-market down days)

**(1) Shorts in the next 24 h** (+2% before the stop): stand-in shorts hit 61% after a coin's own down day vs 52% on other days (-0.10% vs -0.15% a call).
On BTC-market down days they hit 64.5% (+0.05%). So on price alone, shorts do NOT do worse after big down days.
The Arbiter's own graded shorts on the 3 BTC-market down days in the ledger (incl. Nov 20) hit 51.8%, against 65.5% on other days. The bad days are real,
but there are only 3 of them.
**'Trend leads while volatility does not'** (trend push above the median, volatility push below it):
- Ledger, coin-own bounce days: 54.6% vs 68.1% for the rest. That held in both ledger halves (57.9 vs 65.1, then 52.0 vs 71.4; 49 dates). On other days the flag does the opposite: 68.7% vs 64.9%.
- But only 3 shorts cleared the bar on bounce days, and all 3 won. The bar already keeps these calls out, so a skip rule would save nothing per day.
- The pre-registered price stand-in did NOT confirm it: flagged shorts did better (71.0 vs 62.6 older, 61.7 vs 57.4 newer).

**Verdict: a real pattern in the Arbiter's graded calls, but no trades to save. Not built.** Candidate input for a later family ("trend-vs-volatility
agreement after a big down day"). Re-check when bounce days with calls above the bar exist.

**(2) Longs in the next 24 h (the bounce as a long).** Every bounce long loses after costs. There are no signs that mark the good ones well enough to beat costs.
- All bounce longs: hit 55.5%, -0.43% a call. Break-even with a 3-4% stop is ~57-60%. Other days: 47.2%, -0.35%. On BTC-market down days: 52.0%, -0.71%.
- By market state at the down day's close: down-wild best (59.1%, -0.22%), down-calm 54.6% (-0.51%), up-calm 49.6% (-0.69%), up-wild 52.6% (-0.74%).
- Signals, one trade per coin per day at the first qualifying hour, older / newer half:
  - volume spike (L1): hit 52.5 / 41.1%
  - range spike (L2): 55.1 / 38.6%
  - funding negative (L3): 56.6 / 52.4%
  - reclaim of the prior day's low (L4): 50.3 / **61.2%**
  - no new low for 4 h (L5): 57.8 / 49.6%
  - taker buying >= 50% for 4 h (L6): 57.4 / 51.6%
  - L1&L4: 50.0 / 75.0% (only 28 coin-days)
  - L3&L4: 54.2 / 61.5%
  - L4&L5: 49.6 / 59.6%
  - L1&L5: **68.8% (+0.19% a trade)** / 48.3% (-1.00%)
- The pick (L1&L5, the only one positive on older days) **FAILED** on newer days. No signal is positive in both halves.
- Short-liquidation bursts have no free 2-year history, so they were not tested. The recorder has them from ~Dec 8, so test them later on live data.

**FOR THE MON DEC 21 LONG-SIDE REVIEW (JOB 2b):** price-only bounce longs are not an edge at the Arbiter's +2% / vol-stop shape. Do not build an
"oversold bounce" long family from these simple signs. Start instead from:
- the Arbiter's long odds calibration;
- "reclaim of the prior low" combined with crowd/positioning data (it was the best in the newer half, and with negative funding 61.5%, but not stable);
- the recorder's short-liquidation bursts (live from ~Dec 8);
- a smaller target. Hit rates of 55-60% suggest bounces are real but short, and +2% asks too much. A target/hold test on bounce longs belongs to the exit lane, at fixed 30%/20x.
