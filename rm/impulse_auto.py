"""FORWARD REFEREE of the impulse arms (paper only). Rules fixed Dec 23 2026, before the first scored trade.

LOOKS     each arm is judged when it reaches 30, 60, 90 ... closed trades, never in between.
CHANCE    p = the chance that an arm with no edge looks this good: a one-sided t-test on time blocks (1 day for MICRO, 3 days for the longer shapes), so trades
          opened in the same market move count as one piece of evidence. It replaces the first draft's resampling of whole weeks, which would have called any
          arm with 3 good weeks certain (that happens by luck 1 time in 8).
CORRECTED for looking many times: look k may only spend its share x 6 / (pi^2 k^2), which adds up to the whole share over all looks.
          for many arms: Holm over ALL registered arms, not only those judged so far. This exam owns 2.25% (since Dec 30: 12 base arms 0.625%, 78 challengers 0.3125%, 46 physics arms
          0.3125%, generation 2 with 16 arms 1%; the 30 looks taken before that had used 0.23%); the fast reader (rm/impulse_fast.py) owns the other 2.5%. Split before any arm had reached its first look; the total stays 5%.
PASS      corrected p <= 5%, average result above 0 after all costs, trades in 3 or more separate weeks, and 30% margin compounding above 1 at 20x or at 15x.
          -> a Needs-you card. Approve records your wish; real trades still need a separately reviewed build. Nothing here trades real money.
RETIRE    at a look: average below 0 with 90% confidence; or, from 90 trades on, average below 0 and both leverages shrinking. A retired arm opens nothing
          more, its open trades run out, and the reason is written down. It stays in the count of arms tested."""
import json, os, time, numpy as np
from . import config as C, impulse as I
from .impulse import ARMS, SHAPES

EVERY, ALPHA, WEEKS, LOSE_P, HARD_N = 30, 0.05, 3, 0.10, 90
SHARE = {"base": 0.125, "challenger": 0.0625, "physics": 0.0625, "gen2": 0.20}          # 2.25% here + 2.5% in the fast reader (rm/impulse_fast.py) + 0.23% already used by the first 30 looks, taken at the old shares = under 5%
DAY = 86400

def block_p(blocks):
    """one-sided p of 'average result per trade <= 0', blocks = {id: [sum, n]}"""
    from scipy.stats import t as T
    s = np.array([b[0] for b in blocks.values()], float); n = np.array([b[1] for b in blocks.values()], float); G = len(s)
    if G < 3: return 1.0
    m = s.sum() / n.sum(); se = np.sqrt(G / (G - 1) * ((s - m * n) ** 2).sum()) / n.sum()
    return float(T.sf(m / se, G - 1)) if se > 1e-12 else 1.0

def why(A, arm, rows):
    """plain reason an arm lost, from its own trades"""
    n = A["n"]; g, r = A["sumGross"] / n * 100, A["sumR"] / n * 100; out = [f"{r:+.3f}% a trade after costs over {n} trades ({A['wins'] / n:.0%} won)"]
    out.append(f"before costs it made {g:+.3f}%, so costs ate the edge" if g > 0 else f"it lost before costs too ({g:+.3f}%)")
    L = [x for x in rows if x["r"] < 0]
    if L:
        st = [x for x in L if x["how"] == "stop"]
        out.append(f"{len(st) / len(L):.0%} of the losses hit the stop" + (f", half of them within {int(np.median([(x['exitT'] - x['t']) / 60 for x in st]))} minutes" if st else ""))
        out.append(f"{np.mean([x['mfe'] >= 0.5 * SHAPES[ARMS[arm]['shape']]['tp'] for x in L]):.0%} of the losses had first been halfway to the target")
        W = [x for x in rows if x["r"] > 0]
        if W: out.append(f"winners first went {np.median([-x['mae'] for x in W]) * 100:.2f}% against us, the stop sat at {np.median([x['stop'] for x in rows]) * 100:.2f}%")
        reg = {}
        for x in rows: reg.setdefault(x["regime"], []).append(x["r"])
        k = min(reg, key=lambda q: sum(reg[q])); out.append(f"worst market: {k} ({np.mean(reg[k]) * 100:+.3f}% over {len(reg[k])})")
    return "; ".join(out)

