"""THE FULL-DATA ARBITER (owner, Dec 8): "the Arbiter sees every factor we collect, learns from the past how each one's rise / fall
relates to price (a bias, some neutral), the strong ones earn vote weight, the weighted votes make the odds."

ONE shadow contestant, "full-data" (odds kind, scored on the same ledger as the champion). It answers the Arbiter's own question
(reach +2% before the stop within 48h, per side, same candidate rows) but its evidence is the 9 Arbiter families PLUS one voice for
EVERY other measurement group in the panel: all witnesses (book, liquidations, CVD, cross-exchange OI, whales, on-chain, macro,
sectors, mood / global / flows, shock, recorder, news), every auto-discovered table, evolved voters (e_*), the trend reader, and any
unclaimed w_* column. Nothing is left on an island.

How the weights are learned
  1. each group is one voice: a small, heavily regularised gradient-boosted model on the DISCOVERY years (only where the evidence exists)
     turns its measurements into an opinion; "lean" = logit(opinion) - logit(base rate): positive = bias for, 0 = neutral
  2. a missing group (no history, or no data this hour) leans exactly 0: neutral, never a crash
  3. voices that move together (|corr| > 0.85 on the validation year) are merged and share ONE vote
  4. an L2 logistic combiner (strength chosen by TIME-ORDERED walk-forward folds on the validation year, 48h purge between train and test)
     turns the votes into odds; weak or noisy voices shrink toward 0, strong ones keep weight
  5. groups with too little history for step 1 (our own recordings, new tables) learn from the Arbiter's live scored candidates instead
     (a small L2 correction on top, trained on the earlier 70%, examined on the later 30%, 2-day gap), refit daily as they mature
No look-ahead: validation starts 48h after discovery ends, the final exam starts 48h after validation ends and ends 48h before the newest
labelled hour (the label horizon); macro and on-chain are shifted a further day, the trend reader (built on the same hour's close)
one hour; a column that correlates with the same-hour or the next-24h return (a leak) is dropped before training.
Costs: everything is graded at R["costs"]["default"] (rm/costs.py: measured fills blended with config.FEE, never below FEE; fallback 0.35%).
It never touches the champion: it only returns odds to the contestant path; promotion is queued for the owner (challengers.promote)."""
import os, time, math, numpy as np, pandas as pd
from . import config as C

