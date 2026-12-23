"""THE MARKET CLIMATE MODEL (owner, Dec 8-9): "we need a strong predictive model of the market climate, trend micro and macro".

Question it answers, every day, for the next 1, 3 and 7 days:
  direction   up / sideways / down   (a move only counts as up or down when it is bigger than the normal noise for that horizon
                                      AND bigger than two round trips of trading costs; otherwise it is sideways)
  weather     calm / wild            (will the coming days move more than the last 30 days normally did?)
market-wide (the equal-weight basket of every coin in the panel) and per coin.

Inputs (only what was known at the time): macro (stocks, dollar, yields, VIX, gold, oil, stablecoin supply, fear & greed, options
fear gauge, on-chain; every w_* column of the regime catalog, taken ONE DAY LATE because those sources publish after their date)
and micro (trend, momentum, volatility, open interest, funding / basis, crowd and top-trader positioning, taker flow, breadth = how many
coins are rising, dispersion), all from the hourly panel, whose features already see only completed earlier hours.

How it is proven (the owner's rules: no look-ahead, realistic costs, unseen data only):
  - one sample per day (00:00 UTC), so overlapping outcomes cannot fake a big sample; the effective sample is the number of days
  - walk-forward: the model is refit every 30 days on everything before, and only ever predicts the NEXT 30 days it has not seen;
    the last outcome it trains on ended at least 2 days before the first day it predicts (purge gap = horizon + 2 days)
  - the sideways band is set from the training days only
  - it must beat three baselines on those unseen days: climatology (how often up / sideways / down happened in training),
    the 7-day trend (up if the basket rose over 7 days) and BTC above its 50-day average - each baseline gets its own honest
    probabilities from the same training days
  - verdict 'proven' for a horizon only if it beats climatology AND the best baseline on log loss, wins in at least 3 of 4 time
    slices, and a simple trading test (long the basket when 'up' is most likely, short when 'down' is, held for the horizon,
    config.FEE per round trip) is positive after costs
No islands: when a horizon is proven its unseen-day forecasts become a 'climate' voice in the full-data Arbiter (fulldata.groups), and
'climate-side' (approved Dec 20) lets the 3-day forecast BLOCK a side of the Arbiter's own paper record once it is proven; it can never open one (Dec 23). Blitz and the real copy do not read it.
Nothing reaches the champion except through the owner's Approve button."""
import os, time, numpy as np, pandas as pd
from . import config as C

H = 3600; DAY = 86400
HZ = {"1d": 1, "3d": 3, "7d": 7}
FWD_COL = {1: "r24", 3: "r72", 7: "r168"}
STEP_DAYS = 30; PURGE_DAYS = 2; MIN_TRAIN_DAYS = 365; MIN_TEST_DAYS = 120
COIN_CAP = 15000; COIN_STEP_DAYS = 90         # Dec 9: the first real fit took 578 s (5 years x 73 coins); per-coin models refit every 90 days                                   # per-coin training rows (time-ordered sample), keeps each fit around a second
CL = ("down", "side", "up")
SIDE_MARGIN = 0.05                                 # climate-side: P(up 3d) must beat P(down 3d) by 5 points for longs (and vice versa)
PATH = lambda: f"{C.DATA_DIR}/models/climate.joblib"
OWN = ["r24", "r72", "r168", "tr50", "vol24", "volr", "oi24", "oiz", "glob", "glob24", "topPos", "timb24", "basis", "sshare", "hlfund24", "emat", "don20", "adx14", "rsi14"]
XR = ["x_r24", "x_r168", "x_oi24", "x_vol24"]
LATE = ["fg", "fg7", "cbp24", "dvol", "dvol24", "stab7", "stab30", "p_mtrend"]   # p_mtrend = the old Compass trend reader, now one input of the climate (owner, Dec 9: one market climate)     # daily outside sources: one day late, like the macro columns

def _macro_cols(P):
    try:
        from .regime_vote import FACTOR_CATALOG
        cat = [c for c, *_ in FACTOR_CATALOG]
    except Exception: cat = []
    return [c for c in cat + LATE if c in P.columns]

def _ll(y, p):
    p = np.clip(np.asarray(p, float), 1e-4, 1); p = p / p.sum(1, keepdims=True)
    return float(-np.mean(np.log(p[np.arange(len(y)), y])))

