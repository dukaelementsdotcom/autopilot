"""THE 5X RUN (paper only, forward only): one pot of $500 tries to become $2,500 within 30 days. Owner, Dec 28 2026: "Our goal is to 5x". Study: docs_audit/studies/fivex_2026-12-28. Own job, own branch ("fivex").

RUN     The clock starts with the first trade. A run ends at 5x (banked), after 30 days, or when the pot is gone; the next one starts with $500 again.
TRADES  the violent-move trades of Surest First and every trade of the Draft, as their lanes really open and close them (fills, fees, tolls and shield are theirs). One a coin, twelve at most.
SIZE    the rule that makes the chance of reaching a goal before a deadline as large as possible (Browne 1999): dollars of coin = 1.5 x goal x phi(PHI^-1(pot / goal)) / sqrt(share of the 30 days left) / 1.24.
        1.24 = how far one dollar in every trade swings in a month (2023-24). Set when a trade opens, not changed afterwards.
LIMITS  the leverage Bitget really allows for that coin at that size, never above 20x; the shield at 20x; together at most 90% of the pot as margin. The pot is gone when it falls to the maintenance margin Bitget really asks
        for its open legs (small coins 2 to 5%). A trade is entered at the price of the moment this lane first sees it, not at its own lane's earlier fill. Closing early at 5x or at the deadline costs 0.2% of the coin legs.
REVIEW  (independent, Dec 28, before the first trade): arithmetic right, but too rosy. Expect live about 25% of the runs to reach 5x (12 to 40%) and about 55% to lose nearly everything (40 to 70%). The three limits above come from it.
PAST    333 runs started in 2025 to October 2026, hourly prices: 45% reached 5x, 32% ended under 0.2x, the middle one at 2.8x. With half the edge 28% and 52%; with none 11% and 68%.
FROZEN  Dec 28 2026; a changed rule = a new name. It says nothing about real money: that needs a review and the owner's yes."""
import gzip, json, os, time
import rm.inventions as I
from statistics import NormalDist
from rm.sheriff import hm, FEE, TEN, shield

DAY, START, GOAL, DAYS, K, MULT, CAP, LEV, PLACES, EARLY, KEEP = 86400, 500.0, 5.0, 30, 1.24, 1.5, .90, 20, 12, .002, .006
OPENCOST, SEEN = 4 * FEE + .0002, 40 * 60; N = NormalDist(); LANES = {"sheriff": "Surest First", "draft": "The Draft"}
PAST = {"runs": 333, "hit": 45, "gone": 32, "mid": 2.8, "half": 28, "live": 25, "liveGone": 55}
DIR = lambda: os.environ.get("RM_FIVEX_STATE", "fivex_state")

def tiers(c, ask=I.get):
    """[up to so many dollars, leverage allowed, maintenance share] as Bitget publishes them for a coin"""
    return sorted([I.f_(x["endUnit"]), min(I.f_(x["leverage"]), LEV), I.f_(x["keepMarginRate"])] for x in ask("query-position-lever", symbol=c + "USDT") or [])
def size(v, used, left, T):
    """(dollars of coin, their leverage, their maintenance); the shield is as large again. v = the pot now, used = margin in use, left = share of the 30 days, T = the coin's tiers"""
    if v <= 0 or not T: return 0.0, LEV, 0.0
    goal = START * GOAL; w = min(max(v / goal, 1e-6), 1 - 1e-9); x = MULT * goal * N.pdf(N.inv_cdf(w)) / max(left, 1 / 60) ** .5 / K
    room = max(0.0, CAP * v - used); x, l, m = max((min(x, end, room / (1 / l + 1 / LEV)), l, m) for end, l, m in T if l > 0); return (x, l, m) if x > .005 * v else (0.0, LEV, 0.0)
def fresh(now): return {"born": int(now), "last": int(now), "cash": START, "t0": None, "open": {}, "done": [], "n": 0, "won": 0, "low": START, "runs": [], "log": [], "missed": 0, "ats": [], "errors": {}, "curve": []}
def worth(S): return S["cash"] + sum(p["usd"] * p["r"] for p in S["open"].values())
def coins(S): return sum(p["usd"] for p in S["open"].values())
def used(S): return sum(p["usd"] * (1 / p["lev"] + 1 / LEV) for p in S["open"].values())
def keep(S): return sum(p["usd"] * (p["keep"] + KEEP) for p in S["open"].values())                 # KEEP = maintenance of the large coins in the shield
def say(S, now, text): S["log"] = ([{"t": int(now), "text": text}] + S["log"])[:40]
def end(S, now, how):
    v = 0.0 if how == "gone" else max(worth(S) - EARLY * coins(S), 0.0)
    S["runs"] = (S["runs"] + [{"from": S["t0"], "to": int(now), "end": round(v, 2), "x": round(v / START, 2), "how": how, "n": S["n"], "won": S["won"]}])[-200:]
    say(S, now, f"RUN {len(S['runs'])} ENDED: {'5x REACHED' if how == 'goal' else 'the 30 days are over' if how == 'time' else 'the pot is gone'}, ${START:,.0f} became ${v:,.0f} in {(now - S['t0']) / DAY:.0f} days")
    S.update(cash=START, t0=None, open={}, n=0, won=0, low=START, curve=[])

