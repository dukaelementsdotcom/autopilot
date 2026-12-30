"""SUREST FIRST (paper only, forward only): the Sheriff with a Shield, every birth and Seoul's door in one account. Study: docs_audit/studies/onepercent_2026-12-25. Its own job, its own branch ("sheriff").

SHERIFF Every full hour: which coins of the whole market have just crossed 10, 15, 20, 30 or 45% up or down in 24 hours, for the first time in 48? Who HOLDS such a coin (Binance's long/short ratios of all accounts
        and of the largest, open positions, aggressive buying) says what comes next. A learner taught on 82,000 such moments (2022 to November 2026, rm/sheriff_model.json.gz) predicts the net result of six
        trades: long or short, 10/8/24, 15/8/48 or 8/4/24 (target %, stop %, hours). 1% or more = a wish.
BIRTH   24 hours after the first hour of a coin's first Binance contract: short, 15/5/72. Counted as 2% sure. Coins only, no shares (decided before the first trade; the study's births had shares among them).
DOOR    a trade the lane "Seoul Opens the Door" has just opened: short, 5/5/12. Counted as 2% sure.
SHIELD  every trade has an equal and opposite leg in ten large coins, opened and closed with it.
RULE    (frozen Dec 25 2026; a changed rule = a new name, never an edit) the surest wish first, at most four trades, at most three on one side, one a coin.
START   the first 72 hours the Sheriff only looks (it needs the count of the market's violent moves); births and doors trade at once.
PAST    2025 to November 2026 on hourly prices with 0.45% costs a trade: +0.87% a trade, 15 a week on 5.5 days, 2026 alone +0.66%. Independent review: real, but too rosy; expect about +0.4%.
FILL    Bitget's screen at the moment of the decision: bid for a short, ask for a long, 0.05% worse; the shield at the middle price. Stops on 1-minute prices, before the target, a jump is filled at the jump, 0.1% worse.
        Fees 0.06% each time on both legs, both tolls as really charged. A reading more than 25 minutes after the hour is missed, never filled from the past.
SIZE    30% of the paper account as margin at 10x on both legs, four places of 7.5%: 37.5% of the account in the coin and the same in the shield. Both legs share their margin.
TWIN    the same trades in a second account of $500 at Blitz's size: 30% margin at 20x on both legs (owner, Dec 25: better gains). It decides nothing; past 2025 - November 2026: +34% a month, deepest fall 80%.
EXAM    its own 5%: judged at 60, 120, 180 ... trades, a week counts once, the looks spend 6 / (pi^2 k^2), at least 8 weeks. PASS = 5% and above 0. LOSER = 120 or more trades and 95% sure it loses."""
import gzip, json, math, os, re, statistics as st, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor
import rm.inventions as I

H, DAY, MIN = 3600, 86400, 60
FEEDS = ("https://btc-relay-two.vercel.app/api/live",)                                    # only the backup relay: the other one stands before it in the live system's own line
SEOUL = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/inventions/live.json"
ARCHIVE = "https://s3-ap-northeast-1.amazonaws.com/data.binance.vision?delimiter=/&prefix=data/futures/um/daily/klines/"
TEN = ("ETH", "SOL", "XRP", "DOGE", "ADA", "AVAX", "LINK", "LTC", "DOT", "BCH")
STEPS, QUIET, BIG, BAR, SURE = (.10, .15, .20, .30, .45), 48, 2e7, .01, .02
PLACES, SIDE, PART, LEV, START, MINVOL = 4, 3, .075, 10, 500.0, 1e6
FEE, SLIP, STOPSLIP, LATE, NEED, ASK, EVERY, WARM = .0006, .0005, .001, 25 * MIN, 60, 60, 60, 72 * H
EXIT = {"birth": (.15, .05, 72), "door": (.05, .05, 12)}
NOT = set("BTC USDC USDE PAXG XAUT XAU XAG XPT XPD BTCDOM DEFI USTC STABLE FOOTBALL BLUEBIRD".split())
NAME, WHAT = "Surest First", "Every coin that has just made a violent move: who holds it decides whether it is bought or shorted, always with a shield of ten large coins against it. Together with every newborn contract and Seoul's openings; the surest trade goes first"
PAST = [1494, .87]; EXPECT = "+0.4%, with falls as deep as 50%"
DIR = lambda: os.environ.get("RM_SHERIFF_STATE", "sheriff_state")
hm = lambda t: time.strftime("%b %d %H:%M", time.gmtime(t))

