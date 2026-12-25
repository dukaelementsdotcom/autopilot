"""FIRST QUESTION: does a strategy's recent record tell its next trade? Only trades already closed count. 2022-2024"""
from pool import *; from scipy.stats import spearmanr
Z=build(); Z=Z[Z.t<ts("2025-01-01")].reset_index(drop=True)
for s,g in Z.groupby("strat"):
    if len(g)<150: continue
    i=g.i.values; b=g.b.values; y=g.y.values; o=np.argsort(b,kind="stable"); cb=b[o]; cy=np.cumsum(np.r_[0,y[o]]); n=np.searchsorted(cb,i,side="right")                      # closed at or before the signal hour
    for k in(5,10,20,40):
        q=n>=k; rec=(cy[n[q]]-cy[n[q]-k])/k; yy=y[q]; w=i[q]//168; hi=rec>0; d=pd.DataFrame(dict(w=w,y=yy,h=hi)); a,b_=100*yy[hi].mean(),100*yy[~hi].mean(); wk=d.groupby(["w","h"]).y.mean().unstack(); df=(wk[True]-wk[False]).dropna() if wk.shape[1]==2 else []
        print(f"{s:10s} last {k:2d} closed: after a good spell {a:+.2f}% ({hi.sum()}), after a bad one {b_:+.2f}% ({(~hi).sum()}); rank correlation {spearmanr(rec,yy)[0]:+.3f}",flush=True)
D_=Z.assign(d=Z.i//24).groupby(["d","strat"]).y.mean().unstack(); print("do their days move together?\n",D_.corr(min_periods=40).round(2).to_string()); print("yesterday -> today:",{c:round(D_[c].corr(D_[c].shift(1)),2) for c in D_})
