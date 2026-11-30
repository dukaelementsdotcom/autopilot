# Forward test: 12-hour cap on shorts (frozen rules)

Written Nov 30 (owner approved); revised the same day before the first trade. These rules are fixed before the first trade. Do not change them after the start date; if one must change, write a new dated spec and say why.

## The question
Does holding short trades to at most 12 hours beat holding them with no cap, on the same entries, in fresh live data?

## Why this question
- The exit study (3,200 scored live calls) shows the favourable move keeps rising to about 12 hours, then targets are hit less often. That supports a 12-hour cap. It is hypothetical (no fills, fees or slippage), so it has to be tested forward.
- The sweep found no short setup that holds across all training windows. So this test checks one narrow change, not a new strategy.

## The two arms (paper, $500 shadow accounts each)
- **Pace:** both arms run at the active pace (no one-trade-a-day cap, 30% margin budget). Revised Nov 30, before the first trade: the earlier `shorts-only` arm closed only 2 trades in its whole life because its daily cap and grade rules block most entries. It is no longer the control.
- **Control:** `shorts-active` (new). Shorts from the Arbiter's graded calls, no duration cap beyond its usual hold.
- **Test:** `shorts-12h` (new). Identical entries and pace, except every trade closes by 12 hours at the latest (`cap12` in `rm/referee.py`).
- Both arms take the same entries on the same bar. Any difference comes only from the cap.

## Measures (decided now)
- **Primary:** net return per closed trade, as % of margin, after fees (the account's own accounting).
- **Secondary:** win rate, share closed by the 12-hour cap, maximum drawdown, and market regime at entry.
- Every trade is logged with its regime, so a market shift shows up in the data.

## Stopping and verdict
- **Verdict point:** 50 closed trades in each arm, or 8 weeks from the start date, whichever comes first. No early verdict, except the kill rules below. At 50 trades per arm the interval will be wide, so a clear result needs a large effect. A "no evidence" result is a valid answer. The 3,200-call exit study is the faster, larger-sample check and it is hypothetical.
- **Graduate the 12-hour cap** only if, at the verdict point, all three hold:
  1. Its mean net return per trade is higher than the control's.
  2. A bootstrap 95% interval on the difference (1,000 resamples of trades) is above zero.
  3. Its maximum drawdown is at most 30%.
- **Otherwise** keep the control's exit unchanged, and record the result as "no evidence the cap helps."
- **Kill rule:** if either arm's equity falls more than 30% below its peak, that arm stops taking new trades, and the event is recorded. The existing live kill switch still applies.

## What does not change during the test
- The live cautious Arbiter, the active contestant, and the Blitz baseline keep running as they are.
- No new contestants are added until this test has a verdict.
- No margin, leverage or stop changes are made to either arm.

## Records
- Start: commit recorded in the run log when the first `shorts-12h` trade opens.
- Scoreboard: the existing contestant tabs, plus the regime and exit-reason fields.
- Review: once a week, read only. Judge the verdict at the verdict point, not in between.