# ── the learner ──────────────────────────────────────────────────────────────────────────────────────
_M = None
def model():
    global _M
    if _M is None:
        with gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sheriff_model.json.gz"), "rt") as f: _M = json.load(f)
    return _M
def _tree(T, x):
    k = 0
    while True:
        n = T[k]
        if n[0] == -1: return n[1]
        v = x[n[0]]; miss = v is None or v != v
        if miss and n[5] == 1: k = n[2] if n[4] else n[3]
        else: k = n[2] if (0.0 if miss else v) <= n[1] else n[3]
def predict(x):
    """expected net result of each of the six trades"""
    return [sum(sum(_tree(T, x) for T in s) for s in A) / len(A) for A in model()["trees"]]

# ── readings of one coin, from what the feed answers ─────────────────────────────────────────────────
def log_(a, b=1.0): return math.log(a / b) if a and b and a > 0 and b > 0 else None
def sub(a, b): return a - b if a is not None and b is not None else None
def events(k, hour):
    """k = finished hourly candles [t, o, h, l, c, coins, coins bought aggressively]; the steps crossed for the first time in 48 hours in the hour that has just ended: (signed step, move) or None"""
    d = {x[0]: x for x in k}; last = hour - H
    if last not in d or len(k) < 73: return None
    def move(t): return d[t][4] / d[t - DAY][4] - 1 if t in d and t - DAY in d and d[t - DAY][4] > 0 else None
    def usd(t): return sum(d[u][5] * d[u][4] for u in range(t - DAY + H, t + H, H) if u in d)
    m = move(last)
    if m is None or usd(last) < BIG: return None
    sg = 1 if m > 0 else -1; age0 = k[0][0] + 72 * H if len(k) < 90 else 0; best = None                                # a young contract counts from its 73rd hour
    for s in STEPS:
        if sg * m < s: break
        if not any((lambda v: v is not None and sg * v >= s and usd(t) >= BIG and t >= age0)(move(t)) for t in range(last - QUIET * H, last, H)): best = sg * s
    return (best, m) if best else None

def readings(k, m, hour, step, W):
    """W = the market: closes of 169 hours {coin: {hours back: price}}, highest price of 30 days, counts, middle moves, middle crowd"""
    d = {x[0]: x for x in k}; i = hour - H; B = [d[t] for t in range(i - 23 * H, i + H, H) if t in d]; c = d[i][4]; at = lambda n: d[i - n * H][4] if i - n * H in d else None
    usd = lambda x: x[5] * x[4]; buy = lambda x: x[6] * x[4]; v24 = sum(map(usd, B)); v3 = sum(map(usd, B[-3:])); old = sum(usd(d[t]) for t in range(i - 95 * H, i - 23 * H, H) if t in d)
    hh, ll = max(x[2] for x in B), min(x[3] for x in B); C = [at(n) for n in range(24, -1, -1)]; r = [math.log(b / a) for a, b in zip(C, C[1:]) if a and b]; mv = c / at(24) - 1
    R = {"move": mv, "last1": c / at(1) - 1 if at(1) else None, "last3": c / at(3) - 1 if at(3) else None, "surge": v24 / max(old / 3, 1), "late": v3 / max(v24, 1), "vol24": v24, "take24": sum(map(buy, B)) / max(v24, 1), "take3": sum(map(buy, B[-3:])) / max(v3, 1),
         "move7d": W["c7"](c), "place": (c - ll) / max(hh - ll, 1e-12), "btc24": W["btc24"], "jump": max(map(abs, r)) / max(sum(map(abs, r)), 1e-9), "fromhigh": c / max(hh, W["high"] or 0) - 1, "step": step}
    S = {j: [(x[0], x[j]) for x in sorted(m, key=lambda x: x[0]) if x[j] is not None and x[0] <= hour - 300] for j in range(1, 6)}                          # 1 open positions $, 2 all accounts, 3 largest accounts, 4 their positions, 5 takers
    def near(j, back):
        L = [v for t, v in S[j] if t <= hour - back and t > hour - back - 2 * H]; return L[-1] if L else None
    px = lambda back: at(round(back / H)) if back else c
    z, y, w = [{j: near(j, b) for j in range(1, 6)} for b in (300, DAY - 300, 3 * H)]; coins = lambda q, n: q[1] / px(n * H) if q[1] and px(n * H) else None
    a, b, e = coins(z, 0), coins(y, 23), coins(w, 3); tk = [math.log(min(max(v, .05), 20)) for t, v in S[5] if t > hour - 300 - 36 * 300]
    cr, bg = log_(z[2]), log_(z[4]); R.update(oi24=a / b - 1 if a and b else None, oi3=a / e - 1 if a and e else None, oi_vol=z[1] / v24 if z[1] and v24 else None, crowd=cr, crowd24=log_(z[2], y[2]), big=bg, big24=log_(z[4], y[4]), topacc=log_(z[3]), big_crowd=sub(bg, cr),
             big_crowd24=sub(log_(z[4], y[4]), log_(z[2], y[2])), crowd3=log_(z[2], w[2]), big3=log_(z[4], w[4]), taker3=sum(tk) / len(tk) if tk else None)
    R.update({n: W[n] for n in ("ups24", "ups72", "downs24", "downs72", "mid24", "mid7", "btc7")}, rel24=sub(mv, W["mid24"])); return R