def holm(arms):
    """corrected p of every arm at its latest look, within its tier; arms not judged yet count as tested"""
    for tier, share in SHARE.items():
        ids = [a for a in ARMS if ARMS[a]["tier"] == tier]; m = len(ids); worst = 0.0
        for i, a in enumerate(sorted((a for a in ids if arms[a]["looks"]), key=lambda a: arms[a]["looks"][-1]["pLook"])):
            L = arms[a]["looks"][-1]; worst = max(worst, min(1.0, L["pLook"] * (m - i) / share)); L["pCorr"] = worst

def referee(S, now, log=print):
    """after every 5-minute run: judge the arms that reached a new look, then promote or retire"""
    A = S["arms"]; new = []
    for a in ARMS:
        x = A[a]
        if x["status"] in ("retired", "archived") or x["n"] // EVERY <= (x["looks"][-1]["k"] if x["looks"] else 0): continue
        k = x["n"] // EVERY; p = block_p(x["blocks"])
        x["looks"].append({"k": k, "at": int(now), "n": x["n"], "mean": x["sumR"] / x["n"], "p": p, "pLook": min(1.0, p * np.pi ** 2 * k * k / 6), "weeks": len(x["weeks"]), "blocks": len(x["blocks"]), "logg": {L: v["logg"] for L, v in x["lev"].items()}}); new.append(a)
    if not new: return []
    holm(A)
    for a in ARMS:
        x = A[a]
        if not x["looks"] or x["status"] != "running": continue
        L = x["looks"][-1]; good = [v for v in L["logg"] if L["logg"][v] > 0]
        if L["pCorr"] <= ALPHA and L["mean"] > 0 and L["weeks"] >= WEEKS and good:
            x["status"] = "passed"; x["passed"] = {"at": int(now), "n": L["n"], "mean": round(L["mean"] * 100, 3), "p": L["pCorr"], "weeks": L["weeks"], "lev": max(good, key=lambda v: L["logg"][v]),
                                                   "growth": {v: round(float(np.exp(min(g, 30))), 2) for v, g in L["logg"].items()}, "fall": {v: round(x["lev"][v]["dd"] * 100, 1) for v in x["lev"]}}
            log(f"impulse referee: {a} PASSED")
        elif a in new and L["mean"] < 0 and (L["blocks"] >= 3 and L["p"] >= 1 - LOSE_P or L["n"] >= HARD_N and not good):
            x["status"] = "retired"; x["retired"] = {"at": int(now), "n": x["n"], "why": why(x, a, [c for c in S["closed"] if c["arm"] == a])}; log(f"impulse referee: {a} retired: {x['retired']['why']}")
    return new

def speed(x, now):
    """growth per hour of each leverage: the sum of log growth after fees, slippage and funding, divided by the hours since the arm started. In % an hour"""
    hrs = max((now - x["born"]) / 3600, 1.0); return {L: round(100 * v["logg"] / hrs, 4) for L, v in x["lev"].items()}

def passage_table(S):
    out = []
    for k, x in (S.get("fpt") or {}).items():
        sh, side, reg = k.split("|"); n = x["n"]; out.append({"shape": sh, "side": side, "tape": reg, "n": n, "hit": round(100 * x["hit"] / n, 1), "be": round(100 * x["be"] / n, 1), "walk": round(100 * x["walk"] / n, 1), "stop": round(100 * x["stop"] / n, 1), "min": round(x["min"] / n), "minWalk": round(x["minWalk"] / n)})
    return sorted(out, key=lambda r: (r["shape"], r["side"], r["tape"]))

