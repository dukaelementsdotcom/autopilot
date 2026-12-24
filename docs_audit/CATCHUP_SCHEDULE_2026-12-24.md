# Sessions the Dec 24 catch-up prepared (create them with create_trigger when the owner says yes)

The Dec 24 catch-up ran as a scheduled task, and a scheduled run may not create scheduled tasks. When the owner says yes in that chat,
create these three one-shot sessions exactly as written: notifications push on, run_once_at as given, zone Africa/Nairobi.
Afterwards replace "(the catch-up could not create the session ...)" in PLANNED_BUILDS.md with "(scheduled <date>)".

## Shared block (put it at the top of each prompt)
Volvox scheduled build session (prepared by the Dec 24 catch-up from docs_audit/PLANNED_BUILDS.md). Owner Dagmawi: not a programmer,
Nairobi UTC+3, plain English, one clear path, no option lists. Owner, Dec 17: "make no mistake that we don't miss any of the planned
builds, not any of them, nothing skipped".
SETUP: repo GitHub dukaelementsdotcom/autopilot (add it with push access, shallow-clone; push straight to main, no pull requests).
pip install --break-system-packages -r requirements.txt pyarrow pytest. Read docs_audit/HANDOVER.md top notes, docs_audit/SESSION_2026-12-23.md
sections 5 and 7 (owner's rules; state: git fetch origin state, memory.json, R = memory['referee']) and docs_audit/PLANNED_BUILDS.md.
RULES: Blitz 30% margin / 20x is never tested or changed. Free tiers only. Nothing changes live trading without the owner's Approve
(never press Approve / Reverse for him). Never print secrets. Model: owner's latest rule (Dec 23) "use only Opus 5.6" for the session and
its helpers. Anything touching live trading or the Arbiter's odds: one independent review by a separate agent (Agent tool, model opus),
logged in docs_audit/ESCALATIONS.md, findings fixed before push. Push only when the whole test suite is green. Keep usage modest; never
wait inside the session for a later run. TICK RULE: before you stop, tick your items in PLANNED_BUILDS.md: `[x] done <date> (result,
file/commit)` or `[ ] NOT DONE <date>: <why, what is left>`; never delete an item; a study that fails its test still counts as done. Add one
dated line at the top of HANDOVER.md, commit, push, then SendUserMessage once with a short plain-English summary; final reply one line.

## A. Tue Dec 29 2026, 11:53 Nairobi: retrain result + witness continuity + liqh witness
1. Mon Dec 28 weekly retrain: the 16 approved invented-formula changes (voter cards, rm/voters.py) were to be tried and each kept only if
   the odds are no worse. Read the result per change, check the dashboard shows one for each, record it. If they were not tried, find why;
   fix if small (tests + review) or say exactly what is left.
2. BUILD witness refit continuity: the weekly retrain makes every witness untrained; they leave the race, their paper accounts restart and
   there are ~8 h of cp gaps while 3 per run are refitted (rm/witnesses.py MAX_PER_RUN; born dates already fixed via R['chalBorn']). Keep the
   account and record through a refit and keep scoring with the old model until the new one is fitted. Tests; independent review.
3. BUILD liqh (hourly liquidations, Coinalyze, ~90 days) as a live-style witness (rm/livew.py pattern: warm-up, then train on the recorded
   window, like poly / recorder) so it stops 'waiting' and races in the normal add-on test (rm/layers.py). Paper racing only. Tests; review.

## B. Wed Dec 30 2026, 10:22 Nairobi: events and shock-voice family doors, then retire full-data
1. Give the full-data Arbiter's 'events' voice (ev_* columns, rm/events.py) and 'shocks' voice (sh_* columns, rm/shocks.py; row t sees hour
   t-1) their own data-family doors in rm/witnesses.py / rm/layers.py, like 'weather' (Dec 23), so each races alone in the add-on test ->
   Needs you -> owner Approve. Timing: a reading must end at the open of the call hour t. Tests; independent review.
2. Then retire the 'full-data' contestant (owner's plan, handover Dec 13): park it with its records kept (R['parked'] pattern), remove its
   scoring work from the hourly run, keep the dashboard truthful. Tests; independent review (it is an odds contestant).

## C. Thu Dec 31 2026, 10:14 Nairobi: liquidation lean, judged once
Run `python3 -I docs_audit/studies/liq_lean_2026-12-24.py <state dir>` (state dir = a copy with archive/ledger.jsonl.gz, memory.json,
collect/rec5m_liq.parquet from the state branch; OUT=docs_audit/studies/liq_lean_2026-12-24.out.txt). It was frozen on Dec 24 before
looking: never edit it. If it prints WAITING, record the counts and say when it will have enough (about 270 graded calls a day, labels ~2
days late); the next weekly Tue evidence check runs it again. If PASS: build the data family door in rm/layers.py (like sig-rule232),
racing only, tests + independent review; it reaches the odds only through Needs you -> Approve. If FAIL: record it, never re-test.
