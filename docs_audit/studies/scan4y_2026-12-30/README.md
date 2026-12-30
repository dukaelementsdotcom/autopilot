# The four-year scan (Dec 30 2026). Rules written before any result
DATA    Binance's public archive, USDT futures, 5-minute bars with the buyers' share, open interest and crowd ratios every 5 minutes, premium index, funding. Nov 2022 - Nov 8 2026. The seven burned weeks (from Nov 9 2026) are not used.
SPLIT   Discovery Nov 1 2022 - Oct 28 2024 | Validation Nov 1 2024 - Oct 28 2025 | Final Exam Nov 1 2025 - Nov 5 2026, opened ONCE, only for what passed validation. Every threshold comes from discovery. The gaps let 72-hour trades finish.
        Honest note: the Draft and Surest First were judged on 2025-26 with hourly data. This 5-minute scan has not been opened on any of these years; "untouched" means untouched by this scan.
COINS   FULL = the 50 most traded coins of the month before, as they were then, dead ones included (today's list would be survivors only). LIQUID = the 10 most traded of the month before. Stablecoins and tokenised shares left out.
TRADE   30% margin at 20x = 6 times the account, isolated, both sides. Entry at the open of the next 5-minute bar. Costs of a round trip 0.12% for the 10 liquid coins, 0.19% for the others; real funding. Inside a bar that touches stop and target the stop counts.
RESULT  growth = log(1 + 6 x net result). 15x (4.5 times) reported for whatever passes.
SHAPES  coin alone: 1 h, 4 h, 12 h, 24 h (stop 3 x hourly volatility, 0.8 to 3%), MID, RUNNER, LOCK, TRAIL, ADAPT (stop 2 x and target 5 x hourly volatility, stop 0.5 to 3%, 24 h). Coin against the ten liquid coins: 1 h, 4 h, 24 h, LOCK (stop 3% of the gap).
MOMENTS every coin of the month's list, every 15 minutes (every third bar; survivors are repeated on all bars).
CONDITIONS lowest / highest 5% and 15% of about 42 readings, three highest / lowest coins of the moment, clock; singles and all pairs. At least 300 moments in 40 of the 104 weeks.
TESTS   whole WEEKS are the independent pieces. A: best t of the scan against 1,000 random sign flips of weeks. B: the 50 best per universe (each pair of readings at most 3 times, each reading at most 3 times per shape) go to Validation: Holm over the 50. Passing = growth above 0 and corrected p <= 5%.
        C: whatever passes goes to the Final Exam once: growth above 0 and Holm p <= 5% over those that got there.
ALSO    ranked books (3 strongest against 3 weakest of FULL, singles and pairs of readings, 4, 24 h, hourly) with the same three steps; one learner per shape (4 h, LOCK, gap 24 h), taught on discovery, its surest 1% in validation, Holm over 3, then the exam.
PROMOTION only what passes all three goes on paper, and only if an account with 3 places, one a coin, grows at 20x in all three periods.

# RESULTS (Dec 30 2026)
                              FULL (50 coins)      LIQUID (10 coins)
Discovery, valid tests        881,244              864,032
 growth above 0 after costs   2,311 (0.3%)         7,768 (0.9%)
 best t                       3.16                 3.10
 best t that luck gives       3.69 middle, 4.36 at 95%   3.83 middle, 4.43 at 95%
 TEST A survivors             0                    0
Validation, the 50 frozen
 growth above 0               10 of 50             13 of 50
 p < 5% BEFORE correction     0                    0
 TEST B passes                0                    0
 average growth a trade       +2.16% -> -1.03%     +2.04% -> -1.21%
Final Exam                    NOT OPENED, nothing qualified. Its readings and trades were never even built; the year stays sealed for a later idea.
Ranked books 3 v 3            6,724 tests, 1 above 0 in discovery (+0.30%), validation -1.29%: 0 pass
Learner, surest 1%            4 h -0.90% / -0.93%, LOCK -0.23% / +0.11%, gap 24 h -1.21% / -1.96% growth a trade (FULL / LIQUID): 0 pass
Survivors: none. Growth at 20x and 15x of a survivor: there is none to report. Nothing was promoted, nothing on paper was changed.
Nearest of the 100 in validation (NOT a finding, p before correction above 5%): LIQUID short RUNNER, 3 weakest coins of the last 4 h while volatility is at its lowest against the week: net +0.34%, growth +1.15% at 20x, +1.02% at 15x, t 1.1.
CHECKS  299 trades recomputed separately from the raw files: 0 different. Future removed: no reading changes (2 months). Planted edges, shares found and passed through validation: 0.3% net a trade 24 of 60 FULL / 30 of 58 LIQUID; 0.5% 35 of 60 / 41 of 58; 1.0% 57 of 60 / 54 of 58. So an edge of 1% a trade in these conditions would almost surely have been seen; one of 0.3% can hide.
CORRECTIONS  1) Before any validation number was seen: whole-market readings were also ranked coin against coin (meaningless), and the hourly clock of the books was 5 minutes off; discovery was repeated. 2) After the learner's first validation look: coins without prices had taken places in its surest 1%; removed, all three still fail (LOCK FULL +0.27% before, -0.23% after). 3) Ranked books carry no stop (the six places share the margin).
SCOPE   Singles and pairs of 44 readings of 5-minute prices, takers, open interest, crowd, premium and funding with 13 shapes. It says nothing about the order book, liquidations, or rules of another build (Draft, Duels, Surest First, Chairs, Gen-2 keep running on their own forward record).
FILES   build4.py, scan4.py, books4.py, check4.py, peek4.py; picks_*.json (frozen lists with validation numbers), books.json, d_*.log
