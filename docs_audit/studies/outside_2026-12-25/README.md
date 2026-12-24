# OUTSIDE FORCES (from Dec 25 2026, Opus 5.6): inventions that start from somebody who MUST trade, or a market that already knows the price
Rules of the house: written before the result; learn on 2022-2024, freeze ONE setting per idea, open 2025 - Nov 2026 once for it; cost 0.25% a round trip (0.10% beside it); entry at the next hour's open. Every idea ever opened on 2025-2026 in this folder is counted in the ledger at the bottom and the bar is Holm over all of them. The owner hears only about what works, but every failure is written here.

## Round 1: KOREA (Upbit, prices in won; money cannot cross that border freely, coins can)
1. **THE FERRY**. When one coin is dearer in Seoul than the other coins are (its own Korean premium minus the middle premium of all coins, against its own normal), traders buy it on the world market and ship it. They are forced buyers on Binance: go long there. When it is cheaper in Seoul they buy there, ship out and sell on Binance: go short.
2. **THE NINE O'CLOCK BELL**. At 09:00 in Seoul (00:00 UTC) every coin's daily change on Upbit is reset to zero and a new race for "today's winner" begins. Coins whose trading is mostly Korean should be bid around the bell and let go later.
3. **FEVER**. Korea's share of a coin's trading jumps far above its habit. Follow or fade is decided on the learning years.

Looks on the learning years (ferry_look, ferry_look2, kr_look3): the ferry is real but tiny (0.05-0.15%); fever (Korean share 2-4 sd above its week) is followed by -0.35 to -0.5% against the average coin over 24 h; the bell +0.06 to +0.09% at 23:00 UTC. While looking, a fourth one appeared, much bigger:
4. **SEOUL OPENS THE DOOR**. A coin that already trades on Binance gets its first won market. From the announcement on, traders buy it to sell to the Koreans, who cannot buy until the door opens. When it opens, everybody sells at once. The exact minute of the first won trade is public. Short the Binance perpetual at the first full hour after it. (open_look, door_explore: 33 Upbit and 80 Bithumb openings before 2025; all 21 exits positive.)
FROZEN, one look at January 2025 - November 2026 (perpetual at least 49 h old, $5 million in the 24 h before):
- DOOR-U: Upbit openings, +10% / -8% / 24 h.
- DOOR-ALL: Upbit and Bithumb openings, +5% / -5% / 12 h; a second opening of the same coin within 48 h is skipped.
Pass: mean above 0 with weekly p <= 5% after Holm over the ledger, 2025 and 2026 both above 0, still above 0 without the best 3.

VERDICT (door_judge.out.txt, once): **DOOR-U PASSES** (98 trades, +3.09%, weekly p 0.0003, every half-year up). **DOOR-ALL PASSES** (187 trades, +0.96%, p 0.002, 2026 up, first half of 2026 flat).
Attempts to break it (door_minutes.out.txt: 1-minute prices, funding as charged, 0.1% slippage each side): DOOR-U +2.29% (t 2.6; funding costs 0.73%), DOOR-ALL +1.29% (t 4.3, 65% won). Entry 1 minute to 4 hours after the door: always above zero. 1% slippage on each side: +0.97%. Smaller stop and target 3/3: +0.70%.

## Round 2: THE OTHER DOORS (written before looking)
Same force, other places where a new crowd suddenly gets access to a coin that already has a Binance perpetual: Coinbase, Binance spot, OKX, Bitget, KuCoin, Gate, Bitstamp. Same trade, unchanged: short at the next full hour, +5% / -5% / 12 h and +10% / -8% / 24 h. An exchange counts only if it is positive before 2025 with at least 10 openings; then it is opened once on 2025-2026.
Explore (doors2_explore.out.txt): positive before 2025 with at least 10 openings: Coinbase, Bitget, KuCoin. FROZEN with each one's better exit: Coinbase 10/8/24, Bitget 5/5/12, KuCoin 5/5/12. Binance spot, OKX, Gate dropped.

VERDICT ROUND 2 (doors2_judge.out.txt): Coinbase +0.55% (p 0.30), Bitget -2.0%, KuCoin -0.7%: all FAIL. The force is Korean, not "any new exchange".

## Round 3: FEVER (fever_explore.out.txt, fever2.out.txt; 170 coins, 2022-2024): the higher the fever the better the short; waiting for it to break kills it
FROZEN: FEVER = Korea's share of the coin's trading (last 3 h, Upbit over Binance perpetual) is 2.5 sd or more above its own 7 days, the share is at least 15%, at least $150,000 traded in Korea in those 3 h, first time in 12 h. Short at the next hour, +10% / -8% / 24 h, at most 3 new per hour. Before 2025: 1,874 trades on 711 of 1,082 days, +0.36%, t 2.1, no losing year. It will be opened when all Upbit coins are loaded.

