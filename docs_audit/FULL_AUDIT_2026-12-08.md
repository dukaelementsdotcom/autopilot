# Volvox full audit, 8 Dec 2026 (read-only, nothing changed)

Scope asked by the owner: the UI and every tab, everything built, every dataset collected or claimed, every server and connection, every API, every AI model (Groq, Qwen, Gemini, ...).
Method: six parallel read-only audit agents (tier 2 Sonnet x5, tier 1 Haiku x1, per docs_audit/ORCHESTRATION.md; no tier-3 call, because nothing live changed). I re-checked every HIGH item below against the code or the live state myself (marked ✔ checked). This completes the parts the Dec 6 audit could not finish (decision path, workflows, dashboard).
Code: main @ 87d15a1 (unchanged since the Dec 6 audit). State: state branch @ c271be1 (8 Dec 11:36 UTC).
Detailed agent reports: docs_audit/audit_2026-12-08/A_ui.md, B_decision.md, C_workflows.md, D_infra_ai.md, E_data.md, F_code.md.

## Totals
| Area | HIGH | MED | LOW | Report |
|---|---|---|---|---|
| A. Dashboard, all 8 tabs | 4 | 7 | 6 | A_ui.md |
| B. Decision path (accounts, entries, exits, sizing) | 4 | 9 | 7 | B_decision.md |
| C. Workflows, schedules, health, alerts | 3 | 5 | 6 | C_workflows.md |
| D. Servers, connections, APIs, AI models | 3 | 8 | 6 | D_infra_ai.md |
| E. Data claimed vs collected | 3 | 6 | 5 | E_data.md |
| F. Code inventory, tests, branches | 1 | 2 | 9 | F_code.md |
| Total | 18 | 37 | 39 | |
Plus the 28 data-layer findings of Dec 6 (FULL_AUDIT_2026-12-06.md §2): still present, except #8 (OKX funding NaN), which is refuted (0 NaN in 52,354 rows).

## 1. The ten things that matter most

1. **Paper results assume costs about 3.5x lower than measured.** ✔ `config.py:12` FEE = 0.1% per round trip, no funding. The system's own cost record (`referee.costs`: 0.35% round trip, 0.294% average entry slippage) is read by no code. The champion's current edge is about 0.03% of notional (XRP short: probability 0.688 against break-even 0.683), so at measured costs most relaxed-bar B-grade trades lose money. (B)
2. **The Blitz headline (+374%, about $2,370) rests on 20x leverage with stops up to 4%.** ✔ `challengers.py:73`, your Nov 22 design, which lifts the 8% risk ceiling for this account only. The Blitz Lab arms with the same entries and target but capped leverage all sit at or below about $500. The dashboard shows the number with no caveat, and the "no path can exceed 8% risk" text is wrong for Blitz. (A, B)
3. **Possible wipe of the live paper accounts.** ✔ `research.yml:64-68`: if `git ls-remote` fails briefly, the run starts from an empty `state/` folder and force-pushes that over the state branch. The state branch is one force-pushed commit with no history, and the daily vault does not back up memory.json. No sign it has happened. (C)
4. **The schedules depend on cron-job.org and your personal GitHub token.** 901 of 910 fast-lane runs and the hourly runs are `workflow_dispatch` calls from outside. GitHub's own cron fires only a few times a day. Nothing alerts when the outside dispatcher stops, and `health.py:179` excludes "hourly runs happen" from alerts. ✔ A research run has also been stuck "queued" since 7 Dec 19:17 UTC (run 47899882283). (C)
5. **You get no alerts.** `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` and `NEWHEDGE_KEY` are empty in the run environment. Health has shown FAIL for 14+ runs, and the only signals are GitHub failure e-mails and daily issue #24. (C)
6. **Shadow accounts don't reconcile with their trade lists.** In 10 accounts: `alloc` +103.70, `runner` -61.00, `shorts-12h` -40.71, `weekpace` +38.06 are not explained by any trade. (B)
7. **Four dashboard panels are wrong or always empty.** ✔
   - "Signals now" reads `mem["account"]` and `mem["team"]` (`report.py:843`), and neither key exists, so it shows 0 signals with 27 champions.
   - "What the closed trades show" reads `D.tradePatterns` (`report.py:244`), but the data is under `D.referee.tradePatterns` (`:943`, n=236), so it always says nothing has closed.
   - The research-trade tiles show 235 trades against 430 real ones (limit=80 per rule, `report.py:824,837`).
   - The Blitz smart-exits header shows "undefined", with 15 closed against 29 and a wrong start date.
   - Overview "Healthy / Needs you: Nothing" ignores the failing self-check. (A)
