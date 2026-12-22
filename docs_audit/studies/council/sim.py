import numpy as np, json
H=3600; DAY=86400
def load(p="/tmp/council/labtest.npz"):
    z=np.load(p,allow_pickle=False); m=json.loads(str(z["meta"])); d={k:z[k] for k in("c","t","O","H","L","C","dvol","qv")}; return m,d,z
def grid(m,d):
    """[coin,hour] arrays on one hourly grid; row index grid"""
    t0=int(d["t"].min()); nh=int((d["t"].max()-t0)//H)+1; nc=len(m["coins"]); k=((d["t"]-t0)//H).astype(int); G={}
    for q in("O","H","L","C","dvol","qv"): a=np.full((nc,nh),np.nan,np.float32); a[d["c"],k]=d[q]; G[q]=a
    r=np.full((nc,nh),-1,np.int64); r[d["c"],k]=np.arange(len(k)); G["row"]=r; return t0,nh,G
def cap(hr):
    nx=np.where(hr<7,7,np.where(hr<13,13,np.where(hr<21,21,24))); return np.clip(nx-hr,4,12)
def outcome(t0,G,side,T=.01125,delay=1,stopk=None,hold=None):
    """Blitz's real question for every coin-hour: signal at hour k, filled at the open of k+delay. returns gross return, exit hour index, hit"""
    nc,nh=G["O"].shape; stp=np.clip(1.25*G["dvol"],.015,.04); hr=((t0//H)+np.arange(nh))%24; hc=cap(hr) if hold is None else np.full(nh,hold)
    e=np.full((nc,nh),np.nan,np.float32); e[:,:nh-delay]=G["O"][:,delay:]; ret=np.full((nc,nh),np.nan,np.float32); xt=np.zeros((nc,nh),np.int32); hit=np.zeros((nc,nh),bool); op=np.isfinite(e)&np.isfinite(stp)
    last=e.copy()
    for j in range(delay,int(hc.max())+0+1):
        act=op&(j<hc)[None,:]
        if not act.any(): break
        hi=np.full((nc,nh),np.nan,np.float32); lo=hi.copy(); cl=hi.copy(); hi[:,:nh-j]=G["H"][:,j:]; lo[:,:nh-j]=G["L"][:,j:]; cl[:,:nh-j]=G["C"][:,j:]
        with np.errstate(invalid="ignore"):
            sl=act&((lo<=e*(1-stp)) if side>0 else (hi>=e*(1+stp))); tp=act&((hi>=e*(1+T)) if side>0 else (lo<=e*(1-T))); both=sl&tp; sl&=~both; tp&=~both
            both_n=int(both.sum()); ob=np.full((nc,nh),np.nan,np.float32); ob[:,:nh-j]=G["O"][:,j:]
        ret[both]=(side*(ob/e-1))[both]; outcome.amb=getattr(outcome,"amb",0)+both_n      # target and stop in the same hour: unknown order, so the trade is worth what it was worth when the hour opened (neutral)
        tpx=tp|both; ret[sl]=-stp[sl]; ret[tp]=T; hit|=tp; col=np.broadcast_to(np.arange(nh)[None,:]+j,(nc,nh)); xt[sl|tpx]=col[sl|tpx]; op&=~(sl|tpx)
        ok=act&op&np.isfinite(cl); last[ok]=cl[ok]
        end=op&(j+1>=hc)[None,:]; r=side*(last/e-1); ret[end]=r[end]; xt[end]=col[end]; op&=~end
    return ret,xt,hit,stp
def stream(score,ret,xt,lo,hi,need,allow=None):
    """one trade at a time. score [side(2),coin,hour] expected value; each free hour take the best above need. returns arrays (hour, coin, side, ret)"""
    s=np.where(np.isfinite(ret)&np.isfinite(score),score,-9.); 
    if allow is not None: s=np.where(allow,s,-9.)
    n=s.shape[2]; f=s.reshape(-1,n); bi=f.argmax(0); bv=f[bi,np.arange(n)]; k=lo; out=[]; nc=s.shape[1]
    while k<hi:
        if bv[k]>need: sd,c=divmod(int(bi[k]),nc); out.append((k,c,sd,ret[sd,c,k])); k=int(xt[sd,c,k])+1       # the exit hour is known at its end; next look then
        else: k+=1
    return np.array(out) if out else np.zeros((0,4))
def report(tr,t0,days,fee,label="",seed=0,lev=6.0):
    if not len(tr): return f"{label}: no trades"
    r=tr[:,3]-fee; eq=np.cumprod(np.maximum(1+lev*r,.01)); pk=np.maximum.accumulate(np.r_[1,eq]); dd=(1-np.r_[1,eq]/pk).max(); w=((t0//H+tr[:,0])//168).astype(int); u=np.unique(w); S=np.array([r[w==x].sum() for x in u]); N=np.array([(w==x).sum() for x in u]); rg=np.random.default_rng(seed); ix=rg.integers(0,len(u),(2000,len(u))); b=S[ix].sum(1)/N[ix].sum(1)
    return f"{label:44s} n={len(r):5d} {len(r)/days:4.1f}/day long {np.mean(tr[:,2]==0)*100:3.0f}% win {np.mean(r>0)*100:4.1f}% avg {r.mean()*100:+.3f}% (5%..95% {np.percentile(b,5)*100:+.3f}..{np.percentile(b,95)*100:+.3f}) p0={np.mean(b<=0):.3f} | log growth/trade {np.mean(np.log(np.maximum(1+lev*r,.01)))*100:+.2f}% fall {dd*100:.0f}%"
