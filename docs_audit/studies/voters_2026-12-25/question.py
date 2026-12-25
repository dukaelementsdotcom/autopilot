"""same voters, same years, a different question (README part 2)"""
import sys; sys.path.insert(0,"../arbiter_wide_2026-12-24"); from replica import *
from sklearn.ensemble import HistGradientBoostingClassifier as HGB; from sklearn.linear_model import LogisticRegression
EX=max(0,.002-C.FEE); T0,T1=ts("2024-01-01"),ts("2025-01-01"); lg=lambda p:np.log(np.clip(p,1e-3,1-1e-3)/(1-np.clip(p,1e-3,1-1e-3)))
def load():
    P=pd.read_parquet(D+"core.parquet"); J=judge(P); m=np.isfinite(J.dvol)&np.isfinite(J.O)&(J.t%10800==0)&~P.coin.isin(C.DEAD).values&(J.t<G1-3*86400); r=np.flatnonzero(m); return P,J,r
def ask(J,r,q,sd):
    n=len(r)
    if q=="OLD": return RF.barrier(J,r,sd,.02,RF.stop_pct(J.dvol[r]),48)
    if q=="BIG": return RF.barrier(J,r,sd,.06,np.full(n,.03),48)
    k=np.minimum(r+23,J.last[r]); f=J.Cl[k]/J.O[r]-1; g=pd.Series(sd*f).groupby(J.t[r]).rank(pct=True).values; return (g>.8).astype(float),RF.barrier(J,r,sd,.5,np.full(n,.08),24)[1]
def pick(t,coin,p,ret,bar,hz=48,places=6):
    out=[]; free={}; openu=[]; o=np.lexsort((-p,t))
    for i in o:
        if p[i]<bar or not np.isfinite(ret[i]): continue
        openu=[u for u in openu if u>t[i]]
        if len(openu)>=places or free.get(coin[i],0)>t[i]: continue
        out.append(i); free[coin[i]]=t[i]+hz*3600; openu.append(t[i]+hz*3600)
    return np.array(out,int)
def show(nm,t,x):
    if len(x)<20: print(nm,"only",len(x)); return
    d=pd.Series(x).groupby(t//86400).mean(); y=pd.to_datetime(t,unit="s").year; print(f"{nm:34s} trades {len(x):5d} days/week {7*len(d)/((t.max()-t.min())/86400+1):.1f} won {100*np.mean(x>0):.0f}% each {100*x.mean():+.2f}% day t {d.mean()/d.std(ddof=1)*len(d)**.5:+.1f} | "+" ".join(f"{u}: {100*x[y==u].mean():+.2f}% ({(y==u).sum()})" for u in sorted(set(y))),flush=True)
if __name__=="__main__":
    B=pickle.load(open(D+"brain.pkl","rb"))["fams"]; P,J,r=load(); t=J.t[r]; coin=J.coin[r]; a=np.flatnonzero(t<T0-3*86400); b=np.flatnonzero((t>=T0)&(t<T1-3*86400)); X={f:RF._X(P,r,c) for f,c in B.items()}; print("teach",len(a),"count",len(b),"exam",int((t>=T1).sum()),"fee added",EX,flush=True); K={"t":t,"coin":coin}
    for q in("OLD","BIG","BEST"):
        for sd in(1,-1):
            y,ret=ask(J,r,q,sd); ok=np.isfinite(ret); aa=a[ok[a]]; V=np.column_stack([lg(HGB(max_iter=150,learning_rate=.05,max_leaf_nodes=15,min_samples_leaf=300,l2_regularization=1.,early_stopping=False,random_state=0).fit(x[aa],y[aa]).predict_proba(x)[:,1]) for x in X.values()])
            c=LogisticRegression(C=.5,max_iter=500).fit(V[b],y[b]); K[f"{q}{sd}p"]=c.predict_proba(V)[:,1].astype("f4"); K[f"{q}{sd}r"]=(ret-EX).astype("f4"); K[f"{q}{sd}y"]=y.astype("i1"); [K.__setitem__(f"{q}{sd}v_{f}",V[:,i].astype("f4")) for i,f in enumerate(X)]; print(q,sd,"usual answer",round(float(y[aa].mean()),3),"weights",dict(zip(X,np.round(c.coef_[0],2))),int(time.time()),flush=True)
    pd.DataFrame(K).to_parquet("/home/claude/op/question.parquet")
