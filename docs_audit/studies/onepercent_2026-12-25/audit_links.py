"""AUDIT Dec 25: does WHO HOLDS the coin also sort the trades of the other strategies? The captain's prediction (taught on the past only) against what each strategy's trade really earned, 2025 - Nov 2026"""
from pool import *; Z=build(); p=np.load("/home/claude/op/cap26.npy")
for s,g in Z.groupby("strat"):
    q=(Z.strat==s).values&np.isfinite(p)&(Z.t>=ts("2025-01-01")).values; y=Z.y.values[q]; t=Z.t.values[q]; a=p[q]
    if q.sum()<90: continue
    u=np.quantile(a,[1/3,2/3]); print(f"{s:10s} n {q.sum():5d} all {100*y.mean():+.2f}% | thirds by the prediction "+" ".join("%+.2f%%(t %+.1f)"%tw(y[k],t[k]) for k in(a<=u[0],(a>u[0])&(a<=u[1]),a>u[1])))
    for f in("crowd","topacc","toll24","midcrowd","btcvol"):
        x=Z[f].values[q].astype(float); k=np.isfinite(x)
        if k.sum()<90: continue
        v=np.quantile(x[k],[1/3,2/3]); print(f"      {f:9s} "+" ".join("%+.2f%%(%+.1f)"%tw(y[k&w],t[k&w]) for w in(x<=v[0],(x>v[0])&(x<=v[1]),x>v[1])))
