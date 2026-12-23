"""NEW WITNESSES: new kinds of evidence, each trained as one extra family and entered as a challenger.
A witness reaches the referee only if the referee WITH it beats the referee without it on live candidates.

  macro     the outside world, daily, known only from the next day (no peeking): Nasdaq-100, S&P 500, VIX, US 10-year yield, dollar
  onchain   BTC / ETH exchange flows and exchange balances (Coin Metrics), known only from the next day
  sectors   money moving between groups of coins (AI, memes, layer-1s, DeFi, exchange tokens...), from prices
  shock     how big the market's last move was compared with its normal size (the shock memory's input)
Waiting for history (need ~3 weeks before they can be trained; data has been recording since Nov 9-10):
  recorder  liquidations, order-book and order-flow imbalance, live funding (own server)
  whales    largest Hyperliquid accounts' positions
  news      headlines tagged by topic"""
import os, time, json, numpy as np, pandas as pd
from . import config as C
from . import challengers as CH

H = 3600; DAY = 86400
SECTORS = {
    "major": "BTC ETH", "l1": "SOL ADA AVAX DOT NEAR ATOM APT SUI SEI TIA ICP ALGO HBAR XLM TRX TON KAS ETC BCH LTC XRP",
    "l2": "ARB OP IMX STX", "defi": "UNI AAVE CRV LDO PENDLE RUNE ENA ONDO JUP INJ", "ai": "FET TAO WLD FIL",
    "meme": "DOGE 1000PEPE 1000SHIB WIF ORDI", "exchange": "BNB HYPE", "privacy": "ZEC"}
SECTOR_OF = {c: s for s, cs in SECTORS.items() for c in cs.split()}

from . import referee as _RF
BRAIN_COLS = sorted({c for cols in _RF.FAMILIES.values() for c in cols})      # the brain's own measurements (not the invented formulas, which can retire)

