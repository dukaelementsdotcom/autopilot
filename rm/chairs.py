"""CHAIRS: a paper-only, forward-only test of two ideas. It changes NOTHING live: it only writes R['chairs'].

THE FROZEN RULES, in plain English

1. Signed regime mask. The voter map says, for each voter group, side (long / short) and market state (up-calm, up-wild, down-calm,
   down-wild), whether the group 'helps', 'hurts' or neither. Where it says 'hurts' AND the brain's weight for that group on that side is positive (so it still pushes the wrong way there), that group's push on the odds is removed (set to 0); a group the brain already weighs negatively there is kept, because it is already read upside down;
   everywhere else it is left alone. The push is the one the brain really adds (rm/voters.pushes): the brain is a logistic combiner, so
   its odds in log-odds form are a constant plus the sum of the pushes, and removing a push is a plain subtraction:
       masked odds = sigmoid( logit(odds) - removed pushes ).
   The small online adjustment and any stacked outside families are left as they are.
   No hindsight: the mask and the voter weights in force are written down with the hour they started (R['chairs']['masks']). A call is
   only ever judged with the mask that already existed at its hour, never with one learned later.
   Scoring: log-loss and Brier score (both: smaller = better) of the brain's raw odds against the masked raw odds, per side.

2. Two-path promotion gate, for every racing layer, long and short separately, on forward calls with a known result only.
   Nothing is judged before 300 such calls on 10 separate days.
   REPLACEMENT (takes over a voter group's chair): it moves like that group (rank correlation 0.60 or more, either sign), has real skill of its own (AUC range above 0.50), picks winners
   at least as well (AUC not below the group's), and moves EARLIER (lead above 0). Ledger rows do not store how far a trade went against
   us (MAE), so timing stands in for MAE.
   HELPER (opens a new chair): it is unlike both volatility and trend (correlation under 0.35 with each), it picks winners better than a
   coin flip (the low end of the 90% range of its AUC is above 0.50; whole days are resampled), and adding it to the odds lowers
   log-loss on the second half of the days after being fitted on the first half (the last 48 hours of the first half are left out,
   because their results overlap the second half).
   Unlike / like is measured two ways and the LARGER counts: rank correlation, and mutual information put on the same 0-1 scale (sees bent relations too). A replacement
   must also send more information forward than it receives (transfer entropy over 6 hours, both directions). The eight new data feeds are judged the same way as possible new
   chairs (judge_feed). These parts were added on Dec 23, when no forward call had been scored yet.
   AUC = the chance a winning call was rated above a losing one (0.50 = coin flip). Lead = how much better the layer matches the group's
   value 6 hours LATER than 6 hours EARLIER, on the same coin.
   Verdicts are RECORDED ONLY. Putting a layer into the live odds needs the owner's Approve and a reviewed code change later.

3. Paper calls (calls_now): ledger calls of the decision hour that the live Arbiter did NOT grade A or B, whose live calibrated odds were
   under the B bar (break-even + half the margin) and whose masked odds, calibrated the same way the live odds are, reach it. Plus, for a
   layer with a HELPER verdict, calls not graded A/B where that layer's own odds reach the bar. Unfamiliar situations are left out, as
   live. At most 10 an hour, highest masked odds first. This module only returns them; another module enters them on paper."""
import time
import numpy as np
from . import voters as VT
from . import integrity as IG
from . import layers as LY
from . import archive

H = 3600
EVERY = 6 * H
MIN_ROWS, MIN_DAYS = 300, 10
RHO_LOW, RHO_HIGH = 0.35, 0.60
BOOT, SEED = 2000, 7
EMBARGO = 48 * H
LEAD_H = 6
MAX_CALLS = 10
SIDES = ("long", "short")

def _logit(p):
    p = np.clip(np.asarray(p, float), 1e-6, 1 - 1e-6); return np.log(p / (1 - p))

def _sig(z):
    return 1.0 / (1.0 + np.exp(-np.asarray(z, float)))

# ── 1. the mask ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def mask_from(cells, model=None):
    """{'family|side|state': 0 where the voter map says hurts AND the combiner still pushes that way, else 1}.
    'hurts' = in that state the calls this group liked most did worse. If the combiner's weight for the group on that side is already negative,
    the brain already reads it upside down there, so it is kept (Dec 23 rule, written before any forward result). Without weights: every 'hurts' cell is zeroed."""
    out = {}
    for k, c in (cells or {}).items():
        f, s = k.split("|")[:2]; w = (((model or {}).get(s) or {}).get("weights") or {}).get(f)
        out[k] = 0 if (c or {}).get("v") == "hurts" and (w is None or float(w) > 0) else 1
    return out

