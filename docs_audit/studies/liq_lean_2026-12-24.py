"""LIQUIDATION LEAN, single-reading add-on test. PRE-REGISTERED Dec 24 2026 (catch-up session), written and committed BEFORE any
graded call after Dec 19 was looked at with this reading. Archive test only, nothing live.

Origin: Dec 21 right-now study (docs_audit/studies/right_now_2026-12-21.py): the six-reading family FAILED; one reading, R5 liquidation lean,
looked consistent in both halves (+10 / +14 points hit, top vs bottom third) but it was picked AFTER looking, so it needs fresh data.

READING (frozen, identical to R5 there): over the 60 minutes that end at the OPEN of the call hour t (ledger labels enter at t), all coins in
collect/rec5m_liq: lean = (short liquidations - long liquidations) / all liquidations (0 when none), signed by the call's side
(+ = the other side's positions are being forced out, i.e. with the call).

DATA: graded calls (archive/ledger + live R.ledger, y = +2% before the stop), de-duplicated on (t, coin, side).
  OLD = calls with t < 2026-12-20 00:00 UTC (already seen on Dec 21): used ONLY to fix the parameters below.
  NEW = calls with t >= 2026-12-20 00:00 UTC: judged ONCE.
FIXED ON OLD: (i) the thirds cut-points of the signed lean; (ii) a logistic model y ~ logit(prob) + side (base) and
  y ~ logit(prob) + side + lean/sd_old (with), both fitted on OLD only, never refitted.
MINIMUM before judging: >= 1,500 NEW calls with a reading on >= 10 separate days. If not met: print 'WAITING' and judge nothing.
PASS (both must hold, one look, alpha 5%):
  (1) NEW: hit rate of calls in the top third minus the bottom third (old cut-points) > 0, day-block bootstrap (3,000, seed 7) 5% low bound > 0;
  (2) NEW: log-loss of 'with' lower than 'base' on average, day-block bootstrap 5% low bound of the improvement > 0.
  Reported per side too (report only, not part of the verdict).
PATH IF IT PASSES: a data family door in rm/layers.py (like sig-rule232) -> the normal add-on test -> Needs you -> owner Approve ->
  independent review -> live. IF IT FAILS: recorded, never re-tested.
usage: python3 -I liq_lean_2026-12-24.py <state dir>     (env OUT = output file)"""
import sys, os, json, gzip, numpy as np, pandas as pd
from sklearn.linear_model import LogisticRegression
ST = sys.argv[1]; rng = np.random.default_rng(7); CUT = 1797724800          # 2026-12-20 00:00 UTC
MIN_CALLS, MIN_DAYS = 1500, 10
out = []
def say(*a): s = " ".join(str(x) for x in a); print(s); out.append(s)
L = [json.loads(l) for l in gzip.open(os.path.join(ST, "archive/ledger.jsonl.gz"))] + json.load(open(os.path.join(ST, "memory.json")))["referee"]["ledger"]
D = pd.DataFrame(L).drop_duplicates(["t", "coin", "side"])
D = D[D.y.notna()].copy(); D["y"] = D.y.astype(int); D["t"] = D.t.astype(int)
D["prob"] = pd.to_numeric(D.prob, errors="coerce"); D = D[D.prob.notna()]
D["sd"] = np.where(D.side == "long", 1, -1)
LQ = pd.read_parquet(os.path.join(ST, "collect/rec5m_liq.parquet"))
lq = LQ.groupby("t")[["liqL", "liqS"]].sum().sort_index(); lq = lq.reindex(range(int(lq.index.min()), int(lq.index.max()) + 1, 300), fill_value=0)
rows = {}
for r in D.itertuples():
    T = r.t
    if T - 3600 < lq.index.min() or T > lq.index.max() + 300: continue
    li = lq.index.searchsorted(T - 300)                    # 5-min bar starting at T-300 ends at T
    if li >= len(lq) or lq.index[li] != T - 300: continue
    q = lq.iloc[li - 11:li + 1]; tot = q.liqL.sum() + q.liqS.sum()
    rows[r.Index] = r.sd * ((q.liqS.sum() - q.liqL.sum()) / tot if tot > 0 else 0.0)
