from load import *; from numba import njit
half=T.groupby("coin").half.median(); HALF=half.to_dict(); HM=float(half.median())
def panel():
    import os; d=pd.concat([pd.read_parquet(f) for f in ("m0.parquet","m1.parquet") if os.path.exists(f)]).drop_duplicates(["coin","t"]); t0=int(d.t.min()); n=(int(d.t.max())-t0)//60+1; P={}
    for c,g in d.groupby("coin"): a=np.full((n,4),np.nan); a[((g.t.values-t0)//60)]=g[["o","h","l","c"]].values; P[c]=a
    return t0,P
@njit
def one(a,i0,e,sd,stp,tp,hold,arm,first,keep,trail,half,chk):
    """the lab's walk: arm = gain that arms the moving stop (0 = never), first = where the stop goes, keep = share of the best gain kept, trail = or a fixed distance below the best. returns r net, how, minutes, mfe, mae"""
    lock=-stp; armed=False; best=0.; mfe=0.; mae=0.; n=len(a); FT,FM,D=.0005,.0002,.0002; last=e
    for k in range(hold):
        i=i0+k
        if i>=n: return np.nan,9,k,mfe,mae
        o,h,l,c=a[i]
        if not np.isfinite(o): continue
        lo,hi=(l/e-1,h/e-1) if sd>0 else (1-h/e,1-l/e)
        if lo<=lock+1e-12:
            lev=e*(1+sd*lock); px=min(lev,o) if sd>0 else max(lev,o); g=sd*(px/e-1); return g-FT-(FT+half+D),(2 if armed else 1),k,max(mfe,sd*(o/e-1)),min(mae,g)
        mae=min(mae,lo)
        if tp>0 and hi>=tp-1e-12: return tp-FT-FM,0,k,max(mfe,tp),mae
        mfe=max(mfe,hi); best=max(best,hi); last=c
        if arm>0 and (i+1)%chk==0:
            if not armed:
                if best>=arm-1e-12: armed=True; lock=first
            else: lock=max(lock,keep*best,best-trail)
    return sd*(last/e-1)-FT-(FT+half+D),3,hold,mfe,mae
SH=dict(MICRO=dict(k=1.5,lo=.0035,hi=.012,tp=.006,hold=120),MID=dict(k=3,lo=.008,hi=.03,tp=.025,hold=2880),RUNNER=dict(k=3,lo=.008,hi=.03,tp=.05,hold=4320,arm=.015,first=.003,keep=.5),RUNFIX=dict(k=3,lo=.008,hi=.03,tp=.05,hold=4320))
def run(P,t0,D,sh,at="te",delay=60):
    """D: coin, sd, te, sig -> frame of results. enters at the open of the first minute that starts delay seconds or more after the bar's close"""
    R=np.full((len(D),5),np.nan)
    for q,(c,sd,te,sg) in enumerate(zip(D.coin,D.sd,D[at],D.sig)):
        if c not in P or not np.isfinite(sg): continue
        a=P[c]; i=int(-(-(te+delay-t0)//60))
        if i<0 or i>=len(a) or not np.isfinite(a[i,0]): continue
        h=min(HALF.get(c,HM),.0015); e=a[i,0]*(1+sd*(h+.0002)); st=float(np.clip(sh["k"]*sg,sh["lo"],sh["hi"])); arm=sh.get("arm",0); arm=arm if arm>=0 else -arm*sg; tp=sh["tp"]; tp=tp if tp>=0 else -tp*sg; tr=sh.get("trail",9.); tr=tr if tr>=0 else -tr*sg
        R[q]=one(a,i,e,sd,st,tp,sh["hold"],arm,sh.get("first",0.),sh.get("keep",-9.),tr,h,sh.get("chk",5))
    return pd.DataFrame(R,columns=["r","how","min","mfe","mae"],index=D.index)
def vols(D,k5):
    G={c:(g.t.values,np.log(g.c.values)) for c,g in k5.groupby("coin")}; out=[]
    for c,te in zip(D.coin,D.te):
        if c not in G: out.append(np.nan); continue
        t,l=G[c]; j=np.searchsorted(t,te-300,side="right"); x=np.diff(l[max(0,j-288):j]); out.append(np.std(x,ddof=1)*12**.5 if len(x)>=144 else np.nan)
    return np.array(out)
def acct(D,r,mins,slots=3,L=20):
    """one account: 30% margin, slots places, one per coin, in time order; returns end from 500, deepest fall, trades"""
    o=np.argsort(D.te.values,kind="stable"); eq=500.; op=[]; pk=500.; dd=0.; n=0; ex=[]
    for q in o:
        te=D.te.values[q]; 
        for x in sorted([x for x in op if x[0]<=te]): eq+=x[1]; op.remove(x); pk=max(pk,eq); dd=max(dd,1-eq/pk)
        if not np.isfinite(r[q]) or len(op)>=slots or any(x[2]==D.coin.values[q] for x in op) or eq<=1: continue
        n+=1; op.append((te+60*mins[q],max(.3*eq*L*r[q],-.3*eq),D.coin.values[q]))
    for x in sorted(op): eq+=x[1]; pk=max(pk,eq); dd=max(dd,1-eq/pk)
    return eq,dd,n