8. **The backup relay is dead and the main relays are open.** ✔ Vercel `btc-relay-two.vercel.app` returns HTTP 402 (deployment disabled), while health.json still lists it. ✔ The relay key check is optional (`server.js:12`), and the Render relay has no key, so all its routes are open. The AWS guard server (13.48.108.50, published on the public dashboard) uses plain HTTP, so the relay key and the Binance demo key travel in clear text. Its daily cron pulls server.js from main, unpinned, and it reports "aws-stockholm" while aws-setup.sh says Frankfurt. (D)
9. **Look-ahead in some backtests.** The trend and tide readers and the `p_mtrend` column use the same hour's close, so the gate and tide-mix backtests carry a one-hour look-ahead. FRED macro series are assumed known a day early (the dollar index up to a week). Signals are scored at the hour open but filled 1-2 h later. All 62 live trades are shorts from one falling market, the short exam has 6 trades, and the short margin sits at the 0.15 grid ceiling. (B)
10. **No tests guard trade or exit logic.** referee, guard, fast, demo, account and judge have no tests. The only test (`test_gate.py`) covers one function and no workflow runs it. Evolved voters are auto-staged into the live feature panel without human sign-off. (F)

## 2. AI models: what is actually used
| Where | Provider and model | How often | Status |
|---|---|---|---|
| Hourly research (`ideas.py`, `compass.py`) | Groq: openai/gpt-oss-120b first, then gpt-oss-20b, qwen/qwen3.8-27b...; Gemini fallback | about 100 successful calls a day (102 in 24 runs: 101 Groq, 1 Gemini gemini-3.6-flash) | Works. gpt-oss-120b fails about half the time and the error text is not logged. Qwen is a Groq **preview** model that may be pulled at short notice. **No DeepSeek or Llama 4 model exists on Groq now**, so those list entries are dead. |
| Weekly Agent Team (`agent_team.py`) | ✔ hard-coded gemini-2.5-flash and Groq llama-3.3-70b-versatile | weekly | **Does nothing.** Both models return not-found, and the Dec 6 log says "Agent skipped". Only the planner works. |
| Nightly evolve (`evo/run.py`) | Gemini **Pro first**, then Flash | dispatched by research.yml at 01 UTC (not manual), up to 8 calls a night | Only Flash answered on Dec 8. **No spend cap.** Check whether the Gemini key has billing on. |
| News brief risk score | Groq | hourly | Becomes the feature `w_n_risk` with up to 1 h look-ahead. Whether a live trader uses it is not traced. |
Everything else the AI produces only proposes ideas, which must pass the statistical exams. No Claude, OpenAI or Anthropic calls. Token leaks in logs (Telegram URL, Gemini `?key=`) are still in the code. GitHub masks the exact values in the public logs.

## 3. Servers and connections
| Server | Role | Status 8 Dec |
|---|---|---|
| AWS EC2 13.48.108.50:8080 (guard, recorder, 73-coin feed) | primary price feed, minute stops, liquidation and book recorder | up (per health.json). HTTP only, IP public, auto-pulls unpinned code |
| Render relay (Frankfurt, free) | fallback price feed | up but sleeps when idle; no RELAY_KEY, so open |
| Vercel relay (free) | second fallback | **dead (402)** |
| cron-job.org | dispatches fast lane every 5 min and research hourly | working; single point of failure; uses a personal token whose rotation is still open (ROADMAP.md:181) |
| GitHub Actions, Pages, state/evo/vault branches | compute, dashboard, memory | working; Pages matches state byte for byte |
| Telegram | alerts | **not configured** |
External data hosts: the Dec 6 list stands (Binance, Deribit, OKX, Hyperliquid, DefiLlama, CFTC, FRED, Yahoo, Polymarket, alternative.me, CoinGecko, CoinPaprika, Coinbase, CoinMetrics, Coinalyze, NewHedge, Nasdaq, news feeds). See D_infra_ai.md for the full host table.

