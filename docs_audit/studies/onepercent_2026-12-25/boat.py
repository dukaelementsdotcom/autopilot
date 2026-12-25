from disbelief import *
import pickle
X=load(); A=fund_panel(X); a,b="2022-01-01","2025-01-01"; D=pd.read_pickle(f"/home/claude/op/sig_20_{a}_{b}.pkl").reset_index(drop=True) if os.path.exists(f"/home/claude/op/sig_20_{a}_{b}.pkl") else None
r=np.exp(D.crowd); print("SHORT after the 20% step, by ratio and exit")
EX=((.10,.08,24),(.10,.05,24),(.15,.08,48),(.20,.08,72),(.08,.08,12),(.10,.15,24),(.20,.15,72))
for lo,hi in((1.7,2.),(2.,2.5),(2.5,3.),(3.,99),(2.,99),(2.5,99)):
    for ex in EX: line(f"ratio {lo}-{hi}",X,A,D[(r>=lo)&(r<hi)].reset_index(drop=True),ex,a,b,-1)
F_=pd.read_pickle("/home/claude/op/f24.pkl"); q=np.exp(F_.crowd.values)>2; Z=F_[q].reset_index(drop=True); I,J=Z.i.values,Z.j.values; t=I*H+T0; s=sim(I,J,-np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,.10,.08,24); s2=sim(I,J,-np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,.20,.08,72)
print("inside ratio>2, n",len(Z))
for f in Z:
    if f in("i","j"): continue
    x=Z[f].values; u=np.nanpercentile(x,[33,67]); g=[x<=u[0],(x>u[0])&(x<=u[1]),x>u[1]]; print(f"  {f:11s} thirds 10/8/24 "+" ".join("%+.2f(%+.1f)"%tw(s[k],t[k]) for k in g)+" | 20/8/72 "+" ".join("%+.2f(%+.1f)"%tw(s2[k],t[k]) for k in g))
