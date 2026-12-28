"""THE DRAFT (paper only, forward only): twice a day the whole market is read and the surest coins are taken. Study: docs_audit/studies/factory_2026-12-27. Its own job, its own branch ("draft").

DRAFT   At 00:00 and 12:00 UTC a learner reads EVERY coin that trades $20 million or more a day on Binance: who holds it, what it costs, how it moved, what the whole market did. No jump is needed. Taught on 380,000
        such readings (2022 to November 2026, rm/draft_model.json.gz, five learners averaged), it predicts the net result of the Sheriff's six trades: long or short, 10/8/24, 15/8/48 or 8/4/24 (target %, stop %, hours).
RULE    (frozen Dec 27 2026; a changed rule = a new name, never an edit) 0.5% or more expected = a wish; the surest first, at most eight trades, one a coin. 1% or more is marked "sure": counted apart, traded the same.
SHIELD, FILL, FEES, STOPS  exactly those of Surest First (rm/sheriff.py: the same code): ten large coins against every trade, Bitget's bid and ask, 0.05% worse, 1-minute stops.
MEMORY  the prices of the last week and the count of the market's violent moves come from Surest First's own branch; this lane never writes there.
SIZE    30% of the paper account as margin at 10x on both legs, eight places of 3.75%.
PAST    2025 to November 2026 on hourly prices, 0.35% costs: +0.62% a trade over 2,455 trades, 25 a week on 6 days (this very version, five learners); October and November 2026 about zero. Independent review: real, but expect about +0.3% (0 to +0.5) after real fills. A draft more than 25 minutes late is missed.
QUIRK   the study stored a coin's own 24-hour move as 0 and "rel24" as minus the market's move; the learner was taught so, and the lane gives it the same.
NOTED   every fill against the price at the full hour, and the coin's volume (idea to look at later, not a rule: only coins above $80 million).
EXAM    that of Surest First: at 60, 120, 180 ... trades, a week counts once, at least 8 weeks."""
import gzip, json, os, statistics as st, time
import rm.inventions as I, rm.sheriff as SF

H, DAY, MIN = 3600, 86400, 60
BAR, SURE, PLACES, PART, EVERY, ASK, LATE = .005, .01, 8, .0375, 12 * H, 250, 25 * MIN
NAME, WHAT = "The Draft", "Twice a day the whole market is read and only the surest coins are bought or shorted, always with a shield of ten large coins against them. No jump is needed"
PAST = [2455, .62]; EXPECT = "+0.3%, from 0 to +0.5%"
DIR = lambda: os.environ.get("RM_DRAFT_STATE", "draft_state")
_M = None
def model():
    global _M
    if _M is None:
        with gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "draft_model.json.gz"), "rt") as f: _M = json.load(f)
    return _M
def predict(x): return [sum(sum(SF._tree(T, x) for T in s) for s in A) / len(A) for A in model()["trees"]]

def fresh(now): return {**SF.fresh(now), "vol": {}, "fills": [], "drafts": 0}
def reading(k, m, hour, W):
    """the Sheriff's readings with the study's quirk"""
    r = SF.readings(k, m, hour, 0.0, W); r["move"] = 0.0; r["rel24"] = None if W["mid24"] is None else -W["mid24"]; return r

