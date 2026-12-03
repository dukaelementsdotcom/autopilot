# Model orchestration playbook (owner, Dec 3)

Goal: the most useful work per unit of plan usage, with the strongest model reserved for decisions that can cost real money.

## Where models are used
- The trading system (GitHub Actions: data, Arbiter, studies, dashboard) calls NO model API. It is pure code and statistics, so it costs nothing in model usage.
- Model usage is development work only: writing code, designing tests, reviewing changes, analysing results.

## Tiers
| Tier | Model | Use for | Never use for |
|---|---|---|---|
| 1 | Haiku 5.5 | run status, reading results, collecting data, small dashboard edits, formatting, commit and push, monitoring wakeups | live-code decisions |
| 2 | Sonnet 5.5 (Opus 5.5 when headroom allows) | writing and changing code, writing hypotheses and kill rules, analysis, first-pass review | final sign-off on live changes |
| 3 | Fable 5.2 | final review of changes to live trading code, hard root-cause problems that tier 2 failed twice | routine work |

## Escalation triggers (to tier 2 or 3)
- Escalate to tier 2 when: a task writes new code, or a result needs interpreting.
- Escalate to tier 3 only when: (a) the change touches trade logic, exits, sizing or the guard (rm/referee.py, rm/shorts.py, rm/guard.py, rm/longs.py, rm/specialists.py) AND it is about to change live behaviour; or (b) tier 2 failed two attempts at the same problem.
- Never escalate to tier 3 to get a second opinion on a result. Batch those for tier 2.

## Review rules
- A reviewer gets the code, the diff, the test output and the question. It does NOT get the author's conclusion, so it cannot simply agree.
- One tier-3 review per live change, and only after the change passes its test.
- Batch: collect questions during the day and send them as one review.

## Budget and evidence
- Each tier-3 call is logged in docs_audit/ESCALATIONS.md: date, task, why it escalated, what it found, and whether the finding changed the change (yes or no).
- Once a month: if tier-3 reviews have found nothing for 3 months, downgrade the trigger. If they keep catching real faults, keep it.
- Weekly cap: at most 3 tier-3 calls, unless a live change needs one.

## Start-of-session checklist
1. Start on tier 1. Ask whether the task writes code or interprets results. If yes, switch to tier 2.
2. Do not touch the live-trading list above without a tier-3 review planned.
3. Write the escalation log entry when a tier-3 call is made.

## Limits of this playbook
- It cannot see plan quotas. The owner checks usage in the account and adjusts the caps.
- It cannot start itself when a plan is bought. It applies from the next session that follows it.

## Activation (when the owner texts that Pro is bought)
Start the workflow in this order, in the first reply of that session:
1. Apply the tier rules above for every task from here on.
2. Check the open items and report them in one short message:
   - aggflow backfill progress (rm/studies and the state's aggflow.parquet coverage)
   - the shadow test of dropping the real-money family from the short side (propose it; do not make it live without the owner's go)
   - pattern lab and arbiter_windows results (latest runs in Actions)
3. Queue the next development items as tier-2 tasks: new hypotheses for the long side (the stop study shows longs lose in every regime), and the trade-flow witness once it has enough history.
4. Start the escalation log entry for any tier-3 review before it is run.
Nothing changes live without the owner's go.