WITNESSES = {
    "macro":   {"cols": ["w_ndx1", "w_ndx5", "w_spx5", "w_vix", "w_vix5", "w_y10_5", "w_dxy5"], "what": "Outside-world witness: Nasdaq, S&P 500, VIX, US yields and the dollar (risk-on / risk-off), known only from the next day"},
    "onchain": {"cols": ["w_btcnet", "w_btcsup7", "w_ethnet", "w_ethsup7"], "what": "On-chain witness: Bitcoin and Ethereum flowing into / out of exchanges, and exchange balances"},
    "sectors": {"cols": ["w_sec24", "w_secrank", "w_insec", "w_sec168"], "what": "Sector witness: money rotating between AI, memes, layer-1s, DeFi and exchange tokens"},
    "global":  {"cols": [f"w_g_{x}{n}" for x in ("spx", "ndx", "dax", "nikkei", "hsi", "dxy", "gold", "oil", "nvda", "chips", "coin") for n in (5, 20)] + ["w_g_link"],
                "what": "Compass global-markets witness: US, European and Asian stocks, the dollar, gold, oil, NVIDIA and chips, Coinbase, and how tightly Bitcoin follows stocks right now"},
    "mood":    {"cols": ["w_g_fng", "w_g_fng7", "w_g_dvol", "w_g_dvol7", "w_g_edvol", "w_g_edvol7"], "what": "Compass mood witness: the crypto Fear & Greed index and the options market's fear gauge (implied volatility), and how fast they are changing"},
    "flows":   {"cols": ["w_f_stab7", "w_f_stab30", "w_f_stab90"] + [f"w_f_{c}{n}" for c in ("usdt", "usdc") for n in (1, 7, 30)] + [f"w_f_sh{k}7" for k in ("eth", "tron", "sol")]
                        + [f"w_f_emint{n}" for n in (1, 6, 24)] + [f"w_f_tmint{n}" for n in (6, 24)],      # owner, Dec 8: USDT / USDC growth, chain shares, and near-live treasury mints / burns (rm/stables.py)
                "what": "Compass money-flow witness: dollar stablecoin supply growing or shrinking (new money arriving in / leaving crypto), USDT and USDC separately, which chains it moves to, and the issuers' latest mints and burns"},
    "book":    {"cols": ["w_b_imb1", "w_b_imb5", "w_b_imb02", "w_b_imb1w", "w_b_late", "w_b_dep", "w_b_dep7", "w_b_ofi", "w_b_ofi3", "w_b_front", "w_b_rel", "w_b_mkt"],
                "what": "Order-book witness: how much money has been waiting to buy versus to sell near the price over the last days, and whether the book is getting thinner (Binance's own archive since 2023, one day behind)"},
    "liq":     {"cols": ["w_l_net1", "w_l_size1", "w_l_net7", "w_l_size7", "w_l_long1", "w_l_short1", "w_l_mnet1", "w_l_msize1", "w_l_msize7", "w_l_rel"],
                "what": "Liquidation witness: how many longs and shorts were forcibly closed yesterday and over the last week, per coin and market-wide (Binance, Bybit and OKX, history since 2020)"},
    "liqh":    {"cols": ["w_l_hnet6", "w_l_hnet24", "w_l_hsz6", "w_l_hsp1", "w_l_hmnet24", "w_l_hmsz6", "w_l_hrel"],
                "what": "Hourly liquidation witness (owner, Dec 8): longs vs shorts forcibly closed over the last 6 and 24 hours, how big the last hours were against the past week, and whether the last hour was a spike, per coin and market-wide (Coinalyze hourly, about 90 days kept; one hour behind)"},
    "cvd":     {"cols": ["w_c_div24", "w_c_div72", "w_c_div168", "w_c_dz", "w_c_dchg", "w_c_spot72", "w_c_perp72", "w_c_mkt", "w_c_rel"],
                "what": "Spot-vs-perp CVD witness: is a move bought with real money (spot) or with leverage (perps)? The gap between spot's and perps' net aggressive buying over 1, 3 and 7 days, how unusual it is for this coin, and whether it is opening or closing (Binance archive since 2020)"},
    "xoi":     {"cols": ["w_x_oi1", "w_x_oi7", "w_x_oiz", "w_x_bn7", "w_x_fr", "w_x_frz", "w_x_fr7", "w_x_frsp", "w_x_moi7", "w_x_mfr", "w_x_frrel"],
                "what": "Cross-exchange leverage witness: total open interest and funding summed over Binance, Bybit and OKX (not just Binance), how fast leverage is building and where, what longs pay across the market, and how much the exchanges disagree (Coinalyze, daily since 2020)"},
    "cmkt":    {"cols": ["w_cm_beta", "w_cm_corr", "w_cm_res24", "w_cm_resz", "w_cm_rrank", "w_cm_rel1", "w_cm_rel24", "w_cm_rel72", "w_cm_disp"],
                "what": "Coin-against-market witness (accuracy idea 3, Dec 23): how much of this coin's move was just the market (its beta to Bitcoin over 7 days), what is left after taking that out, how it ranks among all coins on that leftover, and how far it is from the average coin"},
    "volx":    {"cols": ["w_pk24", "w_pk72", "w_gk24", "w_pkr", "w_vov", "w_vdv", "w_er24", "w_er72", "w_dh7", "w_dl7", "w_dh30", "w_dl30", "w_dh7z", "w_dl7z"],
                "what": "Sharper volatility and trend witness (accuracy idea 2, Dec 23): volatility measured from each hour's high-low range (Parkinson, Garman-Klass), how jumpy the volatility itself is, volatility against the options fear gauge, how clean a trend is (efficiency ratio) and how far price sits from its 7- and 30-day highs and lows"},
    "weather": {"cols": ["w_wx_8", "w_wx_24", "w_wx_72", "w_wx_t48", "w_wx_t8"],
                "what": "Weather witness (Dec 23): how much prices are expected to move over the next 8 hours, 1 day and 3 days (its forecast error is about a third lower than assuming the last week repeats), and how likely +2% then is before the stop. It says how much, never which way"},
    "recent":  {"cols": BRAIN_COLS, "recency_days": 180, "dedupe_h": 24, "min_rows": 8000,
                "what": "Recency-weighted brain (accuracy idea 6, Dec 23): the same measurements as the Arbiter's brain, trained with the newer part of its training years counting more (like every witness it trains up to a year before today) and with overlapping 48-hour samples thinned to one per coin per day"},
    "horizons": {"cols": BRAIN_COLS, "horizons": [12, 24, 48],
                "what": "Three-horizon brain (accuracy idea 7, Dec 23): the same measurements as the Arbiter's brain, trained separately on the 12-hour, 24-hour and 48-hour version of the '+2% before the stop' question and averaged"},
    "shock":   {"cols": ["w_shock1", "w_shock4", "w_shockN"], "what": "Shock witness: how unusual the market's last moves were (what usually follows a shock like this)"},
}
WAITING_INPUTS = {}     # witness -> why it gave no opinion this run (its columns are missing from the panel); a plain status, not an error
WAITING = {}            # (was: recorder / whales / news as a status line only; they are now real witnesses, see livew.py)
from . import livew as LW
WITNESSES.update({k: {"cols": v["cols"], "what": v["what"], "live": True} for k, v in LW.LIVE.items()})
CH.WITNESSES.update({k: v for k, v in WITNESSES.items()})
MODEL = lambda name: f"{C.DATA_DIR}/models/w_{name}.joblib"

