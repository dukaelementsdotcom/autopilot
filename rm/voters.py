"""THE VOTERS (owner, Dec 13 07:30 Nairobi: "list and live stream the voters grouped in categories, each group's vote weight, its history of how
it became a voter, what exactly influenced a trade, and invalidation: if a voter was the most influential on trades that then fail, flag it
for examination - not removal - maybe we are not reading it as we should").

Computed every hourly run from what executes (R['voters']):
  groups     the brain's evidence families (each a group of measurements), with each side's vote weight (the combiner's weight, and its
             share of all weights), how it came to vote (trained weekly, exam on unseen months, its 'without' check from rm/layers.py),
             and its weight history across retrains
  influence  for a call: each family's push = weight x (its log-odds - the base rate's log-odds); positive pushes FOR the trade
  calls      the newest scanned calls and Blitz's open trade, with every family's push and the most influential one
  trades     every closed trade (Blitz and the Arbiter's record, archive 'tradefeatures'): which family pushed hardest, and how those trades
             ended; a family whose top-influence trades clearly lose more than the rest is flagged EXAMINE (not removed)
  witnesses  outside-data families racing to become voters (rm/layers.py add-on test), with when they entered and how far they are
Note: weights are today's brain's; a trade from before the last retrain is explained with today's weights (shown on the page)."""
import time, math

PLAIN = {
    "positioning": "who holds positions: open interest, top traders, all traders' long/short",
    "flow": "taker buying vs selling (who is hitting the market)",
    "trend": "price trend and momentum",
    "volatility": "how much the coin moves now vs normal",
    "leverage": "futures premium and funding (Binance and Hyperliquid)",
    "realmoney": "spot (real money) vs futures",
    "mood": "market mood: Bitcoin, fear and greed, Coinbase premium, options volatility, stablecoins, hour and day",
    "invented": "measurements invented by the (retired) evolution engine and staged before Dec 13",
    "similar": "what happened after the 50 most similar past moments",
}
EXAMINE_MIN = 15                # trades where a family was the top influence before it can be flagged
EXAMINE_Z = 1.96                # its trades' win rate below the OTHER families' trades' by a clear margin (two-proportion z, one-sided)
RECORD_KEYS = {"odds", "active", "v2", "relaxedBar", "flat", "events", "size"}     # the Arbiter record's own settings (anything else = a contestant)
DAYS = 90

def _lg(p):
    p = min(max(float(p), 1e-3), 1 - 1e-3); return math.log(p / (1 - p))

def pushes(fams, side, model, damp=None):
    """each family's push on one call, exactly as the combiner adds it: weight x (1 - drift damping) x (logit(its odds) - logit(base));
    positive = for the trade. (Stacked outside families and the small online adjustment are not in it.)"""
    m = (model or {}).get(side) or {}; w = m.get("weights") or {}; b = m.get("base"); d = ((damp or {}).get(side) or {})
    if not fams or b is None: return {}
    return {f: round(float(w.get(f, 0.0)) * (1 - float((d.get(f) or {}).get("d", 0.0))) * (_lg(p) - _lg(b)), 4) for f, p in fams.items() if p is not None and f in w}

def top(push):
    pos = {f: v for f, v in push.items() if v > 0}
    return max(pos, key=pos.get) if pos else None

