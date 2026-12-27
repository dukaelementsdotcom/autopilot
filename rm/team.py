"""THE TEAM (paper only, forward only): seven strategies side by side in one account. Owner, Dec 27 2026: "combine 5 or 6 strategies together to trade a lot in a day".
It has no signals of its own: it takes the paper trades its members' lanes really open and close (branches "sheriff" and "impulse", with their fills, fees and tolls) and books them in accounts of its own.

MEMBERS (chosen Dec 27 2026 from 4.5 days of forward record, one a family; the best of 120 look better than they are, so only trades opened after the team was born count)
  SUREST  Surest First, every trade (always with its shield)            SNAP    short after a squeeze is used up (SNAP_SHORT|W15|RUNNER)
  FLUSH   the short micro: longs are flushed out (FLUSH_SHORT|X6|MICRO)     COOL    cool longs (COOL_LONG|BASE|RUNNER)
  BOUNCE  buy when a flush is used up (BOUNCE_LONG|W15|MID)                 SQUEEZE buy while shorts are squeezed out (SQZ_LONG|W15|RUNNER)
  DRAFT   The Draft, every trade (always with its shield); joined on the day the team was born, before the team had closed a trade
TWO ACCOUNTS of $500
  ALL     everybody plays from the first hour.
  PROVEN  a member plays only once its own trades since the team was born prove it: 30 or more closed trades on 8 or more days, above zero after costs, chance of luck under 3% (days count, not trades).
          Looked at again whenever 10 more of its trades have closed; back to the bench when its average is not above zero or the chance of luck is 25% or more. On the bench it is still watched and can return.
          What was not yet booked when a trade opened does not count for it. Because it is looked at many times, about 1 in 7 strategies without any edge still gets in within 200 trades (simulated): "playing", not "proven for ever".
SIZE  20x, 15% of the account as margin a trade, six trades at most, never more than 90% of the account together (Blitz's 30% each would only leave room for three). The margin of Surest First and of the Draft carries two legs: ten times the result, the others twenty times.
      First come, first served, but one member holds three places at most (the Draft can call eight at once); never two trades of the same coin. A trade can lose its margin, never more: on paper; with real money the two legs would need a shared margin, and not every small coin allows 20x. A retired lane sends no trades.
FROZEN  members, sizes and rules; a change = a new name. It says nothing about real money: that needs a review and the owner's yes."""
import gzip, json, math, os, subprocess, time, urllib.request
import rm.inventions as I

DAY, START, PART, PLACES, MOST = 86400, 500.0, .15, 6, 3
MEMBERS = {"SUREST": "Surest First", "SNAP": "Short after a squeeze", "FLUSH": "Short micro", "COOL": "Cool longs", "BOUNCE": "Buy the bounce", "SQUEEZE": "Buy the squeeze", "DRAFT": "The Draft"}; LANES = {"SUREST": "Surest First", "DRAFT": "The Draft"}
ARMS = {"SNAP_SHORT|W15|RUNNER": "SNAP", "FLUSH_SHORT|X6|MICRO": "FLUSH", "COOL_LONG|BASE|RUNNER": "COOL", "BOUNCE_LONG|W15|MID": "BOUNCE", "SQZ_LONG|W15|RUNNER": "SQUEEZE"}
LEV = {m: 10 if m in LANES else 20 for m in MEMBERS}; NEED, NEEDDAYS, AGAIN, IN, OUT, COST = 30, 8, 10, .03, .25, .0015
DIR = lambda: os.environ.get("RM_TEAM_STATE", "team_state")

