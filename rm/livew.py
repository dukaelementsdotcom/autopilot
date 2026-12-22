"""LIVE-HISTORY WITNESSES: evidence we record ourselves (it cannot be downloaded for past years), so it can never take the usual
exam on a past validation year. Instead, once enough days are recorded (the warm-up), the witness learns from the Arbiter's own
scored candidates, in time order:

  1. measurements, hourly, per coin, each known BEFORE the decision that uses it (panel row t is decided at the start of hour t;
     a recording stamped hour h only counts from row h+1h)
  2. at the end of the warm-up: a small model that corrects the Arbiter's recorded odds with the new measurements, trained on the
     earlier 70% of the scored candidates and examined on the later 30% (2-day gap so no outcome overlaps); if it is not worse
     there, it is trained on everything and joins the race as 'witness-<name>' under the same frozen judge (live, out-of-sample)
  3. it retrains automatically every time the Arbiter's brain retrains; a failed exam is retried every 3 days with more data

  recorder  our own server's minute recorder: live order-book lean and thickness, Binance live funding (who pays to hold), mark
            premium, live liquidations per coin and market-wide
  whales    the 50 largest Hyperliquid accounts: net long/short per coin, its change, the whales' market-wide lean
  news      headline flow by topic (crypto, macro, geopolitics, regulation) vs its normal level, bursts, the AI brief's risk mood"""
import os, json, glob, gzip, time, numpy as np, pandas as pd
from . import config as C

H = 3600; DAY = 86400
KEEP = lambda n: f"{C.STATE_DIR}/collect/{n}"
LIVE = {
    "recorder": {"cols": ["w_r_imb", "w_r_imb6", "w_r_dep", "w_r_fr", "w_r_fr24", "w_r_frx", "w_r_prem", "w_r_lnet24", "w_r_lsz24", "w_r_mlnet24",
                          # owner, Dec 8: wider bands, spread, and the other venues (Bybit, OKX): do the books agree, and where are liquidations happening
                          "w_r_imb2c", "w_r_spr", "w_r_ximb", "w_r_xagree", "w_r_xdiv", "w_r_xlnet24", "w_r_xliq24", "w_r_mxlnet24", "w_r_xlshare"],
                 "what": "Recorder witness (own server, live): order-book lean and thickness near the price (Binance, and whether Bybit and OKX agree), Binance live funding and who is paying it, mark premium, and liquidations per coin and market-wide on three venues",
                 "warm": 21},
    "bookfresh": {"cols": ["w_b_h_imb02", "w_b_h_imb05", "w_b_h_imb1", "w_b_h_imb2", "w_b_h_imb6", "w_b_h_dep", "w_b_h_dep24", "w_b_h_front", "w_b_h_rel", "w_b_h_mkt"],
                  "what": "Fresh order-book witness (own server): the same question as the order-book witness (money waiting to buy vs sell near the price, thickness) but measured hourly from our own minute recordings, so it is known the same day, not a day later",
                  "warm": 21},
    "whales":   {"cols": ["w_h_net", "w_h_net24", "w_h_mkt", "w_h_mkt24"],
                 "what": "Whale witness: how the 50 largest Hyperliquid accounts are positioned per coin (net long/short), how fast it is changing, and their market-wide lean against its own last week",
                 "warm": 21, "strict": True},
    "poly":     {"cols": ["w_p_fedcut", "w_p_fedcut24", "w_p_fedhike", "w_p_recess", "w_p_infl", "w_p_btcup24", "w_p_btcdn24"],
                 "what": "Prediction-market witness (Polymarket): the crowd's odds of a Fed cut, a Fed hike, a recession and higher inflation (volume-weighted over the markets of each kind), and how fast the odds on Bitcoin reaching or dipping to a price level are moving over 24h",
                 "warm": 21},
    "news":     {"cols": ["w_n_crypto", "w_n_macro", "w_n_geo", "w_n_reg", "w_n_burst", "w_n_risk"],
                 "what": "News witness: headline flow by topic (crypto, macro, geopolitics, regulation) against its normal level, sudden bursts, and the AI brief's risk mood",
                 "warm": 21},
}
MIN_ROWS = 300            # scored candidates per side needed to train
RETRY_DAYS = 3

# ── when did each one start recording ────────────────────────────────────────────────────────────────────────────────────────
def first_t(name):
    try:
        if name == "recorder": return int(pd.read_parquet(KEEP("rec_depth.parquet"), columns=["t"]).t.min())
        if name == "bookfresh":                      # its bands exist only from the upgraded recorder (rows carry cov); older rows are not comparable
            d = pd.read_parquet(KEEP("rec_depth.parquet"), columns=["t", "cov"]); d = d[d["cov"].notna()]
            return int(d.t.min()) if len(d) else None
        if name == "whales": return int(pd.read_parquet(KEEP("hl_whales.parquet"), columns=["t"]).t.min())
        if name == "poly": return int(pd.read_parquet(KEEP("poly.parquet"), columns=["t"]).t.min())
        fs = sorted(glob.glob(KEEP("news/*.jsonl.gz")))
        return int(pd.Timestamp(os.path.basename(fs[0])[:10], tz="UTC").timestamp()) if fs else None
    except Exception: return None

def last_t(name):
    try:
        if name in ("recorder", "bookfresh"): return int(pd.read_parquet(KEEP("rec_depth.parquet"), columns=["t"]).t.max())
        if name == "whales": return int(pd.read_parquet(KEEP("hl_whales.parquet"), columns=["t"]).t.max())
        if name == "poly": return int(pd.read_parquet(KEEP("poly.parquet"), columns=["t"]).t.max())
        return int(max(_news().t)) if len(_news()) else None
    except Exception: return None

def days(name):
    f = first_t(name); return (time.time() - f) / DAY if f else 0.0

def warm_left(name): return max(0.0, LIVE[name]["warm"] - days(name))

