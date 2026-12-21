"""CHALLENGERS: every new ability is a clone of the referee that differs by exactly ONE thing.
It is scored on the same live cases as the referee and takes over only when it is proven better; the old champion stays
as a challenger, so a promotion that turns out worse is reversed by the same rule.

Two kinds:
  odds challengers    a different way of turning the evidence into odds (online learning, a witness removed, a new witness).
                      Scored on EVERY calibration-ledger candidate (hundreds a day): honest odds (log-loss), calibration,
                      how many Grade A it finds, and what its picks earned.
  policy challengers  same odds, a different way of trading them (trade shape, pace, risk guard, sizing, shock exits).
                      Each runs its own $500 shadow paper account on the same live hours; the trade shape is also scored on the ledger.

Promotion (all must hold, over at least MIN_BETS independent bets): more accurate (lower log-loss), at least as many Grade A,
calibration not worse, profit not worse. Calls made in the same market move count as one bet (effective number of bets)."""
import os, time, json, math, numpy as np
from . import config as C

H = 3600
MIN_BETS = 40
HEADS_PATH = lambda: f"{C.DATA_DIR}/models/heads.joblib"

CHAMP = {"shape": "fixed", "pace": "daily1", "risk": "plain", "size": "fixed", "odds": "weekly", "shock": False, "doubt": False, "cointrust": False, "rules": False, "alloc": False, "lowbar": False, "lock": False, "curious": False, "curiousSide": False, "spec": None, "trend": "v1", "statebar": False, "gate": False, "bestofday": False, "timestop": False, "weekpace": False, "gate2": None, "tide": False, "noregime": False, "onlySide": None, "active": False, "climate": False, "events": False, "flat": False}

