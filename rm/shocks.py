"""SHOCK ALARM (owner, Dec 9, open item 1 = step 2). One combined alarm from five witnesses:
  liq     liquidation spike: Binance + Bybit + OKX from our own server's recorder, Coinalyze hourly as the longer history
  thin    order book thinning: money within 0.5% of the price (Binance, 73 coins), market-wide, vs its own recent normal
  gap     price gap: BTC's hourly move and its high-low range vs normal, plus how many coins jumped together (breadth)
  stable  stablecoin off $1: USDT and USDC against the US dollar (Kraken public hourly candles, free, no key)
  news    hack / exploit / withdrawal halt / insolvency / regulation-ban headlines (the news we already collect)

RECORD AND LEARN ONLY. Nothing here changes an exit, a size, or the live Arbiter's odds. It
  1. scores every hour on each witness against its own trailing 30-day normal (robust: median and spread, past hours only)
  2. learns each witness's bars from its own history: "watch" = rarer than 98% of hours, "alarm" = rarer than 99.5% (with floors)
  3. combines them: alarm = one witness at its alarm bar or two at watch; severe = two at alarm, or one alarm plus two watches
  4. records every alarm episode (a new alarm after 6 quiet hours) with what happened next: BTC and the market 1, 4 and 24 hours later,
     signed by the shock's direction (+ = the move continued, - = it bounced), and how big the move was vs a normal hour
  5. tests, per witness, whether exiting a trade that the shock hits would have saved money (24h continuation after a shock-hour
     slippage allowance, day-block bootstrap). A "helps exits" verdict only marks it as a CANDIDATE for an exit rule: that rule is
     then built, independently reviewed and queued for the owner's Approve. Until then exits are untouched.
  6. hands the full-data Arbiter (a shadow contestant, never the live one) its readings as the "shocks" voice, so it learns on
     unseen days whether shocks help its odds (no islands).
Time rule: a witness's reading for hour h (the bar h..h+1) is known only from h+1. News counts from the later of its publish hour
and the hour we fetched it."""
import os, re, json, glob, gzip, time
import numpy as np, pandas as pd
from . import config as C

H, DAY = 3600, 86400
KEEP = lambda name: f"{C.STATE_DIR}/collect/{name}"
CZ_H = lambda: f"{C.DATA_DIR}/raw/cz_liq_h.parquet"
WITNESSES = ("liq", "thin", "gap", "stable", "news")
NAMES = {"liq": "liquidation spike", "thin": "order book thinning", "gap": "price gap", "stable": "stablecoin off $1", "news": "hack / exploit / ban headlines"}
NORMAL_H = 720                 # 30 days of hours define "normal"
MIN_H = 168                    # at least a week of history before a witness scores anything
FLOOR = {"watch": 3.0, "alarm": 4.5}       # robust z floors: a bar is never below these even if history is calm
Q = {"watch": 0.98, "alarm": 0.995}
STABLE_BP = {"watch": 30.0, "alarm": 75.0}  # a stablecoin's distance from $1, basis points (fixed: $1 is the anchor, no learning needed)
BREADTH_ALARM = 0.25           # a quarter of all coins jumping > 4 of their normal hourly moves in one hour = alarm-level gap
QUIET_H = 6                    # a new episode needs 6 quiet hours before it
HORIZONS = (1, 4, 24)
SHOCK_SLIP = 0.001             # extra slippage allowance for an exit inside a shock hour (on top of the normal cost)
PROOF_N, PROOF_DAYS = 20, 15   # episodes and separate days needed before a verdict

STRONG = r"hack(?:ed|s|er|ers)?|exploit(?:ed|s)?|drain(?:ed|s)?|stolen|heist|(?:halt|halts|halted|suspend|suspends|suspended|pause|pauses|paused|freeze|freezes|froze) withdrawals|withdrawals? (?:halted|suspended|paused|frozen)|insolven\w*|bankrupt\w*|de-?peg\w*|rug ?pull"
WEAK = r"sues|sued|charges|charged|crackdown|bans?|banned|breach(?:ed)?|seiz(?:e|es|ed)"
RX_STRONG = re.compile(rf"\b(?:{STRONG})\b", re.I); RX_WEAK = re.compile(rf"\b(?:{WEAK})\b", re.I)
NEWS_TOPICS = ("crypto", "regulation")

