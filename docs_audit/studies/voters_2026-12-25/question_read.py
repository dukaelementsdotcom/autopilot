import numpy as np,pandas as pd,sys; sys.argv=["x"]; from question import pick,show,ts
Q=pd.read_parquet("/home/claude/op/question.parquet"); t=Q.t.values; coin=Q.coin.values; T0,T1=ts("2024-01-01"),ts("2025-01-01"); v=(t>=T0)&(t<T1-3*86400); x=t>=T1
from two_read import coin_ic
for q,hz in(("OLD",48),("BIG",48),("BEST",24)):
    W={}
    for sd in(1,-1):
        p,r=Q[f"{q}{sd}p"].values.astype(float),Q[f"{q}{sd}r"].values.astype(float); lo,hi=np.quantile(p[v],.5),p[v].max()
        for _ in range(25):                                    # the bar that gives two trades a day in 2024
            m=(lo+hi)/2; n=len(pick(t[v],coin[v],p[v],r[v],m,hz)); lo,hi=(m,hi) if n>2*363 else (lo,m)
        bar=(lo+hi)/2; n=f"{q} {'long' if sd>0 else 'short'}"; a=pick(t[v],coin[v],p[v],r[v],bar,hz); b=pick(t[x],coin[x],p[x],r[x],bar,hz); show(n+" 2024",t[v][a],r[v][a]); show(n+" 2025 - Nov 2026",t[x][b],r[x][b])
        for nm,s in(("2024",v),("exam",x)):
            z=coin_ic(pd.DataFrame({"t":t[s],"ret":r[s],"p":p[s]})[np.isfinite(r[s])],"p"); print(f"     which coin, {nm}: {z[0]:+.3f} (t {z[1]:+.1f})")
        W[sd]=(p,r)
    if q=="BEST":
        for nm,s in(("2024",v),("exam",x)):
            f=pd.DataFrame({"t":t[s],"pl":W[1][0][s],"rl":W[1][1][s],"ps":W[-1][0][s],"rs":W[-1][1][s]}).dropna(); f=f[f.t%86400==0]
            for k in(1,3,5):
                g=f.groupby("t"); L=f.loc[g.pl.rank(ascending=False,method="first")<=k].groupby("t").rl.mean(); S=f.loc[g.ps.rank(ascending=False,method="first")<=k].groupby("t").rs.mean(); show(f"PAIR top {k} a side, once a day, {nm}",L.index.values,((L+S)/2).values)
