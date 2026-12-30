"""BOOK RULES (paper, judged forward only): readings and trades from the minute order books of Binance, Bybit and OKX (branch "book", rm/bookmin.py) and Binance's own 1-minute prices. Dec 30 2026. Study: docs_audit/studies/book_2026-12-30.
The invention phase and the forward judge both use THIS code. Nothing here can trade.
TIME    a recorded minute is the START of a round of reading; the reading itself can fall up to 45 seconds into the NEXT minute (found Dec 30: OKX prices held about 10% of the next minute's move, a hidden look into the future).
        So every book is used one full minute late (LAG): the decision at minute t uses the round of t-1 and prices of bars closed by t; the order goes out at the open of minute t+1, 1 to 2 minutes after the book was seen.
TAKER   buys at the ask, sells at the bid, 0.05% fee and 0.01% slippage each way (stop 0.03%): 0.12% and more a round trip.
MAKER   entry rests at the best price for 5 minutes and counts as filled only when the market trades THROUGH it (1.5 spreads beyond the open); fee 0.02%. No fill, no trade. The target is a resting order too: filled only when the price goes one spread beyond it, fee 0.02%.
        Stop and time exit always pay the taker's price. In the minute of the fill only the stop can be hit, never the target. Inside a minute that touches both, the stop counts."""
import gzip, io, json, os, time, zipfile
import numpy as np, pandas as pd
try: from numba import njit, prange
except ImportError:                                                     # the hourly run only looks (hourly, health) and has no numba; the judge's own job installs it
    prange = range
    def njit(f=None, **k): return f if f else (lambda g: g)
CO = ("BTC", "ETH", "SOL", "XRP", "BNB", "DOGE", "HYPE", "ZEC", "ADA", "SUI", "LINK", "AVAX"); VEN = ("binance", "bybit", "okx"); WAIT = 5; LAG = 1; DAY = 86400
# minutes held, stop in swings of `unit` minutes, target in swings (0 = none), arm and share of the best that is kept (0 = fixed stop), unit
SHAPES = {"M15": (15, 2., 2., 0., 0., 15), "M60": (60, 2., 2., 0., 0., 60), "H60": (60, 2., 0., 0., 0., 60), "H240": (240, 1.5, 0., 0., 0., 240), "FLUID": (240, 2., 0., 2., .6, 60)}
SMIN, SMAX = .003, .03