def _snapshot(R):
    """what is needed to mask a call today: the zeroed cells and the combiner's weights (they change at a retrain)"""
    cells = (R.get("voterMap") or {}).get("cells") or {}
    model = {}; damp = {}
    for s in SIDES:
        m = (R.get("model") or {}).get(s) or {}
        if m.get("weights") and m.get("base") is not None: model[s] = {"weights": dict(m["weights"]), "base": m["base"]}
        d = (R.get("damp") or {}).get(s) or {}
        damp[s] = {f: {"d": round(float(v.get("d", 0.0)), 2)} for f, v in d.items() if v.get("d")}
    return {"zero": sorted(k for k, v in mask_from(cells, model).items() if v == 0), "model": model, "damp": damp}

def _remember(C, R, now):
    snap = _snapshot(R)
    if not snap["model"]: return
    hist = C.setdefault("masks", []); t0 = int(now // H) * H
    if hist and all(hist[-1][k] == snap[k] for k in ("zero", "model", "damp")): return
    if hist and hist[-1]["from"] == t0: hist[-1].update(snap)
    else: hist.append(dict(snap, **{"from": t0}))

def _in_force(C, t):
    """the snapshot that already existed at hour t (None = there was none)"""
    for e in reversed(C.get("masks") or []):
        if e["from"] <= t: return e
    return None

def removed_push(x, snap):
    """sum of the pushes the mask removes from this call"""
    side, reg = x.get("side"), x.get("reg")
    zero = set(snap["zero"])
    p = VT.pushes(x.get("fams"), side, snap["model"], snap["damp"])
    return float(sum(v for f, v in p.items() if f"{f}|{side}|{reg}" in zero))

def masked_prob(x, snap, prob=None):
    p = x["prob"] if prob is None else prob
    d = removed_push(x, snap)
    return float(p) if d == 0 else float(_sig(_logit(p) - d))

# ── data ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _rows(R, born):
    out = {}
    for x in archive.read("ledger") + (R.get("ledger") or []):
        if x.get("t", 0) >= born: out[(x["coin"], x["side"], x["t"])] = x
    return sorted(out.values(), key=lambda x: (x["t"], x["coin"], x["side"]))

# nonlinear dependence (Dec 23, before any forward call had been judged)
def info_corr(a, b, bins=5):
    """mutual information of two readings in 5 x 5 equal-count boxes (Miller-Madow corrected), put on the scale of a correlation: sqrt(1 - exp(-2 MI)).
    For a straight-line normal relation it equals |correlation|; it also sees bent and U-shaped ones."""
    a, b = np.asarray(a, float), np.asarray(b, float); ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 50: return None
    x, y = _boxes(a[ok], bins), _boxes(b[ok], bins); mi = _H(x) + _H(y) - _H(x * bins + y)
    return float(np.sqrt(1 - np.exp(-2 * max(mi, 0.0))))

def _boxes(v, k): return np.searchsorted(np.unique(np.quantile(v, np.arange(1, k) / k)), v, side="right")

def _H(z):
    c = np.unique(z, return_counts=True)[1]; p = c / c.sum(); return float(-(p * np.log(p)).sum() + (len(p) - 1) / (2 * c.sum()))

def transfer(x, y, y2, k=3):
    """transfer entropy x -> y: how much x now tells about y later that y now does not (3 x 3 x 3 boxes)"""
    x, y, y2 = (np.asarray(v, float) for v in (x, y, y2)); ok = np.isfinite(x) & np.isfinite(y) & np.isfinite(y2)
    if ok.sum() < 100: return None
    a, b, c = _boxes(x[ok], k), _boxes(y[ok], k), _boxes(y2[ok], k); return float(_H(b * k + c) + _H(a * k + b) - _H(b) - _H((a * k + b) * k + c))

def dependence(a, b):
    """the larger of |rank correlation| and the information correlation"""
    v = [abs(z) for z in (spearman(a, b), info_corr(a, b)) if z is not None]; return max(v) if v else None

def _losses(y, p):
    p = np.clip(p, 1e-3, 1 - 1e-3)
    return (round(float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))), 5), round(float(np.mean((p - y) ** 2)), 5))