# ── the page ─────────────────────────────────────────────────────────────────────────────────────────
def view(S):
    """live.json: what the dashboard shows, small enough to be fetched every few minutes"""
    A = S.get("arms") or {}; rows = []; op = {}
    for p in S.get("open") or []: op.setdefault(p["arm"], []).append(p)
    for a, x in A.items():
        if a not in ARMS: continue
        n = x["n"]; L = x["looks"][-1] if x["looks"] else None
        if n or op.get(a) or x["status"] != "running" or ARMS[a]["tier"] == "gen2":
            rows.append({"arm": a, "side": ARMS[a]["side"], "tier": ARMS[a]["tier"], "n": n, "open": len(op.get(a, [])), "win": round(100 * x["wins"] / n, 1) if n else None, "r": round(100 * x["sumR"] / n, 3) if n else None,
                         "eq": {v: round(q["mtm"], 2) for v, q in x["lev"].items()}, "dd": {v: round(q["dd"] * 100, 1) for v, q in x["lev"].items()}, "gh": speed(x, S.get("at") or time.time()), "status": x["status"], "next": (n // EVERY + 1) * EVERY,
                         "p": round(L["pCorr"], 4) if L else None, "why": (x.get("retired") or x.get("archived") or {}).get("why")})
    rows.sort(key=lambda r: (r["status"] in ("retired", "archived"), r["tier"] != "gen2", -min(r["n"] // 10, 1), r["n"] == 0, -max(r["gh"].values())))
    trades = {}
    for p in S.get("open") or []:
        k = (p["coin"], p["sd"], p["t"]); q = trades.setdefault(k, {"coin": p["coin"], "side": "LONG" if p["sd"] > 0 else "SHORT", "t": p["t"], "entry": p["entry"], "now": round(p["sd"] * (p["mark"] / p["entry"] - 1) * 100, 2), "arms": 0}); q["arms"] += 1
    ats = [t for t in S.get("ats") or [] if t >= (S.get("at") or 0) - DAY]
    return {"at": S.get("at"), "born": S.get("born"), "lastBar": S.get("lastBar"), "errors": S.get("errors") or {}, "near": S.get("near") or [], "signals": [s for s in S.get("signals") or [] if s["trigger"] not in I.DEAD_TRIGGERS][-12:][::-1], "signalsN": S.get("seq", 0), "missed": S.get("missed", 0),
            "armsN": len(ARMS), "closedN": sum(x["status"] in ("retired", "archived") for x in A.values()), "gen2Born": S.get("gen2Born"), "rows": rows, "open": sorted(trades.values(), key=lambda q: -q["t"])[:20], "openN": len(S.get("open") or []), "venues": S.get("venues") or {}, "runs24": len(ats), "gap": max([b - a for a, b in zip(ats, ats[1:])], default=0), "secs": S.get("secs"), "regime": S.get("regime"), "fpt": passage_table(S), "tape": S.get("tape") or {}, "fast": _fast(S)}

def _fast(S):
    from . import impulse_fast as FR
    return FR.view(S)

# ── the hourly side: cards, receipts, archive, hand-over ─────────────────────────────────────────────
def card(a): return a.replace("|", ".")          # the decision recorder refuses names with "|" (.github/scripts/sweep_decisions.py)

def label(a):
    x = ARMS.get(a) or {}; return f"{x.get('trigger', a).replace('_', ' ').lower()}" + (f" + {x['combo']}" if x.get("combo") else f" ({x['variant']})" if x.get("variant") not in (None, "BASE") else "") + f", {x.get('shape', '')} exit"

def hourly(R, now_iso, log=print, d=None):
    """reads the lane's branch (never writes it): keeps a small copy for the page and health, archives closed trades, keeps the cards and receipts"""
    from . import impulse_live as LV, archive
    quick = lambda S: (S.get("fast") or {}).get("passed") or {}
    from .challengers import _owner_decisions, _receipt
    from .calmtrend import _epoch
    S = LV.load_state(d); H_ = R.get("impulse") or {}; old = H_ if H_.get("v") == 2 else {"v": 2, "archT": 0}
    if not S: R["impulse"] = {**old, "note": "the 5-minute lane has not run yet"}; log("impulse: the 5-minute lane has not run yet"); return R["impulse"]
    seen, t0 = set(old.get("archKeys") or []), old.get("archT", 0)                       # two days of overlap: a trade can be booked late, after a pause of the lane
    new = [c for c in S["closed"] if c["exitT"] > t0 - 2 * DAY and f"{c['arm']}|{c['sid']}" not in seen]
    archive.keep("impulse_trades", new); keys = [f"{c['arm']}|{c['sid']}" for c in S["closed"] if c["exitT"] > max([old.get("archT", 0)] + [c["exitT"] for c in new]) - 2 * DAY]
    X = R["impulse"] = {"v": 2, "view": view(S), "archT": max([old.get("archT", 0)] + [c["exitT"] for c in new]), "archKeys": keys, "archived": old.get("archived", 0) + len(new), "note": ""}
    ok, no = _owner_decisions(); P = R.setdefault("impulsePending", {})
    for a, x in S["arms"].items():
        q = card(a)
        won = x.get("passed") or quick(S).get(a)                           # by the 30/60/90 exam or by the fast reader; a retired account keeps no card
        if a not in ARMS or not won or x["status"] in ("retired", "archived"): P.pop(q, None); continue
        k = f"impulse:{q}"; yes, nay = ok.get(k, ""), no.get(k, "")
        if nay and nay >= yes and time.time() - _epoch(nay) < 14 * DAY: P.pop(q, None); continue
        p = P.setdefault(q, {"since": now_iso}); p.update(won, label=label(a))
        if yes and yes > nay: p["approved"] = yes; _receipt(R, k, yes, "approved, waiting: goes into a separately reviewed build for real trades; it keeps running on paper meanwhile")
        else: p.pop("approved", None)
    log(f"impulse: lane last ran {(time.time() - S['at']) / 60:.0f} min ago, {len(new)} closed trades archived, {len(P)} cards"); return X

def hand_over(R, calls, now=None):
    """the chair gate's unlocked calls and today's market state, for the 5-minute lane"""
    reg = R.get("regimeNow"); reg = reg.get("state") or reg.get("reg") if isinstance(reg, dict) else reg
    p = f"{C.STATE_DIR}/collect/impulse_in.json"; os.makedirs(os.path.dirname(p), exist_ok=True)
    json.dump({"at": int(now or time.time()), "regime": str(reg or "unknown"), "calls": calls or [], "weather": {"at": (R.get("weather") or {}).get("at"), "coins": {c: [v.get("8"), v.get("ratio")] for c, v in ((R.get("weather") or {}).get("coins") or {}).items()}}}, open(p + ".tmp", "w")); os.replace(p + ".tmp", p)

FEEDS = (("hl_ctx", "Hyperliquid funding, open interest and premium", 3), ("fund_disp", "Funding gap between Binance, OKX and Hyperliquid", 3), ("cb_prem5", "Coinbase premium, 5 min (BTC, ETH, SOL)", 3),
         ("venue5", "Open interest and basis on 4 exchanges, 5 min", 3), ("deribit_opt", "Bitcoin and Ether options: skew, volatility, put / call", 3), ("macro5", "Dollar index and Bitcoin / Ether ETFs, 5 min", 80),
         ("stables_mints", "Stablecoin mints", 30))          # last = hours after which it counts as late (stock markets close at weekends; mints come when they come)

def page(R, now=None):
    """everything the dashboard's squeeze panel needs from the hourly run"""
    import pandas as pd
    from . import chairs
    now = now or time.time(); C_ = R.get("chairs") or {}; feeds = []
    for f, what, late in FEEDS:
        try: t = pd.read_parquet(f"{C.STATE_DIR}/collect/{f}.parquet", columns=["t"]).t; feeds.append({"what": what, "rows": int(len(t)), "newest": int(t.max()), "ok": bool(now - t.max() < late * 3600)})
        except Exception: feeds.append({"what": what, "rows": None, "newest": None, "ok": False})
    G = [{"layer": n, "side": s, "n": v.get("n", 0), "days": v.get("days", 0), "verdict": v.get("verdict")} for n, g in (C_.get("gate") or {}).items() for s, v in g.items()]
    G += [{"layer": f"feed: {n}", "side": s, "n": v.get("n", 0), "days": v.get("days", 0), "verdict": v.get("verdict")} for n, g in (C_.get("feeds") or {}).items() for s, v in g.items()]
    return {"view": (R.get("impulse") or {}).get("view"), "feeds": feeds, "chairs": {"born": C_.get("born"), "masked": chairs.summary(R)["masked"], "progress": sorted(G, key=lambda g: (-g["n"], g["layer"]))}}

def health(R, now=None):
    """(ok, detail) for the health report"""
    now = now or time.time(); V = (R.get("impulse") or {}).get("view") or {}
    if not V.get("at"): return False, "the 5-minute lane has not run yet"
    age = (now - V["at"]) / 60; bad = []
    if age > 45: bad.append(f"last run {age:.0f} min ago")
    if V.get("errors"): bad.append(f"problems: {json.dumps(V['errors'])[:160]}")
    if V.get("lastBar") and V["at"] - V["lastBar"] > 1800: bad.append(f"recorder {round((V['at'] - V['lastBar']) / 60)} min behind")
    return not bad, "; ".join(bad) or f"last run {age:.0f} min ago, {V.get('runs24')} runs in 24 h, {V.get('signalsN')} signals, {V.get('missed')} missed, {V.get('openN')} paper trades open"
