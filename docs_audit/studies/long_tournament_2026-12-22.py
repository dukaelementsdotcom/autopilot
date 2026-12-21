"""LONG-EDGE TOURNAMENT (owner Dec 21, run Dec 22 2026). Archive test only: nothing live is touched.

WRITTEN BEFORE ANY RESULT WAS LOOKED AT (one DATA fix was made after run 1: the spot-bar timestamp unit from 2025 on, which had emptied the spot ideas' 2025+ data; no rule, setting or pass bar was changed; run 1's log is kept next to the results).

DATA   Binance USD-M futures 1-hour bars, 8-hour funding, spot 1-hour bars, 5-minute 'metrics' (open interest, crowd and top-trader long/short
       ratios), Coinbase BTC-USD hourly, DefiLlama stablecoin supply: 24 liquid coins, Oct 2022 - Nov 2026 (free: data.binance.vision etc.).
SPLIT  OLDER months (settings are PICKED here) = entries 2023-01-01 .. 2024-09-30 (recovery + the 2023-24 rise).
       UNSEEN months (judged ONCE) = entries 2024-10-01 .. 2026-11-27 (the Oct 2024-Jan 2025 and mid-2025 rising markets, then the long fall).
TRADE  LONG at the open of the decision hour (features use bars before it only), one trade per coin per 24 h, 0.25% round-trip costs
       PLUS the funding really paid while holding. Within one bar a stop counts before a target (conservative).
EXITS  LONG-STYLE (judged): small stop S = clip(1.0 x daily-move estimate, 1%, 3%); X1 = trail 2S behind the highest high, X2 = trail 3S, X3 = target 3S;
       longest hold 72 h (168 h for the weekly rotation). The pick chooses one of the three per idea on the OLDER months.
       BLITZ'S CURRENT EXITS (reference only, not a way to pass): +1.125% target, stop clip(1.25 x daily move, 1.5%, 4%), session time limit.
       Blitz size (30% margin, 20x) and all short exits are not touched by this study.
PICK   per idea: setting x filter {none, BTC above its 50-day average, + coin above its own 50-day} x exit; the best mean per trade on the OLDER months
       (needs >= 60 trades on >= 30 days; else >= 20 trades). Then that ONE configuration is judged on the UNSEEN months.
PASS RULE (all four):
  1  mean profit per trade after costs > 0 on the unseen months
  2  day-block bootstrap (resample whole entry days, 5000 draws): one-sided p-value of 'mean <= 0', HOLM-corrected over the number of ideas tested
     (12), must be <= 0.05  (the plain 5% low bound is printed too)
  3  positive in at least 3 of 4 equal-length unseen periods
  4  at least 30 separate entry days
Winners are reported BY MARKET STATE at entry (BTC 7-day move > +2% rising / < -2% falling / else sideways; rising split calm / wild by 24h volatility
vs its 30-day median x1.3) and checked for overlap (same coin on the same day; correlation of daily results).
Also printed for the reader (NOT part of the pass rule): the same picked entries with Blitz's exits, and a 'just ride the bull' baseline (every coin every
day under the same filter and exit)."""
import sys, os, json, math, time, numpy as np, pandas as pd
from numba import njit
D = sys.argv[1]; OUT = sys.argv[2] if len(sys.argv) > 2 else "."
sys.path.insert(0, os.environ.get("REPO", "/home/claude/autopilot"))
from rm.longs import orb_signal
COINS = "BTC ETH SOL XRP BNB ADA DOGE AVAX LINK LTC DOT BCH TRX UNI ATOM NEAR FIL ETC AAVE ARB OP SUI APT INJ".split()
NC = len(COINS); H = 3600
T0 = int(pd.Timestamp("2022-10-01", tz="UTC").timestamp()); T1 = int(pd.Timestamp("2026-12-01", tz="UTC").timestamp()); NH = (T1 - T0) // H
hr = lambda s: (int(pd.Timestamp(s, tz="UTC").timestamp()) - T0) // H
PICK_LO, PICK_HI, UNS_LO, UNS_HI = hr("2023-01-01"), hr("2024-10-01"), hr("2024-10-01"), hr("2026-11-27")
FEE = 0.0025; NIDEAS = 12; B = 5000; rng = np.random.default_rng(11)
t00 = time.time()
def say(*a):
    print(f"[{time.time() - t00:5.0f}s]", *a, flush=True)

