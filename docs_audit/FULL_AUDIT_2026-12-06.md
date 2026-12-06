# Volvox full audit, 6 Dec 2026 (audit only, nothing fixed in this document)

Scope asked by the owner: every tab, every API, every cron job, every GitHub run, and every line of code that touches Volvox. Read-only. Issues first; fixes are a separate decision.

## 0. What is complete and what is not

| Area | Status | Notes |
|---|---|---|
| Data layer and external APIs (`rm/fetch*.py`, `collect*.py`, `aggflow.py`, `liq.py`, `xoi.py`, `book.py`, `ideas.py`, `agent_team.py`, `compass.py`) | **Complete** (read-only audit by a sub-agent, 28 findings, key ones spot-checked by me) | Section 2 |
| Decision path (`referee.py`, `challengers.py`, `shorts.py`, `blitz.py`, `wide.py`, `demo.py`, `regime_vote.py`, `judge.py`, `features.py`, `witnesses.py`, `livew.py` decision side) | **Not complete.** The sub-agent hit the 5-hour API limit (resets 14:00 UTC). Section 3 lists what I found myself. | Re-run after reset |
| Workflows, cron, dashboard tabs, health and overseer | **Not complete.** Same rate limit. Section 4 has the measured run statistics I did get. | Re-run after reset |
| Secrets in repo | Complete for the pattern scan | Section 5 |

Re-running the two incomplete audits needs the 14:00 UTC reset; the agent budget is spent until then.

## 1. Measured run health (GitHub, last 30 scheduled runs each)