def _ll2(y, p): p = np.clip(np.asarray(p, float), 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

# ── the daily table: features known at 00:00 UTC of each day, and what happened next ────────────────────────────────────────
def frame(P, times=None):
    """per-coin rows at the given hours (default: every 00:00 UTC) with own features, one-day-late macro, and forward outcomes.
    Forward outcomes come from rows h days LATER (r24/r72/r168 at t+h days = the move from t to t+h days); they are NaN when the
    future is not known yet. Features never use rows after t."""
    own = [c for c in OWN + XR if c in P.columns]; mac = _macro_cols(P)
    if times is None: times = np.unique(P.t.values[P.t.values % DAY == 0])
    times = np.asarray(times, np.int64)
    evc = [c for c in P.columns if c.startswith("ev_")]                 # scheduled events: known in advance from their calendar, so no extra delay
    base = P.loc[P.t.isin(times), ["coin", "t"] + own + evc].copy()
    if mac:                                                      # macro / outside daily data: the value known one day earlier
        lag = P.loc[P.t.isin(times - DAY), ["coin", "t"] + mac].copy(); lag["t"] = lag.t + DAY
        base = base.merge(lag, on=["coin", "t"], how="left")
    for h, col in FWD_COL.items():
        if col not in P.columns: continue
        f = P.loc[P.t.isin(times + h * DAY), ["coin", "t", col]].rename(columns={col: f"fwd{h}"}); f["t"] = f.t - h * DAY
        base = base.merge(f, on=["coin", "t"], how="left")
    if "vol24" in P.columns:                                     # realised volatility over the coming days (mean of the daily readings)
        need = sorted({k for h in HZ.values() for k in range(1, h + 1)})
        vv = P.loc[P.t.isin(np.unique(np.concatenate([times + k * DAY for k in need]))), ["coin", "t", "vol24"]]
        vv = vv.set_index(["coin", "t"])["vol24"]
        for h in HZ.values():
            acc = np.zeros(len(base)); cnt = np.zeros(len(base))
            for k in range(1, h + 1):
                x = vv.reindex(pd.MultiIndex.from_arrays([base.coin.values, base.t.values + k * DAY])).values.astype(float)
                ok = np.isfinite(x); acc[ok] += x[ok]; cnt[ok] += 1
            base[f"fvol{h}"] = np.where(cnt == h, acc / np.maximum(cnt, 1), np.nan)
    return base.sort_values(["t", "coin"]).reset_index(drop=True)

def market(F):
    """one row per day: the equal-weight basket. Cross-coin averages, breadth (share of coins rising), dispersion, BTC's own trend."""
    own = [c for c in OWN + XR if c in F.columns and not c.startswith("x_")]; mac = [c for c in F.columns if c.startswith(("w_", "ev_")) or c in LATE]
    g = F.groupby("t")
    M = g[own].mean().add_prefix("m_")
    for c in ("r24", "r168", "tr50"):
        if c in F.columns: M[f"b_{c}"] = g[c].apply(lambda s: float((s > 0).mean()) if s.notna().any() else np.nan)
    if "r24" in F.columns: M["disp24"] = g["r24"].std()
    if mac: M = M.join(g[mac].median())
    btc = F[F.coin == "BTC"].set_index("t")
    for c in ("r24", "r168", "tr50", "vol24", "emat"):
        if c in btc.columns: M[f"btc_{c}"] = btc[c].reindex(M.index)
    for h in HZ.values():
        if f"fwd{h}" in F.columns: M[f"fwd{h}"] = g[f"fwd{h}"].mean().where(g[f"fwd{h}"].count() >= 0.5 * g["coin"].count())
        if f"fvol{h}" in F.columns: M[f"fvol{h}"] = g[f"fvol{h}"].mean()
    M = M.sort_index()
    if "m_r24" in M:                                             # the basket's normal daily move: std of its daily returns over the last 30 days (known at t)
        M["dvolM"] = M["m_r24"].rolling(30, min_periods=15).std()
    if "m_vol24" in M: M["volRef"] = M["m_vol24"].rolling(30, min_periods=15).median()
    return M.reset_index()

def coin_extra(F, M):
    """per-coin rows get the market's state too, plus their own normal daily move and volatility reference (known at t)"""
    keep = [c for c in M.columns if c.startswith(("m_", "b_", "btc_")) or c == "disp24"]
    X = F.merge(M[["t"] + keep], on="t", how="left").sort_values(["coin", "t"])
    if "vol24" in X: X["dvolC"] = X["vol24"] * np.sqrt(24); X["volRefC"] = X.groupby("coin")["vol24"].transform(lambda s: s.rolling(30, min_periods=15).median())
    return X.sort_values(["t", "coin"]).reset_index(drop=True)

# ── labels and model pieces ───────────────────────────────────────────────────────────────────────────────────────────────
def band_k(fwd, scale, h):
    """the sideways band from TRAINING rows only: k so that about a third of the training moves are sideways"""
    z = np.abs(fwd) / (scale * np.sqrt(h)); z = z[np.isfinite(z)]
    return float(np.quantile(z, 1 / 3)) if len(z) >= 30 else 0.5

def labels(fwd, scale, h, k):
    scale = np.where(np.asarray(scale, float) > 0, scale, np.nan)       # a coin with zero recent movement (stale / delisted) gets no label
    thr = np.maximum(2 * C.FEE, k * scale * np.sqrt(h))
    y = np.where(fwd > thr, 2, np.where(fwd < -thr, 0, 1)); ok = np.isfinite(fwd) & np.isfinite(thr)
    return y, ok

class Scaler:
    def __init__(self, X, min_present=0.5):
        pres = np.isfinite(X).mean(0); self.use = pres >= min_present
        Xu = X[:, self.use]; self.mu = np.nanmean(Xu, 0); sd = np.nanstd(Xu, 0); self.sd = np.where(np.isfinite(sd) & (sd > 1e-9), sd, np.inf)
        self.mu = np.nan_to_num(self.mu)
    def __call__(self, X): return np.clip(np.nan_to_num((X[:, self.use] - self.mu) / self.sd), -4, 4)

def _lr(C_=0.05, multi=True):
    from sklearn.linear_model import LogisticRegression
    return LogisticRegression(C=C_, max_iter=200)

CS = (0.0003, 0.002, 0.01, 0.05)
def pick_C(t, Z, y, h, ncls):
    """Dec 9: how strongly to hold the model back is chosen INSIDE each training window: train on its older 75%, score on its newest 25%
    (after a purge gap), keep the best. The tiniest setting is almost 'just the base rates', so with no real signal the model falls back
    to climatology instead of overfitting (the first real fit, with a fixed setting, was worse than climatology)."""
    if len(t) > 10000: k = np.linspace(0, len(t) - 1, 10000).astype(int); t, Z, y = t[k], Z[k], y[k]      # spread evenly over time, keeps it quick
    cut = np.quantile(t, 0.75); a = t + (h + PURGE_DAYS) * DAY <= cut; b = t >= cut
    if a.sum() < 60 or b.sum() < 30 or len(np.unique(y[a])) < 2: return CS[0]
    best, bc = None, CS[0]
    for c in CS:
        m = _lr(c).fit(Z[a], y[a]); q = _full_proba(m, Z[b], ncls)
        l = _ll(y[b], q) if ncls == 3 else _ll2(y[b], q[:, 1])
        if best is None or l < best - 1e-4: best, bc = l, c
    return bc

def _full_proba(m, Z, ncls):
    """probabilities for every class, also when a training window did not contain one of them"""
    p = np.full((len(Z), ncls), 1e-4); p[:, m.classes_.astype(int)] = m.predict_proba(Z); return p / p.sum(1, keepdims=True)

def _cond_clim(y_tr, key_tr, key_te, ncls):
    """a baseline's honest probabilities: class frequencies in training, separately for each value of its signal"""
    out = np.zeros((len(key_te), ncls)); glob = (np.bincount(y_tr, minlength=ncls) + 1) / (len(y_tr) + ncls)
    for v in np.unique(key_te):
        m = key_tr == v; f = (np.bincount(y_tr[m], minlength=ncls) + 1) / (m.sum() + ncls) if m.sum() >= 20 else glob
        out[key_te == v] = f
    return out

# ── walk-forward ──────────────────────────────────────────────────────────────────────────────────────────────────────────
def refit_dates(days, step=None):
    days = np.sort(np.unique(days))
    if len(days) < MIN_TRAIN_DAYS + 30: return []
    start = days[0] + MIN_TRAIN_DAYS * DAY
    return list(np.arange(start, days[-1] + 1, (step or STEP_DAYS) * DAY))

def train_mask(t, h, T):
    """rows whose outcome (h days after t) was complete at least PURGE_DAYS before the refit date T"""
    return t + (h + PURGE_DAYS) * DAY <= T

def walk(t, X, fwd, scale, h, sig, fvol=None, vref=None, persist=None, cap=None, log=None, step=None):
    """the walk-forward record for one target. Returns OOS probabilities for every row from the first refit on (NaN before),
    the last fitted model, and per-row baseline probabilities. sig = {baseline name: signal value per row (known at t)}"""
    n = len(t); P3 = np.full((n, 3), np.nan); PW = np.full(n, np.nan); B = {k: np.full((n, 3), np.nan) for k in list(sig) + ["climatology"]}
    BW = {"climatology": np.full(n, np.nan), "persistence": np.full(n, np.nan)}
    Y = np.full(n, -1); YW = np.full(n, np.nan); last = None
    if persist is None and vref is not None: persist = vref
    dates = refit_dates(t, step)
    for j, T in enumerate(dates):
        te = (t >= T) & (t < (dates[j + 1] if j + 1 < len(dates) else t.max() + 1))
        if not te.any(): continue
        tr = train_mask(t, h, T) & np.isfinite(fwd) & np.isfinite(scale) & (scale > 0)
        if cap and tr.sum() > cap: idx = np.flatnonzero(tr); tr = np.zeros(n, bool); tr[idx[-cap:]] = True       # the most recent rows
        if tr.sum() < 100: continue
        k = band_k(fwd[tr], scale[tr], h)
        ytr, _ = labels(fwd[tr], scale[tr], h, k); yte, okte = labels(fwd[te], scale[te], h, k)
        Y[np.flatnonzero(te)[okte]] = yte[okte]
        sc = Scaler(X[tr]); Ztr = sc(X[tr]); m = _lr(pick_C(t[tr], Ztr, ytr, h, 3)).fit(Ztr, ytr)
        P3[te] = _full_proba(m, sc(X[te]), 3)
        B["climatology"][te] = _cond_clim(ytr, np.zeros(tr.sum()), np.zeros(te.sum()), 3)
        for name, s in sig.items(): B[name][te] = _cond_clim(ytr, np.nan_to_num(s[tr]), np.nan_to_num(s[te]), 3)
        mw = scw = None
        if fvol is not None and vref is not None:
            okw = tr & np.isfinite(fvol) & np.isfinite(vref)
            if okw.sum() >= 100:
                yw = (fvol[okw] > vref[okw]).astype(int)
                if 0 < yw.mean() < 1:
                    scw = Scaler(X[okw]); Zw = scw(X[okw]); mw = _lr(pick_C(t[okw], Zw, yw, h, 2)).fit(Zw, yw); PW[te] = mw.predict_proba(scw(X[te]))[:, 1]
                    BW["climatology"][te] = (yw.sum() + 1) / (len(yw) + 2)
                    pk_tr = persist[okw] > vref[okw]; pk_te = persist[te] > vref[te]
                    BW["persistence"][te] = np.where(pk_te, (yw[pk_tr].sum() + 1) / (pk_tr.sum() + 2), (yw[~pk_tr].sum() + 1) / ((~pk_tr).sum() + 2))
            okte_w = te & np.isfinite(fvol) & np.isfinite(vref); YW[okte_w] = (fvol[okte_w] > vref[okte_w]).astype(float)
        last = {"m": m, "sc": sc, "k": k, "mw": mw, "scw": scw, "at": int(T), "nTrain": int(tr.sum())}
    return {"P": P3, "PW": PW, "B": B, "BW": BW, "Y": Y, "YW": YW, "last": last, "dates": [int(d) for d in dates]}

def evaluate(t, fwd, W, h, days_of=None):
    """model vs baselines on the unseen days: log loss, Brier, hit rate, 4 time slices, trading test after costs, verdict"""
    ok = (W["Y"] >= 0) & np.isfinite(W["P"]).all(1)
    if days_of is None: days_of = t
    nd = len(np.unique(days_of[ok]))
    out = {"days": int(nd), "rows": int(ok.sum())}
    if nd < MIN_TEST_DAYS: out.update(verdict="not proven yet", why=f"only {nd} unseen days scored (needs {MIN_TEST_DAYS})"); return out
    y = W["Y"][ok]; p = W["P"][ok]; tt = t[ok]; f = fwd[ok]
    def br(q): oh = np.eye(3)[y]; return float(np.mean(((q - oh) ** 2).sum(1)))
    rows = {"model": p, **{k: v[ok] for k, v in W["B"].items()}}
    for k, q in rows.items(): out[k] = {"ll": round(_ll(y, q), 4), "brier": round(br(q), 4), "hit": round(float((q.argmax(1) == y).mean()), 3), "trade": trade_test(tt, f, q, h)}
    base_best = min((k for k in rows if k not in ("model", "climatology")), key=lambda k: out[k]["ll"], default="climatology")
    edges = np.quantile(tt, [0, .25, .5, .75, 1]); wins = 0
    for a, b in zip(edges[:-1], edges[1:]):
        s = (tt >= a) & (tt <= b)
        if s.sum() and _ll(y[s], p[s]) < min(_ll(y[s], rows["climatology"][s]), _ll(y[s], rows[base_best][s])): wins += 1
    out["slicesWon"] = wins; out["bestBaseline"] = base_best
    beats = out["model"]["ll"] < out["climatology"]["ll"] and out["model"]["ll"] < out[base_best]["ll"]
    ref = rows["climatology"] if out["climatology"]["ll"] < out[base_best]["ll"] else rows[base_best]
    out["llGainLow95"] = round(boot_gain(tt, y, p, ref), 4)        # day-block bootstrap: the improvement must survive resampling whole days
    sig = out["llGainLow95"] > 0
    al = trade_test(tt, f, np.tile([0, 0, 1.0], (len(f), 1)), h); out["alwaysLong"] = al
    mt = out["model"]["trade"].get("avgPct"); bt = [x.get("avgPct") for x in (out[base_best]["trade"], al) if x.get("avgPct") is not None]
    tr_ok = mt is not None and mt > 0 and all(mt > b for b in bt)
    out["verdict"] = "proven" if beats and sig and wins >= 3 and tr_ok else "not proven yet"
    why = []
    if not out["model"]["ll"] < out["climatology"]["ll"]: why.append("no better than simply knowing how often each outcome happens")
    if not out["model"]["ll"] < out[base_best]["ll"]: why.append(f"no better than the simple {base_best.replace('_', ' ')} rule")
    if beats and not sig: why.append("its lead could be luck (it does not survive resampling whole days)")
    if wins < 3: why.append(f"better in only {wins} of 4 time slices")
    if not tr_ok: why.append("its trading test does not make money after costs, or no more than always-long or the simple rule")
    out["why"] = "; ".join(why) or "beats every baseline on unseen days, in at least 3 of 4 slices, and trades profitably after costs"
    return out

def boot_gain(t, y, p, ref, n=300, seed=0):
    """5th percentile of the log-loss improvement (ref - model) when whole days are resampled (rows of one day stay together)"""
    d = t // DAY; ud, inv = np.unique(d, return_inverse=True)
    ip = np.clip(p, 1e-4, 1); ip = ip / ip.sum(1, keepdims=True); ir = np.clip(ref, 1e-4, 1); ir = ir / ir.sum(1, keepdims=True)
    g = np.log(ip[np.arange(len(y)), y]) - np.log(ir[np.arange(len(y)), y])
    s = np.bincount(inv, g, len(ud)); c = np.bincount(inv, None, len(ud)); rng = np.random.default_rng(seed); out = []
    for _ in range(n):
        k = rng.integers(0, len(ud), len(ud)); out.append(s[k].sum() / c[k].sum())
    return float(np.quantile(out, 0.05))

def trade_test(t, fwd, q, h):
    """long the basket when 'up' is most likely, short when 'down' is, hold h days, pay config.FEE per round trip.
    Non-overlapping: one decision every h days (so the trades are separate)."""
    d = (t // DAY); keep = (d - d.min()) % h == 0
    pos = np.where(q.argmax(1) == 2, 1.0, np.where(q.argmax(1) == 0, -1.0, 0.0))[keep]; r = (pos * (np.exp(fwd[keep]) - 1) - np.abs(pos) * C.FEE)[pos != 0]
    if len(r) < 10: return {"trades": int(len(r)), "avgPct": None}
    return {"trades": int(len(r)), "avgPct": round(100 * float(r.mean()), 3), "winPct": round(100 * float((r > 0).mean()), 1), "totalPct": round(100 * float(r.sum()), 1),
            "t": round(float(r.mean() / (r.std(ddof=1) / np.sqrt(len(r)))), 2) if r.std(ddof=1) > 0 else None}

def eval_wild(W, days_of):
    ok = np.isfinite(W["PW"]) & np.isfinite(W["YW"]) & np.isfinite(W["BW"]["climatology"])
    nd = len(np.unique(days_of[ok]))
    if nd < MIN_TEST_DAYS: return {"days": int(nd), "verdict": "not proven yet", "why": f"only {nd} unseen days scored (needs {MIN_TEST_DAYS})"}
    y = W["YW"][ok]; r = {"days": int(nd)}
    for k, q in (("model", W["PW"][ok]), ("climatology", W["BW"]["climatology"][ok]), ("persistence", W["BW"]["persistence"][ok])):
        r[k] = {"ll": round(_ll2(y, q), 4), "hit": round(float(((q > 0.5) == (y > 0.5)).mean()), 3)}
    tt = days_of[ok]; edges = np.quantile(tt, [0, .25, .5, .75, 1]); wins = 0
    for a, b in zip(edges[:-1], edges[1:]):
        s_ = (tt >= a) & (tt <= b)
        if s_.sum() and _ll2(y[s_], W["PW"][ok][s_]) < min(_ll2(y[s_], W["BW"]["climatology"][ok][s_]), _ll2(y[s_], W["BW"]["persistence"][ok][s_])): wins += 1
    r["slicesWon"] = wins
    ref = W["BW"]["climatology"][ok] if r["climatology"]["ll"] < r["persistence"]["ll"] else W["BW"]["persistence"][ok]
    two = lambda q: np.column_stack([1 - q, q]); yi = (y > 0.5).astype(int)
    r["llGainLow95"] = round(boot_gain(tt, yi, two(W["PW"][ok]), two(ref)), 4)     # Dec 9: the same luck test as the direction forecast
    good = r["model"]["ll"] < min(r["climatology"]["ll"], r["persistence"]["ll"]) and wins >= 3 and r["llGainLow95"] > 0
    r["verdict"] = "proven" if good else "not proven yet"
    r["why"] = ("better than both baselines on unseen days, in at least 3 of 4 slices, and not luck" if good else
                "not clearly better than the last 7 days' volatility or the plain frequency (or the lead could be luck)")
    return r

# ── the fit ───────────────────────────────────────────────────────────────────────────────────────────────────────────────
def _Xm(M, cols): return M[cols].to_numpy(float) if cols else np.zeros((len(M), 0))

def fit(J, log=print):
    t0 = time.time(); P = J.P
    F = frame(P); M = market(F); log(f"   climate: daily table built in {time.time() - t0:.0f} s ({len(F)} coin-days, {len(M)} days)")
    if len(M) < MIN_TRAIN_DAYS + MIN_TEST_DAYS: return {"failed": True, "why": f"only {len(M)} days of history (needs {MIN_TRAIN_DAYS + MIN_TEST_DAYS})", "fitAt": _now()}
    X = coin_extra(F, M)
    mcols = [c for c in M.columns if c.startswith(("m_", "b_", "btc_", "w_", "ev_")) or c in LATE or c == "disp24"]
    ccols = [c for c in X.columns if c in OWN or c in XR or c.startswith(("m_", "b_", "btc_")) or c == "disp24"]
    tm = M.t.to_numpy(np.int64); tc = X.t.to_numpy(np.int64)
    sigM = {"trend_7d": np.sign(M["m_r168"].to_numpy(float)) if "m_r168" in M else np.zeros(len(M)),
            "btc_50d": np.sign(M["btc_tr50"].to_numpy(float)) if "btc_tr50" in M else np.zeros(len(M))}
    sigC = {"trend_7d": np.sign(X["r168"].to_numpy(float)) if "r168" in X else np.zeros(len(X)),
            "btc_50d": np.sign(X["btc_tr50"].to_numpy(float)) if "btc_tr50" in X else np.zeros(len(X))}
    model = {"fitAt": _now(), "mcols": mcols, "ccols": ccols, "horizons": {}, "oos": None}
    oos = {"t": [], "coin": []}; oos_cols = {}
    XM, XC = _Xm(M, mcols), _Xm(X, ccols)
    persistM = M["m_vol24"].rolling(7, min_periods=4).mean().to_numpy(float) if "m_vol24" in M else None
    persistC = X.groupby("coin")["vol24"].transform(lambda s: s.rolling(7, min_periods=4).mean()).to_numpy(float) if "vol24" in X else None
    tabM = pd.DataFrame({"t": tm, "coin": "_MKT"}); tabC = pd.DataFrame({"t": tc, "coin": X.coin.values})
    for hn, h in HZ.items():
        if f"fwd{h}" not in M: continue
        WM = walk(tm, XM, M[f"fwd{h}"].to_numpy(float), M["dvolM"].to_numpy(float), h, sigM, M.get(f"fvol{h}", pd.Series(np.nan, index=M.index)).to_numpy(float),
                  M["volRef"].to_numpy(float) if "volRef" in M else None, persistM)
        WC = walk(tc, XC, X[f"fwd{h}"].to_numpy(float), X["dvolC"].to_numpy(float), h, sigC, X.get(f"fvol{h}", pd.Series(np.nan, index=X.index)).to_numpy(float),
                  X["volRefC"].to_numpy(float) if "volRefC" in X else None, persistC, cap=COIN_CAP, step=max(STEP_DAYS, COIN_STEP_DAYS))
        em, ec = evaluate(tm, M[f"fwd{h}"].to_numpy(float), WM, h), evaluate(tc, X[f"fwd{h}"].to_numpy(float), WC, h, days_of=tc)
        model["horizons"][hn] = {"market": em, "coin": ec, "marketWild": eval_wild(WM, tm), "coinWild": eval_wild(WC, tc), "refits": len(WM["dates"]),
                                 "lastM": WM["last"], "lastC": WC["last"], "oosFrom": int(WM["dates"][0]) if WM["dates"] else None}
        for tab, W in ((tabM, WM), (tabC, WC)):
            tab[f"dn{h}"] = W["P"][:, 0].astype(np.float32); tab[f"side{h}"] = W["P"][:, 1].astype(np.float32); tab[f"up{h}"] = W["P"][:, 2].astype(np.float32); tab[f"wild{h}"] = W["PW"].astype(np.float32)
        log(f"   climate {hn} ({time.time() - t0:.0f} s): market {em.get('verdict')} ({em.get('days')} days; LL {em.get('model', {}).get('ll')} vs climatology {em.get('climatology', {}).get('ll')}), "
            f"per coin {ec.get('verdict')}; weather {model['horizons'][hn]['marketWild'].get('verdict')}")
    tab = pd.concat([tabM, tabC], ignore_index=True); tab = tab[tab.drop(columns=["t", "coin"]).notna().any(axis=1)]
    model["oos"] = tab.reset_index(drop=True); model["secs"] = round(time.time() - t0, 1)
    return model

def _now(): return time.strftime("%Y-%m-%d %H:%M", time.gmtime())
def _ts(s):
    import calendar; return calendar.timegm(time.strptime(s, "%Y-%m-%d %H:%M"))

# ── storage, cadence, today's forecast ──────────────────────────────────────────────────────────────────────────────────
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

def proven(m, kind="market"):
    """horizons that feed the Arbiter: proven in this fit AND the one before (hysteresis: one lucky refit cannot switch it on or off)"""
    return [hn for hn, v in ((m or {}).get("horizons") or {}).items() if (v.get(kind) or {}).get("verdict") == "proven" and (v.get(kind) or {}).get("provenStreak", 0) >= 2]

def maybe_fit(J, mem, log=print, time_left=1e9):
    """refit at most once a day (the walk-forward takes about a minute); today's forecast every run; summary in R['climate']"""
    R = mem.setdefault("referee", {}); m = cached(); due = m is None
    if m is not None:
        try: due = time.time() - _ts(m["fitAt"]) > 20 * H
        except Exception: due = True
    if due:
        if time_left < 4 * 60: log("climate: postponed (not enough time this run)")
        else:
            old = m
            try:
                m = fit(J, log)
                for hn, v in (m.get("horizons") or {}).items():                  # carry the run of consecutive 'proven' fits
                    for kind in ("market", "coin"):
                        prev = (((old or {}).get("horizons") or {}).get(hn) or {}).get(kind) or {}
                        cur = v.get(kind) or {}; cur["provenStreak"] = (prev.get("provenStreak", 0) + 1) if cur.get("verdict") == "proven" else 0
            except Exception as e:
                import traceback; log(traceback.format_exc()[-400:]); m = {"failed": True, "why": f"{type(e).__name__}: {str(e)[:120]}", "fitAt": _now()}
            _save(m)
    publish(J, R, m, log)
    return due

def fill_recent(J, m):
    """every day after the last stored unseen-day forecast, up to today, gets its 00:00 forecast from the latest models (fitted only on
    earlier days), so live hours always carry a climate value (the daily refit time drifts through the day)"""
    if m.get("oos") is None or not len(m["oos"]): return m
    last = int(m["oos"].t.max()); today = int(J.t.max()) // DAY * DAY; add = []
    for d in range(last + DAY, today + 1, DAY):
        if not (J.P.t.values == d).any(): continue
        fc = now_forecast(J, m, at=d); r = {"t": d, "coin": "_MKT"}
        for hn, f in fc["market"].items(): h = HZ[hn]; r.update({f"dn{h}": f["down"], f"side{h}": f["side"], f"up{h}": f["up"], f"wild{h}": f["wild"]})
        add.append(r)
        for c, v in fc["coins"].items():
            r = {"t": d, "coin": c}
            for hn, f in v.items(): h = HZ[hn]; r.update({f"dn{h}": f["down"], f"side{h}": f["side"], f"up{h}": f["up"], f"wild{h}": f["wild"]})
            add.append(r)
    if add: m["oos"] = pd.concat([m["oos"], pd.DataFrame(add).astype({k: np.float32 for k in m["oos"].columns if k not in ("t", "coin")}, errors="ignore")], ignore_index=True)
    return m

def now_forecast(J, m, at=None):
    """the forecast at one hour (default: the newest), from the latest models (fitted on the past only)"""
    newest = int(J.t.max()) if at is None else int(at); hist = frame(J.P, np.arange(newest - 35 * DAY, newest + 1, DAY))
    M = market(hist); X = coin_extra(hist, M); Mn = M[M.t == newest]; Xn = X[X.t == newest]
    out = {"at": newest, "market": {}, "coins": {}}
    for hn, v in m["horizons"].items():
        for kind, last, D, cols in (("market", v.get("lastM"), Mn, m["mcols"]), ("coins", v.get("lastC"), Xn, m["ccols"])):
            if not last or not len(D): continue
            Z = D.reindex(columns=cols).to_numpy(float); p = _full_proba(last["m"], last["sc"](Z), 3)
            pw = last["mw"].predict_proba(last["scw"](Z))[:, 1] if last.get("mw") is not None else np.full(len(D), np.nan)
            if kind == "market": out["market"][hn] = {"down": round(float(p[0, 0]), 3), "side": round(float(p[0, 1]), 3), "up": round(float(p[0, 2]), 3), "wild": None if not np.isfinite(pw[0]) else round(float(pw[0]), 3)}
            else:
                for c, pp, w in zip(D.coin.values, p, pw):
                    out["coins"].setdefault(str(c), {})[hn] = {"down": round(float(pp[0]), 3), "side": round(float(pp[1]), 3), "up": round(float(pp[2]), 3), "wild": None if not np.isfinite(w) else round(float(w), 3)}
    return out

def side_now(m, fc):
    """climate-side: which sides may trade today. Until the 3-day market forecast is proven, None (= the Arbiter's own side gate decides)."""
    if "3d" not in proven(m) or "3d" not in (fc or {}).get("market", {}): return None
    f = fc["market"]["3d"]; d = f["up"] - f["down"]
    return {"long": bool(d > SIDE_MARGIN), "short": bool(d < -SIDE_MARGIN), "edge": round(d, 3), "at": fc["at"]}

def side_ok(R, name, t):
    """for the climate-side contestant (referee): True / False when the climate decides, None when it does not (yet)"""
    s = (R.get("climate") or {}).get("side")
    if not s or abs(int(t) - int(s.get("at", 0))) > 6 * H: return None
    return bool(s.get(name))

def publish(J, R, m, log=print):
    if not m: R["climate"] = {"status": "not fitted yet"}; return
    if m.get("failed"): R["climate"] = {"status": "not fitted", "why": m.get("why"), "fitAt": m.get("fitAt")}; return
    out = {"fitAt": m["fitAt"], "secs": m.get("secs"), "horizons": {}, "proven": proven(m), "provenCoin": proven(m, "coin")}
    for hn, v in m["horizons"].items():
        out["horizons"][hn] = {k: v.get(k) for k in ("market", "coin", "marketWild", "coinWild", "refits")}
        out["horizons"][hn]["oosFrom"] = time.strftime("%Y-%m-%d", time.gmtime(v["oosFrom"])) if v.get("oosFrom") else None
    try:
        fc = now_forecast(J, m); top = sorted(fc["coins"].items(), key=lambda kv: -abs(kv[1].get("3d", {}).get("up", 0) - kv[1].get("3d", {}).get("down", 0)))[:12]
        out["now"] = {"at": fc["at"], "market": fc["market"], "coins": dict(top)}
        today = int(J.t.max()) // DAY * DAY                     # the side switch uses the 00:00 forecast: the same hour the model is trained and judged on
        out["side"] = side_now(m, fc if today == fc["at"] else now_forecast(J, m, at=today))
    except Exception as e: out["nowError"] = f"{type(e).__name__}: {str(e)[:120]}"
    out["fed"] = bool(out["proven"] or out["provenCoin"]); out["feePct"] = round(C.FEE * 100, 2)
    out["status"] = ("in use: its unseen-day forecasts feed the full-data Arbiter" if out["fed"] else
                     "not proven yet: it races and is shown here, but feeds nothing until it beats the simple baselines on unseen days")
    R["climate"] = out

# ── feeding the full-data Arbiter (only proven horizons, only unseen-day forecasts) ──────────────────────────────────────
def inject(J, R=None):
    """adds w_clim* columns to the panel: each hour gets the forecast made at 00:00 UTC of its own day (made before that day, by a model
    fitted only on earlier days). Only horizons proven on unseen days are added; nothing is added otherwise. Returns the columns added."""
    m = cached()
    if not m or m.get("failed") or m.get("oos") is None: return []
    hz_m = [HZ[h] for h in proven(m)]; hz_c = [HZ[h] for h in proven(m, "coin")]
    if not hz_m and not hz_c: return []
    try: fill_recent(J, m)
    except Exception: pass
    O = m["oos"]; P = J.P; day = (P.t.values // DAY) * DAY; new = {}
    Mk = O[O.coin == "_MKT"].set_index("t"); Ck = O[O.coin != "_MKT"].set_index(["coin", "t"])
    for h in hz_m:
        for c in (f"up{h}", f"dn{h}", f"wild{h}"):
            if c in Mk: new[f"w_climm_{c}"] = Mk[c].reindex(day).to_numpy(np.float32)
    for h in hz_c:
        idx = pd.MultiIndex.from_arrays([P.coin.values, day])
        for c in (f"up{h}", f"dn{h}", f"wild{h}"):
            if c in Ck: new[f"w_clim_{c}"] = Ck[c].reindex(idx).to_numpy(np.float32)
    for k, v in new.items(): P[k] = v                       # assigned on the caller's frame (J.P is shared); at most 18 float32 columns
    return list(new)