# ---------- load ----------
def load_series(kind, c, months, ncol):
    parts = []
    for p in months:
        f = f"{D}/{kind}_{c}_{p}.npy"
        if os.path.exists(f):
            a = np.load(f)
            if a.ndim == 2 and a.shape[0] and a.shape[1] == ncol: parts.append(a)
    return np.vstack(parts) if parts else np.zeros((0, ncol))
months = [f"{y}-{m:02d}" for y in range(2022, 2027) for m in range(1, 13) if (2022, 10) <= (y, m) <= (2026, 11)]
O = np.full((NC, NH), np.nan); Hh = O.copy(); Ll = O.copy(); C = O.copy(); V = O.copy(); TB = O.copy(); SC = O.copy(); SV = O.copy(); STB = O.copy(); FR = np.zeros((NC, NH))
OI = O.copy(); TOP = O.copy(); GLOB = O.copy()
for ci, c in enumerate(COINS):
    a = load_series("k", c, months, 7)
    ix = ((a[:, 0] - T0) // H).astype(int); ok = (ix >= 0) & (ix < NH); a, ix = a[ok], ix[ok]
    O[ci, ix], Hh[ci, ix], Ll[ci, ix], C[ci, ix], V[ci, ix], TB[ci, ix] = a[:, 1], a[:, 2], a[:, 3], a[:, 4], a[:, 5], a[:, 6]
    a = load_series("s", c, months, 7); a[:, 0] = np.where(a[:, 0] > 1e11, a[:, 0] / 1000, a[:, 0])     # Binance SPOT files switched to microseconds from 2025-01 (found in run 1: spot ideas had no 2025+ data)
    ix = ((a[:, 0] - T0) // H).astype(int); ok = (ix >= 0) & (ix < NH); a, ix = a[ok], ix[ok]
    SC[ci, ix], SV[ci, ix], STB[ci, ix] = a[:, 4], a[:, 5], a[:, 6]
    a = load_series("f", c, months, 2); ix = ((a[:, 0] - T0) // H).astype(int); ok = (ix >= 0) & (ix < NH)
    np.add.at(FR[ci], ix[ok], a[ok, 1])
    ms = []
    for d0 in pd.date_range("2022-10-01", "2026-12-20"):
        f = f"{D}/m_{c}_{d0.date()}.npy"
        if os.path.exists(f):
            x = np.load(f)
            if x.ndim == 2 and x.shape[0] and x.shape[1] == 5: ms.append(x)
    if ms:
        m = np.vstack(ms); m = m[np.argsort(m[:, 0])]; hh = T0 + np.arange(NH) * H
        j = np.searchsorted(m[:, 0], hh, side="right") - 1; good = (j >= 0) & (hh - m[np.clip(j, 0, None), 0] <= 3 * H)
        for arr, col in ((OI, 1), (TOP, 2), (GLOB, 3)): arr[ci, good] = m[j[good], col]       # last observation at or before the decision hour
    if ci % 6 == 5: say("loaded", c)
cb = np.load(f"{D}/cb_BTC.npy"); CBP = np.full(NH, np.nan); ix = ((cb[:, 0] - T0) // H).astype(int); ok = (ix >= 0) & (ix < NH); CBP[ix[ok]] = cb[ok, 4]
stab = json.load(open(f"{D}/stab.json")); st = pd.Series({int(t): v for t, v in stab if v}).sort_index()
say("coins with futures bars:", int((~np.isnan(C)).any(1).sum()), "| metrics hours (BTC):", int(np.isfinite(OI[0]).sum()), "| coinbase hours:", int(np.isfinite(CBP).sum()))
CUMF = np.cumsum(FR, axis=1)

# ---------- features (row d = decision hour d; uses bars < d only) ----------
def sh(x, k=1): return pd.DataFrame(x.T).shift(k).values.T           # value of bar d-k at index d
Cp = sh(C); Hp = sh(Hh); Lp = sh(Ll); Op = sh(O)
pdC = pd.DataFrame(Cp.T)
lr = np.log(pdC).diff()
v24 = lr.rolling(24, min_periods=20).std(); vm = v24.rolling(720, min_periods=200).median()
DV = (v24 * math.sqrt(24)).values.T; VOLR = (v24 / v24.rolling(720, min_periods=200).mean()).values.T
SMA = lambda n: pdC.rolling(n, min_periods=int(n * .8)).mean().values.T
SMA1200 = SMA(1200); R6 = np.log(Cp / sh(C, 7)); R24 = np.log(Cp / sh(C, 25)); R168 = np.log(Cp / sh(C, 169))
BTC50 = (Cp[0] > SMA1200[0])
vr_btc = (v24[0] / vm[0]).values; r7b = R168[0]
STATE = np.where(r7b > 0.02, np.where(vr_btc > 1.3, 1, 0), np.where(r7b < -0.02, 2, 3))   # 0 rising calm, 1 rising wild, 2 falling, 3 sideways
STATE_NAMES = ["rising calm", "rising wild", "falling", "sideways"]
FILT = {"none": np.ones((NC, NH), bool), "btc50": np.tile(BTC50, (NC, 1)), "btc50+coin50": np.tile(BTC50, (NC, 1)) & (Cp > SMA1200)}
fund_last = pd.DataFrame(np.where(FR != 0, FR, np.nan).T).ffill().shift(1).values.T      # last settled rate known at the decision hour
SESS = np.array([min(12, max(4, next(b for b in (7, 13, 21, 24) if b > h) - h)) + 1 for h in range(24)])
say("features base done")

# ---------- exits (numba) ----------
@njit(cache=True)
def sim(Oc, Hc, Lc, Cc, e, S, mode, maxhold):
    e0 = Oc[e]
    if not (e0 > 0) or e + maxhold >= len(Oc): return np.nan, -1
    stop = e0 * (1 - S); hh = e0; tp = e0 * (1 + (0.01125 if mode == 0 else 3 * S)); k = 2.0 if mode == 1 else 3.0
    for j in range(e, e + maxhold):
        if Lc[j] != Lc[j]: continue
        if Lc[j] <= stop:
            px = stop if Oc[j] >= stop else Oc[j]
            return px / e0 - 1, j
        if (mode == 0 or mode == 3) and Hc[j] >= tp: return tp / e0 - 1, j
        if Hc[j] > hh: hh = Hc[j]
        if mode == 1 or mode == 2:
            ns = hh - k * S * e0
            if ns > stop: stop = ns
    return Cc[e + maxhold - 1] / e0 - 1, e + maxhold - 1

def entries(sig, lo, hi, cool=24):
    out = []
    for ci in range(NC):
        last = -10 ** 9
        for d in np.flatnonzero(sig[ci, lo:hi]) + lo:
            if d - last >= cool: out.append((ci, int(d))); last = d
    return out

def run(ent, mode, maxhold=72):
    rows = []
    for ci, d in ent:
        dv = DV[ci, d]
        if not np.isfinite(dv) or dv <= 0: continue
        S = float(np.clip(1.25 * dv, 0.015, 0.04)) if mode == 0 else float(np.clip(1.0 * dv, 0.01, 0.03))
        mh = int(SESS[(T0 // H + d) % 24]) if mode == 0 else maxhold
        g, x = sim(O[ci], Hh[ci], Ll[ci], C[ci], d, S, mode, mh)
        if x < 0 or not np.isfinite(g): continue
        net = g - FEE - (CUMF[ci, x] - CUMF[ci, d - 1])
        rows.append((ci, d, net, STATE[d]))
    return pd.DataFrame(rows, columns=["ci", "d", "net", "state"]) if rows else pd.DataFrame(columns=["ci", "d", "net", "state"])

# ---------- statistics ----------
def boot(df):
    day = (df.d.values // 24); u, inv = np.unique(day, return_inverse=True)
    s = np.bincount(inv, df.net.values); n = np.bincount(inv).astype(float)
    ix = rng.integers(0, len(u), (B, len(u))); m = s[ix].sum(1) / n[ix].sum(1)
    return float((1 + (m <= 0).sum()) / (B + 1)), float(np.percentile(m, 5))
def stats(df, full=False):
    if len(df) == 0: return {"n": 0, "days": 0, "mean": float("nan")}
    r = {"n": int(len(df)), "days": int(len(np.unique(df.d.values // 24))), "mean": float(df.net.mean()), "win": float((df.net > 0).mean())}
    if full:
        r["p"], r["low5"] = boot(df)
        edges = np.linspace(UNS_LO, UNS_HI, 5); r["periods"] = [float(df[(df.d >= a) & (df.d < b)].net.mean()) if ((df.d >= a) & (df.d < b)).any() else float("nan") for a, b in zip(edges[:-1], edges[1:])]
        r["by_state"] = {STATE_NAMES[s]: {"n": int((df.state == s).sum()), "mean": float(df[df.state == s].net.mean()) if (df.state == s).any() else None} for s in range(4)}
    return r

# ---------- signals ----------
def rank90(x):      # percentile rank within the own past 90 days (2160 h), like the system's p_ columns
    return pd.DataFrame(x.T).rolling(2160, min_periods=500).rank(pct=True).values.T
def edge(b): return b & ~np.concatenate([np.zeros((b.shape[0], 1), bool), b[:, :-1]], 1)
def ids():
    return np.arange(NH)
HOUR = (T0 // H + ids()) % 24; DOW = ((T0 // 86400 + ids() // 24) + 3) % 7        # 0 = Monday (1970-01-01 was a Thursday)

def sig_dip():
    S = []
    for N in (24, 72, 168):
        for ext in (0.02, 0.04):
            sm = SMA(N); rising = sm > pd.DataFrame(sm.T).shift(24).values.T
            mx = pd.DataFrame(Cp.T).rolling(12).max().shift(1).values.T
            cond = rising & (Cp <= sm * 1.003) & (Cp >= sm * 0.985) & (mx >= sm * (1 + ext)) & (Cp > SMA1200)
            S.append(((N, ext), edge(cond), None))
    return S
def sig_breakout():
    S = []
    for n, nm in ((20, "20h high"), (72, "72h high"), (480, "20-day high")):
        top = pd.DataFrame(Hp.T).rolling(n).max().shift(1).values.T; ptop = pd.DataFrame(Hp.T).rolling(n).max().shift(2).values.T
        S.append((nm, (Cp > top) & (sh(Cp) <= ptop), None))
    cond = np.zeros((NC, NH), bool); Tt = T0 + np.arange(NH) * H
    for ci in range(NC):
        ok = np.isfinite(C[ci]); T_, H_, L_, C_ = Tt[ok], Hh[ci][ok], Ll[ci][ok], C[ci][ok]; idx = np.flatnonzero(ok)
        for j in range(30, len(T_)):
            if idx[j] < PICK_LO - 5: continue
            if orb_signal(T_, H_, L_, C_, j): cond[ci, idx[j]] = True
    S.append(("opening-range breakout", cond, None))
    comp = (VOLR <= 0.4); top = pd.DataFrame(Hp.T).rolling(24).max().shift(1).values.T
    S.append(("compression breakout", edge(pd.DataFrame(comp.T).rolling(6).max().values.T.astype(bool) & (Cp > top)), None))
    return S
def sig_relstr():
    S = []; Tw = (DOW == 0) & (HOUR == 0)
    for L in (7, 14, 28):
        rel = np.log(Cp / sh(C, 24 * L + 1)) - np.log(Cp[0] / sh(C, 24 * L + 1)[0])
        for k in (3, 6):
            sc = np.where(Tw[None, :], rel, np.nan); rk = (-np.nan_to_num(sc, nan=-9)).argsort(0).argsort(0)
            cond = (rk < k) & np.isfinite(sc) & (sc > 0); S.append((f"weekly top {k} vs BTC, {L}d", cond, None))
    lead = np.zeros((NC, NH), bool)                                       # old 'leader': new 20-day high, strongest vs BTC over 7 days, still rising today
    don = (Cp - pd.DataFrame(Lp.T).rolling(480).min().values.T) / (pd.DataFrame(Hp.T).rolling(480).max().values.T - pd.DataFrame(Lp.T).rolling(480).min().values.T)
    rel7 = R168 - R168[0][None, :]; sc = np.where((HOUR == 0)[None, :] & (don >= 0.95) & (R24 > 0) & BTC50[None, :], rel7, np.nan)
    rk = (-np.nan_to_num(sc, nan=-9)).argsort(0).argsort(0); S.append(("daily leader (new 20-day high, best vs BTC)", (rk < 1) & np.isfinite(sc) & (sc > 0), None))
    return S
def sig_squeeze():
    S = []
    for thr in (0.0, -5e-5, -1e-4):
        for rise in (0.01, 0.02):
            S.append(((thr, rise), edge((fund_last <= thr) & np.isfinite(fund_last) & (R6 >= rise)), None))
    return S
def sig_shortfail():
    S = []; n_ = np.zeros(NH); f_ = np.zeros(NH)
    for ci in range(NC):
        ds = np.flatnonzero((R24[ci] <= -0.03) & (Cp[ci] < SMA1200[ci]) & np.isfinite(DV[ci]))
        for d in ds:
            if d + 14 >= NH or not (O[ci, d] > 0): continue
            e0 = O[ci, d]; stp = float(np.clip(1.25 * DV[ci, d], 0.015, 0.04)); res = None
            for j in range(d, d + 12):
                if Ll[ci, j] != Ll[ci, j]: continue
                if Hh[ci, j] >= e0 * (1 + stp): res = (j, 1); break
                if Ll[ci, j] <= e0 * 0.98: res = (j, 0); break
            if res is None: res = (d + 11, int(C[ci, d + 11] >= e0))
            n_[res[0]] += 1; f_[res[0]] += res[1]
    cn = np.cumsum(n_); cf = np.cumsum(f_); w = 24
    # decision hour d sees shorts resolved in bars d-w .. d-1
    N = np.full(NH, np.nan); F = np.full(NH, np.nan)
    N[w + 1:] = cn[w:-1] - cn[:-w - 1]; F[w + 1:] = cf[w:-1] - cf[:-w - 1]
    rate = F / np.where(N > 0, N, np.nan)
    for th in (0.55, 0.7):
        flag = (N >= 10) & (rate >= th)
        S.append((f"{int(th * 100)}%+ of the last 24h's proxy shorts stopped out", edge(flag[None, :] & (R6 > 0)), None))
    return S
def sig_btclead():
    S = []
    for w, b in ((3, 0.015), (6, 0.015), (6, 0.025)):
        rb = np.log(Cp[0] / sh(C, w + 1)[0]); ra = np.log(Cp / sh(C, w + 1))
        hi24 = Cp[0] >= pd.DataFrame(Hp[0]).rolling(24).max().values[:, 0] * 0.995
        cond = (rb >= b) & hi24; cond = cond[None, :] & (ra <= 0.5 * rb[None, :]) & (ra >= -0.005); cond[0] = False
        S.append((f"BTC +{b:.1%} in {w}h, coin has moved under half as much", edge(cond), None))
    return S
def rule_feats():
    say("rule features ...")
    emax = (pd.DataFrame(Cp.T).ewm(span=12, adjust=False).mean() / pd.DataFrame(Cp.T).ewm(span=26, adjust=False).mean() - 1).values.T * 100
    p_emax = rank90(emax); p_r24 = rank90(R24)
    day = (T0 + ids() * H) // 86400; stp = st.copy(); stp.index = stp.index // 86400
    st7 = (stp / stp.shift(7) - 1) * 100; s_h = st7.reindex(day - 1).values            # daily value of the PREVIOUS day (one day late)
    p_stab7 = rank90(s_h[None, :])[0]
    prem = (CBP / SC[0] - 1) * 100; cbp24 = pd.Series(sh(prem[None, :])[0]).rolling(24, min_periods=12).mean().values; p_cbp24 = rank90(cbp24[None, :])[0]
    oi = pd.DataFrame(OI.T).ffill(limit=3); oiz = ((oi - oi.rolling(720).mean()) / oi.rolling(720).std()).values.T; p_oiz = rank90(oiz)
    r1 = pd.DataFrame(np.log(C).T).diff().shift(1)
    g = pd.DataFrame(GLOB.T).pct_change(fill_method=None); tp = pd.DataFrame(TOP.T).pct_change(fill_method=None)
    div = (g.rolling(72).corr(r1) - tp.rolling(72).corr(r1)).values.T; p_div = rank90(div)
    return dict(p_emax=p_emax, p_r24=p_r24, p_stab7=np.tile(p_stab7, (NC, 1)), p_cbp24=np.tile(p_cbp24, (NC, 1)), p_oiz=p_oiz, p_div=p_div)
def sig_rules(F):
    ok = lambda *a: np.all([np.isfinite(x) for x in a], axis=0)
    r232 = ok(F["p_stab7"], F["p_r24"], F["p_div"]) & (F["p_stab7"] >= .8) & (F["p_r24"] <= .2) & (F["p_div"] >= .7)
    r439 = ok(F["p_r24"], F["p_stab7"], F["p_oiz"]) & (F["p_r24"] <= .2) & (F["p_stab7"] >= .8) & (F["p_oiz"] <= .5)
    r551 = ok(F["p_emax"], F["p_cbp24"]) & (F["p_emax"] <= .15) & (F["p_cbp24"] >= .8)
    return r232, r439, r551
def spot_feats():
    sq = SV * SC; sf = (2 * STB - SV) * SC; pq = V * C; pf = (2 * TB - V) * C
    def share(f, v, n): return pd.DataFrame(f.T).rolling(n, min_periods=n // 2).sum().values.T / pd.DataFrame(v.T).rolling(n, min_periods=n // 2).sum().replace(0, np.nan).values.T
    div24 = sh(share(sf, sq, 24) - share(pf, pq, 24)); div72 = sh(share(sf, sq, 72) - share(pf, pq, 72))
    stimb = sh(2 * pd.DataFrame(STB.T).rolling(24, min_periods=12).sum().values.T / pd.DataFrame(SV.T).rolling(24, min_periods=12).sum().replace(0, np.nan).values.T - 1)
    return div24, div72, stimb
def sig_spot():
    div24, div72, stimb = spot_feats(); S = []
    don = (Cp - pd.DataFrame(Lp.T).rolling(480).min().values.T) / (pd.DataFrame(Hp.T).rolling(480).max().values.T - pd.DataFrame(Lp.T).rolling(480).min().values.T)
    for th in (0.9, 0.98): S.append((f"spot-led breakout (near 20-day high >= {th})", edge((don >= th) & (div24 > 0) & (stimb > 0)), None))
    rk72 = pd.DataFrame(div72.T).rolling(720, min_periods=240).rank(pct=True).values.T
    for q in (0.7, 0.8): S.append((f"bull-lab A: spot-led accumulation (flow rank >= {q})", edge((rk72 >= q) & (stimb > 0) & (Cp > SMA1200)), None))
    return S, (div24, stimb)
def sig_flush(spotf):
    div24, stimb = spotf; timb1 = sh(2 * TB / np.where(V > 0, V, np.nan) - 1); S = []
    for x in (1.0, 1.5): S.append((f"flush then spot absorbing (24h drop >= {x} x daily move)", edge((R24 <= -x * DV) & (div24 > 0) & (stimb > 0) & (timb1 > 0)), None))
    return S
def sig_confluence():
    Tt = T0 + np.arange(NH) * H; out = np.zeros((NC, NH), bool)
    timb1 = sh(2 * TB / np.where(V > 0, V, np.nan) - 1); vr = pd.DataFrame(V.T).rolling(4).mean().values.T / pd.DataFrame(V.T).rolling(168).mean().values.T; vr = sh(vr)
    fmean = pd.DataFrame(fund_last.T).rolling(720, min_periods=200).mean().values.T; fstd = pd.DataFrame(fund_last.T).rolling(720, min_periods=200).std().values.T
    oi1 = sh(np.log(pd.DataFrame(OI.T).ffill(limit=3).values.T / pd.DataFrame(OI.T).ffill(limit=3).shift(1).values.T))
    for ci in range(NC):
        ok = np.isfinite(C[ci]); idx = np.flatnonzero(ok)
        if len(idx) < 3000: continue
        dd = pd.DataFrame({"d": Tt[idx] // 86400, "h": Hh[ci][idx], "l": Ll[ci][idx], "c": C[ci][idx]}).groupby("d").agg(h=("h", "max"), l=("l", "min"), c=("c", "last"))
        days = dd.index.values; hv, lv, cv = dd.h.values, dd.l.values, dd.c.values; info = {}
        for k in range(60, len(days)):                                 # completed days before day k
            c_, h_, l_ = cv[:k], hv[:k], lv[:k]
            up = c_[-1] > c_[-50:].mean() and h_[-10:].max() > h_[-20:-10].max() and l_[-10:].min() > l_[-20:-10].min()
            if not up: continue
            L = l_[-60:]; lvls = [float(l_[-1]), float(l_[-20:].min())] + [float(L[q]) for q in range(3, len(L) - 3) if L[q] <= L[q - 3:q + 4].min()]
            info[int(days[k])] = np.array(sorted(set(lvls)))
        for d in range(max(PICK_LO - 5, 1300), NH):
            lv_ = info.get(int((T0 + d * H) // 86400))
            if lv_ is None or not np.isfinite(Cp[ci, d]): continue
            px = Cp[ci, d]; below = lv_[lv_ < px * 1.002]
            if not len(below): continue
            S0 = below[-1]; low24 = np.nanmin(Lp[ci, d - 24:d])
            if not (px <= S0 * 1.015 or (low24 < S0 * 0.998 and px > S0)): continue
            g_oi = (oi1[ci, d] <= 0 or not np.isfinite(oi1[ci, d])) and (not np.isfinite(fund_last[ci, d]) or fund_last[ci, d] <= fmean[ci, d] + 0.5 * fstd[ci, d] + 1e-12)
            g_of = timb1[ci, d] > 0 and np.nanmean(timb1[ci, d - 6:d - 1]) < 0
            g_vol = vr[ci, d] >= 1.1 and np.nanmin(vr[ci, d - 12:d - 1]) <= 0.9
            if g_oi and g_of and g_vol: out[ci, d] = True          # the liquidation check is not in the free archive: counts NOT green, so the other three are all required
    return [("owner's checklist (liquidation check missing = not green)", edge(out), None)]

# ---------- the tournament ----------
IDEAS = []     # (key, title, [(setting, sig, None)], maxhold, cool)
def add(key, title, S, maxhold=72, cool=24): IDEAS.append((key, title, S, maxhold, cool))
add("1 dip", "Buy the dip in an uptrend (pullback to a rising average)", sig_dip())
add("2 breakout", "Breakout with the trend (orb / donchian / 20-day high / compression)", sig_breakout())
add("3 strength", "Strongest coins first (weekly rank vs BTC; daily leader)", sig_relstr(), 168, 0)
add("4 squeeze", "Short squeeze (negative funding + price rising)", sig_squeeze())
add("5 turn", "Shorts failing in a row = turn signal (archive proxy)", sig_shortfail())
add("6 btc-leads", "BTC leads, others follow", sig_btclead())
F = rule_feats(); r232, r439, r551 = sig_rules(F)
add("7a rule232", "Research rule #232 (stablecoin money in + coin fell + crowd/smart divergence)", [("frozen", edge(r232), None)])
add("7b rule439", "Research rule #439 (stablecoin money in + coin fell + open interest not stretched)", [("frozen", edge(r439), None)])
add("8 rule551", "Research rule #551 (Coinbase premium rising + EMA gap low)", [("frozen", edge(r551), None)])
sp, spf = sig_spot(); add("9a spot-led", "Spot-led buying / bull-lab A", sp)
add("9b confluence", "Owner's confluence checklist (reduced: no liquidation data)", sig_confluence())
add("10 flush", "Post-flush absorption (bull-lab C proxy)", sig_flush(spf))
assert len(IDEAS) == NIDEAS, len(IDEAS)
say("signals built")

results = []
for key, title, S, mh, cool in IDEAS:
    best = None
    for si, (setting, sig, _) in enumerate(S):
        for fn, fm in FILT.items():
            ent = entries(sig & fm, PICK_LO, UNS_HI, cool)
            if not ent: continue
            for mode in (1, 2, 3):
                tr = run(ent, mode, mh); pk = tr[(tr.d >= PICK_LO) & (tr.d < PICK_HI)]
                if len(pk) < 20: continue
                days = len(np.unique(pk.d.values // 24)); tier = 2 if (len(pk) >= 60 and days >= 30) else 1
                key_ = (tier, pk.net.mean())
                if best is None or key_ > best[0]: best = (key_, si, fn, mode, ent, tr, setting, len(pk))
    rec = {"key": key, "title": title}
    if best is None:
        rec.update(picked=None, note="no setting produced >= 20 trades on the older months"); results.append(rec); say(key, "no pick"); continue
    (_, _), si, fn, mode, ent, tr, setting, npk = best
    un = tr[(tr.d >= UNS_LO) & (tr.d < UNS_HI)]; pk = tr[(tr.d >= PICK_LO) & (tr.d < PICK_HI)]
    rec.update(picked={"setting": str(setting), "filter": fn, "exit": ["", "X1 trail 2S", "X2 trail 3S", "X3 target 3S"][mode]}, older=stats(pk), unseen=stats(un, True))
    ent_u = [(c, d) for c, d in ent if UNS_LO <= d < UNS_HI]
    bl = run(ent_u, 0); rec["blitz_exit_reference"] = stats(bl)
    base_sig = (HOUR == 0)[None, :] & np.ones((NC, 1), bool) & FILT[fn]; bse = run(entries(base_sig, UNS_LO, UNS_HI, 24), mode, mh); rec["bull_baseline"] = stats(bse)
    rec["_trades"] = un[["ci", "d", "net"]].values.tolist() if len(un) else []
    results.append(rec); say(key, rec["picked"], "older", round(rec["older"]["mean"] * 100, 3), "unseen", rec["unseen"]["n"], round(rec["unseen"]["mean"] * 100, 3) if rec["unseen"]["n"] else None)

# Holm over all ideas judged (an idea without a pick counts as p = 1)
ps = [(r["unseen"]["p"] if r.get("picked") and r["unseen"]["n"] else 1.0, i) for i, r in enumerate(results)]
order = sorted(ps); adj = {}; run_max = 0.0
for rank, (p, i) in enumerate(order):
    run_max = max(run_max, min(1.0, p * (NIDEAS - rank))); adj[i] = run_max
winners = []
for i, r in enumerate(results):
    if not r.get("picked") or not r["unseen"]["n"]: r["pass"] = False; r["why"] = r.get("note", "no trades"); continue
    u = r["unseen"]; u["p_holm"] = adj[i]
    pos = sum(1 for x in u["periods"] if x == x and x > 0)
    chk = {"mean>0": u["mean"] > 0, "holm p<=0.05": adj[i] <= 0.05, ">=3 of 4 periods positive": pos >= 3, ">=30 days": u["days"] >= 30}
    r["pass"] = all(chk.values()); r["checks"] = chk
    if r["pass"]: winners.append(i)
# overlap between winners
over = {}
for a in winners:
    for b in winners:
        if a < b:
            A = {(c, int(d // 24)) for c, d, _ in results[a]["_trades"]}; Bs = {(c, int(d // 24)) for c, d, _ in results[b]["_trades"]}
            da = pd.Series({int(d // 24): 0 for c, d, _ in results[a]["_trades"]});
            sa = pd.DataFrame(results[a]["_trades"], columns=["c", "d", "n"]).assign(day=lambda x: x.d // 24).groupby("day").n.mean()
            sb = pd.DataFrame(results[b]["_trades"], columns=["c", "d", "n"]).assign(day=lambda x: x.d // 24).groupby("day").n.mean()
            j = pd.concat([sa, sb], axis=1).dropna()
            over[f"{results[a]['key']} vs {results[b]['key']}"] = {"same coin-day share of the smaller": round(len(A & Bs) / max(1, min(len(A), len(Bs))), 3), "daily result correlation": round(float(j.corr().iloc[0, 1]), 3) if len(j) > 10 else None}
for r in results: r.pop("_trades", None)
json.dump({"results": results, "winners": [results[i]["key"] for i in winners], "overlap": over}, open(f"{OUT}/long_tournament_2026-12-22.json", "w"), indent=1, default=str)
pc = lambda x: "n/a" if x is None or x != x else f"{x * 100:+.3f}%"
lines = ["IDEA | picked on older months | older mean/trade | UNSEEN n / days / mean / plain 5% low / Holm p | periods | PASS | Blitz-exit ref | bull baseline"]
for r in results:
    if not r.get("picked"): lines.append(f"{r['key']} | {r['note']} | | | | NO"); continue
    u = r["unseen"]
    lines.append(f"{r['key']} | {r['picked']['setting']} / {r['picked']['filter']} / {r['picked']['exit']} | {pc(r['older']['mean'])} ({r['older']['n']}) | {u['n']} / {u['days']} / {pc(u['mean'])} / {pc(u.get('low5'))} / {u.get('p_holm', 1):.3f} | "
                 + " ".join(pc(x) for x in u.get("periods", [])) + f" | {'PASS' if r['pass'] else 'no'} | {pc(r['blitz_exit_reference']['mean'])} ({r['blitz_exit_reference']['n']}) | {pc(r['bull_baseline']['mean'])} ({r['bull_baseline']['n']})")
print("\n".join(lines)); print("WINNERS:", [results[i]["key"] for i in winners]); print("OVERLAP:", json.dumps(over))
for i in winners: print("STATE", results[i]["key"], json.dumps(results[i]["unseen"]["by_state"]))
