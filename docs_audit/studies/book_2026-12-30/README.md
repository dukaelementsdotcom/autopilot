# The minute order book: invention and pre-registration (Dec 30 2026)
Owner, Dec 30: the rescued minutes (Nov 9 - Dec 29 2026) are for INVENTING only, never proof; judge only on minutes recorded from now on; the Final Exam (Nov 2025 - Nov 5 2026) stays sealed. It was not touched.
DATA    12 coins. Binance 51 days; Bybit and OKX only from Dec 8 (22 days: the server read no other exchange before). Binance's 1-minute prices. Code: rm/bookrules.py, the same for the invention and the judge.
TRAP FOUND  "OKX's price is ahead of Bybit's" looked like +7.0 basis points in the next minute (t 5.8). The server stamps a round of reading with its first minute, but part of it is read in the next one: OKX prices held about 10% of the future minute. Every book is now used one full minute late: +0.0 (t 0.2). All numbers below are after that repair.
PHYSICS, gross move in the expected direction (cost of a round trip: 12 basis points as taker, about 9 with a resting entry)
        thin side collapsed (under 40% of its hour) -> towards the hole:  5 min -0.9 (t -2.9), 60 min +1.6 (t 1.5)      NO: at first the price goes the other way
        half of one side gone within minutes -> towards the hole:         5 min -0.5 (t -1.6), 60 min +0.5 (t 0.7)      NO
        orders pulled while the price stands still -> towards the pull:   5 min -0.8 (t -3.2), 60 min -0.4 (t -0.4)     NO: pulling is mostly a bluff
        Bybit / OKX book turned first, Binance not yet:                   5 min  0.0, 60 min +0.8 (t 1.1)               NO
        Bybit / OKX price ahead of Binance:                               1 min +0.2 (t 0.5), 60 min -0.9                NO (gone within the minute we need)
        ALL THREE BOOKS LEAN THE SAME WAY, strongest 5%:                  15 min +1.2 (t 3.3), 60 min +2.9 (t 2.2)      YES, but alone smaller than its cost
MAKER   resting entries fill 87% of the time (trade-through rule) and are worth only about +0.03% a trade against taker, not the 0.08% the fee table promises: they fill when the price comes at us.
SEARCH  40 readings, singles and pairs, 5 shapes, both sides: 222,522 taker tests, best t 2.55 (luck's middle best 3.27); 217,508 maker tests, best t 2.91 (luck 3.33). Nothing here is proof; it is a list of candidates.

# PRE-REGISTERED (written before any minute after Dec 29 was joined with a price)
Chosen for: a physical story, growth above 0 in both halves of the old minutes, as taker AND as maker. The market fell in these weeks, so shorts were flattered: see DRIFT below. Limits are frozen numbers in rm/bookrules.py RULES.
 1 THREE-BOOK DIP       long  FLUID  all three books lean to the buyers (highest 5%) after an hour's fall (lowest 5%)
 2 THREE-BOOK CRASH     long  FLUID  the same, 5-minute average (highest 15%) after an extreme fall (lowest 1%)
 3 HOLLOW TOP           short FLUID  money right under the price is gone while the deeper bids still stand (lowest 5%), price at the hour's high (highest 5%)
 4 LEANING AWAY         short H240   the book has leaned to the sellers for 5 minutes (lowest 5%) at the very top of the hour (highest 1%)
 5 LAST BUYER           short H240   nearly only buyers in the last minute (highest 1%) of a dead calm market (lowest 5%)
 6 NO FLOOR             short FLUID  bids thinner than their hour (lowest 15%) while buyers rush in (highest 1% of 5 minutes)
 7 WALL                 short H240   a wall of offers (highest 1%) and sellers in charge (lowest 5% of 5 minutes)
 8 BITCOIN LEAVES FIRST short H240   Bitcoin's bids go (lowest 5%) while the coin's book on Bybit and OKX still leans to the buyers (highest 15%)
EACH    twice: TAKER and MAKER = 16 tests. Shapes: FLUID = stop 2 hourly swings, once up 2 swings 60% of the best is locked, at most 4 hours; H240 = 4 hours, stop 1.5 swings of 4 hours; stops 0.3 to 3%.
JUDGE   minutes from Dec 31 2026 00:00 UTC, 56 days, one verdict on Feb 27 2027; days are the independent pieces. A rule passes if (a) growth log(1 + 6 x net) a trade is above 0 with a Holm-corrected p <= 5% over the 16, (b) at least 60 moments on 20 days, (c) DRIFT: it beats the same side and shape opened at any other minute of the same coins and days, p <= 5%.
        A passing rule is also shown at 15x (4.5 x net) and as an account with 3 places. Until then the running numbers are shown and decide nothing. A changed rule = a new name.
LIMITS  Independent review and the owner's yes before any money. Really trading these needs the server itself to act within a minute; GitHub is too slow. Funding is left out (at most 4 hours held).

# DRY RUN of the judge on the invention minutes, Nov 10 - Dec 28 (NOT proof: the rules were picked here out of 440,000 tests, so these numbers are flattered)
dry.txt has all 16 lines. Growth a trade at 20x / 15x, maker: Three-book dip +1.77 / +1.36%, Three-book crash +2.91 / +2.22%, Hollow top +1.58 / +1.26%, Leaning away +1.09 / +0.90%, Last buyer +2.31 / +1.78%, No floor +0.58 / +0.47%, Wall +1.09 / +0.87%, Bitcoin leaves first +1.28 / +1.02%.
A good number a trade is not yet a good account: signals of one moment come together and share three places, so "Hollow top" as taker turned $500 into $158 at 20x while its trades grew on average.
