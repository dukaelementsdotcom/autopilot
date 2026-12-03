# Volvox inventory: what each piece is, and whether anything reads it

Step 1 of the master plan (Dec 3). Checked from the code, not from memory. "Reads" means another module imports it or a workflow runs it.
Status key: **FEEDS** = changes trades · **TRADES** = a trading account · **STUDY** = run by hand, changes nothing live · **DISPLAY** = shown on the dashboard only · **WRITTEN, NOT READ** = saved, nothing acts on it · **DEAD** = nothing reads it.

## 1. Data sources (collectors and feeds)

| Source | Module | Status | Consumer |
|---|---|---|---|
| Exchange hourly bars and live feed | fetch.py | FEEDS | feature panel (every family, every rule) |
| Market extras | fetch_ext.py | FEEDS | features.py |
| Spot prices and Hyperliquid premium and funding | fetch_more.py | FEEDS | features.py: "leverage" family (hlprem, hlfund24) |
| Recorder, macro, on-chain, whales | collect.py | FEEDS via witnesses | livew.py witnesses (only once a witness is trained) |
| News headlines | collect.py → livew.py | TRAINED, NOT ADMITTED | news witness has a model but failed its test (later 30%: long 0.880 vs Arbiter 0.732). Not in the Arbiter's weights |
| Order book | book.py | FEEDS via witnesses | witnesses.py (trained per run) |
| Liquidations | liq.py | FEEDS via witnesses | witnesses.py; also judge.py, referee.py |
| Options (Deribit) | deribit.py | FEEDS | compass.py, livew.py, fetch_ext.py |
| Exchange-flow / open interest series | xoi.py | FEEDS via witnesses | witnesses.py |
| **ETF flows (NewHedge)** | collect_more.py etf | FEEDS once the NEWHEDGE_KEY secret is set (witness auto-etfflows, lagged one day). **Licence note:** NewHedge terms say "informational, research, and non-commercial use only… not intended for trading or decision-making". Owner decision, Dec 3: paper trading only; the paid plan follows once the system earns money. Confirm the terms before any real-money use |

## 2. Feature families and the Arbiter's brain

| Item | Module | Status |
|---|---|---|
| Feature panel (every causal column) | features.py | FEEDS (Judge, all families) |
| Seven families: positioning, flow, trend, volatility, leverage, real money, mood | referee.py FAMILIES | FEEDS (one HGB model each) |
| Similar-situations family (nearest neighbours) | referee.py | FEEDS |
| Combiner, safety margin, grades S/A/B | referee.py train, _cands | FEEDS (this is the Arbiter's decision) |
| Witness families (extra families) | witnesses.py, livew.py | FEEDS only once admitted. **None is admitted now**: macro, flows and shock failed their exams; news and the rest are challengers or not admitted. The Arbiter's current brain has 9 weights only (7 families, invented, similar) |
| Trend reader | compass.py | FEEDS (shorts gate in _cands; contestants) |
| Tide reader | tide.py | FEEDS to the tide contestant only |
| Regime (BTC trend × volatility) | referee.regimes() | FEEDS (rule trust, unfamiliar keys, side overrides) |
| Structural break detector | bocpd.py | FEEDS (long unlock in side_live) |
| Macro and micro regime vote | regime_vote.py | DISPLAY |

## 3. Rules (the research output)

| Item | Module | Status |
|---|---|---|
| Idea sources (invented measurements, AI researcher and analyst, evolution, lists, exploration) | run.py, ideas.py, blocks.py | FEEDS (the test queue) |
| Test statuses: candidate, validated, champion, twin, near, dead | run.py promote, dedupe | FEEDS for champions only |
| Champion votes (±0.3 logit, per regime trust) | referee votes(), ctx_votes() | FEEDS |
| Rule trust per regime, 30-day trend, state-change log | referee trust_tables | trust FEEDS; trend and log WRITTEN, NOT READ by weighting |
| Witness models (per run, one at a time) | witnesses.maybe_fit | FEEDS |
| Invented measurements lifecycle | run.py lifecycle | FEEDS (computed from the next run) |

## 4. Contestants and accounts

| Item | Module | Status |
|---|---|---|
| Contestant registry (one change from the champion) | challengers.registry | FEEDS (creates the accounts) |
| Sync, park, restore, review (duplicate, stalled, losing) | challengers.sync, review | FEEDS (accounts) |
| Promotion to champion | challengers.promote | FEEDS |
| Blitz stream (Arbiter's graded calls) and arms | shorts.py _stream, _blitz | TRADES |
| Blitz arms: v2 control, rotation, smart exits, shorts controls | shorts.py | TRADES |
| Forward test (shorts 12h vs active) | challengers, FORWARD_TEST.md | TRADES (frozen spec) |
| Legacy accounts retired Nov 13 | run.py retire_accounts | archived |

## 5. Records (what is saved)

| Record | Written by | Read by | Status |
|---|---|---|---|
| Ledger (scored calls) | referee | study_*, exit and loss studies, ruleTrust | FEEDS research |
| Per-trade learning record (tradefeatures archive) | referee _close | tradepatterns only | WRITTEN, NOT READ by the Arbiter |
| Pattern summary (R.tradePatterns) | referee step | report Trades & data tab | DISPLAY only |
| Rule state-change log (R.ruleLog) | referee trust_tables | report Rules tab | DISPLAY only |
| Contestant review (R.contestantReview) | challengers.review | report | DISPLAY only |
| Parked records (R.parked) | challengers.park | report, restore | keeps closed accounts |

## 6. Dashboard tabs (report.py)

| Tab | Status |
|---|---|
| Overview | DISPLAY |
| Regime & Blitz | DISPLAY. Shows the regime readers, but no trade reads these numbers (trades use the separate regime function) |
| Accounts | DISPLAY |
| Rules | DISPLAY (trust and log, not weighting) |
| How it thinks | DISPLAY |
| Trades & data | DISPLAY (pattern summary, not read back) |
| Build board | DISPLAY |
| Help | DISPLAY |

## 7. Studies and lab modules

- **Manual studies** (workflow, change nothing live, results in rm/studies/): study_exits, session_study, short_sweep, smart_study, exit_policy_study, loss_cap_study, profit_stop_study, level_study, planner, vault, walkforward, sweep, regime_backtest. Keep; they are the test bench.
- **Unreferenced lab modules** (no importer, no workflow): agent_rule, test_gate, and the labtest_* files with zero references (labtest_ai, labtest_deepseek, labtest_demo, labtest_demoread, labtest_exits2, labtest_gates, labtest_gold, labtest_liq, labtest_long, labtest_newwit, labtest_pace, labtest_reading, labtest_scalp, labtest_tide, labtest_universe, labtest_xs2, labtest_xs3). **Candidates to archive**, not delete, pending the owner's review.

## Gaps this inventory shows (feed into the plan)
Checked 3 Dec against the live state (snapshot 2 Dec 23:41 UTC):
1. ETF flows: a live challenger witness, not admitted. It joins the Arbiter only by passing the same exam as every other witness.
2. News: trained but not admitted (fails the later-30% test). Nothing to train; the test decides.
3. Witnesses in general: collected data reaches trades only through admitted witnesses, and none is admitted. The Arbiter's brain is the 9 weights listed under §2.
3. Per-trade learning record and pattern summary: written, not read. Needs a path into rule candidates and contestant proposals.
4. Rule 30-day trend and state-change log: written, not used in weighting.
5. Regime & Blitz and regime vote: labelled as display, or driven by the same regime function trades use.
6. Unreferenced lab modules: archive after review.