def registry(B=None):
    """name -> (the one change, plain-English description, kind)"""
    reg = {
        "shape":       ({"shape": "vol"}, "Trade shape adapts to volatility: the target grows with the stop (max(+2%, k x stop), k learned), so a wild market no longer forces an 80% bar", "policy"),
        "pace":        ({"pace": "fluid"}, "Fluid pace: several trades a day when the evidence is there (learned from its own opportunity rate), Grade S always allowed", "policy"),
        "guard":       ({"risk": "guard"}, "Risk guard: no second bet on the same move (correlation), total open risk capped by tail loss, daily and weekly brakes", "policy"),
        "kelly":       ({"size": "kelly"}, "Edge-proportional sizing: fractional Kelly from the calibrated odds (bigger only when the edge is proven)", "policy"),
        "online-fast": ({"odds": "online:0.97"}, "Learns which evidence is right from every scored candidate, forgets old evidence fast (Kalman-style online learning)", "odds"),
        "online-slow": ({"odds": "online:0.995"}, "Same online learning, forgets slowly (more stable)", "odds"),
    }
    reg["recal"] = ({"odds": "recal"}, "Recalibrated odds: the raw odds are corrected by what really happened to past candidates at each odds level (learned from the live ledger; no correction until 20 separate market moves are scored)", "odds")
    reg["tiers"] = ({"size": "tiers"}, "Conviction tiers: a small probe (0.5% risk) when the edge is thin, standard (1-2%) with 3+ points of edge and 2 witnesses, high conviction (3-4%) with 8+ points, 3 witnesses and the market state on its side", "policy")
    reg["bold"] = ({"size": "bold"}, "Bold: the same trades as the Arbiter at double the risk (8% of the account at the stop for Grade A, 4% for Grade B)", "policy")
    reg["statebar"] = ({"statebar": True}, "A bar per trend state: asks for less evidence in the market states where the Arbiter proved accurate, more elsewhere, and trades longs only in the states where they worked (learned on one year, examined on the newest months)", "policy")
    reg["bestofday"] = ({"bestofday": True}, "Best case of the day: the bar eases gradually through the day (to half its safety margin by the last hour) when nothing better has appeared", "policy")
    reg["timestop"] = ({"timestop": True}, "Time stop: a trade that has made no progress (under +0.5%) after 24 hours is closed instead of waiting for its stop", "policy")
    reg["weekpace"] = ({"weekpace": True}, "Weekly pace with carry-over: a quiet day's unused trade can be used later in the same week (up to 3 in one day)", "policy")
    reg["bocpd-gate"] = ({"gate2": "bocpd"}, "Changepoint fast-track: Bayesian online changepoint detection on Bitcoin's return and market breadth; when a change is detected and the long side's graded calls since then beat their break-even over 15+ calls, longs unlock at once instead of waiting for the slow exam window", "policy")
    from . import longs as LG
    for k_ in LG.KINDS:                                            # the long contestants (owner, Nov 17): see rm/longs.py for each rule
        reg[k_] = ({"spec": k_}, {"confluence-long": "Owner's pre-trade checklist (long): daily uptrend, at support or a reclaimed sweep, stop under it with at least 2:1 reward, plus 3 of 4: long flush, OI/funding, buying flip, volume pick-up",
                                "plumbing-long": "Owner's 'plumbing' checklist (long, BTC/ETH): net liquidity, supply leaving exchanges, dealer gamma, skew, vol premium, support map, buying trigger; size grows with the green lights",
                                "pullback": "Long pullback: an uptrend coin dips 3%+ back to its 20-day average and turns up",
                                "leader": "Long leader: in a market not falling, the coin making a new 20-day high that is strongest against Bitcoin",
                                "squeeze": "Long squeeze: shorts crowded and paying (negative funding) while open interest rises and the price holds up",
                                "spotled": "Long breakout bought with real money: new 20-day high with spot buying leading futures",
                                "orb-long": "Opening-range breakout long (owner, Dec 10): the first hourly close above a session's first-hour range (Asia, London, New York), only with the coin and Bitcoin trending up; stop under the range, target 2x the risk, 12 h max",
                                "donchian-long": "20-hour breakout long (owner, Dec 10): the first hourly close above the 20-hour high, only with the coin and Bitcoin trending up; stop under the 10-hour low, target 2x the risk, 48 h max"}[k_], "policy")
    reg["tide"] = ({"tide": True}, "Market-type reader 'tide': shorts only while the market is falling and longs only while it is rising, read from a weekly view (Bitcoin's averages, breadth, stocks, the dollar) AND a daily view (Bitcoin today, how many coins are up, buying vs selling, the Coinbase premium) that must agree for 12 hours; otherwise it stands aside", "policy")
    reg["tide-mix"] = ({"tide": "mix"}, "Market-type mix (past-years test Nov 17, 7 periods): shorts whenever the weekly view is not rising (+3.4%/month, 6 of 7 periods positive) and longs only when the weekly AND daily views both say rising (+1.0%/month, 5 of 7 positive: the first long rule positive in most periods)", "policy")
    reg["flow-confirm"] = ({"flowconfirm": True}, "Flow confirmation (flow lab, owner Dec 10): the Arbiter's own calls, minus those the short-term flow points clearly against (the reading and its threshold come from the lab's exam on the Arbiter's past calls; every coin the Arbiter scans that has a Binance spot market)", "policy")
    reg["gate"] = ({"gate": True}, "Trend gate: no shorts while the Compass trend reader says the market is rising. Over 7 past periods: +3.4% a month on average vs +2.0% without it, and the worst period improved from -11.9% to -2.0% a month", "policy")
    reg["trend2"] = ({"trend": "v2"}, "Compass trend reader: market direction from many views that must agree (Bitcoin's 20/50/200-day trends, breadth across coins, stocks, the dollar), five states incl. sideways, smoothed so noise cannot flip it", "policy")
    reg["pairs"] = ({"spec": "pairs"}, "Pair trades: long the coin it likes most, short the one it dislikes most, among coins that move together (the market's swings cancel; tight stop even in wild markets)", "policy")
    reg["runner"] = ({"spec": "runner"}, "Runner: on long signals, a small first risk, then one more unit at every further +2% with the stop one step behind, held up to 14 days (rare, very large winners; most attempts lose the first risk)", "policy")
    reg["news"] = ({"spec": "news"}, "News drift: after a sudden market-wide shock, ride the move in its direction on the coin whose evidence agrees most (24h limit)", "policy")
    reg["flushlong"] = ({"spec": "flushlong"}, "Flush-absorb long, bull-score gated: while the bull score is on (BTC above its 50/200-day averages, 30-day trend up, spot CVD positive, options fear calm), buy the coin whose longs were just flushed while spot buyers absorb it; full exit at +2% (lab test Nov 15: unseen 2023-26 +2.2%/month)", "policy")
    reg["range"] = ({"spec": "range"}, "Range trades: in wild but sideways markets, short near the top of a coin's 3-day range and buy near the bottom (+1% target, stop just outside)", "policy")
    reg["steps"] = ({"steps": True}, "Three-step exit (owner's design, lab test Nov 16): 50% at +2% then stop to break-even; 25% at +3% then stop to +1%; the last 25% at +4.5% (unseen windows: +1.06%/month vs +0.19% and +13.1% vs +8.7%, drawdown 27% vs 37% and 21% vs 21%)", "policy")
    reg["steps-coin"] = ({"steps": True, "stepsK": [0.5, 1.0], "sl3": 0.02}, "Three-step exit scaled to each coin (lab test 3, Nov 16): 50% at +2% then SL2 break-even; 25% at TP2 = +2% + half the coin's typical move (~+2.9%) then SL3 = TP1; the rest at TP3 = +2% + one typical move (~+3.8%). The most consistent exit tested: still profitable without its 3 best trades in both unseen windows, lowest drawdown", "policy")
    reg["lock"] = ({"lock": True}, "Profit lock: once a trade is well on its way the stop goes to break-even, and after the first target it always keeps at least half of the best open profit", "policy")
    reg["curious"] = ({"curious": True}, "Curious: unfamiliar situations are grouped by kind; a kind with a proven live record becomes tradable (its own witness)", "policy")
    reg["curious-side"] = ({"curiousSide": True}, "Curious, coarse: unfamiliar calls grouped only by side and market state; a group becomes tradable once it is right well above break-even over 20+ separate 6-hour market moves (live Nov 16: unfamiliar shorts 82/89 right, but only 15 moves in one falling week)", "policy")
    reg["events-aware"] = ({"active": True, "events": True}, "Events-aware Active Arbiter (owner, Dec 9): the Active Arbiter, but every trade near a scheduled market mover (Fed decision, CPI, jobs report, big-tech earnings ...) is sized to that event's LEARNED extra volatility (size x 1/sqrt(multiplier)), so the expected dollar swing stays the same. It keeps trading through events, sized for them, instead of avoiding them or being surprised", "policy")
    reg["vol-target"] = ({"volTarget": 1.0}, "Volatility-sized target (owner, Dec 10; idea 4 study): the Arbiter's exact entries, stop and exits, but its target is one normal daily move of that coin (clipped 0.4%-8%) instead of a fixed +2%. On Nov 9 - Dec 10 short calls it earned +2.5% a traded call vs +1.4% at +2% (docs_audit/studies/arbiter_studies_2026-12-10.md), but that was a falling month: bigger targets pay in trends and cost in chop, so it must prove itself live", "policy")
    reg["climate-side"] = ({"climate": True}, "Climate side switch (owner, Dec 9): the Arbiter unchanged, except the market climate model decides which side may trade (longs when the 3-day forecast leans up by 5+ points, shorts when it leans down) instead of the slow live-record side gate. Until the 3-day forecast is proven on unseen days it trades exactly like the Arbiter", "policy")
    reg["alloc"] = ({"alloc": True}, "Daily-goal allocator: one budget per opportunity (up to 30% margin, 6% risk), all-in on one strong setup or split across 2-4 coins that are NOT the same bet; judged on account growth", "policy")
    reg["noregime"] = ({"noregime": True}, "Trades through every market state: ignores the per-state on/off switch (e.g. shorts off in falling-and-wild) and uses only the side's exams and overall live record; tests whether that switch is too strict (live Nov 20: shorts off in falling-and-wild on 10 calls, 63% vs 68% needed; no trades for 5 days)", "policy")
    reg["active"] = ({"active": True}, "The active Arbiter (owner, Nov 25): the same brain and exits, but no one-trade-a-day cap: total margin in use stays within 30% of the account, split over trades of up to 10% each; trades both sides in every market state (the state is recorded on each trade); grade B allowed all day. Judged on live results by market state; the cautious Arbiter keeps running as the reference", "policy")
    reg["shorts-active"] = ({"onlySide": "short", "active": True}, "Forward test control (owner, Nov 30): shorts only, at the active pace (no one-trade-a-day cap, 30% margin budget), no duration cap. Same entries as Shorts 12h", "policy")
    reg["shorts-12h"] = ({"onlySide": "short", "active": True, "cap12": True}, "Forward test (owner, Nov 30): shorts only, at the active pace, every trade closed by 12 hours at the latest (the cap the exit study supported). Paired against Shorts active on identical entries; frozen rules in docs_audit/FORWARD_TEST.md", "policy")
    reg["shorts-only"] = ({"onlySide": "short"}, "Shorts only (owner, Nov 22): the Arbiter's own decisions but it never takes a long; tests whether specialising on shorts beats trading both sides, through a market turn", "policy")
    from . import shorts as SH
    for k_ in SH.KINDS:
        reg[k_] = ({"spec": k_}, {"exhaust-short": "Buyer-exhaustion short (owner's checklist, Nov 22): a normal coin up 3-20% in 24h; 3 of 4 green: spot/aggressive buyers not following the high, ultra volume with a long upper wick or narrow body, extreme positive funding, open interest falling while price rises. Full exit at +2%, 48h",
                                  "exhaust-short-wide": "Buyer-exhaustion short aiming for the bigger 2-10% moves: the same checklist, target +5%, stop 2.5-4%, 48h",
                                  "blitz": "Blitz (owner's hardcoded design, Nov 22): v2 (Nov 25, restarted clean; the loose-entry v1 record is parked): ONE trade at a time with 30% of the account as margin at 20x, the Arbiter's stop distance, FULL exit at +22.5% on the margin (+1.125% price), no trailing, no add-on; the moment it closes it looks for the next one, all day. Entry = the ACTIVE Arbiter's best GRADED call (A/B/S, highest expected value), both sides, every market state. Hold limit tied to the sessions: until the next session change (Asia 00, London 07, New York 13, late 21 UTC), 4-12h. Lifts the 8% per-trade risk ceiling for this paper shadow account only (a stop costs ~9-24% of the account at 20x with 30% margin)",
                                  "blitz-smart": "Blitz with smart exits (owner, Dec 2): same entries, sizing and hold cap as blitz v2, but the exit is decided by the trade: (1) at +15% on margin or more, bank it if another graded trade has at least a 55% chance and beats staying by 3 points; (2) with no better trade, exit when the bigger trend (2-day EMA) turns against it, or the lower trend (6h vs 24h EMA) turns against it at +8% or more; (3) at +15% or more, exit if it gives back half its peak; (4) at +15% or more, exit if it makes no new high for 3 hours. Full +22.5% target still applies.",
                                  "blitz-rotate": "Blitz that rotates (owner's idea, Nov 23): exactly like blitz, but each hour, once the open trade shows at least +5% on margin, it compares the expected value of staying for the rest of the +22.5% with banking the profit now and taking the best trade the Arbiter offers (a swap must win by 3 points of margin; no candidate means it stays). Tests whether rotating beats waiting",
                                  "sniper": "Sniper entries: the Arbiter's own best call (a side it trusts now) entered with a limit order resting at the nearest key level (swing high for shorts, swing low for longs, 0.3-2% away), valid 6h, fills only if price touches it; tests entries and slippage (fill modelled at the level)"}[k_], "policy")
    reg["lowbar"] = ({"lowbar": True}, "Less cautious: half the safety margin above break-even (catches over-caution live)", "policy")
    reg["cointrust"] = ({"cointrust": True}, "Coin trust: demands more evidence on groups of coins where its own live odds proved too optimistic", "policy")
    reg["rules"] = ({"rules": True}, "Research rules as fair witnesses: a rule counts only by its LIVE record in the current market state (trusted: odds up; keeps failing: a warning sign, odds down)", "policy")
    reg["doubt"] = ({"doubt": True}, "Split jury: when the witnesses disagree with each other, the bar rises by how much they disagree", "policy")
    reg["shock"] = ({"shock": True}, "Shock exits: the own server watches every minute and exits a trade when a sudden move hits it (threshold learned from past shocks)", "policy")
    if B is not None:
        for f in B["sides"][next(iter(B["sides"]))]["order"]:
            reg[f"without-{f}"] = ({"odds": f"without:{f}"}, f"Subtraction test: the referee without the '{f}' witness (if it is no worse, '{f}' is noise and goes)", "odds")
    if B is not None:
        from . import witnesses
        for w in witnesses.ready(B):
            reg[f"witness-{w}"] = ({"odds": f"witness:{w}"}, witnesses.WITNESSES[w]["what"], "odds")
    if B is not None:                                              # owner, Dec 8: ONE contestant that sees every collected source (rm/fulldata.py); odds only, never changes the champion
        from . import fulldata
        if fulldata.ready(B): reg[fulldata.NAME] = ({"odds": "fulldata"}, fulldata.WHAT, "odds")
    from . import signals                                         # phase E d: the retired strategies' signals as data families (odds kind)
    for k_, w_ in signals.WHAT.items(): reg[f"sig-{k_}"] = ({"odds": f"sig:{k_}"}, w_, "odds")
    for n_ in PARKED: reg.pop(n_, None)
    from . import lanes as LN                                      # owner, Dec 12: only the two lanes race (rm/lanes.py); strategies and sizing rules are retired
    for n_ in [n_ for n_, v in reg.items() if LN.lane_of(n_, {"kind": v[2]}) == "retired" and n_ not in LN.GRANDFATHERED]: reg.pop(n_)
    return reg

WITNESSES = {}          # filled by witnesses.py (new evidence trained as an extra family)

FILTERS = ("flow-confirm",)           # contestants that only REMOVE the main Arbiter's calls (review, Dec 10): judged on profit per day, not on trades per day
UPGRADES = {"relaxedBar": True}     # owner, Nov 30: the cautious Arbiter upgraded to the relaxed grade bar (prob above break-even, 2+ families for, at most 1 against; graded B). Champion only.
PARKED = {"blitz-decay": "removed Dec 2 (owner): its time-decay exit was not what the owner asked for; the record is kept",
          "curious": "same trades as the champion family (identical account, equity 514.73)",
          "gate": "same trades as the champion family (identical account, equity 514.73)",
          "curious-side": "same trades as the champion family (identical account, equity 514.73)",
          "rules": "same trades as the champion family (identical account, equity 514.73)",
          "steps-coin": "same trades as steps (identical account, equity 514.73)",
          "pace": "same trades as lock (identical account, equity 523.66)",
          "cointrust": "same trades as shorts-only (identical account, equity 511.45)",
          "blitz-rotate": "identical to blitz (rotation never swapped the two; same 11 trades)"}
