# A_ui: Dashboard / UI audit (read-only), 2026-12-08

## Scope covered / not covered
Covered: all 8 tabs of the live page, confirmed from `<nav id=tabs>` at `rm/report.py:~96`: Overview(home), Regime & Blitz, Accounts, Rules, How it thinks(research), Trades & data(data), Build board(roadmap), Help. Generator `rm/report.py` (994 lines; the whole page is one `PAGE` string at line 22, JS lines ~177-817, `write()` at 899). `_summary()` and `_trades()`/`_signals()` also read. Reconciled `docs/summary.json` against `memory.json`. Rendered the live `docs/index.html` in headless Chromium (Binance fetches blocked) and read each tab's text.
Method checks (all VERIFIED):
- Live Pages (`https://dukaelementsdotcom.github.io/autopilot/`, HTTP 200) is byte-identical to state-branch `docs/index.html` and `docs/summary.json` (cmp = same, built 2026-12-08 11:35 UTC). `gh api .../pages` is blocked by the proxy (403), so the URL was inferred and fetched with curl.
- Page template in the state branch equals the code template at HEAD 87d15a1 apart from the `⟦…⟧` token substitution (diff = 40 lines, all token values). All 5 tokens were replaced (0 `⟦` leaks in the page or any tab); the values come from `referee.py`/`config.py` constants (TARGET 2%, HOLDM 4, TOPN 40, RISKA 4, NFAM 9).
- `node --check` on the extracted script: syntax OK. Runtime: 0 `pageerror`, no JS exceptions on any tab; `console.log` handlers did not fire. Rendered text: 0 "NaN", 0 "[object", 1 "undefined" (finding H2).
Not covered: browser-side live-price logic against real Binance (blocked); light/dark CSS; mobile layout; `health.json` content beyond what the page shows; trading logic behind the numbers (other agents).
Prior-audit items re-checked: "Blitz tile shows 15 closed trades vs 37 raw" is FIXED (tile now uses `focus.blitz.nClosed`, shows 56 = raw 56). "Active Arbiter renders as undefined" is NOT fixed but moved: it is now the Blitz smart exits header (H2).

## Inventory by tab
Verdict legend: ok / stale / wrong / hardcoded / dead. "Fresh?" = is data age shown on the element.

### Page chrome (all tabs)
| element | shows | source | fresh? | fixed text? | verdict |
|---|---|---|---|---|---|
| sub line | born date, newest complete hour, build time | `D.born`, `runs[0].dataEnd`, `D.built` (report.py:180) | yes | partly | ok |
| status pill "Healthy · last run N min ago" + countdown | only age of `D.built`; next run assumed at :17 | `builtMs`, report.py:~221-225 | yes | cron :17 hardcoded (matches research.yml) | ok, but see M1 (says Healthy while self-check = FAIL) |
| #health banner | red if no run >4h, amber if data >72h old, run problems | `D.runs[0].problems` | yes | text | ok (does not use `healthSummary`) |
| auto-refresh | polls `summary.json` every 5 min, reloads if `built` changed | line ~526 | n/a | | ok (fetches a 927 KB file every 5 min per open tab, LOW) |

