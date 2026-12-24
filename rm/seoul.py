"""SEOUL OPENS THE DOOR (paper only, forward only). Our own rule, found and tested on Dec 25 2026 (docs_audit/studies/outside_2026-12-25), run every 5 minutes inside the inventions' paper lane.

WHY     Money cannot cross South Korea's border freely. When Upbit or Bithumb announce a coin, traders all over the world buy it to sell it to the Koreans, who cannot buy until the won market opens.
        The moment the door opens, everybody sells at once.
RULE    (frozen Dec 25 2026; a changed rule = a new name, never an edit) A coin that already has a perpetual contract gets its first won trade on Upbit or Bithumb. Short the contract at the next
        full hour. Target 5%, stop 5%, out after 12 hours. A second opening of the same coin within 48 hours is skipped. The contract must be at least 49 hours old and trade $1 million a day on
        Bitget (the study: $5 million on Binance, which is several times larger).
PAST    2025 to November 2026, never seen before the rule was frozen: 187 openings, 65% won, +1.29% a trade after fees, funding and 0.1% slippage each side; one to ten minutes late +0.7 to +1.0%.
        Expect about +0.7 to +0.9% (independent review, Dec 25). Only coins still listed today could be studied.
FILL    the open of the first minute of that hour, but only when the door was seen open BEFORE the hour; seen up to 15 minutes after it = the first full minute after that moment; later = missed.
        Never a price from before the decision. 0.06% fee and 0.1% slippage each side, funding as really charged. Every trade is replayed on 1-minute prices, the stop counted before the target.
SIZE    30% of the paper account as margin at 10x, isolated, at most three at a time.
EXAM    its own 5%: judged at 20, 40, 60 ... trades, one-sided t-test over the days, the looks spend 6 / (pi^2 k^2), at least 8 weeks. PASS = 5% and above 0. LOSER = 40 or more trades and 95% sure it loses."""
import calendar, json, math, time, urllib.parse, urllib.request
import rm.inventions as I

H, DAY = 3600, 86400
EX = {"Upbit": "https://api.upbit.com", "Bithumb": "https://api.bithumb.com"}
TARGET, STOP, HOLD, SLIP, SHARE, LEV, MAX, START = .05, .05, 12 * H, .001, .30, 10, 3, 500.0
MINVOL, AGE, LATE, TWICE, GIVE_UP = 1e6, 48, 900, 48 * H, 30 * DAY
FULL, ASKS, CROWD, BUDGET = {"Upbit": 200, "Bithumb": 300}, 8, 15, 30              # a shorter list is not believed; questions a run; more new names than this at once = a broken list before, not openings; seconds
NAME, WHAT = "Seoul Opens the Door", "A coin gets its first won market in Korea: everybody who bought the announcement sells at the opening. Short it at the next full hour, 5% target, 5% stop, 12 hours at most"

def ask(url, **q):
    for k in range(2):
        try:
            with urllib.request.urlopen(urllib.request.Request(url + ("?" + urllib.parse.urlencode(q) if q else ""), headers={"User-Agent": "research-machine/1.0", "Accept": "application/json"}), timeout=5) as r: return json.load(r)
        except Exception:
            if k: raise
            time.sleep(.6)

def markets(ex, get=ask): return sorted(x["market"][4:] for x in get(EX[ex] + "/v1/market/all") if x.get("market", "").startswith("KRW-"))
def first_trade(ex, coin, get=ask):
    """(minute of the oldest of the last 200 minutes with trades, last won price); None = the door is still shut"""
    X = get(EX[ex] + "/v1/candles/minutes/1", market="KRW-" + coin, count=200)
    if not isinstance(X, list) or not X: return None
    L = sorted((calendar.timegm(time.strptime(x["candle_date_time_utc"], "%Y-%m-%dT%H:%M:%S")), I.f_(x.get("trade_price"))) for x in X); return L[0][0], L[-1][1]