- `research.yml` (hourly research): 29 success, 1 failure (manual run #963, 6 Dec 00:17 UTC). The failure is deliberate: the final "alert" step exits red when the health check reports FAIL three runs in a row (`.github/workflows/research.yml:146`). The failing checks were the trade-flow table (stopped 3.1 days, fixed in f452961), the ETF table (5 days, NEWHEDGE_KEY empty) and the demo copy (-4130).
- `fast.yml` (every 5 minutes guard): 29 success, 1 failure, same pattern (no separate failure cause found yet).
- The other 20 workflows were not counted in this pass.

## 2. Data layer and external APIs (complete)

### 2.1 Hosts and keys

No key needed: data.binance.vision, data-api.binance.vision, api.hyperliquid.xyz, stats-data.hyperliquid.xyz, fred.stlouisfed.org, community-api.coinmetrics.io, api.alternative.me, api.exchange.coinbase.com, deribit.com, api.llama.fi, coingecko, coinpaprika, www.okx.com, gamma-api.polymarket.com, publicreporting.cftc.gov, query1.finance.yahoo.com (unofficial), nfs.faireconomy.media, api.nasdaq.com, RSS feeds and news.google.com.

Keyed: COINALYZE_KEY (liquidations and open interest), NEWHEDGE_KEY (ETF flows, empty in the latest runs), RM_RELAY_KEY and RM_OWN_RELAY (price relays), GROQ_API_KEY (AI calls, primary), GEMINI_API_KEY (AI calls, fallback and some evolution prompts), TELEGRAM_BOT_TOKEN (alerts), GH_TOKEN (overseer).

**No paid model API on the default path. No Claude, Anthropic or OpenAI calls anywhere in the repo.** One path can reach a paid tier: `rm/evo/run.py:100-101` sends evolution prompts to Gemini 2.5 Pro first, and `ideas.py:204` accepts any "pro" model. There is no spend cap or billing check. This should be checked against the owner's free-tier intent.

### 2.2 Findings

**HIGH**

1. **Telegram token in CI logs** (verified, spot-checked). `rm/report.py:981` puts the bot token in the URL; `report.py:984` logs `str(e)`, which includes the URL on a connection error.
2. **Gemini key in the query string and in logs** (verified, spot-checked). `rm/agent_team.py:15` uses `?key=`; `agent_team.py:26` prints the exception. Runs weekly.
3. **Permanent gaps in Coinbase and Deribit DVOL history** (verified). `fetch_ext.py:36-39`: non-OK replies return an empty list with no retry; the resume point is the max saved timestamp (`:28`, `:45`), so middle windows are never refetched. Feeds `p_cbp` and `p_dvol`.
4. **Stale data held forever** (verified). `fetch_ext.py:76` forward-fills daily series with no limit; Fear & Greed (`:83`) and stablecoin supply (`:93-94`) keep their last value if the feed stops. health.py does not check either.
5. **Macro series silently dropped** (verified). `collect.py:70-76` keeps only series that downloaded, and `:79` overwrites `macro.parquet`, so a failed FRED series disappears from the file. `witnesses.py:64-72` skips the column without a warning; `health.py:116-117` checks only the newest date.
6. **Partial answers counted as success** (verified). `collect_more.py:97-98` writes whatever DefiLlama returned and `:178` stamps it done. `collect_more.py:152,160`: ETF daily totals sum only the issuers that answered, so one failed issuer lowers the total silently.
7. **Health cannot see most failures** (verified). `health.py:84-97` checks only a top-level `error` key for six collectors. Errors nested in `more` (`collect_more.py:172-180`), compass sub-sources and fetch_ext (`fetch_ext.py:65-67`, discarded at `run.py:117`) never surface. liq, xoi, book, deribit, cftc, etf, defillama, polymarket and OKX are not checked at all. `overseer.py:67-69` covers only LIVE and AUTO witnesses, so CLASSIC sources (mood, flows, liq, xoi, book, cvd, global) have no stale alarm.
8. **OKX funding never recorded** (suspected; confirm against the live API, spot-checked). `collect_more.py:48` sends `instId: "ANY"`; OKX returns HTTP 200 with no data, so funding is NaN everywhere. `withFunding` is reported (`:52`) and never alerted.
9. **Recorder history can be lost** (verified). `collect.py:44` requests only yesterday and today, so an outage longer than about a day is never backfilled; `collect.py:47` ignores non-200 replies silently.
10. **A damaged file wipes history** (verified). `_merge` swallows read errors and the caller then overwrites the file with new rows only: `fetch_more.py:39-40` and `:77`; `collect.py:26-27` (used by recorder, whales, OKX, aggflow); `liq.py:67-68`; `xoi.py:49-50`. Manifests still mark the old days as done, so they are never refetched.

**MEDIUM**

11. **Missing liquidation hours become zeros** (verified, spot-checked). `liq.py:58` uses `or 0`; `liq.py:106` and `livew.py:90` call `fillna(0)`. A null reads as "no liquidations".
12. **Calibration silently skipped** (verified). `fetch.py:184`: outside a 0.9-1.1 live/archive ratio the calibration is skipped, but the live file is still written uncalibrated (`:188`) and stitched in (`features.py:76-77`), which can create a fake jump.
13. **Per-coin live files never aged out** (verified). `fetch.py:171-172`, `:189`; the "newest" figure (`:195`) is a max across coins, which hides a coin whose relay answers went empty.
14. **One bad AI field discards the batch** (verified). `ideas.py:307-310` casts with `float()`/`int()` without a try; the exception reaches `run.py`'s `safe()` and every idea from that call is lost.
15. **AI jobs ignore Gemini** (verified, spot-checked). `run.py:228, 229, 258, 271, 281` require `GROQ_API_KEY`, although `_groq_call` falls back to Gemini (`ideas.py:240-252`). With only the Gemini key set, the researcher, analyst, invented measurements, plain-English and lessons never run, and the health check reports "no AI calls".
16. **Repeated AI calls, no backoff** (verified). `run.py:266-271` retries the same first five untagged rules every hourly run. `run.py:278-281` retries lessons every hourly run once seven days have passed, because `lessonsAt` is set only on success. `ideas.py:258` refetches the Groq model list on every call; `ideas.py:260-270` has no 429 backoff; Groq can take 6 models x 90 s with no cap (Gemini is capped at 100 s, `:223`). AI time is not counted in the 35-minute test cutoff, and `research.yml` has a 100-minute limit.
17. **Cold-start download has no time budget** (verified). `fetch.py:63` has no budget; `fetch.py:92-96` queue one request per symbol per day from 2020: about 174,000 requests (2,287 days x 76 symbols). Retries at `fetch.py:13-20` sleep 0 s on 429/503.
18. **404 and empty answers treated as final** (verified). `fetch.py:17` and `:105`; `fetch_more.py:75`; `aggflow.py:65-66` (fixed in f452961 for recent days); `book.py` update (old gaps final after one miss); `liq.py:60` and `:86-95`. The opposite: `fetch.py:60-61` retries any other failure every run forever with no alert.
19. **Whale count overstated** (verified). `collect.py:112` counts an account as answered before checking the reply, so a 200 with an error body counts as zero positions. No status check, no backoff.
20. **Unrelated markets averaged** (verified). `poly.parquet` has no coin column, so `livew.py:255` averages each hour's yes prices across different questions. The DefiLlama comment at `collect_more.py:94` rejects exactly this.
21. **News dedupe is arbitrary** (verified). `collect.py:163` `list(seen)[-20000:]` takes an arbitrary 20,000 from a set, so old headlines can re-enter as new; `collect.py:164` returns success when zero feeds worked.
22. **Dead or unread collection** (verified). `deribit.py` records hourly chains and daily copies that nothing reads (`livew.py:202-203`); `liq.py:91-93` writes `cz_liq_h.parquet`, read only by `labtest_liq.py`; `ex_okx`, `mk_dominance`, `defi_daily`, `cftc`, `etf_flows` and `aggflow` reach the Arbiter only by auto-discovery (`livew.py:204-232`), not by explicit decision; `vault.py:9` lists `ex_bybit`, which nothing writes.

**LOW**

23. The relay key goes to every URL in `RELAY_URLS`, including fallbacks (`fetch.py:146,158`; `config.py:40-42`). Owner-controlled hosts, so low risk.
24. Yahoo (unofficial), Google News and NewHedge are used with no backoff. NewHedge's terms say "non-commercial use only" (`collect_more.py:138-140`); the owner plans to pay later, so the terms should be checked before that.
25. `livew.py:208` looks in `data/raw/ext`, but `fetch_ext.py:12` writes `data/ext`, so auto-discovery never sees those files.
26. `xoi.py:61-62` falls back to exchange code "A" as Binance if the markets file is missing; labels can be wrong silently.
27. Duplicate calls: `compass.py:40` and `:74` repeat fetch_ext's Fear & Greed and stablecoin endpoints.
28. `.gitignore` does not exclude `secrets.env`, which `run.py:8` loads. (Spot-checked: no committed secrets were found by pattern scan.)

Checked and fine: Coinalyze 429 handling (`liq.py:16-27`); Hyperliquid backoff (`fetch_more.py:100-108`); relay empty-answer failover (`fetch.py:146-147`); atomic parquet writes; no committed keys.

## 3. Decision path (partial; found by me, not by a full sub-agent pass)

- **Blitz grading was not the main Arbiter's (fixed in 9b7532a).** Blitz used the default configuration and missed calls the main account took (HBAR short, Dec 6). It now reads the main account's configuration through `challengers.cfg_of(R, "champion")`, so future upgrades flow through. The one-trade-a-day cap is not applied to Blitz, by design.
- **Short-side margin is at its search ceiling.** The Dec 3 00:23 retrain moved the short safety margin from 0.12 to 0.15, the top of the 0.02-0.15 grid (`referee.py:112-113`). The short exam had only 6 trades (15 needed), so the short side is not live on the champion. The current best short candidates sit at about 0.65 probability against a B-grade bar of about 0.76 for a 4% stop.
- **The main account's relaxed bar** (`challengers.py:94`, `referee.py:454`, `:528`) is champion-only by design; Blitz now inherits it.
- **Demo mirror, error -4130 still open** (verified in the 6 Dec run log). The stop is an algo order; `demo.py`'s cleanup cancels only regular orders, so the replacement is still rejected. This needs approval before changing demo trade protection.
- **Trade-flow collector retry bug, fixed in f452961** (my bug). A 404 for a day Binance had not published yet was recorded as final, so Dec 3-5 were lost.
- **Parked accounts.** `referee.py:238-244` and `challengers.py:494` auto-park accounts as "duplicate" or "stalled". The 3 Dec 07:33 UTC park (`tiers`) coincided with the last Blitz entry; they are separate accounts and the park does not touch Blitz.
- **Grading differences across accounts** are by design but not documented in one place: main (champion, relaxed bar), Blitz (now champion config, one at a time), demo (mirror of main), wide (its own rules). This should be stated on the dashboard.

## 4. Workflows, dashboard, health (partial)

Not completed. Known from the run logs:

- `research.yml` ends with an alert step that exits red on health FAIL (see 1).
- The dashboard "Blitz" tile shows 15 closed trades while the raw account record holds 37 (not reconciled).
- The "Active Arbiter" account shows as "undefined" in the Blitz section (display bug).
- Health checks do not cover the collectors listed in 2.2 #7.

## 5. Secrets

No committed keys were found by the pattern scan. `secrets.env` is loaded by `run.py:8` and is not excluded by `.gitignore`. Recommend adding it.

## 6. Owner actions

1. Add `NEWHEDGE_KEY` as a GitHub secret (ETF data is dead without it).
2. Decide on Gemini-only operation (2.2 #15) and whether Gemini 2.5 Pro may be used (2.1).
3. Approve the demo algo-order fix (section 3).
4. Decide the short margin: keep the learned 0.15 bar, or cap at 0.12 (section 3).
5. Confirm the NewHedge licence before paying (2.2 #24).

## 7. Next steps (after the 14:00 UTC reset)

1. Re-run the decision-path audit (`referee.py`, `challengers.py`, `shorts.py`, `blitz.py`, `wide.py`, `demo.py`, `judge.py`, `features.py`, `witnesses.py`, `livew.py`).
2. Re-run the workflows and dashboard audit (all 22 workflows, every tab).
3. Append results to this file as sections 3 and 4.
