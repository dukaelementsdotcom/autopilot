"""RIGHT-NOW MARKET READING + LONG-SIDE REVIEW (Dec 21 2026, JOB 3). Archive test only, nothing live.
Data (state branch): ledger graded calls (archive/ledger + live R.ledger; y = +2% before the stop), decision moment T = the open of the call's hour t (labels enter there);
collect/rec5m_kl (5-min klines, 12 coins incl. BTC, since Aug 23), collect/rec5m_liq (5-min liquidations, all coins, since Nov 9).

(a) PRE-REGISTERED. Market-wide reading from the last 15-60 min before T, every feature SIGNED by the call's side (+ = with the call):
  R1 BTC 15-min move, R2 BTC 60-min move, R3 breadth (share of the 12 recorder coins up over 60 min, minus 0.5),
  R4 taker flow (12 coins' taker-buy share of volume over 60 min, minus 0.5), R5 liquidation lean (short minus long liquidations over
  60 min, all coins, as a share of all liquidations), R6 liquidation burst (log of 60-min liquidations vs the median 60-min total of the
  previous 24 h) x the lean's sign.
  Add-on test (the same question as rm/layers.py): logistic model y ~ logit(Arbiter prob) + side, with vs without the six readings, fitted on
  the OLDER half of the dates, judged on the NEWER half. PASS (promising -> build as a family through rm/layers.py) = newer-half log-loss
  lower with the readings AND day-block bootstrap 5% low bound of the improvement > 0. Reported per side as well.
(b) Long-side review: calibration of graded long vs short calls by odds bucket; the bar each side needs; how often each side clears it.
usage: python3 -I right_now_2026-12-21.py <state dir>"""
import sys, os, json, gzip, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
ST = sys.argv[1]; rng = np.random.default_rng(7)
L = [json.loads(l) for l in gzip.open(os.path.join(ST, "archive/ledger.jsonl.gz"))] + json.load(open(os.path.join(ST, "memory.json")))["referee"]["ledger"]
D = pd.DataFrame(L).drop_duplicates(["t", "coin", "side"])
D = D[D.y.notna()].copy(); D["y"] = D.y.astype(int); D["t"] = D.t.astype(int); D["T"] = D.t            # TIMING FIX (found before the verdict was used): ledger labels enter at the OPEN of hour t (rm/features.py), so the reading must end at t; the first run used t+1h and leaked the first hour of the label path
for k in ("prob", "need", "be"): D[k] = pd.to_numeric(D[k], errors="coerce")
D["sd"] = np.where(D.side == "long", 1, -1)
K = pd.read_parquet(os.path.join(ST, "collect/rec5m_kl.parquet")); LQ = pd.read_parquet(os.path.join(ST, "collect/rec5m_liq.parquet"))
out = []
def say(*a): s = " ".join(str(x) for x in a); print(s); out.append(s)
# ---- (b) long-side review (all graded calls) ----
say(f"graded calls {len(D)} ({pd.to_datetime(D.t.min(), unit='s').date()} .. {pd.to_datetime(D.t.max(), unit='s').date()}), longs {int((D.side=='long').sum())}, shorts {int((D.side=='short').sum())}")
for s in ("long", "short"):
    g = D[D.side == s]
    say(f"  {s}: hit {g.y.mean():.1%}, mean odds {g.prob.mean():.3f}, mean bar needed {g.need.mean():.3f}, mean break-even {g.be.mean():.3f}, "
        f"cleared the bar {int((g.prob >= g.need).sum())} ({(g.prob >= g.need).mean():.1%}), hit when cleared {g[g.prob >= g.need].y.mean():.1%}")
    b = pd.cut(g.prob, [0, .5, .55, .6, .65, .7, .75, 1])
    say("    odds bucket -> n / real hit: " + "; ".join(f"{iv}: {len(x)} / {x.y.mean():.0%}" for iv, x in g.groupby(b, observed=True)))
    say("    by regime -> n / hit / mean odds / mean bar: " + "; ".join(f"{r}: {len(x)} / {x.y.mean():.0%} / {x.prob.mean():.2f} / {x.need.mean():.2f}" for r, x in g.groupby("reg")))
