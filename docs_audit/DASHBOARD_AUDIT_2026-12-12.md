# Dashboard audit, Dec 12 2026 (read-only, Sonnet; line numbers = rm/report.py at e4fceb5)

## Root causes
1. The page describes TWO Arbiters: D.referee.acct (one-a-day "cautious", being removed) vs the Active record (chal.active.acct). After the
   one-a-day account is archived, report.py falls back to the Active record, so every "cautious / one trade a day / Paper account" label lies.
2. The bar and odds shown are not what the Active Arbiter trades on: `look` rows use raw odds + adapt margin (referee.py ~296-306);
   the Active trades recal odds + adapt2 (+half margin when proven, relaxed B). Three trackers shown unlabelled: shadowStats (stale
   raw-odds scorecard), adapt (sizing riskMult + cautious bar), adapt2 (Active bar). Live they disagree (75% vs 71% relaxed; 67% vs 75% +7.9).
3. Only `side_live` switches a side (regimeOverride[state] > override > exam). Shown 4 ways (lines 368, 395/399, 561/562, 410-419).
4. fast.py wrote the page without `_tokens` -> raw ⟦TARGET⟧ (FIXED Dec 12).
5. Retired contestants counted as racing (536, 570, 931, 940, 211, board._racing / _ideas) -> filter by lanes.lane_of.

## Per tab (verdicts)
- Overview: delete sphere/"growing" (918-975) -> "What decides right now" chain. Goal "edge on longs: 3 ideas" (940) -> "Longs OFF: record 48% vs 61%".
  goals.json:33 "Ready for real money ... demo" -> real account is live; pass rules for adding money not set. Climate goal (941): learning only.
  Shorts goal (939) reads override.short (absent) -> use regimeOverride.short[now]. Glance tiles 559/560/567-568: replace the account tiles with
  Blitz paper + Real Binance; "Right now" = what Blitz / Binance hold. "Needs you: Nothing" (562-564): include approval receipts.
  "Live calls (shorts) 65% vs 76% · 251 calls" (569): 60-call window vs total; stale scorecard -> replace with ledger/recal or label.
  "17 upgrades competing" (570, 536): count Arbiter-lane only. Risk card (363) and "Results that cannot be misread" (371): cautious/best-rule ->
  Blitz paper + Real (+ kill floor). Demo card (359-361) remove. KPIs 209/210/211/213 and minis 230: Blitz paper + Real only.
- Regime & Blitz: climate panel "feeds the Arbiter once it beats them" (99) -> tag learning-only; delete "Climate-side contestant today" line (785);
  old regime composite (105, 836-870) remove; event weights text (193) "size events-aware" -> informational/inputs; Blitz Lab text (108) ->
  "Blitz exit tests (fixed 30%/20x)"; Kelly mention (905) delete; Blitz table -> Testing.
- Accounts: rewrite intro (127-128); delete cautious KPIs (394-404); exam card "watching only" (395, 399) -> 3 lines: exam / live record in this
  state / verdict; trust weights (406) show the side that trades; "What it sees right now" (408) -> Active recal odds + real bar or label raw;
  "needs 25 calls" (378, 380) -> "needs 10 separate market moves (have N)"; adaptation box (410-419) -> one tracker (adapt2), fix "20% margin" text;
  "Which account is what" (592-598) -> 2 accounts + Arbiter scorecard + 2 lanes; money contestants (614-628) and their open positions (609) remove;
  monthly report (638) -> Blitz + Real; demo section (138-139, 442-446) remove; REAL section: add paper-vs-real same trades and the ~18% vs 22.5% gap;
  flag Blitz rows "restored" from Binance (601).
- Rules: "Signals now ... best-rule account trades" (146, 232) -> informational; "Only champions nudge the Arbiter" (711) -> via 'invented' family.
- How it thinks: one-trade-a-day + Grade B after 18:00 text (651, 655) -> Active/Blitz; margins (647) -> live bar; leverage text (657-660) by
  account; kill switch text (667) -> real account floor; research cards -> Testing.
- Trades & data: research trades -> Testing; runs/families -> Health.
- Build board (board.py): _live -> Real + Blitz only; _racing / ideas filtered by lane; one source for "Waiting for you".
- Help: "paper money (never real money)" (180) -> research paper-only, Blitz paper, Real copies Blitz.

## Cross-tab contradictions
Three "Arbiter" account numbers ($588 cautious / $505 Active / demo $584); open positions (1 vs 5); short side status (watching only / ON /
needs 25 calls / On); three short hit-rate trackers; "needs X%" bar vs the traded bar; four different contestant counts; climate "feeds" vs not;
demo as the real-money gate; Blitz target +22.5% vs real ~18% unexplained; two kill switches, only the paper one shown.

## Target structure
1. Now: Needs you (+receipts) -> market state -> side switch (one side_live sentence, 3 labelled lines) -> the bar (adapt2) -> latest call (recal
   odds vs need, grade) -> what Blitz did -> what Binance holds (+kill floor). Context (does not trade) below.
2. Accounts: Blitz paper + Real Binance only, same trades side by side, paper vs real result, the ~18% explanation.
3. Arbiter: scorecard (calls, hit vs predicted by side, one tracker), honest odds, judge seal, v2 gates (squeeze, Fed, weekly tests), promotion
   history + receipts.
4. Testing: lane A (odds/evidence contestants, witnesses, full-data, online-fast, climate-side, flow-confirm, held promotions), lane B (Blitz exit
   arms vs blitz_control), research rules, climate/shocks/after-shock/flow lab/idea board marked learning-only.
5. Needs you (also mirrored on Now). 6. Health (status, self-check, overseer, runs, regrade, freshness, build checks). 7. Help.
