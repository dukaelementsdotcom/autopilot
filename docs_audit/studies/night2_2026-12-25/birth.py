"""newborn contracts. Hourly, funding as charged, 0.20% cost (fees + slippage) a round trip"""
import sys; sys.path.insert(0,"/home/claude/autopilot/docs_audit/studies/brandnew_2026-12-24"); from base import *
CUT=ts("2025-01-01"); COST=.002
def born():
    c=F+"/born.pkl"; import pickle
    if os.path.exists(c): return pickle.load(open(c,"rb"))
    out=[]
    for f in sorted(os.listdir(F+"/z")):
        s=f[:-8]; z=np.load(f"{F}/z/{f}"); k=z["k"]
        if len(k)<30 or k[0,0]<ts("2021-01-15"): continue
        n=int(min((k[-1,0]-k[0,0])//H+1,24*75)); K=np.full((n,7),np.nan); i=((k[:,0]-k[0,0])//H).astype(int); q=i<n; K[i[q]]=k[q,1:8]; g=z["f"]; fu=np.zeros(n); 
        for t,r in g:
            m=int((t-k[0,0])//H)
            if 0<=m<n: fu[m]+=r                     # charged at the start of that hour
        out.append((k[0,0],s,K,fu,s in NOT))
    pickle.dump(out,open(c,"wb")); return out
def short(K,fu,e,tp,sl,hz):
    """short at the open of hour e; stop first"""
    if e+2>=len(K) or not K[e,0]>0: return None
    p=K[e,0]; f=0.
    for a in range(e,min(e+hz,len(K))):
        if a>e: f+=fu[a]
        if not K[a,1]>0: continue
        if K[a,1]>=p*(1+sl): return -sl-COST+f,a-e+1
        if K[a,2]<=p*(1-tp): return tp-COST+f,a-e+1
    return 1-K[a,3]/p-COST+f if K[a,3]>0 else -COST+f,a-e+1
def show(tag,R,yrs=False):
    if len(R)<20: print(f"{tag:52s} n {len(R)}"); return
    r=np.array([x[1] for x in R]); t=np.array([x[0] for x in R]); w=pd.Series(r).groupby(t//604800).sum(); y=pd.to_datetime(t,unit="s").year; g=np.mean(np.log(np.maximum(1+3*r,.01)))
    print(f"{tag:52s} n {len(r):4d} days {len(np.unique(t//86400)):4d} won {100*(r>0).mean():.0f}% net {100*r.mean():+.2f}% t {w.mean()/w.std(ddof=1)*len(w)**.5:+.2f} growth a trade at 30%x10 {100*g:+.1f}% | {[(int(a),round(100*r[y==a].mean(),2)) for a in sorted(set(y))]}",flush=True)
if __name__=="__main__":
    B=[b for b in born() if b[0]<CUT and not b[4]]; print("newborns before 2025",len(B))
    print("average short for 24 h by age in days (no stop):")
    for d in(0,1,2,3,5,7,10,14,21,30,45,60):
        R=[(b[0]+(d*24+1)*H,*short(b[2],b[3],d*24+1,9.,9.,24)) for b in B if len(b[2])>d*24+30 and short(b[2],b[3],d*24+1,9.,9.,24)]; show(f"  age {d} d",R)
    for e in(1,2,4,8,12,24):
        for ex in((.05,.05,12),(.05,.05,24),(.10,.05,24),(.10,.05,48),(.15,.05,72),(.10,.08,48)):
            R=[(b[0]+e*H,*x) for b in B for x in [short(b[2],b[3],e,*ex)] if x]; show(f"short at hour {e}, {100*ex[0]:.0f}/{100*ex[1]:.0f}/{ex[2]}",R)
