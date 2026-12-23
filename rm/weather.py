"""THE WEATHER FORECAST: how much will prices move in the next 8 hours, 1 day and 3 days? (owner, Dec 23: "make the climate work ... it sounds like an island")

It says HOW MUCH, never WHICH WAY: direction was tested again and failed. Evidence (docs_audit/studies/weather_2026-12-23, judged once on Jan 2024 to Nov 2026, 30 coins): forecast error against
"the last 7 days repeat" -41% for 1 day and -30% for 3 days, better in every year; and it makes the odds of "+2% before the stop in 48 h" and of "+1.125% in 8 h" more accurate, on both sides.
How: a small ridge model predicts the CHANGE from the coin's last 7 days (levels drift over the years) from its volatility over 6 h, 1, 3, 7, 30 days, the same for the average coin and Bitcoin, the last
day's move, volume, the options fear gauge (one day late), the hour and the weekend. Refit every quarter on everything that had ended 2 days before, so every value in the panel is an unseen-day forecast.

WHO USES IT: the data family 'weather' (rm/witnesses.py) races for a place in the Arbiter's odds through the normal add-on test and the owner's Approve; the squeeze engine writes it next to every paper
trade; the dashboard shows it with its live score. Nothing here opens, closes or sizes a trade.

Columns, row t = known when hour t starts (finished hours only): w_wx_8 / _24 / _72 = forecast volatility against the last 24 h (log); w_wx_t48 / _t8 = log-odds that a price WITHOUT direction touches
+2% within 48 h / +1.125% within 8 h before the Arbiter's stop, given that forecast."""
import json, os, time
import numpy as np, pandas as pd
H = 3600; DAY = 86400; COLS = ["w_wx_8", "w_wx_24", "w_wx_72", "w_wx_t48", "w_wx_t8"]; HZ = (8, 24, 72)
RIDGE, STEP, GAP, MIN_ROWS = 3000.0, 91 * DAY, 2 * DAY, 3000
NAMES = ("6h", "1", "3", "30", "neg", "abs", "vov", "volr", "same", "yest", "last8")      # per coin; the first four and the last three are changes against the coin's own last 7 days
_T = {}

def _coins(P):
    c = P.coin.values; t = P.t.values; o = np.lexsort((t, c)); cs = c[o]; return [(str(cs[ix[0]]) if len(ix) else "", o[ix]) for ix in np.split(np.arange(len(o)), np.flatnonzero(cs[1:] != cs[:-1]) + 1)]

def _mean(x, n, least=.8):
    """rolling mean of the last n values, at least `least` of them known (running sums: fast)"""
    ok = np.isfinite(x); s = np.r_[0.0, np.cumsum(np.where(ok, x, 0.0))]; k = np.r_[0, np.cumsum(ok)]; i = np.arange(1, len(x) + 1); j = np.maximum(i - n, 0); m = k[i] - k[j]
    return np.where(m >= least * n, (s[i] - s[j]) / np.maximum(m, 1), np.nan)
_lag = lambda x, n: np.r_[np.full(min(n, len(x)), np.nan), x[:max(len(x) - n, 0)]]
_lv = lambda v: .5 * np.log(np.maximum(v, 1e-9))

