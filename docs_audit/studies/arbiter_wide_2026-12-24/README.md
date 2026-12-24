# THE ARBITER'S SHORT RULE ON COINS IT NEVER SAW (Dec 24, 2026; study only; written before any result)
Question: would Blitz find more good shorts on more days if the Arbiter also looked at other liquid coins?

Already known (live, small): the paper contestant `rm/wide.py` runs the unchanged Arbiter on 10 extra coins. Nov 13 - Dec 24: 74 closed trades, all short, 66% won, +$25.76 on $500; without its best trade -$63.06; week of Dec 17 -$115. Not enough to decide.

THE REPLICA: the Arbiter's own code (rm/features.py, rm/referee.py train / score / grade), trained on its own core coins: learning 2020-10 to 2023, tuning on 2024, then FROZEN for January 2025 - November 2026.
Differences from the live brain, all known beforehand: no Hyperliquid readings, no invented formulas (made after 2024, would be peeking), no weekly retraining, no live add-ons (recalibration, layers, news guard, squeeze guard).

THE RULE: SHORT when the grade is A or B, in a falling and calm market (BTC below its 50-day average, not wild), decided every hour, one trade per coin at a time. Coins: 488 crypto perpetuals the core never had, only while they trade $20 million a day (known at the time).
EXIT, as Blitz trades: +1.125% target, the coin's own stop, at most 12 hours, 0.25% cost a round trip, entry at the next hour's open.
PASS: mean above 0 with one-sided weekly p <= 5%, 2025 and 2026 both above 0, AND better than shorting EVERY live new coin in the same hours (else it is only "short in a falling market").
First check: the replica on the core coins, same rule and years. If it does not make money there either, the replica says nothing about more coins and that is reported.
For information: +2% target / 48 h, all market states, longs, days with a trade.
Nothing here tests or changes Blitz's size, the live Arbiter or the real account.

# RESULT (exam.out.txt, exits.out.txt): FAILED. Do not give the Arbiter's shorts more coins.
- Built: 2.18 million coin-hours, 51 core coins from Oct 2020; brain trained in 30 minutes. One change after the first crash: the empty Hyperliquid columns were removed (already listed as missing).
- First check, core coins 2025-2026: 3,583 short calls, 69% won, -0.10% a trade after 0.25% (+0.05% at 0.10% cost). The replica does NOT make money on its own coins, so by the rule above this exam cannot speak for the live brain with certainty. Its own final exams (first trade of each day): short -3.94% a month, long -4.13%.
- Unseen coins: 12,885 calls on 453 coins, 328 of 699 days, 76% won, -0.26% a trade (2025 -0.26%, 2026 -0.27%), about zero even with no costs at all, and no better than shorting every live coin in the same hour (+0.00%).
- On the core coins the choice of coin adds +0.03% a trade over shorting everything (t 2.0): the skill is there but tiny.
- Days with a call: core 256 of 699; the extra coins would lift it to 328.
Live, Blitz Lab on paper since Dec 12, same size, exits only: Blitz exit $500 -> $308 (42 trades), +5% target / 48 h -> $524 (8 trades). Few trades, same direction.
WHY (looked at afterwards, information only): the +1.125% exit wins 0.85% after costs and loses 2.27% on average: it needs 73% wins and gets 69% (unseen coins: needs 81%, gets 76%). On exactly the same calls the +2% / 48 h exit earns 0.20% more a trade on the core coins (weekly t 2.2; 2025 +0.08%, 2026 +0.30%) and 0.11% more on the unseen coins (t 3.0, both years). By itself it is +0.10% on the core coins (t 0.7, not proven; 2025 -0.05%, 2026 +0.22%) and still negative on the unseen ones. It was one of two exits computed, and it was noticed after the exam.
