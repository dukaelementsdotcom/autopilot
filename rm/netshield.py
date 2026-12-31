"""ONE SHARED, MATCHED SHIELD (paper only, forward only). Owner, Dec 31 2026: "those two shield fixes are great. Build both cleanly". Studies: docs_audit/studies/shield_2026-12-31 and shield2_2026-12-31.

BESIDE   it changes no lane. For every trade that The 5x Run and The 5x Run, liquid really hold it keeps two shields on paper, at the same moment, prices and costs:
  now      ten large coins in equal parts, one dollar against each dollar of the coin, a separate shield for every trade (what the lanes do)
  shared   one shield for all open trades of the pot. Each trade asks for h dollars a dollar, h = covariance / variance of 30 days of hourly returns = correlation x swing of the coin / swing of the ten, kept between 0.3 and 2; long and short trades cancel, only the change of the net amount is traded
COST     0.07% of every dollar traded in the ten; the ten coins' funding is charged to both.
SHOWN    how many dollars the shared shield is ahead or behind, and the deepest fall of the pot's result with each.
PAST     2,985 trades of 2025-26 and 4,711 of 2023-24: more profit and a smaller fall in all three periods (fall 7%, 6% and 19% smaller; +0.04% a trade), 71% of the shield trading. Not beyond doubt: the fall was smaller in 86% of the reshuffles.
FROZEN   Dec 31 2026."""
import gzip, json, os, time
import rm.inventions as I, rm.sheriff as SF
from rm.sheriff import TEN, H
FEE, LOW, HIGH, HOURS = .0007, .3, 2.0, 720; POTS = {"fivex": "The 5x Run", "fivexl": "The 5x Run, liquid"}
DIR = lambda: os.environ.get("RM_NETSHIELD_STATE", "netshield_state")

def strength(x, Y):
    """h from closes {time: price}: the coin against the equal basket of the ten"""
    t = sorted(set(x).intersection(*Y)); a = b = 0.0; n = 0
    for p, q in zip(t, t[1:]):
        if q - p != H: continue
        u = x[q] / x[p] - 1; v = sum(y[q] / y[p] - 1 for y in Y) / len(Y)
        if abs(u) < .5: a += u * v; b += v * v; n += 1
    return round(min(max(a / b, LOW), HIGH), 3) if n >= 100 and b > 0 else 1.0
def closes(c, now, ask=I.get):
    end = int(now) // H * H; R = {}
    for k in range(4):                                                                       # 200 bars an answer
        for r in ask("history-candles", symbol=c + "USDT", granularity="1H", endTime=(end - k * 200 * H) * 1000, limit=200) or []:
            if end - HOURS * H <= int(r[0]) // 1000 < end: R[int(r[0]) // 1000] = float(r[4])
    return R
def leg(): return {"q": [0.0] * len(TEN), "cash": 0.0, "traded": 0.0}
def trade(L, dollars, P):
    """buy (+) or sell (-) dollars of the ten in equal parts"""
    for i, p in enumerate(P): L["q"][i] += dollars / len(P) / p
    L["cash"] -= dollars + FEE * abs(dollars); L["traded"] += abs(dollars)
def value(L, P): return L["cash"] + sum(q * p for q, p in zip(L["q"], P))
def level(L, dollars, P):
    """bring the shared shield to a net amount, equal parts again"""
    old = [q * p for q, p in zip(L["q"], P)]; new = dollars / len(P); moved = sum(abs(new - o) for o in old); L["cash"] += sum(old) - dollars - FEE * moved; L["traded"] += moved; L["q"] = [new / p for p in P]