# owner, Dec 8: contestant review (docs_audit/CONTESTANTS_2026-12-08.md) -- retire clear losers and twins, merge what the full-data
# Arbiter answers better, park long-only ideas until the market climate turns. Every account record is kept in R["parked"].
_REV = "owner's contestant review, Dec 8"
RETIRED_DEC12 = {   # owner's plan (Dec 11, built Dec 12): two lanes; records kept in R['parked']
    "plumbing-long": "lanes (owner, Dec 12): a strategy, not data; its signal becomes a data family for the Arbiter (plan step 5)",
    "orb-long": "lanes (owner, Dec 12): a strategy, not data; its signal becomes a data family for the Arbiter (plan step 5)",
    "donchian-long": "lanes (owner, Dec 12): a strategy, not data; its signal becomes a data family for the Arbiter (plan step 5)",
    "vol-target": "lanes (owner, Dec 12): a take-profit rule belongs to Blitz; it races on as the Blitz Lab arm 'vol_target' at Blitz's fixed size",
    "previous": "lanes (owner, Dec 12): the one-trade-a-day account is removed; a worse promotion is caught on the Arbiter's calls instead",
    "events-aware": "lanes (owner, Dec 12): a sizing rule; the owner's approval (Dec 12 09:50) was applied to the paper Arbiter, real money stays at the fixed 30%/20x"}
PARKED["events-aware"] = "owner's rule, Dec 13: the Arbiter makes no sizing decisions; events come back as an event phase (tested first), never as sizing"
_REV2 = "owner's second review, Dec 9 (no time on unpromising ideas)"
PARKED.update({
    "blitz-smart": f"{_REV2}: same entries as blitz, but its early exits cost money: +143% vs blitz +258% over the same week (on the 29 identical trades its exits made 21.8 vs 23.5 points)",
    "shape": f"{_REV2}: odds no better than the Arbiter's (0.6536 vs 0.6530) and -4.6% before the reset",
    "statebar": f"{_REV2}: identical odds to the Arbiter (lead -1) and not one trade in a month",
    "lock": f"{_REV2}: -0.8% with 3 trades; nothing to learn", "sniper": f"{_REV2}: -0.2% and paused for losing; cheaper entries do not make up for missed trades",
    "news": f"{_REV2}: +0.3% in a month (Arbiter +10.6%)", "range": f"{_REV2}: +1.8% in a month (Arbiter +10.6%)",
    "tide": f"{_REV2}: +2.2% (Arbiter +10.6%); its idea (trade with the market's direction) is now tested properly by the market climate model and 'climate-side'",
    "trend2": f"{_REV2}: +0.6%; the trend reading lives on inside the market climate model",
})
_REV3 = "owner, Dec 10 (Build board audit: no time on unpromising ideas)"
PARKED.update({                # about 29 days each, yet only 1-2 separate market moves where they differed from the Arbiter: they cannot prove anything
    "guard": f"{_REV3}: 29 days, 1 trade, -2.3%; almost never differs from the Arbiter, so it can never prove itself",
    "kelly": f"{_REV3}: 29 days, 1 trade, -3.4%; almost never differs from the Arbiter, so it can never prove itself",
    "alloc": f"{_REV3}: 29 days, 1 trade, +1.0%; almost never differs from the Arbiter, so it can never prove itself",
    "weekpace": f"{_REV3}: 28 days, 2 trades, -1.8%; almost never differs from the Arbiter, so it can never prove itself",
})
PARKED.update({
    "lowbar": f"{_REV}: a lower bar makes no better odds and costs more at realistic costs", "bestofday": f"{_REV}: no better odds, less profit",
    "tide-mix": f"{_REV}: losing (-1.7%); 'tide' covers it", "noregime": f"{_REV}: losing (-1.9%); confirms the market-state switch helps",
    "shorts-only": f"{_REV}: losing (-4.0%); the side gate already does this", "tiers": f"{_REV}: losing (-7.4%)", "timestop": f"{_REV}: losing (-6.1%)",
    "exhaust-short": f"{_REV}: losing (-6.3%)", "exhaust-short-wide": f"{_REV}: losing (-7.3%)", "shorts-12h": f"{_REV}: losing (-7.9%)",
    "shorts-active": f"{_REV}: losing (-4.0%)", "pairs": f"{_REV}: losing (-24.2%, drawdown 27.5%)", "runner": f"{_REV}: losing (-26.8%)",
    "online-slow": f"{_REV}: near-identical twin of online-fast",
    "without-trend": f"{_REV}: answered (trend matters); the full-data Arbiter's learned weights answer it for every input",
    "without-volatility": f"{_REV}: answered (volatility matters most); see full-data weights", "without-mood": f"{_REV}: merged into the full-data Arbiter",
    "without-similar": f"{_REV}: merged into the full-data Arbiter", "without-flow": f"{_REV}: merged into the full-data Arbiter",
    "confluence-long": f"{_REV}: long-only, parked until the market climate turns rising", "flushlong": f"{_REV}: long-only, parked until the market climate turns rising",
    "leader": f"{_REV}: long-only, parked until the market climate turns rising", "pullback": f"{_REV}: long-only, parked until the market climate turns rising",
    "spotled": f"{_REV}: long-only, parked until the market climate turns rising", "squeeze": f"{_REV}: long-only, parked until the market climate turns rising",
    "bocpd-gate": f"{_REV}: identical trade history to 'tiers' (retired)", "bold": f"{_REV}: identical trade history to 'tiers' (retired)",
    "steps": f"{_REV}: identical trade history to 'tiers' (retired)", "doubt": f"{_REV}: near futility (lead -1.6)"})

def cfg_of(R, name):
    base = dict((R.get("champ") or {}).get("cfg") or CHAMP)
    if name == "champion": return {**base, **UPGRADES}
    if name == "previous": return {**dict((R.get("champ") or {}).get("prev") or CHAMP), **UPGRADES}      # owner, Dec 8 (review): the old Arbiter exactly
    ch = (R.get("chal") or {}).get(name, {}).get("change") or (registry().get(name, ({},))[0])
    if name == "flow-confirm": return {**base, **UPGRADES, **ch, **NO_SIZING}    # review Dec 10: exactly the main Arbiter (with its upgrades) minus the skipped calls; flat size (Dec 13)
    if name == "active":                                      # owner, Dec 9: the Active Arbiter itself is changed to v2 (referee.V2_NOTE)
        from .referee import V2_CFG; return {**base, **ch, **V2_CFG, **NO_SIZING}
    from . import lanes as LN
    if name in LN.ARBITER_POLICY: return {**base, **ch, **NO_SIZING}  # audit Dec 13: Arbiter-lane accounts trade the same one flat size as the record they are judged against
    return {**base, **ch}

def exam_gate(Hd, B):
    """a challenger with a backtest (the trade shape) must first pass its final exam: on the newest months it must do at least as well
    as the champion on every side that trades. Otherwise it waits for the next weekly retrain."""
    out = {}
    if not Hd: return {"shape": "waiting for its models"}
    for n, h in Hd["sides"].items():
        sd = B["sides"][n]
        if not (sd.get("live") and not sd.get("off")): continue
        me, ch = (h.get("exam") or {}).get("monthly"), (sd.get("exam") or {}).get("monthly")
        if me is None or ch is None or me < ch:
            out["shape"] = f"failed its final exam on {n}s: {me}%/month vs the champion's {ch}%/month (retried after the next weekly retrain)"
    return out

def _born_for(n, R):
    """Dec 17: a contestant that leaves the list for a while (the weekly retrain makes every witness untrained until it is refitted) keeps its ORIGINAL
    birth date when it comes back, so its running days and score are not reset to 0 every week. Known from R['chalBorn'], else from its first ledger odds."""
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    b = (R.get("chalBorn") or {}).get(n)
    if not b:
        ts = [x["t"] for x in (R.get("ledger") or []) if n in (x.get("cp") or {})]
        if ts: b = time.strftime("%Y-%m-%d %H:%M", time.gmtime(min(ts)))
    return b or now

