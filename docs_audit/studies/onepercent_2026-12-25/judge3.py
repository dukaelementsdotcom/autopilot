from sheriff2 import *; from scipy.stats import t as T_
D=table(); a,b="2025-01-01","2026-12-01"; c="/home/claude/op/m26_ALL.npy"
P=np.load(c) if os.path.exists(c) else walk(D,OWN+HOLD,a,"2027-01-01"); np.save(c,P); ps=[]
for nm,pl,ac in(("SHERIFF-2",2,(0,1,2,3)),("SHERIFF-LONG",3,(0,2))):
    R=book2(D,P,.01,a,b,pl,ac); tell(nm,R,a,b); r=np.array([x[1] for x in R]); t=np.array([x[0] for x in R]); w=pd.Series(r).groupby(t//604800).sum(); ps.append(T_.sf(w.mean()/w.std()*len(w)**.5,len(w)-1)); y=pd.to_datetime(t,unit="s").year; print("   p",round(ps[-1],4),{int(q):round(100*r[y==q].mean(),2) for q in(2025,2026)}); np.save(f"/home/claude/op/{nm}.npy",np.array(R,float))
s=sorted(ps); print("Holm",round(min(1,2*s[0]),4),round(min(1,max(2*s[0],s[1])),4))
for bar in(0,.005,.01,.015,.02,.03): tell(f"all calls, bar {100*bar:g}%",book(D,P,bar,a,b),a,b)
