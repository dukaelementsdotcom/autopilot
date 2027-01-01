# Tier-3 escalation log

| Date | Task | Why it escalated | What it found | Changed the change? |
|---|---|---|---|---|
| 2026-12-08 | Cost assumption 0.1% -> 0.25% (config.FEE, ~40 uses) + measured costs (rm/costs.py) | Changes how every trade/exam is graded (live trading logic) | Tier 3 (Fable) unavailable without paid credits (owner: free only), so reviewed by Opus 5.5 as substitute, independent, given code+diff+tests+question only. Round 1: DO NOT SHIP -- 'double costs' stress would have killed ~17 of 27 champions; costs read a dead field (slipLog); break-even stops would move 0.2%->0.5%; pairs/carry double-counted; fulldata cost loosened. Round 2 after fixes: SHIP (minor: certify still uses FEE; paused rules not listed on dashboard) | Yes: 6 fixes + 7-day pause instead of kill |
| 2026-12-08 | Graduate recal to Arbiter (owner's decision) + retire ~40 contestants + archive accounts on promotion | Changes the live Arbiter's odds | Opus 5.5 substitute (tier 3 unavailable without paid credits). Verdict: ship with changes -- recal map extrapolated a cliff beyond its data (0.75 -> 0.93); retired witnesses would turn health red within 48h; 'previous' was not the exact old Arbiter; Blitz accounts needed a switch marker. Minor follow-ups listed (dashboard look odds, adapt double-correction, planner text) | Yes: 4 fixes (support-limited recal map, parked witness status, exact 'previous', account switch marker) |

## 2026-12-09 · Market climate model (rm/climate.py, climate-side contestant)
- Why: new model that can feed the full-data Arbiter and a contestant's side switch (rm/referee.py touched behind a cfg flag that is off for the champion).
- Reviewer: Opus 5.5 (tier-3 substitute; Fable needs paid credits), read-only, given the diff, tests and questions only.
- Found: no look-ahead; champion untouched in every path. Fixes required: (1) live hours had no climate value until the day's refit (the refit time drifts) -> today's 00:00 forecast is now always filled from the latest models; (2) the 'proven' bar was too low -> day-block bootstrap on the log-loss gain, trading test must beat always-long and the best simple rule, calm/wild needs 3 of 4 slices, and a forecast feeds only after 2 proven refits in a row (hysteresis); (3) side switch now uses the 00:00 forecast (the hour it is judged on); UTC parsing fixed; report reads the fee from config.
- Changed the change: yes (all of the above). Tests 72/72.

## 2026-12-09 · Side switch record (rm/referee.py _ledger_calls, _shadow_resolve)
- Why: the long/short on-off switch read a scorecard that stopped recording on Dec 5 (it graded with a different bar than the Arbiter trades on), so it was frozen on old data. Live-trading file.
- Reviewer: Opus 5.5 (tier-3 substitute), read-only, with the diff, the test and the live state; it simulated before/after on the live state.
- Found: no change today (longs stay off, shorts stay on); bugs: one cutoff for both sides dropped 40 short calls; the record could shrink if the old scorecard ever added a call; grades other than A/B and non-standard shapes let through; promotion counted calls, not market moves.
- Changed the change: yes - per-side switch-over fixed once in R['sideRecordFrom'] (append-only), only A/B at the standard +2%/48h shape, and a side now needs the hit rate per market move as well as per call before it is switched on. Re-simulated: longs off (per-move hit 21% vs 61% needed), shorts on (85% vs 67%, 11 moves).

## 2026-12-09 · REAL money: Blitz copied on the owner's Binance futures account (rm/realcopy.py, /real/fwd on the server)
- Why: first code that places real-money orders (owner's $3 test this month, Blitz at 20x, 30% margin).
- Reviewer: Opus 5.5 (tier-3 substitute), read-only, given the code, the diff, the tests and six questions; it simulated failures on a fake Binance.
- Found (3 HIGH): (1) a lost answer to the market entry left a 20x position with no stop that the copier then disowned; (2) a failed stop plus
  a failed emergency close left the position unprotected forever; (3) lost / overwritten memory reset the safety rules (second position,
  re-copy of a stopped-out trade, kill switch reset). MEDIUM: stops beyond the 20x liquidation price; balances not re-read after an exit
  (kill switch bypass, oversize); cancel-before-close on exit; Binance's one close-all order per direction (-4130). LOW: no hard caps;
  cancels touch manual orders in that coin; plain-HTTP relay (replay window). /real/fwd route: no problems.
- Changed the change: yes. Entry orders carry an ID from the Blitz trade (vx-COIN-time), recorded before sending and looked up on Binance
  (adopt a lost answer, never copy twice even without memory); every run re-checks each own position's stop/target and retries a failed
  close; close first then cancel; account re-read after exits; kill floor $1.50 fixed in code (resume = owner approval newer than the pause);
  any open position on the account blocks new entries; stop must be inside 80% of the liquidation distance; caps 20x / 30%; -4130 falls back to
  a sized reduce-only target; recvWindow 5 s. Open: HTTPS for the server (relay is plain HTTP; replay risk limited to 5 s and $3).
  Tests 15/15 (130 total).

## 2026-12-09 · REAL copy switched to CROSS margin (owner's decision) + stop check against Binance
- Why: owner chose cross margin ("we have stops; we don't wait for liquidations"); changes how much real money one trade can lose.
- Reviewer: Opus 5.5 (tier-3 substitute), read-only, diff + tests + 3 questions.
- Found: switch itself correct; IMPORTANT (older bug, worse under cross): "protected" was judged from our memory, never from Binance, so a
  stop cancelled or lost on Binance went unnoticed with the whole account behind the trade. Low: liquidation bound ignored maintenance
  margin; Multi-Assets mode would let other assets back the trade; a liquidation would be booked as a stop without its clearance fee;
  dashboard text overstated safety.
- Changed the change: yes. Every run asks Binance (openOrders / openAlgoOrders) whether the stop and target exist and places a missing one
  again; Multi-Assets mode refused; stop distance capped at 10%; liquidations labelled and counted; texts corrected. Server allow-list +3 reads
  (needs relay-update; until then the checks fall back safely). Same session, owner's one-time request: copy Blitz's open HBAR short at the
  current price (only the 2-hour age rule waived, OWNER_FORCE). Tests 20/20 (135 total).

## 2026-12-09 · ACTIVE ARBITER v2 (owner: "build all 6", "change the Active Arbiter now"); also Blitz's entries -> real money
- Why: changes the grading of the Active Arbiter and Blitz (whose trades are copied to the owner's real Binance account).
- Reviewer: Opus 5.5 (tier-3 substitute), read-only, diff + tests + 6 questions; ran its own simulations.
- Found (important): (1) the "measured cost" is entry-only demo slippage (no exit slippage, no funding) and costs.py only ever lets a
  measurement RAISE the cost; v2 used the unguarded estimate -> bar below the real break-even for real money; (2) Blitz takes any grade,
  so the A-bar floor / two-way margin / proven-side halving never reached its entries; (3) the 30-day map needs ~9 losing days to turn
  a side off; side_live lags too; (4) the weekly tests and the risk search graded past months with TODAY's live state (leakage).
  Medium: v2 silently lost in shape=vol / statebar branches (not in use); a promotion of "active" would make the champion v2; adapt2
  partly measured on the fast map's own data; events-aware contestant now confounded; 1-day bootstrap blocks too short; a decline
  never re-asked; a crash in the study retried hourly. No look-ahead in live trading; champion and all other contestants unaffected.
- Changed the change: yes. Cost = max(measured, 0.25%) (item 4 effectively waits for full cost measurement); a positive two-way
  adjustment also raises the relaxed B bar (Blitz); QUICK BRAKE: a side whose last 8 market moves of v2-eligible calls hit 5+ points
  below break-even and lost money is blocked until it recovers; studies and the risk search grade history without v2 (_entry_cfg
  history=True); 3-day bootstrap blocks; re-ask after a decline only for a new brain; study failures recorded. Tests 150/150.
- Effect at push time (owner informed and chose "push with the brake on"): longs blocked (live record), shorts' quick brake tripped
  (last 8 moves 56% vs 68% break-even, -0.74%) -> the Active Arbiter, Blitz and the real copy open no new trades until shorts recover.

## 2026-12-09 (evening) · v2 brake -> warning; squeeze guard + Fed window; early marks (owner: "go ahead" after the HBAR study)
- Why: tested on history first (owner asked): the quick brake's skipped calls earned as much as the taken ones (+0.63-0.68%) -> warning
  only; shorts after a short-squeeze wave and before Fed decisions did worse -> no NEW v2 shorts then; early marks -> faster warning.
- Reviewer: Opus 5.5 (tier-3 substitute), read-only. No critical findings; the guard cannot open, close or resize anything.
- Found: M1 the squeeze evidence overlapped the squeeze hour itself (fair lag-1: -0.35% vs +0.64%, ~1 point, not ~2); M2 a failed update
  left an old wave blocking forever; M3 FOMC minutes/speeches also opened the Fed window; L1 the "monthly" re-test ran hourly on all
  history; L2 recorder gaps filled with 0; L3 dashboard nulls. yE never reaches margins/calibration (checked).
- Changed the change: yes - fair re-test (wave of hour t-1), state reset first + ignored when older than 2 h, rate decisions only,
  record kept between runs and limited to 30 days, dashboard nulls. L2 left as is (borderline). Tests 155/155.

## 2026-12-09 (night) · REAL copy: Blitz's target as a resting LIMIT order + backup trigger; exit price shown (owner approved, open item 4)
- Why: changes how the owner's real-money trades exit (maker fee 0.02% vs taker 0.05%, exact target price).
- Reviewer: Opus 5.5 (tier-3 substitute), read-only, diff + tests + 6 questions; ran its own scratch tests.
- Found: no HIGH. MEDIUM: a stop exit after a part-filled limit could be labelled "target" (labelled by the average exit price);
  booking before Binance posts the closing P&L showed a wrong result / exit price for good. LOW: while the limit was being (re)placed
  the stop was not checked on Binance that run; any limit error switches the limit off for the trade (a timed-out limit may rest
  untracked; reduce-only, removed at exit); far targets may be refused by Binance's price band (falls back to the trigger at the target).
  The SOL short opened under the old code gets a limit at the target, but its trigger also sits AT the target (they race; no safety issue).
- Changed the change: yes. The part the limit did not close is labelled by its own price; booking waits up to 3 runs for Binance's P&L;
  the stop is checked on Binance whenever stop and trigger exist. No server change needed (POST/GET /fapi/v1/order already allowed).
  Tests 35/35 (168 total).

## 2026-12-10 · Entry-hour look-ahead fix (referee._manage) + one-time re-grade of past records (owner: "huge problem, fix it")
- Why: every paper account judged a live-entry trade's entry hour on the whole hour, so stops/targets touched BEFORE the fill were
  booked (NEAR Dec 9, JUP Dec 10: phantom Blitz wins; the real copy, which follows Blitz's exits, lost both times).
- Fix: fill time recorded (when the live prices were fetched); older trades use the logged decision minute, else +20 min; the entry
  hour is judged on Binance 1-minute prices after the fill (spot, rescaled to the futures close; refused if >2% apart; 1000-coins
  tried both ways); no minute prices -> wait up to 3 runs, then a stop anywhere in the hour counts, a target only on the close.
  rm/regrade.py corrects past full exits once (replay on 1-minute prices: stop, target, time limit).
- Reviewer: Opus 5.5 (tier-3 substitute), read-only, diff + tests + 5 questions.
- Found: HIGH re-grade skipped two-part exits (half, then the rest) while the dashboard said "every exit was checked"; MEDIUM: unscaled
  spot prices when the 2% check failed; a frozen trade could miss a real stop; fixed :20 fill estimate (real decision minutes exist);
  re-grade closed trades at "now" before their time limit; unbounded run time; hitTarget meaning changed. LOWs: minutes between the
  price fetch and the fill; 1000-coin spot names; other whole-bar paths (sniper, runs: both parked).
- Changed the change: yes, all HIGH/MEDIUM fixed (two-part exits now counted and stated as not re-graded); tests 192 pass. Dry run on
  real state: Blitz 11 entry-hour full exits checked, 6 real, 5 phantom, correction -$621; champion 11, active 5, events-aware 2
  two-part exits not re-graded. Not fixed: archived records (trimmed) and the tradefeatures archive keep the old exits.

## 2026-12-10 · REAL account in sync to the second (owner: "highest priority ... no loopholes")
- Change: (1) the own server executes Blitz's session time limit at the exact second (setTimeout; Binance key read from its root-only
  /etc/relay.env; close-only); GitHub closes only as a fallback 120 s later or at once when the server has no key. (2) A paper exit by
  stop/target/time no longer force-closes the real trade when the real stop/target are the paper's final ones: Binance's resting orders
  and the timer close it. (3) The paper copy takes the real fill and the real exit (price, Binance's close time). (4) The real copy runs
  right after Blitz decides in the hourly run.
- Reviewer: Opus 5.5 (tier-3 substitute), adversarial, two passes.
- Pass 1 found: HIGH the relay key (plain HTTP) could close positions through the timer; MEDIUM the server cancelled the stop without
  checking the position was flat; paper exit trusted with a moved stop; GitHub trusted its own "armed" flag; stale timers could close a
  later position; wrong exit time. Pass 2 found: MEDIUM cancel + re-arm earlier still possible; LOWs (double close during a firing,
  partial-fill exit price, overlapping hourly/fast runs, labels).
- Changed the change: yes. Server closes only a position whose newest filled entry order carries the timer's id; time bound to the
  signal hour (+4..12 whole hours) and never moved; qty required, never above the entry; stop/target removed only when flat; atomic
  save; restart re-arms only recent timers. GitHub reads the server's timer list every run, re-arms missing ones, cancels strays and
  wrong-time ones (alarm on the dashboard), treats firing/fired as handled. Tests: 55 copier, 94 server checks, 212 total.
- Still open (owner): HTTPS on the server (the relay key travels in plain HTTP); the hourly and 5-minute runs can overlap (pre-existing);
  putting the Binance secret on the server is the owner's decision (server compromise = full trading access).

## 2026-12-10: flow lab -> Arbiter bridge (flow-confirm contestant)
- Why: change to rm/referee.py grading (_cands) and the race (rm/challengers.py); owner: "make no mistakes".
- Reviewer: independent (Opus substitute); got code, diff, tests and questions, not the author's conclusion.
- Found: no look-ahead; champion/Active/Blitz/real untouched today. But: (1) exam ran on all scanned candidates, not the Arbiter's
  takeable calls; (2) contestant could never be promoted (filter always has fewer A calls; also lacked the champion's upgrades);
  (3) mirrored long/short blocks overstated the bootstrap; (4) rows without readings would empty the training part as the ledger grows;
  (5) after a promotion a lab error would have blocked all champion/Blitz entries; (6) repeated weekly exams uncorrected; (7) leaving the
  race lost its record; plus metric mismatch, no gap at the cut, NaN returns, memory use, a no-op test assertion.
- Changed the change: yes, all fixed (see HANDOVER "BRIDGE TO THE ARBITER"). With the fixes the real exam no longer passes (it had
  passed only because of (1) and (3)).

## 2026-12-11: flow lab widened to every scanned coin (bridge input)
- Why: changes the input of the bridge's live filter (referee._cands for flow-confirm) and the hourly run's collectors.
- Reviewer: independent (Opus substitute), code + diff + tests + questions only.
- Found: no look-ahead; buffered readings equal full history (float32 aside). Important: reading_frames ~77 s per run (per-coin set
  rebuild) on the Arbiter's step; no fetch time budget (a hanging API could add ~17 min); exam triggered after 8 of 51 coins, then a week's
  wait, and an extra battery look; livew.py change outside the diff wired the readings as a witness (a second, unreviewed route).
  Minor: write order, unreadable store overwritten, new coins not server-back-filled, KAS/TON without spot data, stale text.
- Changed the change: yes, all fixed; the witness route withheld (needs its own review).

## 2026-12-11: real account re-adoption (ARB incident)
- Why: change to rm/realcopy.py (real money): re-adopt own positions whose record was lost.
- Reviewer: independent (Opus substitute), code + diff + tests + questions only; second pass on the fixes.
- Found (first pass): CRITICAL a manual partly-filled order could make an old Volvox entry look like the owner of the position ->
  adopted and closed at market; CRITICAL missing stop + closed paper trade -> TypeError aborting run() every run; IMPORTANT odd relay
  answers crash adopt; IMPORTANT unparsed algo fields -> needless market close. Minor: tick-rounding re-place, alarm churn, restore sizing.
- Changed the change: yes, all four fixed + regression tests; second pass: "ship".
- Second fix (same day): the own server does not forward GET /fapi/v1/allOrders (allowlist); adopt() falls back to _probe: our entry looked up by ID for each hour of the last 14h, accepted only if the position is EXACTLY it (size within half a lot step, entry price within 1e-6). Reviewer: ship. allOrders added to the server allowlist (deploys with the daily self-update).

## 2026-12-12 (Dec 13 Nairobi): two lanes, one Arbiter, sticky approvals (branch lanes-dec12)
- Task: owner's plan steps 1, 2 (start), 6 + sticky approvals + per-side call rate. Files: rm/lanes.py (new), challengers.py, referee.py (step), fast.py, demo.py, blitz.py, risklab.py, report.py, integrity.py, health.py, growth.py, overseer.py, wide.py.
- Why reviewed: touches the Arbiter's core (promotion, hourly step) and the fast lane that runs the real-money copier.
- Reviewer: Opus (Fable 5.2 refused: account needs usage credits). Given code, diff, tests, live state; not the author's conclusions.
- Found: no CRITICAL. Real money unchanged (Blitz opens with its own fixed sizing dict; `events` never read by _cands). IMPORTANT: (1) since-birth baselines from the removed account -> fixed (lanes.rebase_once); (2) records protected only implicitly -> fixed (explicit skips in sync); (3) sticky approvals never expired / could re-fire / odds-slot swap -> fixed (used once, 14-day life, recal swap held until layered odds); (4) risk search kept old pick, MAX_DD excluded everything -> fixed (grid signature re-run, drawdown reported not excluding, baseline hold 12 h); (5) no control arm -> fixed (blitz_control, graduation vs control); (6) old account without kill switch until its LTC trade closes -> accepted (paper only, hours).
- Changed the change: yes (all of the above). 279 tests pass; synthetic hourly step run twice (old account closed, archived, not re-created).
- Also caught by the author before review: the fast lane would have stopped (incl. the real copier) once R["acct"] was archived -> fixed + test.

## 2026-12-13 (Nairobi): Phase D dashboard rebuild (display only)
- Files: rm/report.py (rewritten), board.py, fast.py, health.py, run.py, planner.py (off), truth.py (new daily dashboard truth check), agent_team.yml (planner step removed).
- Reviewer: independent Opus agent (code, diff, tests, rendered page + variant states; not the author's conclusions).
- Found: no critical; trading files untouched; R unchanged by rendering; no crash on 9 variant states (no acct, no real pos, fresh memory ...).
  IMPORTANT: Blitz "Account now" re-marked by live spot prices disagreed with the stored figure; truth check only self-consistent. Minor: needs() crash on None entry,
  health crash on corrupt truthCheck time, truth import outside safe(), "at None" text, Build board retired list + roadmap archive, truncated promotion text.
- Changed the change: yes, all fixed (stored equity is the only main figure, live estimate labelled separately; truth check also via the fast-lane path and against the copier's own log). 296 tests.

## 2026-12-13 (Nairobi): Phase E(a) owner decisions - no sizing in the Arbiter, exit arms in the Arbiter lane, AI agent team retired
- Files: referee.py (_open flat size, adapt riskMult off), challengers.py (cfg_of active = flat, apply_no_sizing_rule, events-aware parked), lanes.py, blitz.py (docs), report.py (text), overseer.py + research.yml + agent_team.yml (evolution/agent team retired), tests.
- Why reviewed: touches the Arbiter's core sizing path (_open) that Blitz also calls.
- Reviewer: independent Opus agent (diff, tests, live state copy; not the author's conclusions). Two passes.
- Found: no critical; Blitz and the real copier unaffected (traced). IMPORTANT: (1) events-aware would re-register as a sizing contestant once champ events went off -> parked; (2) record not fully flat (add-on to winners, room cap shrinking size, _risk override) -> flat ignores _risk, noadd, and skips a call rather than shrinking it; (3) stale "last night's evolution" text -> marked retired. Minor: rule touched champ prev/since -> no longer; a later Decline could overwrite the superseded receipt -> skipped.
- Changed the change: yes, all fixed. Second pass: ship. 304 tests.

## 2026-12-13 (Nairobi): Phase E(b) data families, one door each, layered odds (rm/layers.py)
- Files: layers.py (new), referee.py (odds_door = the one door; layered_raw in _cands/look/adapt2; LY.update + recal refit in step; door errors visible), integrity.py (recal fitted on the stack's output), challengers.py (recal-swap hold lifted for data families: they stack, never swap), report.py + truth.py (layer:/unlayer: cards, Testing panel), tests.
- Why reviewed: changes how the Arbiter's odds are built (Blitz's entries and the real account follow them once a layer is approved).
- Reviewer: independent Opus agent, two passes (diff, tests, live-state copy).
- Found (first pass): with an empty stack every path is numerically identical (verified: recal byte-identical). IMPORTANT: (1) stack shrank the raw odds toward 0 -> echo family could 'add' value; (2) trade-count rule counted rows on the cautious bar, could show the wrong sign; (3) t counted 6 h buckets per side (overstated; defidaily t 3.01 -> 1.56 by day), no embargo; (4) unlayer Decline did nothing, decline lost on verdict flicker; (5) door errors swallowed silently; (6) layer approvals never expired, approvals blocked by failing checks, sticky path stacked before recal refit.
- Changed the change: yes, all fixed (raw column unpenalised, in-fold isotonic both arms, calls the Arbiter would take, per-day t over 30+ days with 48 h embargo, declines stored per key, 14-day expiry, approvals first, sticky path only redirects, door errors to health). Second pass: ship. 314 tests. Nothing stacked: live odds unchanged until the owner approves a layer card.

## 2026-12-13 (Nairobi): Phase E(c) per-state family weights + family x state grid (rm/layers.py)
- Option 'state-weights' (up/down x calm/wild, over stacked families and the brain's nine families, shrunk to overall: trust = days/(days+20)) races like a family; on only by the owner's Approve (layer:state-weights). Grid shown in the Testing tab.
- Reviewer: independent Opus agent, two passes. Found: empty/unapproved = identical live paths (verified); IMPORTANT: the test mixed "re-weight the brain's families" with "per state" (passed t 6.1 on a ledger with no state effect) -> control arm added (same families without states) AND must also beat the current whole. Minor fixed: card shows before/after vs the current Arbiter; blocked option leaves after 90 days; panel wording. Accepted: small-state fits shrink toward 0 before blending.
- Changed the change: yes. Second pass: ship. 316 tests.

## 2026-12-13 (Nairobi): Phase E(d) orb / donchian / plumbing signals as data families (rm/signals.py)
- Door = sigmoid(logit(raw) + side x s); contestants sig-orb / sig-donchian / sig-plumbing (odds kind: no accounts, never promoted outside the layer path); one-time back-fill of their odds for scored ledger rows (archive 'ledger_sig', merged in integrity._scored, recorded opinions never overwritten).
- Reviewer: independent Opus agent. Found: no look-ahead (bars closed before the decision hour; mirrored down-breaks correct), no live effect today. IMPORTANT: door failures looked like "no signal" -> now reported (DOOR_ERRORS -> health), back-fill skips rows without data. Minor fixed: plumbing renamed a 3-of-7 proxy (honest description), damaged side file cannot stop recal, cache keyed on path. Also found and fixed by tests: integrity.py lacked `import os`; test_promotion leaked a replaced IG._scored into later tests.
- Changed the change: yes. 322 tests.

## 2026-12-13 (Nairobi): Phase E(e) the one gatekeeper (rm/gatekeeper.py) - catalogued + recorded, decisions not moved
- GATES registry (judgement gates: unfamiliar, ladder = the bar, sideSwitch, squeeze, flowConfirm; trade rule onePerCoin; safety brakes: staleData, liquidity, paperKill, realGuards), one decision record per call from the deciding arrays (referee._cands 'gates', written in shorts._stream), weekly conflict check (calls the bar passed but a gate stopped; per-gate results of calls only it stopped, one per coin/side/6 h), board on the Now tab.
- Reviewer: independent Opus agent, two passes. First pass CRITICAL: the gate arrays were not what decides (agreement/bar differed from the S/A/B ladder: ~11,500 graded calls recorded as stopped) and the consistency test saw 0 graded calls -> gates now ARE the deciding arrays; test runs 30 seeds with >100 graded calls. IMPORTANT fixed: bar vs break-even, 6x double counting, first-gate-only blame, biased log cut, real guards wrong both ways, overclaiming text. Second pass: ship (0 mismatches on 300 seeds). Behaviour unchanged.
- Found (pre-existing, for the owner): in v2 the B grade can come from the ordinary ladder at break-even + half the margin with up to 2 families against, below the "raised" relaxed bar (shorts adj +0.042): V2_NOTE's "the B bar rises too" does not hold. Not changed (it changes real-money entries; owner decision).

## 2026-12-13 (Nairobi): Phase E(f) weekly timed releases + trade-count rule (rm/releases.py)
- Approved Arbiter changes (layer:, unlayer:, contestant promotions) wait for ONE batch a week: first hourly run at/after Monday 06:00 UTC (a missed Monday catches up). Before/after record per batch (Arbiter's Grade-A calls a day by side, Arbiter record and Blitz trades a day and result a trade, hit vs predicted as recorded); trade-count rule re-checked on the AFTER record (calls and trades may not fall unless the result a day rose) -> Needs-you notice. Dashboard: Arbiter tab "Weekly releases".
- Reviewer: independent Opus agent, three passes. CRITICAL fixed: counted the brain's raw grade (stacking/promotions could not move it) -> the Arbiter's recorded grade. IMPORTANT fixed: window could stay open after a failed run (finish now always runs; tick closes stale windows; step now receives `problems`, so inner errors are no longer dropped); missed Monday; approvals expiring while queued; queue never cleaned; evidence not re-checked at release; window lost when a run crosses an hour. Not batched (told to the owner): reviewed code changes, hourly automatic learning, OWNER_UNDO. One promotion per run (a second waits a week; it stays queued).
- Changed the change: yes. 331 tests.

## 2026-12-13 (Nairobi): FINAL CHECK-UP of e4fceb5..HEAD (independent Opus audit) + fixes
- Verdict: OK to leave running; nothing CRITICAL; nothing changes real money without the owner's Approve; no new crash path in the hourly run or the fast lane; all new stores capped.
- Fixed from the audit: exit-arm cards now also need at least control's result per DAY over the same stretch (trade-count rule for exits); Arbiter-lane accounts (climate-side, flow-confirm) trade the record's flat size, their grade-sized history parked once and restarted; the record's flat flag never leaks into the Arbiter's settings on a promotion; V2 text no longer claims the B bar always rises; a family that passes but fails the count rule leaves after 90 days; a stacked family's shut door is reported; first weekly release = next Monday; R['parked'] capped at 60 (oldest to archive). Left open (minor): release counts use the champion grade (not v2); one failed hour empties the queue display.
- Second check of the fixes: two more fixed (control/arm compared over the same stretch; climate-side restart). 332 tests.

## 2026-12-13 (Nairobi): The voters board on the Arbiter tab (owner's request 07:30) - display only
- rm/voters.py (R['voters'], built hourly): the brain's nine evidence groups with members, combiner weights per side, real influence (mean push on recent trades), weight history per retrain, 'without it' check, per-call pushes (incl. drift damping) for Blitz's open trade and the newest calls, strongest push per closed trade (Blitz + the Arbiter record only, de-duplicated), EXAMINE flag (z <= -1.96 vs trades other groups led, n >= 15), outside families racing in.
- Reviewer: independent Opus agent. Found: EXAMINE compared against an average the dominant group makes up; noisy threshold; 'spec None' mixed in contestants and duplicates; damping missing; 'share of listening' overclaimed. All fixed. Cannot break the hourly step (own try).

## Dec 13 (owner's call): every family races at once; full-data stops racing
- layers.MAX_RACING 4 -> 24; FAMILY_NAMES emptied (full-data is a plain shadow reference, no door; its slot is freed); un-parked witness-sectors/onchain/global/mood/cvd/xoi/shock and the three evolved-voter witnesses (whales and cftc stay parked: absurd odds).
- Shadow tests only: nothing stacked, nothing live changes (stacking still needs the owner's Approve and Monday's release). Live-state timing: 23 families tested in 5 s. 334 tests pass.
- Open: climate, events and shock voices feed only full-data today; give them their own family doors before full-data is deleted (islands rule). Independent Opus review to be done together with the smarter-strictness build next session (a race of 23 at once raises the false-pass risk until the day-aware bar + Holm correction is in; nothing can pass before 30 judged days anyway).

## Dec 13 (owner's top worry): decision watchdog, rm/decisions.py (observer only)
- Audit result: contestant and layer:/unlayer: decisions had receipts; lab:, arbiter:, aftershock: and real:resume had readers but NO receipt, and a lab/arbiter/aftershock Approve was silently ignored when its card was not open at that moment; Declines never got a receipt; a failed or never-run 'owner decision' workflow left nothing visible.
- New: every hourly run (after the referee step) writes R['decisions'] with a plain state per decision (applied / queued / waiting / withdrawn / expired / declined / not picked up / old); an Approve with no receipt and no reader marker 2 h later, an ignored reader card, a resume older than the pause, an approve/decline issue still open after 30 min, or a failed 'owner decision' run that recorded nothing = problem -> red health check 'your decisions reach the code' (not critical, no email) + Needs-you line (key decision:<name>|<at>, also in truth.expected) + 'Your decisions' table now shows every decision with its state.
- Does not read or change any approval itself, nothing trades differently. research.yml job env gets GH_TOKEN (the job's own token, read calls only). 341 tests pass. Independent Opus review (2 passes) done Dec 13: 4 HIGH + 4 MEDIUM + several LOW found and fixed: only the newest press per name is judged (a second press no longer leaves health red); an old Resume of an earlier pause is fine; open lab/arbiter/aftershock cards wait for their reader; a closed-as-Recorded issue missing from the decision file is flagged (and the workflow now fails loudly and comments if its push fails, 5 tries); a failed re-press is judged against the press time; a recorded issue left open is not flagged; rotated-out receipts ('approvalsUsed') are fine; watchdog runs after all readers, just before health; stale watchdog or unchecked GitHub = WARN. Token: the run step already had GH_TOKEN (no job-wide token added). 347 tests pass. Verified live: the only past decision (events-aware, issue 29) has its receipt.

## Dec 13 (owner: "a smarter way to manage strictness"): day-aware bar, block bootstrap, folds, Holm (rm/layers.py)
- verdict(): pass from EARLY_DAYS=10 judged days if t >= 2*sqrt(30/days) (3.46 at 10 days, 2.0 from 30 days), gain > 0, positive in >= 3 of 4 time folds, block-bootstrap p <= 0.025 (blocks of 3 days; fixes alike neighbouring days), trade-count rule; then HOLM step-down over every family racing at once (alpha .025) demotes lucky passes ('looked good but not after correcting for N families').
- Would have blocked the earlier false pass (t 3.01 on 5 days). Shadow tests only: a pass still needs the owner's Approve and Monday's release; nothing live changes. 351 tests pass; live-state race of 23 families takes 6 s.
- Still to do: the back-fill of witness history (A) and the independent Opus review of this together with it.

## Dec 13 afternoon: witness strictness part A + voters board in detail (one independent Opus review, tier-3 substitute)
- Task: (1) whales / CFTC witnesses fixed at the root and un-parked (rm/livew.py: whale features without the raw head-count and with a trailing-7-day market lean; weekly tables as change + own-history z, never levels; column audit: < 8 distinct values or weekly with < 26 readings dropped; strict delta fit; MAX_SHIFT cap on every path incl. witnesses.prob_rows); Tron 429 handling (rm/stables.py: paced, resumes from the saved cursor, optional TRONGRID_KEY header, never logged); the day-aware bar + Holm (built earlier today) confirmed as the ONLY pass route for data families (challengers.promote / sticky approvals skip families unconditionally). (2) voters board: sub-voters with plain names, permutation importance at the weekly retrain (referee._sub_importance, diagnostic only), live values + history, invented formulas in plain English with voter:rehome/remove Needs-you cards (Approve only RECORDS, applied at a Monday release after its own review), witness layers by theme, leader / against per trade, dissent record (>= 30 cases, flag only).
- Why tier 3: touches rm/referee.py (train) and the route by which data reaches the Arbiter's odds. Built by Sonnet subagents; reviewer (Opus) got only the diff, tests and the requirements.
- Found: no CRITICAL; nothing changes live trading today (champion odds = recal, stack empty; caps never bind on current witnesses). IMPORTANT: (a) the fixed whales/CFTC would be judged on their OLD absurd recorded odds (no start filter in layers.update); (b) a Decline after a used Approve did not withdraw a voter change; stale-card approvals recorded; no expiry; (c) _sub_importance run time unmeasured, also runs inside study scripts' train(). MINOR: OWNER_PROMOTIONS loop lacked an is-family guard; two tests passed for the wrong reason; Tron 429 detection by substring; requests timeouts not caught; misleading stop text; long card keys silently dropped.
- Changed the change: all IMPORTANT and the listed MINOR fixed by a Sonnet subagent (LAYER_RESET for whales/CFTC from Dec 13 12:00 UTC; voter decisions withdraw on Decline, only open cards, 14-day life, newest wins, hashed short keys; importance opt-in for the live weekly retrain only, sampled, 90 s cap; family guard; real tests). CFTC cannot pass yet (5 weekly readings, needs 26) and re-tries itself; whales: short side passes its own exam, long side stays out.

## Dec 13 evening: B-bar fix 'bbar:raise' LIVE from the owner's Approve (rm/referee.py _cands via _b_bar_add; rm/bbar.py)
- Task: on a side where the live adjustment adj > mg/2 (shorts today), grade B needs be + adj instead of be + mg/2 (the relaxed bar already was be + adj, the lower of the two used to win). Gate: R['bbarChange'] state 'live since ...' set hourly by bbar.go_live from the owner's recorded Approve (issue 31, Dec 13 12:27 UTC); Decline withdraws; anything odd = OFF. Owner said Dec 13 15:33: "implemented and to be used from now onwards" (no Monday wait; his decision).
- Why tier 3: changes which calls Blitz and the real-money copy can open. Built by a Sonnet subagent, reviewed by Opus (got only the diff, tests and questions).
- Found: SAFE TO PUSH. OFF path bit-identical; ON only raises B on a problem side; S/A, longs, sizing, non-v2 champion untouched; ledger rows, shadow tests and history studies unaffected; Decline turns it off next run; no numpy in saved JSON. 398 tests. MINOR: stale wording in a few comments/log line, receipt not updated after a Decline, shape 'vol'/statebar branches would not get the fix if ever used, a test that skips without /tmp/mem.json. None changed the change.
- Measured effect (9.2 days): shorts 352 clear B, 9 dropped (win 55.6%, -0.92% avg), 343 kept (win 70.8%, +0.12%); about 0.14 fewer Blitz trades a day.

## Dec 14 morning: B-bar approval made STANDING (rm/bbar.py; flag read only in referee._b_bar_add)
- Task: the owner's Approve of 'bbar:raise' (Dec 13 12:27) had been consumed while no side had the problem, so the fix never went live. Now an Approve that is not withdrawn goes live (no expiry, approvalsUsed ignored) even with no problem side (then it changes nothing); Decline = off. Built by Sonnet subagents.
- Why tier 3: switches a live-trading flag (Blitz + real copy entries). Reviewer: Opus (tier-3 substitute; owner asked for Opus), got only the diff, tests and questions.
- Found: no CRITICAL, OK to push; flag can never lower a bar, any error = OFF; real saved state goes live and stays idempotent. IMPORTANT: (I1) a Decline took effect one run late (trading runs before bbar.update); (I2) no Decline button while live; (I3) an older 'applied' receipt could survive a re-approve + Decline. MINOR: receipt written after the state switch; redundant watchdog line.
- Changed the change: yes, all three IMPORTANT + M1/M3 fixed (raise_on also checks the newest Decline in approvals.json and the recorded one, cached by file mtime; Decline-only "B-bar fix is ON" card + truth check agree; earlier receipts retired; receipt before state). Also fixed a clock-dependent test (test_releases). 414 tests pass.

## Dec 14 afternoon: trading pass first + early start (:03 via the fast lane) + mirrored paper fees (rm/run.py, rm/referee.py after_entries hook, rm/realcopy.py, rm/config.py, workflows)
- Task (owner: "if paper and real aren't one to one what's the point"; entries ~30 min after the hour closed): referee.step + realcopy right after the full data step (research after); fast lane dispatches the hourly run at minute 2-14; research.yml skips a duplicate run in the same hour; Blitz paper trades that mirror a real trade pay Binance commissions (taker 0.05% in, maker 0.02% / taker 0.05% out) instead of 0.25%. Built by Sonnet subagents.
- Why tier 3: changes when real orders go out and the real-copy call path. Reviewer: Opus, two passes, diff + tests + questions only.
- Pass 1 found CRITICAL: building the panel before the data step left mood/spot/HL inputs missing on fresh runners (would change calls); IMPORTANT: Python-skipped runs could block an hour, fast lane could run realcopy beside a queued research run. All fixed (full original data step first, guard counts only dispatch runs whose 'research day' succeeded, busy counts queued runs, rm.fast skipped after a dispatch, dead fee refund removed).
- Pass 2: OK to push. Accepted trade-off: in a weekly retrain hour Blitz uses last week's brain for one more hour (retrains after trading). Minor fixed in the main session: fast-lane early start counts only dispatch runs; the 70-min watchdog dispatch also skips rm.fast. 449 tests.

## Dec 14 evening: Blitz skips BTC while the real account is too small for a BTC order (rm/shorts.py _blitz/_real_block, rm/realcopy.py real_check/min_wallet/cache_sym, rm/report.py line)
- Owner approved in chat (Dec 14 17:14 Nairobi, "yes do it ..make no mistakes"). Only BTC, only Blitz (kind 'blitz'); next qualifying call taken as if BTC were not a candidate; BTC returns by itself when the wallet passes the need. Ledger/grading unchanged; blitzStream filtered so the Blitz Lab follows Blitz.
- Opus review: OK to push; IMPORTANT I1 (rule vs real order could disagree near the threshold: signal-hour price, stale wallet) -> fixed with headroom (price x1.03, wallet x0.75, need ~ $32 at BTC $47k); MINOR fixed: failed symbol fetch remembered 1 h, wallet status older than 2 h -> skip, hourly status line, two-sided skip log. 465 tests.

## Dec 19 evening: deposits/withdrawals tracked + kill floor = half of the money put in (rm/realcopy.py track_transfers/money_in/kill_floor, rm/report.py real_floor + card, rm/board.py)
- Task (owner approved Dec 16 20:35): Binance TRANSFER income (USDT only; funding/commission/PnL and every other income type excluded) since the start, paginated, idempotent by tranId, re-reads the last day for late records, archived beyond 300 (archived = counted, never re-read). Profit = wallet - start - netDeposits; card "started / added / withdrawn / trading result". Floor = max($1.50, (start + net)/2); after a Resume max($1.50, half the wallet then + half of later net). Runs after exits/protection, in its own try/except. size(), orders, leverage, margin, Resume flow unchanged (test compares size() source with HEAD).
- Tiers: Sonnet built (subagent); main session (Opus 5.5) planned and fixed review findings. Reviewer: Fable refused (needs usage credits) -> Opus, one pass, diff + tests + questions only.
- Found CRITICAL: the pause test `wallet + withdrawn/2 < floor` gave a withdrawal a permanent double credit (start $20, withdraw $6: floor $7 but trips only below $4). FIXED: trigger is the plain floor. IMPORTANT: shown floor != trigger (fixed with the same change); a failed deposit check could start a sticky pause on a deposit/withdrawal it has not seen -> a new pause waits at most 2 runs while the check fails, and NO entry is taken in those runs (safe side); a withdrawal that drops the wallet below $1.50, or below half of what is left after an earlier real loss, still pauses (by the owner's own formula: that account has lost more than half of the money still in it). MINOR fixed: late records (1-day re-read), archived ids could double count on re-read (archive time mark), % on a zero/negative base hidden. Accepted: +1 income call per run (after exits); live resumedAt has minute resolution (+60 s).
- Changed the change: yes. 21 transfer tests + 104 existing real/board tests pass; the 40 failing/8 erroring tests in the full suite fail identically on HEAD (pyarrow missing in this sandbox).

## Dec 20 2026: witness history back-fill (rm/witback.py) - independent Opus review (read-only, diff only)
Not live trading (no odds/bar/size/order/recal change: IG._scored untouched, back-fill read only by the family add-on tests in layers.update). CRITICAL C1 found and fixed before push: layers._scored merged the back-fill into the live stack fit / without-X / grid (would have shifted live odds at the first stacked family) -> now merged only in the add-on branch (layers._with_back_fill). IMPORTANT fixed: I1 ledger rows scored only from the brain's holdout start; I3 whales/CFTC pre-reset old live opinions void, walk-forward fills (merge_cp + _walk_live); I4 per-witness cursors for the historic rows; I5 hist rows deduplicated; I6 hist rows used only once completely built, and back-filled history never evicts a family (only live days evict); I7 hist rows limited to the liquid coins, carry fams, and only rows with every stacked family's opinion; I8 each part has its own guard, a failing chunk is skipped after 3 tries, failed live witnesses retried (5 tries). NOT fixed / accepted: I2 selection caveat (witnesses and evolved voters were admitted on holdout/ledger exams, so back-filled opinions are tilted in their favour; a pass still needs day-aware bar + Holm + Approve + Monday release; the evo voters are the weakest evidence); minor: memory of ledger_wit (compact form later), model-version mix. Tests: 7 new, full suite same 41 env failures as before (pyarrow/network), 474 pass.

## Dec 21 2026: JOB 4 owner decisions (approvals at the next hourly run, Decline reverses, Needs-you count, decisions in force) - Sonnet build, independent Opus review x2 (diff only)
Touches how the owner's Approve/Decline reach live settings (rm/releases.py, challengers.py, layers.py, report.py, truth.py, decisions.py, voters.py). Fable not tried (owner: Opus reviews). Pass 1: no CRITICAL; IMPORTANT (1) a Reverse could be silently ignored once the 'applied' receipt fell out of the last-40 receipt log -> reversal now decided from champ history (approvedAt), once-only via 'undone'; (2) a refused reversal (later promotion on top) showed 'withdrawn' -> now 'not reversed' + Needs-you notice 'noreverse:'. MINOR fixed: layer Decline timing condition; count-rule notice wording. MINOR left (PLANNED_BUILDS): truth.unreversed notice never clears by itself; A-B-C chained changes judged pairwise; approved_waiting ignores 14-day expiry for one run; first truth check after deploy may show red once (old dashboard has no inForce/queued claims). Pass 2 on the fix commit d4f7283: OK to merge. 526 tests pass (pyarrow installed; the 40 'failures' seen earlier were only the missing pyarrow).

## Dec 21 2026 (owner: "build the test for rules 232 and 439"): research champion rules as data families sig-rule232 / sig-rule439 (rm/signals.py) - independent Opus review (diff only)
Shadow families only: no live odds/grade/Blitz/real change before a layer Approve (sig-* = layers.FAMILY_PREFIX; promote/sticky approvals redirect to the layer card). Look-ahead OK (p_* ranks after shift(1); stab7 lagged a day). IMPORTANT fixed before push: (1) a NaN in one row (young coin, OI gap) would have put a 'door shut' line into health every hour -> a missing value is 'no vote' (0), only an absent column is reported; (2) the invented block u_crowd_vs_smart_div_f3f0 that #232 reads could be retired by rm/run.py -> pinned (signals.PINNED_BLOCKS). MINOR fixed: back-fill not marked done when columns are absent. Also fixed a pre-existing slip: signals.backfill checked 'sig-<n>' but stored '<n>', so it re-ran every hour (harmless, wasted). MINOR left: if the rules witness and a stacked sig-rule232 are both on, the same rule counts twice (say so on the layer card); two more families make Holm slightly stricter for the others. 528 tests pass.

## Dec 22 2026: long-edge tournament (archive study, no live code) - independent Opus review of the script (read-only)
Not live trading: nothing was built (no winner). Opus checked look-ahead, exit simulation (pure-Python reference, 0 mismatches in 3,000 trades), funding sign, time grid, NaN handling, Holm/bootstrap: verdict "no winner" stands; squeeze is a Holm near-miss (raw p 0.013). Minor: ~95 zero open-interest hours (neutral), overlapping blocks slightly favour passing, docstring wording (fixed). One data bug (spot timestamps in microseconds from 2025) was found by me after run 1 and fixed before the final run.

## Dec 21 2026 (owner: "trigger the weekly retrain now, just for this week"): RETRAIN_BEFORE moved + kill-switch window after a retrain - independent Opus review x2 (diff only)
Touches the live brain's schedule and the paper kill switch (rm/referee.py). Pass 1 found: (HIGH) the retrain would clear the pause but the same 20 old trades would re-pause the new brain at once -> FIXED: after a retrain clears a pause (A['killFrom']), only trades entered since then count; (MEDIUM) RETRAIN_BEFORE must be a time already passed (a stamp before it would retrain twice) -> set to 2026-12-21 12:00. Pass 2: no blocking issue; trades entered in the first run or two after the clear may be left out of the test (delays the check by a few trades; accepted). Known, not in this diff: the human reset in integrity.py:184 does not set killFrom. Effect: the next hourly run retrains once; the weekly slot moves to ~Dec 28. 528 tests pass.

## Dec 21 2026 (owner: "there should only be one kill switch ... the Needs-you buttons must work"): rm/killswitch.py - ONE kill switch, one card, one Resume - independent Opus review
Before: three stops (Arbiter paper hit-rate pause: no card, cleared only by a retrain; paper hard kill: only by editing KILL_RESET in code; real-account floor: card 'real:resume'). Now one card 'kill:resume' lists every stop; one Resume press lifts all (real copy within 5 min, paper record at the next hourly run); 'real:resume' still counts. Review: real side and workflow regex correct; HIGH found and fixed: a Resume after a hard kill would re-trip at once (peak taken from the old curve, drift from old calls) -> peakResetT set on resume and the drift test counts only calls since killFrom; the card now says 'RESUME PRESSED ... restarts at the next hourly run'. Known: KILL_RESET (config) has the same old-peak flaw (not used now that the button works). 529 tests pass.
Dec 21 follow-up (owner's screenshot): his Dec 18 'real:resume' press (made for the REAL account, before the paper pause had any card) lifted the paper pause retroactively at 13:57 (receipt 'kill:resume ... paper record restarted'), a minute before the retrain at 13:58 would have done it anyway. Fixed: the paper record now honours only the new 'kill:resume' button; the real copy still honours both. Tightening only (fewer ways to lift a stop); test added.

## Dec 22 2026 (owner: "17 things need me ... what's all this": 11 Approve presses never recorded): owner_decision workflow sweep - independent Opus review x2 (Fable 5.2 refused: needs usage credits)
Cause: GitHub keeps ONE waiting run per concurrency group and cancels older waiting runs; queued runs also pushed from a stale checkout. 11 voter approvals (#43-46, 48, 49, 52-56) stayed open. Fix: every run starts from the newest main, sweeps ALL open owner-created decision issues (press time kept as 'at'), retries from a fresh reset on a failed push, closes what it recorded; half-hourly schedule + manual start as a safety net; concurrency at job level. Review 1: BLOCKER stale checkout (fixed), false alarms for failed scheduled runs (fixed), strangers in the queue (fixed), pagination (fixed), _owner_decisions newest-wins (fixed). Review 2: BLOCKER a failed fetch after a failed push could close an issue as Recorded with nothing on main (fixed: fetch/reset failure retries), stranger issues no longer alarm (OWNER filter), pipefail added. Authorisation unchanged (owner login + OWNER association, re-checked in the script). 530 tests pass.

## Dec 22 2026 (owner: creative long edge, sharper shorts): rm/calmtrend.py, rm/votermap.py, recorder `next` column, Arbiter tab - independent Opus review x2
Paper only: both reviews found no path to Blitz, demo or real trades and no look-ahead; 493 of 503 study trades reproduced by the live code. Review 1 (HIGH, fixed): 4-hour funding coins; long evidence overstated (July 2020, oil contracts, overlapping dates) -> restated on the page. MEDIUM (fixed): Approve after Decline, hourly peeking of the exam (14% false passes -> 5%), stale card, map wording. Review 2: safe to push; its 4 follow-ups fixed too. 540 tests pass.

## Dec 22 2026 (owner: fluid edge for all markets): rm/fluid.py + page - independent Opus review with its own reimplementation
Paper only; writes only R['fluid'], R['fluidPending']. The long edge SURVIVED (same Sharpe from independent code, 0 of 300 time-shifted signals matched, no look-ahead). Must-fix found and fixed: compounding when a run failed half way, a wrong 2017-20 row on the page, an empty account passing the day-30 look; also missing prices selling a holding, wording ("unseen", "every market"). 546 tests pass. One review pass; fixes verified by new tests, not re-reviewed.

## Dec 22 2026 (owner: review every tab, Needs you must work, more trades with an edge): rm/approved.py, rm/hygiene.py, the Arbiter's book v3, payoff shape live, formula trial - independent Opus review x2
Review 1 said NOT safe: HIGH the approved payoff shape would have tripped the paper kill switch even when every trade won (now judged on "+2% before the stop"); HIGH the formula trial compared only the odds although fewer groups changes WHICH calls are graded (now also: no side switches, calls 0.9-1.3x in total and 0.8-1.5x per side, a call earns no less). MEDIUM, all fixed: Decline of a live formula did nothing, a shape card could stick or never be asked again (each shape has its own card name now; the test compares with the live shape), the shape leaked into the wider-universe paper account (now by account identity), wording of the old exits, page too kind about the book. Review 2: SAFE TO PUSH; its 6 smaller follow-ups fixed too (declined card leaves at once, unsaved brain puts approvals back to waiting, per-side counts, exact target, old card name, button names). Blitz and the real account: entries, exits and size unchanged. The first change that can reach them is the Dec 28 retrain, on the owner's 16 recorded Approves. Not testable here: a retrain on the full real data (time and memory).

## Dec 23 2026 (Opus 5.6 independent review, diff only): four accuracy witnesses (cmkt, volx, recent, horizons)
No critical. Fixed before push: fear-gauge input was always empty (dvol not in panel when features built: now passed in), 'recent' kept only midnight rows (now staggered hours), beta/vol distorted after trading halts (paired mask, zero-range bars ignored), training-recipe change did not trigger refit (recipe stored), new family could be judged on half-built history (witback re-opens 'done'), test gap. Noted: 'recent' trains up to a year before today like every witness, so 'recent months' means the newer part of its training years; more families raise the Holm bar for all. Not run on live data (no panel in the sandbox): first real fits happen in the hourly runs.

## Dec 23 2026 (owner: "is this real?" about "shorts off: won 85% vs 70%"): side switch window, rm/referee.py + rm/report.py - independent Opus 5.6 review x2
LIVE TRADING (decides whether Blitz and the real copy may open a side). Review 1 said NOT safe: HIGH old wins could switch losing shorts ON once the 4000-row ledger aged out (HEAD had it too) -> scored calls now kept in R['sideCalls']; HIGH a side that turned bad stayed ON about 5 days -> brake: the last 10 moves alone can switch a side OFF, never on (36-42 h); MEDIUM page wording. Review 2: SAFE. Left as is (LOW): some on/off changes near break-even; a market-state ON (today: shorts in a falling and calm market) still outranks the overall record and the brake. 687 tests pass.

## 2026-12-23 (night) Layers learn first; bar tracker on 30 market moves (live odds and bar)
- Files: rm/layers.py, rm/integrity.py (signal back-fill marked), rm/referee.py (adapt2). Owner: approved in chat after the audit; he reversed the weather layer himself at 16:09 UTC.
- Reviewer: independent Opus 5.6 agent, two rounds, real state plus synthetic families. Round 1: safe today, but one latent HIGH (a family without skill could earn weight up to 1.0 from WHEN it had data, because a missing opinion was coded 0 but applied minus the average), MEDIUM: first run after deploy mixes raw odds with a recal fitted on the old stack; per-state weights learned from back-filled rows; negative weights could move a whole side. All fixed or avoided (centred before the fit, one _clean rule for ledger and live, weights 0..1, live-only rows for the per-state path, gate per side; pushed only after the old code had applied the Decline). Round 2: SAFE, no HIGH or MEDIUM left; useless families now get 0 to 0.12.
- adapt2, 28-day replay (112 steps), shorts: the old window had fewer than 10 moves in 44 steps. Calls only the new window takes: 203, 75% hit, +0.47% each; only the old one: 201, 66%, -0.19%. It reacts slower. It cannot take the bar below break-even.
- Blitz size untouched (30% at 20x).

## 2026-12-24 · The inventions: five own ideas on paper (rm/inventions.py, new job in fast.yml, card, health check)
Why reviewed: the job sits in the workflow that also runs the real copy. Independent Opus 5.6, code + study. Verdict SAFE TO PUSH; nothing reaches real money or the hourly run (no secrets, own branch, contained errors). Seven points, all fixed before the first paper trade: stale fill price after a slow measurement, coin floor too high for Toll Tide, Fire Sale minimum 50 instead of 20 coins, a page label, one t-value, uncounted misses, a silent data gap. Known remainder: the job shares the `fast` concurrency group, so a hang (4-minute cap) can delay the next 5-minute run once.

## Dec 24 2026: catch-up minor fixes (rm/truth.py unreversed / approved_waiting, rm/releases.py chain grouping) - independent Opus review (diff only)
Verdict SAFE. Nothing that trades or applies an approval calls these functions (only truth.expected and report needs/queued; finish() only
fills after / countRule / judgedWith). The 14-day rule matches the appliers (same parse, >14 vs <=14, was_queued keys). Applied: a test that
the page's Needs-you list and the truth check agree for an expired approval. Left as is (noted): the age uses the clock, not check()'s `now`
(a one-time red truth check is possible if an approval crosses 14 days between page build and check); a chain of changes landing under 7 days
apart keeps waiting, as the rule says ('7 days after the LAST').

## 2026-12-25: paper exit `two48` in the Blitz Lab, and a fair race card
- Task: owner's yes (Dec 24, chat) to race a +2% target / 48 h exit on paper. Files: rm/blitz.py (one arm), rm/risklab.py (graduation: % on the margin per day instead of dollars, falls over the same stretch), rm/test_blitz_two48.py.
- Independent Opus 5.6 review, two passes: SAFE TO PUSH. Paper only: the real copy and Blitz never read these arms; a win only shows an Approve / Decline card. Fixed from the review: the dollar comparison that favoured late starters, the lifetime-fall comparison, one test that passed on the old code. Known and old: after an outage longer than 72 h lost bars could hide a stop or target; an arm that loses less than the control can still raise a card.

## 2026-12-25: "Seoul Opens the Door", paper only (rm/seoul.py inside the inventions' 5-minute lane)
- Independent Opus 5.6 review, two passes. Finding: REAL, fair expectation +0.7 to +0.9% a trade. Code, first pass NOT SAFE (HIGH: no time limit, late fills from before the decision; MEDIUM: a share or another coin with the same ticker, the decision's moment; LOW: spread, health noise): all six fixed with tests. Second pass SAFE TO PUSH; its two remaining MEDIUM points (an unanswered Bitcoin price dropped an opening, the silence counter) fixed afterwards with a test, not re-reviewed. Known: volume and spread are read minutes after the fill price.
- Touches no key, no real account, no Blitz, no Arbiter. A fault in it leaves the other ideas' record alone (tested).

## 2027-01-01 · Joining price of the two paper 5x pots (rm/fivex.py, rm/fivexl.py)
- Why: changes how a paper trade is booked.
- Reviewer: independent Opus 5.6, read-only. Arithmetic right, no strategy rule changed. Found two: a trade whose stop was hit before the pot joined got the minutes after it as a gift; a lane that skips a run would show its 0 as a number.
- Changed the change: yes, both fixed as proposed, each with a test (the fixes were not reviewed a second time). 990 tests green.
