# Full-data Arbiter (owner, Dec 8)

One shadow contestant, `full-data`, in `rm/fulldata.py`. It asks the Arbiter's question (reach +2% before the stop within 48h, per side, same candidate rows) but listens to every collected source, not 9 families.

## What it does
Each source gets a vote. A vote is a "lean" = logit(opinion) - logit(base rate): positive = bias for, 0 = neutral. Votes are weighted by what the past shows, and the weighted votes become the odds.
It is an odds contestant (like `witness-*`): scored on the live ledger against the champion by the existing sequential test. It has no account and never trades.

## Inputs (all auto-discovered, nothing hand-listed)
- The Arbiter's own 9 groups (positioning, flow, trend, volatility, leverage, real money, mood, invented, similar moments), taken from the trained brain.
- One extra voice per measurement group in the panel: every entry in `witnesses.WITNESSES` (macro, onchain, sectors, global, mood, flows, book, liq, cvd, xoi, shock, recorder, whales, news, evolved `evo*`, every `auto-*` table), the trend reader `p_mtrend` (group "regime"), and any other unclaimed `w_*` / `e_*` column (grouped by prefix). A new collector gets a seat on the next run.

## How weights are learned
1. Per group, per side: a small, heavily regularised gradient-boosted model on the discovery years, only where its evidence exists.
2. No evidence (no history, or no data this hour, or a source that errors) = lean exactly 0 (neutral).
3. Voices that move together (|corr| > 0.85 on validation) are merged and share one vote.
4. An L2 logistic combiner on the voices. Its strength C (0.003 to 0.5) is picked by time-ordered walk-forward folds on the validation year, with a 48h purge. Noisy voices shrink toward 0.
5. Groups with too little history for step 1 (our own recordings, young tables, whales, news) learn from the Arbiter's live scored candidates: an L2 correction on top, trained on the earlier 70%, examined on the later 30% (2-day gap). Used only if not worse on that later 30%, refit daily.

## Validation and look-ahead
- Windows: discovery | 48h purge | validation | 48h purge | final exam | 48h before the newest labelled hour. The final exam is frozen and never used for fitting or for C.
- Macro and on-chain are shifted a further 24h (FRED / Coin Metrics publish after the date they carry). `p_mtrend` is built on the same hour's close, so it is shifted 1h.
- Leak scan before training: a column whose rank correlation with the same-hour return or the next-24h return exceeds 0.25 is dropped and listed in `R["fullData"]["leaksDropped"]`.

## Costs
Exam, margin choice and breakeven use `R["costs"]["default"]` (fallback 0.35%), not `config.FEE` (0.1%). Returns are restated by `ret + FEE - measured`. The Arbiter is examined on the same rows at the same cost (`vsArbiter`).
Live grading uses the champion's bar so the race is fair; set `fulldata.LIVE_GRADE_AT_MEASURED_COST = True` to grade it at the measured cost too (stricter, fewer A calls).

## Cadence and budget
- Heavy fit: with the Arbiter's weekly retrain (or when a new source appears and the model is 2+ days old). Estimated 3-5 min once a week, only if 8+ min are left in the run.
- Daily: refit of step 5 (about 10-20 s). Hourly: the lean export (about 1 s). Peak RAM added: under 1 GB (row caps: 80k per group, 50k validation, 40k exam).
- A failed fit is stored and retried daily; the contestant then simply does not race.

## Output (`R["fullData"]`)
`trainedAt`, `fee`, `weights` {factor: {strength, long, short}}, `bySide`, `voices` (who shares a vote), `exam` (per side), `vsArbiter` (log-loss gain, monthly result, trades, cost used, `better`), `lean` (current signed vote per factor, logit units), `recent` (step 5 result), `groups` (state: history / short / no data), `leaksDropped`.

## Graduation
It races under `challengers.evaluate` (>= 40 independent moves, >= 10 days, z bar for the field). If it earns promotion it goes to `R["promotionPending"]` for the owner; only the owner adding it to `OWNER_PROMOTIONS` changes the champion config. Nothing in `fulldata.py` writes `R["champ"]`.

## Cannot do yet
- Champion-rule votes are not inputs: they are not panel columns and were chosen on the same years (leakage; referee.py says "shown, not learned from"). Evolved voters (`e_*`) are included once staged.
- Short-history sources (about 3 weeks of recording) have no discovery-year model; they only get the small ledger-based correction, so their weight is modest until history grows.
- Weights are for 6-hour-grouped, correlated candidates; the walk-forward C choice does not correct for that.
- One brain per side; no per-market-state weights.

## Not verified without the raw data cache
Tested only on a synthetic market (`rm/test_fulldata.py`, 8 tests, about 12 s) and the syntax of the hooks. Not verified on real data: wall-clock and RAM of the weekly fit (estimate above), the real leak-scan false-positive rate (threshold 0.25 may drop a legitimate strong column; check `leaksDropped`), the exact column coverage of each group, and whether it beats the Arbiter at 0.35% cost. It activates by itself in the next GitHub run after the next brain retrain (or immediately if a brain exists: the first run fits it).
