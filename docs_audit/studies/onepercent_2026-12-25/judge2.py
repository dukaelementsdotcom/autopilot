from disbelief import *; from scipy.stats import t as T_; import cradle as CR, birth as BB
P=[]; OUT={}
def crad(a,b):
    B=[x for x in BB.born() if not x[4] and len(x[2])>30 and ts(a)<=x[0]<ts(b)]; R=[]
    for x in B:
        f=CR.reads(x); toll,cr=f[6],f[7]
        if toll>0 and cr>0: s=BB.short(x[2],x[3],24,.15,.05,72); R.append((x[0]//H*H+24*H,s[0],s[1],x[1])) if s else 0
    return R
def rep2(tag,r,t,a,b):
    m,tt=tw(r,t); w=pd.Series(r).groupby(t//604800).sum(); p=T_.sf(w.mean()/w.std()*len(w)**.5,len(w)-1); y=pd.to_datetime(t,unit="s"); hy=pd.Series(r).groupby([y.year,(y.month>6).astype(int)]).mean(); print(f"{tag:22s} {a[:4]}: n {len(r)} on {7*len(np.unique(t//86400))/((ts(b)-ts(a))/86400):.1f} days a week, won {100*(r>0).mean():.0f}%, a trade {m:+.2f}% (t {tt:+.1f}, p {p:.4f}) half-years {[float(round(100*v,1)) for v in hy]}",flush=True); return p
X=load(); A=fund_panel(X)
for a,b in(("2022-01-01","2025-01-01"),("2025-01-01","2026-12-01")):
    D=pd.read_pickle(f"/home/claude/op/sig_20_{a}_{b}.pkl"); D=D[np.exp(D.crowd)>2].reset_index(drop=True); R,t=line("FULL BOAT",X,A,D,(.10,.08,24),a,b,-1); k=np.isfinite(R[:,0]); p1=rep2("FULL BOAT",R[k,0],t[k],a,b)
    c=crad(a,b); r2=np.array([x[1] for x in c]); t2=np.array([x[0] for x in c]).astype(np.int64); p2=rep2("CROWDED CRADLE",r2,t2,a,b)
    if a[:4]=="2025": s=sorted([p1,p2]); print("Holm",round(min(1,2*s[0]),4),round(min(1,max(2*s[0],s[1])),4)); np.savez("/home/claude/op/judge2.npz",tb=t[k],rb=R[k],jb=D.j.values[k],tc=t2,rc=r2,hc=[x[2] for x in c])
