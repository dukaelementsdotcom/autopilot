"""THE INVENTIONS (paper only, forward only). Rules of our own, designed and tested on Dec 24 2026 (docs_audit/studies/inventions_2026-12-24 and concepts_2026-12-24), traded on paper every
5 minutes on their own branch ("inventions"). Needs nothing but public Bitget prices: no keys, no memory of the hourly run, no Blitz, no Arbiter, no real account.

THE RULES (frozen Dec 24 2026, before the first paper trade; a changed rule = a new name, never an edit)
  BATON      Monday to Friday 03:00 UTC. Seoul = mean move of Samsung and SK Hynix since 00:00. Gap = Seoul minus the mean move of the 15 chip contracts whose own exchange
             is asleep. Gap of 0.5% or more: trade all 15 towards Seoul, out at 15:00 UTC. Not on days New York or Seoul is closed.
  BATON_BACK Monday to Thursday 21:00 UTC. Gap = mean move of the 12 American chip contracts since 13:00 minus that of Samsung and SK Hynix. 1% or more: trade the two Koreans
             towards New York, out at 07:00 UTC. Not when New York was closed or Seoul stays closed.
  THERMO     Tuesday to Friday 08:00 UTC. Bitcoin's move since New York's evening (21:00) x each share's own sensitivity (4-hour moves of the 10 days before), minus the
             share's own move. 1% or more: trade the share towards Bitcoin, out at 15:00 UTC. Not on days New York is closed.
  TIDE8      04:00, 12:00, 20:00 UTC, coins with an 8-hour toll (funding) only. Average futures-spot gap of the last 4 hours: -0.40% or lower = buy, +0.40% or higher = short.
             Out just before the toll gate 4 hours later. Coins trading $0.5m a day or more on Bitget (the study: $5m on Binance).
  FIRE       top of every hour. In the hour that just ended the futures of at least 20% of all coins were thrown 2% or more below their usual gap to spot (mean of the 24 hours
             before): buy every thrown coin, out after 4 hours, each coin at most once in 24 hours.
  JAM        added Dec 24, 11:00 UTC. 00:00, 08:00, 16:00 UTC, on the hourly run's reading (rm/door.py, about 20 minutes later). Score = how much the shorts of the last 3 days are losing x
             how much narrower than usual the exit is. 2 or more: buy. Left at the first of these readings below 1, or after 3 days. One contract = one event; at most 10 at a time.
FILLS   entry at the price on the screen now: ask for a long, bid for a short; exit the same way; 0.06% fee each time (Bitget's). A contract whose spread is above 0.30% is left out.
        A decision seen more than 10 minutes late is written down as missed, never filled from the past (JAM: 75 minutes; the study was unchanged by a fill one hour late).
SIZE    three books per idea from the same trades: 30% of the account as margin at 20x, 15x and 5x, spread evenly over the event's contracts, isolated. A contract that moves
        against us by the liquidation distance (1 / leverage - 0.5%, checked on 5-minute highs and lows) loses its whole margin.
        JAM: each contract gets a fifth of that (6% of the account as margin), because several are open at once.
EXAM    one number per event (the mean result of its contracts after costs, no leverage); events of one day count as one block. Judged at 20, 40, 60 ... events, never in between.
        p from a one-sided t-test over the days, the looks spend 6 / (pi^2 k^2), Holm over the five ideas. PASS = corrected p <= 5%, average above 0, at least 6 separate weeks
        (FIRE: 4). LOSER = 40 or more events and 95% sure that it loses: it stops trading, its record stays. This 5% budget is its own and has nothing to do with the squeeze engine's.
        JAM is a family of its own with its own 5%: looks at 60, 120, 180 ... closed trades, at least 8 weeks."""
import gzip, json, math, os, sys, time, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

