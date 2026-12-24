from ideas import *; import time
PART=sys.argv[1] if len(sys.argv)>1 else "all"
def cut(X,q,n): return {k:(v[:n][:,q] if k!="names" else v[q]) for k,v in X.items()}
X=load(); n=(ts("2025-02-01")-T0)//H; O=oi(X) if PART in("MIGRATION","LOOP") else None; q=X["live"][:n].any(0)&(np.isfinite(O[:n]).any(0) if O is not None else True); O=None if O is None else O[:n][:,q]; X=cut(X,q,n); import base,ideas; base.N=ideas.N=n; globals()["N"]=n
YR=(2022,2023,2024); A,B="2022-01-01","2025-01-01"; best={}; print("signal hours",N,"coins",X["c"].shape[1])
def go(idea,tag,sig):
    for ex in EX:
        t=trades(X,sig,ex,A,B); tt,p,ys=rep(f"{tag} | {100*ex[0]:.0f}%/{ex[2]}h",t,YR); up=sum(y[2]>0 for y in ys)
        if len(t)>=100 and tt>=1.5 and up>=2 and tt>best.get(idea,(0,))[0]: best[idea]=(tt,tag,ex)
if PART in('all','MIRROR'):
    for h in(2,4,8):
        for g in(.03,.06): go("MIRROR",f"MIRROR {h}h ahead, slide {100*g:.0f}%",mirror(X,h,10,g))
if PART in('all','MIGRATION'):
    for d in(45,90): 
        for m in(0.,2.): go("MIGRATION",f"MIGRATION {d}d map, strength {m:g}",migration(X,O,8,d,2,m))
if PART in('all','LOOP'):
    for n in(12,24,48):
        for m in("engine","brake"): go("LOOP",f"LOOP {n}h {m}",loop(X,O,n,.9,m))
if PART in('all','OUTBREAK'):
    for s in(4.,8.):
        for mv in(.05,.10): go("OUTBREAK",f"OUTBREAK {s:g}x, move {100*mv:.0f}%",outbreak(X,s,mv))
    go("(control)","outbreak, peak already seen 4x 5%",outbreak(X,4.,.05,True))
if PART in('all','PAINTED'):
    for n in(12,24):
        for m in("short","follow","fade"): go("PAINTED",f"PAINTED {n}h {m}",painted(X,n,2.,-1.5,m))
print("\nALIVE",best)