def take(S, impulse, two, now):
    """the members' trades since the team was born; closed ones stay for good, open ones are read anew every time"""
    T, seen = S["trades"], set()
    def put(k, m, c, s, t, x, r):
        if t < S["born"] or T.get(k, {}).get("x"): return
        T[k] = {"m": m, "c": c, "s": s, "t": int(t), "x": int(x) if x else None, "r": round(float(r), 6), **({"k": int(now)} if x else {})}; seen.add(k)                       # k = when we first knew its result
    if impulse:
        for p in impulse["closed"]:
            if p["arm"] in ARMS: put(f"{p['arm']}|{p['sid']}|{p['coin']}", ARMS[p["arm"]], p["coin"], 1 if p["side"] == "LONG" else -1, p["t"], p["exitT"], p["r"])
        for p in impulse["open"]:
            if p["arm"] in ARMS: put(f"{p['arm']}|{p['sid']}|{p['coin']}", ARMS[p["arm"]], p["coin"], p["sd"], p["t"], None, p["sd"] * (p["mark"] / p["entry"] - 1) - COST)
    for m, lane in two.items():                                                            # the lanes whose trades carry a shield
        for p in (lane or {}).get("closed", []): put(f"{m}|{p['c']}|{p['at']}", m, p["c"], p["s"], p["at"], p["exit"], p["r"])
        for p in (lane or {}).get("open", []): put(f"{m}|{p['c']}|{p['at']}", m, p["c"], p["s"], p["at"], None, p.get("now", 0.0) - 2 * COST)
    for k in [k for k, x in T.items() if not x["x"] and k not in seen and (two[x["m"]] if x["m"] in two else impulse)]:                # gone from its lane without a result
        T[k]["gone"] = T[k].get("gone", 0) + 1
        if T[k]["gone"] >= 6: del T[k]; S["vanished"] += 1

def proof(R):
    """R = [(entry day, result)] of one member, closed: chance of luck, a day counts once"""
    D = {}
    for d, r in R: z = D.setdefault(str(d), [0.0, 0]); z[0] += r; z[1] += 1
    return I.block_p(D) if len(D) >= 2 else 1.0, len(D), sum(r for _, r in R) / len(R)