## Round 4: THE WINNER OF THE BELL (written before looking)
At 00:00 UTC Upbit's day ends. Yesterday's winner there (largest rise of the Korean day among coins with a Korean share of 15% or more) has been bought by everybody who watches the winners' list. (a) Short him at the bell. (b) Or the crowd comes back for him: buy. (c) The runner-up set: ranks 1-3. One decision a day, every day.
Explore (bell.out.txt, bell2.out.txt): shorting him AT the bell loses heavily in every year. The crowd comes back for him before the bell and leaves about three hours after it. So the idea has two halves:
FROZEN, all with a Korean share (last 24 h, Upbit won volume over Binance perpetual volume) of at least 20% and $1 million a day on Upbit:
- **BELL-BUY**: at 22:00 UTC buy the up to three coins that have risen most since the last bell, if the rise is 5% or more. +10% / -5%, out at 03:00. (Before 2025: 1,174 trades, 601 of 1,082 days, +0.63%, t 3.6, every year up.) The same with a rise of 10% or more (BELL-BUY-10: 494 trades, +1.22%, t 3.6) is counted as its own look.
- **BELL-SELL**: at 03:00 UTC short the ONE coin with the largest rise of the last 24 h, +10% / -8% / 24 h. (Before 2025: 920 trades on 920 days, +0.61%, t 3.1, every year up.)
- **FEVER** as frozen above.
Opened together, once, on January 2025 - November 2026, when all Upbit coins are loaded. Ledger: 2 doors + 3 other doors + these 4 = 9 looks, Holm over 9. Pass also needs both years above 0.

VERDICT ROUNDS 3 AND 4 (korea_judge.out.txt, once; ledger of 9, Holm):
| look | unseen 2025 - Nov 2026, hourly prices, 0.25% cost | verdict |
|---|---|---|
| DOOR-U | +3.09%, 98 trades, Holm 0.002 | PASS |
| FEVER | +0.77%, 1,276 trades on 509 days, 57% won, every half-year up, Holm 0.003 | PASS |
| DOOR-ALL | +0.96%, 187 trades, Holm 0.015 | PASS |
| BELL-SELL | +0.56%, 657 trades, Holm 0.10 | near; funding takes 0.45% a trade, with minute prices +0.13%: dropped |
| BELL-BUY, BELL-BUY-10 | -0.46%, -0.62% | fail: what worked in 2022-2024 is gone |
Attempts to break FEVER (break_it.out.txt; the first run looked up the wrong coins and is kept as run1): minute prices, funding, 0.1% slippage: +0.58% (t 2.7), one hour late +0.67% (t 3.2), 0.52% better than shorting every other coin in the same hours (t 3.4); 0.3% slippage each side leaves +0.21%.
THE OWNER'S ACCOUNT (30% margin, 10x; together.out.txt, door_account.out.txt): with stops of 8% the account is wiped out even though the average trade wins; FEVER does not survive that size with any exit tried. The door with +5% / -5% / 12 h does: $500 -> $48,254 on 2025-26 (deepest fall 58%), $6,804 before 2025; five minutes late $8,139 and $3,923. So the entry at the full hour matters.
LIVE: rm/seoul.py, inside the inventions' 5-minute paper lane, own $500 at 30% x 10. lane_parity.out.txt: all 298 past openings through the live code: +1.20% against +1.24%, correlation 1.0.
Daily or not: the door trades on 146 of 699 days (about twice a week). FEVER is a second real edge for the days between, but not yet at the owner's size.

INDEPENDENT REVIEW (Opus 5.6, Dec 25): the finding is REAL, reproduced from the raw files (weekly t 4.3). Fair expectation about +0.7 to +0.9% a trade, because the exact full hour is the luckiest minute (1 to 10 minutes late: +0.69 to +0.98%). Excess over shorting other liquid coins in the same hours +1.27% (t 3.7). Without the best 10 trades +1.08%, the best 20 +0.85%. The $48,000 is fragile (one minute late about $8,000): do not headline it. Weak points: coins since delisted in Korea could not be studied; the coin table keeps only coins that at some time reached $20 million a day, which leaves out 3 poor openings (mean becomes about +1.2%); "before 2025" is the learning sample. About 200 paper trades are needed for a firm proof (about 8 a month).
PLACEBO (placebo.out.txt, minute prices): the same coins 3, 7 and 14 days before their door, same rule: -1.25%, -0.65%, -0.90% in 2025-26.
