# Helpers and confluence for The Draft (liquid) and Surest First (Dec 30 2026)
Asked by the owner. Rules written before any result. No live lane is changed by this study.
TRADES   The Draft with the floor ($25M, 0.15%), filled at the hour; Surest First as taken, 1.5 minutes late (live: half a minute). Real book costs at $200, real minutes (liquidity_2026-12-30/rep2.parquet).
HELPERS  each fixed in advance as "good" when:
 1 SURE      its own forecast is in the upper half of its lane's 2025 trades
 2 AGREE     the other strategy opened the same coin on the same side in the last 24 hours
 3 COMPANY   at least two other trades of the same lane opened on the same side in the same hour
 4 FUNDING   the last funding payment before the entry pays us, or costs nothing (not among the learner's readings)
 5 BOOK      in the five minutes BEFORE the entry the book within 1% leans our way (more bids for a long, more offers for a short) (not among the readings)
 6 FRESH     the same coin and side did not end in a loss in the last 72 hours
 7 CALM BTC  Bitcoin moved less than 1% against our side in the last four hours
JUDGE    net a trade, good against not good, weeks as pieces (2,000 bootstraps). 2025 chooses (good better than bad, one-sided p <= 5%), 2026 confirms (same sign, one-sided p <= 5% after Holm over what 2025 chose). Only a helper that passes both may become a filter, as a new paper version. CONFLUENCE: the number of good helpers, same judge.

# RESULTS (Dec 30 2026; out.txt)
AUDIT   last 24 h: 291 runs each (one every 5 minutes, longest gap 5.4), no missed reading, no errors. Entries after the hour: The Draft 81-94 s, Surest First 30-35 s. The learner needs one feed (Vercel); the other one (Render) is refused by Binance at the moment (HTTP 418), so it is no backup.
LATENESS (real book costs, $200)   The Draft: at the hour +0.61%, 1.5 min late +0.31%. Surest First: at the hour +1.01%, 1.5 min late +0.81%, 5.5 min late +0.59%.
HELPERS  none confirmed. 2025 chose only SURE in both lanes (p 0.016 and 0.018); 2026 has the same sign but p 0.40 and 0.37. AGREE, COMPANY, FUNDING, BOOK, FRESH, CALM BTC: not chosen. CONFLUENCE (5 or more good): p 0.31 / 0.55 for the Draft, 0.44 / 0.50 for Surest First.
         So no filter was added. Both lanes already take the surest first when places are short. AGREE could not be judged for Surest First in 2026 (12 trades); FRESH and CALM BTC there had fewer than 30 trades on one side.
DONE     rm/liquid.py asks coins that did not answer once more inside the safe minutes (technical, before its first draft; no rule changed).
