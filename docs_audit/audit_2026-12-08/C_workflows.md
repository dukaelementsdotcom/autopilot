# C. Workflows, schedules, run health, monitoring (audit as of 2026-12-08 ~11:40 UTC)

Scope covered: all 22 workflow files (read in full for research/fast/vault/evolve, grep-level for the 18 others); `gh run list` stats for every workflow (last 30 runs each, plus the last ~1000 runs for research/fast = 3 days); targeted `gh run view --log` greps on 2 runs; rm/health.py, overseer.py, fast.py, guard.py (monitoring side), integrity.py kill_check; state/docs/health.json and memory.json overseer fields.
Not covered: the Pages and secrets REST endpoints are blocked by the session proxy (403), so Pages build status was checked indirectly (deploy step results + `last-modified` header on the live URL: 200, 11:36:09 GMT, fresh). The set of secrets actually defined could not be listed; it was inferred from masked/empty values in a run log. The cron-job.org account itself was not seen.
Evidence tags: VERIFIED = seen in command output or file; SUSPECTED = inferred.

## 1. Who actually fires the schedules (answer to the "workflow_dispatch" question)

VERIFIED. The 5-minute fast lane and the hourly research run are NOT driven by GitHub cron.
- Last 3 days (910 fast runs): 901 `workflow_dispatch`, 9 `schedule`. Last 24h: 288 dispatch + 2 schedule. Dispatch gaps median 5.0 min, max 5.1 min, zero gaps over 10 min. Created at an exact `:x2` second offset (11:35:03, 11:30:06...).
- Research: 75 dispatch + 8 schedule in 3 days. Dispatches land at exactly `:17:02` every hour, 74/74 gaps = 60.0 min.
- The dispatcher is cron-job.org calling `POST .../actions/workflows/{fast,research}.yml/dispatches` with a GitHub token in an Authorization header. Evidence: ROADMAP.md:181 ("Create a new GitHub token for cron-job.org, update the job's Authorization header, delete the old token", still unticked) and ROADMAP.md:183 (old cron jobs still to delete). Nothing in the repo or relay-render/ makes these calls; the AWS server (guard) does not dispatch. The only in-repo dispatcher is the overseer (rm/overseer.py:135, 153), which is a repair path, not the clock (kicks 0 times so far: `overseer.fastKick`/`evoKick` = None in memory.json).
- GitHub's own cron is mostly dead: fast `*/5` fired 9 times in 3 days (~3/day, expected 864); research `17 * * * *` 8 times in 3 days; vault `23 3 * * *` fires 9-14 h late and skipped 2026-12-02 entirely; agent_team `0 0 * * 0` fired 4-5 h late (05:27, 05:09, 04:42). So the workflow "schedules" are only a backup and the system is single-threaded on one external third-party timer plus a long-lived PAT.

## 2. Inventory (22 workflows)

Common: all use `ubuntu-latest`, checkout@v4, setup-python@v5 (3.13), tag-pinned not SHA-pinned (LOW). "Half-written?" = can a failure leave shared state inconsistent.

