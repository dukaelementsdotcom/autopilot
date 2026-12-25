"""read the two years of votes: README part 1, questions 1, 2 and 4"""
import numpy as np,pandas as pd; from scipy.stats import spearmanr,rankdata
if __name__=="__main__": Z=pd.read_parquet("/home/claude/op/voters2y.parquet"); Z=Z[np.isfinite(Z.ret)]; T=1735689600; V=[c for c in Z if c.startswith("v_")]
def tt(x): x=x[np.isfinite(x)]; return x.mean(),x.mean()/x.std(ddof=1)*len(x)**.5
def coin_ic(d,c):
    a=d.groupby("t")[c].rank(); b=d.groupby("t").ret.rank(); g=pd.DataFrame({"t":d.t,"a":a-a.groupby(d.t).transform("mean"),"b":b-b.groupby(d.t).transform("mean")}); g["ab"],g["aa"],g["bb"]=g.a*g.b,g.a**2,g.b**2; s=g.groupby("t")[["ab","aa","bb"]].sum(); r=(s.ab/np.sqrt(s.aa*s.bb)).replace([np.inf,-np.inf],np.nan); return tt(r.groupby(r.index//86400).mean().values)
for sd,n in(((1,"LONG"),(-1,"SHORT")) if __name__=="__main__" else ()):
    for lab,q in(("2024 (counting year)",Z.t<T),("2025 - Nov 2026",Z.t>=T)):
        d=Z[(Z.side==sd)&q]; print(f"\n{n} {lab}: {len(d)} votes, usual result {100*d.ret.mean():+.2f}%, hit {100*d.y.mean():.0f}%")
        dd=d.groupby(d.t//86400)[V+["p","ret"]].mean()
        for c in V+["p"]:
            a=coin_ic(d,c); w=spearmanr(dd[c],dd.ret); hi=d[c]>=d[c].quantile(.95); day=d[hi].groupby(d.t//86400).ret.mean().values; u=tt(day)
            print(f"  {c[2:] if c!='p' else 'ARBITER':12s} which coin {a[0]:+.3f} (t {a[1]:+.1f}) | which day {w[0]:+.2f} (p {w[1]:.3f}) | its surest 5%: said {100*d.loc[hi,c].mean():.0f}% hit {100*d.loc[hi,'y'].mean():.0f}% each {100*d.loc[hi,'ret'].mean():+.2f}% (day t {u[1]:+.1f})")
