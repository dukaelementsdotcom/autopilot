"""THE FAST READER of the squeeze engine (paper only). It reads the same live tape as the accounts, changes none of them, and gives a verdict as soon as the evidence allows.
Rules fixed Dec 23 2026, before any account had been judged.

WHY IT MAY BE READ EVERY 5 MINUTES. Every test here is a bettor who starts with 1 and, before each 5-minute step, stakes a fixed share of what he has on the claim. If the claim is false the
bets are at best fair, and by Ville's inequality the chance that he EVER multiplies his money by T is at most 1 / T, however often one looks. His money is the evidence (an "e-value").
Several stake sizes run side by side and the average counts (a mixture bet), so no size has to be guessed. Trades that overlap or move together all sit in the same 5-minute step and are
ONE bet: a wave of 20 signals is one piece of evidence, not 20. No normal curve and no minimum sample are assumed. "False claim" = at no moment an expected gain; an edge that
existed only for a while can still pass honestly, hence the floors below.

STEP 1, FAMILY FIRST: does the ENTRY pick better than chance? 7 families (Impulse, Hawkes, Cool, Kyle, Fuel, Ising, Spring), base rule only, long and short together.
  Every signal is followed on paper outside the accounts (no slot limit), against 3 other coins drawn by lot at the SAME moment on the same side. One exit-free number per signal: the
  move over the next 4 hours, stopped early at 2 x the coin's hourly volatility in either direction, on the signal's coin minus the average of the drawn coins, before costs. The 3 exits
  and 15x / 20x do not appear at all, and a market that simply falls gives shorts no credit.
STEP 2, MONEY: the same bet on each base account's own profit after all costs. 20x and 15x are the same trades, so they are one test. The family's money evidence is the average over its
  base accounts (4 triggers x 3 exits for Impulse, 2 x 3 for the others); only when that passes is it asked WHICH account earns it (closed testing: an account must hold up in every
  group of its family that contains it). The number of exits therefore costs nothing at the family's door.
PASS  = step 1 AND step 2 for that account, each at evidence >= 7 / 1.25% = 560 (generation 2: 80), and the family has 30 signals on 5 separate days, the account 10 closed trades.
  -> the same Needs-you card as the 30/60/90 exam. Both must hold, so requiring both costs no extra error.
THE 5% BUDGET is shared: 2.5% for this reader, 2.5% for the 30/60/90 exam (it had 5% to itself; cut in half before its first look). Since Dec 30 each half is halved again: 1.25% for the seven
  families of week 1 (evidence needed 560 instead of 280), 1.25% for generation 2, which is one single family (evidence needed 80). The split is a fixed half, not chosen by any result.
  Families closed after week 1 (Fuel, Spring) follow no new signal but still count among the seven. The chance that ANY worthless account ever gets a
  card, by either road, stays at 5% or less. Challengers, combos, router and chair arms are not in the fast lane: more candidates would slow the seven families down.
LOSING = the opposite bet on an account (that it loses) reaches 20: at most 1 chance in 20 for an account that does not lose. It is only a mark on the page; the account keeps running, and
  only the 30/60/90 exam retires. Every account gets this mark.
STAKE SIZE. Results are counted in units of each trade's own stop distance. A step's stake is divided by the most the open trades can lose from where they stand (their distance to the stops;
for the drawn coins, to their upper limits), known before the step begins. So a bet can never lose more than it staked, whatever the coin's temper.
Costs are booked so that a bet can never run ahead of the truth: at the start for the claim "it earns", at the end for the claim "it loses"."""
import time, zlib, numpy as np
from . import config as C, impulse as I
from .impulse import ARMS, SHAPES, CORE, H