| workflow (file) | trigger | runs | writes / pushes | secrets (names) | timeout | concurrency | AI? | half-written? |
|---|---|---|---|---|---|---|---|---|
| research (research.yml) | cron `17 * * * *` + dispatch (really cron-job.org :17:02) | `python -m rm.run` (the hourly machine) + overseer + deploy Pages | force-push single commit to branch `state` (77 MB, no history); Pages deploy; `.heartbeat` to main monthly; dispatches evolve at 01 UTC; fails run (alert.txt) for e-mail | RM_RELAY_KEY, RM_OWN_RELAY, BINANCE_DEMO_KEY/SECRET, COINALYZE_KEY, NEWHEDGE_KEY, GROQ_API_KEY\|\|GROQ, GEMINI_API_KEY, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID | 100 | `research` (queue, no cancel) | yes (Groq, Gemini) | see F2, F3 |
| fast lane (fast.yml) | cron `*/5` + dispatch (really cron-job.org) | `rm.fast` (guard.apply, demo mirror, dashboard refresh) | force-push `state` only if booked and sha unchanged; Pages deploy | RM_RELAY_KEY, RM_OWN_RELAY, BINANCE_DEMO_KEY/SECRET | 8 | `fast` | no | see F3 |
| evolve (evolve.yml) | dispatch only (research dispatches at 01 UTC; overseer re-kick) | `rm.evo.run 90` | force-push branch `evo` | GROQ_API_KEY\|\|GROQ, GEMINI_API_KEY | 150 | `evolve` | yes | `if: always()` save of evo archive; archive is one force-pushed commit, no history |
| Data Vault (vault.yml) | cron `23 3 * * *` (fires ~13:00 in practice) + dispatch | `rm.vault` copies finished days state -> vault | append-only branch `vault` (3 push retries) | none (GITHUB_TOKEN) | 20 | `vault` | no | low; reads state read-only; only covers collect/ + archive/, NOT memory.json |
| Agent Team (agent_team.yml) | cron `0 0 * * 0` + dispatch | `rm.agent_team`, `rm.planner` | commits to `main` (3 retries) | COINALYZE_KEY, GROQ_API_KEY\|\|GROQ, GEMINI_API_KEY, RM_RELAY_KEY, RM_OWN_RELAY | 90 | `agent-team` | yes | low (retry loop result not checked) |
| audit (audit.yml) | dispatch | `rm.walkforward 8`, upload artifact | none (contents: read) | none | 240 | `audit` cancel-in-progress=true | no | no |
| blitz-backtest | dispatch | `rm.blitz_backtest 6` | commit to `main` | none | 240 | `blitz-backtest` (cancel=true) | no | low |
| collect_test | dispatch | inline python collector probe | none | none | 20 | none | no | no |
| labtest (labtest.yml) | dispatch, input `module` | `python -m ${{ inputs.module }}` (arbitrary module) | artifact only | COINALYZE_KEY, GROQ*, GEMINI, BINANCE_DEMO_KEY/SECRET, RM_RELAY_KEY, RM_OWN_RELAY | 120 | none | yes | no |
| sweep (Universal blitz sweep) | dispatch | `rm.sweep` | `rm/studies/sweep.json` to `main` | COINALYZE_KEY, RM_RELAY_KEY, RM_OWN_RELAY | 300 | `universal-sweep` | no | low |
| arbiter_study | dispatch | `rm.arbiter_study` | studies json to `main` | same 3 | 340 | `universal-sweep` | no | low |
| arbiter_windows | dispatch | `rm.arbiter_windows` | same | same 3 | 340 | `universal-sweep` | no | low |
| pattern_lab | dispatch | `rm.pattern_lab` | same | same 3 | 340 | `universal-sweep` | no | low |
| exit_policy | dispatch | `rm.exit_policy_study` | same | same 3 | 300 | `universal-sweep` | no | low |
| profit_stop | dispatch | `rm.profit_stop_study` | same | same 3 | 300 | `universal-sweep` | no | low |
| loss_cap | dispatch | `rm.loss_cap_study` | same | same 3 | 300 | `universal-sweep` | no | low |
| smart_study | dispatch | `rm.smart_study` | same | same 3 | 300 | `universal-sweep` | no | low |
| study_exits | dispatch | `rm.study_exits` | same | same 3 | 300 | `universal-sweep` | no | low |
| short_sweep | dispatch | `rm.short_sweep` | same | same 3 | 300 | `short-sweep` (separate group) | no | low |
| level_study | dispatch | `rm.level_study` | same | same 3 | 90 | `level-study` | no | low |
| session_study | dispatch | `rm.session_study` | same | same 3 | 90 | `session-study` | no | low |
| regime_backtest | dispatch | `rm.regime_backtest` | same | same 3 | 90 | `regime-backtest` | no | low |

Only 4 workflows call an AI model (research, evolve, agent_team, labtest). Only research+fast+evolve+vault+agent_team are part of the running system; the other 17 are manual one-shot studies (all `workflow_dispatch`, 1-6 runs each, last used Nov 11 - Dec 3).

## 3. Run statistics (gh run list, last 30 runs per workflow; fast/research also over 3 days)

