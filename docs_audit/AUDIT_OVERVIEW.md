# Audit: Overview tab (Dec 3)

Checked from report.py. Verdicts: KEEP · RENAME · MERGE · MOVE · REMOVE.

| Block | What it shows | Source | Verdict | Issue |
|---|---|---|---|---|
| Growth (goals ladder, growth path, wishlist, proposals, plan) | Progress toward goals, plus the wishlist and proposals | D.growth, D.goals, D.wishlist, D.proposals, D.plan | SPLIT | Mixes goals (keep) with wishlist and proposals (move to Build board) |
| Glance: paper account, right now, market and sides, needs you | Equity since start, current position, regime, what needs attention | R.acct, R.regimeNow | KEEP | Good top row. Its "since start" wording is fine |
| Arbiter card | Equity again, average per trade, deepest drop, what the money means | R.acct, R.obs.arbiter | MERGE into glance | Repeats the same equity and drawdown as glance |
| Observed stats (learning, risk, regime, judge) | Honest measured results | R.obs | KEEP | This is the measured-truth block |
| Story (one paragraph) | Text summary of the same numbers | R.acct, R.closed | REMOVE | Repeats glance and the Arbiter card |
| Self-check | Health of every automatic part | health.json | KEEP, collapsed | Operations, not trading |
| Overseer | Data-promise breaks | overseer | KEEP, collapsed | Operations, not trading |
| Signals now | Entries from the champion rules, labelled "best-rule account" | D.signals | MOVE to Rules | Not the Arbiter's decisions, and the label says so. Confusing next to the Arbiter |
| KPI tiles (four) | Referee account, live shorts, grade A per day, upgrades under test | R.acct, R.shadow.short, R.callRate, R.chal | MERGE | "Referee account" is the cautious Arbiter under another name. "Upgrades under test" counts every contestant, including paused ones. "Live calls (shorts)" is unclear |
| Paper accounts (mini) | Arbiter (10x) and Binance demo | R.acct, R.demoAcct | KEEP the demo check, MERGE the rest | Same numbers as glance |
| Recent events | Promotions and drops | D.events | KEEP | Links to the pipeline |

## Naming problem

The same account is called "Referee account" (KPI), "Arbiter (10x)" (mini), "Arbiter" (card and story), and "Cautious Arbiter" (open table). Pick one name: **Arbiter (cautious champion)**, and use it everywhere.

## Missing

- **Blitz:** the most promising account has no tile on Overview. Add its equity, closed trades and open position beside the Arbiter's.
- **Pipeline position:** nothing shows how many rules, witnesses and contestants are in each stage. The pipeline view (planned) should replace that.

## Proposed Overview (after changes)

1. Glance row: Arbiter equity, Blitz equity, market, what needs you.
2. Observed stats (measured results).
3. Recent events.
4. Collapsed: self-check, overseer, Binance demo check.

## Static text: what should change

Rule for the dashboard: a fixed sentence may define a thing (what a rule is). It may not state a fact the data can change. Facts come from the data at render time, with their age.

| Text | Where | Problem | Fix |
|---|---|---|---|
| Market brief heading "written from today's headlines" | Overview, market brief | Refreshed up to 8 times a day, but the heading claims "today" whatever the age | Show the age, and mark it stale past a set time |
| Coming-up calendar | Overview, market brief | Shows the next events, but nothing marks an event as passed | Mark an event as passed when its time is past |
| "What the machine does" paragraph | How it thinks | Numbers ("6 years", "50 coins") written as fixed text | Render from the data (history length, coin count) |
| "Target is always +2%", "stop sits 1.25× its daily move" | Rules explanation | Fixed copy generated at build from constants | Render from the live configuration |
| Empty-state text ("Nothing promoted yet… this is normal") | Recent events | Fixed claim about the future | Show the count and the date of the last change |
| "What it means" lines on the Arbiter card | Overview | Fixed explanation of a live number | Keep the definition; render the number beside it, not inside the sentence |

Placeholders (⟦TARGET⟧, ⟦TOPN⟧, ⟦HOLDM⟧, ⟦NFAM⟧, ⟦RISKA⟧) are filled at build time. They stay correct only until the config changes without a rebuild, so they should be filled at render time instead.
