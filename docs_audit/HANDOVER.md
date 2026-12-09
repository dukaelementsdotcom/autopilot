# Volvox handover (read this first in a new chat)

Last updated: 2026-12-09 13:20 Nairobi. Owner: dukaelementsdotcom. Repo: dukaelementsdotcom/autopilot.
Say to Claude in a new chat: **"Continue Volvox from docs_audit/HANDOVER.md"**.

## What Volvox is
An autonomous PAPER-trading crypto research system. Hourly GitHub Actions run (`rm/run.py`, :17 each hour, dispatched by cron-job.org),
a 5-minute fast lane, a GitHub Pages dashboard (`rm/report.py`), state in the `state` branch (`memory.json`, `collect/*.parquet`),
and the owner's AWS EC2 server in Stockholm (`relay-render/server.js`: live prices, order-book / funding / liquidation recorder on
Binance + Bybit + OKX, the 1-minute guard, Binance-demo order forwarding). AWS account 554724193027, eu-north-1, t3.micro,
instance i-0dbc94343caa05de0, signed in with GitHub (no card; free-plan credits about $88, account closes 9 May 2027 unless upgraded).

The **Arbiter** (`rm/referee.py`) is the one judge: 9 evidence families -> odds of "+2% before the stop"; one trade a day (cautious).
Its odds are **recal** (owner-approved Dec 8). The **Active Arbiter** has no daily cap. **Blitz** (`rm/shorts.py`) is the owner's own
risk-management invention: one big graded trade at a time; it runs beside the Arbiter and is never auto-replaced.

## Keeping this file current (owner, Dec 9)
- Update this file whenever a chat gets long enough to be summarised, and at the end of every big work session: rewrite the
  "Built" and "Open items" sections so a brand-new chat can continue with no other context. Keep it short and current.
- Older versions stay in git history (`git log -p docs_audit/HANDOVER.md`), so nothing is lost when it is rewritten.
- When it is updated because the chat got long, tell the owner it is a good moment to start a fresh chat with
  "Continue Volvox from docs_audit/HANDOVER.md".

## The owner's standing rules (never break)
- Free only: no paid data or hosting until Volvox makes money ("then I pay any amount"). Storage stays inside free tiers (GitHub, AWS).
- No Telegram alerts at all.
- **No islands**: every pipeline must feed the Arbiter or be visibly on its way to graduating into it.
- Nothing changes live trading by itself: promotions queue under "Needs you" with Approve / Decline (GitHub issue -> `owner_decision.yml` -> `rm/approvals.json`).
- Changes to live-trading code get an independent review first (Opus as the tier-3 substitute; log in `docs_audit/ESCALATIONS.md`). See `docs_audit/ORCHESTRATION.md`.
- "Build them, make no mistake"; don't waste time on unpromising ideas (retire them, keep records).
- The Arbiter should take calculated, informed risks: usually win, sometimes lose. Not shy.
- Never print secrets. Plain English to the owner (he is not a programmer; Ethiopia, Nairobi time UTC+3).

## Built Dec 8-9 (all pushed to main, 104 tests pass)
- Full audit (`docs_audit/FULL_AUDIT_2026-12-08.md`), AWS recovery, relay key fingerprint, server check workflow.
- Realistic costs: `config.FEE` 0.25% round trip; measured slippage (`rm/costs.py`); 16 champion rules paused by the cost check.
- Contestant reviews (Dec 8 and Dec 9): 59 retired (records kept, `challengers.PARKED`), 17 racing: active, alloc, blitz, kelly, guard,
  weekpace, plumbing-long, previous, climate-side, events-aware, online-fast, full-data, 5 data witnesses. Blitz-smart retired (its
  exits cost money vs Blitz).
- recal graduated (owner approval); "previous" races as the old Arbiter.
- Full-data Arbiter (`rm/fulldata.py`): every collected source as a learned vote; plus a "timing" voice (hour/weekday) and an "events" voice.
- **Market climate model** (`rm/climate.py`): next 1/3/7 days up / sideways / down and calm / wild, walk-forward with purge gaps,
  baselines, bootstrap, 2 proven refits in a row before it feeds anything. Real result so far: direction NOT proven; calm/wild 1 day proven.
  The old Compass trend reader is now one of its inputs. `climate-side` contestant uses it as the long/short switch once proven.
- **Scheduled market movers** (`rm/events.py`): Fed decisions (2017+), US data releases (FRED, needs FRED_API_KEY; jobs-report rule
  without it), big-tech + crypto-stock earnings with EPS surprise (Nasdaq), $1B+ IPOs, options/futures expiries, token unlocks (DefiLlama),
  Binance delisting / listing notices (direct or via the server's `/ann`). Weights are LEARNED per kind (BTC's moves after each vs a normal
  day at that hour, shrunk toward no effect); coin events act on their own coin only. Features `ev_*` feed the climate model + full-data
  Arbiter; the `events-aware` contestant sizes trades to the learned event volatility.