def readings(B, K):
    """B[venue][column] and K[column] = DataFrames, minute x coin, on one unbroken minute grid. Row t uses only books up to t and bars that closed by t. {name: DataFrame}"""
    B = {v: {k: x.shift(LAG) for k, x in q.items()} for v, q in B.items()}; F = {}; lg = lambda x: np.log(x.where(x > 0)); past = lambda x, n: x.shift(1).rolling(n, min_periods=max(3, n // 2)).mean()
    c = K["c"].shift(1); r1 = lg(c).diff(); sd = r1.rolling(240, min_periods=120).std(); F["_sd"] = sd                                                  # bar t-1 closes at t
    b, a = lg(B["binance"]["b02"]), lg(B["binance"]["a02"]); lean = b - a; pb, pa = b.diff(), a.diff(); mid = B["binance"]["mid"]; still = (lg(mid).diff().abs() < .5 * sd)
    F["bid left 5m"], F["ask left 5m"], F["bid left 60m"], F["ask left 60m"] = b - past(b, 5), a - past(a, 5), b - past(b, 60), a - past(a, 60)
    F["lean"], F["lean vs hour"], F["lean turn 1m"] = lean, lean - past(lean, 60), lean.diff(); F["bid pull 1m"], F["ask pull 1m"] = pb, pa; F["pull while price stands still"] = (pb - pa).where(still)
    F["lean 5m average"] = lean.rolling(5, min_periods=3).mean() - past(lean, 240); tot = lg(B["binance"]["b02"] + B["binance"]["a02"]); F["both sides left 60m"] = tot - past(tot, 60)
    wb, wa = lg(B["binance"]["b1"]), lg(B["binance"]["a1"]); F["wide lean vs hour"] = (wb - wa) - past(wb - wa, 60); F["front thinner than back, bid"] = (b - wb) - past(b - wb, 60); F["front thinner than back, ask"] = (a - wa) - past(a - wa, 60)
    X = {}
    for v in VEN[1:]: x, y = lg(B[v]["b02"]), lg(B[v]["a02"]); X[v] = (x, y)
    xb, xa = (X["bybit"][0] + X["okx"][0]) / 2, (X["bybit"][1] + X["okx"][1]) / 2; xl = xb - xa
    F["others: bid left 60m"], F["others: ask left 60m"], F["others: lean vs hour"] = xb - past(xb, 60), xa - past(xa, 60), xl - past(xl, 60); F["others: bid pull 1m"], F["others: ask pull 1m"] = xb.diff(), xa.diff()
    F["others lead: lean turn 5m"] = (xl - past(xl, 5)) - (lean - past(lean, 5)); al = sum((x - past(x, 60)) - (y - past(y, 60)) for x, y in [(b, a), *X.values()]) / 3; F["three books agree"] = al; F["three books agree, 5m"] = al.rolling(5, min_periods=3).mean()
    xm = (lg(B["bybit"]["mid"]) + lg(B["okx"]["mid"])) / 2 - lg(mid); F["others' price ahead"] = (xm - past(xm, 60)) / sd; ox = lg(B["okx"]["mid"]) - lg(B["bybit"]["mid"]); F["OKX ahead of Bybit"] = (ox - past(ox, 60)) / sd
    sp = B["binance"]["spr"]; F["spread vs hour"] = sp / past(sp, 60)
    for n in (1, 5, 15, 60): F[f"move {n}m"] = lg(c).diff(n) / (sd * n ** .5)
    v, tb = K["v"].shift(1), K["tb"].shift(1)
    for n in (1, 5, 60): F[f"buyers {n}m"] = tb.rolling(n).sum() / v.rolling(n).sum()
    F["volume 5m"] = v.rolling(5).mean() / v.rolling(240, min_periods=120).mean(); F["wildness 15m"] = r1.rolling(15).std() / sd
    hi, lo = K["h"].shift(1).rolling(60, min_periods=40).max(), K["l"].shift(1).rolling(60, min_periods=40).min(); F["place in hour"] = (c - lo) / (hi - lo)
    all_ = lambda s: pd.DataFrame(np.repeat(np.asarray(s, float)[:, None], len(c.columns), 1), c.index, c.columns); F["BTC move 5m"] = all_(F["move 5m"]["BTC"]); F["BTC lean vs hour"] = all_(F["lean vs hour"]["BTC"]); F["market lean vs hour"] = all_(F["lean vs hour"].mean(axis=1)); F["alone: lean vs market"] = F["lean vs hour"].sub(F["lean vs hour"].mean(axis=1), axis=0)
    ok = mid.notna() & sd.notna(); return {k: x.where(ok).replace([np.inf, -np.inf], np.nan) for k, x in F.items()}

@njit
def one(o, h, l, c, j, e, z, s, sd, hold, ks, kt, ka, keep, unit, maker):
    """(net result per dollar, minutes until filled, minutes held) of an order sent at the open of bar e; nan = not filled or prices end"""
    n = len(o); q = sd * unit ** .5; st = min(max(ks * q, SMIN), SMAX); tp = max(kt * q, .002) if kt > 0 else 0.
    if e >= n or not o[e, j] > 0 or not s > 0: return np.nan, 0, 0
    if maker:
        L = o[e, j] * (1 - z * s / 2); f = -1
        for k in range(e, min(e + WAIT, n)):
            if (l[k, j] <= o[e, j] * (1 - 1.5 * s)) if z > 0 else (h[k, j] >= o[e, j] * (1 + 1.5 * s)): f = k; break
        if f < 0: return np.nan, 0, 0
        E = L; fee = .0002
    else: f = e; E = o[e, j] * (1 + z * s / 2); fee = .0006
    lock = -st; best = 0.; out = s / 2 + .0006
    for k in range(f, f + hold):
        if k >= n or not c[k, j] > 0: return np.nan, 0, 0
        lo, hi, op = (l[k, j] / E - 1, h[k, j] / E - 1, o[k, j] / E - 1) if z > 0 else (1 - h[k, j] / E, 1 - l[k, j] / E, 1 - o[k, j] / E)
        if lo <= lock: return (min(lock, op) if k > f else lock) - fee - out - .0002, f - e, k - f + 1
        if tp > 0 and (k > f or not maker) and hi >= tp + (s if maker else 0.): return tp - fee - (.0002 if maker else out), f - e, k - f + 1
        if k > f or not maker: best = max(best, hi)
        if ka > 0 and best >= ka * q: lock = max(lock, keep * best)
    return z * (c[f + hold - 1, j] / E - 1) - fee - out, f - e, hold

@njit(parallel=True)
def every(o, h, l, c, S, SD, P, out):
    """every minute, coin, shape, taker/maker, long/short -> out[t, j, shape, maker, side]"""
    for t in prange(len(o) - 1):
        for j in range(o.shape[1]):
            if not SD[t, j] > 0: continue
            for w in range(len(P)):
                for m in range(2):
                    for d in range(2): out[t, j, w, m, d] = one(o, h, l, c, j, t + 1, 1. if d == 0 else -1., S[t, j], SD[t, j], int(P[w, 0]), P[w, 1], P[w, 2], P[w, 3], P[w, 4], P[w, 5], m)[0]
PAR = np.array([[float(x) for x in v] for v in SHAPES.values()])
growth = lambda r, x=6.: np.log1p(np.maximum(x * r, -.3 if x == 6. else -.3))

# ---- PRE-REGISTERED Dec 30 2026, frozen. name: (side, shape, ((reading, "low" / "high", limit), ...)) ----
START, DAYS, VERDICT = 1798675200, 56, "2027-02-27"                    # Dec 31 2026 00:00 UTC
RULES = {"Three-book dip": (1, "FLUID", (("three books agree", "high", .30440), ("move 60m", "low", -1.55370))), "Three-book crash": (1, "FLUID", (("three books agree, 5m", "high", .12037), ("move 60m", "low", -2.39114))),
         "Hollow top": (-1, "FLUID", (("front thinner than back, bid", "low", -.21636), ("place in hour", "high", .92647))), "Leaning away": (-1, "H240", (("lean 5m average", "low", -.38779), ("place in hour", "high", .98379))),
         "Last buyer": (-1, "H240", (("buyers 1m", "high", .93922), ("wildness 15m", "low", .50847))), "No floor": (-1, "FLUID", (("bid left 60m", "low", -.20412), ("buyers 5m", "high", .77408))),
         "Wall": (-1, "H240", (("ask left 60m", "high", .79160), ("buyers 5m", "low", .29737))), "Bitcoin leaves first": (-1, "H240", (("others: lean vs hour", "high", .19444), ("BTC lean vs hour", "low", -1.63246)))}
HOW = ("taker", "maker"); PLACES, STAKE = 3, 500.

def signals(F, name):
    m = None
    for k, way, x in RULES[name][2]: q = F[k] >= x if way == "high" else F[k] <= x; m = q if m is None else m & q
    return m.to_numpy()
def grid(books, prices, a, b):
    """long tables -> readings and arrays on the minutes a..b"""
    g = np.arange(a, b, 60); f = lambda d, k: d.pivot(index="t", columns="c", values=k).reindex(index=g, columns=list(CO)).astype(float)
    B = {v: {k: f(books[books.venue == v], k) for k in ("mid", "spr", "b02", "a02", "b1", "a1")} for v in VEN}; K = {k: f(prices, "close" if k == "c" else k) for k in ("o", "h", "l", "c", "v", "tb")}
    F = readings(B, K); return g, F, F.pop("_sd"), {k: x.to_numpy() for k, x in K.items()}, B["binance"]["spr"].shift(LAG).ffill(limit=30).to_numpy() / 1e4
def judge_day(books, prices, day):
    """{(rule|how): {"n","g","g15","r","all_n","all_g","sent"}} and the trades of one UTC day; books and prices must reach from the day before to 5 hours after it"""
    g, F, sd, K, S = grid(books, prices, day - DAY, day + DAY + 5 * 3600); sd = sd.where(F["lean"].notna()).to_numpy(); own = (g >= day) & (g < day + DAY); out = {}; tr = []
    names = list(SHAPES); Y = np.full((len(g), len(CO), len(SHAPES), 2, 2), np.nan); every(K["o"], K["h"], K["l"], K["c"], S, sd, PAR, Y)
    for n, (z, shape, _) in RULES.items():
        m = signals(F, n) & own[:, None] & (sd > 0); w = names.index(shape); d = 0 if z > 0 else 1
        for h in (0, 1):
            y = Y[:, :, w, h, d]; k = m & np.isfinite(y); r = y[k]; cs = m.any(0); o = own[:, None] & cs[None, :] & np.isfinite(y) & ~m
            out[f"{n}|{HOW[h]}"] = {"sent": int(m.sum()), "n": int(k.sum()), "g": float(growth(r).sum()), "g15": float(growth(r, 4.5).sum()), "r": float(r.sum()), "all_n": int(o.sum()), "all_g": float(growth(y[o]).sum())}
            for t, j in np.argwhere(k): _, wait, held = one(K["o"], K["h"], K["l"], K["c"], j, t + 1, float(z), S[t, j], sd[t, j], *[int(PAR[w, 0]), *PAR[w, 1:]], h); tr.append((f"{n}|{HOW[h]}", int(g[t]) + 60 * (1 + wait), int(g[t]) + 60 * (1 + wait + held), CO[j], round(float(y[t, j]), 6)))
    return out, sorted(tr, key=lambda x: x[1])
def account(A, trades, x=6.):
    """3 places, one a coin, each 30% of the money at the time of its order (isolated: never more than its margin)"""
    for _, a, b, c, r in trades:
        for q in [q for q in A["open"] if q[0] <= a]: A["eq"] += q[2]; A["open"].remove(q); A["low"] = min(A["low"], A["eq"])
        if len(A["open"]) >= PLACES or any(q[1] == c for q in A["open"]): continue
        A["open"].append([b, c, A["eq"] * max(x * r, -.3)]); A["n"] += 1; A["won"] += r > 0
    return A
def fresh(): return {"born": START, "days": {}, "acc": {f"{n}|{h}|{x}": {"eq": STAKE, "low": STAKE, "open": [], "n": 0, "won": 0} for n in RULES for h in HOW for x in (20, 15)}, "last": [], "errors": {}, "at": 0}
def add(S, day, out, trades):
    """a day is judged once, in order"""
    k = str(day); assert k not in S["days"] and (not S["days"] or day > max(map(int, S["days"]))); S["days"][k] = out
    for n in RULES:
        for h in HOW:
            t = [x for x in trades if x[0] == f"{n}|{h}"]
            for x, mult in ((20, 6.), (15, 4.5)): account(S["acc"][f"{n}|{h}|{x}"], t, mult)
    S["last"] = ([list(x) for x in trades if x[0].endswith("maker")][-20:] + S["last"])[:40]; return S
def score(S):
    """running numbers of the 16 tests, days as pieces"""
    from scipy.stats import t as Td
    R = []
    for n in RULES:
        for h in HOW:
            D = [d[f"{n}|{h}"] for d in S["days"].values()]; D = [d for d in D if d["n"]]; m = sum(d["n"] for d in D); e = {"rule": n, "how": h, "n": m, "sent": sum(d[f"{n}|{h}"]["sent"] for d in S["days"].values()), "days": len(D), "p": 1.0, "pdrift": 1.0, "g": None, "g15": None, "r": None}
            if m:
                s, c = np.array([d["g"] for d in D]), np.array([d["n"] for d in D]); g = s.sum() / m; e.update(g=100 * g, g15=100 * sum(d["g15"] for d in D) / m, r=100 * sum(d["r"] for d in D) / m)
                if len(D) >= 5:
                    pv = lambda x: float(Td.sf(x.sum() / np.sqrt(((x - x.mean()) ** 2).sum() * len(x) / (len(x) - 1) + 1e-18), len(x) - 1)); se = np.sqrt(len(D) / (len(D) - 1) * ((s - g * c) ** 2).sum()) / m; e["p"] = float(Td.sf(g / (se + 1e-12), len(D) - 1)); q = np.array([d["g"] - d["n"] * d["all_g"] / max(1, d["all_n"]) for d in D]); e["pdrift"] = pv(q)
            for x in (20, 15): a = S["acc"][f"{n}|{h}|{x}"]; e[f"eq{x}"] = round(a["eq"] + sum(q[2] for q in a["open"]), 2)
            R.append(e)
    o = sorted(range(len(R)), key=lambda i: R[i]["p"]); w = 0.
    for i, k in enumerate(o): w = max(w, min(1., R[k]["p"] * (len(R) - i))); R[k]["holm"] = w
    full = len(S["days"]) >= DAYS
    for e in R: e["verdict"] = None if not full else bool(e["g"] is not None and e["g"] > 0 and e["holm"] <= .05 and e["n"] >= 60 and e["days"] >= 20 and e["pdrift"] <= .05)
    return R

# ---- the lane: judges finished days only, from the branch "book" and Binance's public archive ----
RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/"; ARC = "https://data.binance.vision/data/futures/um/daily/klines/{c}USDT/1m/{c}USDT-1m-{d}.zip"
DIR = lambda: os.environ.get("RM_BOOKRULES_STATE", "bookrules_state"); iso = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t))
class NotYet(Exception): pass
def fetch(url):
    import requests
    for i in range(3):
        try: r = requests.get(url, timeout=40)
        except Exception as e:
            if i == 2: raise
            continue
        if r.status_code == 404: raise NotYet(url[-50:])
        if r.status_code == 200: return r.content
        time.sleep(2)
    raise IOError(f"HTTP {r.status_code}")
