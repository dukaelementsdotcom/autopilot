"""python ../liquid_2026-12-30/ladder.py (inside fivex_2026-12-28): the owner's ladder of Dec 31: 500, 1000, 1500 ...; at 5x everything above the next step is taken out. Bust or 30 days over: assumed the step starts again (a) at the same step, (b) at $500; refilled first from what was taken out, then from new money"""
import os,sys; sys.path.insert(0,os.getcwd()); src=open("../liquid_2026-12-30/vault.py").read().split("f=lambda Z")[0]; exec(src)
def ladder(P,t,mode,shift):
    out=0.;paid=500.;st=500.;hit=0;top=500.;n=0
    while t<S0[-1]:
        e,h=sprint(P,t,st,shift); x=st*e; t+=h+12; n+=1; pot=x
        if e>=4.99: hit+=1; nxt=st+500
        else: nxt=st if mode=="same" else 500.
        if mode=="roll": nxt=st+500 if e>=4.99 else 500.
        out+=pot-nxt
        if out<0: paid+=-out; out=0.
        st=nxt; top=max(top,st)
    return out+st-paid,0,paid,hit,0,n-hit,top
S1=S0[:60]
for nm,D in(("LIQUID",A),("ORIGINAL",OLD)):
    P=build(D)
    for c in("cs1100","cs3000","cs15000"): I,Le,M,r,J=P[c]; P[(c,"half")]=M-r.mean()/2*np.minimum(np.arange(1,51)[None]/Le[:,None],1)
    for sh in(0,1):
        print(f"\n{nm}, {'HALF' if sh else 'full'} past edge")
        for lab,z in(("ladder, after a miss back to $500",[ladder(P,t,"first",sh) for t in S1]),("ladder, after a miss the same step again",[ladder(P,t,"same",sh) for t in S1]),("always $500, bank all",[chain(P,t,False,sh) for t in S1]),("vault 2x / roll 3x",[chain(P,t,True,sh) for t in S1])):
            z=np.array(z); print(f"  {lab:42s} middle ${np.median(z[:,0]):+8,.0f} (worst ${z[:,0].min():+,.0f}, best ${z[:,0].max():+,.0f}) ahead {np.mean(z[:,0]>0):.0%} | put in ${np.median(z[:,2]):,.0f} (most ${z[:,2].max():,.0f}) | 5x reached {z[:,3].mean():.1f} times | largest start ${np.median(z[:,6]):,.0f}")
