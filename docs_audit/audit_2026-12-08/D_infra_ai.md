# D. Servers, connections, external APIs, AI model providers (read-only audit, 2026-12-08)

Code at main 87d15a1; state branch/health.json generated 2026-12-08 11:35 UTC. VERIFIED = I saw it in code, logs or a live public response. SUSPECTED = needs a live check.

**Covered:** relay-render/*, relay/, aws-setup.sh, all URL hosts in rm/ and workflows, every model call site, 24 recent research.yml logs (grep only), evolve and agent_team logs, public relay probes (/health, /rec/status on Render; /api/live on Vercel).
**Not covered:** the AWS instance itself (my sandbox cannot reach 13.48.108.50:8080: HTTP 000, so its state comes only from health.json); Render/Groq/Gemini account dashboards (plan, billing, usage); lines in every labtest_*/study script (only manual runs); the real values of any secret.

## 1. Servers

| Item | Code that runs | Serves | Auth | When down | Repo code that depends on it | Drift |
|---|---|---|---|---|---|---|
| Own guard server, AWS EC2, 13.48.108.50:8080, region reported "aws-stockholm" (live.region in health.json) | relay-render/server.js + live.js, as systemd unit `relay` (aws-setup.sh:21-33), Node 18+ | /api/live (73 coins), /rec/status, /rec/get, /guard/set, /guard/events, /demo/fwd, /where, /health; also records order book (every 60 s, 49 coins), funding (5 min) and liquidations (websocket) | Key checked for everything except /health and /where (server.js:13, 168-176). Key accepted in header `x-relay-key` OR query `?key=`. Plain HTTP, no TLS in server.js | Hourly run falls back to Render for prices (fetch.py:154-162). Recorder rows lost for the gap (no history on Binance). guard.apply returns an error (guard.py:62); stops/targets are then only caught by the hourly replay, not to the minute. Demo mirror fails (demo.py:21 posts through this server) | config.py:40; guard.py:12; collect.py:32 (recorder pull); demo.py:18-21; fetch.py:146; fast.yml, research.yml and 15 other workflows pass RM_OWN_RELAY and RM_RELAY_KEY | Yes, see S-3 |
| Render relay (Frankfurt, free) https://research-machine-relay.onrender.com | same server.js, `node server.js` (render.yaml:6-7), recorder off | /api/live and every other route | **None.** render.yaml sets no RELAY_KEY, so `okKey` returns true for all (server.js:13). VERIFIED live today: /rec/status answered 200 with no key, `"on":false` | Fallback 2 | config.py:41; fetch.py | Render auto-deploys from git (no repo check). Free tier sleeps; probe showed a fresh start (started timestamp = now), cold start eats part of the 90 s timeout |
| Vercel relay https://btc-relay-two.vercel.app | relay/api/live.js (byte-identical to relay-render/live.js apart from the first comment line) | /api/live only | None (never checked) | **DEAD: HTTP 402 `DEPLOYMENT_DISABLED` today (VERIFIED)** | config.py:38-42 (last fallback, also RM_RELAY_URL default) | n/a, deployment disabled |

**Own server resources (health.json):** disk free 3.79 GB, memory free 547 of 953 MB, 2 CPUs, load 0, recordings 65.9 MB, ws connected, depth 13,900 / funding 2,856 / liq 3,211 rows written. Recorder status OK. Guard "watching 7 open positions, serverV 2".
**Observed status:** all 96 hourly runs in history[] (Dec 4 to Dec 8) show relayCoins 73, relayErr 0. Every run was served by 13.48.108.50:8080 (via counts only list that host). Render and Vercel have not been needed in the observed window, so nobody noticed Vercel died.

### What guard.js/server.js does with trades
Hourly run POSTs open paper positions to /guard/set (guard.py:41-53). Server checks stops/targets each minute against order-book mid prices (server.js:68-90), moves stop to break-even at target, trails afterwards, and records events. fast.yml (every 5 min) and the hourly run pull /guard/events and book them (guard.py:56-84). So server events DO close paper trades and feed the Arbiter/referee accounts. State is in memory only; fast.py:20 re-sends positions when `watching` is 0 after a restart. Good design.

## 2. Findings, by severity