# ── features (added to the panel; prefix w_ so the research engine and the existing families never see them) ─────────────
try:                                                   # evolved voters staged by the evolution engine (rm/evo): one witness each
    from .evo.stage import witness_entries as _evo_w
    WITNESSES.update(_evo_w())
except Exception: pass

def _daily_to_hourly(ts_hours, d_t, vals, lag_days=1):
    """a daily value for date d becomes usable from d + lag (no peeking); forward-filled across hours"""
    s = pd.Series(np.asarray(vals, float), index=np.asarray(d_t, np.int64) + lag_days * DAY).sort_index()
    s = s[~s.index.duplicated(keep="last")]
    return s.reindex(np.union1d(s.index, ts_hours)).ffill().reindex(ts_hours).values

class AvgModel:
    """several models of the same question (e.g. 12 h / 24 h / 48 h) as one: the average of their log-odds"""
    def __init__(self, models): self.models = list(models)
    def predict_proba(self, X):
        ps = [np.clip(m.predict_proba(X)[:, 1], 1e-3, 1 - 1e-3) for m in self.models]
        z = np.mean([np.log(p / (1 - p)) for p in ps], axis=0)
        p = 1.0 / (1.0 + np.exp(-z)); return np.column_stack([1 - p, p])

def _coin_groups(P):
    """row positions of each coin, oldest hour first"""
    c = P.coin.values; t = P.t.values; o = np.lexsort((t, c)); cs = c[o]
    cut = np.flatnonzero(cs[1:] != cs[:-1]) + 1
    return np.split(o, cut)

def coin_market_features(P):
    """accuracy idea 3: this coin against the market. Everything uses the panel's own columns, which already see hours <= t-1 only."""
    n = len(P); out = {k: np.full(n, np.nan, np.float32) for k in ("w_cm_beta", "w_cm_corr", "w_cm_res24", "w_cm_resz")}
    r1, b1 = P.r1.values.astype(float), P.btc_r1.values.astype(float)
    for ix in _coin_groups(P):
        x = pd.Series(r1[ix]); y = pd.Series(b1[ix]); x, y = x.where(y.notna()), y.where(x.notna()); R = lambda s: s.rolling(168, min_periods=72).mean()
        mx, my, mxy, mxx, myy = R(x), R(y), R(x * y), R(x * x), R(y * y)
        cov = mxy - mx * my; vy = (myy - my * my).replace(0, np.nan); vx = (mxx - mx * mx).replace(0, np.nan)
        beta = cov / vy; out["w_cm_beta"][ix] = beta.values; out["w_cm_corr"][ix] = (cov / np.sqrt(vx * vy)).values
        res = P.r24.values[ix] - beta.values * P.btc_r24.values[ix]
        out["w_cm_res24"][ix] = res; out["w_cm_resz"][ix] = res / (P.vol24.values[ix] * np.sqrt(24) + 1e-9)
    g = pd.DataFrame({"t": P.t.values, "r1": r1, "r24": P.r24.values, "r72": P.r72.values, "res": out["w_cm_res24"]})
    out["w_cm_rrank"] = g.groupby("t").res.rank(pct=True).astype("float32").values
    for c in ("r1", "r24", "r72"): out[f"w_cm_rel{c[1:]}"] = (g[c] - g.groupby("t")[c].transform("mean")).astype("float32").values
    out["w_cm_disp"] = g.groupby("t").r24.transform("std").astype("float32").values
    return out

