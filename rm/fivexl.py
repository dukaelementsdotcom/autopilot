"""THE 5X RUN, LIQUID (paper only, forward only). Owner, Dec 30 2026: "fed by The Draft, liquid (plus Surest First), and encode our 2x Vault Sweep / 3x Roll-Forward rule". Study: docs_audit/studies/liquid_2026-12-30. The 5x Run (rm/fivex.py) is not changed.

SAME       the goal rule for the size, 30 days, twelve places, one a coin, 90% margin at most, 20x at most and never more than Bitget allows, the real maintenance margin as the end of the pot.
LADDER     (owner, Dec 31, before the first sprint had ended; it replaces "2x to the Vault, 3x rolls on") steps of $500: a sprint starts with START and wants 5 x START. Reached: the next one starts with START + $500, everything above that is taken out
           (500 -> 2,500: 1,500 out, 1,000 stays; 1,000 -> 5,000: 3,500 out, 1,500 stays; ...). Bust, or 30 days over: back to $500; what is above it is taken out, what is missing comes from the money taken out before, else it is new money and counted as "put in".
           Past replay, same trades (ladder.py): middle +$18,274 against +$9,624 for the Vault rule; with half the edge +$8,213 against +$1,564.
FILL       every trade pays the walked price of Bitget's book for ITS size, in and out; an order never moves the price more than 0.5% on average, else it is made smaller.
           Trades of the Draft, liquid count from the hour itself: both orders go out in the same second. Surest First's trades are entered when this lane first sees them, like in the original.
FROZEN     Dec 30 2026; a changed rule = a new name."""
import gzip, json, os, time
import rm.fivex as F, rm.inventions as I, rm.liquid as LQ
from rm.sheriff import hm
DAY, FLOOR, UP, STEP, MAXWALK = 86400, 500.0, 5.0, 500.0, .005; LANES = {"sheriff": "Surest First", "liquid": "The Draft, liquid"}
PAST = {"runs": 333, "hit": 33, "gone": 24, "mid": 2.05}
DIR = lambda: os.environ.get("RM_FIVEXL_STATE", "fivexl_state")

def cost(curve, usd):
    """the walked price for `usd`, between the measured sizes; None when the book did not hold that much"""
    P = [(u, w) for u, w in curve if w is not None]
    if not P: return None
    if usd <= P[0][0]: return P[0][1]
    for (a, x), (b, y) in zip(P, P[1:]):
        if usd <= b: return x + (y - x) * (usd - a) / (b - a)
    return None
def most(curve):
    """the largest order whose walked price is 0.5% or less"""
    best = 0.0
    for u in range(100, int(curve[-1][0]) + 1, 100):
        w = cost(curve, u)
        if w is None or w > MAXWALK: break
        best = float(u)
    return best
def size(v, start, used, left, T):
    """the original's rule for a pot that started with `start`: dollars of coin, leverage, maintenance"""
    if v <= 0 or not T: return 0.0, F.LEV, 0.0
    goal = start * UP; w = min(max(v / goal, 1e-6), 1 - 1e-9); x = F.MULT * goal * F.N.pdf(F.N.inv_cdf(w)) / max(left, 1 / 60) ** .5 / F.K; room = max(0.0, F.CAP * v - used)
    x, l, m = max((min(x, end, room / (1 / l + 1 / F.LEV)), l, m) for end, l, m in T if l > 0); return (x, l, m) if x > .005 * v else (0.0, F.LEV, 0.0)