- **Risk search** (`rm/risklab.py`, owner's "educated brute force"): 576 margin / leverage / target / stop / hold combinations on the
  Arbiter's exam-month calls, picked on the older half, graded on the newer half, overfit check. Its pick becomes the live "Search best"
  Blitz Lab arm only if it beat Blitz's settings unseen. Lab arms with 20+ trades that beat Blitz per trade go to Needs you.
  Blitz Lab cut from 11 arms to 2 (+5% wide exit, owner's flash scalp) + the search pick.
- Side switch record fixed (it froze on Dec 5): now continues with the champion's own graded calls; a side must win per market move too.
- Rules engine is now a measurement inventor only (no new champion rules; 500 tests a run). Validated rules re-examined daily, not hourly.
- Dashboard: honest goal claims, "Which account is what" map, retired list, trade lessons table, Market climate panel, learned event weights.
- **Shock alarm, step 2** (`rm/shocks.py`, Dec 9 afternoon): five witnesses -> one alarm (quiet / watch / alarm / severe): liquidation
  spikes (Binance + Bybit + OKX recorder, Coinalyze history), order-book thinning (money within 0.5%), price gaps (BTC move + high-low
  range + how many coins jumped together), USDT/USDC off $1 (new free Kraken hourly collector -> `collect/stable_px.parquet`), and
  hack / exploit / withdrawal-halt / ban headlines from our news. Each witness learns its normal (trailing 30 days, past hours only) and
  its bars (98% / 99.5% rarest hours, floors). Every episode is recorded in `collect/shock_episodes.parquet` (first-seen, "live" vs found
  in history) with BTC/market 1/4/24h later signed by the shock's direction. Per witness it tests whether exiting a hit trade would have
  saved money (20 episodes / 15 days, day-block bootstrap). **Learning only: changes no exits, sizes or the live Arbiter's odds.**
  Feeds the full-data Arbiter (shadow) as the "shocks" voice (sh_* columns, row t sees hour t-1). Regime tab card + health check.
  No live-trading file touched, so no tier-3 review was needed.
- Dec 9 10:17 UTC run crashed at its last step (nothing saved): this morning's calendar change did `import events` inside run(),
  replacing the run's own events list. Fixed in 0430e9c (+ guard test `rm/test_run_names.py`); catch-up run dispatched at 10:34 UTC.
  The 10:47 catch-up run saved fine but GitHub lost the page while publishing it (quiet failure), so the error page stayed up until
  11:10 UTC; both workflows now retry the publish once (468a5bb). That one lost hour's paper steps were not saved; the Binance demo copy may have acted in it (it resyncs from the paper state).
- Data fixes: Tron USDT address was mistyped, EOS delisted-coin error, ETF flows parked, AI weekly planner knows retired ideas + free-only.

## Open items (in priority order)
1. **After-shock study (step 3)**: what each kind of alarm usually leads to (bounce or continuation), so the Arbiter can trade the
   aftermath. Raw material is building in `collect/shock_episodes.parquet` and `mem["shocks"]["study"]`. When a witness's verdict says
   "helps exits", build the exit rule as a contestant, get it reviewed (tier 3 / Opus substitute), then Needs you -> Approve.
   Thinning and Bybit/OKX liquidations need ~1 week of covered history before they score (started Dec 8); stablecoin prices start now.
2. One "Market climate" dashboard panel with three parts: Weather (climate model), Calendar (events), Alarms (shocks; the card now sits
   under the climate panel on the Regime tab).
3. Owner action: add the free API keys as GitHub secrets: FRED_API_KEY, ETHERSCAN_KEY, TRONSCAN_KEY (optional). A reminder is scheduled.
4. Real-money pass rules: the owner sets them later (e.g. months of profit on the Binance demo copy, deepest drop accepted). Nothing touches real money before.
5. Smaller: Binance demo copy shows "Order would immediately trigger" (-2021) warnings (the Dec 9 fix closes at market; watch it); Tron mints now
   get 429 (rate limit) instead of 400 since the address fix: a TRONSCAN_KEY would help; delete the leftover `graduate` branch on GitHub (the proxy here can't);
   run the clean `relay-render/aws-setup.sh` v2 on the server some day; plan before 9 May 2027 (Oracle Always Free or upgrade AWS);
   deferred by the owner: Blitz leverage decision, look-ahead fixes.

## Where to look
- Every review and why: `docs_audit/ESCALATIONS.md`. Contestant verdicts: `docs_audit/CONTESTANTS_2026-12-08.md` + `challengers.PARKED` reasons.
- Live state: `git show origin/state:memory.json` (R = memory["referee"]); health: `origin/state:docs/health.json`.
- Run status: `gh run list --workflow research.yml`. Dispatch a missed run: `gh api -X POST repos/dukaelementsdotcom/autopilot/actions/workflows/research.yml/dispatches -f ref=main`.
