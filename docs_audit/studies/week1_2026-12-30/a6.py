from sim import *; import itertools
D=pd.read_parquet("D.parquet"); t0,P=panel(); E=D[D["var"].isin(["n1x10","n3x10","n6x10","phys"])&~D.trigger.str.startswith("FUEL")].reset_index(drop=True); E=E.drop_duplicates(["coin","te","sd"]).reset_index(drop=True); day=(E.te//86400).values; w1=E.w1.values
def score(sh):
    r=run(P,t0,E,sh).r.values; ok=np.isfinite(r); f=lambda m:(100*np.nanmean(r[m]),) ; g=pd.Series(r[ok&w1]).groupby(day[ok&w1]).sum(); h=pd.Series(r[ok&~w1]).groupby(day[ok&~w1]).sum(); return 100*np.nanmean(r[w1]),g.mean()/g.std()*len(g)**.5,100*np.nanmean(r[~w1]),h.mean()/h.std()*len(h)**.5,100*np.mean(r[ok]>0),r
print("entries: W1",w1.sum(),"before",(~w1).sum()); base=dict(k=3,lo=.008,hi=.03,tp=.05,hold=4320)
C={**SH,"MICRO wider stop":dict(k=3,lo=.008,hi=.03,tp=.006,hold=120)}
for arm,first in((.01,.001),(.01,.003),(.012,.002),(.012,.004)):
    for keep in(.5,.65,.8): C[f"RATCHET {100*arm:g}% to +{100*first:g}%, keeps {keep:.0%}"]=dict(base,arm=arm,first=first,keep=keep)
for a_,t_ in((1,.75),(1,1),(1.5,1),(1.5,1.5),(2,1.5),(2,2),(3,3)): C[f"VOL trail arms at {a_} vol, {t_} vol behind"]=dict(base,tp=.10,arm=-a_,first=.0015,trail=-t_)
for tp in(-2,-3,-5): C[f"VOL target {-tp} vol, stop 3 vol"]=dict(base,tp=tp)
for h in(60,240,720,1440): C[f"TIME only {h//60} h, stop 3%"]=dict(k=9,lo=.03,hi=.03,tp=0,hold=h)
for st in(.02,.03): C[f"tight 1-minute ratchet, stop {100*st:g}%"]=dict(base,lo=.008,hi=st,arm=.01,first=.002,keep=.7,chk=1)
R={}; 
for n,sh in C.items(): a=score(sh); R[n]=a; print(f"{n:46s} W1 {a[0]:+.3f}% (t {a[1]:+.1f}) | before {a[2]:+.3f}% (t {a[3]:+.1f}) | won {a[4]:.0f}%",flush=True)
# giveback on W1 runner / mid live trades
X=T[T["shape"].isin(["RUNNER","MID","RUNFIX"])].drop_duplicates(["coin","side","t","shape"])
for s,g in X.groupby("shape"):
    L=g[g.r<0]; print(f"\nLIVE {s}: {len(g)} trades; best point {100*g.mfe.mean():.2f}%, booked {100*g.gross.mean():.2f}% | losers that had been +0.5% up {np.mean(L.mfe>=.005):.0%}, +1.0% {np.mean(L.mfe>=.01):.0%}, +1.5% {np.mean(L.mfe>=.015):.0%} | winners went first {100*g[g.r>0].mae.median():.2f}% against | losers' stop {100*L.stop.median():.2f}%, median minutes to worst {L.minToMae.median():.0f}")