# ---- (a) right-now readings ----
btc = K[K.coin == "BTC"].set_index("t").sort_index()
piv_c = K.pivot_table(index="t", columns="coin", values="c"); piv_v = K.pivot_table(index="t", columns="coin", values="v"); piv_tb = K.pivot_table(index="t", columns="coin", values="tb")
lq = LQ.groupby("t")[["liqL", "liqS"]].sum().sort_index(); lq = lq.reindex(range(int(lq.index.min()), int(lq.index.max()) + 1, 300), fill_value=0)
roll60 = (lq.liqL + lq.liqS).rolling(12).sum(); med24 = roll60.rolling(288, min_periods=100).median().shift(1)
def at(ix, T): i = ix.searchsorted(T) - 1; return i       # last bar that STARTED before T (5-min bar t covers t..t+300; use bars ending <= T)
rows = []
for r in D.itertuples():
    T = r.T
    if T - 3600 < btc.index.min() or T > btc.index.max() or T - 3600 < lq.index.min() or T > lq.index.max(): continue
    bi = btc.index; i = bi.searchsorted(T - 300)        # bar starting at T-300 ends at T
    if i >= len(bi) or bi[i] != T - 300: continue
    c = btc.c.values; r15 = c[i] / c[i - 3] - 1; r60 = c[i] / c[i - 12] - 1
    pi = piv_c.index.searchsorted(T - 300); w = piv_c.iloc[pi - 12:pi + 1]
    br = ((w.iloc[-1] / w.iloc[0] - 1) > 0).mean() - 0.5
    tb = piv_tb.iloc[pi - 11:pi + 1].sum().sum() / max(piv_v.iloc[pi - 11:pi + 1].sum().sum(), 1e-9) - 0.5
    li = lq.index.searchsorted(T - 300); q = lq.iloc[li - 11:li + 1]; tot = q.liqL.sum() + q.liqS.sum()
    lean = (q.liqS.sum() - q.liqL.sum()) / tot if tot > 0 else 0.0
    m = med24.iloc[li]; burst = np.log((tot + 1) / (m + 1)) if np.isfinite(m) else 0.0
    rows.append(dict(i=r.Index, R1=r.sd * r15, R2=r.sd * r60, R3=r.sd * br, R4=r.sd * tb, R5=r.sd * lean, R6=burst * np.sign(lean) * r.sd))
X = pd.DataFrame(rows).set_index("i"); E = D.join(X, how="inner"); E["day"] = E.t // 86400
E["lp"] = np.log(E.prob.clip(.01, .99) / (1 - E.prob.clip(.01, .99)))
days = np.sort(E.day.unique()); split = days[len(days) // 2]; O, N = E[E.day < split], E[E.day >= split]
say(f"\n(a) calls with readings {len(E)} on {len(days)} days (older {len(O)}, newer {len(N)}); split {pd.to_datetime(split*86400, unit='s').date()}")
RC = ["R1", "R2", "R3", "R4", "R5", "R6"]
def ll(m, Z, y): p = np.clip(m.predict_proba(Z)[:, 1], 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def test(O, N, lab):
    b0 = ["lp", "sd"]; b1 = b0 + RC
    sc = O[RC].std().replace(0, 1)
    Oz, Nz = O.copy(), N.copy(); Oz[RC] = O[RC] / sc; Nz[RC] = N[RC] / sc
    m0 = LogisticRegression(C=1.0, max_iter=500).fit(Oz[b0], Oz.y); m1 = LogisticRegression(C=1.0, max_iter=500).fit(Oz[b1], Oz.y)
    d = ll(m0, Nz[b0], Nz.y.values) - ll(m1, Nz[b1], Nz.y.values)                 # >0 = readings help
    g = pd.Series(d, index=Nz.day.values).groupby(level=0).sum(); dd = g.values
    bs = [rng.choice(dd, len(dd)).sum() / len(d) for _ in range(3000)]
    lo = np.percentile(bs, 5)
    say(f"  {lab}: newer log-loss gain {d.mean()*1000:+.2f} per 1000 calls-units (x1e-3), day-block 5% low {lo*1000:+.2f}; "
        f"weights {dict(zip(RC, np.round(m1.coef_[0][2:], 3)))} -> {'PASS' if d.mean() > 0 and lo > 0 else 'FAIL'}")
    return d.mean() > 0 and lo > 0
for k in RC: say(f"  single reading {k}: newer AUC-like hit gap (top third vs bottom third) {N[N[k] >= N[k].quantile(2/3)].y.mean() - N[N[k] <= N[k].quantile(1/3)].y.mean():+.3f}; older {O[O[k] >= O[k].quantile(2/3)].y.mean() - O[O[k] <= O[k].quantile(1/3)].y.mean():+.3f}")
ok = test(O, N, "BOTH SIDES (pre-registered verdict)")
for s in ("long", "short"): test(O[O.side == s], N[N.side == s], f"{s}s only (report)")
say("VERDICT (a): " + ("PASS: promising, build as a family through rm/layers.py" if ok else "FAIL: not built"))
open(os.environ.get("OUT", "right_now_out.txt"), "w").write("\n".join(out) + "\n")