def trades(lanes):
    """{key: trade} of both lanes; r = result per dollar of coin, after costs"""
    T = {}
    for l, x in lanes.items():
        for p in (x or {}).get("closed", []) + (x or {}).get("open", []):
            if l == "sheriff" and p.get("kind") != "sheriff": continue
            T[f"{l}|{p['c']}|{p['at']}"] = {"l": l, "c": p["c"], "s": p["s"], "at": p["at"], "x": p.get("exit"), "sure": p.get("sure") or 0, "r": p["r"] if p.get("exit") else p.get("now", 0.0) - OPENCOST, "now": p.get("now", 0.0), "in": p.get("in"), "ten": p.get("ten")}
    return T
def same(S, T):
    """before the open trades get their new numbers (review, Jan 1 2027). Over in its lane before this pot joined, seen only now: it counts like one that opened and closed between two looks. Its lane has no number yet: the pot keeps its own"""
    for k, p in S["open"].items():
        x = T.get(k)
        if x and x["x"] and x["x"] <= p.get("seen", 0): p["base"] = 0.0
        elif x and not x["x"] and x["now"] == 0 and p["base"]: x["r"] = p["r"] + p["base"] + p.get("slip", 0)
def joined(x, prices, S):
    """What a trade (coin and shield) had already done when this pot joined it, at the price of THIS moment. Jan 1 2027: the lanes run side by side, so a lane's own number was often still the 0 of its opening and the pot got a price about four minutes old.
    None = no price now: the pot does not join yet and asks again at the next look, until the trade is too old."""
    if prices is None: return round(x["now"], 6)                                          # only for tests without prices; main() always gives them
    try: Q = prices(); mid = lambda c: sum(Q[c][:2]) / 2; return round(x["s"] * (mid(x["c"]) / x["in"] - 1) - x["s"] * shield(x["ten"], [mid(c) for c in TEN]), 6)
    except Exception as e: S["errors"]["prices"] = f"{x['c']}: {type(e).__name__}"; return None
def check(S, now):
    """5x, gone, or out of time?"""
    if S["t0"] is None: return False
    v, g = worth(S), coins(S); S["low"] = round(min(S["low"], v), 2)
    how = "gone" if v <= max(keep(S), .01 * START) else "goal" if v - EARLY * g >= START * GOAL else "time" if now - S["t0"] >= DAYS * DAY else None
    if how: end(S, now, how)
    return bool(how)
def book(S, k, p, r, t):
    S["open"].pop(k, None); g = p["usd"] * r; S["cash"] = round(S["cash"] + g, 4); S["n"] += 1; S["won"] += r > 0; say(S, t, f"closed {p['c']}: {100 * r:+.2f}%, {'+' if g >= 0 else '−'}${abs(g):,.2f}, pot ${worth(S):,.2f}")
