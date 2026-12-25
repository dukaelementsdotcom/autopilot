"""the calls as one account, marked every hour"""
from deep import *
_X=None
def XG():
    global _X
    if _X is None: X=load(); A=fund_panel(X); _X=(X["c"],X["o"],shields(X,A))
    return _X
def pick(D,P,sh,bar,a,b,places,acts=range(6),side=99):
    q=((D.t>=ts(a))&(D.t<ts(b)-3*86400)).values; d=D[q]; p=np.full((q.sum(),6),-9.); ac=list(acts); p[:,ac]=np.where(np.isfinite(P[q][:,ac]),P[q][:,ac],-9.); k=p.argmax(1); z=p[np.arange(len(p)),k]; I,J=d.i.values,d.j.values; Y=np.stack([target(d,m,sh) for m in range(6)],1); B=d[[f"b{m}" for m in range(6)]].values; op=[]; R=[]
    for n in np.lexsort((-z,I)):
        t=I[n]; op=[x for x in op if x[0]>=t+1]                                       # a trade that ends in bar b frees its place for the open of b+1
        s=ACTS[k[n]][0]
        if z[n]<bar or len(op)>=places or any(x[1]==J[n] for x in op) or sum(x[2]==s for x in op)>=side or not np.isfinite(Y[n,k[n]]): continue
        op.append((B[n,k[n]],J[n],s)); R.append((t,J[n],s,int(B[n,k[n]]),Y[n,k[n]],z[n]))
    return R
def account(R,sh,places,lev,tot=.30):
    """hourly equity; a place = tot/places of the account as margin at entry, times lev = dollars of coin (the shield is as large)"""
    c,o,G=XG(); eq=500.; pk=500.; dd=0; op=[]; q=0; t=R[0][0]; E=[]; end=max(x[3] for x in R)+1; R=sorted(R,key=lambda x:x[0])
    while t<=end:
        for x in [x for x in op if x[3]<=t]: eq+=x[6]*x[4]; op.remove(x)              # booked at the close of its last bar
        m=0.
        for x in op:
            cc=c[t,x[1]]; g=x[2]*((cc if cc>0 else x[7])/x[7]-1); m+=x[6]*(g+(0 if sh=="none" else -x[2]*(np.exp(G[sh][t]-G[sh][x[0]])-1)))
        v=eq+m; pk=max(pk,v); dd=max(dd,1-v/pk); E.append(v)
        if v<=5: return v,1.,np.array(E)
        while q<len(R) and R[q][0]<=t: x=R[q]; op.append((*x,v*tot/places*lev,o[t+1,x[1]])); q+=1
        t+=1
    return E[-1],dd,np.array(E)
def show(tag,R,sh,a,b,acc=((10,),),places=5):
    if len(R)<30: print(tag,"n",len(R)); return
    r=np.array([x[4] for x in R]); i=np.array([x[0] for x in R]); t=i*H+T0; s=np.array([x[2] for x in R]); m,tt=tw(r,t); nd=(ts(b)-ts(a))/86400; y=pd.to_datetime(t,unit="s"); hy=pd.Series(r).groupby([y.year,(y.month-1)//6]).mean(); g=[account(R,sh,places,l) for l in acc]
    print(f"{tag:34s} n {len(r):4d} on {7*len(np.unique(t//86400))/nd:.1f} d/wk won {100*(r>0).mean():.0f}% {m:+.2f}% (sd {100*r.std():.1f}, t {tt:+.1f}) halves {[float(round(100*v,1)) for v in hy]} long {100*r[s>0].mean() if (s>0).any() else 0:+.2f}({(s>0).sum()}) short {100*r[s<0].mean() if (s<0).any() else 0:+.2f} | "+" ".join(f"x{l}: ${x[0]:,.0f} fall {100*x[1]:.0f}%" for l,x in zip(acc,g)),flush=True)
if __name__=="__main__":
    a,b="2023-01-01","2025-01-01"; D=deep(); D=D[D.t<ts("2025-01-01")].reset_index(drop=True)
    for sh in("none","btc","ten"):
        P=np.load(f"/home/claude/op/d24_{sh}.npy")
        for nm,ac in(("all",range(6)),("10/8/24",(0,1)),("15/8/48",(2,3)),("8/4/24",(4,5))):
            for bar in(.005,.01,.015): show(f"{sh} {nm} 5pl bar {100*bar:g}%",pick(D,P,sh,bar,a,b,5,ac),sh,a,b,(5,10))