ALPHA, LOSE_NEED = 0.0125, 20.0                          # Dec 30: half of it went to generation 2, see the budget above
FAMILIES = ("Impulse", "Hawkes", "Cool", "Kyle", "Fuel", "Ising", "Spring"); NEED = len(FAMILIES) / ALPHA
G2, NEED2 = "Gen2", 1 / ALPHA; ALL = FAMILIES + (G2,)       # generation 2 is ONE family with its own 1.25%, so it needs 80 where the seven old ones need 560
need = lambda f: NEED2 if f == G2 else NEED
STAKES = (0.05, 0.1, 0.2, 0.4, 0.7)                     # part of the bettor's money that is lost if EVERY open trade runs to its worst exit before the next step
DRAWS, FLOOR_N, FLOOR_DAYS, FLOOR_TRADES = 3, 30, 5, 10
PROBE_VOL, PROBE_LO, PROBE_HI, PROBE_HOLD = 2.0, 0.004, 0.06, 4 * H
EXTRA = C.FEE_TAKER - C.FEE_MAKER + 0.0002              # a stop costs this (+ half the spread) more than a target

def family(trigger):
    if trigger in I.LIQ_TRIGGERS: return "Impulse"
    if trigger in I.GEN2: return G2
    f = trigger.split("_")[0].capitalize(); return f if trigger in I.PHYSICS else None

CORE_ARMS = {f: [a for a, x in ARMS.items() if family(x["trigger"]) == f and x["variant"] == "BASE" and not x["combo"] and (x["shape"] in CORE or f == G2)] for f in ALL}

def bet(w, x, sign=1.0):
    """one step of every stake; x = result / the most that could be lost, so x >= -1 (a price gap can pass a stop: then the stake is gone, never more)"""
    return [v * max(0.0, 1.0 + sign * s * x) for v, s in zip(w, STAKES)]
evidence = lambda w: float(np.mean(w))

def prepare(S, now):
    Z = S.setdefault("fast", {"born": int(now)}); Z.setdefault("groups", {}); Z.setdefault("probes", []); Z.setdefault("passed", {}); Z.setdefault("losing", {}); fam, arms = Z.setdefault("fam", {}), Z.setdefault("arms", {})
    for f in ALL: fam.setdefault(f, {"w": [1.0] * len(STAKES), "top": 1.0, "n": 0, "days": [], "long": 0, "score": 0.0, "done": 0, "D": 0.0})
    for a in ARMS: arms.setdefault(a, {"w": [1.0] * len(STAKES), "lo": [1.0] * len(STAKES), "D": 0.0, "Dl": 0.0})
    return Z