def run(S, now, sheriff, draft, ask=tiers, prices=None):
    S = json.loads(json.dumps(S)) if S else fresh(now); S["errors"] = {}; L = {}
    for l, fn in (("sheriff", sheriff), ("draft", draft)):
        try: L[l] = fn()
        except Exception as e: L[l] = None; S["errors"][LANES[l]] = type(e).__name__
    T = trades(L); same(S, T)
    for k, p in S["open"].items():                                                         # first what is running: new prices, then what has closed
        if k in T: p["r"], p["gone"] = T[k]["r"] - p["base"], 0
        elif L[p["l"]]: p["gone"] = p.get("gone", 0) + 1                                   # gone from its lane without a result: after six looks booked at the last price
    for k, p in sorted(S["open"].items(), key=lambda q: (T.get(q[0]) or {}).get("x") or 9e12):
        if k in T and T[k]["x"]: book(S, k, p, T[k]["r"] - p["base"], T[k]["x"])
        elif p.get("gone", 0) >= 6: book(S, k, p, p["r"], now)
    over = check(S, now); done = set(S["done"])
    new = sorted((k for k, x in T.items() if x["at"] >= S["born"] and k not in done and k not in S["open"]), key=lambda k: (T[k]["at"], -T[k]["sure"]))
    for k in new:
        x = T[k]; S["done"] = (S["done"] + [k])[-4000:]
        if over: continue                                                                  # opened before this look, in which the old run ended: belongs to no run
        if now - x["at"] > SEEN: S["missed"] += 1; say(S, now, f"{x['c']}: seen too late, left out"); continue
        if any(p["c"] == x["c"] for p in S["open"].values()) or len(S["open"]) >= PLACES: continue
        base = 0.0 if x["x"] else joined(x, prices, S)
        if base is None: S["done"].pop(); continue
        v = worth(S); left = 1.0 if S["t0"] is None else 1 - (x["at"] - S["t0"]) / (DAYS * DAY)
        try: lim = ask(x["c"])
        except Exception as e: S["errors"]["limits"] = type(e).__name__; S["missed"] += 1; say(S, now, f"{x['c']}: Bitget did not say what leverage it allows, left out"); continue
        usd, lev, mm = size(v, used(S), left, lim); usd = round(usd, 2)
        if not usd: say(S, now, f"{x['c']}: no margin left for it, left out"); continue
        if S["t0"] is None: S["t0"] = x["at"]; say(S, x["at"], f"RUN {len(S['runs']) + 1} starts: ${START:,.0f}, goal ${START * GOAL:,.0f} by {hm(S['t0'] + DAYS * DAY)} UTC")
        p = {"l": x["l"], "c": x["c"], "s": x["s"], "at": x["at"], "usd": usd, "lev": lev, "keep": mm, "base": 0.0, "r": -OPENCOST}; S["open"][k] = p; say(S, now, f"{'bought' if x['s'] > 0 else 'shorted'} ${usd:,.0f} of {x['c']} with its shield ({LANES[x['l']]})")
        if x["x"]: book(S, k, p, x["r"], x["x"])                                           # opened and closed between two looks: it counts like any other
        else: p["base"], p["seen"] = base, int(now)                                               # entered now: what the trade did before we saw it is not ours, good or bad
    check(S, now); S["last"] = int(now)
    if S["t0"] and (not S["curve"] or now - S["curve"][-1][0] >= 6 * 3600): S["curve"] = (S["curve"] + [[int(now), round(worth(S), 2)]])[-130:]
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S

def view(S):
    v = worth(S); at = S["ats"][-1] if S["ats"] else S["born"]
    return {"at": at, "born": S["born"], "runs24": len(S["ats"]), "errors": S["errors"], "pot": round(v, 2), "x": round(v / START, 2), "goal": START * GOAL, "start": START, "t0": S["t0"], "until": S["t0"] + DAYS * DAY if S["t0"] else None, "n": S["n"], "won": S["won"], "low": S["low"], "margin": round(100 * used(S) / v) if v > 0 else None,
            "open": [{"c": p["c"], "s": p["s"], "k": p["l"], "at": p["at"], "off": round(p["base"] + 0, 6), "l": LANES[p["l"]], "usd": p["usd"], "lev": p["lev"], "r": round(100 * p["r"], 2), "gain": round(p["usd"] * p["r"], 2)} for p in S["open"].values()], "runs": S["runs"][-12:][::-1], "hit": sum(r["how"] == "goal" for r in S["runs"]), "all": len(S["runs"]), "log": S["log"][:15], "missed": S["missed"], "past": PAST, "curve": S["curve"]}
RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/fivex/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    V = I.look(RAW)
    if V.get("at") and V["at"] >= ((R.get("fivex") or {}).get("at") or 0): R["fivex"] = V
    log(f"the 5x run: last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, pot ${V.get('pot')}")
def health(R, now=None):
    now = now or time.time(); V = R.get("fivex") or {}
    if not V.get("at"): return False, "the lane has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, pot ${V['pot']:,.0f}, {len(V['open'])} open, {V['all']} runs finished, {V['hit']} reached 5x"
def main():
    from rm.team import branch_json
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S = run(S, time.time(), lambda: branch_json("sheriff", "state.json.gz"), lambda: branch_json("draft", "state.json.gz"), prices=lambda: I.quotes(I.get("tickers")))
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"the 5x run: pot ${V['pot']}, {len(V['open'])} open, {V['n']} closed, {V['hit']} of {V['all']} runs reached 5x" + (f"; {V['errors']}" if V["errors"] else ""))
if __name__ == "__main__": main()