def contract(coin, Q, shares=None):
    """(name, how many coins one contract holds); a share or commodity with the same ticker is not the coin"""
    return next(((n, k) for n, k in ((coin, 1), ("1000" + coin, 1000), ("10000" + coin, 10000), ("1000000" + coin, 1000000)) if n in Q and not (shares or {}).get(n)), (None, 1))
def same_coin(w, n, k, Q):
    """the won price and the contract must describe the same coin: their exchange rate against Bitcoin's (a fresh Korean premium may be large, a different coin is far off)"""
    if not (w.get("won") and w.get("btc") and "BTC" in Q): return False
    a = w["won"] / (sum(Q[n][:2]) / 2 / k); b = w["btc"] / (sum(Q["BTC"][:2]) / 2); return .5 <= a / b <= 2.5
def funding(name, a, b, fetch=I.get): return sum(I.f_(x.get("fundingRate")) for x in fetch("history-fund-rate", symbol=name + "USDT", pageSize=20) or [] if a < int(x["fundingTime"]) // 1000 <= b)

def fresh(now): return {"born": int(now), "known": {}, "waiting": [], "last": {}, "open": [], "closed": [], "eq": START, "peak": START, "dd": 0.0, "n": 0, "wins": 0, "sum": 0.0, "days": {}, "weeks": [], "missed": 0, "skipped": 0, "looks": [], "status": "running", "notes": [], "errors": {}, "fails": {}}
def say(S, now, text): S["notes"] = ([{"t": int(now), "idea": "SEOUL", "text": text}] + S["notes"])[:40]
hm = lambda t: time.strftime("%b %d %H:%M", time.gmtime(t))

def silent(S, ex, why):
    """one unanswered call is normal; the third in a row is a problem worth showing"""
    n = S.setdefault("fails", {}); n[ex] = n.get(ex, 0) + 1
    if n[ex] >= 3: S["errors"]["SEOUL " + ex] = f"{ex} {why}, {n[ex]} runs in a row"

def watch(S, get=ask, clock=time.time, stop=9e18):
    """new won markets, and the minute their door opens"""
    for ex in EX:
        if clock() > stop: S["errors"]["SEOUL"] = "out of time"; return
        try: M = markets(ex, get)
        except Exception as e: silent(S, ex, f"does not answer ({type(e).__name__})"); continue
        if len(M) < FULL[ex]: silent(S, ex, f"shows only {len(M)} markets"); continue
        S.setdefault("fails", {})[ex] = 0; old = S["known"].get(ex); now = clock()
        if old is None: S["known"][ex] = M; say(S, now, f"watching {len(M)} won markets on {ex}"); continue      # what was there before we looked is not an opening
        new = sorted(set(M) - set(old)); S["known"][ex] = sorted(set(old) | set(M))
        if len(new) > CROWD: say(S, now, f"{ex} shows {len(new)} new names at once: taken as a repaired list, not as openings"); continue
        for c in new: S["waiting"].append({"ex": ex, "c": c, "seen": int(now)}); say(S, now, f"{ex} added {c}: waiting for its first trade")
    shut = sorted((w for w in S["waiting"] if not w.get("t0")), key=lambda w: w.get("asked", 0))[:ASKS]                # the one asked longest ago first
    mute = set()
    for w in shut:
        if clock() > stop: S["errors"]["SEOUL"] = "out of time"; return
        w["asked"] = int(clock())
        try:
            x = first_trade(w["ex"], w["c"], get)
            if x:
                b = first_trade(w["ex"], "BTC", get)
                if x[1] > 0 and b and b[1] > 0: w.update(t0=x[0], won=x[1], btc=b[1], plan=int(clock()) + 1)      # the moment the decision exists: after the answer, never the start of the run; without both prices it is asked again
                else: mute.add(w["ex"])
        except Exception: mute.add(w["ex"])
    for ex in {w["ex"] for w in shut}:                                                           # counted apart from the list of markets, once a run
        if ex in mute: silent(S, ex + " prices", "do not answer")
        else: S.setdefault("fails", {})[ex + " prices"] = 0

def enter(S, Q, now, bars=I.candles, shares=None):
    keep = []
    for w in S["waiting"]:
        t0, c = w.get("t0"), w["c"]
        if not t0:
            if now - w["seen"] < GIVE_UP: keep.append(w)
            continue
        at = (t0 // H + 1) * H
        fill = at if w["plan"] <= at else (w["plan"] // 60 + 1) * 60                               # seen before the hour: the open of the hour; else the first full minute after it was seen
        if now < fill + 90 and w["plan"] - at <= LATE: keep.append(w); continue                     # that minute must be finished
        if t0 - S["last"].get(c, -10 ** 12) <= TWICE: say(S, now, f"{c} on {w['ex']}: second opening within 48 hours, skipped"); S["skipped"] += 1; continue
        if S["status"] == "retired": continue
        n, k = contract(c, Q, shares or {}); no = None
        if not n: no = "it has no contract"
        elif not same_coin(w, n, k, Q): no = f"the contract {n} is not the same coin or its price is unclear"
        elif Q[n][3] < MINVOL: no = f"its contract trades only ${Q[n][3] / 1e6:.1f}m a day"
        if no: say(S, now, f"{c} opened on {w['ex']}, but {no}"); S["skipped"] += 1; continue
        if w["plan"] - at > LATE: say(S, now, f"missed {c} on {w['ex']}: its door opened {hm(t0)} UTC, seen too late"); S["missed"] += 1; S["last"][c] = t0; continue
        if (Q[n][1] - Q[n][0]) / Q[n][0] > I.WIDE: say(S, now, f"{c} opened on {w['ex']}, but the spread is {100 * (Q[n][1] - Q[n][0]) / Q[n][0]:.2f}%"); S["skipped"] += 1; continue
        try:
            if len(bars(n, "1H", at - 49 * H, at)) < AGE: say(S, now, f"{c} opened on {w['ex']}, but its contract is younger than two days"); S["skipped"] += 1; continue
            m = next((x for x in bars(n, "1m", fill, fill + 300) if x[0] >= fill), None)
        except Exception as e: S["errors"]["SEOUL"] = f"prices missing ({type(e).__name__})"; m = None
        if not m:
            if now - at < 2 * H: keep.append(w)                                                  # asked again by the next run; the moment of the fill stays the same
            else: S["missed"] += 1; say(S, now, f"missed {c}: no prices"); S["last"][c] = t0
            continue
        S["last"][c] = t0
        if len(S["open"]) >= MAX: say(S, now, f"{c} opened on {w['ex']}, but three trades are already running"); S["skipped"] += 1; continue
        S["open"].append({"c": n, "ex": w["ex"], "t0": t0, "at": m[0], "in": round(m[1] * (1 - SLIP), 12), "seen": m[0], "stake": round(S["eq"] * SHARE, 2), "now": 0.0}); say(S, now, f"shorted {n}: first won trade on {w['ex']} at {hm(t0)} UTC")
    S["waiting"] = keep

def follow(S, Q, now, bars=I.candles, fund=funding):
    keep = []
    for p in S["open"]:
        end = p["at"] + HOLD; up, dn = p["in"] * (1 + STOP), p["in"] * (1 - TARGET); out = None
        try: B = bars(p["c"], "1m", p["seen"], min(int(now) // 60 * 60, end + 60))
        except Exception as e: S["errors"]["SEOUL"] = f"prices missing ({type(e).__name__})"; B = []
        for t, o, h, l, c in B:
            if t < p["seen"]: continue
            if t >= end: out = (o * (1 + SLIP), t, "12 hours"); break
            if h >= up: out = (max(up, o) * (1 + SLIP), t + 60, "stop"); break
            if l <= dn: out = (dn, t + 60, "target"); break
            p["seen"] = t + 60; p["now"] = round(1 - c / p["in"] - 2 * I.FEE, 6)
        if not out and now > end + 2 * H and p["c"] in Q: out = (Q[p["c"]][1], int(now), "late, no prices")
        if not out: keep.append(p); continue
        try: f = fund(p["c"], p["at"], out[1])
        except Exception as e:
            if now < end + 6 * H: S["errors"]["SEOUL"] = f"funding missing ({type(e).__name__})"; keep.append(p); continue       # booked by the next run, from the same minute
            f = 0.0
        book(S, p, 1 - out[0] / p["in"] - 2 * I.FEE + f, f, out, now)
    S["open"] = keep

def book(S, p, r, f, out, now):
    S["n"] += 1; S["wins"] += r > 0; S["sum"] = round(S["sum"] + r, 8); d = S["days"].setdefault(str(p["at"] // DAY), [0.0, 0]); d[0] += r; d[1] += 1; w = p["at"] // (7 * DAY)
    if w not in S["weeks"]: S["weeks"].append(w)
    S["eq"] = round(max(S["eq"] + p["stake"] * max(LEV * r, -1.0), .01), 2); S["peak"] = max(S["peak"], S["eq"]); S["dd"] = round(max(S["dd"], 1 - S["eq"] / S["peak"]), 4)
    S["closed"] = (S["closed"] + [{"c": p["c"], "ex": p["ex"], "t0": p["t0"], "at": p["at"], "exit": out[1], "in": p["in"], "out": out[0], "how": out[2], "fund": round(f, 6), "r": round(r, 6), "eq": S["eq"]}])[-1000:]
    say(S, now, f"closed {p['c']}: {100 * r:+.2f}% after costs ({out[2]})"); judge(S, now)

def judge(S, now):
    k = S["n"] // 20
    if S["status"] != "running" or not k or S["n"] % 20: return
    p = I.block_p(S["days"]); m = S["sum"] / S["n"]; S["looks"].append({"k": k, "n": S["n"], "mean": round(m, 6), "p": round(p, 6), "pLook": round(min(1.0, p * math.pi ** 2 * k * k / 6), 6), "weeks": len(S["weeks"])})
    if S["looks"][-1]["pLook"] <= .05 and m > 0 and len(S["weeks"]) >= 8: S["status"] = "passed"; say(S, now, f"PASSED its exam: {100 * m:+.2f}% a trade over {S['n']} trades")
    elif S["n"] >= 40 and m < 0 and p >= .95: S["status"] = "retired"; say(S, now, f"stopped: it loses ({100 * m:+.2f}% a trade over {S['n']} trades)")

def step(S, Q, now, get=ask, bars=I.candles, fund=funding, shares=None, clock=time.time, stop=None):
    """one 5-minute look; returns the new record. The caller keeps the old one when this raises. stop = the second after which nothing new is asked"""
    S = json.loads(json.dumps(S)) if S else fresh(now); S["errors"] = {}; stop = stop or clock() + BUDGET
    def timed(fn):
        def f(*a, **k):
            if clock() > stop: raise TimeoutError("out of time")
            return fn(*a, **k)
        return f
    follow(S, Q, now, timed(bars), timed(fund)); enter(S, Q, now, timed(bars), shares); watch(S, get, clock, stop); return S

def view(S):
    return {"name": NAME, "what": WHAT, "past": [187, 1.29], "expect": "about +0.7% to +0.9%", "n": S["n"], "won": round(100 * S["wins"] / S["n"], 1) if S["n"] else None, "r": round(100 * S["sum"] / S["n"], 3) if S["n"] else None, "eq": S["eq"], "fall": round(100 * S["dd"], 1), "status": S["status"], "next": (S["n"] // 20 + 1) * 20,
            "missed": S["missed"], "skipped": S["skipped"], "markets": {k: len(v) for k, v in S["known"].items()}, "waiting": [{"c": w["c"], "ex": w["ex"], "t0": w.get("t0")} for w in S["waiting"]][:12],
            "open": [{"c": p["c"], "ex": p["ex"], "at": p["at"], "out": p["at"] + HOLD, "now": round(100 * p["now"], 2)} for p in S["open"]], "closed": [[x["c"], x["ex"], x["at"], round(100 * x["r"], 2), x["how"]] for x in S["closed"][-10:]][::-1], "notes": S["notes"][:10]}