class Bench:
    """who may play in PROVEN at a given moment, from what had closed until then"""
    def __init__(self): self.R, self.next, self.on, self.p = {m: [] for m in MEMBERS}, {m: NEED for m in MEMBERS}, {m: False for m in MEMBERS}, {m: None for m in MEMBERS}
    def closed(self, m, t, r):
        self.R[m].append((t // DAY, r)); n = len(self.R[m])
        if n < self.next[m]: return
        p, days, mean = proof(self.R[m]); self.next[m] = n + AGAIN; self.p[m] = p
        self.on[m] = mean > 0 and (p < OUT if self.on[m] else (days >= NEEDDAYS and p < IN))

def replay(T, proven):
    """the whole account from the first trade on; the same trades always give the same account"""
    ev = sorted([(x["x"], 0, k) for k, x in T.items() if x["x"]] + [(max(x["k"], x["x"]), 1, k) for k, x in T.items() if x["x"]] + [(x["t"], 2, k) for k, x in T.items()]); eq, op, B, by, n, won, full, low, peak = START, {}, Bench(), {m: [0, 0.0] for m in MEMBERS}, 0, 0, 0, 0.0, START; days = {}; log = []
    for t, new, k in ev:                                                                   # what closes at a moment frees its place for what opens at the same moment
        x = T[k]; m = x["m"]
        if new == 1: B.closed(m, x["t"], x["r"])
        elif new:
            if x["x"] is not None and x["x"] <= x["t"]: continue
            if proven and not B.on[m]: continue
            if any(T[o]["c"] == x["c"] for o in op): continue
            if len(op) >= PLACES or sum(T[o]["m"] == m for o in op) >= MOST: full += 1; continue
            z = min(PART * eq, PLACES * PART * eq - sum(op.values()))                     # after losses the older trades weigh more: together never above 90%
            if z <= .01 * eq: full += 1; continue
            op[k] = z
        else:
            if k in op:
                g = op.pop(k) * max(LEV[m] * x["r"], -1.0); eq = max(eq + g, .01); n += 1; won += x["r"] > 0; by[m][0] += 1; by[m][1] += g; peak = max(peak, eq); low = max(low, 1 - eq / peak); days[t // DAY] = eq; log.append([t, m, x["c"], x["s"], round(100 * x["r"], 2), round(eq, 2)])
    now = eq + sum(s * max(LEV[T[k]["m"]] * T[k]["r"], -1.0) for k, s in op.items())
    return {"eq": eq, "now": max(now, .01), "n": n, "won": won, "full": full, "fall": low, "by": by, "days": days, "open": [[T[k]["m"], T[k]["c"], T[k]["s"], T[k]["t"], round(100 * T[k]["r"], 2)] for k in op], "log": log, "bench": B}

def fresh(now): return {"born": int(now), "trades": {}, "vanished": 0, "marks": {"ALL": [START, 0.0], "PROVEN": [START, 0.0]}, "ats": [], "errors": {}}
def run(S, now, impulse, sheriff, draft):
    S = S or fresh(now); S["errors"] = {}; L = {}
    for nm, fn in (("squeeze lab", impulse), ("Surest First", sheriff), ("The Draft", draft)):
        try: L[nm] = fn()
        except Exception as e: L[nm] = None; S["errors"][nm] = type(e).__name__
    take(S, L["squeeze lab"], {m: L[nm] for m, nm in LANES.items()}, now); A = {"ALL": replay(S["trades"], False), "PROVEN": replay(S["trades"], True)}
    for k, a in A.items(): z = S["marks"][k]; z[0] = max(z[0], a["now"]); z[1] = max(z[1], 1 - a["now"] / z[0], a["fall"])
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S, A
def view(S, A):
    d = (S["ats"][-1] - S["born"]) / DAY if S["ats"] else 0; B = A["ALL"]["bench"]; M = []
    for m in MEMBERS:
        R = B.R[m]; M.append({"id": m, "name": MEMBERS[m], "n": len(R), "days": len({x for x, _ in R}), "won": round(100 * sum(r > 0 for _, r in R) / len(R)) if R else None, "r": round(100 * sum(r for _, r in R) / len(R), 2) if R else None, "usd": round(A["ALL"]["by"][m][1], 2), "proven": B.on[m], "luck": None if B.p[m] is None or len({x for x, _ in R}) < NEEDDAYS else round(100 * B.p[m], 1), "next": B.next[m]})
    acc = {k: {"eq": round(a["now"], 2), "n": a["n"], "won": round(100 * a["won"] / a["n"]) if a["n"] else None, "fall": round(100 * S["marks"][k][1], 1), "full": a["full"], "open": a["open"], "perDay": round(a["n"] / d, 1) if d >= 1 else None, "month": round((a["now"] / START) ** (30 / d), 2) if d >= 14 and a["n"] >= 30 else None} for k, a in A.items()}
    return {"at": S["ats"][-1] if S["ats"] else S["born"], "born": S["born"], "runs24": len(S["ats"]), "errors": S["errors"], "acc": acc, "members": M, "log": A["ALL"]["log"][-12:][::-1], "vanished": S["vanished"], "age": round(d, 1), "need": NEED, "needDays": NEEDDAYS}

# ── for the hourly run: looks only ───────────────────────────────────────────────────────────────────────
def hourly(R, log=print):
    with urllib.request.urlopen(urllib.request.Request("https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/team/live.json", headers={"User-Agent": "research-machine/1.0"}), timeout=15) as r: V = json.load(r)
    if V.get("at") and V["at"] >= ((R.get("team") or {}).get("at") or 0): R["team"] = V
    log(f"the team: last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, {V['acc']['ALL']['n']} trades closed")
def health(R, now=None):
    now = now or time.time(); V = R.get("team") or {}
    if not V.get("at"): return False, "the team has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {V['acc']['ALL']['n']} trades closed, {sum(m['proven'] for m in V['members'])} of {len(MEMBERS)} members playing in the second account"

def branch_json(b, f):
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", b], check=True, timeout=40, capture_output=True); return json.loads(gzip.decompress(subprocess.run(["git", "show", f"FETCH_HEAD:{f}"], check=True, timeout=30, capture_output=True).stdout))
def main():
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S, A = run(S, time.time(), lambda: branch_json("impulse", "state.json.gz"), lambda: branch_json("sheriff", "state.json.gz"), lambda: branch_json("draft", "state.json.gz"))
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S, A); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"the team: {V['acc']['ALL']['n']} closed, {len(V['acc']['ALL']['open'])} open, all ${V['acc']['ALL']['eq']}, proven ${V['acc']['PROVEN']['eq']}" + (f"; {S['errors']}" if S["errors"] else ""))
if __name__ == "__main__": main()
