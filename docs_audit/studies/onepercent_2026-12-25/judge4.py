from shield import *; from scipy.stats import t as T_
a,b="2025-01-01","2026-12-01"; D=deep(); c="/home/claude/op/d26_ten.npy"
if os.path.exists(c): P=np.load(c)
else: P=walk2(D,"ten",a,"2027-01-01"); np.save(c,P)
R=pick(D,P,"ten",.01,a,b,8,range(6),4); show("FROZEN: ten, 8 places, 4 a side",R,"ten",a,b,(5,10),8); r=np.array([x[4] for x in R]); t=np.array([x[0] for x in R])*H+T0; w=pd.Series(r).groupby(t//604800).sum(); y=pd.to_datetime(t,unit="s").year; print("p",T_.sf(w.mean()/w.std()*len(w)**.5,len(w)-1),{int(q):round(100*r[y==q].mean(),2) for q in(2025,2026)})
import pickle; pickle.dump(R,open("/home/claude/op/shield26.pkl","wb"))
print("beside it:")
for bar in(.005,.0075,.0125,.015): show(f"bar {100*bar:g}%",pick(D,P,"ten",bar,a,b,8,range(6),4),"ten",a,b,(5,10),8)
show("costs 0.25% higher",[(*x[:4],x[4]-.0025,x[5]) for x in R],"ten",a,b,(5,10),8)
rng=np.random.default_rng(0)
for z in range(2): Q=P.copy(); m=np.isfinite(Q[:,0]); Q[m]=Q[m][rng.permutation(m.sum())]; show(f"PLACEBO {z}",pick(D,Q,"ten",.01,a,b,8,range(6),4),"ten",a,b,(5,10),8)
