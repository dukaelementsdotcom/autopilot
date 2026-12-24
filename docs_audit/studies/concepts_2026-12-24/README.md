# EIGHT CONCEPTS NO CHART SHOWS (Dec 24 2026, Opus 5.6). Written BEFORE any result was read
Owner: "find trading patterns, new indicators, new correlations for the cryptos we trade ... your own ... also combinations ... traded daily ... no brute force".

**What everybody misses.** RSI, MACD, Bollinger, moving averages and patterns are all the same input: ONE coin's past PRICE. They cannot see (1) whether the orders waiting in the book are honest, (2) who holds the positions and whether that crowd still behaves as it always did, (3) whether a coin's move had a reason at all. Each concept below compares what HAPPENED with what SHOULD have happened; the surprise is the signal.

Data: the coins Volvox trades (config.COINS), 5-minute bars, Binance's order-book depth (30-second snapshots, 1% to 5% from the price) and its positioning file (open interest, long/short of all accounts and of the top traders), Jan 2023 to Dec 23 2026.

1. **HEALING**. Like a wound: after a sharp 15-minute drop, do buyers put their orders back within half an hour? After a sharp rise, do the sellers? Coins whose buy side heals better than the sell side have a real owner underneath: buy; the opposite: short. (last 24 h, orders within 1%)
2. **KEPT PROMISES**. An order 2% below the price is a promise. When price falls towards it, does it stay or run away? Compare the orders that are there with those that were promised one hour earlier at the same price. Buyers keep theirs and sellers run: buy; mirror: short. (last 48 h, hours that moved 0.4% to 3%)
3. **HABIT BREAK**. The small crowd has a habit: it buys dips and sells rises. Measure each coin's own habit over 7 days, predict what the crowd should have done in the last 24 h, compare with what it did. Crowd buys far MORE than its habit: short; far less: buy.
4. **WEIGHT PER HEAD**. Among the top traders compare how much an average long carries with how much an average short carries (positions ratio / head count ratio). Follow the side whose weight per head grew over 24 h.
5. **NO REASON**. Each coin sings in a choir (its 6 most similar coins). When it leaves the tune over 8 h, ask for a reason: unusual volume, positions opened or closed. No reason: it comes back to the choir. Good reason: it goes on.
6. **EXIT DOOR**. How many times the open positions fit through the orders within 2% = how narrow the door is. When the door is much narrower than usual for the coin, the side that is losing (price against the average entry of the positions opened in the last 3 days) cannot leave quietly: trade against the losers.
7. **LOADED STANDOFF**. Many new positions in 12 h while the price stands still: both sides are loaded. The first hour that breaks out by more than 1.5 normal hours traps one side: follow it.
8. **THE TRIBUNAL** (the combination). Three witnesses who cannot talk to each other: the BOOK (1, 2), the CROWD (3, 4), the CHOIR (5, 6). Trade a coin only when all three point the same way; strength = their sum.

## Test
- Decisions at 00:00, 08:00, 16:00 UTC on finished 5-minute bars; filled at the open 5 minutes later. Ideas 1-6: long the 5 strongest, short the 5 weakest coins, equal money. 8: at most 5 a side, only coins where all three agree. 7: event by event. Held 8 h or 24 h (the only setting tried).
- Coins need $20m a day over the last 7 days. Costs 0.14% a round trip (0.05% fee twice, 0.04% spread and slippage), funding left out for holds of 8 to 24 h and stated.
- EXPLORE Jan 2023 to Dec 2024. If the explore years say the direction is the opposite, it may be turned round ONCE, and that is written down. Then FREEZE, commit, and open Jan 2025 to Dec 23 2026 ONCE.
- PASS = Holm over all judged concepts, one-sided p <= 5% on weekly results, and 2026 above zero. The judge years were used on Dec 24 for other ideas (hourly prices, funding, gaps); depth and positioning were not opened then. Correction, still before any result: the Arbiter's witness 'book' (rm/book.py) already uses the AMOUNT of depth on each side, and other witnesses use positioning; how the book REACTS (1, 2), the crowd against its own habit (3) and the combinations are new here.

## What the explore years (2023-2024) said (explore.out.txt, door.out.txt, doorway.out.txt)
- Before costs, four concepts point the predicted way beyond luck: EXIT DOOR (t 4.8), NO REASON (3.8), HABIT BREAK (2.9), WEIGHT PER HEAD (2.8). HEALING weak, KEPT PROMISES and LOADED STANDOFF nothing. Only the Exit Door earns more than its costs alone.
- **The door is the point, not the trend**: the same loser measure earns 70% a year before costs when the door is narrow and 6% when it is wide. Plain 3-day momentum mixes both.
- The Tribunal (all three bodies agree) does not beat its costs. "The door decides whether a deviation returns" is wrong for the wide half.
- "Patient" holding (a coin enters with the 5 strongest and leaves when it is no longer among the 12 strongest) saves costs for the Exit Door; it was added on the explore years.