| workflow | n | success/fail/other | event mix | median dur | max dur | timeout | last run (UTC) |
|---|---|---|---|---|---|---|---|
| fast lane | 30 (910 in 3d) | 30/0/0 (910: 907 ok, 3 in progress at fetch) | 30 dispatch | 0.7 min | 0.8 | 8 | 12-08 11:35 |
| research | 30 (82 in 3d) | 28/1/1 queued | 28 dispatch, 2 schedule | 23 min (18.3 median over 3d, p90 26.5) | 37 | 100 | 12-08 11:17 |
| evolve | 28 | 26/2/0 | 27 dispatch, 1 push | 101 min | 103 | 150 | 12-08 01:53 |
| Data Vault | 16 | 16/0/0 | 15 schedule, 1 dispatch | 0.4 | 0.6 | 20 | 12-07 13:50 |
| Agent Team | 14 | 12/2/0 | 3 schedule, 11 dispatch | 0.5 | 2.2 | 90 | 12-06 05:27 |
| labtest | 30 | 28/2/0 | dispatch | 4.1 | 55 | 120 | 11-16 |
| audit | 1 | 0/1/0 | dispatch | 79 | 79 | 240 | 11-11 (the only run FAILED, never re-run) |
| Arbiter windows | 1 | 1/0/0 | dispatch | 126 | 126 | 340 | 12-03 |
| Arbiter study | 1 | 1/0/0 | dispatch | 75 | 75 | 340 | 12-03 |
| Pattern lab | 1 | 1/0/0 | dispatch | 29 | 29 | 340 | 12-03 |
| Short-first sweep | 3 | 3/0/0 | dispatch | 29.5 | 38 | 300 | 11-30 |
| Universal sweep | 1 | 1/0/0 | dispatch | 37 | 37 | 300 | 11-28 |
| blitz-backtest | 1 | 1/0/0 | dispatch | 53 | 53 | 240 | 11-23 |
| Exit-timing (study_exits) | 5 | 5/0/0 | dispatch | 2.7 | 2.9 | 300 | 11-30 |
| Collector test | 6 | 6/0/0 | dispatch | 0.8 | 0.9 | 20 | 11-30 |
| smart / exit_policy / loss_cap / profit_stop | 1 each | all success | dispatch | 2.3-3.3 | | 300 | 12-02 |
| regime / level / session | 1 each | all success | dispatch | 2.0 / 2.0 / 1.8 | | 90 | 11-23 to 11-26 |

Failures: all non-research failures are old (evolve 11-13 x2, labtest 11-13 x2, agent_team 11-18 x2, audit 11-11). Nothing failing in the last 2 weeks except the deliberate alert exit below. Headroom is large everywhere except evolve (101 of 150 min, ok) and arbiter_windows (126 of 340).

Last 24h (to 11:40): fast 288 dispatches (100% of 288 slots) + 2 schedule; research 24 dispatch + 2 schedule (26 runs, one is the ghost below).

## 4. Findings

### HIGH

