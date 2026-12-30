# Can these trades really be filled? Liquidity floor and real slippage for the Draft, Surest First and the 5x Run (Dec 30 2026)
Asked by the owner. Written before any result on past trades. Nothing live is changed: the 5x Run is frozen, a changed rule = a new name.
TRADES   the past trades of the two lanes as their studies took them, January 2025 - November 2026: 2,455 of the Draft, 1,241 of Surest First (three_lanes.pkl), each with the study's flat cost of 0.35%.
FILL     Binance's archive of real book depth (dollars within 0.2% and 1% of the price, twice a minute) at each trade's own entry and exit minute. Average price of a market order = walking that book; the live lanes fill on BITGET, so the result is scaled to Bitget by comparing both books now.
SIZES    $200 (the two $500 lanes), $1,100 (the 5x Run today), $3,000, $15,000.
COST     two sides of the coin at the walked price + 0.06% fee a side + the shield (ten large coins) 0.06% fee and 0.01% a side. It replaces the flat 0.35%.
FLOORS   owner's: 24 h volume >= $25M and spread <= 0.15%, read on Binance's volume and, stricter, on Bitget's own. For stability also $50M, $100M, $250M. The spread of the past is not archived: estimated from depth and volume with today's books.
MEASURE  net result a trade, weeks as independent pieces; 2025 and 2026 apart; the 5x Run replayed whole (333 runs) with the real costs, with and without the floor.

# RESULTS (Dec 30 2026; out.txt, five.txt)
LIVE BOOKS on Bitget, Dec 30 ~14:40 UTC     24 h volume Bitget / Binance    spread (middle of a minute)    one side at $1.1k / $5k / $15k       leverage allowed
 RED                                        $20M / $193M                    0.16% (fails 0.15%)            0.16 / 0.26 / 0.45%                  20x to $5k, 15x to $10k, 10x to $25k
 SKYAI                                      $30M / $292M                    0.10%                          0.14 / 0.25 / 0.54%                  10x to $5k, 8x to $10k, 7x to $20k: NEVER 20x
 CETUS                                      $4.7M / $64M                    0.14% (0.07 to 0.21%)          0.25 / 0.39 / 0.51%                  25x to $10k, 20x to $20k
 Bitget trades about 8% of Binance's volume. The Draft's own $20M rule is read on Binance. The 5x Run already asks Bitget for the leverage and takes 10x on SKYAI. The lanes charge bid / ask + 0.05%, so at $1,100 a round trip is understated by about 0.06% (RED, SKYAI) and 0.2% (CETUS).
THE BIGGEST LEAK IS TIME, NOT THE BOOK. The studies bought at the first price of the hour. All ten live drafts were filled worse than that (1.5 minutes late, half spread and slip included), 1.08% on average; the past replay says +0.13% on average (0.3% chance to see ten this bad), so the live start is worse than the past, on ten trades.
 The Draft, a trade: study +0.62% | minute replay at the full hour +0.65% | 1.5 minutes late +0.36% (all at flat 0.35%) | + real books at $200 +0.31% (t 1.7), at $3,000 +0.17% (t 0.9). Target hits that fell into the first 90 seconds are lost.
THE FLOOR ($25M on Binance and spread 0.15%), real fills at $200
 The Draft       +0.31% -> +0.57% (t 3.2), 1,744 of 2,455 trades stay; thrown out: -0.32%. Difference +0.89% (95% +0.15 to +1.67). 2025 +0.39, 2026 +0.97. At $3,000: +0.17 -> +0.47% (t 2.6). It is the SPREAD that does the work; $25M alone hardly changes anything (+0.33%). $50M +0.70, $100M +0.81, $25M on Bitget itself +0.96% (629 trades).
 Surest First    +0.81% -> +0.91% (t 3.1), difference +0.25% (-0.66 to +1.10): not shown; in 2026 the floor would have hurt (+0.65 -> -0.46%).
 The 5x Run, 333 runs: reached 5x | left under 0.2x | middle.  Study's assumptions, minute prices 52 | 30 | 5.0x.  Real delay 33 | 46 | 0.39x.  + real books at $1,100 and leverage 27 | 42 | 0.41x (at $3,000 23 | 45 | 0.30x).  Real with the floor 23 | 24 | 1.71x (2026: 10% reach it, 23% gone).  Floor on the Draft half only: five.txt.
HONEST LIMITS  All these years had been opened before for these trades, so the floor is a well supported candidate, not a proof: it needs its own forward record. The past spread is estimated from Binance's real depth with today's Bitget books (error about a factor 2 for one coin). Places freed by the floor are not refilled. In a violent minute the real book is thinner than its median.
NOTHING LIVE WAS CHANGED.