D = D.join(pd.Series(rows, name="lean"), how="inner"); D["day"] = D.t // 86400
D["lp"] = np.log(D.prob.clip(.01, .99) / (1 - D.prob.clip(.01, .99)))
O, N = D[D.t < CUT], D[D.t >= CUT]
lo3, hi3 = O.lean.quantile(1 / 3), O.lean.quantile(2 / 3); sdv = O.lean.std() or 1.0
O = O.assign(z=O.lean / sdv); N = N.assign(z=N.lean / sdv)
m0 = LogisticRegression(C=1.0, max_iter=500).fit(O[["lp", "sd"]], O.y); m1 = LogisticRegression(C=1.0, max_iter=500).fit(O[["lp", "sd", "z"]], O.y)
say(f"OLD (parameters only): {len(O)} calls on {O.day.nunique()} days; thirds cut-points {lo3:.4f} / {hi3:.4f}; lean weight {m1.coef_[0][2]:+.3f}")
nd = N.day.nunique(); say(f"NEW: {len(N)} calls with a reading on {nd} days (minimum {MIN_CALLS} on {MIN_DAYS})")
if len(N) < MIN_CALLS or nd < MIN_DAYS:
    say("WAITING: not enough new graded calls; nothing judged"); open(os.environ.get("OUT", "liq_lean_out.txt"), "w").write("\n".join(out) + "\n"); sys.exit(0)
def ll(m, Z, y): p = np.clip(m.predict_proba(Z)[:, 1], 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def boot(by_day_fn, days):
    return np.percentile([by_day_fn(rng.choice(days, len(days))) for _ in range(3000)], 5)
def judge(N, lab):
    top, bot = N[N.lean >= hi3], N[N.lean <= lo3]
    gap = top.y.mean() - bot.y.mean() if len(top) and len(bot) else float("nan")
    days = np.sort(N.day.unique()); g = {d: N[N.day == d] for d in days}
    def gap_of(ds):
        X = pd.concat([g[d] for d in ds]); t_, b_ = X[X.lean >= hi3], X[X.lean <= lo3]
        return t_.y.mean() - b_.y.mean() if len(t_) and len(b_) else 0.0
    lo_gap = boot(gap_of, days)
    d = ll(m0, N[["lp", "sd"]], N.y.values) - ll(m1, N[["lp", "sd", "z"]], N.y.values)        # > 0 = the lean helps
    dd = pd.Series(d, index=N.day.values).groupby(level=0).agg(["sum", "count"])
    def ll_of(ds): X = dd.loc[ds]; return X["sum"].sum() / X["count"].sum()
    lo_ll = boot(ll_of, dd.index.values)
    ok = bool(gap > 0 and lo_gap > 0 and d.mean() > 0 and lo_ll > 0)
    say(f"  {lab}: n {len(N)} (top {len(top)}, bottom {len(bot)}); hit top {top.y.mean():.1%} vs bottom {bot.y.mean():.1%}: gap {gap*100:+.1f} pts, "
        f"5% low {lo_gap*100:+.1f}; log-loss gain {d.mean()*1000:+.2f} x1e-3, 5% low {lo_ll*1000:+.2f} -> {'PASS' if ok else 'FAIL'}")
    return ok
ok = judge(N, "BOTH SIDES (pre-registered verdict)")
for s in ("long", "short"):
    if (N.side == s).sum() >= 50: judge(N[N.side == s], f"{s}s only (report)")
say("VERDICT: " + ("PASS: build as a data family door (rm/layers.py) -> add-on test -> Needs you -> Approve -> review" if ok else "FAIL: recorded, never re-tested"))
open(os.environ.get("OUT", "liq_lean_out.txt"), "w").write("\n".join(out) + "\n")