## FROZEN (committed before 2025 was opened). Three are judged, Holm over 3; plain momentum and the wide door are shown for comparison only
1. EXIT DOOR: score 6, 5 long and 5 short of the liquid coins, decided every 8 h, patient (in: top 5, out: below top 12).
2. WITNESSES IN THE DOORWAY: (HABIT + WEIGHT + NO REASON, each scaled over the coins) x how narrow the door is (0 when it is wider than usual), same holding.
3. HALF AND HALF: half the money in each.
Judge: Jan 1 2025 to Dec 22 2026.

## VERDICT (judge.out.txt, opened once): all three FAIL after costs
Exit Door +40.5% a year before costs (t 1.95), -1.2% after; 2026 +15%; most of it from the SHORT leg (+31%). Crowd witnesses and choir: gone in 2025-2026.

## SECOND USE, written before looking: THE DOOR AS A FILTER ON THE ARBITER'S SHORTS (no extra fee)
Calls: every resolved graded short in the Arbiter's own live record (shadow + ledger, the same list the side switch uses). Door score of the coin at the hour of the call (bars before it only).
Rule: a short is "through the door" when the score is below 0 (the longs are losing AND the door is narrower than usual). Everything else (0 or above) is "no door".
Question: do shorts through the door win more often against break-even than the rest? One number per market move (6 h blocks), difference of means, one-sided. Worth racing if the difference is above 0 with p <= 0.10; nothing goes live from this.

Result on the live record: through the door +0.34% a call (90 calls, 34 moves), the rest +0.16% (320 calls), difference p 0.26: too few moves.
SAME QUESTION ON THE OLDER CALLS (written before looking): archive ledger_hist + ledger (Aug 21 to Dec 11 2026, odds the brain gave to hours it had not seen, 6-hour grid). Calls = shorts whose odds were at or above break-even, one per coin and 6 h. Same split, same test, same bar (p <= 0.10). Longs shown as well.

Second sample: 628 calls through the door won 75%, 2,368 others 72%, difference p 0.28. The door does NOT sharpen the Arbiter's shorts. Closed.

## CHEAPER TRADING AND THE JAM (cheap.out.txt)
Limit orders: 2025-2026 goes from -1% to +10% a year, not enough alone. By strength of the door: below 2 nothing in either half; 2 and above +16 to +40 bp over 24 h in 2023-2024 and +22 to +42 bp in 2025-2026 (against the average coin). CAUTION: the step at 2 was read off a table that showed both halves, so 2025-2026 is no longer a clean judge for it. Only a forward record can prove it.
**JAMMED DOOR** (one version, written before it was run as trades): a coin is entered when |score| reaches 2 (score above 0 = buy, below 0 = short), left when |score| falls below 1 or the sign turns, checked every 8 h, held at most 3 days. Every trade is the same slice. Hedge = the same money in Bitcoin the other way. 0.14% a round trip, Bitcoin hedge 0.10%.

## JAMMED DOOR, results (jam.out.txt, jam2.out.txt, live_check.out.txt)
| | 2023-2024 | 2025-2026 |
|---|---|---|
| longs (shorts are trapped), after 0.14% | +0.80% a trade, 1,489 trades, 38% won, weekly t 2.46 | +0.75%, 1,272 trades, 35% won, t 1.47 |
| the same against the average coin | +0.44% (t 2.3) | +0.36% (t 1.9) |
| longs without the best 1% of trades | +0.21% | +0.19% |
| shorts (longs are trapped) | -0.30% | -0.19% |
Every year positive for the longs (2023 +0.13%, 2024 +1.36%, 2025 +0.26%, 2026 +1.34%). Hedged with Bitcoin: +0.22% / +0.46%, 2023 negative.
Weak points: a third of the trades win and a few large winners carry it; reading it once a day and trading it 10 hours late kills it in 2025-2026; a 4.5% stop (20x) takes most of it away. The threshold 2 and "longs only" were chosen after both halves had been seen, so NOTHING here is proof.
Live version: positions from OKX and depth from our own Binance recorder, both hourly (rm/door.py). Against the archive in December: correlation 0.79, 28 of 34 archive jams found, but 70 instead of 34 alarms, so the live rule is looser than the one tested.
Races forward as idea JAM in rm/inventions.py from Dec 24 2026, own 5% error budget, looks at 60, 120, 180 trades.