def load(day, get=fetch):
    from concurrent.futures import ThreadPoolExecutor as P
    hours = [day - DAY + 3600 * i for i in range(53)]; gone = []
    def b(h):
        try: return pd.read_parquet(io.BytesIO(get(RAW + time.strftime("book/book/%Y-%m-%d/%H.parquet", time.gmtime(h))))).astype({"c": str, "venue": str})
        except NotYet: gone.append(h); return None
    def k(a):
        z = zipfile.ZipFile(io.BytesIO(get(ARC.format(c=a[0], d=iso(a[1]))))); x = pd.read_csv(z.open(z.namelist()[0]), header=None, low_memory=False); x = x[pd.to_numeric(x[0], errors="coerce").notna()].astype(float)
        return pd.DataFrame({"t": (x[0] // 1000).astype("int64"), "c": a[0], "o": x[1], "h": x[2], "l": x[3], "c_": x[4], "v": x[7], "tb": x[10]})
    with P(8) as X: K = pd.concat(X.map(k, [(c, day + i * DAY) for c in CO for i in (-1, 0, 1)])); B = [x for x in X.map(b, hours) if x is not None]
    if len(gone) > 6: raise NotYet(f"{len(gone)} hours of the book are missing")                          # a hole in the record stays a hole: those minutes simply give no signal
    K = K.rename(columns={"c_": "close"}); return pd.concat(B).drop_duplicates(["t", "c", "venue"]), K
def run(S, now, get=fetch):
    S = json.loads(json.dumps(S)) if S else fresh(); S["errors"] = {}; S["at"] = int(now); day = max(map(int, S["days"]), default=START - DAY) + DAY; n = 0
    while len(S["days"]) < DAYS and day + 2 * DAY <= now and n < 3:
        try: B, K = load(day, get)
        except NotYet as e:
            if now - day > 5 * DAY: S["errors"][iso(day)] = f"still not complete: {str(e)[:80]}"
            break
        add(S, day, *judge_day(B, K, day)); day += DAY; n += 1
    return S
def view(S):
    R = score(S); return {"at": S["at"], "start": START, "days": len(S["days"]), "of": DAYS, "verdict": VERDICT, "last": max(map(int, S["days"]), default=None), "errors": S["errors"], "rules": [{k: (round(x, 4) if isinstance(x, float) else x) for k, x in e.items()} for e in R], "trades": S["last"][:12]}
def hourly(R, log=print):
    """the hourly run only LOOKS"""
    from .inventions import look
    V = look(RAW + "bookrules/live.json")
    if V.get("at") and V["at"] >= ((R.get("bookrules") or {}).get("at") or 0): R["bookrules"] = V
    log(f"book rules: {V.get('days')} of {V.get('of')} days judged")
def health(R, now=None):
    now = now or time.time(); V = R.get("bookrules") or {}
    if not V.get("at"): return now < START + 3 * DAY, "8 rules (taker and maker) wait for their first new day, Dec 31"
    late = (now - (V["last"] or START - DAY)) / DAY; bad = ([f"last looked {(now - V['at']) / 3600:.0f} h ago"] if now - V["at"] > 20 * 3600 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else []) + ([f"newest judged day is {late:.0f} days old"] if late > 5.5 and V["days"] < V["of"] else [])
    b = max((e for e in V["rules"] if e.get("n")), key=lambda e: e["eq20"], default=None)
    return not bad, "; ".join(bad) or f"day {V['days']} of {V['of']}, verdict {V['verdict']}" + (f"; ahead for now (decides nothing): {b['rule']} as {b['how']}, $500 is ${b['eq20']:,.0f} at 20x" if b else "")
def main():
    d = DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz"); S = json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S = run(S, time.time())
    with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(S, separators=(",", ":")).encode())
    os.replace(p + ".tmp", p); V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"book rules: {V['days']} of {V['of']} days judged, errors {V['errors'] or 'none'}")
if __name__ == "__main__": main()