H, DAY, BAR = 3600, 86400, 300
API = "https://api.bitget.com/api/v2/mix/market/"
FEE, WIDE, LATE = 0.0006, 0.003, 600
START, MARGIN, LEVS = 500.0, 0.30, (20, 15, 5)
KOREA = ("SAMSUNG", "SKHYNIX")
CHIPS_US = ("MU", "SNDK", "SOXL", "WDC", "SMH", "DRAM", "MRVL", "AMD", "NVDA", "TSM", "AVGO", "INTC")
SLEEPERS = CHIPS_US + ("KORU", "EWY", "SKHY")
BITCOINLIKE = ("MSTR", "COIN", "CRCL", "HOOD", "MARA", "IREN", "BMNR", "HUT", "CYPH", "MSTU")
IDEAS = {"BATON": "The Baton", "BATON_BACK": "The Baton comes back", "THERMO": "Two Thermometers", "TIDE8": "Toll Tide", "FIRE": "Fire Sale", "JAM": "Jammed Door"}
WHAT = {"BATON": "Seoul's chip shares move while America sleeps: trade the sleeping American chips towards Seoul (03:00 to 15:00 UTC)",
        "BATON_BACK": "New York's chips ran while Seoul slept: trade Samsung and SK Hynix towards New York (21:00 to 07:00 UTC)",
        "THERMO": "Bitcoin moved while New York slept: trade the Bitcoin-like shares that did not follow (08:00 to 15:00 UTC)",
        "TIDE8": "A crowd that must pay a high funding toll runs before the gate: go with the runners for the last 4 hours",
        "FIRE": "Machines dump the futures of the whole market far below spot: buy the dumped coins for 4 hours",
        "JAM": "Shorts are losing and there are too few orders to let them out: buy the coin until the door clears (1 day on average)"}
PAST = {"BATON": [36, 0.93], "BATON_BACK": [17, 0.37], "THERMO": [40, 0.65], "TIDE8": [965, 0.37, "version picked afterwards"], "FIRE": [17, 1.61], "JAM": [1272, 0.75, "version picked afterwards"]}     # unseen history: events, mean % an event at measured costs (chip shares 0.14%, coins 0.25%)
NY_CLOSED = {"2026-12-25", "2027-01-01", "2027-01-18", "2027-02-15", "2027-03-26", "2027-05-31", "2027-06-18", "2027-07-05", "2027-09-06", "2027-11-25", "2027-12-24"}
SEOUL_CLOSED = {"2026-12-25", "2026-12-31", "2027-01-01", "2027-02-08", "2027-02-09", "2027-03-01", "2027-05-05", "2027-05-13", "2027-08-16", "2027-09-14", "2027-09-15", "2027-09-16", "2027-10-04", "2027-10-11", "2027-12-31"}
MINVOL = 5e5
DIR = lambda: os.environ.get("RM_INVENTIONS_STATE", "inventions_state")
date = lambda t: time.strftime("%Y-%m-%d", time.gmtime(t)); wday = lambda t: time.gmtime(t).tm_wday

# ── prices ───────────────────────────────────────────────────────────────────────────────────────────
def get(path, **q):
    for k in range(3):
        try:
            with urllib.request.urlopen(urllib.request.Request(API + path + "?" + urllib.parse.urlencode({"productType": "USDT-FUTURES", **q}), headers={"User-Agent": "research-machine/1.0"}), timeout=12) as r: d = json.load(r)
            if str(d.get("code")) == "00000": return d["data"]
        except Exception:
            if k == 2: raise
        time.sleep(0.6 * (k + 1))
    raise RuntimeError(f"Bitget refused {path}")

def f_(x):
    try: v = float(x); return v if math.isfinite(v) else 0.0
    except (TypeError, ValueError): return 0.0

def quotes(rows):
    """{name: (bid, ask, futures-spot gap or None, dollars traded in 24 h, funding rate)}"""
    out = {}
    for x in rows:
        b, a, i = f_(x.get("bidPr")), f_(x.get("askPr")), f_(x.get("indexPrice"))
        if x.get("symbol", "").endswith("USDT") and b > 0 and a >= b: out[x["symbol"][:-4]] = (b, a, (a + b) / 2 / i - 1 if i > 0 else None, f_(x.get("usdtVolume")), f_(x.get("fundingRate")))
    return out

def candles(name, gran, start, end, fetch=get, path="candles"):
    """finished and running bars [t, o, h, l, c] with start <= t < end"""
    out = {}; step = {"1m": 60, "5m": 300, "1H": 3600}[gran]; s = start
    while s < end:
        e = min(end, s + 190 * step)
        for x in fetch(path, symbol=name + "USDT", granularity=gran, startTime=(s - step) * 1000, endTime=e * 1000, limit=200) or []:
            t = int(x[0]) // 1000
            if start <= t < end: out[t] = [t, *(float(v) for v in x[1:5])]
        s = e
    return [out[t] for t in sorted(out)]

def many(jobs, stop, workers=6):
    """{key: result} of small downloads side by side; what fails or comes too late is simply missing"""
    out = {}
    with ThreadPoolExecutor(workers) as ex:
        def run(fn): return fn() if time.time() < stop else None
        fu = {k: ex.submit(run, fn) for k, fn in jobs.items()}
        for k, x in fu.items():
            try: r = x.result()
            except Exception: continue
            if r: out[k] = r
    return out

