"""THE DRAFT, LIQUID (paper only, forward only). Owner, Dec 30 2026. Study: docs_audit/studies/liquidity_2026-12-30 and liquid_2026-12-30. The Draft itself (rm/draft.py) is not changed: this lane only borrows its learner, its reading, its shield, stops and fees.

DIFFERENT  1 FLOOR   only coins that trade $25 million or more a day on Binance and whose spread ON BITGET, where the trade is filled, is 0.15% or less: the middle of five looks in the last half minute, the last one at the fill itself.
           2 HOUR    the order goes out AT 00:00 and 12:00 UTC, not a minute and a half later. The slow reading (who holds the coins) is done at :53, more than five minutes before the original's, so the two never share the price relay's limits; the
                     unfinished hour is built at :58 from Bitget's running prices; at the full hour only the order books are read. On past hours this chose the same trades as reading after the hour (14 of 14).
           3 FILL    the average price of walking Bitget's real book with $200, not bid / ask + 0.05%. The walked price of $1,000 to $30,000 is kept for the 5x Run, liquid.
TWO PARTS  the ENTRY (workflow liquid.yml, branch "liquidin") reads, waits for the hour and writes down fills; it knows no account. The LANE (job "liquid" in fast.yml, branch "liquid") takes them into its places and follows them every 5 minutes.
FROZEN     Dec 30 2026; a changed rule = a new name. A draft that cannot be filled within two minutes of the hour is missed, never made up."""
import gzip, json, os, statistics as st, sys, time
import rm.draft as DR, rm.inventions as I, rm.sheriff as SF
from concurrent.futures import ThreadPoolExecutor

H, DAY, MIN, EVERY = 3600, 86400, 60, DR.EVERY
SPREAD, VOLUME, SIZES, LATEST, KEEP = .0015, 25e6, (200, 1000, 3000, 10000, 30000), 120, 24
READ, SHUT, PRICE = 7 * MIN, 330, 125                      # seconds before the hour: the slow reading starts | may no longer start (the original's limits) | the last prices
NAME, WHAT = "The Draft, liquid", "The same drafts as The Draft, but only coins with a narrow spread on Bitget (0.15%) and $25 million a day, filled at the full hour itself and at the price a real order would get from the book"
PAST = [1744, .81]; EXPECT = "+0.3 to +0.6%: the floor was found on the same past trades"
DIR = lambda: os.environ.get("RM_LIQUID_STATE", "liquid_state"); EDIR = lambda: os.environ.get("RM_LIQUIDIN_STATE", "liquidin_state")

# ---- the order book ----
def depth(c, ask=I.get):
    """(bids, asks) as Bitget shows them, best first"""
    x = ask("merge-depth", symbol=c + "USDT", limit="max", precision="scale0"); b, a = ([(float(p), float(q)) for p, q in x[s]] for s in ("bids", "asks"))
    if not b or not a or a[0][0] < b[0][0]: raise ValueError("no book")
    return b, a
def spread(B): b, a = B[0][0][0], B[1][0][0]; return (a - b) / ((a + b) / 2)
def walk(B, s, usd):
    """how far from the middle a market order of `usd` is filled on average; None when the book shown is too small"""
    b, a = B; m = (b[0][0] + a[0][0]) / 2; left = usd; cost = 0.0
    for p, q in (a if s > 0 else b):
        x = min(left, p * q); cost += x * abs(p / m - 1); left -= x
        if left <= 1e-9: return cost / usd
    return None