def fresh(now): return {"born": int(now), "last": int(now), "start": FLOOR, "cash": FLOOR, "vault": 0.0, "paid": FLOOR, "t0": None, "open": {}, "done": [], "n": 0, "won": 0, "low": FLOOR, "runs": [], "log": [], "missed": 0, "ats": [], "errors": {}, "curve": []}
def end(S, now, how):
    v = 0.0 if how == "gone" else max(F.worth(S) - F.EARLY * F.coins(S), 0.0); a = S["start"]; swept = 0.0
    nxt = a + STEP if how == "goal" else min(round(v, 2), FLOOR); swept = round(max(0.0, v - nxt), 2); S["vault"] = round(S["vault"] + swept, 2)
    need = round(max(0.0, FLOOR - nxt), 2); back = min(need, S["vault"]); S["vault"] = round(S["vault"] - back, 2); new = round(need - back, 2); S["paid"] = round(S["paid"] + new, 2); nxt = round(nxt + need, 2)
    S["runs"] = (S["runs"] + [{"from": S["t0"], "to": int(now), "start": a, "end": round(v, 2), "x": round(v / a, 2), "how": how, "n": S["n"], "won": S["won"], "swept": swept, "back": back, "new": new, "next": nxt}])[-200:]
    F.say(S, now, f"SPRINT {len(S['runs'])} ENDED: " + (f"5x REACHED, ${a:,.0f} became ${v:,.0f}" if how == "goal" else f"30 days over, ${a:,.0f} is ${v:,.0f}" if how == "time" else f"BUST, ${a:,.0f} lost") + (f"; ${swept:,.0f} taken out" if swept else "") + (f"; ${back:,.0f} put back from the money taken out" if back else "") + (f"; ${new:,.0f} new money" if new else "") + f"; next sprint starts with ${nxt:,.0f}")
    S.update(start=nxt, cash=nxt, t0=None, open={}, n=0, won=0, low=nxt, curve=[])
def check(S, now):
    if S["t0"] is None: return False
    v, g = F.worth(S), F.coins(S); S["low"] = round(min(S["low"], v), 2)
    how = "gone" if v <= max(F.keep(S), .01 * S["start"]) else "goal" if v - F.EARLY * g >= S["start"] * UP else "time" if now - S["t0"] >= F.DAYS * DAY else None
    if how: end(S, now, how)
    return bool(how)
def trades(L):
    T = F.trades({"sheriff": L.get("sheriff"), "draft": L.get("liquid")}); out = {}
    for k, x in T.items():
        if x["l"] == "draft": k, x = "liquid" + k[5:], {**x, "l": "liquid", "walk": ((L.get("liquid") or {}).get("curves") or {}).get(f"{x['c']}|{x['at']}")}
        out[k] = x
    return out