def build(R, mem=None, trades=None):
    from . import referee as RF, lanes as LN
    M = R.get("model") or {}; V = R.setdefault("voters", {}); now = time.strftime("%Y-%m-%d %H:%M", time.gmtime())
    hist = V.setdefault("weightHist", [])
    if M.get("trainedAt") and (not hist or hist[-1]["at"] != M["trainedAt"]):
        hist.append({"at": M["trainedAt"], **{s: (M.get(s) or {}).get("weights") for s in ("long", "short")}}); del hist[:-12]
    LY = (R.get("layers") or {}).get("baseFamilies") or {}
    groups = []
    for f in list(RF.FAMILIES) + ["invented", "similar"]:
        g = {"name": f, "plain": PLAIN.get(f, ""), "members": (list(RF.KNN_FEATS) if f == "similar" else ["the staged evolved measurements (p_u_*)"] if f == "invented" else list(RF.FAMILIES.get(f, []))), "sides": {}}
        for s in ("short", "long"):
            w = ((M.get(s) or {}).get("weights") or {})
            if f in w:
                tot = sum(abs(x) for x in w.values()) or 1.0
                g["sides"][s] = {"weight": w[f], "share": round(abs(w[f]) / tot, 3), "history": [round((h.get(s) or {}).get(f, 0.0), 3) for h in hist if h.get(s)]}
        bc = LY.get(f) or {}
        g["check"] = {"verdict": bc.get("verdict"), "days": bc.get("moves"), "t": bc.get("t")} if bc else None
        g["how"] = (f"one of the brain's evidence groups since it was built; retrained every week (last {M.get('trainedAt') or '?'}), its weight learned on a "
                    f"validation year; the brain's latest exam on unseen months - short: {((M.get('short') or {}).get('why')) or '?'}; long: {((M.get('long') or {}).get('why')) or '?'}. "
                    "Its 'without it' check (right) re-tests it on the live calls every hour")
        groups.append(g)
    V["groups"] = groups
    calls = []
    for x in ((R.get("look") or {}).get("rows") or [])[:8]:
        side = str(x.get("side", "")).lower(); p = pushes(x.get("fams"), side, M, R.get("damp"))
        calls.append({"coin": x.get("coin"), "side": side, "prob": x.get("prob"), "need": x.get("need"), "off": x.get("off"), "push": p, "top": top(p), "kind": "scanned call"})
    for q in ((((R.get("chal") or {}).get("blitz") or {}).get("acct") or {}).get("open") or []):
        side = str(q.get("side", "")).lower(); p = pushes(q.get("fams"), side, M, R.get("damp"))
        calls.insert(0, {"coin": q.get("coin"), "side": side, "prob": q.get("prob"), "push": p, "top": top(p), "kind": "Blitz's open trade (the real account copies it)"})
    V["calls"] = calls
    if trades is None:
        from . import archive
        try: trades = archive.read("tradefeatures")
        except Exception: trades = []
    cut = time.time() - DAYS * 86400; rows = []; seen = set()
    for t in trades:
        cfg = t.get("cfg") or {}; spec = cfg.get("spec")
        if (t.get("t") or 0) < cut or t.get("usd") is None or not t.get("fams"): continue
        if spec == "blitz": who = "Blitz"
        elif spec is None and cfg.get("v2") and set(cfg) <= RECORD_KEYS: who = "Arbiter record"     # review: only the record, not other contestants
        else: continue
        key = (who, t.get("coin"), t.get("side"), t.get("t"))
        if key in seen: continue
        seen.add(key); side = str(t.get("side", "")).lower(); p = pushes(t["fams"], side, M, R.get("damp")); tp = top(p)
        rows.append({"who": who, "top": tp, "won": float(t["usd"]) > 0, "pct": t.get("pct"), "t": t.get("t"), "coin": t.get("coin"), "side": side, "push": p})
    allw = (sum(r["won"] for r in rows) / len(rows)) if rows else None; stats = {}; infl = {}
    for r in rows:
        for f, v in r["push"].items(): infl.setdefault(f, []).append(abs(v))
        if r["top"]: s_ = stats.setdefault(r["top"], {"n": 0, "won": 0}); s_["n"] += 1; s_["won"] += int(r["won"])
    exam = []
    for f, s_ in stats.items():
        s_["winRate"] = round(s_["won"] / s_["n"], 3)
        on, ow = len(rows) - s_["n"], sum(r["won"] for r in rows) - s_["won"]          # review: compared with the OTHER families' trades
        if s_["n"] >= EXAMINE_MIN and on >= EXAMINE_MIN:
            p1, p2 = s_["won"] / s_["n"], ow / on; pp = (s_["won"] + ow) / (s_["n"] + on)
            se = math.sqrt(max(1e-9, pp * (1 - pp) * (1 / s_["n"] + 1 / on))); z = (p1 - p2) / se; s_["z"] = round(z, 2); s_["othersWin"] = round(p2, 3)
            if z <= -EXAMINE_Z:
                s_["examine"] = (f"when {f} pushed hardest, {s_['won']} of {s_['n']} trades won ({p1:.0%}) vs {p2:.0%} when another group did "
                                 f"(clear gap, z {z:.1f}): examine how it is read (not removed)")
                exam.append(f)
    tot = sum(sum(v) / len(v) for v in infl.values()) or 1.0
    V["influence"] = {f: {"meanPush": round(sum(v) / len(v), 4), "share": round(sum(v) / len(v) / tot, 3)} for f, v in infl.items()}
    for r in rows: r.pop("push", None)
    V["trades"] = {"n": len(rows), "winRate": round(allw, 3) if allw is not None else None, "byTop": stats, "examine": exam, "days": DAYS,
                   "recent": sorted(rows, key=lambda r: -(r["t"] or 0))[:12]}
    S = R.get("layers") or {}; chal = R.get("chal") or {}; W = R.get("witnesses") or {}; wit = []
    from . import layers as L_
    for n in sorted(chal):
        if not L_.is_family(n): continue
        te = (S.get("tests") or {}).get(n) or {}
        wit.append({"name": n, "entered": chal[n].get("born"), "what": str(chal[n].get("what") or (W.get(n[8:]) or {}).get("what") or "")[:160],
                    "status": ("stacked (votes now)" if n in (S.get("stack") or []) else "racing" if n in (S.get("racing") or []) else
                               "waiting in line" if n in (S.get("queue") or []) else "left the race" if n in (S.get("done") or {}) else "recording"),
                    "days": te.get("moves"), "t": te.get("t"), "verdict": te.get("verdict")})
    V["witnesses"] = wit; V["at"] = now; V["trainedAt"] = M.get("trainedAt")
    return V