# ---- reading before the hour ----
def last_bar(k, m, hour, minutes, hours, mid):
    """the hour that is still running, as Binance will show it: prices and turnover from Bitget's running minutes, scaled to Binance by the last 24 finished hours; the share of buyers is Binance's own"""
    last = k[-1]; h1 = {int(x[0]) // 1000: x for x in hours or []}; raw = sorted((x for x in minutes or [] if hour - H <= int(x[0]) // 1000 < hour), key=lambda x: int(x[0])); tk = [x[5] for x in m if x[0] >= hour - H and x[5]]
    buy = sum(tk) / len(tk) / (1 + sum(tk) / len(tk)) if tk else last[6] / max(last[5], 1e-9)
    if len(raw) >= 30 and last[0] in h1 and float(h1[last[0]][4]) > 0:
        f = last[4] / float(h1[last[0]][4]); D = [x for x in k[-24:] if x[0] in h1]; there = sum(float(h1[x[0]][5]) for x in D); scale = sum(x[5] for x in D) / there if there else 1.0
        o, hi, lo, c = float(raw[0][1]) * f, max(float(x[2]) for x in raw) * f, min(float(x[3]) for x in raw) * f, (mid or float(raw[-1][4])) * f; v = sum(float(x[5]) for x in raw) * 60 / len(raw) * scale
    else: o = last[4]; c = mid or last[4]; hi, lo, v = max(o, c), min(o, c), last[5]
    return [hour - H, o, max(hi, c), min(lo, c), c, v, v * buy]
def early(X, bn, hour, Q, stop, ask=I.get):
    """the feed's answer with the running hour added"""
    done = {n: [x for x in v["k"] if x[0] < hour - H] for n, v in X.items()}; big = [n for n, k in done.items() if k and k[-1][0] == hour - 2 * H and sum(x[5] * x[4] for x in k[-24:]) >= 8e6]; g = lambda n, gran, a, l: ask("candles", symbol=bn[n] + "USDT", granularity=gran, startTime=a * 1000, endTime=hour * 1000, limit=l)
    M1 = I.many({n: (lambda n=n: g(n, "1m", hour - H - 60, 70)) for n in big}, stop, 8); H1 = I.many({n: (lambda n=n: g(n, "1H", hour - 27 * H, 30)) for n in big}, stop, 8); out = {}
    for n, v in X.items():
        k = done[n]; q = Q.get(bn[n]); mid = (q[0] + q[1]) / 2 if q else None
        if k and k[-1][0] == hour - 2 * H: k = k + [last_bar(k, v["m"], hour, M1.get(n), H1.get(n), mid if n in M1 else None)]
        out[n] = {"k": k, "m": v["m"]}
    return out

def entry(hour, memory, old, clock=time.time, sleep=time.sleep, fetch=I.get, get=SF.feed, days=SF.month, book=None):
    """one draft from :53 to the full hour. Returns the entry: what was wanted, what passed the floor, the fills"""
    book = book or depth; E = {"hour": hour, "at": None, "read": None, "W": [], "error": None}; till = lambda t: sleep(max(0.0, t - clock()))
    try:
        if clock() > hour - SHUT: raise TimeoutError("started too late to read without disturbing the original")
        till(hour - READ); rwa = {x["symbol"][:-4]: int(x.get("isRwa") == "YES") for x in fetch("contracts")}; Q = I.quotes(fetch("tickers")); S = {"cold": dict(old.get("cold") or {}), "vol": dict(old.get("vol") or {}), "drafts": 0, "notes": []}
        names = [c for c in Q if c not in SF.NOT and not rwa.get(c, 1) and Q[c][3] >= 3e5 and hour >= S["cold"].get(c, 0)]; names = sorted(names, key=lambda c: -max(S["vol"].get(c, 0), 3 * Q[c][3]))[:DR.ASK]; bn = {SF.binance_name(c): c for c in names}
        X = get(list(bn), hour - PRICE - 25, clock, tag=f"{hour}-early")                                       # its own tag: never the original's copy in the relay's cache
        gone = [n for n in bn if n not in X]; E["again"] = [len(gone), 0]
        if gone and clock() < hour - SHUT: more = get(gone, hour - PRICE - 25, clock, tag=f"{hour}-early2"); X.update(more); E["again"][1] = len(more)          # Dec 30: coins that did not answer are asked once more, inside the same safe minutes
        MO = I.many({c: (lambda c=c: days(c)) for c in names}, hour - PRICE - 5, 8)
        till(hour - PRICE); Q = I.quotes(fetch("tickers")); Y = early(X, bn, hour, Q, hour - 45, fetch); want = DR.draft(S, Q, int(clock()), hour, rwa, memory, hour - 20, lambda n, *a, **k: {x: Y[x] for x in n if x in Y}, lambda c: MO[c], clock)
        E["read"], E["made"] = S["read"], round(hour - clock(), 1); W = [w for w in sorted(want, key=lambda w: -w["sure"])]; looks = {w["c"]: [] for w in W}
        def see(c):
            try: return c, book(c)
            except Exception: return c, None
        with ThreadPoolExecutor(8) as ex:
            for left in (32, 24, 16, 8, 0):
                till(hour - left)
                if left and clock() > hour - left + 4: continue
                T0 = clock(); q = ex.submit(lambda: I.quotes(fetch("tickers"))) if not left else None; B = dict(ex.map(see, looks))
                for c, b in B.items():
                    if b: looks[c].append(spread(b))
            Q = q.result()
        E["at"] = round(T0, 2); E["took"] = round(clock() - T0, 2)
        if E["at"] - hour > LATEST: raise TimeoutError(f"ready only {E['at'] - hour:.0f} s after the hour")
        ten = SF.ten(Q)
        for w in W:
            c, b, vol = w["c"], B.get(w["c"]), S["vol"].get(w["c"]) or 0; sp = st.median(looks[c]) if looks[c] else None; no = None
            if not b: no = "no order book"
            elif vol < VOLUME: no = f"it trades only ${vol / 1e6:.0f}m a day on Binance"
            elif sp > SPREAD: no = f"its spread on Bitget is {100 * sp:.3f}%"
            elif walk(b, w["s"], 200) is None: no = "its order book is empty"
            r = {k: w[k] for k in ("c", "s", "x", "sure", "kind")}; r.update(vol=round(vol), spr=round(sp, 6) if sp is not None else None, no=no)
            if not no: m = (b[0][0][0] + b[1][0][0]) / 2; r.update({"in": round(m * (1 + w["s"] * walk(b, w["s"], 200)), 12), "mid": m, "walk": [[u, walk(b, w["s"], u)] for u in SIZES]})
            E["W"].append(r)
        E["ten"] = ten; E["vol"], E["cold"] = S["vol"], S["cold"]
    except Exception as e: E["error"] = f"{type(e).__name__}: {str(e)[:120]}"
    return E

def next_hour(now): return (int(now) // EVERY + 1) * EVERY
def entry_main():
    d = EDIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {"E": []}; now = time.time(); hour = next_hour(now)
    if hour - now > 45 * MIN or any(e["hour"] == hour for e in S["E"]): print("nothing to do now; next draft", SF.hm(hour)); return
    from rm.team import branch_json
    old = branch_json("draft", "state.json.gz"); E = entry(hour, lambda: (branch_json("sheriff", "state.json.gz"), branch_json("sheriff", "prices.json.gz")), old); [E.pop(k, None) for k in ("vol", "cold")]
    S["E"] = (S["E"] + [E])[-KEEP:]
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); json.dump(E, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"entry of {SF.hm(hour)}: filled {(E['at'] or 0) - hour:+.2f} s from the hour, {len(E['W'])} wanted, {sum(not w['no'] for w in E['W'])} passed the floor; {E['error'] or 'no error'}")

# ---- the lane ----
def fresh(now): return {**DR.fresh(now), "curves": {}, "floor": 0}
def adopt(S, E, now):
    """the fills of one entry: the surest first, eight places, one a coin"""
    hour = E["hour"]; S["drafts"] += 1; S["read"] = E.get("read"); S["fills"] = (S["fills"] + [[E["at"], round(E["at"] - hour, 2), len(E["W"]), sum(not w["no"] for w in E["W"])]])[-1500:]
    for w in sorted(E["W"], key=lambda w: -w["sure"]):
        if S["status"] == "retired": return
        c, s = w["c"], w["s"]; S["wishes"] += 1; no = w["no"]; S["floor"] += bool(no)
        if not no: no = "it is already traded" if any(p["c"] == c for p in S["open"]) else "eight trades are running" if len(S["open"]) >= DR.PLACES else None; S["full"] += "running" in (no or "")
        if no: SF.say(S, E["at"], f"{c}: wanted to {'buy' if s > 0 else 'short'} ({100 * w['sure']:.1f}% expected), but {no}"); continue
        at = int(E["at"]); S["open"].append({"c": c, "s": s, "x": w["x"], "kind": w["kind"], "sure": w["sure"], "at": at, "out": int(hour + w["x"][2] * H), "in": w["in"], "ten": E["ten"], "stake": round(S["eq"] * DR.PART, 2), "stake20": round(S["eq20"] * DR.PART, 2), "seen": at // MIN * MIN + (0 if at - hour < 10 else MIN), "now": 0.0})
        S["curves"][f"{c}|{at}"] = w["walk"]; S["curves"] = dict(list(S["curves"].items())[-300:]); SF.say(S, E["at"], f"{'bought' if s > 0 else 'shorted'} {c} with its shield {E['at'] - hour:.1f} s after the hour ({100 * w['sure']:.1f}% expected, spread {100 * w['spr']:.2f}%)")
def run(S, now, entries, fetch=I.get, bars=I.candles, fund=SF.toll):
    S = json.loads(json.dumps(S)) if S else fresh(now); S["errors"] = {}; Q = I.quotes(fetch("tickers"))
    if len(Q) < 200: raise RuntimeError(f"only {len(Q)} prices")
    due = int(now) // EVERY * EVERY
    if not S["hour"]: S["hour"] = due                                                            # born between two drafts: nothing missed
    try: L = sorted((e for e in entries() if S["hour"] < e["hour"] <= now), key=lambda e: e["hour"])
    except Exception as e: L = []; S["errors"]["entries"] = type(e).__name__
    try: SF.follow(S, Q, now, bars, fund)
    except LookupError as e: S["errors"]["shield"] = str(e)
    for e in L:
        S["missed"] += (e["hour"] - S["hour"]) // EVERY - 1; S["hour"] = e["hour"]
        if e["error"] or not e["at"]: S["missed"] += 1; SF.say(S, now, f"missed the draft of {SF.hm(e['hour'])} UTC: {e['error']}")
        else: adopt(S, e, now)
    if S["hour"] < due and now - due > DR.LATE and "entries" not in S["errors"]: S["missed"] += (due - S["hour"]) // EVERY; S["hour"] = due; SF.say(S, now, f"missed the draft of {SF.hm(due)} UTC: no entry came")
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S
def view(S):
    V = SF.view(S); g = [x[1] for x in S["fills"]]; V.update(name=NAME, what=WHAT, past=PAST, expect=EXPECT, drafts=S["drafts"], sec=round(sum(g) / len(g), 1) if g else None, floor=S["floor"], next_=int(S["hour"] + EVERY)); return V
RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/liquid/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    V = I.look(RAW)
    if V.get("at") and V["at"] >= ((R.get("liquid") or {}).get("at") or 0): R["liquid"] = V
    log(f"the draft, liquid: lane last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, {len(V.get('open') or [])} open")
def health(R, now=None):
    now = now or time.time(); V = R.get("liquid") or {}
    if not V.get("at"): return False, "the lane has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {len(V.get('open') or [])} open, {V['n']} closed, {V['drafts']} drafts held, {V['missed']} missed, {V['floor']} coins refused by the floor"
def main():
    from rm.team import branch_json
    def entries():
        import subprocess
        if not subprocess.run(["git", "ls-remote", "origin", "refs/heads/liquidin"], check=True, timeout=40, capture_output=True).stdout: return []      # before the very first draft
        return branch_json("liquidin", "state.json.gz")["E"]
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S = run(S, time.time(), entries)
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"the draft, liquid: {len(V['open'])} open, {V['n']} closed, account {V['eq']}" + (f"; {V['errors']}" if V["errors"] else ""))
if __name__ == "__main__": entry_main() if "entry" in sys.argv else main()
