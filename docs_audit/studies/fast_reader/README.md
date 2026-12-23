# Fast reader: simulation before launch (Dec 23 2026)
Real code (follow, enter, walk, close, both readers) on fake 5-minute markets: 14 coins, common market factor, fat tails, volatility waves, about 16 signals a day in waves. No real result was used.
`python3 docs_audit/studies/fast_reader/sim.py` from the repo root runs one market.

| world | markets | fast reader, median days to a pass | 30/60/90 exam (half budget), median days |
|---|---|---|---|
| no edge, 21 days | 90 | 0 passed | 0 passed |
| +0.6% extra move after a signal (0.14 / 0.33 / 0.40% net a trade), 45 days | 24 | 37 (67% found) | more than 45 (33% found) |
| +1.0% (0.30 / 0.74 / 0.79%) | 24 | 12 | 16 |
| +1.6% (0.41 / 1.20 / 1.42%), 30 days | 24 | 7.6 | 14.7 |

No-edge worlds: family evidence ever reached 5 / 10 / 20 in 8.9% / 2.2% / 1.1% of them (allowed: 20% / 10% / 5%). A pass needs 280.
Two drafts were thrown away: fixed stake sizes, and a family score over the 3 full exits (up to 72 h). Both kept the guarantee but were slower than the exam.
90 worlds cannot measure a 2.5% rate exactly; the guarantee comes from the mathematics (Ville), the simulation only checks the code.