## 4. Data: claimed vs real (highlights)
- **Trade flow (aggflow) is healthy but permanently flagged BROKEN.** ✔ The 3-day exemption checks `name == "aggflow"` (`livew.py:267`), but the table is registered as `auto-aggflow` (`:224`). This false alarm, plus ETF, is why health shows FAIL.
- **ETF flows dead since Dec 1** (NEWHEDGE_KEY empty). The old Farside rows have a different schema from the new code, so they will mix when a key is set.
- Polymarket averages about 23 unrelated markets per hour, and ETF averages tickers instead of summing (Dec 6 #20). Both are due to auto-join the race around Dec 14.
- "Memory stays a few MB forever" (README) is false. State is 44 MB, memory.json 12.3 MB, and the seen-ideas file is at its 1M-line cap and evicting. News grows about 0.36 MB a day with no cap.
- "21 coins" (README) vs 54 in config vs 73 on the relay. Bybit data is listed (ROADMAP, vault.py) but never collected.
- Not measurable: raw Binance, FRED, Coinbase, DVOL, Fear & Greed and the stablecoin data live only in the Actions cache, which the proxy blocked.

## 5. Everything built (code)
50 modules are on a live schedule path (research, fast, vault, agent_team, nightly evolve). The rest are labs, manual studies or dead code: `agent_rule.py`, `lab.py`, the unused REAL-mainnet constant in `demo.py`, and `relay/api/live.js`, which duplicates relay-render. Branches `referee-stage1` and `stage2-data` have been abandoned since Nov 7 (300+ commits behind). requirements.txt: lxml is unused, scipy is used but undeclared, and vault.yml installs unpinned packages. Full table: F_code.md.

## 6. Decisions only the owner can make
1. **Costs:** set grading costs from the measurements (about 0.35% round trip plus funding)? This will remove most relaxed-bar B trades.
2. **Blitz:** keep fixed 20x at the liquidation edge, or use `lev_for` like the Arbiter? Either way, label the dashboard number.
3. **State safety:** approve a guard so research.yml aborts instead of starting blank, and add memory.json to the vault.
4. **Alerts:** add the Telegram secrets, and add an outside "missed run" check for cron-job.org.
5. **Relays:** delete or redeploy Vercel; set RELAY_KEY on Render; put HTTPS or a firewall on the AWS box and pin its code.
6. **AI:** fix the Agent Team models or retire it; drop the dead DeepSeek and Llama 4 entries; cap or remove Gemini Pro in evolve.
7. **Shorts:** is a 6-trade exam at the margin ceiling enough to stay live?
8. **Reconciliation:** show restore adjustments (alloc +103.70 and others) separately from trading P&L?
9. Add NEWHEDGE_KEY (and check its non-commercial licence) or retire ETF flows.

## 7. Things I could not verify (you need your accounts)
AWS console (instance, region, cost, who has access); Render, Vercel, Groq and Gemini dashboards (plans, billing, usage); the cron-job.org job and its token; which GROQ secret name is actually defined; the Actions cache contents. Not audited in depth: integrity.py, bocpd.py, judge.py internals, evo/, challengers.evaluate, rule details in longs.py and specialists.py.

## 8. Suggested order of fixes (after your go)
Tier-2 work, with a tier-3 review only where it touches live trade logic:
1. State wipe guard plus vault backup of memory.json. Small and protective.
2. Alerts: Telegram secrets, a missed-run watchdog, the aggflow name fix (clears the false FAIL).
3. The four dashboard wiring bugs plus the Blitz caveat. Display only, no trade logic.
4. Relay hygiene and the AI model list clean-up.
5. Costs and look-ahead re-runs. These change grading, so they need tests first and a tier-3 review.