# ── helpers ────────────────────────────────────────────────────────────────────────────────────────────────────────────────
def robust_z(x, n=NORMAL_H, min_n=MIN_H):
    """how unusual each hour is vs the previous n hours (median and median absolute deviation, PAST hours only)"""
    x = pd.Series(x, dtype=float); past = x.shift(1)
    med = past.rolling(n, min_periods=min_n).median()
    mad = (past - past.rolling(n, min_periods=min_n).median()).abs().rolling(n, min_periods=24).median()   # Dec 17: the deviations only exist from hour min_n, so asking min_n of THEM again doubled the warm-up (thin needed ~360 h, not 168)
    return (x - med) / (1.4826 * mad).clip(lower=1e-9)

def _grid(series_list):
    ts = [s.index for s in series_list if s is not None and len(s)]
    if not ts: return pd.Index([], dtype="int64")
    lo = min(int(i.min()) for i in ts); hi = max(int(i.max()) for i in ts)
    return pd.Index(np.arange(lo // H * H, hi // H * H + H, H), dtype="int64")

def _read(path, cols=None):
    try: return pd.read_parquet(path, columns=cols) if os.path.exists(path) else None
    except Exception: return None

# ── the five witnesses (each: a Series indexed by bar hour h) ────────────────────────────────────────────────────────────
def liq_score(rec=None, rec_x=None, cz=None):
    """per source: robust z of log(total liquidations that hour); the witness = the mean over the sources that reported that hour.
    Also returns the lean (long minus short, -1..1): long liquidations dominating = price was forced DOWN."""
    src = {}; lean = []
    if rec is not None and len(rec):
        g = rec.groupby("t")[["liqL", "liqS"]].sum(); src["binance"] = g; lean.append(g)
    if rec_x is not None and len(rec_x):
        for v, d in rec_x.groupby("venue"):
            g = d.groupby("t")[["liqL", "liqS"]].sum(); src[str(v)] = g; lean.append(g)
    if cz is not None and len(cz):
        g = cz.groupby("t")[["l", "s"]].sum().rename(columns={"l": "liqL", "s": "liqS"}); src["coinalyze"] = g
        if not lean: lean.append(g)
    if not src: return None, None, {}
    grid = _grid([g for g in src.values()])
    Z = {}
    for k, g in src.items():
        tot = (g.liqL + g.liqS).reindex(grid)                                  # a missing hour stays missing (never 0)
        Z[k] = robust_z(np.log1p(tot)).set_axis(grid)
    Z = pd.DataFrame(Z); score = Z.mean(axis=1, skipna=True)
    LL = sum(g.liqL.reindex(grid).fillna(0) for g in lean); SS = sum(g.liqS.reindex(grid).fillna(0) for g in lean)
    lean_ = ((LL - SS) / (LL + SS).replace(0, np.nan)).reindex(grid)
    return score, lean_, {k: int(Z[k].notna().sum()) for k in Z}

def thin_score(depth):
    """market-wide thinning: per coin, log(money within 0.5% / its own 7-day median), the median over coins, then its robust z, sign
    flipped so a THINNER book scores higher. Only 'covered' hours count (the book really reached 0.5%)."""
    if depth is None or not len(depth) or "d05c" not in depth: return None
    d = depth[["coin", "t", "d05c"]].dropna(); d = d[d.d05c > 0]
    if not len(d): return None
    W = d.pivot_table(index="t", columns="coin", values="d05c", aggfunc="mean"); grid = _grid([W]); W = W.reindex(grid)
    rel = np.log(W / W.shift(1).rolling(168, min_periods=24).median())
    m = rel.median(axis=1, skipna=True).where(rel.notna().sum(axis=1) >= 5)
    return -robust_z(m.values).set_axis(grid)

def gap_score(P):
    """BTC: the larger of |hourly move| and the high-low range, each vs normal (robust z); breadth = share of coins moving more than 4x
    their own normal hourly move in the same hour. Returns (score, direction, breadth, btc_close, sd1)."""
    if P is None or not len(P) or "_cl" not in P: return (None,) * 5
    b = P.loc[P.coin.values == "BTC", ["t", "_cl", "_hi", "_lo"]].drop_duplicates("t").set_index("t").sort_index()
    if len(b) < MIN_H: return (None,) * 5
    grid = pd.Index(np.arange(int(b.index.min()), int(b.index.max()) + H, H), dtype="int64"); b = b.reindex(grid)
    r = np.log(b._cl / b._cl.shift(1)); rng_ = np.log(b._hi / b._lo)
    zr = robust_z(r.abs().values).set_axis(grid); zw = robust_z(np.log(rng_.clip(lower=1e-6)).values).set_axis(grid)
    score = pd.concat([zr, zw], axis=1).max(axis=1, skipna=True)
    sd1 = (1.4826 * r.shift(1).abs().rolling(NORMAL_H, min_periods=MIN_H).median()).clip(lower=1e-5)     # ~ the normal hourly move (past hours)
    try:
        cut = int(grid[-1]) - 400 * DAY                                         # breadth over the last ~400 days is enough (time budget)
        X = P.loc[P.t.values >= cut, ["t", "coin", "_cl"]].pivot_table(index="t", columns="coin", values="_cl", aggfunc="last").reindex(grid[grid >= cut])
        R = np.log(X / X.shift(1)); s = R.abs().shift(1).rolling(NORMAL_H, min_periods=MIN_H).median() * 1.4826
        jump = (R.abs() > 4 * s.clip(lower=1e-5)) & R.notna() & s.notna()
        breadth = (jump.sum(axis=1) / R.notna().sum(axis=1).replace(0, np.nan)).reindex(grid)
    except Exception: breadth = pd.Series(np.nan, index=grid)
    return score, np.sign(r).fillna(0), breadth, b._cl, sd1

def stable_score(px):
    """basis points from $1 of the WORSE of USDT and USDC at that hour's close (Kraken hourly candles)"""
    if px is None or not len(px): return None
    px = px.copy(); px["dev"] = (px.c.astype(float) - 1).abs() * 1e4
    s = px.groupby("t").dev.max(); grid = _grid([s]); return s.reindex(grid)

def news_hits(news_dir=None, t_min=None):
    """shock headlines from the stored news (crypto + regulation topics): one row per distinct headline, at the hour it became KNOWN
    (the later of its publish hour and the hour we fetched it); strong words weigh 2, weak words 1. Old items (> 6h stale at fetch) skipped."""
    news_dir = news_dir or KEEP("news"); rows = []; seen = set()
    for f in sorted(glob.glob(os.path.join(news_dir, "*.jsonl.gz"))):
        if t_min is not None:
            try:
                if pd.Timestamp(os.path.basename(f)[:10]).timestamp() < t_min - DAY: continue
            except Exception: pass
        try:
            with gzip.open(f, "rt") as fh:
                for line in fh:
                    try: x = json.loads(line)
                    except Exception: continue
                    if x.get("topic") not in NEWS_TOPICS: continue
                    title = (x.get("title") or "").strip(); fetched = int(x.get("t") or 0); pub = x.get("pub")
                    if not title or not fetched: continue
                    w = 2 if RX_STRONG.search(title) else (1 if RX_WEAK.search(title) else 0)
                    if not w: continue
                    if pub and fetched - int(pub) > 6 * H: continue                    # an old story re-surfacing is not a shock
                    key = re.sub(r"\s+-\s+[^-]+$", "", title.lower())[:80]          # same story from another outlet: counted once per hour
                    h = max(int(pub or fetched) // H * H, fetched // H * H)
                    if (key, h) in seen: continue
                    seen.add((key, h)); rows.append((h, w, title[:140]))
        except Exception: continue
    return pd.DataFrame(rows, columns=["t", "w", "title"])

def news_score(hits, grid_end=None):
    """weighted headline count over the last 3 hours vs its trailing 30-day normal (Poisson-style: (count - mean) / sqrt(mean))"""
    if hits is None or not len(hits): return None
    s = hits.groupby("t").w.sum(); end = max(int(s.index.max()), int(grid_end or 0))
    grid = pd.Index(np.arange(int(s.index.min()) // H * H, end // H * H + H, H), dtype="int64")
    c3 = s.reindex(grid).fillna(0).rolling(3, min_periods=1).sum()
    mu = c3.shift(1).rolling(NORMAL_H, min_periods=MIN_H).mean()
    return ((c3 - mu) / np.sqrt(mu.clip(lower=0.25))).set_axis(grid)

# ── stablecoin prices (collector) ────────────────────────────────────────────────────────────────────────────────────────
KRAKEN = {"usdt": "USDTZUSD", "usdc": "USDCUSD"}
def collect_stable_px(log=print, get=None):
    """Kraken public OHLC (free, no key, last 720 hours each call) -> state/collect/stable_px.parquet (t, a, h, l, c), merged."""
    import requests
    get = get or (lambda url, params: requests.get(url, params=params, timeout=20).json())
    rows, errs = [], []
    for a, pair in KRAKEN.items():
        try:
            j = get("https://api.kraken.com/0/public/OHLC", {"pair": pair, "interval": 60})
            if j.get("error"): errs.append(f"{a}: {j['error'][:1]}"); continue
            res = j.get("result") or {}; k = next((k for k in res if k != "last"), None)
            for x in (res.get(k) or []):
                if int(x[0]) + H <= time.time(): rows.append((int(x[0]), a, float(x[2]), float(x[3]), float(x[4])))     # the still-open hour is skipped
        except Exception as e: errs.append(f"{a}: {str(e)[:60]}")
    path = KEEP("stable_px.parquet"); n = 0
    if rows:
        new = pd.DataFrame(rows, columns=["t", "a", "h", "l", "c"])
        old = _read(path)
        if old is not None: new = pd.concat([old, new])
        new = new.drop_duplicates(["a", "t"], keep="last").sort_values(["a", "t"]).reset_index(drop=True)
        os.makedirs(os.path.dirname(path), exist_ok=True); new.to_parquet(path + ".tmp", index=False); os.replace(path + ".tmp", path); n = len(new)
    out = {"rows": n, **({"errors": errs} if errs else {})}
    log(f"   stablecoin prices: {out}"); return out

# ── combine ──────────────────────────────────────────────────────────────────────────────────────────────────────────────
def learn_bars(S):
    """per witness: watch / alarm bars = its own 98% / 99.5% rarest hours, never below the floors. Stablecoin bars are fixed in bp."""
    bars = {}
    for k in S.columns:
        if k == "stable": bars[k] = dict(STABLE_BP); continue
        x = S[k].dropna()
        if len(x) < MIN_H: bars[k] = {"watch": None, "alarm": None, "hours": int(len(x))}; continue
        bars[k] = {"watch": round(max(FLOOR["watch"], float(x.quantile(Q["watch"]))), 2), "alarm": round(max(FLOOR["alarm"], float(x.quantile(Q["alarm"]))), 2), "hours": int(len(x))}
    return bars

def levels(S, bars, breadth=None):
    """per witness 0 / 1 (watch) / 2 (alarm); combined 0 quiet, 1 watch, 2 alarm, 3 severe"""
    Lv = pd.DataFrame(0, index=S.index, columns=S.columns, dtype=np.int8)
    for k in S.columns:
        b = bars.get(k) or {}
        if b.get("watch") is None: continue
        x = S[k]; Lv[k] = np.where(x >= b["alarm"], 2, np.where(x >= b["watch"], 1, 0)).astype(np.int8)
    if breadth is not None and "gap" in Lv: Lv.loc[(breadth.reindex(S.index) >= BREADTH_ALARM).values, "gap"] = 2
    na = (Lv == 2).sum(axis=1); nw = (Lv == 1).sum(axis=1)
    comb = np.where((na >= 2) | ((na >= 1) & (nw >= 2)), 3, np.where((na >= 1) | (nw >= 2), 2, np.where(nw >= 1, 1, 0)))
    return Lv, pd.Series(comb.astype(np.int8), index=S.index)

def _rank(k, lvl, score, bars):
    """which witness leads an episode: its level first, then its score as a share of its OWN alarm bar (the witnesses use different
    scales: a price gap's alarm bar is ~11, a liquidation spike's 4.5, a stablecoin's 75 bp; raw scores are not comparable)"""
    b = ((bars or {}).get(k) or {}).get("alarm") or 1.0
    return (lvl, (score / b) if np.isfinite(score) else 0.0)

def episodes(comb, Lv, S, direction, bars=None):
    """a new episode = an alarm (or severe) hour with no alarm in the 6 hours before; its kinds = the witnesses at watch or above"""
    a = (comb >= 2).values; out = []; last = -10 ** 9
    for i in np.flatnonzero(a):
        h = int(comb.index[i])
        if h - last > QUIET_H * H:
            row = Lv.iloc[i]; kinds = [k for k in Lv.columns if row[k] >= 1]
            main = max(kinds, key=lambda k: _rank(k, row[k], S[k].iloc[i], bars)) if kinds else "combo"
            out.append({"h": h, "known": h + H, "level": int(comb.iloc[i]), "kinds": ",".join(kinds), "main": main,
                        "dir": int(direction.iloc[i]) if np.isfinite(direction.iloc[i]) else 0,
                        **{f"s_{k}": (round(float(S[k].iloc[i]), 2) if np.isfinite(S[k].iloc[i]) else None) for k in S.columns}})
        last = h
    return pd.DataFrame(out)

def outcomes(E, btc_close, mkt_close, sd1):
    """what happened next, from the close of the shock hour (the first price we could have acted on): signed by the shock's direction
    (+ continued, - bounced); size = |move| / normal move for that many hours"""
    if E is None or not len(E): return E
    E = E.copy()
    for k in HORIZONS:
        c0 = btc_close.reindex(E.h.values).values; c1 = btc_close.reindex(E.h.values + k * H).values
        m0 = mkt_close.reindex(E.h.values).values if mkt_close is not None else np.full(len(E), np.nan)
        m1 = mkt_close.reindex(E.h.values + k * H).values if mkt_close is not None else np.full(len(E), np.nan)
        r = np.log(c1 / c0); rm = np.log(m1 / m0); d = E["dir"].replace(0, np.nan).values
        E[f"cont{k}"] = np.round(d * r, 5); E[f"mcont{k}"] = np.round(d * rm, 5)
        E[f"size{k}"] = np.round(np.abs(r) / (sd1.reindex(E.h.values).values * np.sqrt(k)), 2)
    return E

def _boot_lo_hi(vals, days, n=2000, seed=7):
    """day-block bootstrap of the mean: 2.5% and 97.5% bounds"""
    rng = np.random.default_rng(seed); ud = np.unique(days); by = {d: vals[days == d] for d in ud}; ms = []
    for _ in range(n):
        pick = rng.choice(ud, len(ud)); x = np.concatenate([by[d] for d in pick]); ms.append(x.mean())
    return float(np.percentile(ms, 2.5)), float(np.percentile(ms, 97.5))

def study(E, fee=None):
    """per witness (as the main one) and for all: is exiting a trade the shock hits worth it? saving = 24h continuation - slippage"""
    fee = C.FEE if fee is None else fee
    out = {}
    if E is None or not len(E): return out
    groups = {"all": E}; groups.update({k: E[E.main == k] for k in WITNESSES})
    for name, g in groups.items():
        g = g[np.isfinite(g.get("cont24", pd.Series(dtype=float)).astype(float)) & (g["dir"] != 0)] if len(g) else g
        n = int(len(g)); days = (g.h.values // DAY) if n else np.array([]); nd = int(len(np.unique(days)))
        rec = {"n": n, "days": nd, "live": int(g.get("live", pd.Series(dtype=bool)).fillna(False).astype(bool).sum()) if n else 0}
        if n:
            for k in HORIZONS: rec[f"cont{k}"] = round(float(np.nanmean(g[f"cont{k}"])) * 100, 3); rec[f"size{k}"] = round(float(np.nanmean(g[f"size{k}"])), 2)
            rec["bounce24"] = round(float((g.cont24 < 0).mean()), 2)
        if n >= PROOF_N and nd >= PROOF_DAYS:
            save = g.cont24.values.astype(float) - SHOCK_SLIP
            lo, hi = _boot_lo_hi(save, days); rec["saveLo"], rec["saveHi"] = round(lo * 100, 3), round(hi * 100, 3)
            rec["verdict"] = ("helps exits (candidate: an exit rule would be built, reviewed and sent to you for Approve)" if lo > 0 else
                              "shocks usually bounce: exiting would cost money (step 3 studies trading the bounce)" if hi < 0 else "no clear edge yet")
        else: rec["verdict"] = f"learning ({n}/{PROOF_N} episodes, {nd}/{PROOF_DAYS} separate days)"
        out[name] = rec
    return out

# ── the hourly step ──────────────────────────────────────────────────────────────────────────────────────────────────────
def compute(P=None, rec=None, rec_x=None, cz=None, depth=None, stable_px=None, hits=None, now=None):
    """all witness scores on one hourly grid + direction + BTC / market closes. Pure function (tests feed it directly).
    With `now`, only bars that are complete (h + 1h <= now) are kept: a half-finished hour never scores."""
    liq, lean, liq_src = liq_score(rec, rec_x, cz)
    thin = thin_score(depth)
    gap, gdir, breadth, btc_close, sd1 = gap_score(P)
    stab = stable_score(stable_px)
    end = int(btc_close.index.max()) if btc_close is not None else None
    news = news_score(hits, grid_end=end)
    parts = {"liq": liq, "thin": thin, "gap": gap, "stable": stab, "news": news}
    have = [s for s in parts.values() if s is not None and len(s)]
    if not have: return None
    grid = _grid(have)
    if now is not None: grid = grid[grid + H <= int(now)]
    if not len(grid): return None
    S = pd.DataFrame({k: (s.reindex(grid) if s is not None else np.nan) for k, s in parts.items()}, index=grid).astype(float)
    direction = gdir.reindex(grid).fillna(0) if gdir is not None else pd.Series(0.0, index=grid)
    if lean is not None:                                                       # no price direction known that hour: the liquidation lean decides
        ld = -np.sign(lean.reindex(grid)).fillna(0); direction = direction.where(direction != 0, ld)
    mkt = None
    if P is not None and len(P) and "_cl" in P:
        try:
            cut = int(grid[0]); X = P.loc[P.t.values >= cut, ["t", "coin", "_cl"]].pivot_table(index="t", columns="coin", values="_cl", aggfunc="last")
            R = np.log(X / X.shift(1)).mean(axis=1, skipna=True).fillna(0); mkt = np.exp(R.cumsum())
        except Exception: mkt = None
    return {"S": S, "dir": direction, "breadth": breadth, "btc": btc_close, "mkt": mkt, "sd1": sd1 if sd1 is not None else pd.Series(dtype=float), "liqSources": liq_src}

def _merge_episodes(old, new, now_h):
    """the record keeps each episode as first seen (scores, level, kinds); only its outcomes are filled in later. 'live' = it was
    detected by a live run within 3 hours of happening (the honest record), not found later in history."""
    if new is None or not len(new): return old
    new = new.copy(); new["live"] = (now_h - new.h.values) <= 3 * H; new["seenAt"] = int(now_h)
    if old is None or not len(old): return new.reset_index(drop=True)
    keep = old.set_index("h"); fresh = new.set_index("h")
    oc = [c for c in fresh.columns if c.startswith(("cont", "mcont", "size"))]
    both = keep.index.intersection(fresh.index)
    for c in oc:
        if c not in keep: keep[c] = np.nan
        keep.loc[both, c] = keep.loc[both, c].where(keep.loc[both, c].notna(), fresh.loc[both, c])
    add = fresh.loc[fresh.index.difference(keep.index)]
    if len(add) and len(keep):                                                # the same shock found again at a slightly different start hour
        ko = np.sort(keep.index.values.astype(np.int64)); j = np.searchsorted(ko, add.index.values.astype(np.int64))
        near = np.zeros(len(add), bool)
        for o in (j - 1, j):
            oo = np.clip(o, 0, len(ko) - 1); near |= (o >= 0) & (o < len(ko)) & (np.abs(ko[oo] - add.index.values) <= QUIET_H * H)
        add = add[~near]
    return pd.concat([keep, add]).sort_index().reset_index()

def _fill_outcomes(E, R):
    """outcomes are pure price arithmetic: recomputed for every stored episode, a value already recorded is kept"""
    oc = [c for c in E.columns if c.startswith(("cont", "mcont", "size"))]
    F = outcomes(E.drop(columns=oc), R["btc"], R["mkt"], R["sd1"])
    for c in [c for c in F.columns if c.startswith(("cont", "mcont", "size"))]:
        E[c] = E[c].where(E[c].notna(), F[c]) if c in E else F[c]
    return E

def _relabel_main(E, bars):
    """Dec 9 fix: stored episodes were led by the witness with the biggest RAW score, so price gaps (a bigger scale) always won.
    Re-rank every stored episode by each witness's score as a share of its own alarm bar. Only the label changes; scores and outcomes stay."""
    if E is None or not len(E) or "kinds" not in E: return E
    def lead(row):
        ks = [k for k in str(row.get("kinds") or "").split(",") if k]
        if not ks: return row.get("main")
        def lv(k):
            x = row.get(f"s_{k}"); b = (bars or {}).get(k) or {}
            if x is None or not np.isfinite(x) or b.get("watch") is None: return 0, np.nan
            return (2 if x >= b["alarm"] else 1 if x >= b["watch"] else 0), float(x)
        return max(ks, key=lambda k: _rank(k, *lv(k), bars))
    E = E.copy(); E["main"] = E.apply(lead, axis=1); return E

def record(R, mem, now, log=print, path=None):
    """score, learn bars, record episodes and outcomes, study, store the readings in mem['shocks']. Changes nothing that trades."""
    t0 = time.time(); path = path or KEEP("shock_episodes.parquet")
    S = R["S"]; bars = learn_bars(S); Lv, comb = levels(S, bars, R["breadth"])
    E = outcomes(episodes(comb, Lv, S, R["dir"], bars), R["btc"], R["mkt"], R["sd1"])
    allE = _merge_episodes(_read(path), E, now // H * H)
    if allE is not None and len(allE):
        allE = _fill_outcomes(allE, R); allE = _relabel_main(allE, bars)
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True); allE.to_parquet(path + ".tmp", index=False); os.replace(path + ".tmp", path)
    st = study(allE)
    i = len(S) - 1
    now_read = {"hour": int(S.index[i]), "level": int(comb.iloc[i]), "breadth": (round(float(R["breadth"].reindex(S.index).iloc[i]), 3) if R["breadth"] is not None and np.isfinite(R["breadth"].reindex(S.index).iloc[i]) else None),
                "witnesses": {k: {"score": (round(float(S[k].iloc[i]), 2) if np.isfinite(S[k].iloc[i]) else None), "level": int(Lv[k].iloc[i])} for k in S.columns}}
    fresh = {k: (int(S[k].dropna().index.max()) if S[k].notna().any() else None) for k in S.columns}
    rec_ = []
    if allE is not None and len(allE):
        for _, e in allE.sort_values("h").tail(15).iloc[::-1].iterrows():
            rec_.append({k: (None if (isinstance(v, float) and not np.isfinite(v)) else (v.item() if hasattr(v, "item") else v)) for k, v in e.items()
                         if k in ("h", "level", "kinds", "main", "dir", "live", "cont1", "cont4", "cont24", "size4")})
    mem["shocks"] = {"at": int(now), "status": "learning: records and learns only; changes no exits, sizes or odds",
                     "now": now_read, "bars": bars, "fresh": fresh, "liqSources": R["liqSources"], "study": st, "recent": rec_,
                     "last72": [int(x) for x in comb.iloc[-72:].values], "episodes": int(len(allE)) if allE is not None else 0,
                     "secs": round(time.time() - t0, 1), "names": NAMES}
    log(f"   shock alarm: now {['quiet', 'watch', 'alarm', 'severe'][now_read['level']]}; {mem['shocks']['episodes']} episodes on record; "
        f"all: {st.get('all', {}).get('verdict', '-')}")
    return mem["shocks"], (S, Lv, comb)

def add_features(P, S, comb, dirn=None):
    """the 'shocks' voice for the full-data Arbiter (shadow only): row t sees the readings of bar t-1 (known at t), market-wide.
    sh_<witness> = score, sh_level = combined level, sh_since = hours since the last alarm (capped at 72)."""
    known = S.index.values + H; cols = {f"sh_{k}": S[k].values.astype(np.float32) for k in S.columns}
    cols["sh_level"] = comb.values.astype(np.float32)
    a = comb.values >= 2; idx = np.arange(len(a)); lastA = np.maximum.accumulate(np.where(a, idx, -10 ** 9))
    cols["sh_since"] = np.clip(np.where(lastA >= 0, idx - lastA, 72), 0, 72).astype(np.float32)
    if dirn is not None:                                                       # Dec 9 (step 3): which way the latest alarm pushed (+1 up, -1 down; 0 = none in 72 h)
        dv = dirn.reindex(S.index).fillna(0).values; dl = dv[np.clip(lastA, 0, None)]
        cols["sh_dir"] = np.where((lastA >= 0) & (cols["sh_since"] < 72), dl, 0).astype(np.float32)
    pos = pd.Index(known).get_indexer(P.t.values); ok = pos >= 0; out = []
    for k, v in cols.items():
        x = np.full(len(P), np.nan, np.float32); x[ok] = v[pos[ok]]; P[k] = x; out.append(k)
    return out

def run(J, mem, log=print, now=None):
    """the hourly step: one computation, used for the record and for the shadow voice. Returns the sh_* columns added to J.P."""
    now = int(now or time.time()); P = J.P
    R = compute(P, _read(KEEP("rec_liq.parquet")), _read(KEEP("rec_liq_x.parquet")), _read(CZ_H()), _read(KEEP("rec_depth.parquet"), ["coin", "t", "d05c"]),
                _read(KEEP("stable_px.parquet")), news_hits(t_min=now - 120 * DAY), now=now)
    if R is None: mem["shocks"] = {"at": now, "status": "waiting for data"}; return []
    _, (S, Lv, comb) = record(R, mem, now, log=log)
    try:                                                                       # step 3: what each kind of alarm usually leads to (learning only)
        from . import aftershock
        aftershock.update(_read(KEEP("shock_episodes.parquet")), R["btc"], mem, log=log, now=now)
    except Exception as e: log(f"   after-shock study skipped: {str(e)[:120]}")
    return add_features(P, S, comb, R["dir"])
