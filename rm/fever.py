"""PATIENT FEVER (paper only, forward only). Our own rule, found on Dec 25 2026 (docs_audit/studies/outside_2026-12-25 and night2_2026-12-25), run every 5 minutes inside the inventions' paper lane.

WHY     Sometimes the Koreans rush into one coin: their share of all its trading jumps far above normal. Money cannot cross that border freely, so the rush burns out and the coin falls behind.
READING once an hour, on finished hours. Share = won volume on Upbit in the last 3 hours (in dollars) / volume of the coin's Binance contract in the same 3 hours. Fever = the share is 2.5 or more
        of its own standard deviations above its own week (the 168 readings that ended 3 hours ago), at least 15%, at least $150,000 in Korea, and it is the first such hour in 12.
        Only coins whose Binance contract traded $20 million a day over the last week and is at least 15 days old. The three strongest of an hour; one coin at most once in 24 hours.
TRADE   (frozen Dec 25 2026; a changed rule = a new name, never an edit) sell the contract with a limit order 0.2% above the price of the first full minute after the decision, wait three hours, else no
        trade. The same dollars of Bitcoin are bought when it is filled. Target 15% (limit), stop 8% (market); after 48 hours a limit order at the price of the moment, after one more hour the market.
FILL    on Bitget's 1-minute prices. A limit order counts as filled only when a price at least 0.02% THROUGH it is seen; the stop is counted before the target, also in the minute of the fill; a jump through the stop is filled at the jump.
        Fees 0.02% limit, 0.06% market + 0.05% slippage; Bitcoin 0.06% + 0.01% at both ends; both funding tolls as really charged.
SIZE    30% of the paper account as margin at 10x, split over five places of 6% (one place carries both legs, which share their margin). When five are running a filled order is let go.
EXAM    its own 5%: judged at 60, 120, 180 ... trades, a week counts once, the looks spend 6 / (pi^2 k^2), at least 8 weeks. PASS = 5% and above 0. LOSER = 120 or more trades and 95% sure it loses."""
import calendar, json, math, statistics as st, time, urllib.parse
from concurrent.futures import ThreadPoolExecutor
import rm.inventions as I
import rm.seoul as SE

H, DAY, MIN = 3600, 86400, 60
FEED = "https://btc-relay-two.vercel.app/api/volumes"
Z, SHARE, KRW, LIVE, AGE, FIRST, LOOK, LEN, TOP, AGAIN = 2.5, .15, 1.5e5, 2e7, 360, 12, 168, 185, 3, 24 * H
UP, WAIT, TARGET, STOP, HOLD, LEAVE, THROUGH = .002, 180 * MIN, .15, .08, 48 * H, H, .0002
LIMIT, MARKET, SLIP, BTC = .0002, .0006, .0005, .0014
PLACES, PART, LEV, START, MINVOL, LATE, BUDGET, NEED, EVERY = 5, .06, 10, 500.0, 1e6, 45 * MIN, 60, 35, 60
NOT = set("BTC USDT USDC USDE USDS USD1 TUSD FDUSD DAI PAXG XAUT XAU XAG".split())
PAST = [940, 2.9]                                                                  # 2025 to November 2026 through this very code: trades, mean % on margin after costs
EXPECT = "+1% to +2%"                                                               # independent review, Dec 25 2026
NAME, WHAT = "Patient Fever", "Koreans rush into one coin and their share of its trading jumps far above normal: sell it to the excited crowd with a limit order, hold as much Bitcoin against it, 15% target, 8% stop, 2 days at most"

