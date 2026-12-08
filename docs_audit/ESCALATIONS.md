# Tier-3 escalation log

| Date | Task | Why it escalated | What it found | Changed the change? |
|---|---|---|---|---|
| 2026-12-08 | Cost assumption 0.1% -> 0.25% (config.FEE, ~40 uses) + measured costs (rm/costs.py) | Changes how every trade/exam is graded (live trading logic) | Tier 3 (Fable) unavailable without paid credits (owner: free only), so reviewed by Opus 5.5 as substitute, independent, given code+diff+tests+question only. Round 1: DO NOT SHIP -- 'double costs' stress would have killed ~17 of 27 champions; costs read a dead field (slipLog); break-even stops would move 0.2%->0.5%; pairs/carry double-counted; fulldata cost loosened. Round 2 after fixes: SHIP (minor: certify still uses FEE; paused rules not listed on dashboard) | Yes: 6 fixes + 7-day pause instead of kill |