# ── measurements ───────────────────────────────────────────────────────────────────────────────────────────────────────────
def _roll(df, col, n, fn="mean", minp=None):
    return df.groupby("coin")[col].transform(lambda s: getattr(s.rolling(n, min_periods=minp or max(1, n // 3)), fn)())

# Panel row t is decided at the START of hour t (features use hours <= t-1). A recording stamped hour h covers [h, h+1h) (or was
# taken during it), so it may only appear from row h+1h: every live measurement is moved one hour later. (No look-ahead.)
LAG = H

def _per_coin(P, df, cols):
    """per-coin hourly table -> panel columns (rows without a recording stay NaN)"""
    idx = pd.MultiIndex.from_arrays([P.coin.values, P.t.values]); df = df.drop_duplicates(["coin", "t"]).assign(t=lambda x: x.t + LAG).set_index(["coin", "t"])
    return {c: df[c].reindex(idx).astype("float32").values for c in cols}

def _market(P, s, name):
    s = pd.Series(s); s.index = s.index + LAG
    return {name: s.reindex(P.t.values).astype("float32").values}

def recorder_features(P):
    out = {}
    d = pd.read_parquet(KEEP("rec_depth.parquet")).sort_values(["coin", "t"])
    d["dep"] = np.log((d.b1 + d.a1).replace(0, np.nan))
    d["w_r_imb"] = d.imb1; d["w_r_imb6"] = _roll(d, "imb1", 6)
    d["w_r_dep"] = d.dep - _roll(d, "dep", 72, "median", 12)
    out.update(_per_coin(P, d, ["w_r_imb", "w_r_imb6", "w_r_dep"]))
    f = pd.read_parquet(KEEP("rec_funding.parquet")).sort_values(["coin", "t"])
    f["w_r_fr"] = f.fr * 1e4; f["w_r_fr24"] = _roll(f, "w_r_fr", 24)
    f["w_r_frx"] = f.w_r_fr - f.groupby("t").w_r_fr.transform("median")               # this coin's funding vs the market's: crowding
    f["w_r_prem"] = _roll(f, "prem", 6)
    out.update(_per_coin(P, f, ["w_r_fr", "w_r_fr24", "w_r_frx", "w_r_prem"]))
    l = pd.read_parquet(KEEP("rec_liq.parquet"))
    grid_t = np.arange(int(l.t.min()), int(l.t.max()) + H, H)
    # owner, Dec 8: the recorder stores a liquidation row only for hours WITH events. An hour with no row is a true zero only if the recorder
    # was running (it has depth rows for that hour); otherwise it is unknown = NaN, not "no liquidations".
    dp = pd.read_parquet(KEEP("rec_depth.parquet"), columns=["coin", "t"]).drop_duplicates()
    alive = dp.assign(a=1).pivot_table(index="t", columns="coin", values="a", aggfunc="max").reindex(grid_t).fillna(False).astype(bool)
    mk = l.groupby("t")[["liqL", "liqS"]].sum().reindex(grid_t); up = alive.any(axis=1).values | mk.liqL.notna().values
    mk = mk.fillna(0); mk.loc[~up, :] = np.nan; mk = mk.rolling(24, min_periods=6).sum()
    out.update(_market(P, (mk.liqS - mk.liqL) / (mk.liqS + mk.liqL).replace(0, np.nan), "w_r_mlnet24"))
    coins = set(P.coin.unique()); l = l[l.coin.isin(coins)]
    g = (l.set_index(["coin", "t"])[["liqL", "liqS"]].unstack("coin").reindex(grid_t))
    zero = lambda x: x.fillna(0).where(x.notna() | alive.reindex(columns=x.columns, fill_value=False))      # NaN only where the recorder was down for that coin-hour
    L24, S24 = zero(g["liqL"]).rolling(24, min_periods=6).sum(), zero(g["liqS"]).rolling(24, min_periods=6).sum()
    net = ((S24 - L24) / (S24 + L24).replace(0, np.nan)).stack().rename("w_r_lnet24")
    sz = np.log1p(L24 + S24); szr = (sz - sz.rolling(168, min_periods=48).median()).stack().rename("w_r_lsz24")
    lt = pd.concat([net, szr], axis=1).reset_index().rename(columns={"level_0": "t"})
    lt.columns = ["t", "coin", "w_r_lnet24", "w_r_lsz24"]
    out.update(_per_coin(P, lt, ["w_r_lnet24", "w_r_lsz24"]))
    for fn in (_recorder_bands, _recorder_cross):                    # owner, Dec 8: each extra block stands alone: if one fails the others (and everything above) still count
        try: out.update(fn(P, d))
        except Exception as e: print(f"   recorder extra {fn.__name__} skipped: {e}")
    return out

def _col(d, c): return d[c] if c in d else pd.Series(np.nan, index=d.index)

def _recorder_bands(P, d):
    """Binance: the 2% band lean (only minutes where the book reached 2%), and the spread against its own normal"""
    x = d[["coin", "t"]].copy(); x["w_r_imb2c"] = _col(d, "imb2c").values
    sp = np.log(_col(d, "spr").replace(0, np.nan)); x["w_r_spr"] = (sp - sp.groupby(d.coin).transform(lambda s: s.rolling(72, min_periods=12).median())).values
    return _per_coin(P, x, ["w_r_imb2c", "w_r_spr"])

def _venue_imb(d):
    """hourly book lean of one venue: 0.2% band if the book reached it, else the lean of what was fetched (never mixes a cut-short wide band)"""
    raw = (_col(d, "b02") - _col(d, "a02")) / (_col(d, "b02") + _col(d, "a02")).replace(0, np.nan)
    return _col(d, "imb02c").fillna(raw)

def _recorder_cross(P, d):
    """Cross-venue: do Binance, Bybit and OKX books lean the same way (top ~20 coins only; other coins stay NaN), and how much was liquidated on all three"""
    out = {}
    bn = d.assign(v="binance"); parts = [bn[["coin", "t", "v"]].assign(imb=_venue_imb(bn).values)]
    try:
        x = pd.read_parquet(KEEP("rec_depth_x.parquet")); parts.append(x[["coin", "t", "venue"]].rename(columns={"venue": "v"}).assign(imb=_venue_imb(x).values))
    except Exception: x = None
    if x is not None and len(x):
        M = pd.concat(parts).drop_duplicates(["coin", "t", "v"]).pivot(index=["coin", "t"], columns="v", values="imb")
        cnt = M.notna().sum(axis=1); sg = np.sign(M)
        pr = [(sg[a] * sg[b]) for i, a in enumerate(M.columns) for b in M.columns[i + 1:]]
        t = pd.DataFrame(index=M.index)
        t["w_r_ximb"] = M.mean(axis=1).where(cnt >= 2)                                     # the books' consensus lean
        t["w_r_xagree"] = (pd.concat(pr, axis=1).mean(axis=1) if pr else np.nan)           # +1 all lean the same way, -1 they disagree
        t["w_r_xagree"] = t["w_r_xagree"].where(cnt >= 2)
        oth = M.drop(columns="binance", errors="ignore").mean(axis=1) if "binance" in M else np.nan
        t["w_r_xdiv"] = (M["binance"] - oth) if "binance" in M else np.nan                  # Binance against the others: crowd on one venue only
        out.update(_per_coin(P, t.reset_index(), ["w_r_ximb", "w_r_xagree", "w_r_xdiv"]))
    try:
        lx = pd.read_parquet(KEEP("rec_liq_x.parquet")); l = pd.read_parquet(KEEP("rec_liq.parquet"))
    except Exception: return out
    if not len(lx): return out
    t0, t1 = int(lx.t.min()), int(max(lx.t.max(), l.t.max())); grid = np.arange(t0, t1 + H, H)              # before the other venues were recorded nothing is known: NaN
    piv = lambda df, c: df.groupby(["coin", "t"])[c].sum().unstack("coin").reindex(grid).fillna(0)           # an hour with no events inside the recorded span = 0
    L = piv(l, "liqL").add(piv(lx, "liqL"), fill_value=0); Sd = piv(l, "liqS").add(piv(lx, "liqS"), fill_value=0)
    L24, S24 = L.rolling(24, min_periods=6).sum(), Sd.rolling(24, min_periods=6).sum()
    net = ((S24 - L24) / (S24 + L24).replace(0, np.nan)).stack(); sz = np.log1p(L24 + S24); szr = (sz - sz.rolling(168, min_periods=48).median()).stack()
    ct = pd.concat([net.rename("w_r_xlnet24"), szr.rename("w_r_xliq24")], axis=1).reset_index(); ct.columns = ["t", "coin", "w_r_xlnet24", "w_r_xliq24"]
    out.update(_per_coin(P, ct, ["w_r_xlnet24", "w_r_xliq24"]))
    mL, mS = L24.sum(axis=1), S24.sum(axis=1)
    out.update(_market(P, ((mS - mL) / (mS + mL).replace(0, np.nan)).where(mS + mL > 0), "w_r_mxlnet24"))
    ox = piv(lx, "liqL").add(piv(lx, "liqS"), fill_value=0).rolling(24, min_periods=6).sum().sum(axis=1)
    out.update(_market(P, (ox / (mS + mL).replace(0, np.nan)).where(mS + mL > 0), "w_r_xlshare"))             # how much of the day's liquidation money was on Bybit / OKX
    return out

def book_fresh_features(P):
    """Hourly order-book state from our own recordings (Binance depth, 73 coins), used from the next hour: the order-book witness's question, answered the same day.
    Only minutes where the book reached the band count (a book cut short by the depth limit is not a thin book); older rows without cov are ignored."""
    d = pd.read_parquet(KEEP("rec_depth.parquet"))
    if "cov" not in d: return {}
    d = d[d["cov"].notna()]
    if d.empty: return {}
    grid = np.arange(int(d.t.min()), int(d.t.max()) + H, H)                       # a full hourly grid, so rolling / shifts count real hours (a missing hour stays NaN)
    W = lambda c: (d.pivot_table(index="t", columns="coin", values=c, aggfunc="last") if c in d else pd.DataFrame(columns=d.coin.unique())).reindex(grid)
    imb05 = W("imb05c"); dep = np.log(W("d05c").replace(0, np.nan))
    T = {"w_b_h_imb02": W("imb02c"), "w_b_h_imb05": imb05, "w_b_h_imb1": W("imb1c"), "w_b_h_imb2": W("imb2c"),
         "w_b_h_imb6": imb05.rolling(6, min_periods=3).mean(),
         "w_b_h_dep": dep - dep.rolling(72, min_periods=12).median(),               # thickness near the price against its own normal
         "w_b_h_dep24": dep - dep.shift(24), "w_b_h_front": W("front")}
    mk = imb05.mean(axis=1).where(imb05.notna().sum(axis=1) >= 10); T["w_b_h_rel"] = imb05.sub(mk, axis=0)
    long = pd.concat([v.rename_axis(index="t", columns="coin").unstack().rename(k) for k, v in T.items()], axis=1).reset_index()      # (coin, t) rows, any pandas version
    out = _per_coin(P, long, list(T)); out.update(_market(P, mk, "w_b_h_mkt"))
    return out

def poly_features(P):
    """Polymarket odds by KIND of market (never one blind mean): volume-weighted 'yes' for Fed cut / hike, recession, inflation; and the volume-weighted 24h
    change in the odds of the SAME market ids for Bitcoin 'reach' vs 'dip' questions (strike-independent). Recorded hour h counts from h+1h and for 3h at most."""
    from .collect_more import poly_category
    d = pd.read_parquet(KEEP("poly.parquet")); d = d[d.yes.between(0, 1)].copy()
    d["cat"] = d.question.map(poly_category) if "question" in d else d.get("cat")
    d = d.sort_values("t"); old = d[["id", "t", "yes"]].rename(columns={"yes": "yes0"}).assign(t=lambda x: x.t + DAY)
    d = pd.merge_asof(d, old, on="t", by="id", tolerance=2 * H, direction="backward"); d["d24"] = d.yes - d.yes0
    def agg(cat, col):
        x = d[(d.cat == cat) & d[col].notna()]; w = x.vol24.clip(lower=0).fillna(0) + 1
        return (x[col] * w).groupby(x.t).sum() / w.groupby(x.t).sum()
    grid = np.sort(P.t.unique()); out = {}
    for name, cat, col in (("w_p_fedcut", "fed_cut", "yes"), ("w_p_fedcut24", "fed_cut", "d24"), ("w_p_fedhike", "fed_hike", "yes"), ("w_p_recess", "recession", "yes"),
                           ("w_p_infl", "inflation", "yes"), ("w_p_btcup24", "btc_up", "d24"), ("w_p_btcdn24", "btc_dn", "d24")):
        s = agg(cat, col); s.index = s.index + LAG
        s = s.reindex(np.union1d(s.index, grid)).ffill(limit=3).reindex(grid)
        out[name] = pd.Series(s.values, index=grid).reindex(P.t.values).astype("float32").values
    return out

def whale_features(P):
    """Hyperliquid whale positioning. Dec 13 (witness strictness A): the raw head-count column (w_h_cnt: an integer in -9..6, 16 different values
    over a month) is gone, and the market-wide lean is read against its OWN last week (it sat between -0.96 and -0.72 all month: a level, not news).
    Changes are taken on a full hourly grid (a missing hour stays missing; the old row-shift was wrong where the recorder had gaps)."""
    w = pd.read_parquet(KEEP("hl_whales.parquet")).sort_values(["coin", "t"]).drop_duplicates(["coin", "t"])
    w["w_h_net"] = (w.wLong - w.wShort) / (w.wLong + w.wShort).replace(0, np.nan)
    grid = np.arange(int(w.t.min()), int(w.t.max()) + H, H)
    net = w.pivot(index="t", columns="coin", values="w_h_net").reindex(grid)
    d24 = (net - net.shift(24)).stack().rename("w_h_net24").reset_index(); d24.columns = ["t", "coin", "w_h_net24"]
    w = w.merge(d24, on=["t", "coin"], how="left")
    out = _per_coin(P, w, ["w_h_net", "w_h_net24"])
    m = w.groupby("t")[["wLong", "wShort"]].sum(); mn = ((m.wLong - m.wShort) / (m.wLong + m.wShort).replace(0, np.nan)).reindex(grid)
    out.update(_market(P, mn - mn.rolling(168, min_periods=48).mean(), "w_h_mkt")); out.update(_market(P, mn - mn.shift(24), "w_h_mkt24"))
    return out

_NC = {}
def _news():
    fs = sorted(glob.glob(KEEP("news/*.jsonl.gz"))); key = tuple((f, os.path.getsize(f)) for f in fs)
    if _NC.get("k") != key:
        rows = []
        for f in fs:
            try:
                with gzip.open(f, "rt") as fh:
                    for line in fh:
                        try: x = json.loads(line); rows.append((int(x["t"]), x.get("topic") or "other"))
                        except Exception: pass
            except Exception: pass
        _NC.update(k=key, df=pd.DataFrame(rows, columns=["t", "topic"]))
    return _NC["df"]

def news_features(P):
    n = _news(); out = {}
    if n.empty: return out
    n = n.assign(h=(n.t // H) * H); grid = np.arange(int(n.h.min()), int(n.h.max()) + H, H)
    cnt = n.groupby(["h", "topic"]).size().unstack(fill_value=0).reindex(grid, fill_value=0)
    for topic, col in (("crypto", "w_n_crypto"), ("macro", "w_n_macro"), ("geopolitics", "w_n_geo"), ("regulation", "w_n_reg")):
        s = cnt[topic] if topic in cnt else pd.Series(0, index=grid)
        c24 = s.rolling(24, min_periods=12).sum(); norm = c24.rolling(168, min_periods=72).mean()
        out.update(_market(P, np.log((c24 + 1) / (norm + 1)), col))                      # today's flow vs the last week's normal
    tot = cnt.sum(axis=1); out.update(_market(P, (tot.rolling(6, min_periods=3).sum() * 4 + 1) / (tot.rolling(24, min_periods=12).sum() + 1), "w_n_burst"))
    try:
        dg = [json.loads(l) for l in open(KEEP("digest.jsonl")) if l.strip()]
        r = pd.Series({(int(x["t"]) // H) * H: float(x["risk"]) for x in dg if x.get("risk") is not None}).sort_index()
        r = r.reindex(np.union1d(r.index, grid)).ffill(limit=12)                         # a brief counts for 12 hours at most
        out.update(_market(P, r, "w_n_risk"))
    except Exception: pass
    return out

def features(P, log=print):
    out = {}
    for name, fn in (("recorder", recorder_features), ("bookfresh", book_fresh_features), ("whales", whale_features), ("poly", poly_features), ("news", news_features)):
        try: out.update(fn(P))
        except Exception as e: log(f"   live witness {name} features skipped: {e}")
    return out

# ── training on our own scored candidates ──────────────────────────────────────────────────────────────────────────────────
def _lg(p): p = np.clip(np.asarray(p, float), 1e-3, 1 - 1e-3); return np.log(p / (1 - p))
def _ll(y, p): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
MAX_SHIFT = 1.0      # Dec 9: a witness may move the Arbiter's odds by at most this much in log-odds (e.g. 50% -> 27%..73%). The whales and
                     # CFTC witnesses gave near-0%/100% odds: sparse, almost-constant columns made huge z-scores. One data family cannot know that much.
def cap_odds(p, base):
    """THE cap, used by every path a witness's odds can take (live witnesses here, historical witnesses in witnesses.prob_rows): whatever the
    model said, the result is within MAX_SHIFT log-odds of the Arbiter's own odds `base`"""
    lb = _lg(base); lm = _lg(p)
    return 1 / (1 + np.exp(-(lb + np.clip(lm - lb, -MAX_SHIFT, MAX_SHIFT))))
def _capped(m, base, Xc):
    return cap_odds(m.predict_proba(Xc)[:, 1], base)

STRICT_C, BASE_SCALE = 0.02, 50.0
class _DeltaLR:
    """logistic correction of the Arbiter's odds with a STRONG pull toward 'adds nothing': the Arbiter's own log-odds (first column) is scaled up
    so it is practically unpenalised, and only the witness's measurements are shrunk (L2, C = STRICT_C). Used for thin, sparse or weekly families,
    where the usual C = 0.3 let a handful of weeks / a few whales move the odds by 1-2 log-odds on no real skill."""
    def __init__(self, C=STRICT_C): self.C = C
    def fit(self, X, y):
        from sklearn.linear_model import LogisticRegression
        self.m = LogisticRegression(C=self.C, max_iter=1000).fit(self._s(X), y); return self
    def _s(self, X): X = np.array(X, float); X[:, 0] *= BASE_SCALE; return X
    def predict_proba(self, X): return self.m.predict_proba(self._s(X))
def _sd(X):
    sd = np.nanstd(X, 0); sd = np.where(~np.isfinite(sd) | (sd < 1e-6), np.inf, sd)     # an (almost) constant column says nothing: z = 0
    return sd

MIN_VALUES = 8          # a column with fewer different values over the scored history is a count or a constant: it can only learn "which days did I see"
MIN_READINGS = 26       # a column that changes only about weekly needs this many separate readings (weeks) before a model may learn from it
SLOW_PER_DAY = 0.25     # "changes about weekly": the value changes at most once per 4 days

def audit_cols(X, t, coin, cols):
    """Dec 13 (witness strictness A). Which measurements may a witness learn from? -> (kept columns, {dropped column: plain-English reason}).
    A column is dropped when it has (1) fewer than MIN_VALUES different values (a head-count or a constant), or (2) it changes only about once
    a week (the same number for every candidate for days) and the scored history holds fewer than MIN_READINGS separate readings: with 5 weekly
    numbers a model does not learn the market, it learns WHICH WEEK it is (this is what made the CFTC witness absurdly confident)."""
    X = np.asarray(X, float); t = np.asarray(t, "int64"); coin = np.asarray(coin).astype(str)
    o = np.lexsort((t, coin)); X, t, coin = X[o], t[o], coin[o]
    near = (coin[1:] == coin[:-1]) & ((t[1:] - t[:-1]) <= 2 * DAY) & (t[1:] > t[:-1]); span = float(((t[1:] - t[:-1])[near]).sum()) / DAY
    keep, dropped = [], {}
    for j, c in enumerate(cols):
        x = X[:, j]; ok = np.isfinite(x); nv = len(np.unique(x[ok])) if ok.any() else 0
        both = near & ok[1:] & ok[:-1]
        if both.sum() >= 50 and span > 0:
            rate = float((x[1:][both] != x[:-1][both]).sum()) / max(float(((t[1:] - t[:-1])[both]).sum()) / DAY, 1e-9)
            if rate <= SLOW_PER_DAY and nv < MIN_READINGS:
                dropped[c] = f"changes only about weekly ({nv} separate readings so far, {MIN_READINGS} needed): a model would learn which week it is, not the market"; continue
        if nv < MIN_VALUES:
            dropped[c] = f"only {nv} different value(s) in the scored history (a count or a constant): it can only learn which days it saw"; continue
        keep.append(c)
    return keep, dropped

def fit(name, J, B, R, log=print):
    from sklearn.linear_model import LogisticRegression
    from . import archive
    cols = [c for c in LIVE[name]["cols"] if c in J.P.columns]
    mk = (lambda: _DeltaLR()) if LIVE[name].get("strict") else (lambda: LogisticRegression(C=0.3, max_iter=500))     # Dec 13: whales and weekly tables are fitted strictly
    out = {"bundle": B["trainedAt"], "cols": cols, "sides": {}, "fitAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime()), "live": True}
    if len(cols) < 2: out.update(failed=True, why="its measurements are not in the panel"); return out
    L = [x for x in archive.read("ledger") + (R.get("ledger") or []) if x.get("y") is not None]
    t0 = (first_t(name) or 0) + 2 * DAY                    # the rolling measurements need a little history first
    L = [x for x in L if x["t"] >= t0]
    idx = pd.MultiIndex.from_arrays([J.coin, J.t])
    why = []
    cols = list(dict.fromkeys(cols))                        # (a name used twice would feed the model the same column twice)
    r0 = idx.get_indexer(pd.MultiIndex.from_arrays([[x["coin"] for x in L], [x["t"] for x in L]])); k0 = r0 >= 0
    if k0.any():
        Xa = np.column_stack([J.P[c].values[r0[k0]] for c in cols]).astype(float)
        cols, dropped = audit_cols(Xa, np.array([x["t"] for x, k in zip(L, k0) if k]), [x["coin"] for x, k in zip(L, k0) if k], cols)
        out["cols"] = cols; out["dropped"] = dropped
        if dropped: log(f"   live witness {name}: measurements left out: " + "; ".join(f"{c}: {w}" for c, w in dropped.items()))
        if len(cols) < 2:
            out.update(failed=True, why="no usable measurements left: " + "; ".join(sorted(set(dropped.values()))[:2])); log(f"   live witness {name}: not admitted: {out['why']}"); return out
    for side in B["sides"]:
        d = sorted([x for x in L if x["side"] == side], key=lambda x: x["t"])
        if not d: why.append(f"{side}: no scored candidates"); continue
        r = idx.get_indexer(pd.MultiIndex.from_arrays([[x["coin"] for x in d], [x["t"] for x in d]])); ok = r >= 0
        d = [x for x, o in zip(d, ok) if o]; r = r[ok]
        X = np.column_stack([J.P[c].values[r] for c in cols]).astype(float)
        keep = np.isfinite(X).mean(1) >= 0.5; d = [x for x, k in zip(d, keep) if k]; X = X[keep]
        if len(d) < MIN_ROWS: why.append(f"{side}: {len(d)} scored candidates with these measurements (needs {MIN_ROWS})"); continue
        y = np.array([x["y"] for x in d], float); base = np.array([x["prob"] for x in d], float); t = np.array([x["t"] for x in d])
        mu, sdv = np.nan_to_num(np.nanmean(X, 0)), _sd(X)
        Z = np.nan_to_num((X - mu) / sdv); Z = np.clip(Z, -4, 4)
        Xc = np.column_stack([_lg(base), Z])
        cut = t[int(len(t) * 0.7)]; tr = t < cut - 2 * DAY; te = t >= cut                 # 2-day gap: no outcome overlaps the exam
        if tr.sum() < 200 or te.sum() < 80: why.append(f"{side}: not enough for an honest exam ({int(tr.sum())}/{int(te.sum())})"); continue
        m = mk().fit(Xc[tr], y[tr])
        new, old = _ll(y[te], _capped(m, base[te], Xc[te])), _ll(y[te], base[te])
        if new > old: why.append(f"{side}: worse than the Arbiter on the later 30% ({new:.4f} vs {old:.4f})"); continue
        m = mk().fit(Xc, y)
        out["sides"][side] = {"comb": m, "mu": mu.tolist(), "sd": sdv.tolist(), "valLL": round(new, 4), "champValLL": round(old, 4), "n": len(d)}
    out["exam"] = {s: {"valLL": v["valLL"], "champValLL": v["champValLL"], "n": v["n"]} for s, v in out["sides"].items()}
    if not out["sides"]: out.update(failed=True, why="; ".join(why) or "nothing to learn from")
    elif why: out["note"] = "; ".join(why)
    log(f"   live witness {name}: " + (f"trained, exam {out['exam']}" if not out.get("failed") else f"not admitted: {out['why']}"))
    return out

def prob_rows(m, side, J, rows, base):
    s = m["sides"].get(side)
    if not s: return None
    if any(c not in J.P.columns for c in m["cols"]): return None        # Dec 19: inputs not in this run's panel: no opinion (waiting), never a KeyError in the door
    X = np.column_stack([J.P[c].values[rows] for c in m["cols"]]).astype(float)
    Z = np.clip(np.nan_to_num((X - np.array(s["mu"])) / np.array(s["sd"])), -4, 4)
    return _capped(s["comb"], base, np.column_stack([_lg(base), Z]))

# ── AUTO-DISCOVERY: any NEW data table becomes evidence without hand wiring ─────────────────────────────────────────────────
# A future collector only has to save a table with a time column 't' (unix seconds), optionally 'coin', and numeric columns, into
# the saved collect folder (state/collect/) or data/raw/ext/. It is found on the next run, turned into measurements (the value and
# its z-score against its own recent past, shifted one hour later - or one day + one hour for daily tables - so nothing is known
# early), recorded until its warm-up is over, then trained and entered exactly like the recorder / whales / news witnesses.
import re
KNOWN_COLLECT = {"hl_ctx.parquet", "fund_disp.parquet", "cb_prem5.parquet", "venue5.parquet", "venue_h.parquet", "macro5.parquet", "events.parquet", "rec_depth.parquet", "rec_funding.parquet", "rec_liq.parquet", "rec_depth_x.parquet", "rec_liq_x.parquet", "hl_whales.parquet", "poly.parquet",     # owner, Dec 8: poly has its own witness (poly_features); the recorder's cross-venue tables belong to the recorder witness
                 "deribit_opt.parquet",         # Deribit options: recorded for the January bull-market build, deliberately NOT auto-wired
                 # Dec 11, flow lab (rm/flowlab.py): its files are its own; its route into the Arbiter is the flow-confirm contestant (exam ->
                 # race -> owner's Approve). Raw 5-minute prices / the buffer are not evidence, the 5-minute book / liquidation / premium copies
                 # duplicate rec_depth / rec_liq / rec_funding (already wired), and wiring the hourly readings as a witness would be a second
                 # route into the Arbiter that needs its own review first (review, Dec 11).
                 "rec5m_kl.parquet", "rec5m_buf.parquet", "rec5m_book.parquet", "rec5m_liq.parquet", "rec5m_prem.parquet", "rec5m_read.parquet",
                 # Dec 11 (owner: "without any of them being repeated"): both stablecoin tables already feed the money-flow witness
                 # (witness-flows, rm/stables.features); racing them again as auto-witnesses was the same evidence through a second door
                 "stables_daily.parquet", "stables_mints.parquet"}
EXT = lambda: [os.path.join(KEEP(""), f) for f in os.listdir(KEEP(""))] if os.path.isdir(KEEP("")) else []

# owner, Dec 8: data the owner has PARKED (kept on disk, not collected, not raced, shown as "parked" rather than broken)
PARKED_DATA = {"etf_flows.parquet": "US spot Bitcoin ETF flows: parked by the owner (no free API source; daily BTC-only data, not worth paying for yet)"}

def _ext_files():
    fs = [f for f in EXT() if f.endswith(".parquet") and os.path.basename(f) not in KNOWN_COLLECT and os.path.basename(f) not in PARKED_DATA]
    d = f"{C.DATA_DIR}/raw/ext"
    if os.path.isdir(d): fs += [os.path.join(d, f) for f in os.listdir(d) if f.endswith(".parquet")]
    return sorted(fs)

def _slug(path): return re.sub(r"[^a-z0-9]+", "", os.path.basename(path)[:-8].lower())[:12]

def _step_of(t):
    """typical gap (seconds) between releases of a table (t: unix seconds or milliseconds)"""
    t = np.sort(pd.unique(np.asarray(t, "int64"))); t = t // 1000 if len(t) and t.max() > 1e11 else t
    return float(np.median(np.diff(t))) if len(t) > 3 else float(H)

def _weekly(step): return step >= 5 * DAY       # CFTC-style weekly releases: one value per week, the same for every candidate in it

def _colnames(num, slug, weekly):
    """w_a_<table>_<column>[_chg|_z]. Dec 13: the 10-letter shortening used to make different columns share a name (dealer long / short -> both
    'dealerposi'), so the later one overwrote the earlier in the panel and the model was fed the same column twice. Clashes now get a number."""
    sfx = ("_chg", "_z") if weekly else ("", "_z"); seen = {}; cols = []
    for c in num:
        short = re.sub(r"[^a-z0-9]", "", c.lower())[:10]
        if short in seen: seen[short] += 1; short = f"{short[:8]}{seen[short]}"
        else: seen[short] = 1
        cols += [f"w_a_{slug}_{short}{x}" for x in sfx]
    return cols

ADDITIVE = re.compile(r"(flow|volume|vol24|_vol|vol_|notional|usd|amount|count|mint|burn|supply|liq|openint|oi_|_oi)", re.I)
AUTO_SKIPPED = {}        # table -> why it (or some of its columns) is not measured; logged every run (owner, Dec 8)

def _entity_plan(p, names, sch, num):
    """a table with an entity column (market / ticker / id / issuer ...) and several rows per time must not be averaged across entities:
    sum the additive columns (flows, volumes, counts), skip the rest (their per-entity meaning is lost by any blind mean). -> (ent cols, {col: 'sum'}, kept num, reasons)"""
    ent = [n for n in names if n not in ("t", "coin") and n not in num and "string" in str(sch.field(n).type).lower()]
    if not ent: return [], {}, num, []
    key = ["t"] + (["coin"] if "coin" in names else [])
    k = pd.read_parquet(p, columns=key + ent[:1])
    if k.t.max() > 1e11: k["t"] = k.t // 1000
    if k.groupby(key).size().max() <= 1: return [], {}, num, []          # one entity per time: nothing to average
    agg = {c: "sum" for c in num if ADDITIVE.search(c)}; skipped = [c for c in num if c not in agg]
    why = [f"{c}: not additive across {'/'.join(ent)}; a blind average would mix unrelated entities" for c in skipped]
    return ent, agg, [c for c in num if c in agg], why

def discover():
    """new tables -> witness specs {name: {...}} (schema checked; anything unusable is skipped, never a crash)"""
    out = {}
    for p in _ext_files():
        try:
            import pyarrow.parquet as pq
            sch = pq.read_schema(p); names = sch.names
            if "t" not in names: continue
            num = [n for n in names if n not in ("t", "coin") and str(sch.field(n).type) in ("double", "float", "int64", "int32", "float32", "float64")][:8]
            if not num: continue
            nm = "auto-" + _slug(p)
            ent, agg, num, why = _entity_plan(p, names, sch, num)
            if why: AUTO_SKIPPED[nm] = why
            if not num: continue
            try: weekly = _weekly(_step_of(pd.read_parquet(p, columns=["t"]).t.dropna()))
            except Exception: weekly = False
            cols = _colnames(num, _slug(p), weekly)
            out[nm] = {"cols": cols, "what": f"Auto-discovered data '{os.path.basename(p)}' ({', '.join(num)}){' per coin' if 'coin' in names else ', market-wide'}{', summed over ' + '/'.join(ent) if ent else ''}: found by the overseer, measured automatically",
                       "warm": 21, "path": p, "num": num, "perCoin": "coin" in names, "ent": ent, "agg": agg, "weekly": weekly, "strict": weekly}
        except Exception: continue
    return out

AUTO = discover()
LIVE.update(AUTO)

def _collapse(d, spec, keys):
    """one row per `keys`. With an entity column the latest row per entity is taken first, then ADDITIVE columns are summed across entities (never averaged)"""
    num, ent = spec["num"], spec.get("ent") or []
    if not ent: return d.groupby(keys)[num].mean()
    d = d.sort_values("t").groupby(keys + ent, as_index=False)[num].last()
    return d.groupby(keys)[num].agg(lambda x: x.sum(min_count=1))

def auto_features(P, name, spec):
    d = pd.read_parquet(spec["path"]); d = d[d.t.notna()].copy(); d["t"] = d.t.astype("int64")
    if d.t.max() > 1e11: d["t"] = d.t // 1000
    step = float(np.median(np.diff(np.sort(d.t.unique())))) if d.t.nunique() > 3 else H
    daily = step >= 20 * H; lag = DAY + H if daily else H; win = 30 if daily else 168
    weekly = _weekly(step)       # Dec 13: a weekly table is measured as CHANGE against its own history (the level is a drifting number that only says which year it is)
    hold = 24 if step <= 1.5 * DAY else int(min(step, 14 * DAY) // H) + 24      # weekly tables (CFTC) are held for the whole following week, not one day
    d["t"] = (d.t // (DAY if daily else H)) * (DAY if daily else H)
    out = {}; cols = iter(spec["cols"])
    def change(s):                                                  # this release against the last one, in units of the column's own typical size
        return (s - s.shift(1)) / (s.abs().rolling(win, min_periods=win // 3).mean() + 1e-9)
    if spec["perCoin"]:
        d = _collapse(d, spec, ["coin", "t"]).reset_index().sort_values(["coin", "t"])
        for c in spec["num"]:
            v, z = next(cols), next(cols)
            d[v] = d.groupby("coin")[c].transform(change) if weekly else d[c].astype(float); g = d.groupby("coin")[v]
            d[z] = (d[v] - g.transform(lambda s: s.rolling(win, min_periods=win // 3).mean())) / (g.transform(lambda s: s.rolling(win, min_periods=win // 3).std()) + 1e-9)
            for col in (v, z):
                s = d[["coin", "t", col]].copy(); s["t"] = s.t + lag
                if daily:                                      # a daily value is held for the whole next day
                    s = pd.concat([s.assign(t=s.t + k * H) for k in range(hold)])
                idx = pd.MultiIndex.from_arrays([P.coin.values, P.t.values])
                out[col] = s.drop_duplicates(["coin", "t"]).set_index(["coin", "t"])[col].reindex(idx).astype("float32").values
    else:
        d = _collapse(d, spec, ["t"]).sort_index()
        for c in spec["num"]:
            v, z = next(cols), next(cols)
            s = change(d[c].astype(float)) if weekly else d[c].astype(float)
            zz = (s - s.rolling(win, min_periods=win // 3).mean()) / (s.rolling(win, min_periods=win // 3).std() + 1e-9)
            for col, ser in ((v, s), (z, zz)):
                ser = ser.copy(); ser.index = ser.index + lag
                grid = np.sort(P.t.unique()); ser = ser.reindex(np.union1d(ser.index, grid)).ffill(limit=hold if daily else 2).reindex(grid)
                out[col] = pd.Series(ser.values, index=grid).reindex(P.t.values).astype("float32").values
    return out

def stale_after(name):
    """seconds after which a table has 'stopped': 4h for hourly tables, 2.5x the update step for daily / weekly ones (so weekly CFTC is fine for 17 days)"""
    if name in ("aggflow", "auto-aggflow"):          # (owner, Dec 8: the table is registered as "auto-aggflow", so the exemption never applied) hourly rows, but Binance publishes each day about a day late (Dec 3): allow three days, not four hours
        return 3 * 86400
    try:
        t = np.sort(pd.read_parquet(AUTO[name]["path"], columns=["t"]).t.unique()); t = t // (1000 if t.max() > 1e11 else 1)
        step = float(np.median(np.diff(t))) if len(t) > 3 else H
    except Exception: step = H
    allow = max(4 * H, 2.5 * step) if step >= 20 * H else 4 * H
    try:                                                                  # owner, Nov 30: trading-day series (no weekend rows) get a weekend allowance
        wd = pd.to_datetime(t, unit="s").dayofweek
        if len(t) > 5 and (wd < 5).all() and step >= 20 * H: allow += 2 * 86400
    except Exception: pass
    return allow

_first_t, _last_t = first_t, last_t
def first_t(name):
    if name in AUTO:
        try: return int(pd.read_parquet(AUTO[name]["path"], columns=["t"]).t.min() // (1000 if pd.read_parquet(AUTO[name]["path"], columns=["t"]).t.max() > 1e11 else 1))
        except Exception: return None
    return _first_t(name)
def last_t(name):
    if name in AUTO:
        try:
            t = pd.read_parquet(AUTO[name]["path"], columns=["t"]).t; return int(t.max() // (1000 if t.max() > 1e11 else 1))
        except Exception: return None
    return _last_t(name)

_features = features
def features(P, log=print):
    out = _features(P, log)
    for n, why in AUTO_SKIPPED.items():
        log(f"   auto-discovered {n}: not averaged across entities: " + "; ".join(why))
    for n, spec in AUTO.items():
        try: out.update(auto_features(P, n, spec))
        except Exception as e: log(f"   auto-discovered {n} skipped: {e}")
    return out

# ── orphan check: every saved data file must belong to something that uses it ────────────────────────────────────────────
RAW_PATTERNS = [r"^[0-9A-Z]+_(k|m|s|f|hl)\.parquet$", r"^book_[0-9A-Z]+\.parquet$", r"^(book_|spot_)?manifest\.json$", r"^version(_\w+)?\.txt$",
                r"^cz_(liq_d|liq_h|oifr_d|markets)\.(parquet|json)$", r"^(macro|onchain)\.parquet$", r"^compass_\w+\.parquet$", r"^ext$"]
COLLECT_KNOWN = KNOWN_COLLECT | {"rec5m_srvfill.json", "rec5m_nospot.json", "digest.jsonl", "calendar.json", "ipos.json", "hl_top.json", "stamps.json", "growth.jsonl", "impulse_in.json", "news", "deribit"}

def orphans(recent_days=14):
    """files that nothing reads, written in the last two weeks (a collector whose data is never used). Old leftovers are listed by
    old_orphans() for the record but do not count. Auto-discovered tables are not orphans."""
    cut = time.time() - recent_days * DAY
    return [f for f in _all_orphans() if os.path.getmtime(f.replace("state/", f"{C.STATE_DIR}/", 1).replace("data/", f"{C.DATA_DIR}/", 1)) >= cut]

def old_orphans(recent_days=14):
    new = set(orphans(recent_days)); return [f for f in _all_orphans() if f not in new]

def _all_orphans():
    out = []
    for f in (os.listdir(KEEP("")) if os.path.isdir(KEEP("")) else []):
        if f in COLLECT_KNOWN or f in PARKED_DATA or f in ("aggflow_tried.json", "stables_meta.json", "events.parquet", "events_meta.json", "stable_px.parquet", "shock_episodes.parquet") or (f.endswith(".parquet") and "auto-" + _slug(f) in AUTO) or f.endswith(".tmp"): continue     # aggflow_tried.json is the trade-flow collector's own bookkeeping, not data
        out.append(f"state/collect/{f}")
    rd = f"{C.DATA_DIR}/raw"
    for f in (os.listdir(rd) if os.path.isdir(rd) else []):
        if f.endswith(".tmp") or any(re.match(p, f) for p in RAW_PATTERNS): continue
        out.append(f"data/raw/{f}")
    return out