H = 3600; DAY = 86400
PATH = lambda: f"{C.DATA_DIR}/models/fulldata.joblib"
NAME = "full-data"
PURGE_H = 48                                  # = referee.HORIZON: no label may reach across a split
SHIFT = {"macro": 24, "onchain": 24, "regime": 1}     # extra hours before a group is known (FRED / Coin Metrics publish after their date; p_mtrend uses the same hour's close)
SINGLE = {"regime": ["p_mtrend"]}
TIMING = ("tod_sin", "tod_cos", "dow_sin", "dow_cos")
def add_timing(P):
    """hour of day and day of week as smooth circles (23:00 sits next to 00:00); known at every hour, no look-ahead"""
    h = (P.t.values // 3600) % 24; d = (P.t.values // 86400 + 3) % 7          # 1970-01-01 was a Thursday -> Monday = 0
    for k, v in (("tod_sin", np.sin(2 * np.pi * h / 24)), ("tod_cos", np.cos(2 * np.pi * h / 24)), ("dow_sin", np.sin(2 * np.pi * d / 7)), ("dow_cos", np.cos(2 * np.pi * d / 7))):
        P[k] = v.astype(np.float32)
    return list(TIMING)
MIN_D, D_POOL, D_CAP, V_CAP, X_CAP = 20000, 200000, 80000, 50000, 40000
CS = (0.003, 0.01, 0.03, 0.1, 0.5)            # combiner strengths tried (small = strong shrinkage)
MERGE_CORR = 0.85; LEAK_CORR = 0.25
LIVE_GRADE_AT_MEASURED_COST = False           # True: the contestant's live grade uses the measured cost too (stricter than the champion's bar; off = fair race on the same bar, cost shown in the exam)
WHAT = ("Full-data Arbiter (owner, Dec 8): the same question as the Arbiter, but every collected data source gets a seat: the 9 evidence groups plus "
        "order book, liquidations, CVD, cross-exchange leverage, whales, on-chain, macro, sectors, mood, flows, shocks, recorder, news, evolved voters and every auto-discovered table. "
        "Each source's rise / fall is learned against price as a lean (for, against, neutral); weak or noisy sources shrink toward zero, correlated ones share one vote; graded at the measured trading cost")

def _lg(p): p = np.clip(np.asarray(p, float), 1e-3, 1 - 1e-3); return np.log(p / (1 - p))
def _ll(y, p): p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def fee_of(R):
    """measured round-trip cost (R['costs']['default']); 0.35% when nothing valid is recorded"""
    try:
        f = float(((R or {}).get("costs") or {}).get("default"))
        if 0 < f < 0.02: return f
    except Exception: pass
    return 0.0035

def breakeven(stop, fee): return (np.asarray(stop, float) + fee) / (0.02 + np.asarray(stop, float))

def ret_at(ret, fee):
    """the referee's returns carry config.FEE once per round trip; restate them at the measured cost"""
    return np.asarray(ret, float) + C.FEE - fee

# ── time-aligned lookups (no peeking) ──────────────────────────────────────────────────────────────────────────────────────
def _keys(J):
    k = getattr(J, "_fd_keys", None)
    if k is None:
        codes = pd.factorize(np.asarray(J.coin))[0].astype(np.int64); key = codes * (1 << 32) + np.asarray(J.t, np.int64)
        o = np.argsort(key, kind="stable"); k = (codes, key[o], o)
        try: J._fd_keys = k
        except Exception: pass
    return k

def lag_rows(J, rows, hours):
    """for each row, the row of the SAME coin `hours` earlier (-1 when it does not exist): a value known `hours` before it is used"""
    rows = np.asarray(rows)
    if hours <= 0: return rows.copy()
    codes, ks, o = _keys(J); q = codes[rows] * (1 << 32) + (np.asarray(J.t, np.int64)[rows] - hours * H)
    pos = np.clip(np.searchsorted(ks, q), 0, len(ks) - 1); hit = ks[pos] == q
    return np.where(hit, o[pos], -1)

def X_of(J, rows, cols, shift=0):
    idx = lag_rows(J, rows, shift); ok = idx >= 0; out = np.full((len(idx), len(cols)), np.nan, np.float32)
    for j, c in enumerate(cols): out[ok, j] = J.P[c].values[idx[ok]].astype(np.float32, copy=False)
    return out

# ── which groups exist ─────────────────────────────────────────────────────────────────────────────────────────────────────
def groups(P, B=None):
    """{group: {"cols", "shift"}} for every measurement family in the panel that the Arbiter does not already use"""
    from . import witnesses as W
    taken = {c for cols in ((B or {}).get("fams") or {}).values() for c in cols}; out = {}
    def add(n, cols):
        cols = [c for c in cols if c in P.columns and c not in taken and not c.startswith("p_u_")]
        if cols: out[n] = {"cols": cols, "shift": SHIFT.get(n, 0)}; taken.update(cols)
    for n, w in W.WITNESSES.items(): add(n, w["cols"])
    for n, cols in SINGLE.items(): add(n, cols)
    add("timing", list(TIMING))
    add("events", [c for c in P.columns if c.startswith("ev_")])      # owner, Dec 9: scheduled market movers (Fed, CPI, jobs, big-tech earnings), see rm/events.py      # owner, Dec 9: the closed-trade lessons (London session best, Asia weakest) become a voice: hour of day and weekday
    add("shocks", [c for c in P.columns if c.startswith("sh_")])        # owner, Dec 9: the combined shock alarm's readings (rm/shocks.py; learning, shadow only)
    add("climate", [c for c in P.columns if c.startswith(("w_clim_", "w_climm_"))])     # owner, Dec 9: the market climate model's unseen-day forecasts (only when proven; rm/climate.inject)
    extra = {}
    for c in P.columns:                                      # no islands: any other w_* / e_* measurement joins a group by its prefix
        if (c.startswith("w_") or c.startswith("e_")) and c not in taken:
            extra.setdefault("evolved" if c.startswith("e_") else "misc-" + "_".join(c.split("_")[:3]), []).append(c)
    for n, cols in extra.items(): add(n, cols)
    return out

def leak_scan(J, cols, shift, rows):
    """columns that track the same hour's move or the next 24h move are look-ahead by construction: returned so they can be dropped"""
    last = J.last[rows]; same = J.Cl[rows] / J.O[rows] - 1; fwd = J.Cl[np.minimum(rows + 24, last)] / J.O[rows] - 1
    X = X_of(J, rows, cols, shift); bad = []
    for j, c in enumerate(cols):
        x = X[:, j]; ok = np.isfinite(x) & np.isfinite(same) & np.isfinite(fwd)
        if ok.sum() < 500 or np.nanstd(x[ok]) == 0: continue
        rx = pd.Series(x[ok]).rank().values
        for tgt in (same, fwd):
            r = np.corrcoef(rx, pd.Series(tgt[ok]).rank().values)[0, 1]
            if np.isfinite(r) and abs(r) > LEAK_CORR: bad.append(c); break
    return bad

def _present(X, thr=0.5): return np.isfinite(X).mean(1) >= thr

def _hgb():
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB
    return HGB(max_iter=80, learning_rate=0.05, max_leaf_nodes=8, min_samples_leaf=400, l2_regularization=5.0, early_stopping=False, random_state=0)

def _opinion(J, g, model, rows):
    """lean of one group on these rows (0 where it has no evidence) and where it had evidence"""
    X = X_of(J, rows, g["cols"], g["shift"]); ok = _present(X); lean = np.zeros(len(rows))
    if ok.any(): lean[ok] = _lg(model.predict_proba(X[ok])[:, 1]) - g["lb"]
    return lean, ok

# ── training ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _split(J):
    """time-ordered windows with a purge of the label horizon between them (discovery | 48h | validation | 48h | exam | 48h)"""
    P_ = PURGE_H * H
    return {"D": (int(J.t.min()), int(J.val0)), "V": (int(J.val0) + P_, int(J.hold0)), "X": (int(J.hold0) + P_, int(J.t_end) - P_)}

def _cap(rows, n, seed):
    rows = np.asarray(rows)
    return rows if len(rows) <= n else np.sort(np.random.default_rng(seed).choice(rows, n, replace=False))

def _pick_margin(J, rows, prob, ret, stp, be, unf):
    from . import referee as RF
    best_m, best_g = 0.1, -1e9
    for mg in (0.02, 0.04, 0.06, 0.08, 0.10, 0.12, 0.15):
        pick = (prob >= be + mg) & ~unf
        if pick.sum() >= 30:
            g = RF._policy(J, rows[pick], ret[pick], prob[pick], stp[pick])["monthly"]
            if g is not None and g > best_g: best_g, best_m = g, mg
    return best_m, (best_g if best_g > -1e9 else None)

def _exam(J, rows, prob, ret, stp, be, unf, margin, y):
    from . import referee as RF
    pick = (prob >= be + margin) & ~unf
    e = RF._policy(J, rows[pick], ret[pick], prob[pick], stp[pick]) if pick.any() else {"trades": 0, "win": None, "monthly": None}
    e.update(ll=round(_ll(y, prob), 4), n=int(len(rows)), aCalls=int(pick.sum()), margin=margin)
    return e

def _merge(Zm, ok, names):
    """voices that move together share one vote; returns {voice: [members]}"""
    voices = {}; rep = {}
    for j, n in enumerate(names):
        for v, mem in voices.items():
            k = rep[v]; both = ok[:, j] & ok[:, k]
            if both.sum() > 500 and abs(np.corrcoef(Zm[both, j], Zm[both, k])[0, 1]) > MERGE_CORR: mem.append(n); break
        else: voices[n] = [n]; rep[n] = j
    return voices

def _voice_feats(model_side, leans, oks):
    """members' leans -> one standardised vote per voice (0 = neutral where no member has evidence)"""
    cols = []
    for v, mem in model_side["voices"].items():
        z = np.zeros(len(next(iter(leans.values())))); k = np.zeros_like(z)
        for m in mem:
            if m in leans: o = oks[m]; z[o] += leans[m][o] / model_side["msd"][m]; k[o] += 1
        cols.append(np.where(k > 0, z / np.maximum(k, 1), 0.0) / model_side["vsd"][v])
    return np.column_stack(cols) if cols else np.empty((len(next(iter(leans.values()))), 0))

def fit(J, B, R, log=print, time_left=1e9):
    """train the full-data model for the current brain B. Heavy: runs on the weekly retrain only."""
    from sklearn.linear_model import LogisticRegression
    from . import referee as RF
    t0 = time.time(); P = J.P; fee = fee_of(R); sp = _split(J); grp = groups(P, B)
    pool = _cap(RF._rows(J, sp["D"][0], sp["D"][1], every=3), D_POOL, 1)
    Vr = _cap(RF._rows(J, *sp["V"], every=6), V_CAP, 2); Xr = _cap(RF._rows(J, *sp["X"], every=3), X_CAP, 3)
    if len(pool) < 5000 or len(Vr) < 2000 or len(Xr) < 500: return {"bundle": B["trainedAt"], "failed": True, "why": f"too little data ({len(pool)}/{len(Vr)}/{len(Xr)} rows)", "fitAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    leaks = {}; srows = pool[:: max(1, len(pool) // 30000)]
    for n in list(grp):                                       # look-ahead guard before anything is learned
        bad = leak_scan(J, grp[n]["cols"], grp[n]["shift"], srows)
        if bad: leaks[n] = bad; grp[n]["cols"] = [c for c in grp[n]["cols"] if c not in bad]
        if not grp[n]["cols"]: grp.pop(n)
    info = {}; SV, SX = RF.score(J, B, Vr), RF.score(J, B, Xr)
    model = {"bundle": B["trainedAt"], "fitAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "fee": fee, "split": {k: [int(a), int(b)] for k, (a, b) in sp.items()}, "groups": {}, "sides": {}, "leaks": leaks}
    hist = {}
    for n, g in grp.items():                                  # which groups have enough discovery history for their own model
        X = X_of(J, pool, g["cols"], g["shift"]); ok = _present(X)
        if ok.sum() >= MIN_D:
            fin = np.isfinite(X[ok]).mean(0); cols = [c for c, f in zip(g["cols"], fin) if f >= 0.05]
            if cols: hist[n] = {"cols": cols, "shift": g["shift"], "rows": _cap(pool[ok], D_CAP, 4)}; info[n] = "history"; continue
        info[n] = "short" if any(np.isfinite(P[c].values).any() for c in g["cols"]) else "no data"      # too little history for its own model: learns from the live ledger
    model["groups"] = {n: {"cols": g["cols"], "shift": g["shift"], "state": info.get(n, "?")} for n, g in grp.items()}
    for name_s, sd in B["sides"].items():
        side = 1 if name_s == "long" else -1; lb = float(_lg([sd["base"]])[0]); s_ = {"models": {}, "lb": lb}
        yV, rV = RF.barrier(J, Vr, side, RF.TARGET, RF.stop_pct(J.dvol[Vr]), RF.HORIZON); rV = ret_at(rV, fee)
        yX, rX = RF.barrier(J, Xr, side, RF.TARGET, RF.stop_pct(J.dvol[Xr]), RF.HORIZON); rX = ret_at(rX, fee)
        leansV = {f: _lg(SV[name_s]["fams"][f]) - lb for f in sd["order"]}; oksV = {f: np.ones(len(Vr), bool) for f in sd["order"]}
        leansX = {f: _lg(SX[name_s]["fams"][f]) - lb for f in sd["order"]}; oksX = {f: np.ones(len(Xr), bool) for f in sd["order"]}
        for n, h in hist.items():
            if time.time() - t0 > max(60.0, time_left - 90): s_.setdefault("skipped", []).append(n); continue     # out of time: neutral
            y, _ = RF.barrier(J, h["rows"], side, RF.TARGET, RF.stop_pct(J.dvol[h["rows"]]), RF.HORIZON)
            g = {"cols": h["cols"], "shift": h["shift"], "lb": float(_lg([y.mean()])[0])}
            s_["models"][n] = {"m": _hgb().fit(X_of(J, h["rows"], g["cols"], g["shift"]), y), "g": g}
            leansV[n], oksV[n] = _opinion(J, g, s_["models"][n]["m"], Vr); leansX[n], oksX[n] = _opinion(J, g, s_["models"][n]["m"], Xr)
        names = list(leansV)
        s_["msd"] = {m: float(np.std(leansV[m][oksV[m]]) + 1e-6) if oksV[m].sum() > 50 else 1.0 for m in names}
        Zm = np.column_stack([leansV[m] / s_["msd"][m] for m in names]); okm = np.column_stack([oksV[m] for m in names])
        s_["voices"] = _merge(Zm, okm, names)
        vf = {}
        for v, mem in s_["voices"].items():
            z = np.zeros(len(Vr)); k = np.zeros(len(Vr))
            for m in mem: z[oksV[m]] += leansV[m][oksV[m]] / s_["msd"][m]; k[oksV[m]] += 1
            vf[v] = np.where(k > 0, z / np.maximum(k, 1), 0.0)
        s_["vsd"] = {v: float(np.std(x[x != 0]) + 1e-6) if (x != 0).sum() > 50 else 1.0 for v, x in vf.items()}
        ZV = _voice_feats(s_, leansV, oksV); ZX = _voice_feats(s_, leansX, oksX)
        order = np.argsort(J.t[Vr]); tV = J.t[Vr][order]; edges = np.quantile(tV, [0.25, 0.5, 0.75]); sc = {}
        for c in CS:                                          # walk-forward: train on the past, test the next block, 48h purge
            ll = []
            for k in range(3):
                te = (J.t[Vr] >= edges[k]) & (J.t[Vr] < (edges[k + 1] if k < 2 else tV.max() + 1)); tr = J.t[Vr] < edges[k] - PURGE_H * H
                if tr.sum() < 500 or te.sum() < 200: continue
                ll.append(_ll(yV[te], LogisticRegression(C=c, max_iter=300).fit(ZV[tr], yV[tr]).predict_proba(ZV[te])[:, 1]))
            if ll: sc[c] = float(np.mean(ll))
        cbest = min(sc, key=sc.get) if sc else CS[1]
        comb = LogisticRegression(C=cbest, max_iter=500).fit(ZV, yV)
        s_.update(comb=comb, C=cbest, walkForwardLL={str(k): round(v, 4) for k, v in sc.items()}, base=sd["base"], order=list(s_["voices"]))
        s_["weights"] = {v: round(float(w), 4) for v, w in zip(s_["voices"], comb.coef_[0])}
        pV = comb.predict_proba(ZV)[:, 1]; pX = comb.predict_proba(ZX)[:, 1]; aV, aX = np.asarray(SV[name_s]["prob"]), np.asarray(SX[name_s]["prob"])
        stV, stX = RF.stop_pct(J.dvol[Vr]), RF.stop_pct(J.dvol[Xr]); beV, beX = breakeven(stV, fee), breakeven(stX, fee)
        uV, uX = np.zeros(len(Vr), bool), np.asarray(SX[name_s]["unfamiliar"])
        mF, gF = _pick_margin(J, Vr, pV, rV, stV, beV, uV); mA, gA = _pick_margin(J, Vr, aV, rV, stV, beV, uV)
        exF = _exam(J, Xr, pX, rX, stX, beX, uX, mF, yX); exA = _exam(J, Xr, aX, rX, stX, beX, uX, mA, yX)
        s_["exam"] = {"fullData": exF, "arbiter": exA, "valMonthlyFull": None if gF is None else round(gF, 2), "valMonthlyArbiter": None if gA is None else round(gA, 2),
                      "valLLFull": round(_ll(yV, pV), 4), "valLLArbiter": round(_ll(yV, aV), 4), "base": round(float(yX.mean()), 3)}
        s_["models"] = {n: m for n, m in s_["models"].items()}
        model["sides"][name_s] = s_
        log(f"   full-data {name_s}: {len(s_['voices'])} voices from {len(names)} groups, C={cbest}, exam LL {exF['ll']} vs Arbiter {exA['ll']}, "
            f"monthly {exF['monthly']} vs {exA['monthly']} at {fee*100:.2f}% cost, weights {s_['weights']}")
    model["secs"] = round(time.time() - t0); model["recentAt"] = 0
    return model

# ── live odds ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _feats(model, side, J, rows, fams, B):
    s_ = model["sides"][side]; lb = s_["lb"]; sd = B["sides"][side]; n = len(rows)
    leans = {f: (_lg(np.asarray(fams[f])) - lb if f in fams else np.zeros(n)) for f in sd["order"]}; oks = {f: np.ones(n, bool) for f in sd["order"]}
    for g_, m in s_["models"].items():
        try: leans[g_], oks[g_] = _opinion(J, m["g"], m["m"], rows)
        except Exception: leans[g_], oks[g_] = np.zeros(n), np.zeros(n, bool)           # a source that fails right now is neutral
    return _voice_feats(s_, {k: v for k, v in leans.items() if k in s_["msd"]}, oks), leans, oks

def prob_rows(side, J, rows, fams, B, base=None):
    """the full-data odds for candidate rows (None = no usable model: the caller keeps the Arbiter's odds)"""
    model = cached(); rows = np.asarray(rows)
    if not model or model.get("failed") or B is None or model.get("bundle") != B["trainedAt"] or side not in model.get("sides", {}): return None
    Z, _, _ = _feats(model, side, J, rows, fams, B); p = model["sides"][side]["comb"].predict_proba(Z)[:, 1]
    r = (model.get("recent") or {}).get(side)
    if r and r.get("use"): p = _recent_prob(r, J, rows, p, model["groups"])
    return p

# ── short-history groups: learn from the Arbiter's live scored candidates (time-ordered, 2-day gap) ──────────────────────
MIN_RECENT = 400
def _recent_cols(model):
    return {n: g for n, g in model["groups"].items() if g["state"] != "history"}

def _recent_X(r, J, rows):
    cols = r["cols"]; X = np.column_stack([X_of(J, rows, [c], r["shift"][c]) for c in cols]) if cols else np.empty((len(rows), 0))
    return np.clip(np.nan_to_num((X - np.array(r["mu"])) / np.array(r["sd"])), -4, 4)

def _recent_prob(r, J, rows, p1, groups_):
    return r["comb"].predict_proba(np.column_stack([_lg(p1), _recent_X(r, J, rows)]))[:, 1]

def fit_recent(J, B, model, R, log=print):
    """the groups with too little history for their own model get a seat from the live ledger: L2 correction on the full-data odds"""
    from sklearn.linear_model import LogisticRegression
    from . import archive, referee as RF
    sh = _recent_cols(model); model["recent"] = {}; model["recentAt"] = time.time()
    cols = [c for g in sh.values() for c in g["cols"]]; shift = {c: g["shift"] for g in sh.values() for c in g["cols"]}; owner = {c: n for n, g in sh.items() for c in g["cols"]}
    if not cols: return model
    L = [x for x in archive.read("ledger") + (R.get("ledger") or []) if x.get("y") is not None]
    idx = pd.MultiIndex.from_arrays([J.coin, J.t])
    for side in model["sides"]:
        d = sorted([x for x in L if x["side"] == side], key=lambda x: x["t"])
        if len(d) < MIN_RECENT: model["recent"][side] = {"use": False, "why": f"{len(d)} scored candidates (needs {MIN_RECENT})"}; continue
        r_ = idx.get_indexer(pd.MultiIndex.from_arrays([[x["coin"] for x in d], [x["t"] for x in d]])); ok = r_ >= 0; d = [x for x, o in zip(d, ok) if o]; r_ = r_[ok]
        if len(d) < MIN_RECENT: model["recent"][side] = {"use": False, "why": "candidates not in the panel"}; continue
        S = RF.score(J, B, r_); fams = {f: np.asarray(v) for f, v in S[side]["fams"].items()}
        p1 = prob_from_fams(model, side, J, r_, fams, B)
        y = np.array([x["y"] for x in d], float); t = np.array([x["t"] for x in d])
        X = np.column_stack([X_of(J, r_, [c], shift[c]) for c in cols])
        have = np.isfinite(X).mean(0) >= 0.2; use = [c for c, h in zip(cols, have) if h]
        if len(use) < 1: model["recent"][side] = {"use": False, "why": "no short-history measurement has data yet"}; continue
        rr = {"cols": use, "shift": {c: shift[c] for c in use}}; Xs = np.column_stack([X_of(J, r_, [c], shift[c]) for c in use])
        mu, sdv = np.nanmean(Xs, 0), np.nanstd(Xs, 0) + 1e-9; rr["mu"], rr["sd"] = mu.tolist(), sdv.tolist()
        Z = np.column_stack([_lg(p1), np.clip(np.nan_to_num((Xs - mu) / sdv), -4, 4)])
        cut = t[int(len(t) * 0.7)]; tr = t < cut - 2 * DAY; te = t >= cut
        if tr.sum() < 200 or te.sum() < 80: model["recent"][side] = {"use": False, "why": f"not enough for an honest exam ({int(tr.sum())}/{int(te.sum())})"}; continue
        m = LogisticRegression(C=0.05, max_iter=500).fit(Z[tr], y[tr]); new, old = _ll(y[te], m.predict_proba(Z[te])[:, 1]), _ll(y[te], p1[te])
        w = {}
        for c, cf in zip(use, m.coef_[0][1:]): w[owner[c]] = max(w.get(owner[c], 0.0), abs(float(cf)))
        rr.update(use=bool(new <= old), comb=LogisticRegression(C=0.05, max_iter=500).fit(Z, y) if new <= old else None, n=len(d), ll=round(new, 4), llBefore=round(old, 4),
                  weights={k: round(v, 4) for k, v in w.items()}, why="" if new <= old else f"worse on the later 30% ({new:.4f} vs {old:.4f}): its votes stay neutral")
        model["recent"][side] = rr
        log(f"   full-data recent {side}: {len(d)} candidates, {'used' if rr['use'] else 'not used'} (LL {old:.4f} -> {new:.4f})")
    return model

def prob_from_fams(model, side, J, rows, fams, B):
    Z, _, _ = _feats(model, side, J, rows, fams, B); return model["sides"][side]["comb"].predict_proba(Z)[:, 1]

# ── storage, cadence, dashboard export ────────────────────────────────────────────────────────────────────────────────────
_MC = {}
def cached():
    p = PATH(); mt = os.path.getmtime(p) if os.path.exists(p) else None
    if _MC.get("mt") != mt or _MC.get("p") != p:
        import joblib
        try: _MC.update(mt=mt, p=p, m=joblib.load(p) if mt else None)
        except Exception: _MC.update(mt=mt, p=p, m=None)
    return _MC.get("m")

def _save(m):
    import joblib
    os.makedirs(os.path.dirname(PATH()), exist_ok=True); joblib.dump(m, PATH() + ".tmp", compress=3); os.replace(PATH() + ".tmp", PATH()); _MC.clear()

def ready(B):
    m = cached(); return bool(m and not m.get("failed") and B is not None and m.get("bundle") == B["trainedAt"] and m.get("sides"))

def maybe_fit(J, mem, log=print, time_left=1e9):
    """weekly with the Arbiter's retrain (or within 2 days when a new source appears); the live-ledger part refits daily; the hourly lean is cheap"""
    from . import referee as RF
    R = mem.setdefault("referee", {}); B = RF.load()
    if B is None: return False
    m = cached(); now = time.time(); age = None
    try: age = (now - time.mktime(time.strptime(m["fitAt"], "%Y-%m-%d %H:%M"))) / DAY if m else None
    except Exception: age = 99
    new_src = bool(m and not m.get("failed") and set(groups(J.P, B)) - set(m.get("groups", {})) - set(m.get("leaks", {})))
    due = m is None or m.get("bundle") != B["trainedAt"] or age >= 7 or (new_src and age >= 2)
    if m and m.get("failed") and m.get("bundle") == B["trainedAt"] and age < 1: due = False         # a failed fit retries daily, not hourly
    if due:
        if time_left < 8 * 60: log("full-data: postponed (not enough time this run)"); return False
        try: m = fit(J, B, R, log, time_left)
        except Exception as e:
            import traceback; log(traceback.format_exc()[-500:]); m = {"bundle": B["trainedAt"], "failed": True, "why": f"{type(e).__name__}: {str(e)[:120]}", "fitAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
        if not m.get("failed"):
            try: fit_recent(J, B, m, R, log)
            except Exception as e: log(f"   full-data recent skipped: {e}")
        _save(m)
    elif m and not m.get("failed") and m.get("bundle") == B["trainedAt"] and now - m.get("recentAt", 0) > 20 * 3600 and time_left > 4 * 60:
        try: fit_recent(J, B, m, R, log); _save(m)
        except Exception as e: log(f"   full-data recent refit skipped: {e}")
    publish(J, B, R, log)
    return due

def publish(J, B, R, log=print):
    """R['fullData']: per-factor learned weights, the exam next to the Arbiter's, and the current lean (for the dashboard)"""
    m = cached()
    if not m: return
    if m.get("failed"): R["fullData"] = {"trainedAt": m.get("fitAt"), "failed": True, "why": m.get("why")}; return
    out = {"trainedAt": m["fitAt"], "bundle": m["bundle"], "fee": m["fee"], "weights": {}, "bySide": {}, "voices": {}, "exam": {}, "vsArbiter": {}, "lean": {}, "groups": m["groups"], "leaksDropped": m.get("leaks", {}), "seconds": m.get("secs")}
    for s, s_ in m["sides"].items():
        out["bySide"][s] = s_["weights"]; out["voices"][s] = s_["voices"]; out["exam"][s] = s_["exam"]["fullData"]
        fe, ar = s_["exam"]["fullData"], s_["exam"]["arbiter"]
        out["vsArbiter"][s] = {"llGain": round(ar["ll"] - fe["ll"], 4), "monthlyFull": fe.get("monthly"), "monthlyArbiter": ar.get("monthly"), "tradesFull": fe.get("trades"), "tradesArbiter": ar.get("trades"),
                               "costUsed": m["fee"], "better": bool(fe["ll"] < ar["ll"] and (fe.get("monthly") or -1e9) >= (ar.get("monthly") or -1e9)), "walkForwardC": s_["C"]}
        for v, mem in s_["voices"].items():
            for f in mem: out["weights"].setdefault(f, {})[s] = s_["weights"][v]
    out["weights"] = {f: {"strength": round(float(np.mean([abs(x) for x in d.values()])), 4), **d} for f, d in out["weights"].items()}
    for s, r in (m.get("recent") or {}).items():
        out.setdefault("recent", {})[s] = {k: r.get(k) for k in ("use", "why", "n", "ll", "llBefore", "weights")}
        for g_, w in (r.get("weights") or {}).items(): out["weights"].setdefault(g_, {})["strength"] = w; out["weights"][g_][s] = w
    try:                                                      # current lean: newest hour, every coin, signed vote in logit units
        newest = int(J.t.max()); rows = np.flatnonzero(J.t == newest)
        if len(rows) and ready(B):
            from . import referee as RF
            S = RF.score(J, B, rows)
            for s, s_ in m["sides"].items():
                fams = {f: np.asarray(v) for f, v in S[s]["fams"].items()}; Z, _, _ = _feats(m, s, J, rows, fams, B)
                contrib = Z * s_["comb"].coef_[0]
                for v, j in zip(s_["voices"], range(Z.shape[1])):
                    for f in s_["voices"][v]: out["lean"].setdefault(f, {})[s] = round(float(contrib[:, j].mean()), 4)
            out["leanAt"] = newest
    except Exception as e: out["leanError"] = str(e)[:120]
    R["fullData"] = out