def fresh(now): return {"born": int(now), "paid": int(now) // H * H, "pots": {k: {"T": {}, "one": leg(), "sum": leg(), "n": 0, "peak": [None, None], "dd": [0.0, 0.0], "net": 0.0} for k in POTS}, "ats": [], "errors": {}}
def run(S, now, read, fetch=I.get, hist=closes, fund=SF.toll):
    S = json.loads(json.dumps(S)) if S else fresh(now); S["errors"] = {}; P = SF.ten(I.quotes(fetch("tickers"))); held = any(p["T"] for p in S["pots"].values()); hour = int(now) // H * H
    if hour > S["paid"]:
        try:
            if held:
                R = [fund(c, S["paid"], hour) for c in TEN]
                for p in S["pots"].values():
                    for L in (p["one"], *(q["leg"] for q in p["T"].values())): L["cash"] -= sum(q * x * r for q, x, r in zip(L["q"], P, R))
            S["paid"] = hour
        except Exception as e: S["errors"]["funding"] = type(e).__name__
    Y = None
    for k, p in S["pots"].items():
        try: X = read(k)
        except Exception as e: S["errors"][POTS[k]] = type(e).__name__; continue                       # not read: nothing opened, nothing closed
        O = X["open"]; change = False
        for t in [t for t in p["T"] if t not in O]: q = p["T"].pop(t); L = q["leg"]; level(L, 0.0, P); [p["sum"].__setitem__(a, p["sum"][a] + L[a]) for a in ("cash", "traded")]; p["n"] += 1; change = True
        for t, o in O.items():
            if t in p["T"]: continue
            try:
                if Y is None: Y = [hist(c, now) for c in TEN]
                h = strength(hist(o["c"], now), Y)
            except Exception as e: h = 1.0; S["errors"][o["c"]] = type(e).__name__
            L = leg(); trade(L, -o["s"] * o["usd"], P); p["T"][t] = {"c": o["c"], "s": o["s"], "usd": o["usd"], "h": h, "leg": L}; change = True
        if change: level(p["one"], -sum(q["s"] * q["usd"] * q["h"] for q in p["T"].values()), P)
        a = p["sum"]["cash"] + sum(value(q["leg"], P) for q in p["T"].values()); b = value(p["one"], P); p["now"], p["one$"] = round(a, 2), round(b, 2); base = X["net"]
        for i, v in enumerate((base, base - a + b)): p["peak"][i] = v if p["peak"][i] is None else max(p["peak"][i], v); p["dd"][i] = round(max(p["dd"][i], p["peak"][i] - v), 2)
    S["ats"] = [t for t in S["ats"] if t > now - 86400] + [int(now)]; return S
def view(S):
    return {"at": S["ats"][-1] if S["ats"] else S["born"], "born": S["born"], "errors": S["errors"], "pots": {k: {"now": p.get("now", 0.0), "one": p.get("one$", 0.0), "ahead": round(p.get("one$", 0.0) - p.get("now", 0.0), 2), "n": p["n"], "dd": p["dd"], "less": round(100 * p["one"]["traded"] / t) if (t := p["sum"]["traded"] + sum(q["leg"]["traded"] for q in p["T"].values())) else None,
            "open": [[q["c"], q["s"], q["usd"], q["h"]] for q in p["T"].values()], "held": round(sum(abs(q * 1.0) for q in [sum(-q["s"] * q["usd"] * q["h"] for q in p["T"].values())]), 2), "gross": round(sum(q["usd"] for q in p["T"].values()), 2)} for k, p in S["pots"].items()}}
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    V = I.look("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/netshield/live.json")
    if V.get("at") and V["at"] >= ((R.get("netshield") or {}).get("at") or 0): R["netshield"] = V
    log(f"the shared shield: last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago")
def health(R, now=None):
    now = now or time.time(); V = R.get("netshield") or {}
    if not V.get("at"): return False, "it has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago; " + ", ".join(f"{POTS[k]}: {'+' if p['ahead'] >= 0 else '-'}${abs(p['ahead']):,.2f} against separate shields" for k, p in V["pots"].items())
def pot(k, X):
    """what this book needs from a pot's own record: its open trades and its result since birth"""
    from rm import fivex as F
    done = sum(r["end"] - (r.get("start") or F.START) for r in X["runs"]); return {"open": X["open"], "net": round(done + F.worth(X) - (X.get("start") or F.START), 2)}
def main():
    from rm.team import branch_json
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S = run(S, time.time(), lambda k: pot(k, branch_json(k, "state.json.gz")))
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print("the shared shield:", {k: (x["ahead"], len(x["open"])) for k, x in V["pots"].items()}, V["errors"] or "")
if __name__ == "__main__": main()
