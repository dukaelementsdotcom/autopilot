from big import *
LG=[k for k,(s,e) in enumerate(ACTS) if s>0]; SH=[k for k,(s,e) in enumerate(ACTS) if s<0]
class World:
    def __init__(w,X,A,G): w.h,w.l=X["h"],X["l"]; w.c,w.o,w.cf,w.G=X["c"],X["o"],np.cumsum(np.nan_to_num(A).astype("float32"),0),G["ten"]
    def legs(w,h,L,hz):
        """hourly worth of equal-dollar legs [(coin, side)], after 0.25% costs a leg, tolls counted; coin -1 = the ten"""
        out=np.zeros(hz)
        for j,s in L:
            if j<0: out+=s*(np.exp(w.G[h+1:h+1+hz]-w.G[h])-1)-.0025; continue
            e=w.o[h+1,j]; p=pd.Series(w.c[h+1:h+1+hz,j]).ffill().fillna(e).values; out+=s*(p/e-1)-s*(w.cf[h+1:h+1+hz,j]-w.cf[h,j])-.0025
        return out/len(L)
def worst(w,h,L,hz):
    out=np.zeros(hz)
    for j,s in L: e=w.o[h+1,j]; q=(w.l if s>0 else w.h)[h+1:h+1+hz,j]; p=pd.Series(q).ffill().fillna(e).values; out+=s*(p/e-1)-s*(w.cf[h+1:h+1+hz,j]-w.cf[h,j])-.0025
    return out/len(L)
def drafts(D,W,a,b):
    q=((D.t>=ts(a))&(D.t<ts(b)-3*86400)).values&np.isfinite(W).all(1); I=D.i.values[q]; J_=D.j.values[q]; l=W[q][:,LG].max(1); s=W[q][:,SH].max(1); g=pd.Series(np.arange(len(I))).groupby(I).indices; return {int(h):(J_[x],l[x],s[x]) for h,x in g.items()}
def simulate(w,DR,kind,k,tp,top,hz=48,rnd=None,die=.14,harsh=False,late=0,cost=0.):
    hist=[]; free=-1; T=[]
    for h in sorted(DR):
        j,l,s=DR[h]
        if len(j)<20: continue
        if kind=="DUEL": ol=np.argsort(-l)[:k]; os_=np.argsort(-s); os_=[x for x in os_ if x not in ol][:k]; sc=l[ol].mean()+s[os_].mean(); L=[(j[x],1) for x in ol]+[(j[x],-1) for x in os_]
        else:
            m=np.maximum(l,s); x=int(np.argmax(m)); sc=m[x]; sd=1 if l[x]>=s[x] else -1; L=[(j[x],sd),(-1,-sd)]
        old=[v for u,v in hist if u>=h-90*24]; hist.append((h,sc))
        if len(old)<60 or sc<np.quantile(old,top) or h<free or h+hz+2>=len(w.c): continue
        if rnd is not None: r=rnd.choice(len(j),sum(x>=0 for x,_ in L),replace=False); r=iter(r); L=[(j[next(r)],sd) if x>=0 else (x,sd) for x,sd in L]
        p=w.legs(h+late,L,hz)-cost; pw=worst(w,h+late,L,hz)-cost if harsh else p; hit=np.flatnonzero(p>=tp) if tp else []; dead=np.flatnonzero(pw<=-die); e=hz-1
        if len(hit): e=hit[0]
        gone=len(dead)>0 and dead[0]<=e
        if gone: e=dead[0]
        T.append((h,h+1+e,float(p[e]) if not gone else (-.1667 if die>.1 else -.05),gone,float(p[:e+1].min()))); free=h+1+e
    return T
def report(nm,T,show=True):
    r=np.array([t[2] for t in T]); wi=[(t[0]*H+T0)//604800 for t in T]; wk=pd.Series(r).groupby(wi).sum(); t_=wk.mean()/wk.std()*len(wk)**.5; eq=1.; pk=1.; dd=0; M={}; y=pd.to_datetime([t[0]*H+T0 for t in T],unit="s")
    for t,x,d in zip(T,r,y): low=eq*(1+6*t[4]); eq*=max(1+6*x,0.001); dd=max(dd,1-min(low,eq)/pk); pk=max(pk,eq); m=d.to_period("M"); M[m]=M.get(m,1.)*max(1+6*x,.001)
    mm=np.array(list(M.values())); wks=(T[-1][0]-T[0][0])/168
    if show: print(f"{nm:40s} {len(T):4d}, {len(T)/wks:.1f}/week | won {np.mean(r>0):.0%} | {100*r.mean():+.2f}% = {2000*r.mean():+.0f}% on margin | t {t_:.1f} | "+" ".join(f"{yy} {100*r[y.year==yy].mean():+.2f}" for yy in sorted(set(y.year)))+f" | worst {100*r.min():.0f}% | gone {sum(t[3] for t in T)} | month x{eq**(1/max(len(mm),1)):.2f}, middle {np.median(mm):.2f}, best {mm.max():.1f}, up {np.mean(mm>1):.0%} | fall {100*dd:.0f}%",flush=True)
    return r.mean(),t_,eq**(1/max(len(mm),1)),dd
if __name__=="__main__":
    a,b="2023-01-01","2025-01-01"; X=load(); m=(ts("2025-01-10")-T0)//H; X={k:X[k][:m] for k in("c","o","h","l","v")}|{"names":X["names"]}; A=fund_panel(X)[:m]; G=shields(X,A); w=World(X,A,G); del X; gc.collect(); D=pd.read_pickle("/home/claude/op/fac_DRAFT24.pkl")[["i","j","t"]]; DR=drafts(D,np.load("/home/claude/op/fac_DRAFT24.npy"),a,b)
    for top in(.5,.75):
        for kind,ks,tps in(("DUEL",(1,2,4),(.025,.05,None)),("SHIELDED",(1,),(.05,.10,None))):
            for k in ks:
                for tp in tps:
                    n=f"{kind} {k}v{k if kind=='DUEL' else 'ten'} target {'none' if not tp else f'{100*tp:g}%'} best {int(100*(1-top))}%"; report(n,simulate(w,DR,kind,k,tp,top)); c=[report("",simulate(w,DR,kind,k,tp,top,rnd=np.random.default_rng(s)),False)[0] for s in range(5)]; print(f"      random coins {100*np.mean(c):+.2f}% (best {100*max(c):+.2f})",flush=True)
    del w,G,A; gc.collect(); B=pd.read_pickle("/home/claude/op/big24.pkl"); print([c for c in CT if "vol" in c or "sd" in c or "sig" in c])