# ── the record ───────────────────────────────────────────────────────────────────────────────────────
def load(d=None):
    p = os.path.join(d or DIR(), "state.json.gz")
    if not os.path.exists(p): return {}
    with gzip.open(p, "rt") as f: return json.load(f)                  # an unreadable record raises: the run stops and the saved one stays as it was

def save(S, d=None):
    d = d or DIR(); os.makedirs(d, exist_ok=True); p = os.path.join(d, "state.json.gz")
    with gzip.open(p + ".tmp", "wt") as f: json.dump(S, f, separators=(",", ":"))
    os.replace(p + ".tmp", p); json.dump(view(S), open(os.path.join(d, "live.json"), "w"), separators=(",", ":"))

def prepare(S, now):
    S.setdefault("born", int(now))
    for k, v in (("gaps", {}), ("open", []), ("closed", []), ("done", {}), ("notes", []), ("info", {}), ("fired", {}), ("ats", []), ("errors", {})): S.setdefault(k, v)
    B = S.setdefault("books", {})
    for i in IDEAS: B.setdefault(i, {"born": int(now), "n": 0, "wins": 0, "sum": 0.0, "days": {}, "weeks": [], "missed": 0, "quiet": 0, "looks": [], "status": "running",
                                     "lev": {str(L): {"eq": START, "peak": START, "dd": 0.0, "liq": 0} for L in LEVS}})
    return S

def note(S, now, idea, text): S["notes"] = ([{"t": int(now), "idea": idea, "text": text}] + S["notes"])[:60]

def remember(S, Q, now):
    """per coin and hour: [hour, readings, sum of the gap, lowest gap, first price, lowest price], 30 hours"""
    h = int(now) // H; rwa = S["info"].get("rwa") or {}
    for c, (b, a, g, v, _) in Q.items():
        if g is None or rwa.get(c, 1) or v < MINVOL / 2: continue
        m = (a + b) / 2; L = S["gaps"].setdefault(c, [])
        if L and L[-1][0] == h: x = L[-1]; x[1] += 1; x[2] = round(x[2] + g, 7); x[3] = round(min(x[3], g), 6); x[5] = min(x[5], m)
        else: L.append([h, 1, round(g, 7), round(g, 6), m, m])
    for c in list(S["gaps"]):
        S["gaps"][c] = [x for x in S["gaps"][c] if x[0] > h - 30]
        if not S["gaps"][c]: del S["gaps"][c]

# ── the five measurements: each returns (legs [[name, side]], reading for the page) ──────────────────
def _move(C, a, b=None):
    """move from the open of bar a to the open of bar b (or to a price now)"""
    d = {x[0]: x[1] for x in C or []}; p, q = d.get(a), (d.get(b) if isinstance(b, int) else b)
    return math.log(q / p) if p and q else None
_mean = lambda L: sum(L) / len(L) if L else None

def relay(lead, follow, need, C, Q, a, limit):
    """move of the group that is awake minus the move of the group that sleeps, from hour a to now; both groups need most of their members"""
    mid = lambda c: (Q[c][0] + Q[c][1]) / 2 if c in Q else None
    L = [m for m in (_move(C.get(c), a, mid(c)) for c in lead) if m is not None]; F = [m for m in (_move(C.get(c), a, mid(c)) for c in follow) if m is not None]
    if len(L) < max(2, 0.7 * len(lead)) or len(F) < max(2, 0.7 * len(follow)): return None, "prices missing"
    g = _mean(L) - _mean(F); txt = f"leaders {100 * _mean(L):+.2f}%, sleepers {100 * _mean(F):+.2f}%, gap {100 * g:+.2f}%"
    return ([[c, 1 if g > 0 else -1] for c in need if c in Q] if abs(g) >= limit else []), txt

def thermo(C, Q, close):
    """close = 21:00 UTC of the evening before"""
    bt = {x[0]: x[1] for x in C.get("BTC") or []}; mid = lambda c: (Q[c][0] + Q[c][1]) / 2; legs, txt = [], []
    if "BTC" not in Q or not bt.get(close): return None, "Bitcoin's prices are missing"
    now_b = math.log(mid("BTC") / bt[close])
    for c in BITCOINLIKE:
        s = {x[0]: x[1] for x in C.get(c) or []}
        if c not in Q or not s.get(close) or Q[c][3] < 2e5: continue
        R, B = [], []
        for k in range(60):
            t0, t1 = close - (60 - k) * 4 * H, close - (59 - k) * 4 * H
            if s.get(t0) and s.get(t1) and bt.get(t0) and bt.get(t1): R.append(math.log(s[t1] / s[t0])); B.append(math.log(bt[t1] / bt[t0]))
        if len(R) < 50: continue
        be = sum(x * y for x, y in zip(R, B)) / (sum(y * y for y in B) + 1e-12); g = be * now_b - math.log(mid(c) / s[close]); txt.append((abs(g), f"{c} {100 * g:+.1f}%"))
        if abs(g) >= .01: legs.append([c, 1 if g > 0 else -1])
    if len(txt) < 4: return None, "too few shares answered"
    return legs, f"Bitcoin {100 * now_b:+.2f}% since the close; gaps: " + ", ".join(x for _, x in sorted(txt, reverse=True)[:5])