### 1 Overview (data-tab="home")
| element | shows | source | fresh? | fixed? | verdict |
|---|---|---|---|---|---|
| Volvox is growing: cells sphere, mood, goal ladder, curves, wishlist, weekly plan | 98 cells, "Riding SHORT XRP", 5 goals, 18-day curves | `overseer.promises`, `chalScores`, `readerContest`, `goals.json`, `growth`, `data_wishlist.json`, `plans/plan.json` (report.py:752-811) | plan dated "6 Dec 05:27"; curves by day | goal wording and wishlist statuses are static JSON | partly stale (M3, M4) |
| Goal "Ready for real money" | "Graduation Nov 29-30 and the December exam... owner to set before Dec 1" | `rm/goals.json:33` (`manual`) | no | hardcoded | stale (today Dec 8) |
| Glance tiles (Paper account / Right now / Market and sides / Needs you) | $606.64, +21.3% since 2026-11-07, 17 closed (raw 17, equity 606.64 match); SHORT XRP -$6.24; down-wild, shorts ON longs OFF | `referee.acct`, `look`, `obs.regime` (report.py:~506) | no age shown | | numbers ok; "Needs you: Nothing" wrong (M1) |
| Arbiter card | equity, "Live calls (shorts) 83%... 124 calls scored", version in charge, "Market brief" with age | `referee.shadow.short`, `journal`, `champ.history`, `brief` | brief age shown (stale flag at 8h) | | hit rate is over the last 60 calls but label says 124 (M2) |
| KPI tiles | Arbiter $606.64 17 closed; Blitz v2 $2,387.51 56 closed 75% won; 27 champion rules, 1,410,308 ideas, 68 contestants; "Data freshness 2 h"; open positions 1 Arbiter · 1 Blitz · 1 demo | `referee.acct`, `focus.blitz`, `champions`, `total`, `chal`, `demoAcct` (report.py:186-192) | freshness tile yes | | numbers ok vs memory.json (blitz 56/42 won, equity 2387.51). Blitz is a no-cap-sizing account, no caveat shown (M5). "68 contestants" counts witnesses/accounts, not 68 competing upgrades |
| Paper accounts minis | Arbiter curve and Binance demo ($598.60, 12 closed) | `acct`, `demoAcct` | no | title "10x" hardcoded | ok |
| Self-check (#hcheck) | "Self-check: FAIL, 34/37 OK" and the 3 non-OK checks | `healthSummary` | yes (at) | | ok, correct |
| Overseer (#oversee) | 26 data promises, 7 parts | `overseer` | yes | text "Telegram / GitHub issue" matches overseer.py:248-259 | ok |
| #obs cards (risk, regime, demo, proof detail) | open risk 2.02%, kill switch armed, trips at $438 | `referee.obs` | no | "no path in the code can exceed 8%" | misleading (M6) |
| What happened recently | last 12 promotions (all rule promotions #554-#556...) | `events` | no dates shown | | ok |
| dead `void \`...\`` story block | never rendered (report.py:197-201) | | | | dead (L1) |

### 2 Regime & Blitz
| element | shows | source | fresh? | fixed? | verdict |
|---|---|---|---|---|---|
| Regime head card | "Unvalidated... not used to size or gate trades", backtest 2020-11-20..2026-11-25, corr -0.0174 +/-0.042 | `regimeBacktest` (rm/studies/regime_backtest.json, static file) | backtest end date shown | | ok, honest |
| 3 tiles | composite 58.3 / macro 44.6 / micro 67.7 | `regimeVotes` (11:34) | `at` not shown | "macro 45% + micro 55%" hardcoded | ok |
| factor table | 18 weighted factors, 39 under 0.1% | `regimeVotes.factors` | no | | ok. NB header says "scored in real time" while some factors (ETF flows, aggflow) are known-stopped feeds (see M4) |
| Blitz Lab (11 arms) | equity, return, closed, win, DD per arm | `mem["blitz"]["arms"]` | `updatedAt` not shown | "Eleven" hardcoded; arms count = 11 now | ok; arms are a separate experiment from the "Blitz v2" account on Overview (two things both called Blitz, M5) |
| Blitz Lab text "same entries (the active Arbiter's graded calls)" | | | | | SUSPECTED unverifiable here (stream n=5) |

### 3 Accounts
| element | shows | source | fresh? | fixed? | verdict |
|---|---|---|---|---|---|
| Arbiter help paragraph | ~40 coins, +2%, 9 families, "cautious... one trade a day" | tokens from `referee.py:19-20` | no | | ok (matches code) |
| "Every open trade, by account" + "New accounts (started Nov 25, paper only)" | Active/Blitz/Blitz-smart equity and trades | `referee.focus` (report.py:531-536) | no | "started Nov 25" hardcoded: real births are 22 Nov (blitz), 24 Nov (active), 2 Dec (blitz-smart) | wrong (H2/L2) |
| Blitz smart exits header | prints "undefined · equity $1030.37 (+106.07%)..." | `nm` map at line 531 has no `blitz-smart` key | | | wrong (H2) |
| "Blitz v2 + rotation: not running yet" | | `focus["blitz-rotate"]` absent (account removed from `focus` list in `_summary`? key still in the filter at report.py:~938, state has none) | | | dead row (L1) |
| Rbox: KPIs, exam, "What it sees right now" (40 scanned, age in min), live scorecard, adapting | | `referee.*` | yes (look.t age) | numbers in prose (0.5x-1.25x, 15/30 moves, 20 calls, 20%->10% margin) hardcoded | claims match referee.py (lines 138, 348, 560, 676) = ok |
| Upgrades under test | 68 rows (policy and odds contestants and witnesses) | `chal`, `chalScores` | days-old shown | "lower odds error is better" header applies to policy rows too | ok / LOW |
| Honest odds table | bands | `calibration` | no | | ok |
| Monthly report | | `acct`, `demoAcct` closed lists | | | ok |
| Binance demo box | in sync XRP SHORT; real vs paper on 10 of 12 | `demoAcct`,`demoSync` | sync time shown | "next 5-minute check" matches fast.yml `*/5` | ok. Health shows demo WARN (HTTP 400 algoOrder -2021) which this box does not surface |
| Liq price | `avg*(1-sd*(1/L-0.005))` | JS | | 0.5% maintenance and 0.1% fee (`pnlOf`, line 261) hardcoded | approximation, LOW |

### 4 Rules
| element | shows | source | verdict |
|---|---|---|---|
| Signals now | "No signals in the last 3 hours." always | `_signals()` (report.py:839) reads `mem["account"].leader` and `mem["team"].team`; neither key exists in memory.json | dead feature (H3) |
| Champions (27), Validated (40 shown of 280), Near (40), Twins (40), Dropped | rule cards with t, trades, evidence | `_summary` slim() | ok. Help text "free place among the 30 champions" (line 645) is stale: run.py:167 says weakest is now replaced |
| "best-rule account" | text in Signals / obs ("Best-rule account" card renders nothing: `obs.bestRule` = None) | | dead (L1) |

### 5 How it thinks
| element | shows | verdict |
|---|---|---|
| How the referee decides (steps, grades, exits) | prose | claims checked: stop 1.25x between 1.5-4% (referee.py:19), Grade B only after 18:00 UTC (referee.py:473), add-on at +1% with cont>=0.6 (referee.py:802), for/against +-3 pts (189), kill after 20 trades (348), 15/30 moves: all match. "at most one trade a day" = Cautious only (OK, stated) |
| Analyst | written 2026-12-08 10:25 by gpt-oss-120b | ok, dated |
| Invented blocks, Lessons (8) | | ok |

### 6 Trades & data
| element | shows | source | verdict |
|---|---|---|---|
| "Research trades (every champion rule...)" tiles | Live 235 won 192, +$2,515.93; Exam 221 48% won -$887.25; Open 44 | `_trades()` (report.py:818-837): `trade_log(limit=80)` per champion, then newest 500 | WRONG, undercount (H1) |
| Acct note | "Prices come from Binance's public archive, about 1 day behind" | fixed text (line 241) | stale (M3): newest champion trade is 09:00 on 8 Dec, `live.coins=73` via relay |
| What the closed trades show | "No trade has closed with the new record yet" | JS reads `D.tradePatterns`; data is at `D.referee.tradePatterns` (n=236, 11 dimensions) | wrong, dead panel (H1b = H4) |
| Trade table | max 200 rows from the 500-row list | | ok but partial |
| Runs table (30) | tested always 1500 | `runs` | ok |
| Idea families | `families` top 80 of 324,911 | ok. `D.nfam`, `D.status` (91,500) are in summary.json but never read: dead |

### 7 Build board
| element | source | verdict |
|---|---|---|
| Roadmap (206 lines, 97 done) | `ROADMAP.md` read from the cwd (report.py:864); last git change Dec 6 | stale items: "(WAITING FOR DATA) Recorder witness... early December", whale witness, liquidation fades, while `witness-recorder`, `witness-whales`, `witness-liq` exist in `chal` (checked) (M4) |
| Idea board | `rm/idea_board.json`, 12 of 13 "to test" (Nov 28) | stale: contestants `pairs`, `squeeze`, `range`, `flushlong`, `sniper`, `steps` exist in state with equities (M4, SUSPECTED mapping) |

### 8 Help
Static (report.py:163-175). Claims: "6 years hourly ~50 coins" (COINS=54, START 2020-09-01: ok); "newest 4 months" (HOLDOUT_DAYS=120: ok); "Why trades appear a day late... free archive once a day" stale (M3); "status turns red if no run for more than 4 hours" ok (matches #health h>4, but the pill turns amber at 70 min, red at 240 min).

## Findings

### HIGH
H1 (VERIFIED) "Research trades" headline numbers undercount. `_trades()` calls `J.trade_log(..., limit=80)` per champion (report.py:824) then keeps 500 rows (837), but the tiles are titled "every champion rule". Rule #534 has `live.n=220` in memory.json and 69 listed live rows; #556 has `live.n=34` but 8 rows listed; sum of champion `live.n` = 430 vs tile "Live trades 235". "Live result +$2515.93" and "Exam result -$887.25" are therefore partial sums of an arbitrary truncation. Merging near-copies (`no` = "546,548") also makes per-rule counts ambiguous (#546 listed 10 vs `live.n` 4).
H2 (VERIFIED) "undefined" rendered on Accounts: `nm` at report.py:531 lacks `blitz-smart`, so the header reads "undefined · equity $1030.37 (+106.07%) · 1 open · margin in use $305.83 · 15 closed". Also "15 closed" there is `a.closed.length` of the summary's trimmed list (`focus.closed[-15:]`, report.py ~938), while raw is 29 (`nClosed`). So the earlier "15 vs 37" bug survives on this header (and for blitz: raw 56 vs 15 shown in that line). The header "(started Nov 25)" is wrong for all three (Nov 22, Nov 24, Dec 2).
H3 (VERIFIED) "Signals now" is permanently empty. `_signals()` builds its rule keys from `mem["account"]["leader"]` and `mem["team"]["team"]`; memory.json has no `account` or `team` key (keys list: version, born, tests, ... blitz). `summary.signals = []` with 27 champions. The tab text says "Entries fired by the champion rules" and the Signals paragraph claims "the best-rule account trades" them. The best-rule account no longer exists. Either rewire to champions or remove the section.
H4 (VERIFIED) "What the closed trades show" is dead. `$("patterns")` uses `D.tradePatterns` (report.py:244) but `write()` stores it as `d["referee"]["tradePatterns"]` (report.py:943). The page therefore always says "No trade has closed with the new record yet" although `tradePatterns.n = 236`. The "By rule" table is also empty (`rules` = {}).

### MEDIUM
M1 (VERIFIED) Reassurance contradicts self-check. Overview "Needs you: Nothing / all parts running, no decision waiting" (report.py:512) and the top pill "Healthy" ignore `healthSummary`, while the same page shows "Self-check: FAIL" (data promises FAIL: aggflow stopped 12.6 h, etf_flows 7.5 days), the "Running unattended: a health check needs attention" ladder rung, and `daily.md` "NEEDS YOU: Health is red". Glance `needs` list only checks the kill switch, demo sync and run problems. The demo WARN (HTTP 400 `algoOrder` -2021, "demo vs paper -1.31%") is not shown in the demo box.
M2 (VERIFIED) Short-call record mixes windows. `referee.py:992` computes hit/pred over `last` (recentN = 60) but reports `n = 124`; Overview shows "83% ... vs 70% predicted · 124 calls scored" and the scorecard table has "calls scored 124" next to hit%. Label should say "last 60".
M3 (VERIFIED) Stale "a day behind" claims. Acct note (report.py:241) and Help (line 170) say data comes from the Binance daily archive and lags about a day; page elsewhere says live relay data (`live.coins=73`, `runs[0].dataEnd` 10:00 at 11:35 build, newest trade 09:00). Text is out of date and contradicts the Signals paragraph.
M4 (VERIFIED/SUSPECTED) Static content presented as live status: `data_wishlist.json` lists ETF flows "collecting", while health says `etf_flows.parquet` recording stopped 7.5 days ago and `aggflow` 12.6 h; `goals.json:33` "Graduation Nov 29-30... before Dec 1" is past; `ROADMAP.md` still lists Recorder/Whale/Liquidation witnesses as "WAITING FOR DATA" though they exist as contestants; `idea_board.json` shows ideas "to test" that look implemented (names `pairs`, `squeeze`, `range`, `flushlong` in `chal`; SUSPECTED that these are the same ideas). None carries an "as of" date.
M5 (VERIFIED) Blitz presentation. Overview tile "Blitz v2 (graded, one at a time) $2,387.51 +377%" is the `focus.blitz` account, which per `referee.py:~604-611` is the owner-ordered no-cap contestant (`_nocap`); audit log shows `risk_pct 24.0` on a negative-edge LTC SHORT. No caveat on the tile, and a different "Blitz Lab" (11 arms from `mem["blitz"]`, best m90_wide $1,183) sits on another tab under the same name.
M6 (VERIFIED) Risk card overclaims: "no path in the code can exceed 8% on one trade" (report.py:340, `perTradeMaxPct=8`). `referee.py:605` states Blitz (`_nocap`) is exempt and the audit log shows 24% risk. Text should say "for the Arbiter".
M7 (VERIFIED) No data-age on most Accounts/Regime cards (regimeVotes `at`, Blitz Lab `updatedAt`, obs, scorecard); only run-level `built` is shown.

### LOW
L1 dead code / data (VERIFIED): `void` story template (report.py:197-201: `lead`, `o1`, `w1`, `RG_`, `lastRun` unused); `renderAcct` (390) never called (including hardcoded "5% of account, max 6 trades"/"10%, max 3 trades" prose); `SS`,`CR` consts (184); `D.nfam`/`D.status` unused in JS; `d["account"]` loop in `write()` (mem has no `account`) and `account.py`-era strings ("best-rule account", "team"); `blitz-rotate` row; Overview note "The Drosophila research engine ... summarised below" (line 525) refers to the dead story block.
L2 Hardcoded constants in JS instead of tokens: `0.02` target in live-check logic and `lv` strings (`best>=0.02`, "2% move"), "Wider universe... its own $500", "10x" in titles, `0.001` fee and `0.005` maintenance in `pnlOf`/liq, "40/15/30/20" thresholds in prose. All currently equal to the code; they will drift if `referee.py` constants change.
L3 `chalbox` header says "lower odds error is better" for every row, but policy rows are scored by account return.
L4 Self-reference: Help says "Only champions nudge the Arbiter" and "30 champions"; run.py:167 replaced the cap rule on Nov 30.
L5 `summary.json` (927 KB) is polled every 5 min per open page; also includes ~100 KB of unused keys (`status`, `families` 80 rows, wishlist) - minor.
L6 Browser-side Binance fetches (5 s price ticks, 1m klines) have no backoff; on failure the page silently falls back to hourly values (note text does say so).

## Owner questions
1. Should "Signals now" show champion-rule entries (restore with a champion-based key list), or be removed since the best-rule account is gone?
2. Is the "Research trades" panel meant to be all-time? If yes, raise/remove the `limit=80`/500 caps or relabel as "newest 500".
3. Should the glance "Needs you" tile and the status pill include the self-check result and demo WARN?
4. Which Blitz is the headline account: `focus.blitz` (no-cap, +377%) or the Blitz Lab arms? Add a "no risk cap" caveat?
5. Should `goals.json`, `data_wishlist.json`, `idea_board.json` and `ROADMAP.md` carry an "as of" date and be refreshed (Graduation/December exam wording)?
6. Remove the dead blocks (`renderAcct`, story `void`, account/team code paths) to cut the 142 KB template?
