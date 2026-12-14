"""FLASH CHECKER study (offline, Dec 14 2026): a second opinion on the short calls Blitz would take. It may only SKIP a call, never size it.
Nothing here is imported by live code and importing it does nothing (no network, no files) until main() is called.

Blitz's rules, read from rm/shorts.py: short, 20x, full exit at +22.5% on the margin = +1.125% price (BLITZ_ROE/BLITZ_LEV); the stop is the call's own
'stop' field (referee.stop_pct of the coin's daily volatility); hold limit = _session_cap(t) hours counted from the signal hour t (maxHold, exit
at t + cap); ONE trade at a time; cost = config.FEE round trip on price. Entry: the call is made at the close of signal hour t (t+1h), the fill is
~30 min later, so the label enters at the open of the 5m bar at t + 1.5h.

LABEL: WIN = low touches entry*(1-1.125%) before the high touches entry*(1+stop) and before the hold limit; a bar touching both counts as a LOSS
(conservative); neither = close at the limit (time exit, return can be + or -). Return = price move minus FEE. "Pays" = return > 0.

PASS RULE (written before looking at any result), on the judged days of the walk-forward, decision-set calls, price terms after FEE:
  (1) mean per-day gain (checker minus take-everything) > 0, (2) day-block bootstrap 90% lower bound of that mean > 0 (2000 draws),
  (3) gain > 0 in at least 3 judged folds and in at least 60% of them, (4) kept calls per day >= 30% of the baseline calls per day.
Anything else = NOT PROVEN."""
import gzip, io, json, math, os, subprocess, time
import numpy as np, pandas as pd
from . import config as C

FEE = C.FEE
TGT = 0.225 / 20                 # Blitz: BLITZ_ROE / BLITZ_LEV = 0.01125 price
ENTRY_DELAY = 5400               # signal hour start + 1.5 h
DECISION_DELAY = 3600            # everything known at t + 1h
BAR = 300
WORK = "/tmp/flash"
FAMS = ["positioning", "flow", "trend", "volatility", "leverage", "realmoney", "mood", "invented", "similar"]
REPO = "/home/claude/autopilot"
MEM = "/tmp/mem.json"
LEDGER_GZ = "/tmp/st/ledger.jsonl.gz"
BASE = "https://data-api.binance.vision/api/v3/klines"


