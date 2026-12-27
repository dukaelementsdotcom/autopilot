# THE 5X RUN (Dec 28 2026). Rules written before any result
GOAL, given by the owner: 5x in a month. Taken as a fixed boundary: one run = one pot, 30 days, it ends at 5x (banked), at the deadline, or when the pot is gone.
SIZE: the policy that makes the chance of reaching a goal by a deadline as large as possible (Browne 1999): money at risk = goal x phi(PHI^-1(pot / goal)) / sqrt(time left), in units of one month's swing. It does not need to know the edge. A trade's dollars = that, divided by the swing one dollar per trade makes in a month (K).
TRADES: Surest First's Sheriff (four places) and the Draft (eight places), as their lanes take them; one a coin; always with the shield. Size is set at the entry and not changed.
LIMITS: 20x, margin of all legs together never above CAP of the pot; the pot is gone when it falls to 1% of all open legs (forced closing); marked every hour; reaching 5x closes everything (0.2% of the coin legs lost by closing early).
K is measured on 2023-24. CAP and K's multiplier are chosen on 2023-24 (runs started every 2 days) by the share of runs that reach 5x; then 2025 to November 2026 is run ONCE with that choice.
CONTROLS: the same trades with their average profit taken away (no edge), and with half of it.

## Chosen on 2023-24 (choose.out.txt): CAP 0.9, multiplier 1.5, K 1.24. 34% of the runs reach 5x, 14% end under 0.2x, the middle run 1.74x; with no edge 4% (multiplier 1). FROZEN, then 2025-26 opened once (judge.py).

## Judge (judge.out.txt, opened once): 333 runs started January 2025 to October 2026
45% reach 5x (median 24 days), 32% end under 0.2x, the middle run 2.82x, average 2.67x. 2025 47%, 2026 42%, started since August 2026 20%. Half the edge: 28% reach it, 52% end under 0.2x. No edge: 11% and 68%.
Stress (stress.out.txt): 0.25% more costs a trade 32% / 45%; one trade in five missed 40%; without the 25 best trades 38%.
Run after run: 25% of the bank in each run 1.29x a month (bank falls 44%), 50% 1.40x (75%), the whole bank every time ends at zero. With half the edge 1.04x, 0.94x, zero. So a run must never hold the whole bank.
Runs overlap (started every 2 days), about 23 are independent. Marked at hourly closes: falls inside the hour are not seen. The trades' own past test is the same as in the two lanes' studies, so any flattery there is in here too. Not yet independently reviewed.
LIVE: rm/fivex.py, branch "fivex", paper.

## INDEPENDENT REVIEW (Opus 5.6, Dec 28): arithmetic right, no look-ahead, WEAKER THAN CLAIMED
- Live expectation: about 25% of the runs reach 5x (12 to 40%), about 55% lose nearly everything (40 to 70%).
- 95% range of the 45%: 30 to 60%. Runs started in Q1 2025 reached it 98% of the time; without them 37% reach it and 37% lose nearly all.
- Falls inside the hour and real maintenance margins: 34 to 44% reach it, 36 to 58% lose nearly all. With the trades as the live Sheriff takes them 39% / 36%. Half the edge on top: 21 to 25% / 58 to 68%.
- Run after run with half the edge: 25% of the bank 1.04x a month, 50% 0.94x (loses).
- Fixed in rm/fivex.py BEFORE the first trade: Bitget's real leverage and size limits per coin, real maintenance margin as the end of the pot, entry at the price when the lane sees the trade. The page shows the live expectation.
