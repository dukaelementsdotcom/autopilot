from disbelief import *
from scipy.stats import t as T_
X=load(); A=fund_panel(X); a,b="2025-01-01","2026-12-01"; ex=(.20,.05,72); P=[]
for nm,l in (("DISBELIEF-STEPS",(.15,.20,.30,.45)),("DISBELIEF-20",(.20,))):
    D=signals(X,l,a,b,.7); R,t=line(nm,X,A,D,ex,a,b); line("  at 0.5% costs",X,A,D,ex,a,b,1,.005); k=np.isfinite(R[:,0]); w=pd.Series(R[k,0]).groupby(t[k]//604800).sum(); P.append(T_.sf(w.mean()/w.std()*len(w)**.5,len(w)-1)); y=pd.to_datetime(t[k],unit="s").year; print("   p",round(P[-1],5),"by year",{int(q):round(100*R[k,0][y==q].mean(),2) for q in(2025,2026)})
    np.save(f"/home/claude/op/{nm}.npy",np.c_[t,D.j.values,R])
    c=f"/home/claude/op/sig_{'_'.join(str(int(100*z)) for z in l)}_{a}_{b}.pkl"; Z=pd.read_pickle(c); Z=Z[np.exp(Z.crowd)>.9].reset_index(drop=True); line("  CONTROL ratio above 0.9",X,A,Z,ex,a,b)
s=sorted(P); print("Holm",round(min(1,2*s[0]),5),round(min(1,max(2*s[0],s[1])),5))