### HIGH
- **S-1 Vercel backup relay is dead (VERIFIED, curl today: 402 DEPLOYMENT_DISABLED).** health.json check text still says "own server, then Render, Vercel". Real redundancy is one server plus one sleepy free Render. If the AWS box and Render fail together there is no live data (fetch.py:166 raises "relay returned nothing"). The error path costs 90 s per dead URL per batch. Fix: redeploy or drop it from config.py:38-42; add a per-relay health probe to health.py.
- **A-1 Weekly Agent Team is permanently broken (VERIFIED, agent_team.yml run 47613146676, Dec 6).** agent_team.py:15 hard-codes `gemini-2.5-flash` and Google returns 404 "no longer available to new users"; agent_team.py:35 hard-codes Groq `llama-3.3-70b-versatile` and Groq returns `model_not_found` for this key. Log: "Agent skipped: No working GEMINI_API_KEY or GROQ_API_KEY available". Only the planner (which uses ideas._groq_call with dynamic model lists) works. Dec 6 audit noted the `?key=` URL but missed that the model IDs are dead, so it never produces ideas. Fix: use ideas._groq_call.
- **S-2 Render relay is fully open and the relay key is sent to it anyway (VERIFIED).** No RELAY_KEY on Render means /guard/set, /guard/events, /rec/*, and /demo/fwd (open forwarder to Binance DEMO futures, path-regex limited, server.js:195-200) answer anyone. RM_RELAY_KEY is also sent in a header to every URL in the list (fetch.py:146, 158), including Render and Vercel (Dec 6 #23, still present). Impact is limited to (a) abuse of free-tier CPU, (b) open proxy to Binance demo, (c) a Render guard that nothing uses. Set RELAY_KEY on Render, or stop sending the key to non-own hosts.

### MEDIUM
- **S-3 Deployed server can drift from the repo, and already has (VERIFIED partial).** aws-setup.sh:25 sets RELAY_REGION=aws-frankfurt; live data reports "aws-stockholm" (health.json live.region; demo.py:19 comment also says Stockholm). The systemd unit on the box was therefore changed by hand or built differently. The daily cron (aws-setup.sh:40-49) pulls server.js/live.js/package.json from **raw.githubusercontent.com .../main/relay-render/** and restarts, so any commit to main changes the production server within 24 h with no review step and no pin. Any bad push to relay-render/server.js (or a compromised repo token) runs on the always-on box that holds RM_RELAY_KEY. A restart also drops in-memory `hist`/`done`.
- **S-4 Key and demo API key travel over plain HTTP (VERIFIED from code, SUSPECTED for the exact RM_OWN_RELAY URL scheme).** server.js uses `http.createServer` with no TLS; port 8080. fetch.py:146, guard.py:15, collect.py:32 send `x-relay-key` in clear from GitHub runners to the EC2 host. demo.py:21 sends the **Binance demo API key** (`"key": k`) in the POST body in clear. Secret (HMAC) never leaves GitHub, which is correct, but the demo key and relay key can be sniffed in transit. Put Caddy/nginx with TLS in front, or use a tunnel.
- **S-5 Server IP and port are published (VERIFIED).** 13.48.108.50 appears 3 times each in the public docs/health.json, summary.json and index.html (repo and Pages are public: `gh api` shows private:false). /health and /where are unauthenticated, /where calls ipinfo.io and Binance on demand (server.js:168-174, can be hammered). With the key accepted in `?key=` (server.js:13) it can end up in proxy or access logs. Strip the IP from published JSON; remove the `?key=` option.
- **A-2 Groq gpt-oss-120b (first choice) fails about half of the hourly runs (VERIFIED pattern, cause SUSPECTED).** In 24 runs: 51 of 102 successful Groq calls say "answered (2 earlier models failed)" (that counter is off by one, so it means 1 earlier failure) and the answering model was qwen; 21 answered by gpt-oss-120b first try; 30 only after the JSON-mode retry. The failure text is never logged unless every model fails (ideas.py:290-292), so you cannot tell 429 vs 413 vs 400. Likely TPM on the free tier. Log `last` on success too.
- **A-3 qwen/qwen3.8-27b, which now does most of the work, is a Groq PREVIEW model (VERIFIED from Groq docs fetched Dec 7, "may be discontinued at short notice").** Dynamic list lookup (ideas.py:182-189) and the static fallback (ideas.py:190) mean no outage, but quality and behaviour can change silently; rank is by name match so "qwen" outranks llama-3.3-70b (production).
- **A-4 AI digest feeds a feature column (SUSPECTED indirect trade influence).** compass.digest (compass.py:99-130) writes a -2..+2 risk to digest.jsonl; livew.py:134-138 turns it into column `w_n_risk`, stamped at the start of its hour (`t//H*H`) and forward-filled 12 h. That is up to 1 h of look-ahead in the stored history and it is available to the evolution engine, witnesses and brain as a measurement. Whether any live trader actually uses `w_n_risk` I did not trace. All other AI output only proposes ideas that must pass the statistical gates.
- **D-1 NewHedge ETF feed stopped 7.5 days ago (VERIFIED, health FAIL "data promises kept": etf_flows.parquet).** NEWHEDGE_KEY is only wired into research.yml (collect_more.py:142-150), and licence is "non-commercial". Also aggflow stopped 12.6 h ago. Overall health is FAIL because of these two.

### LOW
- **L-1 Secrets in URLs (Dec 6 findings still present, VERIFIED, mitigated).** Telegram token in URL (report.py:979, error logged at :981 via `log(f"telegram: {e}")`) and Gemini key in `?key=` (agent_team.py:15; error printed at :26). The repo and its Actions logs are public, so you rely on GitHub's exact-string masking (logs do show `GROQ_API_KEY: ***`). Masking protects the raw value only. Telegram alerts fire only on certified rules, so the risk is rare. Switch Gemini to the `x-goog-api-key` header the other code already uses (ideas.py:204, 227).
- **L-2 Groq model list refetched on every call (ideas.py:182, Dec 6 #16 still present).** Adds ~100 GETs a day. No 429 back-off or sleep (ideas.py:260-270). A 429 just tries the next model.
- **L-3 Evolution runs nightly, not "manual" (VERIFIED).** research.yml:83-91 dispatches evolve.yml at 01 UTC; runs on Dec 5, 6, 7, 8 were all workflow_dispatch successes. Dec 6 inventory called evolve manual.
- **L-4 Browser-side polling of Binance (VERIFIED report.py:405-411).** Dashboard viewers call fapi.binance.com ticker every 5 s and 1-minute klines for each open coin every 60 s, in the visitor's browser. Fine for you, but US/blocked visitors get no prices (falls back to spot).
- **L-5 Cache/state writes not an issue here; fetch.py:171 per-coin staleness (Dec 6 #13) not re-checked.**
- **L-6 `due()` marks an AI job as run before it runs (run.py:22).** A failed Groq call still burns the 2 h/6 h slot. Good for quota, bad for freshness; lessons and plain-English are the exceptions and retry every hour (Dec 6 #16: still present, run.py:262-281).

## 3. AI models: every call site

Providers: Groq (primary, OpenAI-compatible, `GROQ_API_KEY` or secret `GROQ` fallback via `secrets.GROQ_API_KEY || secrets.GROQ`, so the bare name resolves) and Google AI Studio Gemini (fallback and nightly evolution). No Anthropic, OpenAI, OpenRouter, HuggingFace or DeepSeek endpoint anywhere (grep). **Qwen and DeepSeek are NOT separate providers: both would be served through api.groq.com.**

**Model IDs today (Groq docs retrieved 2026-12-07):** production llama-3.1-8b-instant, llama-3.3-70b-versatile, openai/gpt-oss-120b, openai/gpt-oss-20b; preview qwen/qwen3.8-27b, minimaxai/minimax-m2.7, meta-models/muse-spark-open. **No DeepSeek model, no Llama 4, no qwen3-32b.** So: `qwen/qwen3.8-27b` EXISTS (preview) and is live; DeepSeek and llama-4 names in PREFER (ideas.py:177) are dead entries, harmless. rm/labtest_deepseek.py:42 would find no candidates except gpt-oss-120b (manual only). Note that Groq answered `model_not_found` for llama-3.3-70b-versatile on this key (Dec 6 log), although docs list it as production: your key's list (`/openai/v1/models`) is what counts.
**Gemini:** models are looked up from Google's list (ideas.py:195-206); flash picks `gemini-3.6-flash` today (VERIFIED in logs); "pro" = any model name containing "pro" that supports generateContent, excluding lite/8b/exp/image/etc. (ideas.py:204, 207).

| # | Call site (file:line) | Provider and models | Job and cadence | Est. calls/day | Output cap (max_tokens) and timeout | Influences |
|---|---|---|---|---|---|---|
| 1 | ideas.ai_ideas (ideas.py:~290, run.py:197, due every 2 h, run.py:228) | Groq, models fetched live, first 6 by PREFER: today gpt-oss-120b, qwen3.8-27b, llama-3.3-70b, gpt-oss-20b; else Gemini flash | hourly research.yml | 12 (plus fallbacks) | 2000 tokens; 90 s per Groq model, 6 models = up to 540 s worst case, no overall cap (Dec 6 #16) | 10 ideas into the test queue; they must pass discovery, validation and hold-out exams. Notes/idea only |
| 2 | ideas.ai_analyst (ideas.py:~340, due 6 h, run.py:229) | same | same | 4 | 2500; 90 s | merge/wild ideas into queue plus dashboard notes |
| 3 | ideas.ai_blocks (run.py:258, due 4 h, only while fewer than 16 invented measures) | same | same | 0 now (aiClock "blocks" last ran 545 h ago; 16 blocks full) | 1500 | invents formula measurements (parsed by blocks.py, never executed) |
| 4 | ideas.ai_plain (run.py:263-271, up to 5 per hour, no clock) | same | same | up to 120 | 400; 90 s | dashboard text only |
| 5 | ideas.ai_lessons (run.py:281, every 7 days, but retried hourly if it fails) | same | same | ~0.15 | 1200 | dashboard text |
| 6 | compass.digest (compass.py:99-130, every 3 h, 1 retry) | same | hourly job via collect/compass | 8-16 | 700; 90 s | brief text on dashboard; risk score becomes column `w_n_risk` (A-4, indirect) |
| 7 | evo/generator.llm_children via evo/run.py:101,141 (every 200 evals, max 8 per night) | **Gemini Pro first**, then Gemini flash, then Groq (`prefer="gemini-pro"`, ideas.py:236-241) | evolve.yml, nightly 01 UTC, 100-minute budget | up to 8 per day | 2500 (+4096 thinking headroom, ideas.py:221); 50 s per Gemini model, 100 s cap | veto filters and signals that enter evolution; they are tested by the Arbiter odds-error fitness before staging |
| 8 | planner.main (planner.py:51, weekly in agent_team.yml, 3 attempts with 20/40/60 s sleep) | _groq_call: Groq then Gemini flash | Sunday 00:00 UTC | ~0.4 | 1500 | plan.json suggestion list only (docstring says no trades) |
| 9 | agent_team.call_llm (agent_team.py:12-48) | hard-coded `gemini-2.5-flash` then `llama-3.3-70b-versatile` | weekly | 0.3-0.6 | none set; 60 s | **BROKEN: both IDs rejected (A-1)** |
| 10 | labtest_ai.py (manual), labtest_deepseek.py (manual, 300 s timeout, 6000 tokens, looks for deepseek/qwen32b/gpt-oss-120b) | Groq and Gemini | manual workflow_dispatch only | 0 | | none |

**Totals:** observed in 24 hourly runs: 102 successful Groq/Gemini calls, 2 to 7 per run, mean 4.25 (about 100 per day), **101 Groq and 1 Gemini** (gemini-3.6-flash, run 47969527466 at 02:17 UTC, used as fallback). Zero logged "AI did not answer" lines. Health shows "AI (Groq) answers calls 5 ok true", market brief 3.3 h old (fresh). Evolve run Dec 8 (47966359144): 6 Gemini flash answers plus 2 Groq calls, no "pro" model ever answered in the log (so Pro is either blocked by Google for this key (`_GDEAD`, ideas.py:218) or the flash path took over after Pro failed silently).
**Paid-tier exposure:** the code has no spend cap and no billing check. If the Gemini key is on a billed project, Pro-first evolution (up to 8 calls a night, each up to 2500 output tokens plus thinking tokens) and Flash would bill. Observed logs cannot show billing. Groq: no cap either; free tier TPM is why gpt-oss-120b fails often. Token sizes are SUSPECTED (prompts include the full grammar plus up to 15 families, so several thousand input tokens; comment at ideas.py:154 says the free tier "caps tokens per minute").
**429 behaviour:** Groq: no sleep, next model, then Gemini (ideas.py:236-241, 260-270); Gemini: 429 "limit: 0" marks the model dead for the run, other 429 only tries the next model; 100 s total cap (ideas.py:223). Planner is the only code with a real back-off.
**Trades:** AI never places a trade. Calls 1-5 and 7 produce hypotheses that code tests; the promoted rules are decided by statistical gates and the judge. The only direct data path from model text to a numeric feature is #6 (A-4).

## 4. Outbound hosts (re-verified by grep of all URL literals; websockets added by hand)

Schedule key: H = hourly research.yml (collectors have own freshness gates, so many run less than hourly), F = fast.yml every 5 min, D = nightly evolve, W = weekly, M = manual studies, B = visitor browser.

| Host | Provider / keyed? | Data | Called by (file:line) | Schedule | Retry / back-off | Terms risk |
|---|---|---|---|---|---|---|
| 13.48.108.50:8080 (RM_OWN_RELAY) | own AWS, key | prices, order book, funding, liqs, guard, demo forward | fetch.py:146,158; guard.py:12,51,62; collect.py:32; demo.py:18 | H, F | falls back to next relay, batch of 6 retry | HTTP in clear (S-4) |
| research-machine-relay.onrender.com | Render, none | /api/live | config.py:41 | H (fallback) | cold-start; 90 s timeout | free tier sleep |
| btc-relay-two.vercel.app | Vercel, none | /api/live | config.py:38 | H (last fallback) | **dead (S-1)** | n/a |
| fapi.binance.com | Binance, none | klines, OI, ratios, depth, premiumIndex (server only, because GitHub US IPs are blocked) | live.js:7; server.js:19; report.py:405-411 (browser) | server every 60 s; B | server cooldown 600 s on 418/429; live.js 3 tries, 25 s timeout, cooldown | public endpoints, fine |
| wss://fstream.binance.com/market/ws/!forceOrder@arr | Binance, none | liquidation stream | server.js:85 | continuous | reconnect 5 s, 20-minute silence watchdog | fine |
| demo-fapi.binance.com | Binance demo, signed key | mirror orders of the Arbiter | demo.py:7 (via server /demo/fwd, server.js:195) | F, H | none visible | demo only |
| data.binance.vision | Binance, none | daily archive zips | config.py:11; fetch_more.py:16; aggflow.py:12 | H | aggflow retries recent days | fine |
| data-api.binance.vision | Binance, none | spot prices | account.py:78; demo.py:103; fetch_more.py:88; report.py:407+ | H, B | 429 back-off 5·2^i (fetch_more.py:104) | fine |
| api.hyperliquid.xyz, stats-data.hyperliquid.xyz | Hyperliquid, none | candles, whales | fetch_more.py:17; collect.py:105,112 | H | 429 back-off; 0.2/2.5 s pacing | fine |
| api.coinalyze.net | Coinalyze, **COINALYZE_KEY** | liquidations, OI | liq.py:9 | H | 4 attempts, Retry-After, 40/min throttle | key, rate limited |
| newhedge.io | NewHedge, **NEWHEDGE_KEY** | ETF flows | collect_more.py:142 | H (once a day) | per-issuer try/except | "non-commercial" terms; feed stopped 7.5 days ago (D-1) |
| www.deribit.com | Deribit, none | options, DVOL | compass.py:88; deribit.py:31; fetch_ext.py:50 | H, own gates | pacing | fine |
| www.okx.com | OKX, none | futures data | collect_more.py:47-48 | H | none | fine |
| api.llama.fi, stablecoins.llama.fi | DefiLlama, none | stablecoins, TVL | collect_more.py:80-90; compass.py:76; fetch_ext.py:60 | H | none | fine |
| fred.stlouisfed.org | FRED (CSV), none | macro series | collect.py:72 | H, 6 h gate | none | fine |
| query1.finance.yahoo.com | Yahoo, none | indices, gold | compass.py:29; labtest_gold.py:19 | H, own gate | 0.5 s pacing | **unofficial endpoint, ToS risk, can break/429** |
| api.nasdaq.com | Nasdaq, none | IPO/calendar | compass.py:61 | daily | none | unofficial |
| nfs.faireconomy.media | Faireconomy, none | economic calendar | compass.py:52 | daily | none | unofficial feed |
| api.alternative.me | none | fear and greed | compass.py:42; fetch_ext.py:24 | H | none | fine |
| api.coingecko.com / api.coinpaprika.com / api.exchange.coinbase.com / community-api.coinmetrics.io | none | market caps, premium, on-chain | collect_more.py:31,36; fetch_ext.py:34 (429 sleep 2 s, :36); collect.py:87 | H, own gates | partial | free-tier limits |
| gamma-api.polymarket.com | none | prediction markets | collect_more.py:59 | H | none | fine |
| publicreporting.cftc.gov | none | COT | collect_more.py:104 | weekly data | none | public |
| feeds.content.dowjones.io, news.google.com, www.coindesk.com, www.theblock.co, cointelegraph.com, decrypt.co | RSS, none | headlines | collect.py:128-132 | H | 429 seen from coindesk (health.json collector news, failed 1 of 8) | RSS reuse for an internal model is a grey area; Dow Jones/Google may block |
| api.groq.com | Groq, GROQ_API_KEY | LLM | ideas.py:182,260,263; agent_team.py:32; labtest_deepseek.py:31,40 | H | see section 3 | free-tier TPM |
| generativelanguage.googleapis.com | Google, GEMINI_API_KEY | LLM | ideas.py:202,227; agent_team.py:15 (key in URL) | H fallback, D | see section 3 | possible billing |
| api.telegram.org | Telegram, bot token | alerts | report.py:979 | on certified rule only | none | token in URL (L-1) |
| ipinfo.io | none | server self-location | server.js:173 | on /where call | none | fine |
| api.github.com (gh CLI) | GITHUB_TOKEN | overseer, workflow dispatch | overseer.py:108; research.yml:89 | H, D | none | fine |
| raw.githubusercontent.com, deb.nodesource.com | none | server self-update and setup | aws-setup.sh:19,45,14 | daily on box | cron exits quietly on failure | supply-chain: S-3 |
| dukaelementsdotcom.github.io | self | health.json read by planner and agent_team | planner.py:20; agent_team.py:60 | W | none | self |

**Versus Dec 6 / Dec 3 list:** nothing missing. Added/clarified: websocket stream fstream.binance.com (not in earlier list), stablecoins.llama.fi, deb.nodesource.com, raw.githubusercontent.com used by the server cron. No new third-party host since Dec 3.

## 5. Secrets (names only)

| Secret | Read by | Notes |
|---|---|---|
| GROQ_API_KEY (or GROQ fallback) | ideas.py, agent_team.py, labtest_deepseek.py, run.py gates (os.environ.get at run.py:228-281) | in research, evolve, labtest, agent_team. Bare `GROQ` resolves via `||` |
| GEMINI_API_KEY | ideas.py:197, agent_team.py:13, evo/run.py:103 | same 4 workflows; **URL leak in agent_team.py:15** |
| RM_OWN_RELAY, RM_RELAY_KEY | config.py:40, guard.py:12, collect.py:32, demo.py:18-21, fetch.py:146 | in 17 workflows each; relay key sent to Render/Vercel too |
| BINANCE_DEMO_KEY, BINANCE_DEMO_SECRET | demo.py:10 | 3 workflows (fast, research, one more); key goes in clear to own server |
| COINALYZE_KEY | liq.py:12 | 16 workflows |
| NEWHEDGE_KEY | collect_more.py:140 | research.yml only; feed dead 7.5 days |
| TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID | report.py:978 | research.yml; token in URL |
| GITHUB_TOKEN / GH_TOKEN | overseer.py, workflows | built-in |
| RM_RELAY_URLS (env, optional), RM_RELAY_URL (default Vercel URL) | config.py:38-40 | not set in workflows |
| On the servers (not GitHub): RELAY_KEY (EC2 systemd unit, aws-setup.sh:28, stored in clear in the unit file and your pasted user-data; **not set on Render**) | server.js:12 | |

No secret values were printed or found committed.

## 6. Owner questions
1. Do you want the dead Vercel relay redeployed (Vercel shows "Payment required") or removed? Is Render's RELAY_KEY meant to be unset?
2. Is the EC2 box set to HTTPS anywhere (reverse proxy)? What is RM_OWN_RELAY's exact URL (scheme)? Why does it report "aws-stockholm" while aws-setup.sh says Frankfurt? Who has SSH access, and when does the 6-month term end?
3. Is the Gemini key on a billed Google Cloud project? If yes, do you accept Gemini Pro-first evolution (8 calls a night) with no cap?
4. Fix or retire rm/agent_team.py (dead model IDs)? It currently does nothing each Sunday.
5. Is Groq on the free or Developer tier? gpt-oss-120b fails about half the time; the preview Qwen model is carrying the load.
6. Are you fine with the AI risk score entering the model as `w_n_risk`?
7. Should the server IP be removed from public health.json/summary.json/index.html?
8. NewHedge: buy the paid plan or drop the data promise (it makes overall health FAIL)?

## 7. New facts for the main session (not in memory)
Observed this session: Vercel relay disabled; Render relay open; agent_team model IDs dead; Groq serves Qwen (qwen/qwen3.8-27b, preview) and no DeepSeek; about 100 AI calls/day, 101 of 102 on Groq.