def _record(C, rows):
    out = {}
    for s in SIDES:
        d = [(x, _in_force(C, x["t"])) for x in rows if x["side"] == s and x.get("y") is not None]
        d = [(x, e) for x, e in d if e]
        if not d: out[s] = {"n": 0, "days": 0}; continue
        y = np.array([x["y"] for x, _ in d], float); p = np.array([x["prob"] for x, _ in d], float)
        q = np.array([masked_prob(x, e) for x, e in d])
        (ll, br), (mll, mbr) = _losses(y, p), _losses(y, q)
        out[s] = {"n": len(d), "days": len({x["t"] // 86400 for x, _ in d}), "changed": int(np.sum(np.abs(p - q) > 1e-9)),
                  "liveLogLoss": ll, "maskedLogLoss": mll, "liveBrier": br, "maskedBrier": mbr}
    return out

# ── 2. the gate ─────────────────────────────────────────────────────────────────────────────────────────────────────────
def spearman(a, b):
    import pandas as pd
    a = np.asarray(a, float); b = np.asarray(b, float); ok = np.isfinite(a) & np.isfinite(b)
    if ok.sum() < 3: return None
    ra = pd.Series(a[ok]).rank().values; rb = pd.Series(b[ok]).rank().values
    if ra.std() == 0 or rb.std() == 0: return None
    return float(np.corrcoef(ra, rb)[0, 1])

def auc_days(p, y, day, B=BOOT, seed=SEED):
    """(AUC, low, high): 90% range with whole days resampled. W[i, j] = winner-of-day-i above loser-of-day-j pairs (ties count half),
    so each resample is exact and cheap."""
    p = np.asarray(p, float); y = np.asarray(y, int); ok = np.isfinite(p)
    p, y = p[ok], y[ok]; u, inv = np.unique(np.asarray(day)[ok], return_inverse=True); D = len(u)
    pos, neg = y == 1, y == 0
    npos = np.bincount(inv[pos], minlength=D).astype(float); nneg = np.bincount(inv[neg], minlength=D).astype(float)
    if not npos.sum() or not nneg.sum(): return None, None, None
    W = np.zeros((D, D)); pp, pi = p[pos], inv[pos]
    for j in range(D):
        q = np.sort(p[neg & (inv == j)])
        if not len(q): continue
        wins = 0.5 * (np.searchsorted(q, pp, "left") + np.searchsorted(q, pp, "right"))
        W[:, j] = np.bincount(pi, wins, minlength=D)
    point = float(W.sum() / (npos.sum() * nneg.sum()))
    c = np.random.default_rng(seed).multinomial(D, np.ones(D) / D, size=B).astype(float)
    den = (c @ npos) * (c @ nneg); good = den > 0
    if not good.any(): return point, None, None
    boot = np.einsum("bi,bi->b", c @ W, c)[good] / den[good]
    return point, float(np.percentile(boot, 5)), float(np.percentile(boot, 95))

def logloss_gain(prob, layer, y, t):
    """fit on the first half of the days, judge on the second half: log-loss of logit(prob) alone minus with the layer added
    (above 0 = the layer helps). None = cannot be fitted."""
    from sklearn.linear_model import LogisticRegression
    day = t // 86400; u = np.unique(day)
    if len(u) < 2: return None
    cut = u[len(u) // 2]; te = day >= cut; tr = t < cut * 86400 - EMBARGO
    if tr.sum() < 30 or len(np.unique(y[tr])) < 2: return None
    X = np.column_stack([_logit(prob), _logit(layer)]); res = []
    for k in (1, 2):
        m = LogisticRegression(C=1e4, max_iter=1000).fit(X[tr, :k], y[tr])
        res.append(_losses(y[te].astype(float), m.predict_proba(X[te, :k])[:, 1])[0])
    return float(res[0] - res[1])

def _fam_index(rows):
    return {(x["coin"], x["side"], x["t"]): x.get("fams") or {} for x in rows}

def _fam_at(idx, x, hours, fam):
    """that family's value on the same coin and side `hours` away (nearest recorded call within 2 hours of it)"""
    for off in (0, -1, 1, -2, 2):
        f = idx.get((x["coin"], x["side"], x["t"] + (hours + off) * H))
        if f is not None and f.get(fam) is not None: return f[fam]
    return np.nan

def judge(layer, d, idx):
    """one layer, one side; d = its labelled forward rows, idx = families of every forward row (for timing)"""
    days = len({x["t"] // 86400 for x in d})
    if len(d) < MIN_ROWS or days < MIN_DAYS:
        return {"verdict": "waiting", "n": len(d), "days": days, "why": f"waiting: {len(d)} of {MIN_ROWS}, {days} of {MIN_DAYS} days"}
    t = np.array([x["t"] for x in d]); y = np.array([x["y"] for x in d], int); day = t // 86400
    p = np.array([x["cp"][layer]["p"] for x in d], float); prob = np.array([x["prob"] for x in d], float)
    names = sorted({f for x in d for f in (x.get("fams") or {})})
    F = {f: np.array([(x.get("fams") or {}).get(f, np.nan) for x in d], float) for f in names}
    rho = {f: spearman(p, v) for f, v in F.items()}
    known = {f: r for f, r in ((f, dependence(p, v)) for f, v in F.items()) if r is not None}
    chair = max(known, key=lambda f: known[f]) if known else None; te = None
    auc, lo, hi = auc_days(p, y, day)
    fam_auc = auc_days(F[chair], y, day, B=1)[0] if chair else None
    live_auc = auc_days(prob, y, day, B=1)[0]
    lead = None
    if chair:
        a = spearman(p, [_fam_at(idx, x, LEAD_H, chair) for x in d]); b = spearman(p, [_fam_at(idx, x, -LEAD_H, chair) for x in d])
        if a is not None and b is not None: lead = a - b
        here = F[chair]; later = [_fam_at(idx, x, LEAD_H, chair) for x in d]; own = {(x["coin"], x["side"], x["t"]): {layer: x["cp"][layer]["p"]} for x in d}
        out_, in_ = transfer(p, here, later), transfer(here, p, [_fam_at(own, x, LEAD_H, layer) for x in d]); te = None if out_ is None or in_ is None else out_ - in_
    gain = logloss_gain(prob, p, y, t)
    rv, rt = known.get("volatility"), known.get("trend")
    replace = bool(chair and te is not None and te > 0 and known[chair] >= RHO_HIGH and lo is not None and lo > 0.50 and auc is not None and fam_auc is not None and auc >= fam_auc and lead is not None and lead > 0)
    helper = bool(rv is not None and rt is not None and abs(rv) < RHO_LOW and abs(rt) < RHO_LOW and lo is not None and lo > 0.50 and gain is not None and gain > 0)
    r = lambda v: None if v is None else round(float(v), 4)
    return {"verdict": "REPLACEMENT" if replace else "HELPER" if helper else "no", "n": len(d), "days": days, "rhoVol": r(rv), "rhoTrend": r(rt),
            "chair": chair, "rhoChair": r(known.get(chair)), "auc": r(auc), "lo": r(lo), "hi": r(hi), "chairAuc": r(fam_auc), "liveAuc": r(live_auc),
            "lead": r(lead), "te": r(te), "gain": None if gain is None else round(gain, 5), "evicts": chair if replace else None}

def _layers(R):
    return [n for n in ((R.get("layers") or {}).get("racing") or []) if n != "champion"]

def _gate(R, rows):
    idx = _fam_index(rows); out = {}
    for n in _layers(R):
        have = [x for x in rows if ((x.get("cp") or {}).get(n) or {}).get("p") is not None]
        if not have: continue          # no odds of its own on any forward call (e.g. state-weights)
        out[n] = {s: judge(n, [x for x in have if x["side"] == s and x.get("y") is not None], idx) for s in SIDES}
    return out

# ── the new data feeds as candidate chairs ──────────────────────────────────────────────────────────────────────────────
FEEDS = ("funding gap", "Hyperliquid funding lead", "Coinbase premium", "basis", "open interest 1 h", "options skew 24 h", "dollar 1 h", "ETF volume burst")

def feed_values(rows):
    """{feed: value per row}, using only what was already recorded when the call's hour t began (hourly rows count from the end of their hour, 5-minute bars from their close)"""
    import pandas as pd, os
    from . import config as C
    t = np.array([x["t"] for x in rows], "int64"); coin = [x["coin"] for x in rows]; out = {}
    def tab(n):
        p = f"{C.STATE_DIR}/collect/{n}.parquet"; return pd.read_parquet(p) if os.path.exists(p) else pd.DataFrame(columns=["t", "coin"])
    def asof(d, col, known, old, back=0, by=True):
        """newest value known by t - back and at most `old` seconds older"""
        d = d[d[col].notna()] if col in d else d.iloc[:0]
        if d.empty: return np.full(len(t), np.nan)
        r = pd.DataFrame({"k": d.t.astype("int64") + known, "v": d[col].astype(float), **({"coin": d.coin.astype(str)} if by else {})}).sort_values("k"); q = pd.DataFrame({"k": t - back, "i": np.arange(len(t)), **({"coin": pd.Series(coin, dtype=str)} if by else {})}).sort_values("k")
        if by: r["coin"] = r.coin.astype(object); q["coin"] = q.coin.astype(object)
        return pd.merge_asof(q, r, on="k", tolerance=int(old), **({"by": "coin"} if by else {})).sort_values("i").v.to_numpy()
    f = tab("fund_disp"); out["funding gap"] = asof(f, "disp", H, 3 * H); out["Hyperliquid funding lead"] = asof(f, "lead", H, 3 * H)
    c = tab("cb_prem5")
    if len(c): c = c[c.coin == "BTC"].sort_values("t"); c = c.assign(x=c.prem.rolling(6).mean() - c.prem.rolling(288, min_periods=200).mean())
    out["Coinbase premium"] = asof(c, "x", 300, 2 * H, by=False)
    v = tab("venue5")
    if len(v): v = v.assign(bs=v[[k for k in v if k.startswith("bs_")]].median(axis=1), oi=v[[k for k in v if k.startswith("oi_")]].sum(axis=1, min_count=4))
    out["basis"] = asof(v, "bs", 60, 2 * H); out["open interest 1 h"] = asof(v, "oi", 60, H) / asof(v, "oi", 60, H, back=H) - 1
    o = tab("deribit_opt"); o = o[o.cur == "BTC"] if len(o) else o; out["options skew 24 h"] = asof(o, "rr25_7", H, 4 * H, by=False) - asof(o, "rr25_7", H, 4 * H, back=24 * H, by=False)
    m = tab("macro5"); d = m[m.coin == "DXY"] if len(m) else m; out["dollar 1 h"] = asof(d, "c", 300, 2 * H, by=False) / asof(d, "c", 300, 2 * H, back=H, by=False) - 1
    e = m[m.coin == "IBIT"].sort_values("t") if len(m) else m
    if len(e): e = e.assign(x=np.log1p(e.v.rolling(12).mean()) - np.log1p(e.v.rolling(390, min_periods=78).mean()))
    out["ETF volume burst"] = asof(e, "x", 300, 2 * H, by=False)
    return {k: np.asarray(out[k], float) for k in FEEDS}

def judge_feed(v, d):
    """one feed, one side. Its direction is learned on the first half of the days and everything is judged on the second half (48 h in between left out). HELPER = little shared information with
    volatility and trend (below 0.35), picks winners (low end of the AUC range above 0.50) and lowers log-loss when added to the odds. Recorded only."""
    ok = np.isfinite(v); d = [x for x, k in zip(d, ok) if k]; v = v[ok]; days = len({x["t"] // 86400 for x in d}); base = {"n": len(d), "days": days}
    if len(d) < MIN_ROWS or days < MIN_DAYS: return {"verdict": "waiting", **base, "why": f"waiting: {len(d)} of {MIN_ROWS}, {days} of {MIN_DAYS} days"}
    t = np.array([x["t"] for x in d]); y = np.array([x["y"] for x in d], int); prob = np.array([x["prob"] for x in d], float); day = t // 86400; u = np.unique(day); cut = u[len(u) // 2]; tr, te = t < cut * 86400 - EMBARGO, day >= cut
    if tr.sum() < 30 or v[tr].std() == 0 or len(set(y[tr])) < 2: return {"verdict": "no", **base, "why": "no variation to learn from"}
    z = np.clip((v - v[tr].mean()) / v[tr].std(), -5, 5); sg = np.sign(spearman(z[tr], y[tr]) or 1.0); auc, lo, hi = auc_days(sg * z[te], y[te], day[te]); gain = logloss_gain(prob, _sig(sg * z), y, t)
    dep = {f: dependence(z, [(x.get("fams") or {}).get(f, np.nan) for x in d]) for f in ("volatility", "trend")}; r = lambda q: None if q is None else round(float(q), 4)
    good = all(q is not None and q < RHO_LOW for q in dep.values()) and lo is not None and lo > 0.50 and gain is not None and gain > 0
    return {"verdict": "HELPER" if good else "no", **base, "rhoVol": r(dep["volatility"]), "rhoTrend": r(dep["trend"]), "auc": r(auc), "lo": r(lo), "hi": r(hi), "gain": r(gain), "sign": int(sg)}

def _feed_gate(rows):
    lab = [x for x in rows if x.get("y") is not None]
    if not lab: return {f: {s: {"verdict": "waiting", "n": 0, "days": 0, "why": f"waiting: 0 of {MIN_ROWS}, 0 of {MIN_DAYS} days"} for s in SIDES} for f in FEEDS}
    V = feed_values(lab); side = np.array([x["side"] for x in lab])
    return {f: {s: judge_feed(V[f][side == s], [x for x in lab if x["side"] == s]) for s in SIDES} for f in FEEDS}

# ── hourly entry point ──────────────────────────────────────────────────────────────────────────────────────────────────
def update(R, now=None, log=print):
    now = now or time.time()
    C = R.setdefault("chairs", {})
    C.setdefault("born", int(now // H) * H)
    _remember(C, R, now)                                    # every hour: cheap, and the mask is dated when it starts
    if C.get("at") and now - C["at"] < EVERY and ("feeds" in C or "feedError" in C): return C
    rows = _rows(R, C["born"])
    C["record"] = _record(C, rows)
    C["gate"] = _gate(R, rows)
    try: C["feeds"] = _feed_gate(rows); C.pop("feedError", None)
    except Exception as e: C["feedError"] = f"{type(e).__name__}: {str(e)[:120]}"
    C["at"] = now
    n = sum(v["n"] for v in C["record"].values())
    found = [f"{k} {s} {v['verdict']}" for k, g in C["gate"].items() for s, v in g.items() if v["verdict"] in ("HELPER", "REPLACEMENT")]
    log(f"chairs (paper): {n} forward calls scored, {len((C.get('masks') or [{}])[-1].get('zero', []))} cells masked, verdicts: {', '.join(found) or 'none yet'}")
    return C

# ── 3. paper calls ──────────────────────────────────────────────────────────────────────────────────────────────────────
def calls_now(R, t):
    C = R.get("chairs") or {}
    if not C.get("masks") or t < C.get("born", 0): return []
    snap = _in_force(C, t) or C["masks"][-1]
    helpers = {(n, s) for n, g in (C.get("gate") or {}).items() for s, v in g.items() if v.get("verdict") == "HELPER"}
    out = []
    for x in R.get("ledger") or []:
        champ = (x.get("cp") or {}).get("champion") or {}
        if x.get("t") != t or x.get("unf") or champ.get("g") in ("A", "B") or x.get("be") is None or x.get("need") is None: continue
        bar = x["be"] + (x["need"] - x["be"]) / 2
        # the live odds are the calibrated ones: push the mask through the same two steps (stacked families, then recalibration)
        removed = removed_push(x, snap)
        lay = LY.ledger_prob(R, x)
        q = IG.recal_prob(R, x["side"], float(_sig(_logit(lay) - removed)) if removed else lay)
        live = champ.get("p", IG.recal_prob(R, x["side"], lay))
        why = []
        if removed and live < bar <= q:
            zero = [k.split("|")[0] for k in snap["zero"] if k.split("|")[1:] == [x["side"], x.get("reg")]]
            why.append(f"mask unlocks: odds {live:.3f} -> {q:.3f}, bar {bar:.3f} (muted: {', '.join(zero)})")
        for n, s in sorted(helpers):
            p = ((x.get("cp") or {}).get(n) or {}).get("p")
            if s == x["side"] and p is not None and p >= bar: why.append(f"helper {n}: odds {p:.3f}, bar {bar:.3f}")
        if why: out.append((q, {"src": "CHAIR", "coin": x["coin"], "side": x["side"], "t": t, "why": "; ".join(why)}))
    out.sort(key=lambda z: (-z[0], z[1]["coin"], z[1]["side"]))
    return [c for _, c in out[:MAX_CALLS]]

def summary(R):
    C = R.get("chairs") or {}
    last = (C.get("masks") or [{}])[-1]
    return {"born": C.get("born"), "masked": last.get("zero", []),
            "gate": {n: {s: (v["why"] if v["verdict"] == "waiting" else v["verdict"]) for s, v in g.items()} for n, g in (C.get("gate") or {}).items()},
            "logLoss": {s: {"n": v.get("n", 0), "live": v.get("liveLogLoss"), "masked": v.get("maskedLogLoss")} for s, v in (C.get("record") or {}).items()}}