def tide(S, Q, now):
    h = int(now) // H; I = S["info"].get("interval") or {}; rwa = S["info"].get("rwa") or {}; legs, best = [], []
    for c, L in S["gaps"].items():
        w = [x for x in L if h - 4 <= x[0] < h]; n = sum(x[1] for x in w)
        if c == "BTC" or c not in Q or I.get(c) != 8 or rwa.get(c, 1) or Q[c][3] < MINVOL or len(w) < 4 or n < 32: continue
        m = sum(x[2] for x in w) / n; best.append((abs(m), f"{c} {100 * m:+.2f}%"))
        if abs(m) >= .004: legs.append([c, 1 if m < 0 else -1])
    if not best: return None, "not enough readings yet (it needs 4 full hours)"
    return legs, f"{len(best)} coins measured; widest: " + ", ".join(x for _, x in sorted(best, reverse=True)[:4])

def fire(S, Q, now, minutes=None):
    """minutes(names, hour) -> {name: lowest futures-spot gap on 1-minute prices}: asked only when the hour looks like a crash"""
    h = int(now) // H; rwa = S["info"].get("rwa") or {}; base, low, drop = {}, {}, []
    for c, L in S["gaps"].items():
        w = [x for x in L if h - 25 <= x[0] < h - 1]; x = next((x for x in L if x[0] == h - 1), None)
        if c == "BTC" or c not in Q or rwa.get(c, 1) or Q[c][3] < MINVOL or not x or len(w) < 12: continue
        base[c] = sum(y[2] for y in w) / sum(y[1] for y in w); low[c] = x[3]; drop.append(x[5] / x[4] - 1)
    if len(base) < 20: return None, "not enough readings yet (it needs 12 full hours)"
    thrown = [c for c in base if base[c] - low[c] >= .02]; mid = sorted(drop)[len(drop) // 2]
    if minutes and (len(thrown) >= .05 * len(base) or mid <= -.02):
        for c, g in minutes(list(base), (h - 1) * H).items(): low[c] = min(low[c], g)
        thrown = [c for c in base if base[c] - low[c] >= .02]
    txt = f"{len(thrown)} of {len(base)} coins thrown below spot in the last hour (it needs {math.ceil(.2 * len(base))}); the middle coin fell {100 * mid:.1f}%"
    if len(thrown) < .2 * len(base): return [], txt
    return [[c, 1] for c in thrown if now - S["fired"].get(c, 0) >= DAY - 1800], txt

def minute_gaps(names, hour, stop):
    def one(c):
        f, i = candles(c, "1m", hour, hour + H), {x[0]: x[4] for x in candles(c, "1m", hour, hour + H, path="history-index-candles")}
        g = [x[4] / i[x[0]] - 1 for x in f if i.get(x[0])]; return [min(g)] if len(g) >= 30 else None
    return {c: x[0] for c, x in many({c: (lambda c=c: one(c)) for c in names}, stop, 8).items()}

# ── clock ────────────────────────────────────────────────────────────────────────────────────────────
def due(now):
    """the ideas whose decision hour started at most LATE seconds ago: [(idea, decision time, exit time)]"""
    t = int(now) // H * H; hr = t // H % 24; d = wday(t); out = []
    if now - t > LATE: return out
    ny, se = date(t) not in NY_CLOSED, date(t) not in SEOUL_CLOSED
    if hr == 3 and d < 5 and ny and se: out.append(("BATON", t, t + 12 * H))
    if hr == 21 and d < 4 and ny and date(t + DAY) not in SEOUL_CLOSED: out.append(("BATON_BACK", t, t + 10 * H))
    if hr == 8 and 1 <= d <= 4 and ny: out.append(("THERMO", t, t + 7 * H))
    if hr % 8 == 4: out.append(("TIDE8", t, t + 4 * H - 6 * 60))                  # the last 5-minute run before the gate closes it: no toll paid or received
    out.append(("FIRE", t, t + 4 * H)); return out

DOOR = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/state/docs/door.json"
JAM_IN, JAM_OUT, JAM_MAX, JAM_SIZE, JAM_LATE = 2.0, 1.0, 10, 0.2, 75 * 60
def door():
    with urllib.request.urlopen(urllib.request.Request(DOOR + f"?{int(time.time()) // 60}", headers={"User-Agent": "research-machine/1.0"}), timeout=12) as r: return json.load(r)

def jam(S, Q, now, read=door):
    """every 8 hours: leave what has cleared, enter what has jammed. Leaving only sets the time; leave() books it in the same run"""
    t = int(now) // (8 * H) * 8 * H; B = S["books"]["JAM"]; mine = [p for p in S["open"] if p["idea"] == "JAM"]
    if t < B["born"] or S["done"].get("JAM") == t: return
    if now - t > JAM_LATE:
        S["done"]["JAM"] = t; B["missed"] += 1; note(S, now, "JAM", f"missed the reading of {time.strftime('%H:%M', time.gmtime(t))} UTC")
        for p in mine:
            if now - p["at"] >= 71 * H: p["out"] = int(now)
        return
    if now - t < 600: return                                                                    # the hourly run needs a few minutes
    try: X = read()
    except Exception as e: S["errors"]["JAM"] = type(e).__name__; return
    if X.get("t") != t or len(X.get("scores") or {}) < 15: return                                # not written yet: the next run asks again
    S["done"]["JAM"] = t; s = {c: v[0] for c, v in X["scores"].items()}; best = sorted(s, key=s.get, reverse=True)
    S.setdefault("reading", {})["JAM"] = [int(now), f"{len(s)} coins read, {sum(v >= JAM_IN for v in s.values())} jammed; strongest: " + ", ".join(f"{c} {s[c]:.1f}" for c in best[:4])]
    for p in mine:
        if s.get(p["legs"][0]["c"], 0) < JAM_OUT or now - p["at"] >= 71 * H: p["out"] = int(now)
    if B["status"] == "retired": return
    held = {p["legs"][0]["c"] for p in mine}; room = JAM_MAX - sum(p["out"] > now for p in mine)
    for c in best:
        if s[c] < JAM_IN or room <= 0: break
        if c in held or c not in Q or (Q[c][1] - Q[c][0]) / Q[c][0] > WIDE or Q[c][3] < MINVOL: continue
        S["open"].append({"idea": "JAM", "t": t, "at": int(now), "out": int(now) + 90 * H, "size": JAM_SIZE, "why": f"score {s[c]:.1f}", "legs": [{"c": c, "sd": 1, "in": Q[c][1], "adv": 0.0, "fund": 0.0, "rate": Q[c][4]}]}); room -= 1; note(S, now, "JAM", f"bought {c}: score {s[c]:.1f}")

def hours_back(idea, t):
    return {"BATON": (KOREA + SLEEPERS, t - 3 * H), "BATON_BACK": (CHIPS_US + KOREA, t - 8 * H), "THERMO": (("BTC",) + BITCOINLIKE, t - 11 * H - 241 * H)}.get(idea)

def measure(S, Q, idea, t, now, stop, bars=None):
    if idea == "TIDE8": return tide(S, Q, now)
    if idea == "FIRE": return fire(S, Q, now, lambda n, h: minute_gaps(n, h, stop))
    names, a = hours_back(idea, t); C = (bars or (lambda n, a, b: many({c: (lambda c=c: candles(c, "1H", a, b)) for c in n}, stop)))(names, a, t + H)
    if idea == "BATON": return relay(KOREA, SLEEPERS, SLEEPERS, C, Q, a, .005)
    if idea == "BATON_BACK": return relay(CHIPS_US, KOREA, KOREA, C, Q, a, .01)
    return thermo(C, Q, t - 11 * H)

def enter(S, Q, now, stop, bars=None, fresh=None):
    for idea, t, out in due(now):
        if S["done"].get(idea) == t: continue
        B = S["books"][idea]
        if B["status"] == "retired": S["done"][idea] = t; continue
        try: legs, txt = measure(S, Q, idea, t, now, stop, bars)
        except Exception as e: S["errors"][idea] = type(e).__name__; continue              # tried again by the next run while it is still early enough
        if legs is None and idea not in ("TIDE8", "FIRE"): S["errors"][idea] = txt; continue
        before = S["done"].get(idea, 0); S["done"][idea] = t; S.setdefault("reading", {})[idea] = [int(now), txt]
        if not legs:
            B["quiet"] += legs is not None
            if idea != "FIRE" and legs is not None: note(S, now, idea, "no trade: " + txt)
            continue
        if fresh:                                                                              # the measurement took a while: fill at the price on the screen AFTER it, never the one before
            try: Q = {**Q, **fresh()}
            except Exception as e: S["errors"][idea] = type(e).__name__; S["done"][idea] = before; continue
        L = [{"c": c, "sd": sd, "in": Q[c][1] if sd > 0 else Q[c][0], "adv": 0.0, "fund": 0.0, "rate": Q[c][4]} for c, sd in legs if (Q[c][1] - Q[c][0]) / Q[c][0] <= WIDE]
        if not L: note(S, now, idea, "signal, but every contract's spread was too wide"); continue
        S["open"].append({"idea": idea, "t": t, "at": int(now), "out": out, "legs": L, "why": txt})
        if idea == "FIRE": S["fired"].update({x["c"]: int(now) for x in L})
        note(S, now, idea, f"{'bought' if L[0]['sd'] > 0 else 'shorted'} {len(L)} contracts: {txt}" if len({x['sd'] for x in L}) == 1 else f"opened {len(L)} contracts (longs and shorts): {txt}")
    # decisions nobody was there for
    t = int(now) // H * H
    for back in range(6, 0, -1):
        for idea, d, _ in due(t - back * H + 1):
            if d >= S["born"] and S["done"].get(idea, 0) < d: S["done"][idea] = max(S["done"].get(idea, 0), d); S["books"][idea]["missed"] += 1; idea != "FIRE" and note(S, now, idea, f"missed the decision of {time.strftime('%H:%M', time.gmtime(d))} UTC: no run in time")

def worst(p, x, now, stop):
    """largest move against the leg on 5-minute highs and lows since the entry"""
    C = candles(x["c"], "5m", (p["at"] // BAR + 1) * BAR, int(now)); v = [(1 - k[3] / x["in"]) if x["sd"] > 0 else (k[2] / x["in"] - 1) for k in C]
    return [max(v + [0.0])] if v else None

def leave(S, Q, now, stop, look=worst):
    keep = []; every = S["info"].get("interval") or {}
    for p in S["open"]:
        for x in p["legs"]:
            if x["c"] in Q:
                gate = (every.get(x["c"]) or 8) * H
                if int(now) // gate > p.get("seen", p["at"]) // gate: x["fund"] = round(x["fund"] + x["sd"] * x["rate"], 7)          # a toll gate was passed since the last look: the rate shown just before it is paid (or received)
                b, a = Q[x["c"]][:2]; m = (a + b) / 2; x["adv"] = round(max(x["adv"], -x["sd"] * (m / x["in"] - 1)), 6); x["px"] = b if x["sd"] > 0 else a; x["rate"] = Q[x["c"]][4]; x["now"] = round(x["sd"] * (x["px"] / x["in"] - 1) - 2 * FEE - x["fund"], 6)
        p["seen"] = int(now)
        if now < p["out"]: keep.append(p); continue
        W = many({x["c"]: (lambda x=x: look(p, x, now, stop)) for x in p["legs"]}, stop)
        for x in p["legs"]:
            x["adv"] = round(max(x["adv"], (W.get(x["c"]) or [0.0])[0]), 6)
            x["r"] = round(x["sd"] * (x.get("px", x["in"]) / x["in"] - 1) - 2 * FEE - x["fund"], 6)            # fee on both sides; the spread is in the prices
        book(S, p, now)
    S["open"] = keep

def book(S, p, now):
    B = S["books"][p["idea"]]; r = sum(x["r"] for x in p["legs"]) / len(p["legs"]); d = str(p["t"] // DAY); w = p["t"] // (7 * DAY)
    B["n"] += 1; B["wins"] += r > 0; B["sum"] += r; e = B["days"].setdefault(d, [0.0, 0]); e[0] += r; e[1] += 1
    if w not in B["weeks"]: B["weeks"].append(w)
    for L in LEVS:
        cap = 1 / L - .005; b = B["lev"][str(L)]; g = [(-1 / L) if x["adv"] >= cap else x["r"] for x in p["legs"]]       # isolated: a liquidated contract loses all of its own margin, never more
        b["liq"] += sum(x["adv"] >= cap for x in p["legs"]); b["eq"] = round(max(b["eq"] * (1 + MARGIN * p.get("size", 1) * L * sum(g) / len(g)), 0.01), 4); b["peak"] = max(b["peak"], b["eq"]); b["dd"] = round(max(b["dd"], 1 - b["eq"] / b["peak"]), 4)
    S["closed"].append({"idea": p["idea"], "at": p["at"], "exit": int(now), "r": round(r, 6), "legs": [[x["c"], x["sd"], x["in"], x.get("px"), x["r"], x["adv"]] for x in p["legs"]], "why": p["why"], "late": int(now) - p["out"]}); S["closed"] = S["closed"][-3000:]
    note(S, now, p["idea"], f"closed {len(p['legs'])} contracts: {100 * r:+.2f}% each after costs"); judge(S)

# ── the exam ─────────────────────────────────────────────────────────────────────────────────────────
def t_sf(t, df):
    """P(T > t) for Student's t, by the continued fraction of the incomplete beta function"""
    x = df / (df + t * t); a, b = df / 2, .5
    def cf(a, b, x):
        c, d = 1.0, 1 - (a + b) * x / (a + 1); d = 1 / (d if abs(d) > 1e-300 else 1e-300); h = d
        for m in range(1, 500):
            for n in (m * (b - m) * x / ((a + 2 * m - 1) * (a + 2 * m)), -(a + m) * (a + b + m) * x / ((a + 2 * m) * (a + 2 * m + 1))):
                d = 1 + n * d; d = 1 / (d if abs(d) > 1e-300 else 1e-300); c = 1 + n / c; c = c if abs(c) > 1e-300 else 1e-300; h *= d * c
            if abs(d * c - 1) < 1e-13: break
        return h
    if t == 0: return .5
    front = math.exp(math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b) + a * math.log(x) + b * math.log1p(-x)) if 0 < x < 1 else 0.0
    ib = front * cf(a, b, x) / a if x < (a + 1) / (a + b + 2) else 1 - front * cf(b, a, 1 - x) / b
    return ib / 2 if t > 0 else 1 - ib / 2

def block_p(days):
    """one-sided p of 'an event earns nothing', a day counts once; days = {day: [sum, events]}"""
    s = [v[0] for v in days.values()]; n = [v[1] for v in days.values()]; G = len(s)
    if G < 3: return 1.0
    m = sum(s) / sum(n); u = [a - m * b for a, b in zip(s, n)]; se = math.sqrt(G / (G - 1) * sum(x * x for x in u)) / sum(n)
    return t_sf(m / se, G - 1) if se > 0 else 1.0

EVERY = {"JAM": 60}; WEEKS = {"FIRE": 4, "JAM": 8}; every = lambda i: EVERY.get(i, 20); FAMILIES = (("BATON", "BATON_BACK", "THERMO", "TIDE8", "FIRE"), ("JAM",))
def judge(S):
    for i, B in S["books"].items():
        k = B["n"] // every(i)
        if B["status"] == "running" and k and (not B["looks"] or B["looks"][-1]["k"] < k):
            p = block_p(B["days"]); B["looks"].append({"k": k, "n": B["n"], "mean": round(B["sum"] / B["n"], 6), "p": round(p, 6), "pLook": round(min(1.0, p * math.pi ** 2 * k * k / 6), 6), "weeks": len(B["weeks"])})
    P = {i: min([x["pLook"] for x in B["looks"]], default=1.0) for i, B in S["books"].items()}
    for fam in FAMILIES:                                                                        # Holm inside each family, retired ones included
        run = 0.0
        for r, i in enumerate(sorted(fam, key=P.get)): run = max(run, min(1.0, P[i] * (len(fam) - r))); S["books"][i]["pCorr"] = round(run, 5)
    for i, B in S["books"].items():
        if B["status"] != "running" or not B["looks"]: continue
        L = B["looks"][-1]
        if L["n"] != B["n"]: continue
        if B["pCorr"] <= .05 and L["mean"] > 0 and L["weeks"] >= WEEKS.get(i, 6) and L["pLook"] == P[i]: B["status"] = "passed"; note(S, time.time(), i, f"PASSED its exam: {100 * L['mean']:+.2f}% an event over {L['n']} events")
        elif L["n"] >= 2 * every(i) and L["mean"] < 0 and L["p"] >= .95: B["status"] = "retired"; note(S, time.time(), i, f"stopped: it loses ({100 * L['mean']:+.2f}% an event over {L['n']} events)")

def _seoul(S):
    try: import rm.seoul as SE; return SE.view(S["seoul"]) if S.get("seoul") else None
    except Exception: return None

def _fever(S):
    try: import rm.fever as FV; return FV.view(S["fever"]) if S.get("fever") else None
    except Exception: return None

def view(S):
    rows = [{"idea": i, "name": IDEAS[i], "what": WHAT[i], "past": PAST[i], "n": B["n"], "won": round(100 * B["wins"] / B["n"], 1) if B["n"] else None, "r": round(100 * B["sum"] / B["n"], 3) if B["n"] else None, "status": B["status"], "next": (B["n"] // every(i) + 1) * every(i),
             "p": B.get("pCorr") if B["looks"] else None, "missed": B["missed"], "open": sum(p["idea"] == i for p in S["open"]), "eq": {L: x["eq"] for L, x in B["lev"].items()}, "fall": {L: round(100 * x["dd"], 1) for L, x in B["lev"].items()}, "liq": {L: x["liq"] for L, x in B["lev"].items()},
             "reading": (S.get("reading") or {}).get(i)} for i, B in S["books"].items()]
    op = [{"idea": p["idea"], "at": p["at"], "out": p["out"], "n": len(p["legs"]), "now": round(100 * sum(x.get("now", 0) for x in p["legs"]) / len(p["legs"]), 2), "legs": [[x["c"], x["sd"], round(100 * x.get("now", 0), 2)] for x in p["legs"][:20]]} for p in S["open"]]
    A = S["ats"]; return {"at": A[-1] if A else S["born"], "born": S["born"], "runs24": len(A), "gap": max([b - a for a, b in zip(A, A[1:])], default=0), "errors": S["errors"], "rows": rows, "open": op, "notes": S["notes"][:25], "seoul": _seoul(S), "fever": _fever(S)}

def run(S, now, fetch=get, stop=None):
    S = prepare(S, now); stop = stop or time.time() + 100; S["errors"] = {}
    if now - (S["info"].get("at") or 0) > 6 * H:                                                # which contracts are shares, and how often each one pays its toll
        X = fetch("contracts"); S["info"] = {"at": int(now), "rwa": {x["symbol"][:-4]: int(x.get("isRwa") == "YES") for x in X}, "interval": {x["symbol"][:-4]: int(f_(x.get("fundInterval"))) for x in X}}
    Q = quotes(fetch("tickers"))
    if len(Q) < 200: raise RuntimeError(f"only {len(Q)} prices")
    jam(S, Q, now); leave(S, Q, now, stop); enter(S, Q, now, stop, fresh=lambda: quotes(fetch("tickers"))); remember(S, Q, now)                          # the decision uses finished hours only; this run's reading is added afterwards
    try:                                                                                        # Dec 25: Korea's opening days, a separate record with its own account and exam (rm/seoul.py); a fault there never touches the ideas above
        import rm.seoul as SE; S["seoul"] = SE.step(S.get("seoul"), Q, now, shares=S["info"].get("rwa"), stop=min(stop, time.time() + SE.BUDGET) if stop > time.time() else time.time() + 10); S["errors"].update(S["seoul"]["errors"])
    except Exception as e: S["errors"]["SEOUL"] = f"{type(e).__name__}: {str(e)[:80]}"
    try:                                                                                        # Dec 25: Patient Fever, again its own record, account and exam (rm/fever.py); a fault there never touches anything above
        import rm.fever as FV; S["fever"] = FV.step(S.get("fever"), Q, now, shares=S["info"].get("rwa"), stop=min(stop + 30, time.time() + FV.BUDGET)); S["errors"].update(S["fever"]["errors"])
    except Exception as e: S["errors"]["FEVER"] = f"{type(e).__name__}: {str(e)[:80]}"
    S["ats"] = [t for t in S["ats"] if t > now - DAY] + [int(now)]; return S

RAW = "https://raw.githubusercontent.com/dukaelementsdotcom/autopilot/inventions/live.json"
def hourly(R, log=print):
    """the hourly run only LOOKS: a small copy of the lane's public view for the page and the health report"""
    with urllib.request.urlopen(urllib.request.Request(RAW, headers={"User-Agent": "research-machine/1.0"}), timeout=15) as r: V = json.load(r)
    if V.get("at") and V["at"] >= ((R.get("inventions") or {}).get("at") or 0): R["inventions"] = V
    log(f"inventions: lane last ran {(time.time() - V.get('at', 0)) / 60:.0f} min ago, {len(V.get('open') or [])} open")

def health(R, now=None):
    now = now or time.time(); V = R.get("inventions") or {}
    if not V.get("at"): return False, "the 5-minute lane has not been read yet"
    age = (now - V["at"]) / 60; bad = ([f"last run {age:.0f} min ago"] if age > 45 else []) + ([f"problems: {json.dumps(V['errors'])[:160]}"] if V.get("errors") else [])
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {V.get('runs24')} runs in 24 h, {len(V.get('open') or [])} open, {sum(r['n'] for r in V['rows'])} closed, {sum(r['missed'] for r in V['rows'])} missed"

def main():
    S = run(load(), time.time()); save(S); V = view(S); print(f"inventions: {len(V['open'])} open, " + ", ".join(f"{r['name']} {r['n']} closed" for r in V["rows"]) + (f"; {V['errors']}" if V["errors"] else ""))

if __name__ == "__main__": main()
