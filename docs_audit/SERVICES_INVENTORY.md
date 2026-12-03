# Services, providers and secrets: full inventory (Dec 3, from the repo)

Method: every URL host in code, workflows and docs; every os.environ name read by the code; every secret referenced by a workflow; every workflow's schedule; every model-provider name. Nothing here is taken from memory. Items marked CONFIRM need the owner's accounts.

## 1. Hosting and infrastructure
| Service | What it does | Evidence | Status |
|---|---|---|---|
| GitHub Actions | Runs the hourly research, the 5-minute fast lane, the daily vault, the weekly agent team, and about 20 manual studies | 22 workflow files; cron in research.yml, fast.yml, vault.yml, agent_team.yml | in use |
| GitHub Pages | Serves the dashboard (dukaelementsdotcom.github.io) | docs/ and report.py | in use |
| GitHub state branch | Holds memory.json, records, archives | state/ and origin/state | in use |
| Always-on guard server | Minute-by-minute stops, shock exits, serves the 73-coin price feed | RM_OWN_RELAY secret; health.json shows 13.48.108.50:8080 serving 73 coins | in use. Address is in an Amazon EC2 range (likely your AWS subscription). CONFIRM in AWS console: instance, region, cost, who has access |
| Render relay (Frankfurt, free) | Price relay, main | config.py: research-machine-relay.onrender.com | in use. CONFIRM account |
| Vercel relay (free) | Price relay, backup | config.py: btc-relay-two.vercel.app | in use. CONFIRM account |
| Telegram bot | Alerts | TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID | in use |

## 2. Model providers (every place a model is called)
| Provider | Models named in the code | Where it is called | Schedule |
|---|---|---|---|
| Groq | llama-3.3-70b-versatile, llama-4, openai/gpt-oss-120b, openai/gpt-oss-20b, qwen/qwen3.8-27b | rm/ideas.py (idea generation and analyst notes), rm/compass.py (trend text), rm/agent_team.py, rm/evo/run.py, rm/labtest_ai.py, rm/labtest_deepseek.py | research.yml runs HOURLY (cron 17 * * * *); agent_team.yml weekly; evolve, labtest manual |
| Google Gemini | gemini-2.5-flash, gemini-pro (and a model-list lookup) | rm/ideas.py, rm/agent_team.py, rm/evo/run.py, rm/labtest_ai.py | same as Groq: research.yml hourly, agent_team weekly |
| Qwen and DeepSeek | qwen, deepseek (in a model list) | rm/ideas.py (line 178 list), rm/labtest_deepseek.py | CONFIRM which provider serves them and whether they run in the hourly job |

Model usage in the hourly job is the part that burns quota every hour. CONFIRM the Groq and Gemini plans, their free-tier or paid limits, and the monthly usage. The Pro plan does not cover these accounts.

## 3. Data providers (no model calls)
Binance (futures API, archive, demo, data-api), Deribit, OKX, Hyperliquid (API and stats), DefiLlama, CFTC (public reporting), FRED, Yahoo Finance, Polymarket (gamma API), alternative.me (fear and greed), CoinGecko, CoinPaprika, Coinbase, CoinMetrics, Coinalyze (key: COINALYZE_KEY), NewHedge (key: NEWHEDGE_KEY, pending), Nasdaq, news feeds (Dow Jones, Google News, CoinDesk, The Block, Cointelegraph, Decrypt, Faireconomy), ipinfo.io, api.github.com, raw.githubusercontent.com.

## 4. Secrets (names only; values never printed)
Read by code: BINANCE_DEMO_KEY, BINANCE_DEMO_SECRET, COINALYZE_KEY, GEMINI_API_KEY, GROQ_API_KEY, NEWHEDGE_KEY, RM_OWN_RELAY, RM_RELAY_KEY, RM_RELAY_URL, RM_RELAY_URLS, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID, GH_TOKEN, GITHUB_TOKEN (provided by Actions).
Referenced by workflows: the same list, plus a bare GROQ token in some workflows (check the name matches the secret).
Note: one workflow uses GROQ without the _API_KEY suffix. CONFIRM it resolves to the secret.

## 5. Schedules
| Workflow | Trigger | Calls a model | Notes |
|---|---|---|---|
| research.yml | hourly, :17 | yes (Groq, Gemini) | the main loop; timeout 100 min; GitHub may delay it |
| fast.yml | every 5 min | no | guard: closes trades on target or stop between hourly runs |
| vault.yml | daily, 03:23 UTC | no | backup |
| agent_team.yml | weekly, Sunday 00:00 UTC | yes (Groq, Gemini) | agent review |
| all others (about 20) | manual dispatch | some (evolve, labtest) | studies and labs |

## 6. Open items for the owner
1. AWS: confirm the guard server's instance, region, monthly cost and access list. Confirm the 6-month subscription's end date.
2. Groq and Gemini: confirm plan, limits and usage. The hourly job spends on them.
3. Qwen and DeepSeek: confirm whether they are live in the hourly job.
4. Render and Vercel: confirm accounts and free-tier limits.
5. The GROQ secret name in one workflow: confirm it resolves.
6. Keys still pending: NEWHEDGE_KEY.