def vol_trend_features(P, dvol=None):
    """accuracy idea 2: range-based volatility, vol-of-vol, volatility against the options fear gauge, trend efficiency, distance from highs / lows.
    The panel's _hi/_lo/_cl/px are the bar OF hour t, so every one is shifted one hour first: row t sees completed hours <= t-1 only."""
    n = len(P); names = ("w_pk24", "w_pk72", "w_gk24", "w_pkr", "w_vov", "w_vdv", "w_er24", "w_er72", "w_dh7", "w_dl7", "w_dh30", "w_dl30", "w_dh7z", "w_dl7z")
    if not all(c in P.columns for c in ("_hi", "_lo", "_cl", "px")): return {}
    out = {k: np.full(n, np.nan, np.float32) for k in names}
    dv = None if dvol is None and "dvol" not in P.columns else np.asarray(dvol if dvol is not None else P.dvol.values, float); L2 = 4 * np.log(2)
    for ix in _coin_groups(P):
        sh = lambda a: pd.Series(np.asarray(a, float)[ix]).shift(1)
        hi, lo, cl, op = sh(P._hi.values), sh(P._lo.values), sh(P._cl.values), sh(P.px.values)
        lhl = np.log(hi / lo).where(hi > lo); pk = lhl ** 2 / L2; gk = 0.5 * lhl ** 2 - (2 * np.log(2) - 1) * np.log(cl / op) ** 2
        pk24, pk72, pk168 = pk.rolling(24, min_periods=12).mean(), pk.rolling(72, min_periods=36).mean(), pk.rolling(168, min_periods=72).mean()
        out["w_pk24"][ix] = np.sqrt(pk24); out["w_pk72"][ix] = np.sqrt(pk72); out["w_gk24"][ix] = np.sqrt(gk.rolling(24, min_periods=12).mean().clip(lower=0))
        out["w_pkr"][ix] = np.sqrt(pk24 / pk168.replace(0, np.nan))
        sp = np.sqrt(pk); out["w_vov"][ix] = sp.rolling(72, min_periods=36).std() / sp.rolling(72, min_periods=36).mean().replace(0, np.nan)
        if dv is not None: out["w_vdv"][ix] = np.sqrt(pk24) * np.sqrt(8760) * 100 / pd.Series(dv[ix]).replace(0, np.nan)
        ad = cl.diff().abs()
        for k in (24, 72): out[f"w_er{k}"][ix] = (cl - cl.shift(k)).abs() / ad.rolling(k, min_periods=k // 2).sum().replace(0, np.nan)
        for nm, k in (("7", 168), ("30", 720)):
            dh = np.log(cl / hi.rolling(k, min_periods=k // 3).max()); dl = np.log(cl / lo.rolling(k, min_periods=k // 3).min())
            out[f"w_dh{nm}"][ix] = dh; out[f"w_dl{nm}"][ix] = dl
            if nm == "7":
                sc = (np.sqrt(pk24) * np.sqrt(168)).replace(0, np.nan); out["w_dh7z"][ix] = dh / sc; out["w_dl7z"][ix] = dl / sc
    return {k: np.where(np.isfinite(v), v, np.nan).astype("float32") for k, v in out.items()}

def panel_extras(P, log=print, dvol=None):
    out = {}; ts = np.sort(P.t.unique()); tP = P.t.values
    def put(name, hourly):                        # market-wide (same value for every coin at an hour)
        out[name] = pd.Series(hourly, index=ts).reindex(tP).astype("float32").values
    try:
        m = pd.read_parquet(f"{C.DATA_DIR}/raw/macro.parquet").sort_values("t").drop_duplicates("t")
        def chg(col, n, diff=False):
            x = m[["t", col]].dropna(); v = x[col].values
            r = (v[n:] - v[:-n]) if diff else (v[n:] / v[:-n] - 1); return x.t.values[n:], r
        for nm, (col, n, diff) in {"w_ndx1": ("ndx", 1, False), "w_ndx5": ("ndx", 5, False), "w_spx5": ("spx", 5, False), "w_vix5": ("vix", 5, True),
                                    "w_y10_5": ("us10y", 5, True), "w_dxy5": ("dxy", 5, False)}.items():
            if col in m: t_, r_ = chg(col, n, diff); put(nm, _daily_to_hourly(ts, t_, r_))
        if "vix" in m: x = m[["t", "vix"]].dropna(); put("w_vix", _daily_to_hourly(ts, x.t.values, x.vix.values))
    except Exception as e: log(f"   witness macro features skipped: {e}")
    try:
        from . import compass; compass.features(P, ts, put, log)
    except Exception as e: log(f"   compass features skipped: {e}")
    try:
        from . import stables; stables.features(P, ts, put, log)         # owner, Dec 8: richer stablecoin flow columns (w_f_*)
    except Exception as e: log(f"   stablecoin features skipped: {e}")
    try:
        o = pd.read_parquet(f"{C.DATA_DIR}/raw/onchain.parquet")
        for a in ("btc", "eth"):
            x = o[o.asset == a].sort_values("t"); net = (x.FlowInExNtv - x.FlowOutExNtv) / x.SplyExNtv
            z = (net - net.rolling(30, min_periods=10).mean()) / net.rolling(30, min_periods=10).std()
            put(f"w_{a}net", _daily_to_hourly(ts, x.t.values, z.values)); put(f"w_{a}sup7", _daily_to_hourly(ts, x.t.values, x.SplyExNtv.pct_change(7).values))
    except Exception as e: log(f"   witness on-chain features skipped: {e}")
    try:
        sec = P.coin.map(SECTOR_OF).fillna("other").values
        df = pd.DataFrame({"t": tP, "s": sec, "r24": P.r24.values, "r168": P.r168.values if "r168" in P else np.nan})
        mk = df.groupby("t").r24.transform("mean"); sm = df.groupby(["t", "s"]).r24.transform("mean")
        out["w_sec24"] = (sm - mk).astype("float32").values; out["w_insec"] = (df.r24 - sm).astype("float32").values
        out["w_sec168"] = (df.groupby(["t", "s"]).r168.transform("mean") - df.groupby("t").r168.transform("mean")).astype("float32").values
        g = df.groupby(["t", "s"]).r24.mean().groupby(level=0).rank(pct=True)
        out["w_secrank"] = pd.Series(g.values, index=g.index).reindex(pd.MultiIndex.from_arrays([tP, sec])).astype("float32").values
    except Exception as e: log(f"   witness sector features skipped: {e}")
    try:
        b = P.loc[P.coin.values == "BTC", ["t", "r1", "vol24"]].drop_duplicates("t").set_index("t").reindex(ts)
        put("w_shock1", (b.r1 / b.vol24.replace(0, np.nan)).values)
        r4 = b.r1.rolling(4, min_periods=4).sum(); put("w_shock4", (r4 / (b.vol24 * 2).replace(0, np.nan)).values)
        big = (np.abs(b.r1 / b.vol24.replace(0, np.nan)) > 3).astype(float); put("w_shockN", big.rolling(72, min_periods=1).sum().values)
    except Exception as e: log(f"   witness shock features skipped: {e}")
    try:
        from . import liq; out.update(liq.features(P, log))
    except Exception as e: log(f"   liquidation features skipped: {e}")
    try:
        from . import book; out.update(book.features(P, log))
    except Exception as e: log(f"   order-book features skipped: {e}")
    try:                                                       # spot-vs-perp CVD: market-wide divergence and this coin against it
        if "w_c_div24" in P:
            mk = P.groupby("t").w_c_div24.transform("mean")
            out["w_c_mkt"] = mk.astype("float32").values; out["w_c_rel"] = (P.w_c_div24 - mk).astype("float32").values
    except Exception as e: log(f"   cvd market columns skipped: {e}")
    try:
        from . import xoi; out.update(xoi.features(P, log))
    except Exception as e: log(f"   cross-exchange OI & funding features skipped: {e}")
    try: out.update(coin_market_features(P))
    except Exception as e: log(f"   coin-against-market features skipped: {e}")
    try: out.update(vol_trend_features(P, dvol))
    except Exception as e: log(f"   volatility / trend features skipped: {e}")
    try:
        from . import weather; out.update(weather.features(P, log, dvol))
    except Exception as e: log(f"   weather forecast skipped: {type(e).__name__}: {str(e)[:120]}")
    try: out.update(LW.features(P, log))                       # recorder / whales / news, from our own recordings
    except Exception as e: log(f"   live witness features skipped: {e}")
    try:
        from . import compass; out["p_mtrend"] = compass.trend_panel(P, out)      # the market's trend as a measurement (research rules can condition on it)
    except Exception as e: log(f"   trend column skipped: {e}")
    return out

# ── training (one witness per run, in the staggered training slot) ───────────────────────────────────────────────────────
def _load(name):
    import joblib
    try: return joblib.load(MODEL(name)) if os.path.exists(MODEL(name)) else None
    except Exception: return None

_MC = {}
def _cached(name):
    p = MODEL(name); mt = os.path.getmtime(p) if os.path.exists(p) else None
    if name not in _MC or _MC[name][0] != mt: _MC[name] = (mt, _load(name) if mt else None)
    return _MC[name][1]

def admit(m):
    """EXAM GATE: a witness enters the race only if, on at least one side, the Arbiter WITH it is not worse than without it on the
    validation year AND on the unseen final months. (Models trained before the final exam existed carry no 'holdLL' and keep racing
    until the next weekly retrain refits them.) Returns (admitted, reason)."""
    good, why = [], []
    for s, e in (m.get("exam") or {}).items():
        v_ok = e.get("valLL", 9) <= e.get("champValLL", 0) + 1e-4
        h_ok = ("holdLL" not in e) or e["holdLL"] <= e.get("champHoldLL", 0) + 1e-4
        if v_ok and h_ok: good.append(s)
        else: why.append(f"{s}: {'validation' if not v_ok else 'final months'} worse ({e.get('valLL') if not v_ok else e.get('holdLL')} vs {e.get('champValLL') if not v_ok else e.get('champHoldLL')})")
    return (bool(good) or not m.get("exam"), "; ".join(why) if not good else f"helps {', '.join(good)}")

def _recipe(name): return {k: WITNESSES[name][k] for k in ("recency_days", "dedupe_h", "horizons") if k in WITNESSES[name]}

def model(name, B):
    m = _cached(name)
    if m and not m.get("live") and (m.get("recipe") or {}) != _recipe(name): return None          # review Dec 23: a changed training recipe means a refit
    if m and not m.get("live") and m.get("exam") and not admit(m)[0]: return None          # failed its exams: not in the race
    return m if m and not m.get("failed") and B is not None and m.get("bundle") == B["trainedAt"] and m.get("want", m.get("cols")) == WITNESSES[name]["cols"] else None

def _tried(name, B):
    m = _cached(name)
    if m and not m.get("live") and (m.get("recipe") or {}) != _recipe(name): return False
    if m and m.get("live") and m.get("failed") and B is not None and m.get("bundle") == B["trainedAt"]:
        if "not in the panel" in (m.get("why") or ""): return False       # missing columns are a plumbing gap, not an exam result: retry on the next run
        try: return time.time() - time.mktime(time.strptime(m["fitAt"], "%Y-%m-%d %H:%M")) < LW.RETRY_DAYS * DAY   # a failed exam is retried with more data
        except Exception: return False
    return bool(m) and B is not None and m.get("bundle") == B["trainedAt"] and (m.get("want", m.get("cols")) == WITNESSES[name]["cols"] or (m.get("failed") and "want" not in m and name not in ("mood", "flows")))

def ready(B):
    return [n for n in WITNESSES if model(n, B) is not None]

def status(B, J=None):
    """what every witness is doing right now (for the dashboard)"""
    st = {}
    for n, w in WITNESSES.items():
        m = model(n, B)
        st[n] = {"what": w["what"], "state": "challenger (being scored live)" if m else "waiting to be trained", **({"exam": m.get("exam")} if m else {})}
        c_ = _cached(n)
        if not m and c_ and not w.get("live") and B is not None and c_.get("bundle") == B["trainedAt"] and c_.get("exam") and not admit(c_)[0]:
            st[n].update(state=f"failed its exams ({admit(c_)[1]}); retried automatically at the next weekly retrain, and the reason is passed to evolution", exam=c_.get("exam"), failed=True)
        if w.get("live") and not m:
            left = LW.warm_left(n); d = LW.days(n)
            if left > 0:
                st[n]["state"] = f"recording (day {d:.0f} of {LW.LIVE[n]['warm']}); trains and joins the race by itself around {time.strftime('%b %d', time.gmtime(time.time() + left * DAY))}"
            else:
                c = _cached(n)
                st[n]["state"] = (f"not admitted yet: {c.get('why')}; retries automatically every {LW.RETRY_DAYS} days with more data" if c and c.get("failed")
                                  else "warm-up done: training in the next run")
            st[n]["days"] = round(d, 1); st[n]["warm"] = LW.LIVE[n]["warm"]
        if n == "book" and not m:
            try:
                from . import book; bm = book._man(); nd = sum(len(v) for v in bm["done"].values())
                if not bm.get("complete"): st[n]["state"] = f"back-filling its history from Binance's archive ({nd:,} coin-days so far)"
            except Exception: pass
    for n, what in WAITING.items():
        st[n] = {"what": what, "state": f"recording; needs ~21 days of history ({_days(n):.0f} so far)"}
    return st

def _days(n):
    try:
        if n == "recorder": t = pd.read_parquet(f"{C.STATE_DIR}/collect/rec_depth.parquet", columns=["t"]).t
        elif n == "whales": t = pd.read_parquet(f"{C.STATE_DIR}/collect/hl_whales.parquet", columns=["t"]).t
        else:
            fs = [f for f in os.listdir(f"{C.STATE_DIR}/collect/news") if f.endswith(".jsonl.gz")]; return float(len(fs))
        return float((t.max() - t.min()) / DAY)
    except Exception: return 0.0

def train_set(J, D, spec):
    """idea 6: optional thinning of overlapping samples (one per coin per `dedupe_h` hours) and recency weights (half-life `recency_days`). Returns rows, weights (None = equal)."""
    if spec.get("dedupe_h"):                                    # one row per coin per dedupe_h hours, the kept hour staggered over the day (a fixed midnight would never see the other sessions)
        dh = int(spec["dedupe_h"]); step = 3; slots = max(1, dh // step)                  # rows live on a 3-hour grid
        code = np.searchsorted(np.unique(J.coin), J.coin[D]); hr = (J.t[D] // H); day = hr // dh
        D = D[(hr % dh) == step * ((day + code) % slots)]
    w = None
    if spec.get("recency_days") and len(D):
        t = J.t[D].astype(float); w = 0.5 ** ((t.max() - t) / (float(spec["recency_days"]) * DAY))
    return D, w

def fit(name, J, B, Hd, log=print):
    """the witness as one extra family (trained on the discovery years like the others), then the combiner refit on the validation
    year with it included. Its final exam is recorded next to the champion's."""
    from sklearn.ensemble import HistGradientBoostingClassifier as HGB
    from sklearn.linear_model import LogisticRegression
    from . import referee as RF
    cols = [c for c in WITNESSES[name]["cols"] if c in J.P.columns]
    if len(cols) < 2: return None
    t0 = time.time(); P = J.P; D = RF._rows(J, int(J.t.min()), J.val0); out = {"bundle": B["trainedAt"], "cols": cols, "recipe": _recipe(name), "sides": {}, "fitAt": time.strftime("%Y-%m-%d %H:%M", time.gmtime())}
    D = D[np.isfinite(RF._X(P, D, cols)).mean(1) >= 0.5]                    # only the years where this evidence existed
    D, wD = train_set(J, D, WITNESSES[name])
    if len(D) < WITNESSES[name].get("min_rows", 20000): log(f"   witness {name}: too little history ({len(D)} rows)"); return None
    fin = np.isfinite(RF._X(P, D, cols)).mean(0); cols = [c for c, f in zip(cols, fin) if f >= 0.05]     # a measurement that did not exist yet in the training years is left out
    if len(cols) < 2: return None
    out["cols"] = cols
    for name_s, sd in B["sides"].items():
        side = 1 if name_s == "long" else -1
        XD = RF._X(P, D, cols); ms = []
        for hz in (WITNESSES[name].get("horizons") or [RF.HORIZON]):          # idea 7: one model per horizon, averaged
            y, _ = RF.barrier(J, D, side, RF.TARGET, RF.stop_pct(J.dvol[D]), hz)
            ms.append(HGB(max_iter=150, learning_rate=0.05, max_leaf_nodes=15, min_samples_leaf=300, l2_regularization=1.0, early_stopping=False, random_state=0).fit(XD, y, sample_weight=wD))
        m = ms[0] if len(ms) == 1 else AvgModel(ms)
        hv = Hd["sides"][name_s]["V"]; Vr = _rows_of(J, hv["coin"], hv["t"]); ok = Vr >= 0
        wv = m.predict_proba(RF._X(P, Vr[ok], cols))[:, 1]
        Xc = np.column_stack([hv["lg"][ok], CH._lg(wv)])
        comb = LogisticRegression(C=0.5, max_iter=500).fit(Xc, hv["y"][ok])
        base_ll = _ll(hv["y"][ok], sd["comb"].predict_proba(hv["lg"][ok])[:, 1]); new_ll = _ll(hv["y"][ok], comb.predict_proba(Xc)[:, 1])
        out["sides"][name_s] = {"model": m, "comb": comb, "order": list(sd["order"]) + [f"w:{name}"], "valLL": round(new_ll, 4), "champValLL": round(base_ll, 4)}
        try:                                                    # FINAL EXAM on the newest months (never used for training or the combiner)
            X = RF._rows(J, J.hold0, J.t_end - RF.HORIZON * H, every=3); SX = RF.score(J, B, X)
            yx, _ = RF.barrier(J, X, side, RF.TARGET, RF.stop_pct(J.dvol[X]), RF.HORIZON)
            lgx = np.column_stack([CH._lg(np.asarray(SX[name_s]["fams"][f])) for f in sd["order"]])
            wx = m.predict_proba(RF._X(P, X, cols))[:, 1]
            out["sides"][name_s].update(holdLL=round(_ll(yx, comb.predict_proba(np.column_stack([lgx, CH._lg(wx)]))[:, 1]), 4),
                                        champHoldLL=round(_ll(yx, sd["comb"].predict_proba(lgx)[:, 1]), 4))
        except Exception as e: log(f"   witness {name}: final exam skipped ({e})")
    out["secs"] = round(time.time() - t0); out["exam"] = {n: {k: v[k] for k in ("valLL", "champValLL", "holdLL", "champHoldLL") if k in v} for n, v in out["sides"].items()}
    log(f"   witness {name}: trained in {out['secs']}s, validation log-loss {out['exam']}")
    return out

def _ll(y, p): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))

def _rows_of(J, coins, ts):
    idx = pd.MultiIndex.from_arrays([J.coin, J.t]); return idx.get_indexer(pd.MultiIndex.from_arrays([np.asarray(coins), np.asarray(ts)]))

MAX_PER_RUN = 3          # a brain retrain makes every witness untrained again; one per run queued them for days (shock waited 179h)

def maybe_fit(J, mem, log=print, time_left=1e9):
    """up to MAX_PER_RUN untrained witnesses per run (list order), as long as the run has time left"""
    from . import referee as RF
    import joblib
    B = RF.load(); Hd = CH.load_heads(B) if B else None
    if B is None or Hd is None or "V" not in next(iter(Hd["sides"].values())): return False
    t0 = time.time(); done = 0
    def save(n, m):
        os.makedirs(os.path.dirname(MODEL(n)), exist_ok=True)
        joblib.dump(m, MODEL(n) + ".tmp", compress=3); os.replace(MODEL(n) + ".tmp", MODEL(n)); _MC.pop(n, None)
    for n in WITNESSES:
        if done >= MAX_PER_RUN: break
        if _tried(n, B): continue
        left = time_left - (time.time() - t0)
        if WITNESSES[n].get("live"):
            if LW.warm_left(n) > 0: continue                                             # still recording its warm-up
            if left < 3 * 60: log("witnesses: postponed (not enough time this run)"); break
            m = LW.fit(n, J, B, mem.get("referee") or {}, log); m["want"] = list(WITNESSES[n]["cols"])
            save(n, m); done += 1
            continue
        if not any(c in J.P.columns for c in WITNESSES[n]["cols"]): continue        # its measurements are not in the panel yet (history still arriving)
        if left < 8 * 60: log("witnesses: postponed (not enough time this run)"); break
        m = fit(n, J, B, Hd, log)
        m = m or {"bundle": B["trainedAt"], "failed": True, "sides": {}}; m["want"] = list(WITNESSES[n]["cols"]); m["recipe"] = _recipe(n)
        save(n, m); done += 1
    return done > 0

def prob_rows(name, side, J, rows, fams, B, base=None):
    """the referee's odds WITH this witness, for candidate rows"""
    m = model(name, B)
    if not m or side not in m.get("sides", {}): return None
    if m.get("live"): return None if base is None else LW.prob_rows(m, side, J, rows, base)
    s = m["sides"][side]; from . import referee as RF
    miss = [c for c in m["cols"] if c not in J.P.columns]
    if miss:                                    # Dec 19: its trained inputs are not in this run's panel (e.g. an evolved voter's source column was not built): no opinion, waiting - never an error in the door
        WAITING_INPUTS[name] = f"waiting for its inputs ({len(miss)} missing, e.g. {miss[0]})"; return None
    WAITING_INPUTS.pop(name, None)
    wv = s["model"].predict_proba(RF._X(J.P, rows, m["cols"]))[:, 1]
    Xc = np.column_stack([CH._lg(np.asarray(fams[f])) for f in s["order"][:-1]] + [CH._lg(wv)])
    p = s["comb"].predict_proba(Xc)[:, 1]
    return p if base is None else LW.cap_odds(p, base)          # Dec 13: the same MAX_SHIFT cap as the live witnesses, so no witness's odds can move the Arbiter's by more than it