# ── step 1: signals against coins drawn by lot ───────────────────────────────────────────────────────
def follow(S, order, now, quote_of, sig_of):
    """starts one signal's shadow trades: its own coin and 3 drawn ones, from the live middle price"""
    f = family(order["trigger"])
    if not f or f in I.DEAD_FAMILIES or order["variant"] != "BASE": return False
    Z = prepare(S, now); usable = lambda c: c in quote_of and not quote_of[c][2] and sig_of(c) is not None
    pool = sorted(c for c in quote_of if c != order["coin"] and usable(c))
    if not usable(order["coin"]) or len(pool) < 10: return False
    drawn = np.random.default_rng(zlib.crc32(f"{order['trigger']}{order['coin']}{order['te']}".encode())).choice(pool, DRAWS, replace=False)       # the lot depends on the signal's name only, never on a price
    sd = I.TRIGGERS[order["trigger"]]; gid = str(order["sid"]); Z["groups"][gid] = {"f": f, "v": 0.0, "done": 0.0, "pct": 0.0, "left": 0}
    for c, wt in [(order["coin"], 1.0)] + [(str(c), -1 / DRAWS) for c in drawn]:
        mid, _, _, sym = quote_of[c]; b = round(float(np.clip(PROBE_VOL * sig_of(c), PROBE_LO, PROBE_HI)), 5); Z["groups"][gid]["left"] += 1
        Z["probes"].append({"g": gid, "w": wt, "exit": {"tp": b}, "coin": c, "sym": sym, "sd": sd, "t": int(now), "entry": mid, "b": b, "lock": -b, "armed": False, "best": 0.0, "mae": 0.0, "mfe": 0.0, "tMae": 0, "next": int(now // 60 + 1) * 60, "end": int(now) + PROBE_HOLD, "mark": mid})
    F = Z["fam"][f]; F["n"] += 1; F["long"] += sd > 0; day = int(now // 86400)
    if day not in F["days"]: F["days"].append(day)
    return True

def replay(S, M, now, walk):
    """moves the shadow trades along the new 1-minute bars, with the accounts' own exit rules"""
    Z = prepare(S, now); keep = []
    for p in Z["probes"]:
        m = M.get(p["coin"]); x = walk(p, m) if m is not None else None
        if x is None and now - p["end"] > 6 * H: x = (p["mark"], p["next"], "time, no data")
        if x: g = Z["groups"][p["g"]]; q = p["w"] * p["sd"] * (x[0] / p["entry"] - 1); g["done"] += q / p["b"]; g["pct"] += q; g["left"] -= 1
        else: keep.append(p)
    Z["probes"] = keep

def _families(Z):
    """one bet per family for this 5-minute step: the change of (signal - drawn coins) of every signal that was open when the step began"""
    val = {k: g["done"] for k, g in Z["groups"].items()}; worst = {f: [0.0, 0] for f in ALL}
    for p in Z["probes"]:
        r = p["sd"] * (p["mark"] / p["entry"] - 1); val[p["g"]] += p["w"] * r / p["b"]; f = Z["groups"][p["g"]]["f"]
        worst[f][0] += p["w"] * max(r - p["lock"], 0) / p["b"] if p["w"] > 0 else -p["w"] * max(p["b"] - r, 0) / p["b"]
    ch = {f: 0.0 for f in ALL}
    for k, g in list(Z["groups"].items()):
        ch[g["f"]] += val[k] - g["v"]; g["v"] = val[k]; worst[g["f"]][1] += g["left"] > 0
        if g["left"] == 0: F = Z["fam"][g["f"]]; F["done"] += 1; F["score"] += g["pct"]; Z["groups"].pop(k)
    for f in ALL:
        F = Z["fam"][f]
        if ch[f] and F["D"] > 0: F["w"] = bet(F["w"], ch[f] / F["D"]); F["top"] = max(F["top"], evidence(F["w"]))
        F["D"] = max(worst[f])                                                         # the stake of the NEXT step is set now, before anything of it is known

# ── step 2: each account's own money ─────────────────────────────────────────────────────────────────
def booked(S, p, r):
    """called when an account closes a trade with net result r: what this last step added, on both ledgers, in units of the trade's risk"""
    Z = S.get("fast")
    if Z and "fv" in p: Z.setdefault("buf", []).append([p["arm"], (r - p["fv"]) / p["fb"], (r - p["fl"]) / p["fb"]])

def _accounts(S, Z):
    """fv = the trade's value with its costs taken at the start, fl = with its costs taken at the end"""
    up = {}
    def row(a): return up.setdefault(a, {"x": 0.0, "xl": 0.0, "cost": 0.0, "n": 0, "loss": 0.0, "gain": 0.0})
    for a, x, xl in Z.pop("buf", []): q = row(a); q["x"] += x; q["xl"] += xl
    for p in S["open"]:
        q = row(p["arm"]); g = p["sd"] * (p["mark"] / p["entry"] - 1); fee = C.FEE_TAKER + C.FEE_MAKER; v, vl = g - fee, g + p["half"] + 0.0002
        if "fv" not in p: p["fb"] = p["stop"] + fee + EXTRA + p["half"]; p["fv"] = v; p["fl"] = vl; q["cost"] += (fee + p["half"] + 0.0002) / p["fb"]     # from the middle price: spread, delay, fees
        else: q["x"] += (v - p["fv"]) / p["fb"]; q["xl"] += (vl - p["fl"]) / p["fb"]; p["fv"], p["fl"] = v, vl
        q["n"] += 1; q["loss"] += max(g - p["lock"] + EXTRA + p["half"], 0) / p["fb"]; q["gain"] += max(SHAPES[ARMS[p["arm"]]["shape"]]["tp"] - g, 0) / p["fb"]
    for a, x in Z["arms"].items():
        q = up.get(a)
        if not q: x["D"] = x["Dl"] = 0.0; continue
        if q["x"] and x["D"] > 0: x["w"] = bet(x["w"], q["x"] / x["D"])
        if q["xl"] and x["Dl"] > 0: x["lo"] = bet(x["lo"], q["xl"] / x["Dl"], -1.0)
        x["D"], x["Dl"] = max(q["loss"], q["n"]), max(q["gain"], q["n"])
        if q["cost"]: x["w"] = bet(x["w"], -q["cost"] / x["D"])                            # a new trade starts by paying

def closed(e, a):
    """evidence for account a that survives every group of its family: the smallest average over groups that contain it"""
    o = np.sort([v for k, v in e.items() if k != a]); return float(min((e[a] + c) / (k + 1) for k, c in enumerate(np.r_[0.0, np.cumsum(o)])))

def update(S, now, log=print):
    """after every 5-minute run (accounts settled, entered and marked): place the step's bets, then look for verdicts. Returns the new ones"""
    Z = prepare(S, now); _families(Z); _accounts(S, Z); new = []
    for f in ALL:
        F = Z["fam"][f]; e = {a: evidence(Z["arms"][a]["w"]) for a in CORE_ARMS[f]}; F["money"] = float(np.mean(list(e.values())))
        if F["top"] >= need(f) and "skill" not in F: F["skill"] = int(now); log(f"fast reader: {f} entries beat coins drawn by lot")
        if "skill" not in F or F["n"] < FLOOR_N or len(F["days"]) < FLOOR_DAYS: continue
        for a in CORE_ARMS[f]:
            A = S["arms"][a]; k = closed(e, a)
            if a in Z["passed"] or k < need(f) or A["n"] < FLOOR_TRADES: continue
            g = {L: x["logg"] for L, x in A["lev"].items()}; good = [L for L in g if g[L] > 0]
            if A["sumR"] <= 0 or not good: continue
            Z["passed"][a] = {"at": int(now), "n": A["n"], "mean": round(100 * A["sumR"] / A["n"], 3), "p": round(ALPHA * need(f) / k, 5), "weeks": len(A["weeks"]), "lev": max(good, key=lambda L: g[L]),
                              "growth": {L: round(float(np.exp(min(v, 30))), 2) for L, v in g.items()}, "fall": {L: round(A["lev"][L]["dd"] * 100, 1) for L in g}, "by": "the fast reader"}
            new.append(a); log(f"fast reader: {a} PASSED")
    for a, x in Z["arms"].items():
        if a not in Z["losing"] and evidence(x["lo"]) >= LOSE_NEED and S["arms"][a]["n"] >= FLOOR_TRADES and S["arms"][a]["sumR"] < 0:
            Z["losing"][a] = {"at": int(now), "n": S["arms"][a]["n"], "mean": round(100 * S["arms"][a]["sumR"] / S["arms"][a]["n"], 3)}; new.append(a); log(f"fast reader: {a} is losing")
    return new

def view(S):
    Z = S.get("fast") or {}
    if not Z.get("fam"): return None
    way = lambda e, f: round(100 * float(np.clip(np.log(max(e, 1e-9)) / np.log(need(f)), 0, 1)))
    rows = []
    for f in (G2,) + FAMILIES:
        F = Z["fam"][f]; m = F.get("money", 1.0); ok = [a for a in CORE_ARMS[f] if a in Z["passed"]]
        rows.append({"family": f, "n": F["n"], "long": F["long"], "days": len(F["days"]), "open": sum(g["f"] == f for g in Z["groups"].values()), "edge": round(100 * F["score"] / F["done"], 3) if F["done"] else None,
                     "skill": round(evidence(F["w"]), 2), "skillWay": 100 if "skill" in F else way(evidence(F["w"]), f), "money": round(m, 2), "moneyWay": way(m, f), "need": round(need(f)), "closed": f in I.DEAD_FAMILIES, "passed": ok, "accounts": len(CORE_ARMS[f])})
    return {"born": Z["born"], "need": round(NEED), "rows": rows, "passed": Z["passed"], "losing": Z["losing"], "floor": [FLOOR_N, FLOOR_DAYS, FLOOR_TRADES]}