# ── the reading ──────────────────────────────────────────────────────────────────────────────────────
def reading(P, K, hour):
    """P = {coin: {s: contract, n: hours known, k: [[t, close, dollars]]}} (Binance), K = {coin: {t: (won price, won traded)}} (Upbit); hour = the hour that just began.
    returns every coin now at least a little warm: [z, share, dollars in Korea in 3 hours, coin, is it a fever], strongest first"""
    T = [hour - (LEN - i) * H for i in range(LEN)]; X = {}
    for c, p in P.items():
        d = {x[0]: x for x in p["k"]}; w = K.get(c)
        if w is None or T[-1] not in d: continue
        f = 1e6 if p["s"] == "1000000" + c else 1e3 if p["s"] == "1000" + c else 1.0; q = [d[t][2] if t in d else 0.0 for t in T]; cl = [d[t][1] if t in d else None for t in T]
        X[c] = (q, [w[t][1] if t in w else 0.0 for t in T], [math.log(w[t][0] * f / y) if y and t in w and w[t][0] > 0 else None for t, y in zip(T, cl)], p["n"])
    on = lambda c, i: sum(X[c][0][max(0, i - 167):i + 1]) / 7 >= LIVE and X[c][3] - (LEN - 1 - i) >= AGE
    big = [c for c in X if on(c, LEN - 1)]; fx = []
    for i in range(LEN):
        m = [X[c][2][i] for c in big if X[c][2][i] is not None]; fx.append(math.exp(st.median(m)) if m else None)                # won per dollar, as the coins themselves see it
    if fx[-1] is None: return []
    fx = [x or fx[-1] for x in fx]                                                                 # hours in which Upbit was shut for repairs: no volume then either
    out = []
    for c in big:
        q, w = X[c][0], [v / r for v, r in zip(X[c][1], fx)]; k3 = [sum(w[i - 2:i + 1]) if i > 1 else None for i in range(LEN)]; sh = [k3[i] / max(sum(q[i - 2:i + 1]), 1.0) if i > 1 else None for i in range(LEN)]; s = [math.log(x + 1e-4) if x is not None else None for x in sh]
        def z(i): a = s[i - 3 - LOOK + 1:i - 2]; d = st.stdev(a); return (s[i] - st.fmean(a)) / d if d > 1e-9 else 0.0
        hot = lambda i: on(c, i) and sh[i] >= SHARE and k3[i] >= KRW and z(i) >= Z
        n = LEN - 1; out.append([round(z(n), 3), round(sh[n], 4), round(k3[n]), c, hot(n) and not any(hot(i) for i in range(n - FIRST, n))])
    return sorted(out, reverse=True)

def won(c, hour, get=SE.ask):
    L = get(SE.EX["Upbit"] + "/v1/candles/minutes/60", market="KRW-" + c, count=200); return {t: (I.f_(x.get("trade_price")), I.f_(x.get("candle_acc_trade_price"))) for x in L for t in [calendar.timegm(time.strptime(x["candle_date_time_utc"], "%Y-%m-%dT%H:%M:%S"))] if t < hour}

def collect(hour, get=SE.ask, clock=time.time, stop=9e18, pause=.13, feed=None):
    """both sides of the border for one finished hour; raises when too much is missing: half a picture is not a reading"""
    C = [c for c in SE.markets("Upbit", get) if c not in NOT]
    if len(C) < 150: raise RuntimeError(f"Upbit shows only {len(C)} coins")
    def in_time(fn, *a):
        if clock() > stop: raise TimeoutError("out of time")                                      # checked again when a waiting question gets its turn, so nothing runs on after the budget
        return fn(*a)
    ask_feed = feed or (lambda L, h: _feed(L, h, max(1.0, min(25.0, stop - clock()))))
    def part(L): return in_time(ask_feed, L, hour)
    P, bad = {}, 0
    with ThreadPoolExecutor(3) as ex:
        for x in ex.map(part, [C[i:i + 40] for i in range(0, len(C), 40)]): P.update(x.get("coins") or {}); bad += len(x.get("errors") or {})
    if bad > .05 * len(C) or len(P) < 60: raise RuntimeError(f"the volume feed knows {len(P)} coins, {bad} did not answer")
    new = [c for c, p in P.items() if p["k"] and p["k"][-1][0] == hour - H]
    if len(new) < .95 * len(P): raise RuntimeError("the volume feed has not finished the hour yet")
    big = [c for c in new if sum(x[2] for x in P[c]["k"][-168:]) / 7 >= LIVE and P[c]["n"] >= AGE]; K, miss = {}, []
    if len(big) < 15: raise RuntimeError(f"only {len(big)} large coins")
    with ThreadPoolExecutor(4) as ex:
        F = {}
        for c in big:
            if clock() > stop: break
            F[c] = ex.submit(in_time, won, c, hour, get); time.sleep(pause)                                 # Upbit allows 10 questions a second
        for c, x in F.items():
            try: K[c] = x.result()
            except Exception: miss.append(c)
        miss += [c for c in big if c not in F]
    if len(miss) > .05 * len(big): raise RuntimeError(f"Upbit did not answer for {len(miss)} of {len(big)} coins")
    return P, K

