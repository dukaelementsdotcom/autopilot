"""THE RATCHET (Dec 30 2026, owner: "a concrete profit-sweep and regime-brake rule ready for any future 30% x 15x-20x runner so it never gives back 77% from peak"). Study: docs_audit/studies/ratchet_2026-12-30.
A pure calculator: it opens nothing, reads nothing and is wired to no lane. A new runner calls size() before a trade, shadow() for EVERY signal's result, book() for its own results, and stores the returned state.
SWEEP  a runner with a goal (5x) banks EVERYTHING at the goal and nothing before (banking early almost removes the chance of getting there); a runner without a goal banks half of the pot each time the pot doubles what it (re)started from
BRAKE  every signal is followed on paper ("shadow"); real size only while the last 20 shadows together grew; the first 20 trades of a runner at half size
FLOOR  a trade is refused, and the run ends, if losing its whole margin (and that of every open trade) could leave pot + bank below half of their highest value. True only with ISOLATED margin.
It cannot turn a losing edge into a winning one: it limits what a dead edge can cost."""
import math
SHARE, SWEEP, BANK, N, FLOOR = .30, 2.0, .5, 20, .5

def new(stake, goal=None): return {"pot": float(stake), "bank": 0.0, "base": float(stake), "top": float(stake), "goal": goal, "sh": [], "n": 0, "over": None, "log": []}
def total(S): return S["pot"] + S["bank"]
def shadow(S, r, share=SHARE):
    """r = result of a signal on its margin after costs (0.2 = +20%), taken or not; only results that are already known"""
    S["sh"] = (S["sh"] + [math.log1p(share * max(r, -1.0))])[-N:]; return S
def brake(S): return None if len(S["sh"]) < N else sum(S["sh"]) <= 0
def size(S, share=SHARE, at_risk=0.0):
    """(margin in dollars, why). at_risk = margin of the trades still open"""
    if S["over"]: return 0.0, S["over"]
    b = brake(S)
    if b: return 0.0, f"brake: the last {N} signals together lost"
    m = S["pot"] * share * (.5 if b is None else 1.0)
    if total(S) - m - at_risk < FLOOR * S["top"]:
        if at_risk: return 0.0, "floor: waiting for the open trades"
        S.update(bank=total(S), pot=0.0, over="the run ended at its floor; everything is banked"); return 0.0, S["over"]
    return round(m, 6), "ok"
def book(S, margin, r):
    """one own trade closed: r = result on its margin, never below -100% (isolated)"""
    S["pot"] = max(0.0, S["pot"] + margin * max(r, -1.0)); S["n"] += 1; S["top"] = max(S["top"], total(S))
    if S["goal"] and total(S) >= S["goal"]: S.update(bank=total(S), pot=0.0, over="goal reached; everything is banked"); return S
    if not S["goal"] and S["pot"] >= SWEEP * S["base"]: x = S["pot"] * BANK; S["bank"] += x; S["pot"] -= x; S["base"] = S["pot"]; S["log"] = (S["log"] + [round(x, 2)])[-50:]
    return S
