# Three steps further with the shield (owner, Dec 31 2026). Written before any result.
TRADES   the same 2,985 (2025 and 2026: the Draft with the floor at the hour, Surest First 1.5 minutes late, real minutes, real book costs) and, as a third period nobody chose anything on for this question, the 2023-24 trades of both lanes ($25M a day or more, hourly prices, flat cost). Size and the coin's own trade never change, except in ANTI, which leaves trades out.
AGAINST  NOW = ten large coins, equal parts, 1 : 1, one shield per trade.
 MATCH     h = covariance / variance of 30 days of hourly returns = correlation x swing of the coin / swing of the market, kept between 0.3 and 2 (the version of this morning)
 HSTAR     the same number without the lower limit: 0 to 3
 SWING     swing of the coin / swing of the market only, without the correlation, 0.3 to 3 (to show what the correlation adds)
 SECTOR    up to ten most traded other coins of its own sector (hand-made labels, sectors.py, by today's knowledge: a small look back); fewer than four = NOW. Round trip 0.19% instead of 0.14%
 BLEND     half NOW, half SECTOR
 NEAR      the ten coins among the 100 most traded that moved most alike in the last 30 days (needs no labels, no look back)
 REGIME    MATCH when the ten large coins moved against the trade's side in the last 7 days (up for a short, down for a long), half of MATCH when they moved with it. Known at entry
 REGIME0   the same with no shield at all when they moved with it
 ANTI      MATCH, but no second open trade on the same side in the same sector or with a 30-day correlation above 0.6 to an open one
MEASURE  profit = all trades added up, same dollars each; fall = deepest fall of that sum, both lanes together.
WINNER   only if (a) in EACH of the three periods the profit is not lower and the fall not deeper than NOW, and (b) over all periods, 2,000 reshuffles of weeks: the fall is smaller in at least 95% (Holm over the nine) and the profit is not lower by more than 0.05% a trade in at least 95%.
MIRROR   does the full shield hurt shorts in falling and longs in rising weeks? Shown with the week's own direction (hindsight, only an explanation) and with the last 7 days (known).
ADDED after the first table (exploration, no new winner can come from it): SHARED = MATCH with one shield for all open trades (only the change of the net amount is traded); LESS = MATCH x 0.75 for every trade, the average amount REGIME uses, to see whether REGIME knows anything.

# RESULTS (out.txt, shared.txt) profit / deepest fall in % of one trade's dollars
            2023-24        2025           2026
 NOW        3,290 / 187    1,430 / 189    977 / 141
 SHARED     3,489 / 173    1,514 / 177  1,021 / 114    better on both in 3 of 3; profit +0.042% a trade (98% of reshuffles), fall 9% smaller (86%). BUILT beside the pots (rm/netshield.py)
 MATCH      3,248 / 181    1,442 / 181  1,004 / 118    2 of 3
 HSTAR      3,224 / 182    1,447 / 181  1,007 / 116    2 of 3; only 4% of trades have a strength below 0.3, so the lower limit hardly matters. MATCH was already correlation x swing ratio
 SWING      2,240 / 298      824 / 380    716 / 277    0 of 3: without the correlation the shield is far too large
 SECTOR     2,395 / 198      813 / 256    879 / 140    0 of 3
 BLEND      2,842 / 182    1,122 / 208    928 / 141    0 of 3
 NEAR       2,689 / 159    1,007 / 212    979 / 136    1 of 3
 REGIME     3,754 / 195    1,426 / 193  1,117 / 106    1 of 3: more profit, not a smaller fall. Against 0.75 x MATCH for everyone it adds +0.018% (75%): it mostly earns by shielding less
 REGIME0    4,261 / 230    1,410 / 228  1,229 / 104    1 of 3
 ANTI       1,650 / 214    1,058 / 173    939 / 118    0 of 3: it leaves out profitable trades (4,711 -> 2,748)
MIRROR  yes, in hindsight: in weeks down over 5% shorts +2.63% without a shield, +1.01% with; in weeks up over 5% longs +2.19 / +0.50%. By the last 7 days, the only thing known at entry, the difference is almost gone (shorts after a rise +0.86 / +0.75, after a fall +0.88 / +0.49).
Sector labels: 82% of the trades known.
