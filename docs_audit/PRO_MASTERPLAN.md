# Volvox master plan for the Pro activation (written Dec 3, to run when the owner says Pro is bought)

Status: PLAN ONLY. Nothing here is built or changed by writing this file. It is the brief for a full external review and re-optimisation, to start the moment the owner texts that Pro is bought. Builds on docs_audit/AUDIT_AND_MASTERPLAN.md (Nov 28), INVENTORY.md (Dec 3), AUDIT_OVERVIEW.md, FORWARD_TEST.md and ORCHESTRATION.md.

## 0. Ground rules
- No live trading change without the owner's go, a passing test, the three-window check, and a shadow period.
- Every claim in the review is checked against code, live state, or a run, and says which.
- Each model tier follows docs_audit/ORCHESTRATION.md. Tier 3 only for live-code review.
- Stack, as the code shows it (checked Dec 3, correcting earlier notes):
  - GitHub: Actions (hourly research at :17; fast lane every 5 minutes; daily vault; weekly agent team; many manual studies), Pages (the dashboard), and a state branch holding the memory and records.
  - An always-on server for the guard, reached through the RM_OWN_RELAY secret. The code only sees its address; the November audit calls it an AWS server. Owner to confirm the host and who holds its access.
  - Price relays: Render (main, Frankfurt) and Vercel (backup). Both free tiers.
  - Data APIs: Binance (archive, futures, demo), Deribit, OKX, Hyperliquid, DefiLlama, CFTC, FRED, Yahoo, Polymarket, alternative.me, news feeds, Coinalyze (key), NewHedge (key pending).
  - Model APIs: Groq and Gemini. The hourly research run calls them to generate ideas and analyst notes (rm/ideas.py), and rm/compass.py and rm/agent_team.py use them too. Their cost and free-tier limits are not recorded in the repo; owner to confirm.
  - Telegram bot for alerts.

## 1. Week 1: safety and baseline (no behaviour change)
0. Confirm the guard server's host, the Groq and Gemini plans and their limits, and the Render and Vercel accounts. Record them in the repo (names and places only, never keys).
1. Snapshot the state branch and the current docs, so every later comparison has a fixed starting point.
2. Confirm every workflow in .github/workflows is green or has a known reason. List each schedule: research (hourly, :17), fast lane (every 5 min, guard only), vault (daily 03:23 UTC), agent team (weekly). Record each one's runtime against its timeout (research: 100 min).
3. Check secrets by name only: COINALYZE_KEY, NEWHEDGE_KEY (pending), and the rest. Never print values.
4. Re-verify the open-trade exit path live: a full exit at target for Blitz trades, and the banner text matching the trade's exit rule.
5. Owner to delete the stray /newjs.js file and confirm the Overview numbers.

## 2. Weeks 1–2: full audit, layer by layer
Each layer gets a table: what it is, its source, what reads it, how fresh it is, whether a fixed string or stale value could show, and a verdict (keep, merge, fix, retire).

A. Dashboard. Every tab (Overview, Regime & Blitz, Accounts, Rules, How it thinks, Trades & data, Build board, Help), every number and sentence. Rule: nothing permanent or hardcoded; every value derives from state, with its age shown. Known to check: placeholder leaks (the ⟦TARGET⟧ case), banner wording tied to a trade's flags, dead variables (the unrendered witness line).

B. Workflows and schedules. For each: purpose, what it writes, failure modes, timeouts, concurrency groups, and whether a failed run can leave state half-written.

C. Data collectors. For each source: provider, licence and stated use, coverage, lag, and what happens when it refuses. Lessons to apply everywhere: validate at write time (the ETF table had zero valid rows and went unnoticed for days), check row counts and schemas, and record refusals instead of guessing. Current: Farside refuses automated access; NewHedge waits on the key; trade-flow backfill (BTC and ETH, four days per run) is in progress.

D. Trades and accounts. Arbiter, Blitz, blitz-smart, research trades, the Binance demo mirror, parked records. For each: entry logic, exit logic (target, stop, time cap, guard), sizing, what data feeds it, and whether it is a real test or a record. Check that every account's numbers reconcile with its trade list.

E. Metrics. Every metric the system computes or displays: definition, source, the decision it drives, and whether it has ever been validated. Score each on predictive value, stability across windows, added value over price alone, redundancy, and cost. Verdicts: useful, redundant, noise, harmful. This is the "use metrics as a weapon" scorecard.

F. Code. All modules under rm/ (83 Python modules). Find dead code, duplicates, unused lab modules, and unclear ownership. Check whether tests exist for trade logic and exits; if not, that is the first engineering gap to close.

## 3. Weeks 2–3: evidence (the questions the audit must answer)
1. Long side: the stop study shows longs lost in every regime and exit variant tested. Test long-side features before tuning exits.
2. Shorts: the three-window check gave one candidate, dropping the real-money family from the short side. Shadow test it; do not go live on the candidate alone.
3. Trade flow: once the witness has enough history, run the same exam as every other witness.
4. Pattern lab: none of the five pre-registered hypotheses held across windows. Write new hypotheses before testing, never after.
5. Regime: uptrend coverage is the largest gap. The trade archive is all shorts in falling markets, so uptrend behaviour is unmeasured.
6. Costs: test at 0.1% (current), 0.3% and a funding-stress case before trusting any margin.

## 4. Weeks 3–4: masterplan and re-optimisation
- Objective, set by the owner: return against drawdown. Example: the best return with the maximum drawdown the owner accepts, for example 20%. Write the number down before any tuning.
- Optimise only the parameters the owner has allowed to vary, with walk-forward windows, never on a single exam.
- Acceptance rule: a change must beat the base in every window, with enough trades, after realistic costs.
- Retirement rule: an idea that fails its kill rule twice, or decays in shadow results, is removed and its reason is kept.
- Shadow period before any live change: at least four weeks, unless the owner decides otherwise.

## 5. Deliverables and exit criteria
| Week | Deliverable | Exit when |
|---|---|---|
| 1 | Snapshot, workflow health, live exit check | Every workflow green or explained; exit path confirmed |
| 2 | Layer audit tables A–F | Every dashboard number and metric has a verdict |
| 3 | Evidence results (section 3) | Each question has an answer with its test window |
| 4 | Masterplan v2, shadow plan, owner decisions | Owner has the objective number and the list of live candidates |

## 6. Risks and what I cannot verify
- The exam periods overlap in some windows; treat small gains as tentative.
- Binance and other archives can change format; the collectors need format checks.
- Paper results are not live results. Fills, funding and slippage on real accounts can differ.
- Plan limits and model availability are the owner's to check; this plan does not depend on them.
