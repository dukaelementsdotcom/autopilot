# The unbiased scan (Dec 30 2026). Rules written before any result
SPLIT   Discovery = entries Nov 12 - Dec 7 (weeks 1-4; trades may run to Dec 10). Validation = entries Dec 10 - Dec 30 that are finished (weeks 5-7). Every threshold is measured on discovery only.
        Honest note: this morning's autopsy looked at the lab's own triggers (and 22 readings inside them) over all seven weeks. The scan below, on every coin and every bar, had not been opened for either half.
TRADE   30% margin at 20x = 6 times the account, both sides; entry one minute after the 5-minute bar closes at Bitget's one-minute price plus half the coin's spread and 0.02%; fees 0.05% a side; funding from Bitget's settlements.
RESULT  log(1 + 6 x net result) of a trade: the geometric growth itself. Positive = the account compounds. Not the average trade, which can be positive while the account shrinks.
MOMENTS every coin (49), every 5-minute bar, both sides.
SHAPES  coin alone: out after 30 min, 1 h, 2 h, 4 h (stop 3 x hourly volatility, 0.8 to 3%), MID, RUNNER, LOCK, TRAIL. Coin against the market (long the coin, short ten large coins, or the reverse; 3 times the account on each side, both sides' costs paid):
        out after 1 h, 4 h, 12 h, 24 h (stop at 3% of the gap), LOCK on the gap.
READINGS about 55, see build.py: price, flow, liquidations, book, depth, open interest and crowd ratios (Binance 5-minute), funding on Binance, Bitget, OKX and Hyperliquid, premium, Coinbase premium, options, volatility, trend quality, clock.
CONDITIONS lowest 5% and 15%, highest 5% and 15% of a reading (over all coins and bars of discovery), and the three highest / three lowest coins of the moment. Singles and ALL pairs. At least 200 moments on 12 days.
TEST A  over the whole scan: the best t over days against the best t of 1,000 random sign flips of whole days (all conditions, shapes and sides together). Survivor = beats 95% of them.
TEST B  the 50 best of discovery (at most 3 with the same reading pair or the same first reading and shape) go to validation, whatever test A says: one-sided p by days, Holm over the 50. PASS = growth above 0 in both halves and corrected p <= 5%.
RANKED BOOKS  long the 3 strongest, short the 3 weakest coins by one reading or by the sum of two, every 30 minutes, held 1, 4, 12, 24 h: same tests, 50 best to validation.
LEARNER one LightGBM per shape taught on discovery with all readings, its surest 1% taken in validation: 4 shapes, Holm.
ACCOUNT every pass is replayed as an account: 3 places, one a coin, 15x and 20x, prices by the minute.
ONLY what passes in both halves is put on paper. If nothing passes: say so, name the closest and the missing data.

## RESULT: NOTHING PASSES
60 readings, 363 conditions, 65,163 singles and pairs, 13 shapes, 2 sides = 1,694,238 tests; 1,466,816 with enough moments.
TEST A (weeks 1-4): best t 3.31; luck alone reaches 3.43 half of the time and stays below 3.85 in 95%. Survivors 0 (p of the best 0.69).
TEST B: the 50 best grew +4.13% a trade in weeks 1-4 and -2.22% in weeks 5-7. 3 of 50 above 0, none with p under 5% even before correction. No candidate passes.
RANKED BOOKS: 26,912 tests; 156 grow in weeks 1-4 (best t 1.55); 19 frozen, 0 of 19 above 0 in weeks 5-7. LEARNER: 1 h +0.33% growth (p 0.28), 4 h -4.43%, LOCK +0.24% (p 0.44), gap 24 h -0.88%.
CLOSEST: short LOCK when Hyperliquid's funding is far above Bitget's (highest 15%) and the premium is in its highest 5%: +0.49% / +0.24% net, growth +2.46% / +0.94%, validation p 0.062 before and 1.00 after correction. (The reading's name says Binance; the code subtracts Bitget's funding.)
Nothing is wired forward.
## Is the scan itself sound? (check.out.txt, peek.py)
97.5% of 400 sampled trades equal the checked simulator within 0.05% (funding is the difference). All 60 readings are identical when every later row is removed. Two crashes were fixed before any validation number was printed (json; ranked books at half size).
POWER, the honest limit: 48 days are few. A typical 1 h condition must earn about 0.5% net a trade to be proven by the whole scan, a 4 h one about 1.1%, a 4 h gap about 0.35%. A planted +1% edge was found in only 5 of 40 tries. So: big, frequent edges are ruled out; small ones cannot be seen in seven weeks.
PERSISTENCE without costs, coin against market: strength in weeks 1-4 and in weeks 5-7 are linked by -0.11 to 0.00; the 500 strongest of weeks 1-4 gave -0.04 to -0.20% afterwards. Not a cost problem: the signals themselves do not last.
COSTS at real spreads average 0.19% a round trip over the 49 coins (0.12 to 0.14% only on the most liquid ones).
MISSING: (1) days. Binance's archive has price, buyers' share, open interest, crowd ratios, funding and premium every 5 minutes for 4 years = 30 times more days, so edges about 5 times smaller become visible; only liquidations and the book are missing there. (2) Minute-by-minute order-book depth: only the hourly average is kept, so real depletion could not be tested.
