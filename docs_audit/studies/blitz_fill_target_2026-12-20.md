# Blitz target from the real fill (study, Dec 20 2026) - verdict: NOT A WIN, nothing built

Script: docs_audit/studies/blitz_fill_target_2026-12-20.py (1-minute Binance futures candles from data.binance.vision, replay of each trade).
Question: real target wins land ~18% on the margin, not 22.5%. Would a target set from the actual fill price (size/leverage untouched) earn more?

What explains the 18%: the 24 real target wins (17 since the Dec 14 "trading pass first" change) paid 17.5% (17.9%) on the margin. Their target was on average 1.00-1.01% from the fill (= 20.3% on margin), not 1.125%, because a closer target is hit more often (wins are the trades whose fill happened to be above the decision price); the remaining ~2.4-2.8 points are fees (taker entry 0.05% + maker exit 0.02%) and slippage. Over ALL 52 real fills the mean gap between fill and decision price is only +0.015% (fills are close to the decision price since Dec 14).

Replay A (today: target from the decision price) vs B (target from the fill) vs C (target AND stop from the fill), net of fees:
- 52 real fills: A -0.312%, B -0.301%, C -0.299% price per trade. B-A = +0.011% price (+0.22% on margin), day-block 95% [0.000, +0.027], same 20 targets / 3 stops in all arms.
- 70 archive trades (all Blitz shorts, fill simulated at the minute open after a lag of 0 / 10 / 20 / 35 min): B-A = +0.06 / +0.11 / +0.09 / +0.12% price per trade (+1.2 .. +2.4% on margin); intervals include 0 except at 10 min; B worse than A in 14-21% of trades. C no better than B.
Verdict: with fills now landing within minutes of the decision price the fix is worth about +0.2% on the margin per trade on real fills, no proven gain (the larger archive gain only appears with the 10-35 min lag that the Dec 14 change removed, and its interval includes 0 apart from one lag). Not enough for a Needs-you Arbiter exit-rule contestant on real money; NOT sent. Paper cannot test it (paper fills at the decision price by construction).
Re-check: when the real sample passes ~100 fills, or if the mean fill-vs-decision gap grows past ~0.1% (tradesnap lateMin / slipAdversePct), re-run the script (args: memory.json, tradesnap archive, cache dir).
Side note: the replay also shows 29 of 52 real trades end at the time limit (-), the main drag, not the target level.