def run(S, now, sheriff, liquid, ask=F.tiers, book=LQ.depth, prices=None):
    S = json.loads(json.dumps(S)) if S else fresh(now); S["errors"] = {}; L = {}
    for l, fn in (("sheriff", sheriff), ("liquid", liquid)):
        try: L[l] = fn()
        except Exception as e: L[l] = None; S["errors"][LANES[l]] = type(e).__name__
    T = trades(L); F.same(S, T)
    for k, p in S["open"].items():
        if k in T: p["r"], p["gone"] = T[k]["r"] - p["base"] - p["slip"], 0
        elif L[p["l"]]: p["gone"] = p.get("gone", 0) + 1
    for k, p in sorted(S["open"].items(), key=lambda q: (T.get(q[0]) or {}).get("x") or 9e12):
        if k in T and T[k]["x"]: F.book(S, k, p, T[k]["r"] - p["base"] - p["slip"], T[k]["x"])
        elif p.get("gone", 0) >= 6: F.book(S, k, p, p["r"], now)
    over = check(S, now); done = set(S["done"])
    for k in sorted((k for k, x in T.items() if x["at"] >= S["born"] and k not in done and k not in S["open"]), key=lambda k: (T[k]["at"], -T[k]["sure"])):
        x = T[k]; S["done"] = (S["done"] + [k])[-4000:]; c = x["c"]
        if over: continue
        if now - x["at"] > F.SEEN: S["missed"] += 1; F.say(S, now, f"{c}: seen too late, left out"); continue
        if any(p["c"] == c for p in S["open"].values()) or len(S["open"]) >= F.PLACES: continue
        base = 0.0 if x["x"] or x["l"] == "liquid" else F.joined(x, prices, S)
        if base is None: S["done"].pop(); continue
        v = F.worth(S); left = 1.0 if S["t0"] is None else 1 - (x["at"] - S["t0"]) / (F.DAYS * DAY)
        try: lim = ask(c)
        except Exception as e: S["errors"]["limits"] = type(e).__name__; S["missed"] += 1; F.say(S, now, f"{c}: Bitget did not say what leverage it allows, left out"); continue
        W = x.get("walk")
        if not W:
            try: B = book(c); W = [[u, LQ.walk(B, x["s"], u)] for u in LQ.SIZES]
            except Exception as e: S["errors"]["book"] = type(e).__name__; S["missed"] += 1; F.say(S, now, f"{c}: no order book, left out"); continue
        usd, lev, mm = size(v, S["start"], F.used(S), left, lim); usd = round(min(usd, most(W)), 2)
        if usd <= .005 * v: F.say(S, now, f"{c}: no margin left for it or its book is too thin, left out"); continue
        slip = round(2 * max(0.0, cost(W, usd) - cost(W, 200)), 6)                                # its lane has already paid the price of a small order, in and out
        if S["t0"] is None: S["t0"] = x["at"]; F.say(S, x["at"], f"SPRINT {len(S['runs']) + 1} starts: ${S['start']:,.0f}, goal ${S['start'] * UP:,.0f} by {hm(S['t0'] + F.DAYS * DAY)} UTC")
        p = {"l": x["l"], "c": c, "s": x["s"], "at": x["at"], "usd": usd, "lev": lev, "keep": mm, "base": 0.0, "slip": slip, "r": -F.OPENCOST - slip}; S["open"][k] = p; F.say(S, now, f"{'bought' if x['s'] > 0 else 'shorted'} ${usd:,.0f} of {c} with its shield ({LANES[x['l']]}), {100 * slip:.2f}% for its size")
        if x["x"]: F.book(S, k, p, x["r"] - slip, x["x"])
        elif x["l"] == "liquid": p["r"] = x["r"] - slip                                            # sent in the same second as its lane's own order
        else: p["base"], p["seen"] = base, int(now)
    check(S, now); S["last"] = int(now)
    if S["t0"] and (not S["curve"] or now - S["curve"][-1][0] >= 6 * 3600): S["curve"] = (S["curve"] + [[int(now), round(F.worth(S), 2)]])[-130:]
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S
def view(S):
    v = F.worth(S); at = S["ats"][-1] if S["ats"] else S["born"]; tot = v + S["vault"]
    return {"at": at, "born": S["born"], "runs24": len(S["ats"]), "errors": S["errors"], "pot": round(v, 2), "x": round(v / S["start"], 2), "start": S["start"], "goal": round(S["start"] * UP, 2), "vault": S["vault"], "paid": S["paid"], "total": round(tot, 2), "net": round(tot - S["paid"], 2), "t0": S["t0"], "until": S["t0"] + F.DAYS * DAY if S["t0"] else None, "n": S["n"], "won": S["won"], "low": S["low"],
            "margin": round(100 * F.used(S) / v) if v > 0 else 0, "open": [{"c": p["c"], "s": p["s"], "k": p["l"], "at": p["at"], "off": round(p["base"] + p["slip"], 6), "l": LANES[p["l"]], "usd": p["usd"], "lev": p["lev"], "r": round(100 * p["r"], 2), "gain": round(p["usd"] * p["r"], 2)} for p in S["open"].values()], "runs": S["runs"][-12:][::-1], "hit": sum(r["how"] == "goal" for r in S["runs"]), "bust": sum(r["how"] == "gone" for r in S["runs"]), "all": len(S["runs"]), "log": S["log"][:15], "missed": S["missed"], "past": PAST, "curve": S["curve"]}
RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/fivexl/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    V = I.look(RAW)
    if V.get("at") and V["at"] >= ((R.get("fivexl") or {}).get("at") or 0): R["fivexl"] = V
    log(f"the 5x run, liquid: last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, pot ${V.get('pot')}, taken out ${V.get('vault')}")
def health(R, now=None):
    now = now or time.time(); V = R.get("fivexl") or {}
    if not V.get("at"): return False, "the lane has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, pot ${V['pot']:,.0f}, taken out ${V['vault']:,.0f}, put in ${V['paid']:,.0f}, {V['all']} sprints finished, {V['hit']} reached 5x"
def main():
    from rm.team import branch_json
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S = run(S, time.time(), lambda: branch_json("sheriff", "state.json.gz"), lambda: branch_json("liquid", "state.json.gz"), prices=lambda: I.quotes(I.get("tickers")))
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"the 5x run, liquid: pot ${V['pot']}, taken out ${V['vault']}, {len(V['open'])} open, {V['n']} closed" + (f"; {V['errors']}" if V["errors"] else ""))
if __name__ == "__main__": main()