# ── asking ───────────────────────────────────────────────────────────────────────────────────────────
def web(url, wait=20, raw=False):
    with urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "research-machine/1.0"}), timeout=wait) as r: return r.read().decode() if raw else json.load(r)
def feed(names, stop, clock=time.time, ask=web, tag=0):
    """{coin: {k, m}} from the price relays, eight coins a question; a coin that did not answer is missing, one without a contract comes back empty"""
    out = {}
    def part(P):
        for u in FEEDS:
            left = stop - clock()
            if left < 3: return {}
            try: x = ask(u + "?" + urllib.parse.urlencode({"coins": ",".join(P), "pages": 1, "kl": 96, "h": tag}), min(45, left))
            except Exception: continue
            g = x.get("coins") or {}
            if g or not x.get("errors"): return g
        return {}
    with ThreadPoolExecutor(3) as ex:
        for g in ex.map(part, [names[i:i + 8] for i in range(0, len(names), 8)]): out.update(g)
    return out
def binance_name(c): return {"PEPE": "1000PEPE", "SHIB": "1000SHIB", "BONK": "1000BONK", "FLOKI": "1000FLOKI", "LUNC": "1000LUNC", "SATS": "1000SATS", "RATS": "1000RATS", "CAT": "1000CAT", "XEC": "1000XEC", "WHY": "1000WHY", "CHEEMS": "1000CHEEMS", "MOG": "1000000MOG", "BOB": "1000000BOB"}.get(c, c)

# ── the record ───────────────────────────────────────────────────────────────────────────────────────
def fresh(now): return {"born": int(now), "hour": 0, "on": {}, "cold": {}, "log": [], "crowds": [], "names": [], "births": {}, "asked": {}, "doors": [], "open": [], "closed": [], "eq": START, "peak": START, "dd": 0.0, "eq20": START, "peak20": START, "dd20": 0.0, "n": 0, "wins": 0, "sum": 0.0, "by": {}, "days": [], "weeks": {}, "wishes": 0, "full": 0, "missed": 0, "fails": 0, "looks": [], "status": "running", "read": None, "notes": [], "errors": {}, "ats": []}
def say(S, now, text): S["notes"] = ([{"t": int(now), "text": text}] + S["notes"])[:40]