H1. Monitoring blind to a stale or dead clock (single point of failure + no dead-man's switch). VERIFIED/SUSPECTED.
- Everything depends on cron-job.org plus a PAT owned by the user (ROADMAP.md:181 token rotation still open). If that job or token dies, GitHub's own cron gives ~8 research runs/day and ~3 fast runs/day (VERIFIED rates above). The in-repo repair (overseer.py:125-137) runs INSIDE the research run, so it cannot revive research itself, and revives fast at most once per 2h.
- health.py:179-180 explicitly excludes "hourly runs happen" from `alertLevel`, so missed hours are WARN on the dashboard only and never produce an alert. There is no external watcher (nothing outside GitHub pings if no run for N hours). Already visible once: 12-07 18:44 -> 20:41 gap (1.9 h) with a run stuck `queued` (H3).

H2. Telegram alerting is not configured, so alerts degrade to a failed-run e-mail, and a red system alerts once per day at most. VERIFIED.
- Run log of 47952307113 (12-08 00:17): `TELEGRAM_BOT_TOKEN:` and `TELEGRAM_CHAT_ID:` print EMPTY (other secrets print `***`), same for `NEWHEDGE_KEY:`. memory.json `overseer.sentVia` = None and the daily report went to GitHub issue #24 (open) instead (overseer.py:164-166 only sets sentVia on the Telegram branch).
- Consequence: health.py:192-194 falls back to `alert.txt`, which makes the research step `alert (a red run sends the owner an e-mail)` exit 1. That did fire: run 47952307113 failed at that step; `mem.alertedFor` = "health red (FAIL) in the last 3 runs2026-12-08". So the alert path works, but via a red run (relies on GitHub failure e-mails) and is deduped to once per reason per day (health.py:187), so a persistent FAIL produces one e-mail per day.
- Health has been FAIL for 14+ consecutive runs (alertLevel FAIL from at least 12-07 22:36 to 12-08 10:34; 11:35 shows overall FAIL). Cause (VERIFIED, health.json): "data promises kept": `aggflow.parquet` recorder stopped 12.6-29.7 h ago, plus `etf_flows.parquet`. Not in my scope to fix, but it shows the system tolerates a long red state with a single e-mail.
- Also unset: NEWHEDGE_KEY (collect_more.py:145-146 returns "not set; nothing written", so that collector silently writes nothing; it surfaces only as a collector check if wired).

H3. Hourly runs can be lost and a "ghost" run stays queued. VERIFIED.
- Run 47899882283 (dispatched 12-07 19:17:02) is still `queued` with zero jobs ~16 h later; neighbors before/after succeeded. Health history shows the hole 18:44 -> 20:41. A `research` concurrency-group queue holds at most one pending run, so a run stuck pending can swallow later ones until GitHub drops it. Needs a cancel or an explanation (GitHub incident?); nothing in the repo detects or cancels stuck runs. SUSPECTED root cause (platform).

### MEDIUM

M1. Fast lane is silently skipped about 32% of the time and always reports green. VERIFIED.
- fast.yml:35-37 gate: `rm.fast` only runs when no research run is `in_progress`. Overlap computed from 3 days of runs: 288 of 910 fast runs (31.6%) landed while research was running (research median 18 min, p90 26 min, max 37 per hour). Confirmed in run 48051165789: step `Run python -m rm.fast` = skipped, job success, 44 s.
- Also `rm.fast` has `continue-on-error: true` (fast.yml:37), and rm/fast.py swallows most exceptions. So 910/910 green says nothing about whether trade targets/stops were booked. The overseer "fast lane runs" check (overseer.py:127-131) only tests that a run was CREATED within 40 min, so it cannot see skipped or failing python. Mitigation present: server events replay via `since` pointer (guard.py apply), so bookings are delayed up to the research duration, not lost. SUSPECTED: price-minute precision of fills is unaffected, but demo-mirror actions (Binance) are delayed the same way.

M2. State branch is a single force-pushed commit; races can drop writes; restore failure can wipe state. VERIFIED code / SUSPECTED occurrence.
- research.yml:119 `git push -qf ... state` always; fast.yml:55-57 checks `git ls-remote` sha against the sha it fetched, then force-pushes (a small time-of-check/time-of-use window, and fast is gated off while research runs, but a fast run started in the last seconds before a research run can book and push after research has already fetched; research's later force-push then discards that booking; the next fast run books again, per the comment at fast.yml:53). Net: lost write is possible but self-healing for guard events; not self-healing for demo-account actions (SUSPECTED).
- research.yml:44-51: restore is `if git ls-remote --exit-code --heads origin state ...; then fetch...; fi`. If ls-remote fails transiently (network), the step is silently skipped, `rm.run` starts from a fresh blank memory (run.py:28-44 returns a new memory if the file is missing), and the always-run save step force-pushes it over the live branch: the whole paper account, ledger, tests are overwritten. No history to roll back to (single commit, force). Vault (vault.yml) copies only collect/ and archive/, not memory.json or the account. Nothing has gone wrong yet that I can see, but this is a single-failure data-loss path. (fast.yml's fetch is unguarded, so it fails loudly instead, which is the safer pattern.)
- Evolve (evo branch) and vault (vault branch) use separate branches; no push contention with `state`. Studies push to `main`; their 3-retry loops end with `sleep`, so exit status is 0 even if all three pushes fail (silent loss of study results). LOW impact.

M3. `research` run takes 18-37 min and can fail with the hourly slot busy: fine today (100 min timeout, median 18), but the "promotions" step alone took 415 s of the last 18-min run (health.json timings, panel 106 s, live data 67 s). No finding of slowdown: overseer "runs are not slowing down" check exists (overseer.py:~187). No action needed beyond watching.

M4. Pages: deploy steps in research and fast are all `continue-on-error: true` (research.yml:129-137, fast.yml:60-67). A failed Pages deploy never turns the run red. Today it works (deploy-pages step success in run 48048214040; live URL `last-modified` 2026-12-08 11:36:09 GMT, within 1 min of the run end). Public repo: standard runners and Pages are free with no minute cap, so the 288 + 24 runs/day are within limits; the only soft limits are the Pages 10 builds/hour guideline (soft, not enforced by this setup visibly; research 1/h + fast only when something booked) and the 10 GB Actions cache (research caches only when data version changes, comment at research.yml:98).

M5. Cache save races: run 47952307113 log: "Failed to save: Unable to reserve cache with key models-...: another job may be creating this cache." harmless (continue-on-error), cache keys content-hashed. LOW.

### LOW

L1. audit.yml's single run (11-11) FAILED after 79 min and was never re-run; stale (a manual, nothing depends on it).
L2. 17 manual study workflows write to `main` with `contents: write`; 9 of them share group `universal-sweep` (serialized; a third queued run is canceled by GitHub because only one pending is kept, so back-to-back dispatches can lose a study). Group name `universal-sweep` also used by arbiter_* and pattern_lab, which is by design but undocumented.
L3. labtest.yml:45 `python -m ${{ inputs.module }}` is expression-injected into the shell; needs write access to dispatch, and the job has Binance demo keys + Groq/Gemini in env. LOW (owner-only repo), but prefer passing via env var and an allow-list.
L4. Third-party/official actions pinned by tag, not SHA; pip install unpinned versions? (requirements.txt not checked).
L5. `fast.yml` job has `environment: github-pages` and `permissions: pages, id-token`: every fast run sits in the Pages environment (could be subject to deployment protection rules if the owner ever adds reviewers; then fast would hang).
L6. GitHub disables scheduled workflows after 60 days of repo inactivity; the monthly heartbeat (research.yml:122-128, `|| true`) exists to prevent this, but only matters for the backup cron. Last main commit Dec 6, fine.

## 5. Monitoring modules: what is checked and what is not

rm/health.py (writes docs/health.json, 96-run history; 29 checks as of 11:35 run, 3 non-OK):
- Checked: hourly gaps (WARN only, excluded from alerts), live-data lag, run time (<50 min OK; "limit 100"), RSS memory, archive lag, relay answers, every p_/x_ measurement present now vs last week, spot/Hyperliquid, each collector, own-server recorder + disk/mem/CPU (via recorder status), AI brief age, state size (100 MB file limit), calibration, new-evidence lags, hour-completeness of the irreplaceable recordings (rec_depth, rec_funding, rec_liq, hl_whales; 48 h window), server guard sync, challengers, referee training age, kill switch, Groq answers.
- Alert rule (health.py:186-196): Telegram/e-mail only when (a) overall FAIL in 3 consecutive runs, (b) the same API check bad for 6 runs, or (c) kill switch tripped; max one per reason per day.
- Not checked / blind spots: (1) Actions-side health: no check of workflow run conclusions, queue age, or whether the run was dispatched on time (only run-history gaps, WARN); (2) fast lane output (see M1); (3) Pages deploy success; (4) the vault workflow (last success, branch growth, schedule drift; vault ran 9-14 h late and skipped 12-02, nothing noticed); (5) evolve job failures (only "last night finished <30 h" via summary.json); (6) cron-job.org job and token expiry; (7) secrets present: nothing verifies TELEGRAM/NEWHEDGE are set (both empty today); (8) state-restore failure / empty memory at start of a run (M2); (9) the demo copy WARN is visible but not alert-level (currently "HTTP 400 /fapi/v1/algoOrder code -2021 Order would immediately trigger; demo vs paper -1.31%", VERIFIED in health.json).
- health.json itself is on the Pages site and in `state`, written by the same job it monitors: a crashed job writes nothing, so absence of data is the only signal.

rm/overseer.py: data-promise checks (aggflow, etf_flows broken today), scored-candidate growth, stuck promotions (3 h), fast-lane freshness (created within 40 min; kicks at most once per 2 h), demo sync, nightly evolution fresh (<30 h; re-kicks evolve once per 20 h if missed between 03-20 UTC), whale accounts, slowdown. Daily report: issue #24 now (Telegram unset), one issue per day, previous closed (overseer.py:164-175). `repairsToday` = [] and `fastKick`/`evoKick` = None, so no repair has ever been needed or done since those fields exist.

rm/integrity.py kill_check (integrity.py:127-152): drawdown over `C.KILL_DD` or calibration drift closes all trades and pauses until a human bumps `C.KILL_RESET`. It runs inside the hourly run only; the fast lane does not call it (fast.py never calls kill_check), so intra-hour drawdown is only caught at the next hour. Alert for it depends on H2 (e-mail fallback).

rm/guard.py (server side watch): `sync` pushes open positions to the AWS server; `apply` books target/stop/shock events with idempotency (`evT`, `evBar`, `lastBar`, `since` with 180 s overlap). Failure to reach the server is returned as `{"error": ...}` and swallowed; the health check "server guard" is WARN only. fast.py prints "server was restarted; handing it the open trades again" and resyncs, a good self-heal. No alert if the AWS server is down for hours except the WARN row plus the Groq/relay checks.

rm/fast.py: no research/no entries, exceptions per block swallowed (`demo account failed`, `dashboard refresh failed`, `mark failed` only print), writes `fast_changed` marker only when something booked. Combined with continue-on-error in the YAML, failures are invisible in Actions (M1).

## 6. Secrets: names in workflows vs read by code

| secret (workflow) | env var in job | read in rm/ | state today |
|---|---|---|---|
| GROQ_API_KEY \|\| GROQ | GROQ_API_KEY (research, evolve, agent_team, labtest) | GROQ_API_KEY (11 reads) | RESOLVED: workflows fall back `secrets.GROQ_API_KEY \|\| secrets.GROQ`; log shows `GROQ_API_KEY: ***` (non-empty). Which of the two secrets is defined cannot be told (masked); ROADMAP.md:180 says the owner stores it as `GROQ`. The 12-08 log shows qwen/gpt-oss answering, so the key works. |
| GEMINI_API_KEY | same | 6 reads | set (`***`) |
| RM_RELAY_KEY, RM_OWN_RELAY | same | 5 reads each | set |
| BINANCE_DEMO_KEY/SECRET | same | demo.py | set (demo works, with the -2021 error above) |
| COINALYZE_KEY | same | 3 reads | set |
| NEWHEDGE_KEY | research only | collect_more.py:145 | EMPTY in run env: collector writes nothing. Not set, or the secret does not exist. |
| TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID | research only | health.py, overseer.py, report.py (3 reads each) | EMPTY (H2). Never exposed to fast.yml or evolve, so an alert raised there could never send. |
| `GH_TOKEN` (= github.token) | research step `research day` | overseer.py:106 | ok; fast.yml gives `actions: read` only and uses GH_TOKEN for `gh run list`. Overseer's dispatch of fast/evolve needs `actions: write`; research has it (research.yml:12). |
| RM_RELAY_URL / RM_RELAY_URLS / RM_BUDGET | not passed by any workflow | read in code | defaults used; harmless but means these env overrides are dead. |

Studies get COINALYZE_KEY + RM_RELAY_KEY + RM_OWN_RELAY but not GROQ/GEMINI, consistent with "no AI".

## Owner questions

1. Is cron-job.org (job + token) the intended clock? When was its GitHub token last rotated (ROADMAP.md:181 still open), and what happens if it expires: do you get an alert from anything outside GitHub?
2. Do you want Telegram on? TELEGRAM_BOT_TOKEN/CHAT_ID are empty in the runs; alerts reach you only as "failed run" e-mails and a daily GitHub issue. Same for NEWHEDGE_KEY (collector silently idle).
3. Run 47899882283 (queued since 12-07 19:17): cancel it? Do you want a watchdog that cancels runs queued more than 30 min?
4. Should the fast lane run while research is in progress (it is skipped 32% of the time by design to avoid the state race)? Is up-to-18-26 min of delay in booking acceptable for stops/targets and the Binance demo mirror?
5. Do you want state history (e.g. keep N daily snapshots on a `state-backup` branch, or add memory.json to the vault) and a guard that aborts the save step if the restore step failed? Right now a transient restore failure would overwrite the live paper account with a blank one.
6. Vault fires ~13:00 UTC (cron 03:23) and missed 12-02: acceptable (it backs up finished days only), or move it to cron-job.org too?
7. Health has been FAIL ~13 h (aggflow / etf_flows recorders stopped): who owns restarting the recorder, and should FAIL for 3 runs page you every day or only once?