def sync(R, B, log=print, Hd=None):
    """keep the list of active challengers in step with the registry and the champion (at most MAX_ACTIVE at a time;
    a challenger identical to the champion has nothing left to prove and retires)"""
    from . import lanes as LN
    reg = registry(B); chal = R.setdefault("chal", {}); champ = (R.get("champ") or {}).get("cfg") or CHAMP
    rej = exam_gate(Hd, B) if B is not None else {}
    sb = (Hd or {}).get("statebar") if B is not None else None
    if not sb: rej["statebar"] = "waiting for its plan and exam"
    elif not sb.get("plan") or not sb.get("exam") or (sb["exam"]["monthly"] <= ((sb.get("todayExam") or {}).get("monthly") or 0)):
        rej["statebar"] = f"failed its final exam: {(sb.get('exam') or {}).get('monthly')}%/month vs today's " + (f"{(sb.get('todayExam') or {}).get('monthly')}%/month" if (sb.get('todayExam') or {}).get('monthly') is not None else "Arbiter (no exam trades)")
    fc = (R.get("flowlab") or {}).get("confirm") or {}             # the flow lab's bridge: races only while its exam on the Arbiter's past calls is passed
    if not (R.get("flowlab") or {}).get("confirmAdmitted"): rej["flow-confirm"] = "waiting for the flow lab's exam: " + (fc.get("verdict") or "not run yet")
    gr = R.get("guardRule") or {}
    if not any((gr.get(n) or {}).get("x") for n in ("long", "short")): rej["shock"] = "shock memory found no exit rule that beats holding" if gr else "waiting for the shock memory"
    now_ = time.time()
    from . import layers as _LY
    for n, f in list((R.get("chalFutile") or {}).items()):          # the sequential test gave up on it: out for 30 days, then it may start again from zero
        if _LY.is_family(n): R["chalFutile"].pop(n, None)               # Dec 16: data families are judged only as layers (layers.py): an old futility mark never keeps one out
        elif now_ < f.get("until", 0): rej[n] = f["why"]
        else: R["chalFutile"].pop(n, None)
    R["chalRejected"] = rej
    for n in rej:                                                    # not admitted (unless it already IS the champion's setting)
        if n in LN.RECORDS: continue                                     # Dec 12 review: the two records are never removed, whatever the gates say
        ch_ = reg.get(n, ({},))[0]
        if not all(champ.get(k) == v for k, v in ch_.items()): reg.pop(n, None)
    # Dec 12 (lanes): 'previous' no longer races as an account. A worse promotion is caught by the Arbiter lane's own checks on the calls.
    for n, (change, what, kind) in reg.items():
        full = dict(change) if kind == "full" else {**champ, **change}
        if n in LN.RECORDS:                                            # Dec 12: the Arbiter's record and Blitz are accounts, not contestants: never removed
            chal.setdefault(n, {"change": change, "born": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}).update(what=what, kind="record", change=change); continue
        if full == champ:
            c_ = chal.pop(n, None) or {}
            if c_.get("acct"): a_ = c_["acct"]; R.setdefault("parked", {})[f"{n}-same-as-arbiter-{time.strftime('%b%d', time.gmtime())}"] = {"parkedAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "why": "its setting is now the Arbiter's", "start": a_.get("start"), "equity": a_.get("equity", a_.get("cash")), "closed": a_.get("closed", [])[-60:], "open": a_.get("open", [])}
            continue
        if n in chal: chal[n].update(what=what, kind=("policy" if kind == "full" or any(k != "odds" for k in change if change.get(k) != champ.get(k)) else "odds"))
        elif sum(1 for c in chal.values() if c.get("kind") == "policy") < 52 or kind == "odds":       # room for every idea (owner, Nov 17: all ideas race)
            chal[n] = {"change": change if kind != "full" else {k: v for k, v in change.items() if champ.get(k) != v}, "what": what,
                       "kind": "policy" if kind in ("policy", "full") and any(k != "odds" for k in change) else "odds", "born": _born_for(n, R)}
    cb = R.setdefault("chalBorn", {})
    for n, c_ in chal.items():                                        # remember every birth; repair a witness whose date was reset by a retrain (before Dec 17) from its first ledger odds
        if n in LN.RECORDS: continue
        if n not in cb:
            b0 = _born_for(n, R) if _LY.is_family(n) else None
            cb[n] = min(c_.get("born") or "9", b0) if b0 else c_.get("born")
        if _LY.is_family(n) and cb[n] and cb[n] < (c_.get("born") or ""): c_["born"] = cb[n]
    for n in [n for n in chal if n not in reg and n not in LN.RECORDS]:   # owner, Nov 30: a parked duplicate keeps its record before it leaves the live list (Dec 12: never the two records)
        c_ = chal.get(n) or {}
        if c_.get("acct"):                                            # Dec 12: EVERY account that leaves keeps its record (was: only PARKED names)
            a_ = c_["acct"]; R.setdefault("parked", {})[f"{n}-retired-{time.strftime('%b%d', time.gmtime())}"] = {"parkedAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "why": PARKED.get(n) or RETIRED_DEC12.get(n) or "retired: outside the two lanes (owner, Dec 12)", "start": a_.get("start"), "equity": a_.get("equity", a_.get("cash")), "closed": a_.get("closed", [])[-60:], "open": a_.get("open", [])}
        chal.pop(n)
    return chal

# ── trade-shape models ("heads"): odds for every rung of the ladder, from the same family opinions ─────────────────────
def _lg(p): p = np.clip(p, 1e-3, 1 - 1e-3); return np.log(p / (1 - p))

def head_X(fp, order, stop):
    return np.column_stack([_lg(np.asarray(fp[f])) for f in order] + [np.log(np.asarray(stop, float))])

KS = (0.5, 0.75, 1.0)          # target = max(+2%, k x stop): the shape grows with the market's volatility

def shape_of(k, stop):
    T = np.maximum(0.02, k * np.asarray(stop, float)); return T, np.where(T <= 0.03, 48, 72)

def fit_heads(J, B, log=print):
    """on the VALIDATION year, for each k: odds of reaching max(+2%, k x stop) before the stop; the best k and safety margin are
    chosen there; then the FINAL EXAM on the newest months (frozen), next to the fixed +2% policy. Also the subtraction combiners."""
    from sklearn.linear_model import LogisticRegression
    from . import referee as RF
    t0 = time.time()
    V = RF._rows(J, J.val0, J.hold0); X = RF._rows(J, J.hold0, J.t_end - 72 * H)
    SV, SX = RF.score(J, B, V), RF.score(J, B, X)
    out = {"bundle": B["trainedAt"], "fitAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "sides": {}}
    for name, sd in B["sides"].items():
        side = 1 if name == "long" else -1; order = sd["order"]
        stV, stX = RF.stop_pct(J.dvol[V]), RF.stop_pct(J.dvol[X])
        XV, XX = head_X(SV[name]["fams"], order, stV), head_X(SX[name]["fams"], order, stX)
        supV, agV = _support(SV[name]["fams"], sd["base"]); supX, agX = _support(SX[name]["fams"], sd["base"])
        # subtraction combiners (the referee without one witness), refit on the same validation year
        lgV = {f: _lg(np.asarray(SV[name]["fams"][f])) for f in order}; yV = RF.barrier(J, V, side, RF.TARGET, stV, RF.HORIZON)[0]
        sub = {}
        for f in order:
            o2 = [q for q in order if q != f]
            sub[f] = {"order": o2, "comb": LogisticRegression(C=0.5, max_iter=500).fit(np.column_stack([lgV[q] for q in o2]), yV)}
        Vc = {"coin": np.asarray(J.coin[V]).astype(str), "t": np.asarray(J.t[V], np.int64), "y": yV.astype(np.int8),
              "lg": np.column_stack([lgV[f] for f in order]).astype(np.float32)}                    # cached for training new witnesses
        best = None
        for k in KS:
            T, Hz = shape_of(k, stV); y = np.zeros(len(V), np.int8); r = np.zeros(len(V))
            for hz in np.unique(Hz):
                m = Hz == hz; yy, rr = _barrier_T(RF, J, V[m], side, T[m], stV[m], int(hz)); y[m], r[m] = yy, rr
            mt = LogisticRegression(C=0.5, max_iter=500).fit(XV, y); pv = mt.predict_proba(XV)[:, 1]; be = (stV + C.FEE) / (T + stV)
            for mg in (0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15):
                pick = (pv >= be + mg) & (supV >= 2) & (agV <= 1) & ~SV[name]["unfamiliar"]
                if pick.sum() < 30: continue
                g = RF._policy(J, V[pick], r[pick], pv[pick], stV[pick])["monthly"]
                if g is not None and (best is None or g > best[0]): best = (g, k, mg, mt)
        if best is None: out["sides"][name] = {"k": None, "exam": {"trades": 0, "monthly": None}, "champExam": sd.get("exam"), "sub": sub, "V": Vc}; continue
        g, k, mg, mt = best
        T, Hz = shape_of(k, stX); yx = np.zeros(len(X), np.int8); rx = np.zeros(len(X))
        for hz in np.unique(Hz):
            m = Hz == hz; yy, rr = _barrier_T(RF, J, X[m], side, T[m], stX[m], int(hz)); yx[m], rx[m] = yy, rr
        px = mt.predict_proba(XX)[:, 1]; bex = (stX + C.FEE) / (T + stX)
        pick = (px >= bex + mg) & (supX >= 2) & (agX <= 1) & ~SX[name]["unfamiliar"]
        exam = RF._policy(J, X[pick], rx[pick], px[pick], stX[pick])
        exam["avgTarget"] = round(float(T[pick].mean()) * 100, 2) if pick.any() else None
        out["sides"][name] = {"k": k, "margin": mg, "pt": mt, "valMonthly": round(g, 2), "exam": exam, "champExam": sd.get("exam"), "sub": sub, "V": Vc}
        log(f"   shape model {name}: target = max(2%, {k} x stop), margin {mg}, exam {exam} (fixed +2%: {sd.get('exam', {}).get('monthly')}%/month)")
    out["secs"] = round(time.time() - t0)
    return out

def fit_statebar(J, B, log=print):
    """A BAR PER TREND STATE. For each side and each trend state (strong down / down / sideways / up / strong up) the bar that worked best
    on the validation year (at least 12 trades and clearly profitable there); otherwise that side stays off in that state.
    Then the frozen plan takes the FINAL EXAM on the newest months, next to today's single bar, both scored the same way."""
    import math, pandas as pd
    from . import referee as RF, compass
    def prep(a, b):
        X = RF._rows(J, a, b); S = RF.score(J, B, X); D = {"X": X, "st": compass.states_for(J, J.t[X]), "span": (J.t[X].max() - J.t[X].min()) / 86400}
        for n, sd in B["sides"].items():
            stp = RF.stop_pct(J.dvol[X]); y, r = RF.barrier(J, X, 1 if n == "long" else -1, RF.TARGET, stp, RF.HORIZON); sup, ag = _support(S[n]["fams"], sd["base"])
            D[n] = {"p": np.asarray(S[n]["prob"]), "be": RF.breakeven(stp), "stp": stp, "r": r, "ok0": (sup >= 2) & (ag <= 1) & ~np.asarray(S[n]["unfamiliar"])}
        return D
    def run(D, picks):
        fr = [pd.DataFrame({"t": J.t[D["X"]][m], "r": D[n]["r"][m], "s": D[n]["stp"][m], "p": (D[n]["p"] - D[n]["be"])[m]}) for n, m in picks]
        df = pd.concat(fr) if fr else pd.DataFrame()
        if not len(df): return None
        df["day"] = df.t // 86400; df = df.sort_values(["t", "p"], ascending=[True, False]).groupby("day").head(1)
        acct = np.maximum(df.r.values * np.minimum(RF.RISK["A"] / df.s.values, RF.MAX_MARGIN * RF.LEV), -RF.MAX_MARGIN); eq = np.cumprod(1 + acct)
        return {"trades": int(len(df)), "perWeek": round(float(len(df) / D["span"] * 7), 1), "win": round(float(100 * (df.r > 0).mean()), 1), "avg": round(float(df.r.mean() * 100), 2),
                "monthly": round(math.expm1(np.log1p(acct).sum() / D["span"] * 30.4) * 100, 1), "maxDrop": round(float(((np.maximum.accumulate(eq) - eq) / np.maximum.accumulate(eq)).max()) * 100, 1)}
    V = prep(J.val0, J.hold0); X = prep(J.hold0, J.t_end - 72 * H); plan = {}; from .compass import STATES
    for n in B["sides"]:
        for st in STATES:
            best = None
            for mg in (0.0, 0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15):
                res = run(V, [(n, V[n]["ok0"] & (V[n]["p"] >= V[n]["be"] + mg) & (V["st"] == st))])
                if res and res["trades"] >= 12 and res["avg"] > 0.15 and (best is None or res["monthly"] > best[1]): best = (mg, res["monthly"])
            if best: plan[f"{n}|{st}"] = best[0]
    def planned(D):
        out = []
        for n in B["sides"]:
            m = np.zeros(len(D["X"]), bool)
            for k, mg in plan.items():
                if k.split("|")[0] == n: m |= D[n]["ok0"] & (D[n]["p"] >= D[n]["be"] + mg) & (D["st"] == k.split("|")[1])
            out.append((n, m))
        return out
    today = lambda D: [(n, D[n]["ok0"] & (D[n]["p"] >= D[n]["be"] + sd["margin"])) for n, sd in B["sides"].items() if sd.get("live") and not sd.get("off")]
    out = {"plan": plan, "exam": run(X, planned(X)), "val": run(V, planned(V)), "todayExam": run(X, today(X)), "fitAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    log(f"   bar per trend state: plan {plan}; exam {out['exam']} vs today {out['todayExam']}")
    return out

def _barrier_T(RF, J, rows, side, T, stop, hz):
    """first touch with a per-row target"""
    rows = np.asarray(rows); e = J.O[rows]; n = len(rows); y = np.zeros(n, np.int8); ret = np.full(n, np.nan); open_ = np.ones(n, bool); last = J.last[rows]
    tg = e * (1 + side * T); st = e * (1 - side * stop)
    for j in range(hz):
        k = rows + j; ok = open_ & (k <= last)
        if not ok.any(): break
        kk = np.where(ok, k, rows); hi, lo = J.H[kk], J.L[kk]
        s_hit = ok & ((lo <= st) if side > 0 else (hi >= st)); t_hit = ok & ~s_hit & ((hi >= tg) if side > 0 else (lo <= tg))
        ret[s_hit] = -stop[s_hit] - C.FEE; y[t_hit] = 1; ret[t_hit] = T[t_hit] - C.FEE; open_ &= ~(s_hit | t_hit)
        ended = open_ & (k == last)
        if ended.any(): ret[ended] = side * (J.Cl[k[ended]] / e[ended] - 1) - C.FEE; open_ &= ~ended
    k = np.minimum(rows + hz - 1, last); rem = open_; ret[rem] = side * (J.Cl[k[rem]] / e[rem] - 1) - C.FEE
    return y, ret

def _support(fams, base):
    F = np.column_stack([np.asarray(v) for v in fams.values()])
    return (F >= base + 0.03).sum(1), (F <= base - 0.03).sum(1)

def save_heads(h):
    import joblib
    os.makedirs(os.path.dirname(HEADS_PATH()), exist_ok=True); joblib.dump(h, HEADS_PATH() + ".tmp", compress=3); os.replace(HEADS_PATH() + ".tmp", HEADS_PATH())

_HC = {}
def load_heads(B):
    import joblib
    try:
        p = HEADS_PATH(); m = os.path.getmtime(p)
        if _HC.get("m") != m: _HC.update(m=m, h=joblib.load(p))
        h = _HC["h"]; return h if h.get("bundle") == B["trainedAt"] else None
    except Exception: return None

def best_shape(Hd, name, fp, order, stop):
    """for every candidate row: the volatility-scaled target, its horizon, the odds of reaching it first and the expected value"""
    h = Hd["sides"][name]
    if not h.get("k"): return None
    stop = np.asarray(stop, float); T, Hz = shape_of(h["k"], stop); pt = h["pt"].predict_proba(head_X(fp, order, stop))[:, 1]
    ev = pt * T - (1 - pt) * stop - C.FEE
    return [(float(T[i]), int(Hz[i]), float(pt[i]), float(ev[i])) for i in range(len(stop))]

# ── online learning: Kalman-style logistic update of the combiner, per side and market regime ───────────────────────────
def online_prob(R, B, name, lam, reg, fp):
    st = _ostate(R, B, name, lam, reg); x = np.r_[[float(_lg(fp[f])) for f in B["sides"][name]["order"]], 1.0]
    return float(1 / (1 + np.exp(-x @ np.array(st["w"]))))

def _ostate(R, B, name, lam, reg):
    O = R.setdefault("online", {}); key = f"{name}|{lam}|{reg}"; sd = B["sides"][name]
    if O.get("_bundle") != B["trainedAt"]: O.clear(); O["_bundle"] = B["trainedAt"]          # a retrained brain restarts from its new combiner
    if key not in O:
        w0 = list(map(float, sd["comb"].coef_[0])) + [float(sd["comb"].intercept_[0])]
        O[key] = {"w": w0, "P": (np.eye(len(w0)) * 0.02).tolist(), "n": 0, "lastDay": None}
    return O[key]

def online_update(R, B, rows):
    """rows: newly scored ledger candidates. Each one nudges the weights (more if the weight is uncertain), with the forgetting
    factor applied once per day of data; calls from the same market move share one bet's worth of weight."""
    if B is None or not rows: return
    rho = (R.get("chalStats") or {}).get("icc", 0.3)
    clusters = {}
    for x in rows: clusters.setdefault((x["side"], x["t"] // (6 * H)), []).append(x)
    for lam in ("0.97", "0.995"):
        for (side, _), xs in sorted(clusters.items(), key=lambda kv: kv[0][1]):
            if side not in B["sides"]: continue
            wgt = 1.0 / (1 + (len(xs) - 1) * rho)
            for x in xs:
                if not x.get("fams") or x.get("y") is None: continue
                for reg in (x.get("reg") or "?", "all"):
                    st = _ostate(R, B, side, lam, reg); day = x["t"] // 86400
                    P = np.array(st["P"]); w = np.array(st["w"])
                    if st["lastDay"] is not None and day > st["lastDay"]: P = P / (float(lam) ** (day - st["lastDay"]))
                    st["lastDay"] = max(st["lastDay"] or day, day)
                    xx = np.r_[[float(_lg(x["fams"].get(f, 0.5))) for f in B["sides"][side]["order"]], 1.0]
                    p = 1 / (1 + np.exp(-xx @ w)); v = p * (1 - p) * wgt
                    Px = P @ xx; P = P - np.outer(Px, Px) * v / (1 + v * xx @ Px)
                    w = w + P @ xx * (x["y"] - p) * wgt
                    P = np.clip(P, -1, 1)                                              # never explodes
                    st.update(w=w.tolist(), P=P.tolist(), n=st["n"] + 1)

# ── odds for any configuration ─────────────────────────────────────────────────────────────────────────────────────────
def odds(R, B, Hd, cfg, name, fp, reg, base_prob):
    """the probability this configuration assigns (for the +2% question), given the family opinions of one candidate"""
    o = cfg.get("odds", "weekly")
    try:
        if o.startswith("online:"):
            st = (R.get("online") or {}).get(f"{name}|{o[7:]}|{reg}") or (R.get("online") or {}).get(f"{name}|{o[7:]}|all")
            return online_prob(R, B, name, o[7:], reg if st and st.get("n", 0) >= 30 else "all", fp)
        if o == "recal":
            from . import integrity; return integrity.recal_prob(R, name, base_prob)
        if o.startswith("without:") and Hd:
            s = Hd["sides"][name]["sub"][o[8:]]; return float(s["comb"].predict_proba(np.array([[float(_lg(fp[g])) for g in s["order"]]]))[0, 1])
    except Exception: pass
    return base_prob

# ── scoring and promotion ──────────────────────────────────────────────────────────────────────────────────────────────
def icc(rows):
    """how strongly outcomes of calls made at the same moment move together (0 = independent, 1 = one bet)"""
    g = {}
    for x in rows: g.setdefault((x["side"], x["t"] // (6 * H)), []).append(x["y"])
    gs = [v for v in g.values() if len(v) >= 2]
    if len(gs) < 5: return 0.3
    k = np.mean([len(v) for v in gs]); allv = np.concatenate(gs); m = allv.mean()
    msb = sum(len(v) * (np.mean(v) - m) ** 2 for v in gs) / (len(gs) - 1); msw = sum(((np.array(v) - np.mean(v)) ** 2).sum() for v in gs) / max(1, len(allv) - len(gs))
    return float(np.clip((msb - msw) / (msb + (k - 1) * msw + 1e-9), 0.0, 1.0))

def evaluate(R, log=print):
    """compare every challenger with the champion on the same resolved candidates; promote / roll back by the rule"""
    from . import archive
    L = [x for x in archive.read("ledger") + (R.get("ledger") or []) if x.get("y") is not None and x.get("cp")]
    if not L: R["chalStats"] = {"icc": 0.3, "rows": 0}; return
    rho = icc(L); R.setdefault("chalStats", {}).update(icc=round(rho, 3), rows=len(L))
    cl = {}
    for x in L: cl.setdefault((x["side"], x["t"] // (6 * H)), []).append(x)
    wt = {id(x): 1.0 / (1 + (len(v) - 1) * rho) for v in cl.values() for x in v}
    names = sorted({k for x in L for k in x["cp"]})
    racing = len([n for n in (R.get("chal") or {}) if n not in (R.get("chalRejected") or {})])     # family-wise line (integrity.z_needed)
    out = {}
    from .layers import LAYER_RESET as _LY_RESET
    for n in names:
        born = (R.get("chal") or {}).get(n, {}).get("born"); t_born = max(__import__("calendar").timegm(time.strptime(born, "%Y-%m-%d %H:%M")) - 6 * H, _LY_RESET.get(n, 0)) if born else 0
        rows = [x for x in L if n in x["cp"] and "champion" in x["cp"] and x["cp"][n].get("y", x["y"]) is not None and x["t"] >= t_born]
        if not rows: continue
        w = np.array([wt[id(x)] for x in rows])
        days = max(1.0, (max(x["t"] for x in rows) - min(x["t"] for x in rows)) / 86400)
        def stats(key):
            y = np.array([x["cp"][key].get("y", x["y"]) for x in rows], float)          # a shape challenger answers its own question
            p = np.clip(np.array([x["cp"][key]["p"] for x in rows]), 1e-3, 1 - 1e-3)
            ll = float(-(w * (y * np.log(p) + (1 - y) * np.log(1 - p))).sum() / w.sum())
            cal = float(abs((w * (p - y)).sum() / w.sum())); brier = float((w * (p - y) ** 2).sum() / w.sum())
            A = np.array([x["cp"][key].get("g") == "A" for x in rows]); r = np.array([x["cp"][key].get("r", x.get("ret", 0.0)) for x in rows], float)
            aret = float((w[A] * r[A]).sum() / max(1e-9, w[A].sum())) if A.any() else 0.0
            return {"ll": round(ll, 4), "cal": round(cal, 4), "brier": round(brier, 4), "aPerDay": round(float(A.sum()) / days, 2), "aRet": round(aret * 100, 3), "aN": int(A.sum()),
                    "profitPerDay": round(aret * float(A.sum()) / days * 100, 3)}
        s, c = stats(n), stats("champion")
        # PROOF, not luck: with dozens of challengers some will look better by chance. The lead must be consistent across
        # independent market windows (6-hour blocks): at least MIN_BETS windows over at least 10 days, and a lead of 2.5 standard errors.
        pol = (R.get("chal") or {}).get(n, {}).get("kind") == "policy"
        blocks = {}
        for x in rows:
            m_, c_ = x["cp"][n], x["cp"]["champion"]
            if pol: d = (m_.get("r", x.get("ret", 0.0)) if m_.get("g") == "A" else 0.0) - (c_.get("r", x.get("ret", 0.0)) if c_.get("g") == "A" else 0.0)
            else:
                y_ = x["y"]; pm, pc = np.clip(m_["p"], 1e-3, 1 - 1e-3), np.clip(c_["p"], 1e-3, 1 - 1e-3)
                d = (y_ * np.log(pm) + (1 - y_) * np.log(1 - pm)) - (y_ * np.log(pc) + (1 - y_) * np.log(1 - pc))
            blocks.setdefault(x["t"] // (6 * H), []).append(d)
        bm = np.array([np.mean(v) for v in blocks.values()]); nb = len(bm)
        tstat = float(bm.mean() / (bm.std(ddof=1) / np.sqrt(nb))) if nb >= 5 and bm.std(ddof=1) > 0 else 0.0
        # SEQUENTIAL TEST (integrity.PROMO, frozen): looked at every hour, so the boundary is pre-set and stricter than a one-off test;
        # a second pre-set boundary gives up on contestants that are clearly not better. Counted in separate market moves only.
        from . import integrity as IG
        decision, state = IG.seq_decision(nb, tstat, days, racing)
        if n in FILTERS: side_ok = s["profitPerDay"] > c["profitPerDay"] and s["cal"] <= max(c["cal"], 0.03) + 0.02   # a filter takes fewer trades by design: it must earn more per day
        elif pol: side_ok = s["aPerDay"] >= c["aPerDay"] and s["cal"] <= max(c["cal"], 0.03) + 0.02
        else: side_ok = s["aPerDay"] >= c["aPerDay"] and s["cal"] <= c["cal"] + 0.01 and s["profitPerDay"] >= c["profitPerDay"]
        better = decision == "promote" and side_ok
        if decision == "promote" and not side_ok: state = "lead proven, but it finds fewer Grade A trades or its odds are less honest"
        out[n] = {"zNeeded": IG.z_needed(racing), "bets": nb, "me": s, "champion": c, "ready": nb >= IG.PROMO["minBets"] and days >= IG.PROMO["minDays"], "better": bool(better), "lead": round(tstat, 2),
                  "state": state, "decision": decision if (decision != "promote" or better) else None, "days": round(days, 1)}
        IG.audit(R, "promotion_test", f"{n}, n_eff {nb}, statistic {tstat:.2f}, decision {out[n]['decision'] or 'continue'}, boundary_crossed {state}")
        from . import layers as _LY
        if decision == "futility" and n != "previous" and not _LY.is_family(n):      # Dec 16: a data family has ONE exit rule, the layered add-on test (layers.py); the old sequential test must not evict it (it did for cvd/xoi, and kept renewing the 30 days from stale rows)
            R.setdefault("chalFutile", {})[n] = {"until": time.time() + 30 * 86400, "at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()),
                                                 "why": f"the sequential test gave up on it after {nb} separate market moves (lead {tstat:+.2f} standard errors); it may start again from zero in 30 days"}
    # policy challengers that only differ in HOW they trade (pace, guard, sizing, shock exits): judged by their shadow accounts
    from . import lanes as LN
    ch = LN.arbiter_acct(R) or {}                                       # Dec 12: the one Arbiter's record (the one-a-day account is removed)
    for n, c in (R.get("chal") or {}).items():
        a = c.get("acct")
        if c.get("kind") != "policy" or not a or n in out or n in LN.RECORDS: continue
        g_me = a.get("equity", a["cash"]) / a["start"]; g_ch = ch.get("equity", ch.get("cash", 1)) / max(1e-9, a.get("champAtBirth") or ch.get("start", 1))
        dd_me, dd_ch = _maxdd(a.get("curve")), _maxdd([x for x in ch.get("curve", []) if x[0] >= a.get("bornT", 0)])
        cr = a.get("carried") or {}                                       # progress carried over from before the Nov 16 reset (totals only)
        n_tr = len(a.get("closed", [])) + int(cr.get("trades", 0)); dd_me = max(dd_me, float(cr.get("maxDD", 0))); dd_ch = max(dd_ch, float(cr.get("champDD", 0)))
        out[n] = {"bets": n_tr, "me": {"growth": round((g_me - 1) * 100, 2), "maxDD": dd_me, "trades": n_tr},
                  "champion": {"growth": round((g_ch - 1) * 100, 2), "maxDD": dd_ch}, "ready": n_tr >= 20,
                  "better": _pol_better(g_me, g_ch, dd_me, dd_ch),
                  "state": "collecting" if n_tr < 20 else ("ahead: promotion due" if _pol_better(g_me, g_ch, dd_me, dd_ch) else "ahead, not yet clearly" if g_me > g_ch else "behind"), "account": True}
    R["chalScores"] = out
    return out

def _pol_better(g_me, g_ch, dd_me, dd_ch):
    """a clear lead (3 points of growth, not a coin flip) AND drawdown that is either no deeper than the champion's (+2 points)
    or paid for: at least as much growth per point of drawdown, and still far from the 30% kill switch. (The old rule capped the
    drawdown at the champion's + 2, so a bolder policy that earns proportionally more could never win: a built-in shyness.)"""
    if g_me < g_ch + 0.03: return False
    if dd_me <= dd_ch + 2.0: return True
    gm, gc = (g_me - 1) * 100, (g_ch - 1) * 100
    return dd_me <= 20.0 and gm / max(dd_me, 1.0) >= gc / max(dd_ch, 1.0)

def _maxdd(curve):
    v = [c[1] for c in (curve or [])]
    if len(v) < 2: return 0.0
    v = np.array(v, float); return round(float(((np.maximum.accumulate(v) - v) / np.maximum.accumulate(v)).max() * 100), 2)

OWNER_PROMOTIONS = [("recal", "owner, Dec 8: graduate the clear winner of the contestant review (odds error 0.630 vs 0.643 over 80 independent bets, "
                            "7.5 vs 0.8 Grade-A calls a day; lead +0.89, below the 4.1 family-wise bar: the owner's decision). Only the odds change: "
                            "the one-trade-a-day pace, sizing and exits stay; the old Arbiter races as 'previous'")]
KEEP_ON_PROMOTION = ("blitz", "blitz-smart", "active")     # owner, Dec 8: the owner's own experiments keep their accounts through a promotion; Dec 12: the Active Arbiter is the Arbiter's own record

def _restart_accounts(R, promoted):
    """owner, Dec 8: every shadow account restarts against the new champion, but its record is ARCHIVED in R["parked"] first
    (it used to be deleted); the owner's experiments in KEEP_ON_PROMOTION keep running untouched."""
    day = time.strftime("%b%d", time.gmtime())
    for k, c in list((R.get("chal") or {}).items()):
        if k in KEEP_ON_PROMOTION and c.get("acct"):
            c["acct"].setdefault("switches", []).append({"at": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "what": f"the Arbiter's setting changed: {promoted}" + (" (Blitz's size and exits are fixed and unaffected)" if k == "blitz" else "")}); continue
        if not c.get("acct"): continue
        a = c.pop("acct")
        R.setdefault("parked", {})[f"{k}-before-{promoted}-{day}"] = {"parkedAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "why": f"account restarted when {promoted} became the Arbiter",
                                                                    "start": a.get("start"), "equity": a.get("equity", a.get("cash")), "closed": a.get("closed", [])[-60:], "open": a.get("open", [])}

def _owner_decisions():
    """owner, Dec 8: decisions made with the dashboard's Approve / Decline buttons (a GitHub issue the owner submits; the
    'owner decision' workflow checks the author and records it in rm/approvals.json). Returns ({name: at}, {name: at})."""
    try: d = json.load(open(os.path.join(os.path.dirname(__file__), "approvals.json")))
    except Exception: return {}, {}
    def newest(L):                                                   # Dec 21: the NEWEST press of a name, not the last one written (a sweep can record an older press late)
        o = {}
        for x in L:
            if x.get("name"): o[x["name"]] = max(o.get(x["name"], ""), x.get("at", ""))
        return o
    return newest(d.get("approve", [])), newest(d.get("decline", []))
OWNER_UNDO = ["steps-coin"]

def _receipt(R, name, at, outcome):
    """every owner decision on a contestant, with what became of it (dashboard: 'Your decisions')"""
    log_ = R.setdefault("approvalLog", [])
    for x in log_:
        if x["name"] == name and x["at"] == at:
            x.update(outcome=outcome, checked=time.strftime("%Y-%m-%d %H:%M", time.gmtime())); return
    log_.append({"name": name, "at": at, "outcome": outcome, "checked": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}); del log_[:-40]

APPROVAL_DAYS = 14
ODDS_HOLD = ("held: it would REPLACE the Arbiter's odds (recal) instead of adding to them, and it is not a data family; "
             "data families now join as layers (rm/layers.py) after an add-on test")
LAYER_WAY = "a data family joins as a LAYER on top of the Arbiter's odds once its add-on test passes (card 'layer:{n}' under Needs you)"
def odds_slot_blocked(prev, new):
    """until layered odds exist (plan step 3), no promotion may swap out the Arbiter's calibrated odds: today every data witness shares ONE odds slot"""
    return prev.get("odds") == "recal" and new.get("odds") != "recal"

NO_SIZING = {"flat": True, "events": False, "size": "fixed"}     # owner, Dec 13: the Arbiter's record trades every call at ONE flat size (referee.FLAT_RISK)
NO_SIZING_WHY = ("owner's rule, Dec 13: the Arbiter makes NO sizing decisions (it owns what to trade, entries, exits, targets and stops); "
                 "Blitz = size only (30% margin at 20x, fixed). Events-aware was a sizing rule, so its approval (Dec 12 09:50) is superseded: "
                 "events sizing is switched off. Events will come back as an event PHASE (stand clear / settle / aftermath), tested first, no sizing.")

def apply_no_sizing_rule(R, log=print):
    """once: switch events sizing off in the Arbiter's settings and write the receipt saying the owner's rule superseded the approval"""
    if R.get("noSizingRule"): return False
    now = time.strftime("%Y-%m-%d %H:%M", time.gmtime()); champ = R.setdefault("champ", {"cfg": dict(CHAMP)})
    was_on = bool((champ.get("cfg") or {}).get("events"))
    if was_on:                                                          # review: 'prev' and 'since' are left alone (this is not a promotion)
        champ["cfg"] = {**champ["cfg"], "events": False}
        champ.setdefault("history", []).append({"at": now, "undone": "events-aware", "owner": True, "evidence": NO_SIZING_WHY})
    mine = [x for x in R.get("approvalLog") or [] if x.get("name") == "events-aware"]
    if mine: mine[-1].update(outcome=f"{mine[-1].get('outcome') or 'applied'}; SUPERSEDED {now}: {NO_SIZING_WHY}", checked=now, superseded=now)
    elif was_on: R.setdefault("approvalLog", []).append({"name": "events-aware", "at": "2026-12-12 09:50", "outcome": f"applied 2026-12-12 22:34; SUPERSEDED {now}: {NO_SIZING_WHY}", "checked": now, "superseded": now})
    R["noSizingRule"] = now; log("challengers: owner's no-sizing rule applied (events sizing off, flat size for the Arbiter's record)")
    return True

def _reverse_promotion(R, n, at, no_at, log=print):
    """owner, Dec 20: a Decline pressed after an applied promotion reverses it at the next hourly run, the same way OWNER_UNDO does (the old
    setting 'prev' comes back, with a history entry and a receipt). Only while it is still the Arbiter's latest promotion; otherwise it asks Claude."""
    champ = R.get("champ") or {}; hist = champ.get("history") or []
    last = next((h for h in reversed(hist) if h.get("promoted") or h.get("undone")), None)
    if not (last and last.get("promoted") == n and champ.get("prev")):
        _receipt(R, n, at, f"not reversed: your later Decline ({no_at}) could not reverse it by itself (another change came after it): ask Claude"); return False
    from . import releases as RL
    champ["cfg"] = dict(champ["prev"]); champ.pop("prev", None); champ["since"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    hist.append({"at": champ["since"], "undone": n, "owner": True, "evidence": f"owner's Decline of {no_at} reversed the promotion approved at {at}"})
    RL.note(R, f"reverse:{n}", f"reversed {n}")
    _receipt(R, n, at, f"reversed {champ['since']}: your Decline of {no_at} put the Arbiter back on its previous setting; {n} races as a contestant again")
    log(f"challengers: promotion of {n} REVERSED by the owner's Decline of {no_at}")
    return True

def _apply_sticky_approvals(R, log=print):
    """STICKY APPROVALS (owner, Dec 12: 'I approved it but nothing happened'). An Approve pressed for a contestant stays attached to it until
    it is carried out or the owner declines it later. Before this, the approval only counted if it was newer than the card's 'since' time,
    and that time reset whenever the contestant dropped out of the queue for an hour, so an approval could be silently lost (events-aware,
    approved 09:50 UTC Dec 12, card re-raised 19:34). Only names that are contestants are handled here; real:/lab:/arbiter: approvals
    have their own readers."""
    ok_, no_ = _owner_decisions(); champ = R.setdefault("champ", {"cfg": dict(CHAMP)}); chal = R.get("chal") or {}
    used = R.setdefault("approvalsUsed", [])                          # review Dec 12: an approval is used ONCE (any final outcome), never re-fires later
    for n, at in sorted(ok_.items(), key=lambda kv: kv[1]):
        if ":" in n: continue
        key = f"{n}|{at}"
        if key in used:
            hist_ = (R.get("champ") or {}).get("history") or []          # decided from the champion's history, not the receipts (only the last 40 are kept)
            i_ = next((i for i, h in enumerate(hist_) if h.get("promoted") == n and h.get("owner") and isinstance(h.get("evidence"), dict) and h["evidence"].get("approvedAt") == at), None)
            if n in no_ and no_[n] > at and i_ is not None and not any(h.get("undone") == n for h in hist_[i_ + 1:]):
                if _reverse_promotion(R, n, at, no_[n], log): return n    # owner, Dec 20: a Decline pressed after the approval was applied reverses it at the next hourly run
            continue
        def final(outcome): _receipt(R, n, at, outcome); used.append(key); del used[:-200]
        if n in no_ and no_[n] >= at: final(f"withdrawn: you declined it at {no_[n]}"); continue
        try: age_d = (time.time() - __import__("calendar").timegm(time.strptime(at[:16], "%Y-%m-%d %H:%M"))) / 86400
        except Exception: age_d = 0.0
        from . import releases as RL
        if age_d > APPROVAL_DAYS and not RL.was_queued(R, n): final(f"expired: not applied within {APPROVAL_DAYS} days (approve it again if you still want it)"); continue
        if n not in chal: _receipt(R, n, at, "waiting: this contestant is not racing right now"); continue
        from . import lanes as LN
        if not LN.promotable(n, chal.get(n), at): _receipt(R, n, at, "not applied: it is not in the Arbiter lane (data and evidence weighing only)"); continue
        prev = dict(champ["cfg"]); new = cfg_of(R, n)
        if new == prev: final("nothing to change: the Arbiter already has this setting"); continue
        from . import layers as LY
        if LY.is_family(n):                                            # Dec 13: ALWAYS (not only while the odds slot is blocked): a data family has ONE pass rule, layers.verdict + Holm
            final(f"redirected: {LAYER_WAY.format(n=n)}; this approval does not stack it by itself"); continue   # review: only the layer card stacks (recal refit in order)
        if odds_slot_blocked(prev, new):
            _receipt(R, n, at, ODDS_HOLD); continue
        what = chal[n].get("what", n)
        sc_ = (R.get("chalScores") or {}).get(n) or {}                  # review (E f): the evidence is re-checked when the change is applied
        if sc_ and not (sc_.get("ready") and sc_.get("better")): _receipt(R, n, at, "waiting: its lead is not there right now (re-checked every hour)"); continue
        if not RL.window_open(R): RL.queue(R, n, f"promote {n}"); _receipt(R, n, at, "approved: queued, goes live at the next hourly run"); continue
        new = {k: v for k, v in new.items() if k != "flat"}            # audit: the record's flat size never leaks into the Arbiter's own settings
        champ.update(cfg=new, prev=prev, since=time.strftime("%Y-%m-%d %H:%M", time.gmtime())); RL.note(R, n, f"promoted {n}")
        champ.setdefault("history", []).append({"at": champ["since"], "promoted": n, "what": what, "owner": True,
                                                "evidence": {"approvedAt": at, **((R.get("chalScores") or {}).get(n) or {})}})
        (R.get("promotionPending") or {}).pop(n, None)
        final(f"applied {champ['since']}")
        log(f"challengers: PROMOTED {n} with the owner's approval of {at} ({what})")
        _restart_accounts(R, n)
        return n
    return None

def promote(R, log=print):
    """the rule, applied every hour: a challenger with enough independent bets that beats the champion on every count takes over.
    The old champion stays on as the 'previous' challenger, so a promotion that turns out worse is reversed by the same rule."""
    apply_no_sizing_rule(R, log)                                       # owner, Dec 13 (once)
    champ = R.get("champ") or {}                                       # undo an owner promotion once: the Arbiter goes back to its exit before it
    for n in OWNER_UNDO:
        h = [x for x in champ.get("history", []) if x.get("promoted") == n and x.get("owner")]
        if h and not any(x.get("undone") == n for x in champ.get("history", [])) and champ.get("prev"):
            champ["cfg"] = dict(champ["prev"]); champ.pop("prev", None); champ["since"] = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
            champ["history"].append({"at": champ["since"], "undone": n, "owner": True, "evidence": "owner, Nov 17: judge it on live results; it races as a contestant"})
            log(f"challengers: owner's promotion of {n} UNDONE; it races as a contestant again")
            return None                                                    # accounts are NOT reset: they are restored to before the promotion (referee.step)
    for n, why in OWNER_PROMOTIONS:                                    # the owner's decisions, applied once (same mechanics: 'previous' stays in the race)
        champ = R.setdefault("champ", {"cfg": dict(CHAMP)})
        if any(h.get("promoted") == n and h.get("owner") for h in champ.get("history", [])) or n not in (R.get("chal") or {}): continue
        from . import layers as LY
        if LY.is_family(n): continue                                   # a data family joins as a layer (rm/layers.py), never by swapping the odds slot
        prev = dict(champ["cfg"]); new = cfg_of(R, n)
        if new == prev: continue
        champ.update(cfg=new, prev=prev, since=time.strftime("%Y-%m-%d %H:%M", time.gmtime()))
        champ.setdefault("history", []).append({"at": champ["since"], "promoted": n, "what": R["chal"][n].get("what", n), "owner": True, "evidence": why})
        log(f"challengers: PROMOTED {n} by the owner's decision ({why})")
        _restart_accounts(R, n)
        return n
    n_ = _apply_sticky_approvals(R, log)                               # owner, Dec 12: an Approve is never lost (it used to be ignored if the card was re-raised later)
    if n_: return n_
    sc = R.get("chalScores") or {}
    from . import lanes as LN
    for n, s in sorted(sc.items(), key=lambda kv: -kv[1]["bets"]):
        if n == "champion" or not (s["ready"] and s["better"]): continue
        if not LN.promotable(n, (R.get("chal") or {}).get(n)): continue        # Dec 12: only the Arbiter lane can change the Arbiter
        from . import layers as LY
        if LY.is_family(n): (R.get("promotionHeld") or {}).pop(n, None); continue         # phase E + Dec 13: data families race as layers (layers.verdict + Holm), never as swaps through the old sequential test, whatever the odds slot holds
        if odds_slot_blocked((R.get("champ") or {}).get("cfg") or CHAMP, cfg_of(R, n)):          # Dec 12: would drop recal -> shown as held, never queued for Approve
            R.setdefault("promotionHeld", {})[n] = {"since": (R.get("promotionHeld") or {}).get(n, {}).get("since") or time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "why": ODDS_HOLD, "evidence": s}; continue
        champ = R.setdefault("champ", {"cfg": dict(CHAMP)}); prev = dict(champ["cfg"]); new = cfg_of(R, n)
        if new == prev: continue
        # OWNER APPROVAL GATE (owner, Dec 8): a contestant that earns promotion is NOT switched in automatically. It is put up for the
        # owner's decision (shown under "Needs you" on the dashboard); the owner approves by adding it to OWNER_PROMOTIONS.
        what = (R.get("chal") or {}).get(n, {}).get("what", n)
        pend = R.setdefault("promotionPending", {})
        ok_, no_ = _owner_decisions()
        if n in no_ and no_[n] >= (pend.get(n) or {}).get("since", ""):      # declined after it was put up: drop it; it is put up again only after 14 days
            R.setdefault("promotionDeclined", {})[n] = no_[n]; pend.pop(n, None); continue
        if n in (R.get("promotionDeclined") or {}) and time.time() - time.mktime(time.strptime(R["promotionDeclined"][n][:16], "%Y-%m-%d %H:%M")) < 14 * 86400: continue
        if n in ok_ and n in pend and ok_[n] >= pend[n].get("since", ""):     # the owner pressed Approve: promote it (same mechanics as before)
            from . import releases as RL                              # Dec 20: goes live at the next hourly run (window_open is always true)
            if not RL.window_open(R): RL.queue(R, n, f"promote {n}"); pend[n]["queued"] = RL.next_release(); continue
            new = {k: v for k, v in new.items() if k != "flat"}
            champ.update(cfg=new, prev=prev, since=time.strftime("%Y-%m-%d %H:%M", time.gmtime())); RL.note(R, n, f"promoted {n}")
            champ.setdefault("history", []).append({"at": champ["since"], "promoted": n, "what": what, "owner": True, "evidence": {"approvedAt": ok_[n], **s}})
            pend.pop(n, None); log(f"challengers: PROMOTED {n} with the owner's approval ({what})")
            _restart_accounts(R, n)                                                          # every shadow account restarts against the new champion (records archived)
            return n
        if n not in pend:
            pend[n] = {"since": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "what": what}
            log(f"challengers: {n} has EARNED promotion ({what}); waiting for the owner's approval")
        pend[n].update(evidence=s, checked=time.strftime("%Y-%m-%d %H:%M", time.gmtime()))
    for n in list(R.get("promotionPending") or {}):                        # no longer ahead: drop it from the queue
        s = sc.get(n) or {}
        if not (s.get("ready") and s.get("better")): R["promotionPending"].pop(n, None)
    return None

# ── automatic review (owner, Nov 30: "do what you think is best") ──────────────────────────
# Runs every hour before the accounts trade. Three rules, all on the contestant's own paper record:
#   duplicate  its whole closed history (at least 5 trades) is identical, trade for trade, to an earlier contestant's: PARK it (the first one stays)
#   stalled    no trade at all after 14 days: PARK it
#   losing     at least 10 closed trades and the account is below its start after costs: PAUSE new entries (open trades still run); unpause when it is back above its start
# Parked records go to R["parked"] first, so nothing is lost. Every action is returned for the log.
STALL_DAYS = 14; LOSS_MIN_CLOSED = 10

def park_contestant(R, chal, n, why, now_iso):
    c = chal[n]; a = c.pop("acct", None)
    if a: R.setdefault("parked", {})[f"{n}-auto-{now_iso[:10]}"] = {"parkedAt": now_iso, "why": why, "start": a.get("start"), "equity": a.get("equity", a.get("cash")), "closed": a.get("closed", [])[-60:], "open": a.get("open", [])}
    c["parked"] = why

def review(R, chal, now_t, now_iso, log=print):
    acts = []; seen = {}
    for n, c in list(chal.items()):
        if c.get("kind") != "policy" or not c.get("acct") or c.get("parked"): continue
        a = c["acct"]; cl = a.get("closed", []); op = a.get("open", [])
        if len(cl) >= 5 and all(x.get("t") is not None for x in cl):           # strict (Nov 30 fix): the WHOLE closed history must match, at least 5 trades; shared early entries are not duplicates
            sig = tuple((x.get("t"), x.get("side"), x.get("coin")) for x in cl)
            if sig in seen:
                park_contestant(R, chal, n, f"duplicate of {seen[sig]} (identical full trade history)", now_iso); acts.append(f"parked {n}: duplicate of {seen[sig]}"); continue
            seen[sig] = n
        born = a.get("bornT") or c.get("born")
        if not cl and not op and born and now_t - float(born) > STALL_DAYS * 86400:
            park_contestant(R, chal, n, f"stalled: no trade in {STALL_DAYS} days", now_iso); acts.append(f"parked {n}: stalled"); continue
        start = float(a.get("start", 500) or 500); eq = float(a.get("equity", a.get("cash", start)))
        ret = 100 * (eq / start - 1)
        if len(cl) >= LOSS_MIN_CLOSED and ret < 0 and not c.get("paused"):
            c["paused"] = f"losing: {len(cl)} closed trades, {ret:+.1f}% after costs"; acts.append(f"paused {n}: {c['paused']}")
        elif c.get("paused") and str(c["paused"]).startswith("losing") and ret >= 0:
            c.pop("paused"); acts.append(f"unpaused {n}: back above its start ({ret:+.1f}%)")
    for x in acts: log(f"review: {x}")
    return acts

def restore_list(R, chal):
    """contestants the earlier, looser duplicate rule parked (its reason starts 'duplicate of'): give them back, with their record"""
    out = []
    for n, c in chal.items():
        if str(c.get("parked", "")).startswith("duplicate of") and any(k.startswith(f"{n}-auto-") for k in (R.get("parked") or {})):
            out.append(n)
    return out
