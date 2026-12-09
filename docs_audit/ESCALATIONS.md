# Tier-3 escalation log

| Date | Task | Why it escalated | What it found | Changed the change? |
|---|---|---|---|---|
| 2026-12-08 | Cost assumption 0.1% -> 0.25% (config.FEE, ~40 uses) + measured costs (rm/costs.py) | Changes how every trade/exam is graded (live trading logic) | Tier 3 (Fable) unavailable without paid credits (owner: free only), so reviewed by Opus 5.5 as substitute, independent, given code+diff+tests+question only. Round 1: DO NOT SHIP -- 'double costs' stress would have killed ~17 of 27 champions; costs read a dead field (slipLog); break-even stops would move 0.2%->0.5%; pairs/carry double-counted; fulldata cost loosened. Round 2 after fixes: SHIP (minor: certify still uses FEE; paused rules not listed on dashboard) | Yes: 6 fixes + 7-day pause instead of kill |
| 2026-12-08 | Graduate recal to Arbiter (owner's decision) + retire ~40 contestants + archive accounts on promotion | Changes the live Arbiter's odds | Opus 5.5 substitute (tier 3 unavailable without paid credits). Verdict: ship with changes -- recal map extrapolated a cliff beyond its data (0.75 -> 0.93); retired witnesses would turn health red within 48h; 'previous' was not the exact old Arbiter; Blitz accounts needed a switch marker. Minor follow-ups listed (dashboard look odds, adapt double-correction, planner text) | Yes: 4 fixes (support-limited recal map, parked witness status, exact 'previous', account switch marker) |

## 2026-12-09 · Market climate model (rm/climate.py, climate-side contestant)
- Why: new model that can feed the full-data Arbiter and a contestant's side switch (rm/referee.py touched behind a cfg flag that is off for the champion).
- Reviewer: Opus 5.5 (tier-3 substitute; Fable needs paid credits), read-only, given the diff, tests and questions only.
- Found: no look-ahead; champion untouched in every path. Fixes required: (1) live hours had no climate value until the day's refit (the refit time drifts) -> today's 00:00 forecast is now always filled from the latest models; (2) the 'proven' bar was too low -> day-block bootstrap on the log-loss gain, trading test must beat always-long and the best simple rule, calm/wild needs 3 of 4 slices, and a forecast feeds only after 2 proven refits in a row (hysteresis); (3) side switch now uses the 00:00 forecast (the hour it is judged on); UTC parsing fixed; report reads the fee from config.
- Changed the change: yes (all of the above). Tests 72/72.

## 2026-12-09 · Side switch record (rm/referee.py _ledger_calls, _shadow_resolve)
- Why: the long/short on-off switch read a scorecard that stopped recording on Dec 5 (it graded with a different bar than the Arbiter trades on), so it was frozen on old data. Live-trading file.
- Reviewer: Opus 5.5 (tier-3 substitute), read-only, with the diff, the test and the live state; it simulated before/after on the live state.
- Found: no change today (longs stay off, shorts stay on); bugs: one cutoff for both sides dropped 40 short calls; the record could shrink if the old scorecard ever added a call; grades other than A/B and non-standard shapes let through; promotion counted calls, not market moves.
- Changed the change: yes - per-side switch-over fixed once in R['sideRecordFrom'] (append-only), only A/B at the standard +2%/48h shape, and a side now needs the hit rate per market move as well as per call before it is switched on. Re-simulated: longs off (per-move hit 21% vs 61% needed), shorts on (85% vs 67%, 11 moves).
