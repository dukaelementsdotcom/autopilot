"""what follows a violent move: thirds of price-side readings, 2022-2024 only"""
from movers import *; from scipy.stats import rankdata
def fund_panel(X):
    c="/home/claude/op/fund.npy"
    if os.path.exists(c): return np.load(c)
    n=[str(x) for x in X["names"]]; A=np.zeros(X["c"].shape,"float32")
    for j,s in enumerate(n):
        for t,r in np.load(f"{F}/z/{s}USDT.npz")["f"]:
            i=int((t-T0)//H)
            if 0<=i<N: A[i,j]+=r
    np.save(c,A); return A
@njit
def sim(I,J,S,o,h,l,c,fu,tp,sl,hz):
    out=np.full(len(I),np.nan)
    for q in range(len(I)):
        t,j,s=I[q],J[q],S[q]; 
        if t+1+hz>=len(o) or not o[t+1,j]>0: continue
        p=o[t+1,j]; f=0.; r=np.nan
        for a in range(t+1,t+1+hz):
            if a>t+1: f-=s*fu[a,j]
            if not h[a,j]>0: continue
            r=s*(c[a,j]/p-1)
            if (s>0 and l[a,j]<=p*(1-sl)) or (s<0 and h[a,j]>=p*(1+sl)): r=-sl; break
            if (s>0 and h[a,j]>=p*(1+tp)) or (s<0 and l[a,j]<=p*(1-tp)): r=tp; break
        out[q]=r+f-.0025
    return out
def tw(r,t): q=np.isfinite(r); w=pd.Series(r[q]).groupby(t[q]//604800).sum(); return 100*r[q].mean(),w.mean()/w.std()*len(w)**.5
def feats(X,E,A):
    c,v,b,n,o,h,l=(X[k] for k in("c","v","b","n","o","h","l")); cv=np.cumsum(np.nan_to_num(v).astype(float),0); cb=np.cumsum(np.nan_to_num(b).astype(float),0); cn=np.cumsum(np.nan_to_num(n).astype(float),0); age=np.cumsum(np.isfinite(c),0); R=[]
    bt=list(X["names"]).index("BTC"); s=lambda C,i,j,k:C[i,j]-(C[i-k,j] if i>=k else 0)
    for i,j,sg,m in E:
        v24,v3=s(cv,i,j,24),s(cv,i,j,3); v7=s(cv,max(i-24,0),j,168)/7; hh=np.nanmax(h[i-23:i+1,j]); ll=np.nanmin(l[i-23:i+1,j]); w=c[max(i-24,0)-min(168,i-24):i-23,j]; c7=c[i-168,j] if i>=168 else np.nan; rr=np.diff(np.log(c[i-24:i+1,j]))
        R.append((m,c[i,j]/c[i-1,j]-1,c[i,j]/c[i-3,j]-1,v24/max(v7,1),v3/max(v24,1),v24,s(cb,i,j,24)/max(v24,1),s(cb,i,j,3)/max(v3,1),v24/max(s(cn,i,j,24),1),age[i,j],c[i,j]/c7-1,(c[i,j]-ll)/max(hh-ll,1e-12),A[i-23:i+1,j].sum(),A[i-7:i+1,j].sum(),c[i,bt]/c[i-24,bt]-1,np.nanmax(np.abs(rr))/max(np.nansum(np.abs(rr)),1e-9),(i+1)%24,c[i,j]/np.nanmax(h[max(0,i-720):i+1,j])-1))
    return pd.DataFrame(R,columns="move last1 last3 surge late vol24 take24 take3 size age move7d place toll24 toll8 btc24 jump hour fromhigh".split())
if __name__=="__main__":
    X=load(); A=fund_panel(X); E=[e for e in events(X) if ts("2022-01-01")<=e[0]*H+T0<CUT-3*86400]; D=feats(X,E,A); I=np.array([e[0] for e in E]); J=np.array([e[1] for e in E]); sg=np.array([e[2] for e in E]); t=I*H+T0
    for ex in((.10,.08,24),(.15,.10,48)):
        S=sim(I,J,-np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex); Lg=sim(I,J,np.ones(len(I)),X["o"],X["h"],X["l"],X["c"],A,*ex)
        for d in(1,-1):
            q=sg==d; print(f"== after {'+' if d>0 else '-'}20%, exit {ex}: n {q.sum()} short {tw(S[q],t[q])[0]:+.2f}% t {tw(S[q],t[q])[1]:+.1f} | long {tw(Lg[q],t[q])[0]:+.2f}% t {tw(Lg[q],t[q])[1]:+.1f}")
            for f in D:
                x=D[f].values[q]; k=np.isfinite(x); u=np.full(len(x),-1); u[k]=np.minimum((rankdata(x[k])/(k.sum()+1)*5).astype(int),4)
                print(f"  {f:9s} short by fifths "+" ".join("%+.2f(%+.1f)"%tw(S[q][u==a],t[q][u==a]) for a in range(5))+"  | long "+" ".join("%+.2f(%+.1f)"%tw(Lg[q][u==a],t[q][u==a]) for a in range(5)),flush=True)
