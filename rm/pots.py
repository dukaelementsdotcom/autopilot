"""THE DUELS (paper only, forward only): the surest coin to rise against the surest coin to fall, without any stop, in six separate pots. Owner's idea, Dec 29 2026: "no stop, 30% margin, strict 20x, wait for the
trade to play out". Study: docs_audit/studies/bigswing_2026-12-29. Own job, own branch ("pots").

DUEL    After every draft (00:00 and 12:00 UTC) the Draft's own learner has scored every large coin for rising and for falling. Best riser is bought, best faller is shorted, equal dollars; then the second pair, and so on.
SURE    A pair counts only if its score (riser + faller) is in the best quarter of the best pairs of the last 90 days (at the start: of October and November 2026, rm/pots_seed.json).
POTS    The account is split into six equal pots. One duel = one pot: 30% of it as margin at 20x, both legs together six times the pot. No stop. The whole pot stands behind its duel and nothing else does.
END     after 72 hours, or at +10% of the position (200% on the margin), or when Bitget would close the pot by force: what is left is only the maintenance margin of the two coins (small coins 2 to 5%). Then that pot is lost, never more.
COSTS   Bitget's bid and ask, 0.05% worse, 0.06% fees each way on each leg, tolls. 1-minute prices; forced closing at the worst prices of the minute.
PAST    2023-24: 279 duels, +32% on margin, x1.17 a month, deepest fall 61%. 2025 to November 2026: 236 duels, +50%, x1.20 a month, fall 76%, one pot lost in 4 or 5 duels. The six pots were thought of AFTER seeing one account die in 2026, so only this lane can prove it.
        If both coins were at their worst price of the hour at once: +20% on margin and x1.01 a month.
FROZEN  Dec 29 2026. Judged at 60 duels, at least 8 weeks: the average week must be above zero with t 2 or more. A changed rule = a new name."""
import gzip, json, os, time
import rm.inventions as I, rm.sheriff as SF
from rm.fivex import tiers

H, DAY, MIN = 3600, 86400, 60
START, POTS, HOURS, TARGET, SURE, FEE, SLIP, LATE, SPOT = 500.0, 6, 72, .10, .75, SF.FEE, SF.SLIP, 45 * MIN, 90 * DAY
PAST = {"r": 50, "month": 1.20, "fall": 76, "lost": 53, "n": 236, "worst": 20}
DIR = lambda: os.environ.get("RM_POTS_STATE", "pots_state")
SEED = os.path.join(os.path.dirname(os.path.abspath(__file__)), "pots_seed.json")

def fresh(now): return {"born": int(now), "hour": 0, "eq": START, "peak": START, "dd": 0.0, "n": 0, "won": 0, "dead": 0, "open": [], "closed": [], "weeks": {}, "scores": json.load(open(SEED)), "log": [], "missed": 0, "full": 0, "ats": [], "errors": {}, "curve": [], "last": None}
def say(S, now, text): S["log"] = ([{"t": int(now), "text": text}] + S["log"])[:40]
def worth(S): return S["eq"] + sum(p["usd"] * p["r"] for p in S["open"])
def legs(p, a, b): return ((a / p["inL"] - 1) - (b / p["inS"] - 1)) / 2 - 2 * FEE                  # result per dollar of both legs together
def ruin(p): return -(1 / 6 - p["keep"])

