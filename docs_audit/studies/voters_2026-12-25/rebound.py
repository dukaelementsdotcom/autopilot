import sys; sys.path.insert(0,"../arbiter_wide_2026-12-24"); from replica import *
from scipy.stats import t as Tt
S10=[c for c in "ETH SOL XRP DOGE ADA AVAX LINK LTC DOT BCH".split()]; COST=.0045; T1=ts("2025-01-01")
P=pd.read_parquet(D+"core.parquet",columns=["coin","t","px","_hi","_lo","_cl","r24","p_r24","p_stab7","p_oiz"]); P=P[~P.coin.isin(C.DEAD)]; O=P.pivot(index="t",columns="coin",values="px").astype(float); CL=P.pivot(index="t",columns="coin",values="_cl").astype(float); LO=P.pivot(index="t",columns="coin",values="_lo").astype(float)
ix=np.arange(O.index[0],O.index[-1]+3600,3600); O,CL,LO=[z.reindex(ix) for z in(O,CL,LO)]; g=lambda c:P.pivot(index="t",columns="coin",values=c).reindex(ix); R24,PR,PS,PO=g("r24"),g("p_r24"),g("p_stab7"),g("p_oiz"); coins=list(O); T=ix; s10=[coins.index(c) for c in S10 if c in coins]; o,cl=O.values,CL.values; print("coins",len(coins),"shield",len(s10)); rel=(R24.sub(R24.mean(axis=1),axis=0)).values
def res(i,j,h,stop):
    e=o[i,j]; b=o[i,s10]; p=cl[i:i+h,j]/e-1; q=np.nanmean(cl[i:i+h][:,s10]/b-1,axis=1); d=p-q
    if len(d)<h or not np.isfinite(d[-1]): return None
    if stop:
        k=np.flatnonzero(d<=-stop)
        if len(k): return d[k[0]]-COST,p[k[0]],k[0]+1,d[:k[0]+1].min()
    return d[-1]-COST,p[-1],h,np.nanmin(d)
def run(sig,h,stop,lo,hi,places=4,rng=None):
    out=[]; free=[]; busy={}
    for i in np.flatnonzero(sig.any(1)):
        if T[i]<lo or T[i]+h*3600>=hi: continue
        free=[f for f in free if f>i]
        if len(free)>=places: continue
        js=np.flatnonzero(sig[i]); js=js[np.argsort(rel[i,js])] if rng is None else rng.permutation(np.flatnonzero(np.isfinite(o[i])))[:len(js)]
        for j in js:
            if len(free)>=places: break
            if busy.get(j,-1)>i or not np.isfinite(o[i,j]): continue
            x=res(i,j,h,stop)
            if x is None: continue
            out.append((T[i],coins[j],*x)); free.append(i+x[2]); busy[j]=i+x[2]
    return pd.DataFrame(out,columns=["t","coin","net","raw","h","worst"])
def say2(nm,d):
    if len(d)<10: print(nm,len(d)); return 0
    a=d.groupby(d.t//86400).net.mean(); w=d.groupby(d.t//604800).net.sum(); t=a.mean()/a.std(ddof=1)*len(a)**.5; tw=w.mean()/w.std(ddof=1)*len(w)**.5; y=pd.to_datetime(d.t,unit="s").dt.year; print(f"{nm:46s} trades {len(d):4d} days {len(a):3d} won {100*(d.net>0).mean():.0f}% each {100*d.net.mean():+.2f}% day t {t:+.1f} week t {tw:+.1f} | "+" ".join(f"{u}: {100*d.net[y==u].mean():+.2f}" for u in sorted(set(y))),flush=True); return tw
if __name__=="__main__":
    hot,dip,cold=PS.values>=.8,PR.values<=.2,PS.values<.8; best=None
    for oi in(0,1):
        for h in(24,48,72):
            for st in(0,.08):
                sg=hot&dip&((PO.values<=.5) if oi else True); w=say2(f"2020-24 oi {oi} hold {h} stop {st}",run(sg,h,st,0,T1))
                if best is None or w>best[0]: best=(w,oi,h,st)
    _,oi,h,st=best; print("CHOSEN",best); sg=dip&((PO.values<=.5) if oi else True); E=run(hot&sg,h,st,T1,9e18); say2("EXAM 2025 - Nov 2026",E); E.to_parquet("/home/claude/op/rebound.parquet")
    for lab,a,b in(("2020-24",0,T1),("2025-26",T1,9e18)): say2("placebo: no fresh cash "+lab,run(cold&sg,h,st,a,b)); say2("placebo: random coins, same hours "+lab,run(hot&sg,h,st,a,b,rng=np.random.default_rng(1)))