def boot(P, hour, Q, rwa, stop, bars=I.candles, clock=time.time):
    """closes of the last 169 hours of every coin on Bitget; first run, and whenever hours are missing"""
    names = sorted((c for c in Q if not rwa.get(c, 1)), key=lambda c: -Q[c][3])[:450]
    got = I.many({c: (lambda c=c: bars(c, "1H", hour - 170 * H, hour)) for c in names}, stop, 8)
    P.clear(); P.update({c: {str(x[0] // H): float(f"{x[4]:.5g}") for x in B} for c, B in got.items()}); return P
def boot_log(S, P, hour, Q):
    """the violent moves of the last 80 hours as Bitget saw them: only counted, never traded; from now on Binance's own are added"""
    out = []
    for c, p in P.items():
        if c in NOT or c not in Q or Q[c][3] < BIG / 5: continue
        mv = {}
        for t in range(hour // H - 130, hour // H):
            a, b = p.get(str(t)), p.get(str(t - 24))
            if a and b: mv[t] = a / b - 1
        for t in range(hour // H - 80, hour // H):
            if t not in mv: continue
            m = mv[t]; sg = 1 if m > 0 else -1; q = [s for s in STEPS if sg * m >= s and not any(sg * mv.get(u, 0) >= s for u in range(t - QUIET, t))]
            if q: out.append([(t + 1) * H, c, sg * q[-1]])
    S["log"] = sorted(out)
def keep_prices(P, hour, Q, rwa):
    h = str(hour // H - 1)
    for c, q in Q.items():
        if not rwa.get(c, 1) and (c in P or q[3] >= 2e5): P.setdefault(c, {})[h] = float(f"{(q[0] + q[1]) / 2:.5g}")
    for c in list(P):
        P[c] = {k: v for k, v in P[c].items() if int(k) >= hour // H - 170}
        if not P[c]: del P[c]
def market(P, S, hour, Q, rwa):
    """the state of the whole market; the middle coin = of the 125 most traded"""
    h = hour // H - 1; g = lambda c, n: P.get(c, {}).get(str(h - n)); top = sorted((c for c in P if c in Q and not rwa.get(c, 1)), key=lambda c: -Q[c][3])[:125]
    def mid(n): L = [g(c, 0) / g(c, n) - 1 for c in top if g(c, 0) and g(c, n)]; return st.median(L) if len(L) >= 40 else None
    b = lambda n: g("BTC", 0) / g("BTC", n) - 1 if g("BTC", 0) and g("BTC", n) else None; cnt = lambda sg, n: sum(1 for t, c, s in S["log"] if t > hour - n * H and s * sg > 0)
    return {"mid24": mid(24), "mid7": mid(168), "btc24": b(24), "btc7": b(168), **{f"{a}{n}": cnt(sg, n) for a, sg in (("ups", 1), ("downs", -1)) for n in (24, 72)}}

def month(c): return I.get("candles", symbol=c + "USDT", granularity="1D", limit=30)
def wishes(S, P, Q, now, hour, rwa, stop, get=feed, days=month, clock=time.time):
    """the Sheriff's round: candidates by Bitget's prices, the exact rule and the readings on Binance's own"""
    h = str(hour // H - 1); b = str(hour // H - 25); cand = []
    for c, p in P.items():
        if c in NOT or c not in Q or rwa.get(c, 1) or Q[c][3] < 3e5 or not p.get(h) or not p.get(b) or hour < S["cold"].get(c, 0): continue
        m = p[h] / p[b] - 1; sg = 1 if m > 0 else -1; new = [s for s in STEPS if sg * m >= s - .012 and hour - S["on"].get(f"{c}|{sg * s}", 0) > QUIET * H]
        if new: cand.append((abs(m), c))
    cand = [c for _, c in sorted(cand, reverse=True)[:ASK]]; name = {binance_name(c): c for c in cand}; X = get(list(name), stop, clock, tag=hour) if cand else {}
    if len(cand) >= 5 and len(X) < .3 * len(cand): raise RuntimeError(f"the price feed knows {len(X)} of {len(cand)} moving coins")
    found = []
    for n, v in X.items():
        c = name[n]
        if len(v["k"]) < 25: S["cold"][c] = hour + 6 * H; continue                                  # not on Binance: asked again in six hours. Too small there: again next hour
        e = events(v["k"], hour); d = {x[0]: x for x in v["k"]}
        if hour - H not in d or abs(d[hour - H][4] / d[hour - 25 * H][4] - 1 if hour - 25 * H in d else 0) < STEPS[0] or not e: continue
        found.append((c, v, *e))
    keep = json.dumps([S["log"], S["on"]])
    try: return _wishes(S, P, Q, now, hour, rwa, stop, days, cand, found)
    except Exception: S["log"], S["on"] = json.loads(keep); raise                                  # the next run may try the same hour again
def _wishes(S, P, Q, now, hour, rwa, stop, days, cand, found):
    h = str(hour // H - 1)
    for c, v, s, m in found:
        S["log"].append([hour, c, s])
        for q in STEPS:
            if q <= abs(m): S["on"][f"{c}|{q if m > 0 else -q}"] = hour
    S["log"] = [x for x in S["log"] if x[0] > hour - 80 * H]; S["cold"] = {c: t for c, t in S["cold"].items() if t > hour}; S["on"] = {k: t for k, t in S["on"].items() if hour - t <= (QUIET + 2) * H}; M = market(P, S, hour, Q, rwa); out = []
    high = I.many({c: (lambda c=c: [max(float(x[2]) for x in days(c))]) for c, *_ in found}, stop, 6) if found else {}
    rows = []
    for c, v, s, m in found:
        old = P[c].get(str(hour // H - 169)); px = P[c].get(h); W = {**M, "c7": (lambda x, old=old, px=px: px / old - 1 if old and px else None), "high": (high.get(c) or [0])[0] * v["k"][-1][4] / px if px else 0}
        r = readings(v["k"], v["m"], hour, s, W)
        if r["crowd"] is None: say(S, now, f"{c} moved {100 * m:+.0f}%, but who holds it is unknown: left out"); continue
        rows.append((c, r, m))
    S["crowds"] = [x for x in S["crowds"] + [[hour, r["crowd"]] for _, r, _ in rows] if x[0] > hour - 72 * H]; L = [x[1] for x in S["crowds"]]; mc = st.median(L) if len(L) >= 5 else None; col = model()["columns"]
    for c, r, m in rows:
        r["midcrowd"], r["relcrowd"] = mc, sub(r["crowd"], mc); p = predict([r[n] for n in col]); k = max(range(6), key=p.__getitem__)
        if p[k] >= BAR: s, *ex = model()["actions"][k]; out.append({"c": c, "s": int(s), "x": ex, "sure": round(p[k], 5), "kind": "sheriff", "why": f"moved {100 * m:+.0f}%, {math.exp(r['crowd']) / (1 + math.exp(r['crowd'])) * 100:.0f}% of the accounts are long"})
    S["read"] = [int(now), len(cand), len(found), len(out)]
    if now - S["born"] < WARM:                                                                     # the counts of the market's violent moves need three days of Binance's own; until then it only looks
        for w in out: say(S, now, f"still learning the market until {hm(S['born'] + WARM)} UTC: would have {'bought' if w['s'] > 0 else 'shorted'} {w['c']} ({100 * w['sure']:.1f}% sure)")
        return []
    return out

def births(S, now, hour, Q, stop, get=feed, clock=time.time, ask=web, rwa=None):
    """newborn Binance contracts: names in Binance's public archive we have not seen, and new Bitget names; the birth is the first hour the feed knows"""
    if True:                                                                                        # the archive shows a new name about ten hours after midnight UTC: looked at every hour
        try:
            L, mark = [], ""
            for _ in range(4):
                x = ask(ARCHIVE + (f"&marker={mark}" if mark else ""), 20, True); L += re.findall(r"<Prefix>data/futures/um/daily/klines/([A-Z0-9]+)USDT/</Prefix>", x); n = re.search(r"<NextMarker>([^<]+)</NextMarker>", x); mark = urllib.parse.quote(n.group(1)) if n else ""
                if not mark: break
            if len(L) > 400: new = set(L) - set(S["names"]) if S["names"] else set(); S["names"] = sorted(set(S["names"]) | set(L)); [S["births"].setdefault(c, 0) for c in new if len(new) <= 12]
        except Exception as e: S["errors"]["births"] = type(e).__name__
    for c in Q:
        if S.get("bitget") and c not in S["bitget"] and binance_name(c) not in S["names"]: S["births"].setdefault(binance_name(c), 0)      # often on both exchanges the same day
    S["bitget"] = sorted(set(S.get("bitget") or []) | set(Q)); ask_ = [c for c, t in S["births"].items() if t == 0][:16]; X = get(ask_, stop, clock, tag=hour) if ask_ else {}
    for c, v in X.items():
        if not v["k"]: continue                                                                    # not on Binance (yet)
        if len(v["k"]) < 90: S["births"][c] = v["k"][0][0]
        else: del S["births"][c]                                                                   # an old contract
    S["births"] = {c: t for c, t in S["births"].items() if t == 0 and S.setdefault("asked", {}).setdefault(c, hour) > hour - 4 * DAY or t > hour - 3 * DAY}; S["asked"] = {c: t for c, t in S["asked"].items() if c in S["births"]}
    return [{"c": b, "s": -1, "x": list(EXIT["birth"]), "sure": SURE, "kind": "birth", "why": f"its first Binance contract is 24 hours old"} for c, t in S["births"].items() if t and hour - t == DAY for b in [next((n for n in (c, re.sub(r"^1(000)+", "", c)) if n in Q), None)] if b and b not in NOT and not (rwa or {}).get(b, 0)]

def doors(S, now, ask=web):
    """trades the Seoul lane opened in the last 20 minutes"""
    try: V = (ask(SEOUL, 12) or {}).get("seoul") or {}
    except Exception: S["errors"]["door"] = "the Seoul lane could not be read"; return []
    out = []
    for p in V.get("open") or []:
        k = f"{p['c']}|{p['at']}"
        if k in S["doors"] or now - p["at"] > 20 * MIN: continue
        S["doors"] = (S["doors"] + [k])[-60:]; out.append({"c": p["c"], "s": -1, "x": list(EXIT["door"]), "sure": SURE, "kind": "door", "why": f"its first won market opened on {p['ex']}"})
    return out

def ten(Q):
    if any(c not in Q for c in TEN): raise LookupError("a shield coin has no price")
    return [round((Q[c][0] + Q[c][1]) / 2, 10) for c in TEN]
def shield(a, b): return sum(y / x - 1 for x, y in zip(a, b)) / len(a)

def enter(S, Q, now, W):
    """the surest first"""
    for w in sorted(W, key=lambda w: -w["sure"]):
        c, s = w["c"], w["s"]; S["wishes"] += 1; q = Q.get(c); no = None
        if S["status"] == "retired": return
        if not q: no = "no price"
        elif (q[1] - q[0]) / q[0] > I.WIDE: no = f"the spread is {100 * (q[1] - q[0]) / q[0]:.2f}%"
        elif q[3] < MINVOL: no = f"it trades only ${q[3] / 1e6:.1f}m a day on Bitget"
        elif any(p["c"] == c for p in S["open"]): no = "it is already traded"
        elif len(S["open"]) >= PLACES: no = "four trades are running"
        elif sum(p["s"] == s for p in S["open"]) >= SIDE: no = f"three {'longs' if s > 0 else 'shorts'} are running"
        if no: S["full"] += "running" in no; say(S, now, f"{c}: {w['kind']} wanted to {'buy' if s > 0 else 'short'} ({100 * w['sure']:.1f}% sure), but {no}"); continue
        S["open"].append({"c": c, "s": s, "x": w["x"], "kind": w["kind"], "sure": w["sure"], "at": int(now), "out": int(now // H * H + w["x"][2] * H), "in": round((q[1] * (1 + SLIP)) if s > 0 else (q[0] * (1 - SLIP)), 12), "ten": ten(Q), "stake": round(S["eq"] * PART, 2), "stake20": round(S.get("eq20", S["eq"]) * PART, 2), "seen": int(now) // MIN * MIN + MIN, "now": 0.0})
        say(S, now, f"{'bought' if s > 0 else 'shorted'} {c} with its shield ({w['kind']}, {100 * w['sure']:.1f}%): {w['why']}")

def toll(name, a, b): return sum(I.f_(x.get("fundingRate")) for x in I.get("history-fund-rate", symbol=name + "USDT", pageSize=100) or [] if a < int(x["fundingTime"]) // 1000 <= b)
def follow(S, Q, now, bars=I.candles, fund=toll):
    keep, memo = [], {}; T = ten(Q)
    for p in S["open"]:
        s, (tp, sl, _), out = p["s"], p["x"], None; up, dn = p["in"] * (1 + s * tp), p["in"] * (1 - s * sl)                    # target, stop
        try: B = bars(p["c"], "1m", p["seen"], min(int(now) // MIN * MIN, p["out"] + MIN)) if now >= p["seen"] + MIN else []
        except Exception as e: S["errors"]["prices"] = type(e).__name__; B = []
        for t, o, h, l, c in B:
            if t < p["seen"]: continue
            if t >= p["out"]: out = (o * (1 - s * SLIP), t, "time"); break
            if (l <= dn) if s > 0 else (h >= dn): q = min(o, dn) if s > 0 else max(o, dn); out = (q * (1 - s * STOPSLIP), t, "stop"); break
            if (h >= up * 1.0002) if s > 0 else (l <= up * .9998): out = (up, t, "target"); break
            p["seen"] = t + MIN; p["px"] = c
        if not out and now > p["out"] + 3 * H: out = ((Q[p["c"]][0 if s > 0 else 1] if p["c"] in Q else p.get("px", p["in"])), int(now), "late")
        T_ = T                                                                                     # the shield is closed at the price seen by this run, a few minutes after the coin; after a silent spell at the coin's own minute
        if out and out[2] != "late" and now - out[1] > 15 * MIN:
            try: T_ = [bars(c, "1m", out[1], out[1] + 5 * MIN)[0][1] for c in TEN]
            except Exception as e:
                if now < p["out"] + DAY: S["errors"]["prices"] = type(e).__name__; keep.append(p); continue
        sh = -s * shield(p["ten"], T_); p["now"] = round(s * ((sum(Q[p["c"]][:2]) / 2 if p["c"] in Q else p.get("px", p["in"])) / p["in"] - 1) + sh, 6)
        if not out: keep.append(p); continue
        try:
            f = -s * fund(p["c"], p["at"], out[1]); g = 0.0
            for c in TEN:
                k = (c, p["at"], out[1])
                if k not in memo: memo[k] = fund(c, p["at"], out[1])
                g += s * memo[k] / len(TEN)
        except Exception as e:
            if now < min(out[1] + 6 * H, p["out"] + DAY): S["errors"]["tolls"] = type(e).__name__; keep.append(p); continue
            f = g = 0.0; say(S, now, f"{p['c']}: its tolls could not be read, booked without them")
        coin = s * (out[0] / p["in"] - 1) + f - 2 * FEE; guard = sh + g - 2 * FEE - .0002; book(S, p, coin, guard, out, now)
    S["open"] = keep; m = S["eq"] + sum(p["stake"] * max(LEV / 2 * p["now"], -1.0) for p in keep); S["peak"] = max(S["peak"], m); S["dd"] = round(max(S["dd"], 1 - m / S["peak"]), 4)
    m = S.setdefault("eq20", S["eq"]) + sum(p.get("stake20", p["stake"]) * max(LEV * p["now"], -1.0) for p in keep); S["peak20"] = max(S.setdefault("peak20", m), m); S["dd20"] = round(max(S.setdefault("dd20", 0.0), 1 - m / S["peak20"]), 4)

def book(S, p, coin, guard, out, now):
    """r = per dollar of the coin; a place's margin carries two legs at 10x, so it earns five times r"""
    r = coin + guard; S["n"] += 1; S["wins"] += r > 0; S["sum"] = round(S["sum"] + r, 8); w = S["weeks"].setdefault(str(p["at"] // (7 * DAY)), [0.0, 0]); w[0] += r; w[1] += 1; b = S["by"].setdefault(p["kind"], [0, 0.0]); b[0] += 1; b[1] = round(b[1] + r, 8)
    if p["at"] // DAY not in S["days"]: S["days"] = (S["days"] + [p["at"] // DAY])[-2000:]
    S["eq"] = round(max(S["eq"] + p["stake"] * max(LEV / 2 * r, -1.0), .01), 2)
    S["eq20"] = round(max(S.get("eq20", START) + p.get("stake20", p["stake"]) * max(LEV * r, -1.0), .01), 2)                    # twice the leverage: ten times r on the margin of both legs
    S["closed"] = (S["closed"] + [{"c": p["c"], "s": p["s"], "kind": p["kind"], "sure": p["sure"], "at": p["at"], "exit": out[1], "in": p["in"], "out": out[0], "how": out[2], "coin": round(coin, 6), "shield": round(guard, 6), "r": round(r, 6), "eq": S["eq"]}])[-1500:]
    say(S, now, f"closed {p['c']} ({out[2]}): {100 * r:+.2f}% after costs, {100 * LEV / 2 * r:+.1f}% on its margin"); judge(S, now)

def judge(S, now):
    k = S["n"] // EVERY
    if S["status"] != "running" or not k or S["n"] % EVERY: return
    p = I.block_p(S["weeks"]); m = S["sum"] / S["n"]; S["looks"].append({"k": k, "n": S["n"], "mean": round(m, 6), "p": round(p, 6), "pLook": round(min(1.0, p * math.pi ** 2 * k * k / 6), 6), "weeks": len(S["weeks"])})
    if S["looks"][-1]["pLook"] <= .05 and m > 0 and len(S["weeks"]) >= 8: S["status"] = "passed"; say(S, now, f"PASSED its exam: {100 * m:+.2f}% a trade over {S['n']} trades")
    elif S["n"] >= 2 * EVERY and m < 0 and p >= .95: S["status"] = "retired"; say(S, now, f"stopped: it loses ({100 * m:+.2f}% a trade over {S['n']} trades)")

def run(S, P, now, fetch=I.get, get=feed, bars=I.candles, fund=toll, ask=web, days=month, clock=time.time, stop=None):
    """one 5-minute look; P = prices, a file of its own that only changes once an hour. True = P changed"""
    S = json.loads(json.dumps(S)) if S else fresh(now); stop = stop or clock() + 140; S["errors"] = {}
    def timed(fn):
        def f(*a, **k):
            if clock() > stop: raise TimeoutError("out of time")
            return fn(*a, **k)
        return f
    raw = ask; bars, fund, days = timed(bars), timed(fund), timed(days)
    ask = timed(lambda u, wait=20, raw_=False: raw(u, max(1.0, min(wait, stop - clock())), raw_))
    info = S.setdefault("info", {}); changed = False
    if now - info.get("at", 0) > 6 * H: S["info"] = info = {"at": int(now), "rwa": {x["symbol"][:-4]: int(x.get("isRwa") == "YES") for x in fetch("contracts")}}
    rwa = info["rwa"]; Q = I.quotes(fetch("tickers"))
    if len(Q) < 200: raise RuntimeError(f"only {len(Q)} prices")
    try: follow(S, Q, now, bars, fund)
    except LookupError as e: S["errors"]["shield"] = str(e)
    hour = int(now) // H * H; W = doors(S, now, ask)
    if S["hour"] < hour:
        have = sum(1 for n in range(1, 169) if str(hour // H - 1 - n) in P.get("BTC", {}))
        if now - hour > LATE:
            S["missed"] += 1; S["hour"] = hour; say(S, now, f"missed the reading of {hm(hour)} UTC")
        elif stop - clock() >= NEED:
            gone = (hour - S["hour"]) // H - 1 if S["hour"] else 0; S["missed"] += gone
            if have < 168: boot(P, hour, Q, rwa, stop - 40, bars, clock); (S["log"] or boot_log(S, P, hour - H, Q))
            else: keep_prices(P, hour, Q, rwa)
            changed = True
            try: W += wishes(S, P, Q, now, hour, rwa, stop, get, days, clock); S["fails"] = 0; S["hour"] = hour
            except Exception as e:
                S["missed"] -= gone; S["fails"] += 1
                if S["fails"] >= 3: S["errors"]["sheriff"] = f"no reading, {S['fails']} tries in a row ({type(e).__name__}: {str(e)[:80]})"
            if S["hour"] == hour: W += births(S, now, hour, Q, stop, get, clock, ask, rwa)
    if W: enter(S, I.quotes(fetch("tickers")) if clock() - now > 20 else Q, int(clock()), W)                       # the price of this moment, not of the start of the run
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S, changed

def view(S):
    wk = max(1.0, (S["ats"][-1] - S["born"]) / (7 * DAY)) if S["ats"] else 1.0; m = S["sum"] / S["n"] if S["n"] else None
    return {"at": S["ats"][-1] if S["ats"] else S["born"], "born": S["born"], "runs24": len(S["ats"]), "errors": S["errors"], "name": NAME, "what": WHAT, "past": PAST, "expect": EXPECT, "n": S["n"], "won": round(100 * S["wins"] / S["n"], 1) if S["n"] else None, "r": round(100 * m, 2) if S["n"] else None, "onMargin": round(100 * LEV / 2 * m, 1) if S["n"] else None,
            "eq": S["eq"], "fall": round(100 * S["dd"], 1), "eq20": S.get("eq20"), "fall20": round(100 * S.get("dd20", 0), 1), "status": S["status"], "next": (S["n"] // EVERY + 1) * EVERY, "days": round(len(S["days"]) / wk, 1) if S["n"] else None, "by": {k: [v[0], round(100 * v[1] / v[0], 2)] for k, v in S["by"].items()}, "missed": S["missed"], "full": S["full"], "read": S["read"],
            "open": [{"c": p["c"], "s": p["s"], "kind": p["kind"], "at": p["at"], "out": p["out"], "now": round(100 * p["now"], 2), "in": p["in"], "ten": p["ten"]} for p in S["open"]], "closed": [[x["c"], x["s"], x["kind"], x["at"], round(100 * x["r"], 2), x["how"]] for x in S["closed"][-12:]][::-1], "notes": S["notes"][:15]}

RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/sheriff/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS: a small copy of the lane's public view for the page and the health report"""
    V = I.look(RAW)
    if V.get("at") and V["at"] >= ((R.get("sheriff") or {}).get("at") or 0): R["sheriff"] = V
    log(f"surest first: lane last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, {len(V.get('open') or [])} open")
def health(R, now=None):
    now = now or time.time(); V = R.get("sheriff") or {}
    if not V.get("at"): return False, "the lane has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {len(V.get('open') or [])} open, {V['n']} closed, {V['missed']} readings missed"

def main():
    d = DIR(); os.makedirs(d, exist_ok=True); f, g = os.path.join(d, "state.json.gz"), os.path.join(d, "prices.json.gz"); rd = lambda p: json.load(gzip.open(p, "rt")) if os.path.exists(p) else {}
    S, P = rd(f), rd(g); S, changed = run(S, P, time.time())
    for p, x in ((f, S),) + (((g, P),) if changed else ()):
        with gzip.GzipFile(p + ".tmp", "wb", mtime=0) as z: z.write(json.dumps(x, separators=(",", ":")).encode())
        os.replace(p + ".tmp", p)
    V = view(S); json.dump(V, open(os.path.join(d, "live.json"), "w"), separators=(",", ":")); print(f"surest first: {len(V['open'])} open, {V['n']} closed, account {V['eq']}, last reading {V['read']}" + (f"; {V['errors']}" if V["errors"] else ""))

if __name__ == "__main__": main()