def follow(S, Q, now, bars=I.candles, fund=SF.toll):
    keep = []
    for p in S["open"]:
        out = None; end = min(int(now) // MIN * MIN, p["out"] + MIN)
        try: A, B = ({x[0]: x for x in bars(c, "1m", p["seen"], end)} for c in (p["L"], p["S"])) if now >= p["seen"] + MIN else ({}, {})
        except Exception as e: S["errors"]["prices"] = type(e).__name__; A, B = {}, {}
        for t in sorted(set(A) | set(B)):
            if t < p["seen"]: continue
            a, b = A.get(t), B.get(t); p["pa"], p["pb"] = (a[4] if a else p["pa"]), (b[4] if b else p["pb"])
            if t >= p["out"]: out = (legs(p, a[1] if a else p["pa"], b[1] if b else p["pb"]) - SLIP, t, "time"); break
            if legs(p, a[3] if a else p["pa"], b[2] if b else p["pb"]) <= ruin(p): out = (-1 / 6, t, "pot lost"); break
            if legs(p, p["pa"], p["pb"]) - SLIP >= TARGET: out = (legs(p, p["pa"], p["pb"]) - SLIP, t, "target"); break
            p["seen"] = t + MIN
        if not out:
            a, b = ((sum(Q[c][:2]) / 2 if c in Q else p[k]) for c, k in ((p["L"], "pa"), (p["S"], "pb"))); p["r"] = round(legs(p, a, b), 6)
            if now > p["out"] + 3 * H: out = (p["r"] - SLIP, int(now), "late")
        if not out: keep.append(p); continue
        r, t, how = out
        if how != "pot lost":
            try: r += (fund(p["S"], p["at"], t) - fund(p["L"], p["at"], t)) / 2
            except Exception as e:
                if now < min(t + 6 * H, p["out"] + DAY): S["errors"]["tolls"] = type(e).__name__; keep.append(p); continue
                say(S, now, f"{p['L']} against {p['S']}: tolls could not be read, booked without them")
        r = max(r, -1 / 6); g = p["usd"] * r; S["eq"] = round(S["eq"] + g, 4); S["n"] += 1; S["won"] += r > 0; S["dead"] += how == "pot lost"; w = str(t // (7 * DAY)); S["weeks"][w] = round(S["weeks"].get(w, 0.0) + r, 6)
        S["closed"] = (S["closed"] + [{"L": p["L"], "S": p["S"], "at": p["at"], "exit": int(t), "r": round(r, 6), "gain": round(g, 2), "how": how, "legL": round(p["pa"] / p["inL"] - 1, 4), "legS": round(1 - p["pb"] / p["inS"], 4), "q": p["q"]}])[-1500:]
        say(S, t, f"closed {p['L']} against {p['S']} ({how}): {2000 * r:+.0f}% on margin, {'+' if g >= 0 else '−'}${abs(g):,.2f}")
    S["open"] = keep; v = worth(S); S["peak"] = max(S["peak"], v); S["dd"] = round(max(S["dd"], 1 - v / S["peak"]), 4)

def enter(S, Q, now, board, ask=tiers):
    """the pairs of one draft: only coins that can really be traded, surest first, one pot each"""
    ok = lambda c: c in Q and (Q[c][1] - Q[c][0]) / Q[c][0] <= I.WIDE and Q[c][3] >= SF.MINVOL
    t = board["t"]; L = [x for x in board["L"] if ok(x[0])]; top = {c for c, _ in L[:6]}; Z = [x for x in board["S"] if ok(x[0]) and x[0] not in top]; old = [v for u, v in S["scores"] if t - SPOT < u < t]; pairs = list(zip(L[:6], Z[:6]))
    if not pairs: say(S, now, "no pair could be traded"); return
    S["scores"] = [x for x in S["scores"] if x[0] > t - SPOT] + [[t, round(pairs[0][0][1] + pairs[0][1][1], 5)]]; S["last"] = [int(t), round(100 * sum(v < pairs[0][0][1] + pairs[0][1][1] for v in old) / max(len(old), 1)), pairs[0][0][0], pairs[0][1][0]]
    if len(old) < 40: say(S, now, "too few earlier scores to compare with"); return
    v0 = worth(S)
    for (a, x), (b, y) in pairs:
        q = sum(v < x + y for v in old) / len(old)
        if q < SURE: break
        if any({a, b} & {p["L"], p["S"]} for p in S["open"]): say(S, now, f"{a} against {b}: one of them is already in a duel"); continue
        if len(S["open"]) >= POTS: S["full"] += 1; say(S, now, f"{a} against {b}: all six pots are busy"); continue
        try: T = [ask(c) for c in (a, b)]
        except Exception as e: S["errors"]["limits"] = type(e).__name__; T = [[], []]
        k = [next((m for end, _, m in z if end >= v0 / 2), z[-1][2] if z else .05) for z in T]; pa, pb = Q[a][1] * (1 + SLIP), Q[b][0] * (1 - SLIP)
        S["open"].append({"L": a, "S": b, "at": int(now), "out": int(t + HOURS * H), "inL": pa, "inS": pb, "pa": pa, "pb": pb, "usd": round(max(v0, 0.0), 2), "keep": round(sum(k) / 2, 4), "q": round(q, 3), "seen": int(now) // MIN * MIN + MIN, "r": -2 * FEE})
        say(S, now, f"bought {a}, shorted {b}, ${v0 / 2:,.0f} each (surer than {100 * q:.0f}% of the last 90 days)")

def run(S, now, draft, fetch=I.get, bars=I.candles, fund=SF.toll, ask=tiers):
    S = json.loads(json.dumps(S)) if S else fresh(now); S["errors"] = {}; Q = I.quotes(fetch("tickers"))
    if len(Q) < 200: raise RuntimeError(f"only {len(Q)} prices")
    follow(S, Q, now, bars, fund)
    try: B = (draft() or {}).get("board")
    except Exception as e: B = None; S["errors"]["The Draft"] = type(e).__name__
    if B and B["t"] > S["hour"]:
        if now - B["t"] <= LATE: enter(S, Q, now, B, ask)
        elif B["t"] >= S["born"]: S["missed"] += 1; say(S, now, f"the draft of {SF.hm(B['t'])} UTC was seen too late")
        S["hour"] = B["t"]
    if not S["curve"] or now - S["curve"][-1][0] >= 6 * H: S["curve"] = (S["curve"] + [[int(now), round(worth(S), 2)]])[-1500:]
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S

def view(S):
    w = list(S["weeks"].values()); m = sum(w) / len(w) if w else 0; sd = (sum((x - m) ** 2 for x in w) / (len(w) - 1)) ** .5 if len(w) > 1 else 0; v = worth(S); C = S["closed"]
    return {"at": S["ats"][-1] if S["ats"] else S["born"], "born": S["born"], "runs24": len(S["ats"]), "errors": S["errors"], "eq": round(v, 2), "start": START, "n": S["n"], "won": round(100 * S["won"] / S["n"]) if S["n"] else None, "dead": S["dead"], "dd": round(100 * S["dd"], 1), "r": round(2000 * sum(c["r"] for c in C) / len(C)) if C else None, "t": round(m / sd * len(w) ** .5, 2) if sd else None, "weeks": len(w),
            "open": [{"L": p["L"], "S": p["S"], "at": p["at"], "out": p["out"], "usd": round(p["usd"] / 2, 2), "r": round(2000 * p["r"]), "gain": round(p["usd"] * p["r"], 2)} for p in S["open"]], "closed": [{**c, "r": round(2000 * c["r"])} for c in C[-12:][::-1]], "log": S["log"][:15], "missed": S["missed"], "full": S["full"], "last": S["last"], "past": PAST, "curve": S["curve"][-130:]}
RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/pots/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    V = I.look(RAW)
    if V.get("at") and V["at"] >= ((R.get("pots") or {}).get("at") or 0): R["pots"] = V
    log(f"the duels: last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, {len(V.get('open') or [])} open")
def health(R, now=None):
    now = now or time.time(); V = R.get("pots") or {}
    if not V.get("at"): return False, "the lane has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {len(V['open'])} of 6 pots busy, {V['n']} duels finished, {V['missed']} drafts missed"
def main():
    from rm.team import branch_json
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S = run(S, time.time(), lambda: branch_json("draft", "state.json.gz"))
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"the duels: account ${V['eq']}, {len(V['open'])} open, {V['n']} finished" + (f"; {V['errors']}" if V["errors"] else ""))
if __name__ == "__main__": main()
