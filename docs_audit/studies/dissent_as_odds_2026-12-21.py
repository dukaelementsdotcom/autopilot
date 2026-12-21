"""DISSENT AS EVIDENCE (owner Dec 21: "still not enough data? be creative"). Read-only; changes nothing.
PRE-DECLARED before looking: ONE feature, dis = total disagreement = sum over groups of max(0, -0.02 - push) (how far groups push against the call beyond the
dashboard's -0.02 cut). Model per side: win ~ logistic(a + b*logit(stated odds) + c*dis), fitted on the OLDER half of the days, scored on the NEWER half
(log-loss gain vs the same model without dis, whole-day bootstrap 90% range). Material: ALL graded calls (not only trades taken), 40 days, plus the
same fit scored on the calls the Arbiter graded A/B (the ones Blitz can take). Two tests (long, short): a gain counts if its 5% bound is > 0 on BOTH."""
import json, sys, numpy as np, collections
sys.path.insert(0, "/home/claude/autopilot")
from rm import dissent_study as D
R = json.load(open(sys.argv[1]))["referee"]; arch = [json.loads(l) for l in open(sys.argv[2]) if l.strip()]
calls = D.build_calls(R, list(R.get("ledger") or []) + arch); rng = np.random.default_rng(5)
lg = lambda p: np.log(np.clip(p, 1e-3, 1 - 1e-3) / (1 - np.clip(p, 1e-3, 1 - 1e-3)))
def X(cs, use_dis):
    p = np.array([c["pc"] if c.get("pc") else c["prob"] for c in cs], float); dis = np.array([sum(max(0.0, -0.02 - v) for v in c["push"].values()) for c in cs])
    cols = [np.ones(len(cs)), lg(p)] + ([dis * 10] if use_dis else []); return np.column_stack(cols), np.array([c["y"] for c in cs], float), p
def fit(A, y, it=60):
    w = np.zeros(A.shape[1]); w[1] = 1.0
    for _ in range(it):
        z = A @ w; q = 1 / (1 + np.exp(-z)); g = A.T @ (q - y) + 1e-3 * w; Hm = (A.T * (q * (1 - q))) @ A + 1e-3 * np.eye(len(w)); w -= np.linalg.solve(Hm, g)
    return w
def ll(A, y, w): q = np.clip(1 / (1 + np.exp(-(A @ w))), 1e-4, 1 - 1e-4); return -(y * np.log(q) + (1 - y) * np.log(1 - q))
days = sorted({c["day"] for c in calls}); cut = days[len(days) // 2]
for side in ("short", "long"):
    cs = [c for c in calls if c["side"] == side and (c.get("pc") or c.get("prob"))]; tr = [c for c in cs if c["day"] < cut]; te = [c for c in cs if c["day"] >= cut]
    A0, y0, _ = X(tr, False); A1, _, _ = X(tr, True); w0, w1 = fit(A0, y0), fit(A1, y0)
    B0, yt, _ = X(te, False); B1, _, _ = X(te, True); gain = ll(B0, yt, w0) - ll(B1, yt, w1)
    dd = np.array([c["day"] for c in te]); u = np.unique(dd); per = np.array([gain[dd == k].sum() for k in u]); n = np.array([(dd == k).sum() for k in u])
    bs = [per[i].sum() / n[i].sum() for i in (rng.integers(0, len(u), len(u)) for _ in range(3000))]
    dec = np.array([c.get("grade") in ("A", "B", "S") for c in te])
    gd = gain[dec]; ddd = dd[dec]; ud = np.unique(ddd); perd = np.array([gd[ddd == k].sum() for k in ud]); nd = np.array([(ddd == k).sum() for k in ud])
    bsd = [perd[i].sum() / nd[i].sum() for i in (rng.integers(0, len(ud), len(ud)) for _ in range(3000))] if len(ud) > 3 else [np.nan]
    print(f"{side}: train {len(tr)} calls ({len({c['day'] for c in tr})} d), test {len(te)} ({len(u)} d); weight on dis {w1[2]:+.3f} (odds slope {w1[1]:.2f})")
    print(f"   ALL test calls: log-loss gain per call {gain.mean():+.5f}  90% range [{np.percentile(bs,5):+.5f}, {np.percentile(bs,95):+.5f}]")
    print(f"   graded A/B test calls: {int(dec.sum())} calls on {len(ud)} days: gain {gd.mean() if len(gd) else float('nan'):+.5f}  range [{np.nanpercentile(bsd,5):+.5f}, {np.nanpercentile(bsd,95):+.5f}]")
    # simple read: loss rate when dis is high vs low among test calls, at the same stated odds band
    p = np.array([c["pc"] if c.get("pc") else c["prob"] for c in te]); dis = np.array([sum(max(0.0, -0.02 - v) for v in c["push"].values()) for c in te])
    hi = dis >= np.median(dis[dis > 0]) if (dis > 0).any() else dis > 1; band = (p > 0.55)
    for nm, m in (("odds>55%, strong dissent", band & hi), ("odds>55%, little/none", band & ~hi)):
        print(f"   {nm}: {int(m.sum())} calls, won {100*yt[m].mean() if m.any() else float('nan'):.1f}% vs stated {100*p[m].mean() if m.any() else float('nan'):.1f}%")
# PLACEBO (added after seeing the first result, reported as such): the same fit with 'dis' shuffled among the calls of the same day. A real signal must beat this.
print("PLACEBO (dis shuffled within each day), 100 shuffles; real gain vs shuffled gains:")
for side in ("short", "long"):
    cs = [c for c in calls if c["side"] == side and (c.get("pc") or c.get("prob"))]; tr = [c for c in cs if c["day"] < cut]; te = [c for c in cs if c["day"] >= cut]
    A1, y0, _ = X(tr, True); A0 = A1[:, :2]; w0, w1 = fit(A0, y0), fit(A1, y0); B1, yt, _ = X(te, True); B0 = B1[:, :2]
    real = (ll(B0, yt, w0) - ll(B1, yt, w1)).mean(); dd = np.array([c["day"] for c in te]); outs = []
    for _ in range(100):
        Bp = B1.copy()
        for k in np.unique(dd): ix = np.flatnonzero(dd == k); Bp[ix, 2] = B1[rng.permutation(ix), 2]
        outs.append((ll(B0, yt, w0) - ll(Bp, yt, w1)).mean())
    print(f"  {side}: real gain {real:+.5f}; shuffled gains mean {np.mean(outs):+.5f}, 95th pct {np.percentile(outs,95):+.5f}  -> {'real signal beyond the day effect' if real > np.percentile(outs,95) else 'NOT beyond what the day alone explains'}")
