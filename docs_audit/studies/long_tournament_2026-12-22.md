# Long-edge tournament (Dec 22 2026): NO WINNER

Script `long_tournament_2026-12-22.py` (pass rule written in its header before any result), data download `long_tournament_download_2026-12-22.py`, raw output `.out.txt`, numbers `.json`.
Data: Binance USD-M futures 1h bars, funding, spot bars, open interest and crowd/top-trader ratios, Coinbase BTC, stablecoin supply; 24 coins, Oct 2022 - Nov 2026, all free.
Settings picked on Jan 2023 - Sep 2024, judged ONCE on Oct 2024 - Nov 2026 (includes the Oct 2024-Jan 2025 and mid-2025 rises, then the long fall). 0.25% costs + funding paid. Long-style exits (small stop, trailing 2S / 3S or target 3S, up to 72 h). Holm over 12 ideas.

| idea | unseen trades / days | mean per trade | Holm p | result |
|---|---|---|---|---|
| 1 buy the dip in an uptrend | 501 / 188 | -0.67% | 1 | fail |
| 2 breakout with the trend (orb, donchian, 20-day high, compression) | 176 / 56 | -0.24% | 1 | fail |
| 3 strongest coins first (weekly, daily leader) | 139 / 139 | -0.14% | 1 | fail |
| 4 short squeeze (negative funding + price rising, BTC above 50-day, trail 3S) | 437 / 219 | +0.95% | 0.158 | NEAR MISS: raw p 0.013, 3 of 4 periods positive; fails only the Holm bar |
| 5 shorts failing = turn (archive proxy) | 3089 / 173 | +0.40% | 1 | fail (plain 5% low bound < 0) |
| 6 BTC leads, others follow | 1124 / 202 | -0.47% | 1 | fail |
| 7a rule #232 | 634 / 130 | +0.19% | 1 | fail |
| 7b rule #439 | 867 / 131 | +0.42% | 1 | fail (raw p 0.12) |
| 8 rule #551 | 846 / 112 | +0.24% | 1 | fail |
| 9a spot-led buying / bull-lab A | 1528 / 412 | -0.11% | 1 | fail |
| 9b owner's confluence checklist (reduced) | 429 / 190 | +0.15% | 1 | fail |
| 10 post-flush absorption (bull-lab C proxy) | 1483 / 517 | -0.35% | 1 | fail |

No idea passed, so nothing is built as a long contestant (the pass bar is not lowered after the fact). Blitz's current exits did worse than the long-style exits on every idea; the "ride the bull" baseline is negative too.
By market state (unseen, mean per trade): squeeze earns in rising calm +1.6%, rising wild +3.2%, falling +0.9%, loses in sideways -0.1%. Rules #232/#439/#551, the turn proxy and the checklist show the same shape: they earn in trending states and give it back in sideways markets. This is a post-hoc observation, NOT a result; it can only be tested forward.
Not testable free: liquidation bursts (no 2-year history; the Dec 21 liquidation lean keeps its pre-registered forward re-test), the plumbing checklist (macro / options data), the real Arbiter short-failure ledger (only ~6 weeks; the turn idea used an archive proxy of shorts). The old bull lab (rm/labtest_bull.py) cannot be re-run here (needs the Actions-cache panel); its three families were re-tested inside this tournament (A = 9a, B = idea 2 compression breakout, C = idea 10 proxy; asymmetric exits = the trailing exits; bull gates = the BTC-above-50-day filter) and all failed.
Data bug found and fixed after run 1 (spot bar timestamps switch to microseconds in 2025, which emptied the 2025+ data of ideas 8, 9a, 10); run 1 log kept. Independent Opus review of the script: no look-ahead, exit simulation matches a reference on 3,000 random trades, Holm and bootstrap correct; five neutral minor points (about 95 zero open-interest hours, overlapping blocks slightly favour passing).
Forward watch (frozen, judged once, no new settings): squeeze exactly as picked (funding <= -0.01% per 8 h, 6 h rise >= 2%, BTC above its 50-day average, trail 3S); judge on Dec 2026 - Mar 2027 bars when >= 100 trades exist, same pass rule with 1 idea.