def _feed(L, hour, wait):
    import urllib.request
    with urllib.request.urlopen(urllib.request.Request(FEED + "?" + urllib.parse.urlencode({"coins": ",".join(L), "h": hour}), headers={"User-Agent": "research-machine/1.0"}), timeout=wait) as r: return json.load(r)

def funding(name, a, b, fetch=I.get): return sum(I.f_(x.get("fundingRate")) for x in fetch("history-fund-rate", symbol=name + "USDT", pageSize=100) or [] if a < int(x["fundingTime"]) // 1000 <= b)       # some contracts pay every hour: 49 payments in one trade

# ── the record ───────────────────────────────────────────────────────────────────────────────────────
def fresh(now): return {"born": int(now), "hour": 0, "read": None, "fails": 0, "last": {}, "orders": [], "open": [], "closed": [], "eq": START, "peak": START, "dd": 0.0, "n": 0, "wins": 0, "sum": 0.0, "days": [], "weeks": {}, "signals": 0, "nobody": 0, "full": 0, "skipped": 0, "missed": 0, "looks": [], "status": "running", "notes": [], "errors": {}}
def say(S, now, text): S["notes"] = ([{"t": int(now), "idea": "FEVER", "text": text}] + S["notes"])[:40]
hm = SE.hm

def look(S, Q, now, take=collect, shares=None, clock=time.time, stop=9e18):
    """once an hour: read, and place the orders. The plan is always later than the moment the answer was known"""
    hour = int(now) // H * H
    if S["hour"] >= hour or now < hour + 60: return
    if now - hour <= LATE and stop - clock() < NEED: return                                         # too little time left in this run: the next one asks
    gone = (hour - S["hour"]) // H - 1 if S["hour"] else 0                                          # hours in which nobody looked
    if now - hour > LATE:
        S["hour"] = hour; S["missed"] += 1 + gone; say(S, now, f"missed the reading of {hm(hour)} UTC"); return
    try: P, K = take(hour, clock=clock, stop=stop); R = reading(P, K, hour)
    except Exception as e:
        S["fails"] += 1
        if S["fails"] >= 4: S["errors"]["FEVER"] = f"no reading, {S['fails']} tries in a row ({type(e).__name__}: {str(e)[:80]})"
        return
    if not R: S["fails"] += 1; return
    S["hour"], S["fails"] = hour, 0; S["missed"] += gone; S["read"] = [int(now), len(R), [[x[3], x[0], round(100 * x[1], 1)] for x in R[:4]]]; S["last"] = {c: t for c, t in S["last"].items() if hour - t < 3 * DAY}
    if S["status"] == "retired": return
    busy = {p["u"] for p in S["orders"] + S["open"]}
    for z, sh, usd, c, hot in [x for x in R if x[4]][:TOP]:
        if hour - S["last"].get(c, 0) < AGAIN or c in busy: continue
        S["last"][c] = hour; S["signals"] += 1; no = None; n, k = SE.contract(c, Q, shares or {}); w, b = K[c].get(hour - H), P[c]["k"][-1][1]
        if not n: no = "it has no contract on Bitget"
        else:
            f = 1e6 if P[c]["s"] == "1000000" + c else 1e3 if P[c]["s"] == "1000" + c else 1.0; m = sum(Q[n][:2]) / 2 / k
            if not .8 <= m / (b / f) <= 1.25: no = f"the contract {n} is not the same coin"
            elif Q[n][3] < MINVOL: no = f"its contract trades only ${Q[n][3] / 1e6:.1f}m a day on Bitget"
            elif (Q[n][1] - Q[n][0]) / Q[n][0] > I.WIDE: no = f"the spread is {100 * (Q[n][1] - Q[n][0]) / Q[n][0]:.2f}%"
        if no: S["skipped"] += 1; say(S, now, f"fever in {c}, but {no}"); continue
        at = (int(clock()) // MIN + 1) * MIN; S["orders"].append({"c": n, "u": c, "hour": hour, "at": at, "seen": at, "z": z, "share": sh}); say(S, now, f"fever in {c}: Korea has {100 * sh:.0f}% of its trading, {z:.1f} deviations above its week; selling {100 * UP:.1f}% above the price")

def btc_at(t, bars, memo):
    """Bitcoin at the open of the minute after"""
    if t not in memo: memo[t] = next((x[1] for x in bars("BTC", "1m", t, t + 300)), None)
    if not memo[t]: raise LookupError("Bitcoin's price is missing")
    return memo[t]

def rest(S, now, bars, memo):
    """orders waiting for a buyer, minute by minute; the fills of all orders are booked in the order of their minutes"""
    keep, fills = [], []; end = int(now) // MIN * MIN - MIN                                         # one minute behind: Bitcoin's next minute has begun
    for o in S["orders"]:
        try: B = [x for x in bars(o["c"], "1m", o["seen"], min(end, o["at"] + WAIT)) if x[0] >= o["seen"]] if end > o["seen"] else []
        except Exception as e: S["errors"]["FEVER"] = f"prices missing ({type(e).__name__})"; keep.append(o); continue
        hit = None
        for t, op, h, l, c in B:
            if "L" not in o:
                if t - o["at"] > 300: break
                o["L"] = op * (1 + UP)
            if h >= o["L"] * (1 + THROUGH):
                try: hit = (t, btc_at(t + MIN, bars, memo))
                except Exception as e: S["errors"]["FEVER"] = f"prices missing ({type(e).__name__})"
                break
            o["seen"] = t + MIN
        if hit: fills.append((*hit, o)); continue
        if o["seen"] >= o["at"] + WAIT or now > o["at"] + WAIT + H: S["nobody"] += 1; say(S, now, f"{o['u']}: nobody paid our price in three hours, no trade"); continue
        keep.append(o)
    for t, b, o in sorted(fills, key=lambda x: (x[0], -x[2]["z"])):
        if sum(p["at"] <= t for p in S["open"]) + sum(x["at"] <= t < x["exit"] for x in S["closed"][-20:]) >= PLACES or len(S["open"]) >= PLACES: S["full"] += 1; say(S, now, f"{o['u']} was bought from us, but five trades are already running: let go"); continue
        S["open"].append({"c": o["c"], "u": o["u"], "z": o["z"], "share": o["share"], "at": t, "in": round(o["L"], 12), "btc": b, "seen": t, "stake": round(S["eq"] * PART, 2), "now": 0.0}); say(S, now, f"sold {o['c']} at {hm(t)} UTC, the same dollars of Bitcoin bought")
    S["orders"] = keep

def follow(S, Q, now, bars, fund, memo):
    keep = []; end = int(now) // MIN * MIN - MIN
    for p in S["open"]:
        up, dn, over, out = p["in"] * (1 + STOP), p["in"] * (1 - TARGET), p["at"] + HOLD, None; mid = sum(Q["BTC"][:2]) / 2 if "BTC" in Q else p["btc"]
        try: B = bars(p["c"], "1m", p["seen"], min(end, over + LEAVE + 10 * MIN)) if end > p["seen"] else []
        except Exception as e: S["errors"]["FEVER"] = f"prices missing ({type(e).__name__})"; B = []
        for t, o, h, l, c in B:
            if t < p["seen"]: continue
            if t >= over and "L" not in p: p["L"], p["from"] = o, t
            if "L" in p and t >= p["from"] + LEAVE: out = (o * (1 + SLIP), t, "2 days", MARKET)
            elif h >= up: out = (max(up, o) * (1 + SLIP), t, "stop", MARKET)
            elif "L" not in p and t > p["at"] and l <= dn * (1 - THROUGH): out = (dn, t, "target", LIMIT)
            elif "L" in p and t > p["from"] and l <= p["L"] * (1 - THROUGH): out = (p["L"], t, "2 days", LIMIT)
            if out: break
            p["seen"], p["px"] = t + MIN, c; p["now"] = round(((1 - c / p["in"]) + (mid / p["btc"] - 1)) / 2, 6)
        if not out and now > over + LEAVE + 3 * H and p["c"] in Q: out = (Q[p["c"]][1], int(now), "late, no prices", MARKET)
        if not out and now > over + LEAVE + DAY: out = (p.get("px", p["in"]) * (1 + SLIP), int(now), "late, contract gone", MARKET)      # a place is never blocked for ever
        if not out: keep.append(p); continue
        try:
            b = btc_at(out[1] + MIN, bars, memo) if out[2][:4] != "late" else mid; f, fb = fund(p["c"], p["at"], out[1]), fund("BTC", p["at"], out[1])
        except Exception as e:
            if now < min(out[1] + 6 * H, over + LEAVE + 2 * DAY): S["errors"]["FEVER"] = f"prices or funding missing ({type(e).__name__})"; keep.append(p); continue       # booked by the next run, from the same minute
            b, f, fb = mid, 0.0, 0.0; say(S, now, f"{p['c']}: its tolls could not be read, booked without them")
        r = ((1 - out[0] / p["in"]) - LIMIT - out[3] + f + (b / p["btc"] - 1) - BTC - fb) / 2; book(S, p, r, f - fb, b, out, now)
    S["open"] = keep; m = S["eq"] + sum(p["stake"] * max(LEV * p["now"], -1.0) for p in keep); S["peak"] = max(S["peak"], m); S["dd"] = round(max(S["dd"], 1 - m / S["peak"]), 4)       # the fall counts open trades too

def book(S, p, r, f, b, out, now):
    S["n"] += 1; S["wins"] += r > 0; S["sum"] = round(S["sum"] + r, 8); w = S["weeks"].setdefault(str(p["at"] // (7 * DAY)), [0.0, 0]); w[0] += r; w[1] += 1; d = p["at"] // DAY
    if d not in S["days"]: S["days"] = (S["days"] + [d])[-2000:]
    S["eq"] = round(max(S["eq"] + p["stake"] * max(LEV * r, -1.0), .01), 2)
    S["closed"] = (S["closed"] + [{"c": p["c"], "u": p["u"], "at": p["at"], "exit": out[1], "in": p["in"], "out": out[0], "btc": [p["btc"], b], "how": out[2], "fund": round(f, 6), "r": round(r, 6), "eq": S["eq"]}])[-1000:]
    say(S, now, f"closed {p['c']} against Bitcoin: {100 * LEV * r:+.1f}% on its margin after costs ({out[2]})"); judge(S, now)

def judge(S, now):
    k = S["n"] // EVERY
    if S["status"] != "running" or not k or S["n"] % EVERY: return
    p = I.block_p(S["weeks"]); m = S["sum"] / S["n"]; S["looks"].append({"k": k, "n": S["n"], "mean": round(m, 6), "p": round(p, 6), "pLook": round(min(1.0, p * math.pi ** 2 * k * k / 6), 6), "weeks": len(S["weeks"])})
    if S["looks"][-1]["pLook"] <= .05 and m > 0 and len(S["weeks"]) >= 8: S["status"] = "passed"; say(S, now, f"PASSED its exam: {100 * LEV * m:+.1f}% on margin a trade over {S['n']} trades")
    elif S["n"] >= 2 * EVERY and m < 0 and p >= .95: S["status"] = "retired"; say(S, now, f"stopped: it loses ({100 * LEV * m:+.1f}% on margin a trade over {S['n']} trades)")

def step(S, Q, now, take=collect, bars=I.candles, fund=funding, shares=None, clock=time.time, stop=None):
    """one 5-minute look; returns the new record. The caller keeps the old one when this raises"""
    S = json.loads(json.dumps(S)) if S else fresh(now); S["errors"] = {}; stop = stop or clock() + BUDGET; memo = {}
    def timed(fn):
        def f(*a, **k):
            if clock() > stop: raise TimeoutError("out of time")
            return fn(*a, **k)
        return f
    follow(S, Q, now, timed(bars), timed(fund), memo); rest(S, now, timed(bars), memo); look(S, Q, now, take, shares, clock, stop); return S

def view(S):
    wk = max(1.0, ((S["closed"][-1]["exit"] if S["closed"] else S["born"]) - S["born"]) / (7 * DAY)); mean = S["sum"] / S["n"] if S["n"] else None
    return {"name": NAME, "what": WHAT, "past": PAST, "expect": EXPECT, "n": S["n"], "won": round(100 * S["wins"] / S["n"], 1) if S["n"] else None, "r": round(100 * LEV * mean, 2) if S["n"] else None, "eq": S["eq"], "fall": round(100 * S["dd"], 1), "status": S["status"], "next": (S["n"] // EVERY + 1) * EVERY,
            "days": round(len(S["days"]) / wk, 1) if S["n"] else None, "signals": S["signals"], "nobody": S["nobody"], "full": S["full"], "skipped": S["skipped"], "missed": S["missed"], "read": S["read"], "orders": [{"c": o["u"], "at": o["at"], "until": o["at"] + WAIT} for o in S["orders"]][:12],
            "open": [{"c": p["c"], "at": p["at"], "out": p["at"] + HOLD, "now": round(100 * LEV * p["now"], 1)} for p in S["open"]], "closed": [[x["c"], x["at"], round(100 * LEV * x["r"], 1), x["how"]] for x in S["closed"][-10:]][::-1], "notes": S["notes"][:10]}