def draft(S, Q, now, hour, rwa, memory, stop, get=SF.feed, days=SF.month, clock=time.time):
    """one draft: every wish of 0.5% or more. Raises when too little of the market answered; the next run then tries again"""
    B, P = memory(); P = {c: dict(p) for c, p in P.items()}; h = str(hour // H - 1)
    if sum(1 for n in range(2, 170) if str(hour // H - n) in P.get("BTC", {})) < 160: raise RuntimeError("Surest First's week of prices has holes")
    if h not in P.get("BTC", {}): SF.keep_prices(P, hour, Q, rwa)
    names = [c for c in Q if c not in SF.NOT and not rwa.get(c, 1) and Q[c][3] >= 3e5 and hour >= S["cold"].get(c, 0)]
    names = sorted(names, key=lambda c: -max(S["vol"].get(c, 0), 3 * Q[c][3]))[:ASK]; name = {SF.binance_name(c): c for c in names}; X = get(list(name), stop, clock, tag=hour)
    if len(X) < .8 * len(names): raise RuntimeError(f"only {len(X)} of {len(names)} coins answered")
    L = {"log": [x for x in B["log"] if x[0] > hour - 80 * H]}; have = {(t, c) for t, c, _ in L["log"]}; live, jumped = [], []
    for n, v in X.items():
        c, k = name[n], v["k"]
        if len(k) < 25: S["cold"][c] = hour + 3 * DAY; continue                                     # no contract on Binance
        d = {x[0]: x for x in k}
        if hour - H not in d: continue
        usd = sum(d[t][5] * d[t][4] for t in range(hour - DAY, hour, H) if t in d); S["vol"][c] = round(usd); e = SF.events(k, hour)
        if e: jumped.append(c); (hour, c) in have or L["log"].append([hour, c, e[0]])
        if usd >= SF.BIG and len(k) >= 73 and hour - 25 * H in d: live.append((c, v))
    if len(live) < 40: raise RuntimeError(f"only {len(live)} large coins")
    M = SF.market(P, L, hour, Q, rwa); high = I.many({c: (lambda c=c: [max(float(x[2]) for x in days(c))]) for c, _ in live}, stop, 8); rows = []
    if M["mid24"] is None: raise RuntimeError("the middle of the market is unknown")
    if len(high) < .8 * len(live): raise RuntimeError(f"30-day highs of only {len(high)} of {len(live)} coins")
    for c, v in live:
        old, px = P.get(c, {}).get(str(hour // H - 169)), P.get(c, {}).get(h); W = {**M, "c7": (lambda x, old=old, px=px: px / old - 1 if old and px else None), "high": (high.get(c) or [0])[0] * v["k"][-1][4] / px if px else 0}
        r = reading(v["k"], v["m"], hour, W)
        if r["crowd"] is not None and r["oi24"] is not None: rows.append((c, r))
    if len(rows) < .7 * len(live): raise RuntimeError(f"who holds the coins is known for only {len(rows)} of {len(live)}")
    C = [x[1] for x in B["crowds"] if hour - 72 * H < x[0] < hour] + [r["crowd"] for c, r in rows if c in jumped]; mc = st.median(C) if len(C) >= 5 else None; col = model()["columns"]; out = []; board = []
    for c, r in rows:
        r["midcrowd"], r["relcrowd"] = mc, SF.sub(r["crowd"], mc); p = predict([r[n] for n in col]); k = max(range(6), key=p.__getitem__); board.append((c, max(v for v, a in zip(p, model()["actions"]) if a[0] > 0), max(v for v, a in zip(p, model()["actions"]) if a[0] < 0)))
        if p[k] >= BAR: s, *ex = model()["actions"][k]; out.append({"c": c, "s": int(s), "x": ex, "sure": round(p[k], 5), "kind": "sure" if p[k] >= SURE else "usual", "why": "the surest of the whole market"})
    S["read"] = [int(now), len(names), len(rows), len(out)]; S["drafts"] += 1
    S["board"] = {"t": hour, "n": len(board), "L": [[c, round(l, 5)] for c, l, _ in sorted(board, key=lambda x: -x[1])[:15]], "S": [[c, round(s, 5)] for c, _, s in sorted(board, key=lambda x: -x[2])[:15]]}     # Dec 29: read by the duels (rm/pots.py); changes nothing here
    if now - B["born"] < SF.WARM:
        for w in sorted(out, key=lambda w: -w["sure"])[:PLACES]: SF.say(S, now, f"only looking until the market has been watched for three days: would have {'bought' if w['s'] > 0 else 'shorted'} {w['c']} ({100 * w['sure']:.1f}% expected)")
        return []
    return out

def enter(S, Q, now, W, hour, bars=I.candles):
    """the surest first, eight places, one a coin"""
    for w in sorted(W, key=lambda w: -w["sure"]):
        if S["status"] == "retired": return
        c, s = w["c"], w["s"]; S["wishes"] += 1; q = Q.get(c); no = None
        if not q: no = "no price"
        elif (q[1] - q[0]) / q[0] > I.WIDE: no = f"the spread is {100 * (q[1] - q[0]) / q[0]:.2f}%"
        elif q[3] < SF.MINVOL: no = f"it trades only ${q[3] / 1e6:.1f}m a day on Bitget"
        elif any(p["c"] == c for p in S["open"]): no = "it is already traded"
        elif len(S["open"]) >= PLACES: no = "eight trades are running"
        if no: S["full"] += "running" in no; SF.say(S, now, f"{c}: wanted to {'buy' if s > 0 else 'short'} ({100 * w['sure']:.1f}% expected), but {no}"); continue
        px = round((q[1] * (1 + SF.SLIP)) if s > 0 else (q[0] * (1 - SF.SLIP)), 12)
        S["open"].append({"c": c, "s": s, "x": w["x"], "kind": w["kind"], "sure": w["sure"], "at": int(now), "out": int(hour + w["x"][2] * H), "in": px, "ten": SF.ten(Q), "stake": round(S["eq"] * PART, 2), "stake20": round(S["eq20"] * PART, 2), "seen": int(now) // MIN * MIN + MIN, "now": 0.0})
        try: full = bars(c, "1m", hour, hour + 5 * MIN)[0][1]; gap = round(s * (px / full - 1), 6)               # what being late and the spread cost
        except Exception: gap = None
        S["fills"] = (S["fills"] + [[int(now), c, s, gap, S["vol"].get(c)]])[-1500:]; SF.say(S, now, f"{'bought' if s > 0 else 'shorted'} {c} with its shield ({100 * w['sure']:.1f}% expected)")

def run(S, now, memory, fetch=I.get, get=SF.feed, bars=I.candles, fund=SF.toll, days=SF.month, clock=time.time, stop=None):
    S = json.loads(json.dumps(S)) if S else fresh(now); stop = stop or clock() + 165; S["errors"] = {}
    def timed(fn):
        def f(*a, **k):
            if clock() > stop: raise TimeoutError("out of time")
            return fn(*a, **k)
        return f
    bars, fund, days = timed(bars), timed(fund), timed(days); info = S.setdefault("info", {})
    if now - info.get("at", 0) > 6 * H: S["info"] = info = {"at": int(now), "rwa": {x["symbol"][:-4]: int(x.get("isRwa") == "YES") for x in fetch("contracts")}}
    Q = I.quotes(fetch("tickers"))
    if len(Q) < 200: raise RuntimeError(f"only {len(Q)} prices")
    try: SF.follow(S, Q, now, bars, fund)
    except LookupError as e: S["errors"]["shield"] = str(e)
    hour = int(now) // EVERY * EVERY
    if not S["hour"]: S["hour"] = hour if now - hour > LATE else hour - EVERY                      # born between two drafts: nothing missed
    if S["hour"] < hour:
        gone = (hour - S["hour"]) // EVERY - 1
        if now - hour > LATE: S["missed"] += gone + 1; S["hour"] = hour; S["fails"] = 0; SF.say(S, now, f"missed the draft of {SF.hm(hour)} UTC")
        else:
            try: W = draft(S, Q, now, hour, info["rwa"], memory, stop - 15, get, days, clock); S["missed"] += gone; S["hour"] = hour; S["fails"] = 0
            except Exception as e: W = []; S["fails"] += 1; S["errors"]["draft"] = f"no draft yet, try {S['fails']} ({type(e).__name__}: {str(e)[:90]})"
            if W: enter(S, I.quotes(fetch("tickers")), int(clock()), W, hour, bars)                 # the price of this moment, not of the start of the run
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S

def view(S):
    V = SF.view(S); g = [x[3] for x in S["fills"] if x[3] is not None]; V.update(name=NAME, what=WHAT, past=PAST, expect=EXPECT, drafts=S["drafts"], late=round(100 * sum(g) / len(g), 3) if g else None, next_=int(S["hour"] + EVERY)); return V

RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/draft/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    V = I.look(RAW)
    if V.get("at") and V["at"] >= ((R.get("draft") or {}).get("at") or 0): R["draft"] = V
    log(f"the draft: lane last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, {len(V.get('open') or [])} open")
def health(R, now=None):
    now = now or time.time(); V = R.get("draft") or {}
    if not V.get("at"): return False, "the lane has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {len(V.get('open') or [])} open, {V['n']} closed, {V['drafts']} drafts held, {V['missed']} missed"

def main():
    import subprocess
    def memory():
        subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "sheriff"], check=True, timeout=40, capture_output=True)
        return [json.loads(gzip.decompress(subprocess.run(["git", "show", f"FETCH_HEAD:{f}.json.gz"], check=True, timeout=30, capture_output=True).stdout)) for f in ("state", "prices")]
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S = run(S, time.time(), memory)
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"the draft: {len(V['open'])} open, {V['n']} closed, account {V['eq']}, last draft {V['read']}" + (f"; {V['errors']}" if V["errors"] else ""))
if __name__ == "__main__": main()