def coin_table(t, hi, lo, cl, qv24):
    """one coin on a full hourly grid -> (grid, volatility level of the last 7 days, last 24 h, features [hour, name], targets [hour, horizon])"""
    g = np.arange(t[0], t[-1] + H, H); k = ((t - t[0]) // H).astype(int); put = lambda a: (lambda z: (z.__setitem__(k, np.asarray(a, float)), z)[1])(np.full(len(g), np.nan))
    hi, lo, cl, qv = put(hi), put(lo), put(cl), put(qv24)
    with np.errstate(all="ignore"):
        pk = np.log(hi / lo) ** 2 / (4 * np.log(2)); past = _lag(pk, 1); lv = {n: _lv(_mean(past, w)) for n, w in (("6h", 6), ("1", 24), ("3", 72), ("7", 168), ("30", 720))}; l7 = lv["7"]
        ret = np.log(_lag(cl, 1) / _lag(cl, 25)); z = ret / np.exp(l7) / np.sqrt(24); s = np.sqrt(past); m1, m2 = _mean(s, 72, .66), _mean(s * s, 72, .66); b8 = _mean(past, 8, 1.0); same = np.zeros(len(g)); cnt = np.zeros(len(g))
        for d in range(1, 29): x = _lag(b8, 24 * d - 8); f = np.isfinite(x); same += np.where(f, x, 0); cnt += f                    # the coming 8 clock hours, on each of the last 28 days
        F = [lv["6h"] - l7, lv["1"] - l7, lv["3"] - l7, lv["30"] - l7, np.maximum(-z, 0), np.abs(z), np.sqrt(np.maximum(m2 - m1 ** 2, 0)) / m1, np.log(qv / _mean(qv, 720)), _lv(np.where(cnt >= 14, same / np.maximum(cnt, 1), np.nan)) - l7, _lv(_lag(b8, 16)) - l7, _lv(b8) - l7]
        Y = [np.r_[_lv(_mean(pk, h, .95))[h - 1:], np.full(min(h - 1, len(g)), np.nan)][:len(g)] - l7 for h in HZ]                         # hours t .. t+h-1: the future, only ever used to train and to score
    return g, l7.astype(np.float32), lv["1"].astype(np.float32), np.column_stack(F).astype(np.float32), np.column_stack(Y).astype(np.float32)

def _tables(P):
    """all coins on one hour axis: L7, L1 [coin, hour], F [coin, hour, name], Y [coin, hour, horizon]"""
    G = _coins(P); T = P.t.values; t0, t1 = int(T.min()), int(T.max()); n = (t1 - t0) // H + 1; names = [c for c, _ in G]; S = (len(G), n)
    L7, L1, F, Y = np.full(S, np.nan, np.float32), np.full(S, np.nan, np.float32), np.full(S + (len(NAMES),), np.nan, np.float32), np.full(S + (len(HZ),), np.nan, np.float32); hi, lo, cl, qv = (P[c].values for c in ("_hi", "_lo", "_cl", "_qv24"))
    for i, (c, ix) in enumerate(G):
        g, a, b, f, y = coin_table(T[ix], hi[ix], lo[ix], cl[ix], qv[ix]); k = slice((int(g[0]) - t0) // H, (int(g[-1]) - t0) // H + 1); L7[i, k], L1[i, k], F[i, k], Y[i, k] = a, b, f, y
    return names, t0, L7, L1, F, Y, G

def _market(names, t0, L7, F, dvol):
    """what every coin shares at an hour: the average coin, Bitcoin, the fear gauge (a day late), the clock"""
    n = L7.shape[1]; t = t0 + H * np.arange(n); import warnings
    with warnings.catch_warnings(), np.errstate(all="ignore"):
        warnings.simplefilter("ignore"); m7 = np.nanmean(L7, 0); mF = np.nanmean(F, 0)
        b = names.index("BTC") if "BTC" in names else None; b1 = F[b, :, 1] if b is not None else np.full(n, np.nan); b7 = L7[b] if b is not None else np.full(n, np.nan)
        dv = np.log(_lag(np.asarray(dvol, float), 24)) if dvol is not None else np.full(n, np.nan); h = (t % DAY) / DAY * 2 * np.pi; wk = (((t // DAY + 3) % 7) >= 5) * 1.0
        M = [mF[:, j] for j in range(len(NAMES)) if NAMES[j] != "vov"] + [b1, dv - _lag(dv, 168), dv - b7 - np.log(100 * np.sqrt(8760)), np.sin(h), np.cos(h), np.sin(2 * h), np.cos(2 * h), wk, wk * np.sin(h), wk * np.cos(h), ((t // DAY + 3) % 7 == 4) * 1.0]
    return t, m7.astype(np.float32), np.column_stack(M).astype(np.float32)

def forecasts(P, dvol=None):
    """(names, t, L7, L1, forecast [coin, hour, horizon] as a level, Y). Every value comes from a model fitted only on rows whose outcome had ended GAP before its quarter began"""
    names, t0, L7, L1, F, Y, G = _tables(P); t, m7, M = _market(names, t0, L7, F, dvol); C_, n = L7.shape; D = F.shape[2] + 1 + M.shape[1]; W = np.full((C_, n, len(HZ)), np.nan, np.float32); hr = (t // H).astype(int)
    pick = np.flatnonzero((hr % 8) == ((hr // 24) % 8)); ci, ki = np.nonzero(np.isfinite(L7[:, pick])); ki = pick[ki]                                                   # training rows: 3 a day per coin, the hours rotate over 8 days
    X = np.concatenate([F[ci, ki], (m7[ki] - L7[ci, ki])[:, None], M[ki]], 1); Yt = Y[ci, ki]; tt = t[ki]; o = np.argsort(tt, kind="stable"); X, Yt, tt = X[o], Yt[o], tt[o]
    first = int(tt[0]) + 365 * DAY if len(tt) else int(t[-1]) + 1; T = (first // STEP + 1) * STEP                                                                       # quarter marks are fixed in time, so a forecast never changes from run to run
    while T <= t[-1]:
        te = slice(int(max(0, (T - t0) // H)), int(min(n, (T + STEP - t0) // H)))
        for j, h in enumerate(HZ):
            m = int(np.searchsorted(tt, T - GAP - h * H, side="right")); y = Yt[:m, j]; ok = np.isfinite(y)
            if ok.sum() < MIN_ROWS: continue
            A = X[:m][ok].astype(np.float64); fin = np.isfinite(A); k = np.maximum(fin.sum(0), 1); A = np.where(fin, A, 0.0); mu = A.sum(0) / k; sd = np.sqrt(np.maximum((A ** 2).sum(0) / k - mu ** 2, 0)); use = (fin.mean(0) > .02) & (sd > 1e-6); q = np.where(use, 1 / np.where(use, sd, 1), 0.0)
            Z = np.clip(np.where(fin, (A - mu) * q, 0.0), -5, 5); my = y[ok].mean(); w = np.linalg.solve(Z.T @ Z + RIDGE * np.eye(D), Z.T @ (y[ok] - my)); nf = F.shape[2]
            f = lambda V, a, b: np.clip(np.nan_to_num((V - mu[a:b]) * q[a:b]), -5, 5) @ w[a:b]; shared = f(M[te].astype(np.float64), nf + 1, D)
            for i in range(C_): W[i, te, j] = L7[i, te] + my + f(F[i, te], 0, nf) + f((m7[te] - L7[i, te])[:, None], nf, nf + 1) + shared
        T += STEP
    return names, t, L7, L1, W, Y, G

# ── from "how much" to "how likely is the target": a price without direction ─────────────────────────────────────────────────────
def touch(which, stop, lsig):
    """log-odds of touching the target before the stop in time; which = 't48' (+2%, 48 h) or 't8' (+1.125%, 8 h); lsig = log hourly volatility. Table simulated once (rm/weather_touch.json)"""
    if not _T:
        d = json.load(open(os.path.join(os.path.dirname(__file__), "weather_touch.json"))); _T.update(stops=np.array(d["stops"]), ls=np.array(d["ls"]), t48=np.array(d["t48"]), t8=np.array(d["t8"]))
    A, B, V = _T["stops"], _T["ls"], _T[which]; ok = np.isfinite(stop) & np.isfinite(lsig); s = np.clip(np.nan_to_num(stop), A[0], A[-1]); l = np.clip(np.nan_to_num(lsig), B[0], B[-1])
    i = np.clip(((s - A[0]) / (A[1] - A[0])).astype(int), 0, len(A) - 2); j = np.clip(((l - B[0]) / (B[1] - B[0])).astype(int), 0, len(B) - 2); u = (s - A[i]) / (A[1] - A[0]); v = (l - B[j]) / (B[1] - B[0])
    p = np.clip((1 - u) * ((1 - v) * V[i, j] + v * V[i, j + 1]) + u * ((1 - v) * V[i + 1, j] + v * V[i + 1, j + 1]), .01, .99); return np.where(ok, np.log(p / (1 - p)), np.nan)

def features(P, log=print, dvol=None):
    """the panel columns (float32, same row order as P)"""
    from .referee import stop_pct
    if not all(c in P.columns for c in ("_hi", "_lo", "_cl", "_qv24", "vol24")): return {}
    z = time.time(); T = P.t.values; dv = None
    if dvol is not None:
        b = P.coin.values == "BTC"; b = b if b.any() else P.coin.values == P.coin.values[0]; s = pd.Series(np.asarray(dvol, float)[b], index=T[b]); s = s[~s.index.duplicated(keep="last")].sort_index(); dv = s.reindex(np.arange(T.min(), T.max() + H, H)).to_numpy()
    names, t, L7, L1, W, Y, G = forecasts(P, dv); out = {c: np.full(len(P), np.nan, np.float32) for c in COLS}; stop = stop_pct(P.vol24.values.astype(float) * np.sqrt(24))
    for i, (c, ix) in enumerate(G):
        k = ((T[ix] - t[0]) // H).astype(int); w = W[i, k].astype(float)
        for j, h in enumerate(HZ): out[f"w_wx_{h}"][ix] = w[:, j] - L1[i, k]
        out["w_wx_t48"][ix] = touch("t48", stop[ix], .5 * np.log((np.exp(2 * w[:, 1]) + np.exp(2 * w[:, 2])) / 2)); out["w_wx_t8"][ix] = touch("t8", stop[ix], w[:, 0])
    try: SUMMARY.clear(); SUMMARY.update(summary(names, t, L7, W, Y))
    except Exception as e: log(f"   weather summary skipped: {type(e).__name__}: {str(e)[:80]}")
    log(f"   weather forecast: {len(names)} coins in {time.time() - z:.1f} s"); return out

SUMMARY = {}
def summary(names, t, L7, W, Y):
    """today's forecast and how good it has been lately, for the page and the squeeze engine"""
    now = len(t) - 1; out = {"at": int(t[now]), "market": {}, "coins": {}, "score": {}}; norm = np.nanmedian(L7[:, max(0, now - 30 * 24):now + 1], 1)
    day = lambda x: round(100 * float(np.exp(x)) * 24 ** .5, 2)                                                                              # the usual size of a day's move, %
    for j, h in enumerate(HZ):
        f = W[:, now, j]; ok = np.isfinite(f) & np.isfinite(norm) & np.isfinite(L7[:, now])
        if ok.any(): out["market"][str(h)] = {"move": day(np.mean(f[ok])), "week": day(np.mean(L7[ok, now])), "month": day(np.mean(norm[ok])), "ratio": round(float(np.exp(np.mean((f - norm)[ok]))), 2)}
        for lab, days in (("30", 30), ("365", 365)):                                                                                          # every hour of the window, all coins; forecasts made before the outcome
            a = slice(max(0, now + 1 - days * 24 - h), max(0, now + 1 - h)); y = Y[:, a, j]; e = y - (W[:, a, j] - L7[:, a]); q = np.isfinite(e)
            if q.sum() > 500: out["score"].setdefault(str(h), {})[lab] = round(100 * (1 - float(np.mean(e[q] ** 2) / np.mean(y[q] ** 2))), 1)
    for i, c in enumerate(names):
        if np.isfinite(W[i, now]).all() and np.isfinite(norm[i]): out["coins"][c] = {"8": day(W[i, now, 0]), "24": day(W[i, now, 1]), "72": day(W[i, now, 2]), "ratio": round(float(np.exp(W[i, now, 1] - norm[i])), 2)}
    return out

def publish(R, log=print):
    """R['weather'] for the page, the health report and the squeeze engine; keeps the last one when this run made none"""
    if SUMMARY.get("market"): R["weather"] = dict(SUMMARY)
    w = R.get("weather") or {}; m = (w.get("market") or {}).get("24")
    if m: log(f"weather: the next day is expected to move {m['move']}% (last week {m['week']}%, last month {m['month']}%); error against 'last week repeats' over 30 days: {((w.get('score') or {}).get('24') or {}).get('30')}% lower")
    return w