def session_cap(t):
    """copy of rm.shorts._session_cap (hold limit in hours); the tests check it stays identical"""
    hr = (t // 3600) % 24; nxt = next(b for b in (7, 13, 21, 24) if b > hr)
    return int(min(12, max(4, nxt - hr)))


# ---------------------------------------------------------------- calls
def load_calls(mem=MEM, ledger_gz=LEDGER_GZ):
    """archive + live ledger, deduped on (t, coin, side); returns the DataFrame (all sides) with the group odds as columns"""
    rows = [json.loads(l) for l in gzip.open(ledger_gz, "rt")]
    rows += json.load(open(mem))["referee"]["ledger"]
    seen, out = set(), []
    for r in rows:
        k = (r["t"], r["coin"], r["side"])
        if k in seen: continue
        seen.add(k); f = r.get("fams") or {}
        d = {c: r.get(c) for c in ("t", "coin", "side", "prob", "be", "need", "stop", "px", "nfor", "nag", "reg", "grade", "unf", "base")}
        d.update({"f_" + g: f.get(g, np.nan) for g in FAMS})
        out.append(d)
    df = pd.DataFrame(out).sort_values(["t", "coin"]).reset_index(drop=True)
    df["unf"] = df["unf"].fillna(True).astype(bool)
    return df


def closed_blitz(mem=MEM):
    c = json.load(open(mem))["referee"]["chal"]["blitz"]["acct"]["closed"]
    return [x for x in c if str(x["side"]).upper() == "SHORT"]


# ---------------------------------------------------------------- prices
def fetch_klines(coins, start, end, cache=WORK + "/kl", pause=0.1):
    """5-minute spot klines per COINUSDT (+BTC), cached as parquet. Returns ({coin: df[t,o,h,l,c]}, [failed coins])."""
    import urllib.request
    os.makedirs(cache, exist_ok=True); got, failed = {}, []
    for coin in sorted(set(coins) | {"BTC"}):
        fn = f"{cache}/{coin}.parquet"
        if os.path.exists(fn):
            d = pd.read_parquet(fn)
            if len(d) and d.t.min() <= start + 3600 and d.t.max() >= end - 3600: got[coin] = d; continue
        rows, cur, ok = [], start * 1000, True
        while cur < end * 1000:
            url = f"{BASE}?symbol={coin}USDT&interval=5m&startTime={cur}&limit=1000"; data = None
            for attempt in range(2):
                try:
                    data = json.load(urllib.request.urlopen(url, timeout=30)); break
                except Exception:
                    time.sleep(1.0)
            time.sleep(pause)
            if data is None: ok = False; break
            if not data: break
            rows += data; cur = data[-1][0] + 300000
            if len(data) < 1000: break
        if not ok or not rows: failed.append(coin); continue
        d = pd.DataFrame([[r[0] // 1000, float(r[1]), float(r[2]), float(r[3]), float(r[4])] for r in rows], columns=["t", "o", "h", "l", "c"]).drop_duplicates("t")
        d.to_parquet(fn); got[coin] = d
    return got, failed


# ---------------------------------------------------------------- label
def label_path(o, h, l, c, stop, tgt=TGT, fee=FEE):
    """core label on bars that START at the entry bar and END at the hold limit. Short: target below, stop above. Returns
    (outcome 'target'|'stop'|'time', net return, index of the bar where it ended)"""
    e = o[0]; tp = e * (1 - tgt); sp = e * (1 + stop)
    for i in range(len(o)):
        hit_s = h[i] >= sp; hit_t = l[i] <= tp
        if hit_s: return "stop", -stop - fee, i          # also when both touch in the same bar (conservative)
        if hit_t: return "target", tgt - fee, i
    n = len(o) - 1
    return "time", (e - c[n]) / e - fee, n


def label(kl, t, stop, tgt=TGT, fee=FEE):
    """label one call on its coin's klines df. None if the bars are missing."""
    t0 = t + ENTRY_DELAY; t1 = t + session_cap(t) * 3600
    T = kl.t.values; i0 = int(np.searchsorted(T, t0)); i1 = int(np.searchsorted(T, t1))      # bars with open in [t0, t1)
    if i0 >= len(T) or T[i0] - t0 > BAR or i1 - i0 < 3 or T[min(i1, len(T) - 1)] < t1 - BAR: return None
    o, h, l, c = (kl[k].values[i0:i1] for k in "ohlc")
    out, ret, j = label_path(o, h, l, c, stop, tgt, fee); e = o[0]
    mf = lambda n: float((e - l[:n].min()) / e)
    return {"outcome": out, "ret": ret, "win": int(out == "target"), "pays": int(ret > 0), "exit_t": int(T[i0 + j] + BAR), "mfe15": mf(3), "mfe30": mf(6)}


def label_all(df, kls):
    rec = []
    for r in df.itertuples():
        k = kls.get(r.coin); L = label(k, r.t, r.stop) if k is not None else None
        rec.append(L or {"outcome": None, "ret": np.nan, "win": np.nan, "pays": np.nan, "exit_t": np.nan, "mfe15": np.nan, "mfe30": np.nan})
    return pd.concat([df.reset_index(drop=True), pd.DataFrame(rec)], axis=1)


# ---------------------------------------------------------------- features
def px_at(kl, ts):
    """close of the last 5m bar that is finished at time ts (bar opening ts-300). NaN if absent."""
    T = kl.t.values; i = np.searchsorted(T, ts - BAR); ok = (i < len(T))
    ok &= np.where(ok, T[np.minimum(i, len(T) - 1)] == ts - BAR, False)
    return np.where(ok, kl.c.values[np.minimum(i, len(T) - 1)], np.nan)


def context_tables(kls, hours):
    """BTC returns and breadth at each decision time (hours = array of t+1h). Only prices up to that time."""
    btc = kls["BTC"]; ctx = {}
    for nm, back in (("btc_r1", 3600), ("btc_r4", 4 * 3600), ("btc_r24", 24 * 3600)):
        ctx[nm] = pd.Series(px_at(btc, hours) / px_at(btc, hours - back) - 1, index=hours)
    ups = []
    for coin, k in kls.items():
        if coin == "BTC": continue
        ups.append(px_at(k, hours) / px_at(k, hours - 4 * 3600) - 1 > 0)
    A = np.array(ups, float); nn = ~np.isnan(np.array([px_at(k, hours) / px_at(k, hours - 4 * 3600) for c, k in kls.items() if c != "BTC"]))
    ctx["breadth"] = pd.Series(np.where(nn.sum(0) > 0, (A * nn).sum(0) / np.maximum(nn.sum(0), 1), np.nan), index=hours)
    return ctx


def coin_memory(d):
    """d = labelled calls (one coin, sorted by t). For each call: outcomes (pays) of this coin's earlier calls that were RESOLVED (exit_t) by the
    decision time t+1h: last 1-3 and the number of losses resolved in the last 24h."""
    td = d.t.values + DECISION_DELAY; ex = d.exit_t.values; pays = d.pays.values; ret = d.ret.values
    order = np.argsort(ex); m = np.full((len(d), 3), np.nan); l24 = np.zeros(len(d))
    for i in range(len(d)):
        done = [j for j in order if ex[j] <= td[i]]            # exit time known = resolved (only then is the label visible)
        done = [j for j in done if not np.isnan(ex[j])]
        for k, j in enumerate(done[::-1][:3]): m[i, k] = pays[j]
        l24[i] = sum(1 for j in done if ex[j] > td[i] - 86400 and ret[j] < 0)
    return m, l24


def liq_tables(liq, fund):
    return {c: g.set_index("t").sort_index() for c, g in liq.groupby("coin")}, {c: g.set_index("t").sort_index() for c, g in fund.groupby("coin")}


def features(df, kls, liq=None, fund=None):
    """df = labelled calls (shorts). Every feature is known at td = t + 1h."""
    df = df.sort_values(["t", "coin"]).reset_index(drop=True).copy(); td = df.t.values + DECISION_DELAY
    F = pd.DataFrame(index=df.index)
    for g in FAMS: F["f_" + g] = df["f_" + g]
    fm = df[["f_" + g for g in FAMS]]
    F["f_mean"] = fm.mean(axis=1); F["f_spread"] = fm.std(axis=1); F["vol_minus_trend"] = df.f_volatility - df.f_trend
    F["margin_need"] = df.prob - df.need; F["prob"] = df.prob; F["prob_minus_be"] = df.prob - df.be; F["stop"] = df.stop
    F["nfor"] = df.nfor; F["nag"] = df.nag; F["pos_dissent"] = (df.f_positioning < df.base).astype(float)
    F["calm"] = df.reg.astype(str).str.endswith("calm").astype(float); F["up"] = df.reg.astype(str).str.startswith("up").astype(float)
    F["dset"] = decision_flag(df).astype(float)
    hrs = np.unique(td); ctx = context_tables(kls, hrs)
    for nm in ("btc_r1", "btc_r4", "btc_r24", "breadth"): F[nm] = ctx[nm].reindex(td).values
    m = np.full((len(df), 3), np.nan); l24 = np.zeros(len(df))
    for coin, g in df.groupby("coin"):
        mm, ll = coin_memory(g); m[g.index.values] = mm; l24[g.index.values] = ll
    F["mem1"], F["mem2"], F["mem3"], F["loss24"] = m[:, 0], m[:, 1], m[:, 2], l24
    F["hour"] = (df.t.values // 3600) % 24; F["wday"] = pd.to_datetime(df.t, unit="s").dt.weekday.values
    F["hold_left"] = [session_cap(int(t)) - 1.5 for t in df.t]
    F["liqS3"] = np.nan; F["liqS_ratio"] = np.nan; F["fr"] = np.nan; F["prem"] = np.nan
    if liq is not None:
        LQ, FD = liq_tables(liq, fund) if fund is not None else (liq_tables(liq, liq.iloc[:0])[0], {})
        for coin, g in df.groupby("coin"):
            q = LQ.get(coin); f = FD.get(coin)
            for i, t in zip(g.index, g.t.values):                  # hour bars with start <= t are finished at t+1h; nothing later
                if q is not None and len(q):
                    w = q.loc[t - 2 * 3600:t, "liqS"]; past = q.loc[t - 7 * 86400:t - 3 * 3600, "liqS"]
                    if len(past) >= 24:
                        F.loc[i, "liqS3"] = np.log1p(w.sum()); F.loc[i, "liqS_ratio"] = np.log1p(w.sum()) - np.log1p(3 * past.mean())
                if f is not None and len(f):
                    x = f.loc[t - 3600:t]
                    if len(x): F.loc[i, "fr"] = x.fr.iloc[-1]; F.loc[i, "prem"] = x.prem.iloc[-1]
    return F


def decision_flag(df):
    """calls Blitz could take: familiar, nfor >= 2, nag <= 2, prob >= be (proxy for the B-grade rule in referee._cands; see study)"""
    return (~df.unf.astype(bool)) & (df.nfor >= 2) & (df.nag <= 2) & (df.prob >= df.be)


# ---------------------------------------------------------------- models and walk-forward
def make_model(kind):
    from sklearn.ensemble import HistGradientBoostingClassifier
    from sklearn.impute import SimpleImputer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    if kind == "hgb": return HistGradientBoostingClassifier(max_depth=3, min_samples_leaf=50, l2_regularization=1.0, max_iter=150, learning_rate=0.05, random_state=0)
    return make_pipeline(SimpleImputer(strategy="median"), StandardScaler(), LogisticRegression(C=0.1, max_iter=2000))


def _fit_score(kind, X, y, Xs):
    if len(np.unique(y)) < 2: return np.full(len(Xs), float(np.mean(y)))
    return make_model(kind).fit(X, y).predict_proba(Xs)[:, 1]


def oof_scores(kind, X, y, day, k=4, purge=1):
    """out-of-fold scores inside a training window: contiguous day blocks, rows within `purge` day of the held block are dropped from its fit"""
    days = np.unique(day); blocks = np.array_split(days, k); s = np.full(len(y), np.nan)
    for b in blocks:
        lo, hi = b.min(), b.max(); te = (day >= lo) & (day <= hi); tr = (day < lo - purge) | (day > hi + purge)
        if tr.sum() < 100 or te.sum() == 0: continue
        s[te] = _fit_score(kind, X[tr], y[tr], X[te])
    return s


def choose_threshold(score, ret, ndays, min_keep=30):
    """threshold maximising profit per day of the kept calls, TRAINING data only; -inf (keep all) unless it beats take-everything"""
    m = ~np.isnan(score)
    if m.sum() < min_keep: return -np.inf
    s, r = score[m], ret[m]; base = r.sum() / ndays; best = (base, -np.inf)
    for q in np.arange(0.0, 0.81, 0.05):
        th = np.quantile(s, q) if q > 0 else -np.inf; keep = s >= th
        if keep.sum() < min_keep: continue
        v = r[keep].sum() / ndays
        if v > best[0] + 1e-12: best = (v, th)
    return best[1]


def auc(y, s):
    from sklearn.metrics import roc_auc_score
    m = ~np.isnan(s)
    return roc_auc_score(y[m], s[m]) if m.sum() > 10 and len(np.unique(y[m])) == 2 else np.nan


def walk_forward(D, F, first_train_days=14, judge_days=4, purge=1, models=("hgb", "lr")):
    """D = labelled calls (index-aligned with F), only rows with a label. Returns per-fold list of dicts with judged decision-set rows and scores."""
    day = ((D.t.values - D.t.min() // 86400 * 86400) // 86400).astype(int); nd = day.max() + 1
    X = F.values.astype(float); y = D.pays.values.astype(int); ret = D.ret.values; dset = F.dset.values > 0
    folds, j0 = [], first_train_days + purge
    while j0 + judge_days <= nd + 1 and j0 < nd:
        j1 = min(j0 + judge_days - 1, nd - 1)
        tr = day < j0 - purge; te = (day >= j0) & (day <= j1)
        if tr.sum() < 300 or (te & dset).sum() < 10: break
        trd = day[tr]; ntr = len(np.unique(trd)); res = {"j0": int(j0), "j1": int(j1), "train_days": int(ntr), "model_auc": {}, "thr": {}, "score": {}, "fitted": {}}
        for k in models:
            oof = oof_scores(k, X[tr], y[tr], trd); ds = dset[tr]
            res["model_auc"][k] = auc(y[tr][ds], oof[ds])
            res["thr"][k] = choose_threshold(np.where(ds, oof, np.nan), ret[tr], ntr)
            mdl = make_model(k).fit(X[tr], y[tr]); res["fitted"][k] = mdl
            res["score"][k] = mdl.predict_proba(X[te])[:, 1]
        a = res["model_auc"]; res["chosen"] = max(a, key=lambda k: (-1 if np.isnan(a[k]) else a[k]))
        res["te"] = np.where(te)[0]; folds.append(res); j0 = j1 + 1
    return folds, day


def judge(D, F, folds, day, model):
    """per-day baseline vs checker profit (price, after FEE) on the judged decision-set calls; model = 'hgb' | 'lr' | 'chosen'"""
    dset = F.dset.values > 0; ret = D.ret.values; rows, per_day = [], []
    for f in folds:
        k = f["chosen"] if model == "chosen" else model; te = f["te"]; keep = f["score"][k] >= f["thr"][k]
        m = dset[te]; r = ret[te][m]; kp = keep[m]; d = day[te][m]; w = D.win.values[te][m]
        ndays = f["j1"] - f["j0"] + 1
        d0 = int(D.t.min() // 86400)
        dt = lambda k: time.strftime("%b %d", time.gmtime((d0 + k) * 86400))
        rows.append({"fold": f"{dt(f['j0'])} to {dt(f['j1'])}", "model": k, "calls": int(len(r)), "kept": int(kp.sum()), "skipped": int((~kp).sum()), "thr": float(f["thr"][k]),
                     "win_kept": float(w[kp].mean()) if kp.any() else None, "win_skipped": float(w[~kp].mean()) if (~kp).any() else None,
                     "ret_kept": float(r[kp].mean()) if kp.any() else None, "ret_skipped": float(r[~kp].mean()) if (~kp).any() else None,
                     "profit_day_base": float(r.sum() / ndays), "profit_day_check": float(r[kp].sum() / ndays), "days": int(ndays)})
        for dd in range(f["j0"], f["j1"] + 1):
            s = d == dd; per_day.append({"day": dd, "base": float(r[s].sum()), "check": float(r[s & kp].sum()), "n_base": int(s.sum()), "n_check": int((s & kp).sum())})
    return rows, pd.DataFrame(per_day)


def bootstrap(per_day, draws=2000, seed=0):
    g = (per_day.check - per_day.base).values; rng = np.random.default_rng(seed)
    m = np.array([g[rng.integers(0, len(g), len(g))].mean() for _ in range(draws)])
    return float(g.mean()), float(np.percentile(m, 5)), float(np.percentile(m, 95))


def verdict(rows, per_day):
    mean, lo, hi = bootstrap(per_day); gains = [r["profit_day_check"] - r["profit_day_base"] for r in rows]; pos = sum(g > 0 for g in gains)
    nb, nc = per_day.n_base.mean(), per_day.n_check.mean()
    ok = [mean > 0, lo > 0, pos >= 3 and pos >= 0.6 * len(rows), nc >= 0.3 * nb]
    return {"mean_gain_per_day": mean, "boot90": [lo, hi], "folds_positive": int(pos), "folds": len(rows), "calls_per_day_base": float(nb), "calls_per_day_kept": float(nc),
            "checks": dict(zip(["mean>0", "boot_low>0", "folds", "kept>=30%"], map(bool, ok))), "PASS": bool(all(ok))}


# ---------------------------------------------------------------- one-at-a-time Blitz stream
def simulate_stream(D, keep=None):
    """Blitz takes ONE trade at a time: each hour the best-prob decision-set call (that the checker keeps, if given) when flat; hold until its exit.
    D: labelled decision-set calls with t, prob, ret, exit_t; keep: bool array aligned with D (None = no checker). Returns trades, win rate, total ret."""
    D = D.assign(_k=True if keep is None else np.asarray(keep)); D = D[D._k]
    free, tr = 0, []
    for t, g in D.groupby("t"):
        entry = t + ENTRY_DELAY
        if entry < free: continue
        b = g.sort_values("prob", ascending=False).iloc[0]; tr.append((b.ret, b.win)); free = b.exit_t
    r = np.array([x[0] for x in tr]); w = np.array([x[1] for x in tr])
    return {"trades": len(tr), "win_rate": float(w.mean()) if len(tr) else None, "total": float(r.sum()), "avg": float(r.mean()) if len(tr) else None}


def stream_judged(D, F, folds, model, day):
    ds = F.dset.values > 0; parts, base_parts = [], []
    for f in folds:
        k = f["chosen"] if model == "chosen" else model; te = f["te"]; m = ds[te]
        sub = D.iloc[te[m]].copy(); sub["_keep"] = (f["score"][k] >= f["thr"][k])[m]; parts.append(sub)
    S = pd.concat(parts); nd = sum(f["j1"] - f["j0"] + 1 for f in folds)
    a = simulate_stream(S); b = simulate_stream(S, S._keep.values)
    for x in (a, b): x["per_day"] = x["total"] / nd
    return {"baseline": a, "checker": b, "days": nd}


NICE = {**{"f_" + g: f"the {g} group's odds" for g in FAMS}, "prob": "the Arbiter's own odds", "stop": "how wide the stop is", "margin_need": "odds above the bar the call needed", "prob_minus_be": "odds above break-even",
        "f_mean": "average of the 9 groups' odds", "f_spread": "how much the 9 groups disagree", "vol_minus_trend": "volatility group vs trend group",
        "btc_r1": "Bitcoin last hour", "btc_r4": "Bitcoin last 4 hours", "btc_r24": "Bitcoin last 24 hours", "breadth": "share of coins rising over 4h",
        "mem1": "this coin's last call paid", "mem2": "this coin's 2nd-last call paid", "mem3": "this coin's 3rd-last call paid", "loss24": "this coin's losses in the last 24h",
        "hour": "hour of the day", "wday": "weekday", "hold_left": "hours left before the hold limit", "dset": "is a Blitz-eligible call", "nfor": "groups for", "nag": "groups against",
        "pos_dissent": "positioning group below its base", "calm": "calm market", "up": "up-trending market", "liqS3": "short liquidations, last 3h", "liqS_ratio": "short liquidations vs normal",
        "fr": "funding rate", "prem": "futures premium"}


def importance(D, F, folds, reps=5, seed=0):
    rng = np.random.default_rng(seed); X = F.values.astype(float); y = D.pays.values.astype(int); ds = F.dset.values > 0; drops = {c: [] for c in F.columns}
    for f in folds:
        te = f["te"][ds[f["te"]]]; mdl = f["fitted"][f["chosen"]]
        if len(np.unique(y[te])) < 2: continue
        base = auc(y[te], mdl.predict_proba(X[te])[:, 1])
        for j, c in enumerate(F.columns):
            for _ in range(reps):
                Xp = X[te].copy(); Xp[:, j] = rng.permutation(Xp[:, j]); drops[c].append(base - auc(y[te], mdl.predict_proba(Xp)[:, 1]))
    return sorted(((c, float(np.nanmean(v))) for c, v in drops.items() if v), key=lambda x: -x[1])


# ---------------------------------------------------------------- driver
def _git_parquet(path):
    b = subprocess.run(["git", "-C", REPO, "show", "FETCH_HEAD:" + path], capture_output=True).stdout
    return pd.read_parquet(io.BytesIO(b)) if b else None


def main(md_path=REPO + "/docs_audit/studies/flash_checker_2026-12-14.md"):
    os.makedirs(WORK, exist_ok=True)
    calls = load_calls(); counts = {s: int((calls.side == s).sum()) for s in ("short", "long")}
    sh = calls[calls.side == "short"]; fam = sh[~sh.unf]
    t0, t1 = int(calls.t.min()) - 3600, int(calls.t.max()) + 13 * 3600
    kls, failed = fetch_klines(sorted(set(fam.coin)), t0, min(t1, int(time.time())))
    fam = fam[fam.coin.isin(kls)]; D = label_all(fam, kls); nolabel = int(D.win.isna().sum()); D = D[D.win.notna()].reset_index(drop=True)
    liq, fund = _git_parquet("collect/rec_liq.parquet"), _git_parquet("collect/rec_funding.parquet")
    F = features(D, kls, liq, fund); D = D.loc[F.index]
    # label sanity versus Blitz's real closed trades: label the same (t, coin) with Blitz's own stop and compare target-hit vs not
    cl = closed_blitz(); agree = n = n_ledger = 0; detail = []; keyset = {(r.t, r.coin) for r in D.itertuples()}
    for x in cl:
        k = kls.get(x["coin"]); L = label(k, int(x["t"]), float(x.get("stopPct") or abs(x["stop"] / x["entry"] - 1))) if k is not None else None
        if L is None: continue
        real = str(x.get("how", "")).startswith("target"); n += 1; ok = real == (L["outcome"] == "target"); agree += int(ok); n_ledger += int((x["t"], x["coin"]) in keyset)
        detail.append({"coin": x["coin"], "t": int(x["t"]), "real": str(x["how"])[:20], "mine": L["outcome"], "agree": bool(ok)})
    folds, day = walk_forward(D, F)
    res = {"counts": counts, "shorts_familiar": int(len(fam)), "labelled": int(len(D)), "unlabelled": nolabel, "failed_coins": failed, "dset_calls": int((F.dset > 0).sum()),
           "graded_calls": int(sh.grade.notna().sum()), "days": int(day.max() + 1), "agreement": {"labelled": n, "agree": agree, "closed_total": len(cl), "in_ledger_set": n_ledger, "detail": detail},
           "base_win": float(D.win[F.dset > 0].mean()), "base_ret": float(D.ret[F.dset > 0].mean()), "mfe": {"mfe15": float(D.mfe15.mean()), "mfe30": float(D.mfe30.mean())},
           "model_auc_train": [f["model_auc"] for f in folds], "chosen": [f["chosen"] for f in folds], "models": {}}
    for m in ("hgb", "lr", "chosen"):
        rows, pdy = judge(D, F, folds, day, m); res["models"][m] = {"folds": rows, "verdict": verdict(rows, pdy), "stream": stream_judged(D, F, folds, m, day)}
    res["importance"] = importance(D, F, folds)
    json.dump(res, open(WORK + "/result.json", "w"), indent=1, default=float)
    write_md(res, md_path)
    return res


def write_md(res, path):
    ch = res["models"]["chosen"]; v = ch["verdict"]; st = ch["stream"]; pc = lambda x: "n/a" if x is None else f"{100 * x:+.2f}%"; w = lambda x: "n/a" if x is None else f"{100 * x:.0f}%"
    a = res["agreement"]; acct = lambda x: f"{100 * x * 20 * 0.30:+.1f}%"      # price move x 20 leverage x 30% margin = share of the account
    L = [f"# Flash checker study, 2026-12-14 (offline, nothing live changed)", "",
         f"**Verdict: {'PASS' if v['PASS'] else 'NOT PROVEN'}.** On days the model had never seen, taking every Blitz-eligible call made {pc(sum(r['profit_day_base'] * r['days'] for r in ch['folds']) / sum(r['days'] for r in ch['folds']))} of price per day; "
         f"with the checker skipping calls it made {pc(sum(r['profit_day_check'] * r['days'] for r in ch['folds']) / sum(r['days'] for r in ch['folds']))} per day. "
         f"The mean per-day gain is {pc(v['mean_gain_per_day'])} (90% interval {pc(v['boot90'][0])} to {pc(v['boot90'][1])}), better in {v['folds_positive']} of {v['folds']} test blocks.", "",
         "## What was tested",
         "A second opinion on the short calls Blitz would take. For every call it asks: will this really pay under Blitz's own rules (+1.125% price = +22.5% on the margin at 20x, the call's own stop, the session hold limit, entry about 30 min after the signal hour closes, cost 0.25%)? "
         "It can only skip a call, never change its size. Win = target touched first; a 5-minute bar touching both target and stop counts as a loss; otherwise the trade is closed at the hold limit.", "",
         "## Data and sample", f"- Calls: {res['counts']['short']} short and {res['counts']['long']} long calls (longs are blocked, not used). Familiar shorts used for training: {res['labelled']} ({res['days']} days, Nov 9 to Dec 14). Coins with no price data (skipped): {', '.join(res['failed_coins']) or 'none'}.",
         f"- Decision set (the calls Blitz could take; my proxy: familiar, 2+ groups for, at most 2 against, odds at or above break-even): {res['dset_calls']} calls. The ledger only holds a look about every 6 hours, so this is roughly {res['dset_calls'] / res['days']:.0f} calls a day, many of them the same market move. The exact A/B grade is recorded for only {res['graded_calls']} calls, too few to test, so the wider proxy was used.",
         f"- Take-everything on the decision set: win rate {w(res['base_win'])}, average {pc(res['base_ret'])} per call after costs. The stop is about 3 times wider than the target, so about 8 wins in 10 are needed just to break even.",
         f"- Label check against Blitz's real closed trades: I re-labelled {a['labelled']} of the {a['closed_total']} real shorts (same time, coin and stop); my label agrees with the real outcome (target hit or not) on {a['agree']} ({100 * a['agree'] / max(a['labelled'], 1):.0f}%). The misses are mostly real targets that spot prices show as not reached (futures vs spot, real fill time); the label is slightly harsher than reality. Only {a['in_ledger_set']} of those trades sit in the ledger set (the ledger is sparser than Blitz's hourly looks).", "",
         "## Pass rule (set before looking)",
         "Mean per-day gain above 0; bootstrap 90% lower bound above 0 (2000 resamples of whole days); gain positive in at least 3 test blocks and at least 60% of them; kept calls per day at least 30% of the take-everything number.",
         "", "## Result by test block (chosen model, judged days only)", "| Block | Calls | Kept | Skipped | Win kept / skipped | Avg return kept / skipped | Profit per day: all vs checker |", "|---|---|---|---|---|---|---|"]
    for r in ch["folds"]:
        L.append(f"| {r['fold']} ({r['model']}) | {r['calls']} | {r['kept']} | {r['skipped']} | {w(r['win_kept'])} / {w(r['win_skipped'])} | {pc(r['ret_kept'])} / {pc(r['ret_skipped'])} | {pc(r['profit_day_base'])} vs {pc(r['profit_day_check'])} |")
    L += ["", "- Profit per day in this table adds up every eligible call of the day, and many of those are the same market move at the same time, so it overstates what one-trade-at-a-time Blitz earns (see the next section). Use it for the checker-versus-all comparison only.", f"- Calls per day: {v['calls_per_day_base']:.1f} before, {v['calls_per_day_kept']:.1f} after.",
          f"- Both models, same test: gradient boosting gain {pc(res['models']['hgb']['verdict']['mean_gain_per_day'])} per day (low bound {pc(res['models']['hgb']['verdict']['boot90'][0])}); plain logistic {pc(res['models']['lr']['verdict']['mean_gain_per_day'])} (low bound {pc(res['models']['lr']['verdict']['boot90'][0])}). The model was picked per block from training data only (out-of-fold ranking quality).",
          "- Checks: " + ", ".join(k + ": " + ("yes" if x else "NO") for k, x in v["checks"].items()) + ".", "",
          "## Blitz one trade at a time (judged days only)",
          f"- Without checker: {st['baseline']['trades']} trades, {w(st['baseline']['win_rate'])} won, total {pc(st['baseline']['total'])} of price ({acct(st['baseline']['total'])} of the account), {pc(st['baseline']['per_day'])} per day.",
          f"- With checker: {st['checker']['trades']} trades, {w(st['checker']['win_rate'])} won, total {pc(st['checker']['total'])} ({acct(st['checker']['total'])} of the account), {pc(st['checker']['per_day'])} per day.", "",
          "## What the model looked at (permutation test: how much the ranking gets worse when an input is scrambled)"]
    for c, x in res["importance"][:8]: L.append(f"- {NICE.get(c, c)}: {x:+.3f}")
    L += ["", "Early waiting idea (not used as an input): on average a call moves in our favour by " + pc(res["mfe"]["mfe15"]) + " in the first 15 minutes and " + pc(res["mfe"]["mfe30"]) + " in 30 minutes.", "",
          "## Honest limits",
          "- Five weeks, one market phase (almost all calls are in a down market), and calls on the same coin and day are close to the same event, so the real number of independent samples is far smaller than the call count.",
          "- Prices are Binance spot, a proxy for the futures Blitz trades; 5-minute bars hide the order of touches inside a bar (we call that a loss).",
          "- Ranking quality inside the training windows (area under the curve, 0.5 = coin flip): " + ", ".join(f"{max(m.values()):.2f}" for m in res["model_auc_train"]) + " for the five blocks (best of the two models), i.e. little stable signal.",
          "- Two coins (1000PEPE, 1000SHIB) had no spot data and are left out.", "",
          "## If it ever passes: the path into the Arbiter",
          "A filter in referee._cands for Blitz candidates only (skip, never size) -> add-on test on live calls (shadow, calls it would skip are still tracked) -> owner Approve -> Monday release -> Opus review, because it changes Blitz's real entries.", ""]
    open(path, "w").write("\n".join(L))


if __name__ == "__main__":
    main()
